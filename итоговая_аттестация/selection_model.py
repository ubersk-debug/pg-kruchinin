"""Подбор книги и проверка прогноза по дате выдачи."""
import json
from pathlib import Path
import pandas as pd
from sklearn.linear_model import LogisticRegression

ROOT = Path(__file__).resolve().parent
FEATURES = ["genre_match", "theme_match"]
METHODS = {"overall": "Общая доля", "book_rate": "История книги",
           "theme_rate": "Совпадение темы", "model": "Логистическая регрессия"}


def matches(book, reader):
    def equal(key):
        value = book[key].strip().casefold()
        return int(bool(value) and value in {v.strip().casefold() for v in reader[key].split(" | ")})
    return {"genre_match": equal("genre"), "theme_match": equal("theme")}


def predict(history, candidates):
    """История содержит только уже полученные оценки."""
    out = candidates.copy()
    overall = history.liked.mean()
    out["overall"] = overall
    out["book_rate"] = out.book_id.map(history.groupby("book_id").liked.mean()).fillna(overall)
    out["theme_rate"] = out.theme_match.map(history.groupby("theme_match").liked.mean()).fillna(overall)
    clf = LogisticRegression(C=1, max_iter=500)
    clf.fit(history[FEATURES], history.liked)
    out["model"] = clf.predict_proba(out[FEATURES])[:, 1]
    return out


def evaluate_selection():
    data = json.loads((ROOT / "data/staff_seed.json").read_text(encoding="utf-8-sig"))
    books = {b[0]: dict(genre=b[3], theme=b[4]) for b in data["books"]}
    readers = {r[0]: dict(genre=r[2], theme=r[3]) for r in data["readers"]}
    rated = pd.DataFrame([
        dict(loan=i, book_id=b, issued=start, returned=end, liked=int(score >= 4),
             **matches(books[b], readers[r]))
        for i, b, r, start, due, end, score in data["loans"] if score and end
    ])
    results = []
    for day, group in rated.groupby("issued"):
        past = rated[rated.returned < day]
        if len(past) >= 30 and past.liked.nunique() == 2:
            results.append(predict(past, group).assign(train_count=len(past)))
    return pd.concat(results, ignore_index=True)


def errors(rows):
    return {name: float(((rows[key] - rows.liked) ** 2).mean()) for key, name in METHODS.items()}


def august_check():
    """Восстанавливаем каталог на начало дня. Августовские оценки не участвуют в обучении."""
    from collections import Counter
    data = json.loads((ROOT / "data/staff_seed.json").read_text(encoding="utf-8-sig"))
    books = {b[0]: dict(title=b[1], genre=b[3], theme=b[4], copies=b[5]) for b in data["books"]}
    readers = {r[0]: dict(genre=r[2], theme=r[3]) for r in data["readers"]}
    loans = data["loans"]
    cutoff = "2026-08-01"
    train = pd.DataFrame([
        dict(book_id=b, liked=int(score >= 4), **matches(books[b], readers[r]))
        for _, b, r, start, due, end, score in loans if score and end and end < cutoff
    ])
    # Для каждого читателя считаем вероятности сразу для всего каталога.
    grid = pd.DataFrame([dict(reader=r, book_id=b, **matches(book, person))
                         for r, person in readers.items() for b, book in books.items()])
    scored = predict(train, grid)
    result = []
    for i, b, r, day, due, end, score in sorted(loans, key=lambda x:x[3]):
        if not cutoff <= day < "2026-09-01":
            continue
        past = [x for x in loans if x[3] < day]
        seen = {x[1] for x in past if x[2] == r}
        busy = Counter(x[1] for x in past if not x[5] or x[5] >= day)
        issued = Counter(x[1] for x in past)
        available = {k for k in books if k not in seen and busy[k] < books[k]["copies"]}
        rows = scored[(scored.reader == r) & scored.book_id.isin(available)].to_dict("records")
        def top(key):
            return [x["book_id"] for x in sorted(rows, key=lambda x: (
                *key(x), books[x["book_id"]]["title"], x["book_id"]))[:3]]
        by_model = top(lambda x: (-x["model"],))
        by_topic = top(lambda x: (-x["theme_match"], -x["genre_match"], -issued[x["book_id"]]))
        by_count = top(lambda x: (-issued[x["book_id"]],))
        actual = scored[(scored.reader == r) & (scored.book_id == b)].iloc[0]
        result.append(dict(loan=i, day=day, reader=r, book_id=b, train=len(train),
                           candidates=len(rows), eligible=b in available,
                           first_issue=not issued[b], liked=int(score>=4) if score and end else None,
                           **{key:actual[key] for key in METHODS},
                           model_top=by_model, topic_top=by_topic, popular_top=by_count))
    return pd.DataFrame(result), scored.book_id.nunique(), len(set(books)-{x[1] for x in loans})


def august_summary():
    rows, catalog, never = august_check()
    rated = rows.dropna(subset=["liked"])
    eligible = rows[rows.eligible]
    counts = {name:sum(row.book_id in getattr(row, key) for row in eligible.itertuples())
              for key,name in [("model_top","Регрессия"),("topic_top","Тема и жанр"),
                               ("popular_top","Число выдач")]}
    return dict(training=int(rows.train.iloc[0]), august=len(rows), rated=len(rated),
                errors=errors(rated), eligible=len(eligible), hits=counts,
                catalog=int(catalog), never=never, readers=rows.reader.nunique())


def control_loans():
    """Два сценария для всех пар читателей с книгами без выдач. В базу ничего не записываем."""
    import numpy as np
    data = json.loads((ROOT / "data/staff_seed.json").read_text(encoding="utf-8-sig"))
    books = {b[0]: dict(genre=b[3], theme=b[4]) for b in data["books"]}
    readers = {r[0]: dict(genre=r[2], theme=r[3]) for r in data["readers"]}
    taken = {x[1] for x in data["loans"]}
    train = pd.DataFrame([dict(book_id=b, liked=int(score >= 4), **matches(books[b], readers[r]))
                          for _, b, r, start, due, end, score in data["loans"] if end and score])
    cases = pd.DataFrame([dict(reader=r, book_id=b, **matches(books[b], readers[r]))
                          for r in sorted(readers) for b in sorted(set(books)-taken)])
    assert set(train.book_id).isdisjoint(cases.book_id)
    scores = predict(train, cases)
    # Условные вероятности задаём отдельно от модели. Одинаковая средняя в обоих сценариях.
    bonus = .15 * cases.genre_match + .20 * cases.theme_match
    prob = train.liked.mean() + bonus - bonus.mean()
    assert prob.between(0, 1).all()
    draws = np.random.default_rng(42).random(len(scores))
    scores["interest"] = (draws < prob).astype(int)
    scores["neutral"] = (draws < prob.mean()).astype(int)
    # Дополнительная проверка чувствительности к более низкой доле высоких оценок.
    scores["shift"] = (draws < .35 + .25 * cases.genre_match + .30 * cases.theme_match).astype(int)
    return scores


def control_errors(cases):
    return pd.DataFrame({name: errors(cases.assign(liked=cases[key]))
                         for key, name in [("interest","Влияют интересы"), ("neutral","Нет связи"), ("shift","Меньше высоких оценок")]})


if __name__ == "__main__":
    result = evaluate_selection()
    result.to_csv(ROOT / "results/selection.csv", index=False)
    print(errors(result))
    print(august_summary())
    print(control_errors(control_loans()).round(3))


