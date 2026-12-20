"""Рабочее место библиотекаря. Кручинин С. В."""
from datetime import datetime
import json
import os
from pathlib import Path
from time import monotonic
from zoneinfo import ZoneInfo

import portal as ui
import metric_details as md
import galaxy
import joblib
import pandas as pd
import streamlit as st

from library import Library
from staff_views import (QUEUE_ORDERS, catalogue, circulation, dashboard, display_queue,
                         readers, reminders, sign_in, sign_out)

ROOT = Path(__file__).resolve().parent
SEED = ROOT / "data" / "staff_seed.json"
SNAPSHOT = ROOT / "data" / "priznaki.csv"
METRICS = ROOT / "results" / "metrics.json"
MODEL = ROOT / "results" / "model.joblib"
SPLIT_NAMES = {"train": "Обучение", "validation": "Подбор", "test": "Тест"}


@st.cache_resource
def library(path, schema_version=2):
    db = Library(path, SEED)
    db.initialize()
    if path == (ROOT / ".library-data/library.sqlite3").resolve() and os.environ.get("LIBRARY_EMPTY")!="1":
        from launch import prepare_demo
        prepare_demo(db)
    return db


@st.cache_resource
def read_model(path, modified):
    return joblib.load(path)


def risk_values(model, records, features):
    positive = list(model.classes_).index(1)
    values = records.loc[:, features].copy()
    values["prior_book_mean_rating"] = pd.to_numeric(values["prior_book_mean_rating"], errors="coerce")
    return model.predict_proba(values)[:, positive]


def active_loans(snapshot, on_date):
    day = pd.Timestamp(on_date).normalize()
    return snapshot.loc[snapshot["data_vydachi"].le(day) & snapshot["srok_vozvrata"].ge(day)
                        & (snapshot["data_vozvrata"].isna() | snapshot["data_vozvrata"].gt(day))].copy()


def percent(value):
    return f"{100 * float(value):.1f}%".replace(".", ",")


def local_date(value):
    return pd.Timestamp(value).strftime("%d.%m.%Y")


def evaluation(metrics):
    test = metrics["test"]
    baseline = metrics["baseline"]
    counts = metrics["splits"]["test"]
    st.subheader("Кому напомнить, если есть время на пять выдач?")
    st.write(f"На позднем тесте было {counts['count']} выдач, из них {counts['positives']} просрочены.")
    rule = metrics.get("due_date_baseline")
    methods = [(metrics["selected_model"], test), ("Доля прошлых просрочек", baseline)]
    if rule:
        methods.append(("Ближайший срок возврата", rule))
    st.dataframe(pd.DataFrame([
        {"Способ отбора": name, "Просрочено в первых пяти": f"{row['top_k_hits']} из {row['top_k']}"}
        for name, row in methods
    ]), hide_index=True, use_container_width=True)
    st.caption("Для этого сравнения все выдачи тестового периода собраны в один список. "
               "Очередь на конкретный день показана во вкладке «Исторический пример».")
    st.markdown("**Что происходит при пороге предупреждения**")
    st.dataframe(pd.DataFrame([
        {"Способ отбора": name, "Предупреждений": row["alert_count"],
         "Верных": row["confusion_matrix"][1][1], "Лишних": row["confusion_matrix"][0][1],
         "Пропущено просрочек": row["confusion_matrix"][1][0], "F1": round(row["f1"], 3)}
        for name, row in methods[:2]
    ]), hide_index=True, use_container_width=True)
    st.caption(f"Порог леса {percent(metrics['threshold'])}, порог правила {percent(baseline['threshold'])}. "
               "Оба порога подобраны на более ранних выдачах. F1 учитывает ложные тревоги и пропуски.")
    def model_details():
        data=[]
        for name,row in methods[:2]:
            matrix=row["confusion_matrix"]
            data.append({"Способ":name,"Верных":matrix[1][1],"Ложных":matrix[0][1],
                         "Пропущено":matrix[1][0],"Верно без сигнала":matrix[0][0],
                         "Точность":round(row["precision"],3),"Полнота":round(row["recall"],3),
                         "F1":round(row["f1"],3)})
        return data
    md.details("Проверка прогноза",f"Выдач — {counts['count']}, просрочек — {counts['positives']}",
               model_details,"model_result","F1 = удвоенное число верных сигналов / (все сигналы + все просрочки). Результаты позднего теста.")
    outcomes = metrics.get("test_outcomes")
    if outcomes:
        st.write(f"На дату среза у {outcomes['open_overdue']} просроченных книг в тесте отсутствовала "
                 f"отметка о возврате. В срок вернули {outcomes['on_time_returned']}. "
                 "Данные сгенерированы для учебной библиотеки. Влияние напоминаний на возвраты предстоит измерить.")
    with st.expander("Периоды и состав выборок"):
        split_rows = [
            {
                "Этап": label,
                "Начало": local_date(metrics["splits"][key]["first"]),
                "Конец": local_date(metrics["splits"][key]["last"]),
                "Выдачи": metrics["splits"][key]["count"],
                "Просрочки": metrics["splits"][key]["positives"],
            }
            for key, label in SPLIT_NAMES.items()
        ]
        st.dataframe(pd.DataFrame(split_rows), hide_index=True, use_container_width=True)
        excluded = metrics.get("excluded_unknown_at_cutoff")
        if excluded:
            st.caption(f"Ещё {sum(excluded.values())} выдач исключены: на контрольные даты их исход ещё не был известен.")
    with st.expander("Сравнение моделей на периоде подбора"):
        model_rows = [
            {
                "Модель": candidate["model"],
                "Порог": percent(candidate["threshold"]),
                "F1": percent(candidate["validation_f1"]),
                "Average precision": percent(candidate["validation_average_precision"]),
            }
            for candidate in metrics["models"]
        ]
        st.dataframe(pd.DataFrame(model_rows), hide_index=True, use_container_width=True)
    with st.expander("Матрица ошибок случайного леса"):
        matrix = pd.DataFrame(
            test["confusion_matrix"],
            index=["Вернули вовремя", "Просрочили"],
            columns=["Оценка ниже порога", "Оценка от порога"],
        )
        st.dataframe(matrix, use_container_width=True)
        st.caption("Строки — фактические результаты, столбцы — решение по порогу.")
        st.write(
            f"Общая доля верных решений — **{percent(test['accuracy'])}**. "
            f"Среди первых **{test['top_k']}** выдач по оценке риска "
            f"фактически просрочено **{test['top_k_hits']}**."
        )


