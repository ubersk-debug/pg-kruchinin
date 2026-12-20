"""Расшифровка показателей. Выводим только явно выбранные для роли поля."""
from collections import Counter
import pandas as pd
import streamlit as st


def details(label, value, rows, key, note="", container=st, caption="Подробнее"):
    if not container.button(caption, key="detail_"+key, use_container_width=True,
                            help="Откроет подробности по показателю «"+label+"». "+note):
        return

    data = rows() if callable(rows) else rows

    @st.dialog("Подробнее", width="large")
    def open_details():
        st.subheader(label)
        st.write(str(value))
        if note:
            st.caption(note)
        frame = pd.DataFrame(data)
        if frame.empty:
            st.info("В этом списке пока нет записей.")
        else:
            if len(frame)>8:
                query = st.text_input("Найти в списке", key="find_"+key,
                                      placeholder="Введите часть названия, имя или номер")
                if query.strip():
                    needle = query.strip().casefold()
                    mask = frame.astype(str).apply(lambda s:s.str.casefold().str.contains(needle, regex=False)).any(axis=1)
                    frame = frame[mask]
                st.caption(f"Строк в списке — {len(frame)}")
            if frame.empty:
                st.info("По запросу ничего не найдено.")
            else:
                st.dataframe(frame, hide_index=True, use_container_width=True,
                             height=min(475, 40 + 35*len(frame)))
        if st.button("Закрыть", key="close_"+key,
                help="Закроет список и вернёт к отчёту с прежними фильтрами."):
            st.rerun()
    open_details()


def metrics(group, items):
    for i,(col,item) in enumerate(zip(st.columns(len(items)),items)):
        label,value,rows,note=item
        col.metric(label,value)
        details(label,value,rows,f"{group}_{i}",note,col)


def loans_table(rows, personal=False):
    data=[]
    for l in rows:
        result={"Выдача":l["id"],"Книга":l["title"]}
        if not personal:
            result.update({"Билет":l["reader_id"],"Читатель":l["reader"]})
        result.update({"Выдано":l["issued"],"Срок":l["due"],"Возврат":l["returned"] or "На руках"})
        for key,label in (("days","Дней просрочки"),("result","Контакт"),("follow","Связаться повторно")):
            if key in l:
                result[label]=l[key] if l[key] is not None else "—"
        data.append(result)
    return data


def stock_table(books, field):
    return [{"Книга":b["title"],"Автор":b["author"],"Всего":b["copies"],
             "Свободно":b["free"],"На руках":b["copies"]-b["free"]-b["held"],
             "В брони":b["held"]} for b in books if b[field]!=0]


def reservations(db, today):
    return db.rows("""SELECT b.title AS Книга,b.author AS Автор,s.reader_id AS Билет,
                    r.name AS Читатель,s.until_day AS [Бронь до]
                    FROM shelf s JOIN books b ON b.id=s.book_id JOIN readers r ON r.id=s.reader_id
                    WHERE s.state='Бронь' AND s.until_day>=? ORDER BY s.until_day,b.title""",(today.isoformat(),))


def borrowers(loans):
    counts=Counter(l["reader_id"] for l in loans)
    names={l["reader_id"]:l["reader"] for l in loans}
    return [{"Билет":k,"Читатель":names[k],"Выдач":n} for k,n in counts.most_common()]


def event_table(rows, distinct=False):
    if distinct:
        counts=Counter(r["reader_id"] for r in rows)
        return [{"Билет":k,"Событий":v} for k,v in counts.most_common()]
    return [{"Время":r["stamp"],"Билет":r["reader_id"],"Событие":r["event"],
             "Регистратор":r["actor"]} for r in rows]


def notice_table(rows):
    return [{"Выдача":n["loan_id"],"Билет":n["reader_id"],"Сотрудник":n["actor"],
             "Отправлено":n["stamp"],"Подтверждено":n["confirmed"] or "Нет"} for n in rows]


def restrictions(records, personal=False):
    result=[]
    for b in records:
        r={"Начало":b["start"].strftime("%d.%m.%Y"),
           "Снятие":b["end"].strftime("%d.%m.%Y") if b["end"] else "До решения",
           "Основание":b["reason"]}
        if not personal:
            r={"Читатель":b.get("name",""),**r,"Кто ввёл":b["actor"],"Источник":b["source"]}
        result.append(r)
    return result


def returns_table(db,rid,info,only_late):
    known={l["id"]:l["title"] for l in db.rows(
        "SELECT l.id,b.title FROM loans l JOIN books b ON b.id=l.book_id WHERE l.reader_id=?",(rid,))}
    data=[]
    for k,item in info["return_details"].items():
        if not item["late" if only_late else "observed"]:continue
        row={"Выдача":str(k) if k>0 else "Архив "+str(-k),
             "Книга":known.get(k,"Учебный формуляр"),"Срок":item["due"],
             "Возврат":item["returned"] or "На руках"}
        if not only_late:
            row["Задержка более 30 дней"]="Да" if item["missing"] else "Нет"
        data.append(row)
    return sorted(data,key=lambda x:x["Срок"],reverse=True)