def historical_queue(snapshot, metrics, model):
    st.subheader("Очередь напоминаний на историческую дату")
    st.write("Выберите дату и порядок просмотра. В очередь попадают уже выданные книги, "
             "которые к концу этого дня оставались на руках и срок которых ещё не прошёл.")
    first_day = snapshot["data_vydachi"].min().date()
    last_day = pd.Timestamp(metrics["as_of"]).date()
    default_day = min(max(pd.Timestamp("2026-08-10").date(), first_day), last_day)
    options = st.columns(3)
    on_date = options[0].date_input("Дата просмотра", value=default_day, min_value=first_day,
                                    max_value=last_day, format="DD.MM.YYYY")
    limit = options[1].number_input("Показать первых", min_value=1, max_value=30, value=5)
    order = options[2].selectbox("Порядок очереди", QUEUE_ORDERS)
    eligible = active_loans(snapshot, on_date).rename(columns={"vydacha_id":"id","srok_vozvrata":"due"})
    if eligible.empty:
        st.info("В этот день в учебном снимке нет открытых выдач с действующим сроком.")
        return
    st.write(f"Действующих выдач на {local_date(on_date)}: **{len(eligible)}**.")
    md.details("Действующие выдачи",len(eligible),
               eligible[["id","zhanr","due"]].rename(columns={"id":"Выдача","zhanr":"Жанр","due":"Срок"}),
               "snapshot",f"Все выдачи с действующим сроком на {local_date(on_date)} до ограничения длины очереди.")
    if order == "По оценке модели":
        eligible["risk"] = risk_values(model, eligible, metrics["feature_columns"])
    display_queue(eligible, order, {"id":"Выдача","zhanr":"Жанр","due":"Срок возврата"},
                  int(limit), metrics["threshold"])
    st.caption("Это восстановленная очередь на выбранную дату. Для оценки риска используется "
               "модель из итогового эксперимента. Напоминания в этом примере не отправляются.")


def local_sign_in(db):
    sign_in(db)
    if not db.rows("SELECT 1 FROM settings WHERE key='demo_logins'"):
        return
    from launch import demo_users
    rows = [{"Роль": role if not rid else f"Читатель № {rid}",
             "Логин": login, "Учебный пароль": pw}
            for login, role, rid, pw in demo_users(db)]
    if not rows:
        st.info("Для новой демонстрации распакуйте архив в отдельную папку.")
        return
    with st.expander("Учебные входы · все 23 логина и пароля"):
        selected = st.selectbox("Выберите учётную запись", range(len(rows)),
                                format_func=lambda i: rows[i]["Роль"],
                                index=next(i for i, row in enumerate(rows) if row["Логин"] == "librarian"))
        st.caption("Логин")
        st.code(rows[selected]["Логин"], language=None)
        st.caption("Учебный пароль")
        st.code(rows[selected]["Учебный пароль"], language=None)
        st.caption("После смены пароля используйте новый. Здесь показаны начальные пароли только этой копии.")
        st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)


def main():
    st.set_page_config(page_title="Умная библиотека", page_icon="📚", layout="wide", menu_items={})
    ui.design()
    galaxy.theme()
    path = Path(os.environ.get("LIBRARY_DB", ROOT / ".library-data" / "library.sqlite3")).expanduser().resolve()
    db = library(path, 8)
    if "librarian" not in st.session_state:
        galaxy.welcome(db, local_sign_in)
        return
    now = monotonic()
    if (now - st.session_state.get("activity", 0) > 1800 or
            not db.session_valid(st.session_state["librarian"], st.session_state.get("session_version"))):
        sign_out()
        st.rerun()
    st.session_state["activity"] = now
    today = datetime.now(ZoneInfo("Asia/Yakutsk")).date()
    user = st.session_state["librarian"]
    db.set_actor(user)
    if db.must_change_password():
        st.title("Задайте новый пароль")
        st.text("Логин · "+user)
        st.info("Вы вошли с временным паролем. Придумайте свой пароль от 10 до 128 символов и введите его дважды.")
        with st.form("finish_reset",clear_on_submit=True):
            new=st.text_input("Новый пароль",type="password",max_chars=128)
            repeated=st.text_input("Повторите новый пароль",type="password",max_chars=128)
            if st.form_submit_button("Сохранить новый пароль",type="primary",
                    help="Заменит временный пароль новым. Для следующего входа используйте новый пароль."):
                try:
                    db.finish_password_reset(st.session_state["session_version"],new,repeated)
                except ValueError as exc:
                    st.error(str(exc))
                else:
                    sign_out()
                    st.session_state["auth_message"]="Пароль сохранён. Войдите с новым паролем."
                    st.rerun()
        st.button("Выйти",on_click=sign_out,
                help="Завершит сеанс и вернёт вас к экрану входа.")
        return
    identity = db.identity(user)
    role = identity.get("role")
    if role not in ui.MENUS:
        sign_out()
        st.rerun()
    with st.sidebar:
        st.markdown(galaxy.wordmark(),unsafe_allow_html=True)
        st.subheader(role)
        st.text(user)
        st.caption("Рабочая база" if os.environ.get("LIBRARY_EMPTY")=="1" else "Учебная база")
        section = st.radio("Раздел", ui.MENUS[role],key="library_menu")
        if section!="Главная":
            st.session_state.pop("dashboard_page",None)
        st.button("Выйти", on_click=sign_out, help="Завершить сеанс и вернуться к экрану входа.")
    ui.role_help(role,section)
    message = st.session_state.pop("staff_message", None)
    if message:
        st.success(message)
    if section not in ui.MENUS[role]:
        st.stop()
    if section=="Личный кабинет":
        ui.profile(db,user,identity)
        return
    if role==ui.READER:
        reader=identity["reader_id"]
        if section in ("Моя полка","Для вас"):
            ui.inbox(db,reader)
        if section=="Моя полка":
            ui.shelf(db,today,reader)
        elif section=="Мои интересы":
            ui.interests(db,reader)
        else:
            ui.selection(db,today,reader,section=="Найти книгу")
        return
    if role==ui.ADMIN:
        ui.access(db,user)
        return
    signals=db.demand(today)
    if signals:
        st.sidebar.info(f"Повышенный спрос · {len({x['title'] for x in signals})} назв. Откройте «Спрос на книги».")
    if section=="Спрос на книги":
        ui.demand_view(db,signals,today)
    elif section=="Посетители":
        ui.reception(db,today,role==ui.DIRECTOR)
    elif section=="Контроль работы":
        ui.supervision(db,today)
    elif section=="Спрос и закупки":
        ui.planning_view(db,today)
    elif section=="Обзор фонда":
        ui.overview(db,today)
    elif section=="Доступ":
        ui.access(db,user)
    elif section=="Объявления":
        ui.news(db,today,True)
    elif section=="Брони":
        ui.shelf(db,today)
    elif section=="Подбор книг":
        ui.selection(db,today)
    elif section=="Работа с долгами":
        ui.follow_up(db,today)
    elif section == "Главная":
        if st.session_state.get("dashboard_page") is None:
            ui.quiet_notice(db.stock(today),db.loans(),today)
        dashboard(db, today)
    elif section == "Каталог":
        catalogue(db,today)
        ui.edition_editor(db)
    elif section == "Читатели":
        readers(db)
    elif section == "Выдачи":
        circulation(db, today)
    else:
        metrics = json.loads(METRICS.read_text(encoding="utf-8-sig")) if METRICS.is_file() else {}
        model = read_model(MODEL, MODEL.stat().st_mtime_ns) if metrics and MODEL.is_file() else None
        if section == "Риски и блокировки":
            from staff_views import risk_dashboard
            risk_dashboard(db,today,role==ui.DIRECTOR,model,metrics,risk_values)
        elif section == "Напоминания":
            reminders(db, today, model, metrics, risk_values)
        elif model is not None and SNAPSHOT.is_file():
            st.header("Оценка модели")
            view = st.radio("Режим просмотра", ("Результат проверки", "Исторический пример", "Подбор книг"),
                            horizontal=True, key="evaluation_view", label_visibility="collapsed")
            if view == "Результат проверки":
                evaluation(metrics)
            elif view=="Подбор книг":
                ui.validation()
            else:
                snapshot = pd.read_csv(SNAPSHOT, parse_dates=["data_vydachi","srok_vozvrata","data_vozvrata"])
                historical_queue(snapshot, metrics, model)
        else:
            st.info("Артефакты расчёта отсутствуют. Для восстановления запустите train.py.")


if __name__ == "__main__":
    main()


