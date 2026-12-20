"""Рабочие экраны библиотекаря."""
from datetime import date, timedelta
from time import monotonic

import pandas as pd
import streamlit as st
import metric_details as md


def recovery_form(db):
    with st.expander("Забыли пароль?"):
        from pathlib import Path
        import os
        base = db.path.resolve()
        root = Path(__file__).resolve().parent
        default = root / ".library-data"
        st.write("Читателю и библиотекарю пароль меняет руководитель. Руководителю пароль назначает администратор. Для восстановления доступа администратора получите код на компьютере с базой.")
        if os.name == "nt" and base in (default / "library.sqlite3", default / "work.sqlite3"):
            working = base.name == "work.sqlite3"
            command = "Код рабочей базы.cmd" if working else "Сброс пароля.cmd"
            st.info(("Рабочая база" if working else "Учебная база") + " · " + base.name)
            st.write("Скопируйте путь целиком, вставьте в адресную строку Проводника и нажмите Enter.")
            st.code(str(root / command),language=None)
        elif os.name=="nt":
            st.write("Выполните в PowerShell на компьютере с базой")
            quote = lambda v: "'" + str(v).replace("'", "''") + "'"
            st.code("$env:LIBRARY_DB = " + quote(base) + "\npython " + quote(root / "library.py") + " --reset-code",language="powershell")
        else:
            st.code("python library.py --reset-code",language=None)
            st.caption("Для Docker используйте docker exec mini-biblioteka python library.py --reset-code")
        st.caption("Введите код из окна команды. Он действует 10 минут или до пяти ошибок. Новый код отменяет предыдущий.")
        with st.form("reset_password", clear_on_submit=True):
            code = st.text_input("Одноразовый код", type="password", max_chars=32)
            password = st.text_input("Новый пароль", type="password", max_chars=128,
                                     help="От 10 до 128 символов")
            confirm = st.text_input("Повторите новый пароль", type="password", max_chars=128)
            submit = st.form_submit_button("Сменить пароль",
                    help="Сохранит новый пароль для следующего входа на портал.")
        if not submit:
            return
        if not code.strip():
            st.error("Введите одноразовый код.")
            return
        if password != confirm:
            st.error("Пароли не совпадают.")
            return
        try:
            changed = db.reset_password(code, password)
        except ValueError as exc:
            st.error(str(exc))
            return
        if not changed:
            st.error("Код неверный или больше не действует. Проверьте код или получите новый.")
            return
        sign_out()
        st.session_state["auth_message"] = "Пароль изменён. Войдите с прежним логином и новым паролем."
        st.rerun()


def sign_in(db):
    setup = not db.account_exists()
    with st.container():
        st.subheader("Создать учётную запись" if setup else "Вход в библиотеку")
        if setup:
            st.caption("Первый запуск. Создайте учётную запись администратора.")
        message = st.session_state.pop("auth_message", None)
        if message:
            st.success(message)
        st.markdown('<div class="entry-intro">Введите данные своей учётной записи</div>', unsafe_allow_html=True)
        with st.form("sign_in", clear_on_submit=True, border=False):
            login = st.text_input("Логин", max_chars=64, placeholder="Введите логин", autocomplete="username")
            password = st.text_input("Пароль", type="password", max_chars=128, placeholder="Введите пароль", autocomplete="current-password")
            confirm = st.text_input("Повторите пароль", type="password", max_chars=128, placeholder="Введите пароль", autocomplete="current-password") if setup else None
            submitted = st.form_submit_button("Создать учётную запись" if setup else "Войти", type="primary", use_container_width=True,
                    help="Создаст первую учётную запись для работы с базой." if setup else "Проверит логин и пароль и откроет разделы вашей роли.")
        if not submitted:
            if not setup:
                recovery_form(db)
            return
        if setup:
            try:
                if password != confirm:
                    raise ValueError("Пароли не совпадают.")
                db.create_account(login, password)
            except ValueError as exc:
                st.error(str(exc))
                return
            st.session_state["auth_message"] = "Учётная запись создана. Теперь войдите."
            st.rerun()
        if monotonic() < st.session_state.get("next_login", 0):
            st.warning("Подождите несколько секунд перед следующей попыткой.")
            return
        account = db.authenticate(login, password, session=True)
        if not account:
            st.session_state["next_login"] = monotonic() + 3
            st.error("Проверьте логин и пароль.")
            recovery_form(db)
            return
        st.session_state["librarian"], st.session_state["session_version"] = account
        st.session_state["activity"] = monotonic()
        st.rerun()


def sign_out():
    for key in list(st.session_state):
        del st.session_state[key]


def show_table(rows, columns):
    if not rows:
        st.info("Подходящих записей нет.")
        return
    st.dataframe(pd.DataFrame(rows)[list(columns)].rename(columns=columns),
                 use_container_width=True, hide_index=True)


def change(action, success):
    try:
        result = action()
    except ValueError as exc:
        st.error(str(exc))
        return
    st.session_state["staff_message"] = success(result)
    st.rerun()


def match(rows, query, keys):
    terms = query.casefold().split()
    return [r for r in rows if all(term in " ".join(str(r[key]).casefold() for key in keys) for term in terms)]


def _dashboard_page(page=None):
    st.session_state["dashboard_page"]=page


def _work_on_loan(number):
    st.session_state["library_menu"]="Работа с долгами"
    st.session_state["focus_loan"]=number
    _dashboard_page()


def _overdue_actions(db, rows):
    pending=[r for r in rows if r["can_send"]]
    no_account=sum(not r["online"] for r in rows)
    if no_account:
        st.warning(f"Без доступа к порталу — {no_account} выдач. Свяжитесь с читателями по телефону.")
    if pending:
        selected=st.multiselect("Кому напомнить о возврате", [r["id"] for r in pending],
            format_func=lambda n:next(f"№ {n} · {r['reader']} · {r['title']}" for r in pending if r["id"]==n),
            placeholder="Выберите одну или несколько выдач", key="urgent_selection")
        left,right=st.columns(2)
        some=left.button("Напомнить выбранным",disabled=not selected,use_container_width=True,
                help="Отправит уведомления на портал только по отмеченным выдачам.")
        all_due=right.button(f"Напомнить по всем просрочкам ({len(pending)})",type="primary",use_container_width=True,
                help="Отправит напоминания по всем просроченным выдачам, по которым сегодня ещё не писали.")
        st.caption("Сообщения появятся в личных разделах читателей. По каждой выдаче отправляется не больше одного напоминания в день.")
        if some or all_due:
            targets=[x["id"] for x in pending] if all_due else selected
            sent=0
            for number in targets:
                try:
                    db.notify(number,overdue_only=True)
                    sent+=1
                except ValueError:
                    continue
            st.session_state["staff_message"]=f"Отправлено на портал — {sent}. Пропущено после повторной проверки — {len(targets)-sent}."
            st.rerun()
    elif not no_account:
        st.success("Сегодня напоминания по всем этим выдачам уже отправлены. Проверьте подтверждения читателей.")
    by_id={x["id"]:x for x in rows}
    number=st.selectbox("Позвонить, записать результат или продлить срок",list(by_id),
        format_func=lambda n:f"№ {n} · {by_id[n]['reader']} · {by_id[n]['title']}",key="call_choice")
    st.button("Открыть выдачу для связи",on_click=_work_on_loan,args=(number,),
            help="Откроет карточку выдачи с контактами читателя, историей напоминаний и продлением срока.")


def dashboard(db, today):
    day=today.isoformat()
    books=db.stock(today)
    people=db.readers()
    history=db.loans()
    loans=sorted([x for x in history if not x["returned"]],key=lambda x:(x["due"],x["id"]))
    online={x["reader_id"] for x in db.rows("SELECT reader_id FROM access WHERE role='Читатель'")}
    notices={x["loan_id"]:x for x in db.rows("SELECT * FROM notices WHERE message NOT LIKE 'Если вы уже дочитали%' ORDER BY id")}
    contacts={x["loan_id"]:x for x in db.rows("SELECT * FROM actions WHERE follow IS NOT NULL ORDER BY id")}
    for row in loans:
        n=notices.get(row["id"],{})
        last=contacts.get(row["id"],{})
        row["days"]=max(0,(today-date.fromisoformat(row["due"])).days)
        row["online"]=row["reader_id"] in online
        row["can_send"]=row["online"] and n.get("stamp","")[:10]!=day
        row["contact"]=last.get("result","—")
        row["follow"]=last.get("follow") or "—"
        row["status"]=("Нет доступа" if not row["online"] else "Не отправлено" if not n else
                       ("Подтверждено " if n["confirmed"] else "Отправлено ")+(n["confirmed"] or n["stamp"])[:10])
    overdue=[r for r in loans if r["days"]]
    near=[r for r in loans if day<=r["due"]<(today+timedelta(days=7)).isoformat()]
    page=st.session_state.get("dashboard_page")
    titles=["Каталог и остатки","Читатели и задолженности","Все книги на руках","Просроченные выдачи"]
    st.header(titles[page] if page is not None else "Сегодня в библиотеке")
    if page is not None:
        st.button("← На главную",on_click=_dashboard_page,
                help="Вернёт к сводке дня и очереди напоминаний.")
    for i,(col,label,count) in enumerate(zip(st.columns(4),
            ["Наименований","Читателей","Книг на руках","Просрочено"],
            [len(books),len(people),len(loans),len(overdue)])):
        col.metric(label,count)
        col.button("Подробнее",key=f"more_{i}",on_click=_dashboard_page,args=(i,),disabled=page==i,use_container_width=True,
                help=["Покажет все названия и остатки книг.", "Откроет список читателей и их задолженностей.", "Покажет, у кого находятся книги и когда их нужно вернуть.", "Покажет только просроченные выдачи и число дней задержки."][i])
    loan_fields={"id":"Выдача","title":"Книга","reader":"Читатель","due":"Срок возврата","days":"Дней просрочки","status":"Напоминание"}
    if page==0:
        st.subheader("Состав фонда")
        md.metrics("catalogue",[
            ("Экземпляров",sum(b["copies"] for b in books),lambda:md.stock_table(books,"copies"),"Сумма всех экземпляров по названиям."),
            ("Свободно",sum(b["free"] for b in books),lambda:md.stock_table(books,"free"),"Забронированные книги исключены."),
            ("В брони",sum(b["held"] for b in books),lambda:md.reservations(db,today),"Брони на сегодня.")])
        rows=match(books,st.text_input("Поиск по названию, автору или жанру"),("title","author","genre"))
        show_table(rows,{"title":"Книга","author":"Автор","genre":"Жанр","copies":"Фонд","free":"Свободно","held":"Бронь","issued_count":"Выдач"})
        return
    if page==1:
        for reader in people:
            reader["late"]=sum(x["reader_id"]==reader["id"] for x in overdue)
            reader["total"]=sum(x["reader_id"]==reader["id"] for x in history)
        md.metrics("readers",[
            ("С книгами на руках",len({l["reader_id"] for l in loans}),lambda:md.borrowers(loans),"Один читатель учитывается один раз."),
            ("С просрочками",len({l["reader_id"] for l in overdue}),lambda:md.borrowers(overdue),"Указано число задержанных книг у каждого читателя.")])
        rows=match(people,st.text_input("Поиск по билету или имени"),("id","name"))
        show_table(sorted(rows,key=lambda x:-x["late"]),{"id":"Билет","name":"Читатель","total":"Всего выдач","open_count":"На руках","late":"Просрочено","details":"Контакт"})
        return
    if page==2:
        pending=[l for l in loans if l["due"]>=day]
        md.metrics("due",[
            ("В пределах срока",len(pending),lambda:md.loans_table(pending),"Включены книги со сроком возврата сегодня."),
            ("В ближайшие 7 дней",len(near),lambda:md.loans_table(near),"Сегодня и следующие шесть дней."),
            ("Срок прошёл",len(overdue),lambda:md.loans_table(overdue),"Открытые выдачи с истёкшим сроком.")])
        show_table(loans,dict(loan_fields,issued="Дата выдачи"))
        return
    if overdue:
        st.error(f"Срочно • срок возврата прошёл по {len(overdue)} из {len(loans)} выдач. Читателей с задолженностью — {len({x['reader_id'] for x in overdue})}.")
        _overdue_actions(db,overdue)
        st.subheader("Сначала самые длительные задержки")
        fields=dict(loan_fields,contact="Результат связи",follow="Повторно связаться") if page==3 else loan_fields
        st.dataframe(pd.DataFrame(overdue)[list(fields)].rename(columns=fields),hide_index=True,
                     use_container_width=True,height=min(620,40+35*len(overdue)))
    else:
        st.success("Просроченных выдач нет.")
    if page==3:
        return
    if near:
        st.subheader("Срок возврата сегодня и в следующие шесть дней")
        show_table(near,{"id":"Выдача","title":"Книга","reader":"Читатель","due":"Срок возврата"})
    elif not overdue:
        st.caption("В ближайшие семь дней плановых возвратов нет.")
    md.metrics("today",[
        ("Брони к выдаче",sum(b["held"] for b in books),lambda:md.reservations(db,today),"Все действующие брони."),
        ("Возвраты сегодня",sum(l["returned"]==day for l in history),
         lambda:md.loans_table([l for l in history if l["returned"]==day]),f"Дата возврата — {today:%d.%m.%Y}.")])



def catalogue(db,today):
    st.header("Каталог")
    books = db.stock(today)
    search, available, sort = st.columns([3, 1, 2])
    visible = match(books, search.text_input("Название, автор, жанр или тема"), ("title", "author", "genre", "theme"))
    if available.checkbox("Только в наличии"):
        visible = [r for r in visible if r["free"] > 0]
    order = sort.selectbox("Сортировка", ("По названию", "По числу выдач", "По оценке"))
    if order != "По названию":
        field = "issued_count" if order == "По числу выдач" else "average_rating"
        visible.sort(key=lambda row: -(row[field] or 0))
    show_table(visible, {"title":"Название","author":"Автор","genre":"Жанр","theme":"Тема",
                         "copies":"Всего","free":"Свободно","issued_count":"Выдач","average_rating":"Оценка"})
    with st.expander("Добавить или изменить книгу"):
        chosen = st.selectbox("Карточка книги", [None, *books],
                              format_func=lambda r: f"{r['title']} · №{r['id']}" if r else "Новая книга")
        row = chosen or {}
        with st.form(f"book_{row.get('id', 0)}"):
            c = st.columns(2)
            title = c[0].text_input("Название", value=row.get("title",""), max_chars=200)
            author = c[1].text_input("Автор", value=row.get("author",""), max_chars=100)
            genre = c[0].text_input("Жанр", value=row.get("genre",""), max_chars=40)
            theme = c[1].text_input("Тема", value=row.get("theme",""), max_chars=40)
            copies = c[0].number_input("Экземпляров", min_value=1, max_value=9999, value=row.get("copies",1))
            save = st.form_submit_button("Сохранить книгу", type="primary",
                    help="Сохранит карточку книги и указанное число экземпляров в фонде.")
        if save:
            change(lambda: db.save_book(row.get("id"), title, author, genre, theme, copies), lambda _: "Книга сохранена.")


def interests_grid(db,person,prefix):
    books = db.books()
    result = []
    st.caption("Отметьте любые варианты. Если ничего не выбрать, ограничений по интересам не будет.")
    for field,label in (("genre","Любимые жанры"),("theme","Любимые темы")):
        st.markdown(f"**{label}**")
        saved = set(person.get(field,"").split(" | ")) - {""}
        choices = sorted((saved | {b[field] for b in books}) - {""})
        cols = st.columns(3)
        picked = [v for i,v in enumerate(choices) if cols[i%3].checkbox(
            v,value=v in saved,key=f"{prefix}_{person.get('id',0)}_{field}_{v}")]
        result.append(" | ".join(picked))
    return result


RULES = ("Каждая выдача с задержкой учитывается один раз. После 4 просрочек выдача закрывается на месяц, "
         "после 8 — на 3 месяца, после 12 — до беседы и решения руководителя. При бессрочной блокировке закрыта и бронь. "
         "После решения начинается новый цикл. Возврат доступен всегда. Процент риска сам по себе выдачу не ограничивает.")


def resume_text(info):
    if info["permanent"]:
        return "До беседы с руководителем"
    if info["director"]:
        return "До решения руководителя"
    return info["until"].strftime("%d.%m.%Y") if info["until"] else "Разрешена"


def risk_text(info):
    return "Нет данных" if info["risk"] is None else f"{info['risk']:.1f} %".replace(".",",")


def discipline_panel(db,rid,staff=False,place="reader"):
    info = db.discipline(rid)
    end = info["until"]
    st.subheader("Сроки возврата",help=RULES)
    group=f"{place}_{rid}"
    def active_loans():
        return md.loans_table([l for l in db.loans(True) if l["reader_id"]==rid and
                               l["due"]<info["as_of"].isoformat()],personal=not staff)
    stage="До беседы с руководителем" if info["permanent"] else str(info["left"])
    md.metrics(group,[
        ("Просрочек всего",info["total"],lambda:md.returns_table(db,rid,info,True),
         "Одно нарушение на выдачу. Позднее продление не отменяет пропуск срока."),
        ("Просрочено сейчас",info["active"],active_loans,"Книги с истёкшим сроком, которые ещё не вернули."),
        ("Блокировок всего",len(info["history"]),lambda:md.restrictions(info["history"],not staff),
         "Вся история автоматических и ручных ограничений."),
        ("До блокировки","—" if info["permanent"] else info["left"],
         [{"Нарушений в цикле":info["cycle"],"Осталось до порога":stage,"Выдача":resume_text(info)}],RULES)])
    if info["demo"]:
        st.caption("Учебный пример. В расчёт включена дополнительная история возвратов из демонстрационного формуляра.")
    if info["permanent"]:
        st.error("Выдача новых книг приостановлена бессрочно за 12 просрочек. Для пересмотра нужна беседа с руководителем библиотеки и его решение.")
    elif end:
        source = "По решению сотрудника" if info["manual"] else ("За 8 просрочек" if info["cycle"]>=8 else "За 4 просрочки")
        st.error(f"{source} выдача новых книг приостановлена. Срок ограничения истекает {end:%d.%m.%Y}.")
    elif info["active"]:
        st.warning(f"Срок возврата прошёл. Верните книги или обсудите продление. До следующей блокировки осталось нарушений — {info['left']}.")
    if info["director"]:
        st.warning("На выдачи и брони действует отдельное ограничение руководителя.")
    if staff:
        st.metric("Риск невозврата через 30 дней",risk_text(info),
                  help="Доля книг, остававшихся на руках к концу 30-го дня после срока. Учитываются только выдачи, по которым прошло 30 дней. Это история задержек, а не вероятность утраты.")
        md.details("Риск невозврата через 30 дней",risk_text(info),
                   lambda:md.returns_table(db,rid,info,False),group+"_long",
                   f"Задержаны более чем на 30 дней — {info['missing']} из {info['observed']}. Учитываются только выдачи, срок которых истёк минимум 30 дней назад.")
        st.caption(f"Через 30 дней после срока оставались на руках {info['missing']} из {info['observed']} книг. "
                   "Доля пересчитывается по мере накопления истории. При малом числе выдач оценка нестабильна.")
        if info["history"]:
            with st.expander("История блокировок и решения"):
                block_table(info["history"])
        if info["demo"]:
            with st.expander("Дополнительные возвраты из учебного архива"):
                st.dataframe(pd.DataFrame(info["archive"]),hide_index=True,use_container_width=True)
    else:
        with st.expander("Как считаются просрочки и блокировки"):
            st.write(RULES)

    if not staff and info["warning"] and info["active"]:
        st.info("Предупреждение библиотекаря от "+date.fromisoformat(info["warning"]).strftime("%d.%m.%Y")+". Срок возврата истёк. Пожалуйста, свяжитесь с библиотекой.")


def ticket_label(person):
    return f"Билет № {person['id']} · {person['name']}"


def ticket_picker(people, place, title, *, actions=False):
    """Верхний и нижний списки работают с одним номером билета."""
    labels = {p["id"]: ticket_label(p) for p in people}
    main, target = f"ticket_{place}", f"target_{place}"
    key, other = (target, main) if actions else (main, target)

    def sync():
        st.session_state[other] = st.session_state[key]

    if actions:
        st.session_state[target] = st.session_state[main]
    elif main in st.session_state and st.session_state[main] not in labels:
        st.session_state[main] = None
    return st.selectbox(title, list(labels), format_func=labels.get, key=key,
                        index=None, on_change=sync, placeholder="Введите имя или номер билета",
                        help="Выбор действует на всю карточку. При смене билета укажите причину заново.")


def reader_actions(db, people, rid, place, director=False):
    st.subheader("Предупреждения и ограничения")
    target = ticket_picker(people, place, "Выберите читателя", actions=True)
    if target is None or target != rid:
        st.info("Выберите читательский билет и проверьте данные читателя.")
        return
    person = next(p for p in people if p["id"] == rid)
    name = ticket_label(person)
    info = db.discipline(rid)
    group = f"{place}_{rid}"
    status = "Выдача новых книг разрешена."
    if info["permanent"] or info["director"]:
        status = "Выдача приостановлена до решения руководителя."
    elif info["until"]:
        status = f"Выдача приостановлена до {info['until']:%d.%m.%Y}."
    st.caption(f"Текущих просрочек — {info['active']}. {status}")
    if info["active"] and info["warning"] != info["as_of"].isoformat():
        if st.button("Отправить предупреждение", key=f"warn_{group}",
                     help="Читатель увидит предупреждение на портале. Выдача останется без изменений."):
            change(lambda: db.overdue_action(rid), lambda _: f"{name}. Предупреждение отправлено.")
    elif info["active"]:
        st.info("Сегодня этому читателю уже отправили предупреждение.")

    if info["director"]:
        st.warning("Новые выдачи и брони приостановлены по решению руководителя.")
        st.text(info["director"]["note"])
        if director:
            with st.form(f"release_{group}", enter_to_submit=False):
                confirmed = st.checkbox(f"Снять ограничение руководителя · {name}", key=f"release_ok_{group}")
                if st.form_submit_button("Снять ограничение",
                        help="Снимет только ограничение руководителя. Остальные блокировки сохранятся."):
                    if confirmed:
                        change(lambda: db.restrict(rid, None),
                               lambda _: f"{name}. Ограничение руководителя снято. Проверьте остальные основания.")
                    else:
                        st.error("Проверьте билет и подтвердите снятие ограничения.")
        return

    month = "Выдачу книг на один месяц"
    manual = "Выдачу и брони до решения руководителя"
    choices = []
    if info["active"] and not info["until"] and not info["permanent"]:
        choices.append(month)
    if director:
        choices.append(manual)
    if not choices:
        if not info["active"]:
            st.caption("Без текущих просрочек приостановить выдачу на месяц нельзя.")
        else:
            st.caption("На этом билете уже действует ограничение выдачи.")
        return

    selected = st.radio("Что приостановить", choices, key=f"kind_{group}") if len(choices)>1 else choices[0]
    monthly = selected == month
    action = "Приостановить выдачу на месяц" if monthly else "Приостановить новые выдачи и брони"
    form_id = f"{group}_{'month' if monthly else 'manual'}"
    with st.form(f"pause_{form_id}", enter_to_submit=False):
        st.text(name)
        if monthly:
            end = db._month_after(info["as_of"])
            st.caption(f"Выдача возобновится {end:%d.%m.%Y}, если нет других ограничений. Читатель сможет возвращать и бронировать книги.")
        else:
            st.caption("Новые выдачи и брони будут недоступны, пока руководитель не снимет ограничение. Возвращать книги можно.")
        reason = st.text_area("Причина ограничения", max_chars=300 if monthly else 500,
                              key=f"reason_{form_id}", height=82, placeholder="Укажите основание для записи в журнал")
        confirmed = st.checkbox(f"Подтверждаю ограничение · {name}", key=f"confirm_{form_id}")
        if st.form_submit_button(action,
                help="На месяц запретит новые выдачи по выбранному билету." if monthly else "Запретит выдачи и брони по выбранному билету до решения руководителя."):
            if not reason.strip():
                st.error("Укажите причину ограничения.")
            elif not confirmed:
                st.error("Сверьте имя и номер билета и подтвердите ограничение.")
            elif monthly:
                change(lambda: db.overdue_action(rid, True, reason),
                       lambda _: f"{name}. Выдача приостановлена до {end:%d.%m.%Y}.")
            else:
                change(lambda: db.restrict(rid, reason),
                       lambda _: f"{name}. Новые выдачи и брони приостановлены до решения руководителя.")


def block_table(records):
    st.dataframe(pd.DataFrame([{"Читатель":b.get("name",""),"Начало":b["start"].strftime("%d.%m.%Y"),
        "Снятие":b["end"].strftime("%d.%m.%Y") if b["end"] else "До решения",
        "Основание":b["reason"],"Кто ввёл":b["actor"],"Источник":b["source"],"Комментарий":b["note"]} for b in records]),
        hide_index=True,use_container_width=True)


def near_limits(persons, stats):
    """Сколько новых нарушений осталось до следующего порога в текущем цикле."""
    rows = []
    for p in persons:
        info = stats[p["id"]]
        if info["permanent"] or info["until"] or info["director"] or info["left"] not in (1, 2):
            continue
        consequence = {4:"1 месяц",8:"3 месяца",12:"До беседы с руководителем"}
        rows.append({"Билет":p["id"], "Читатель":p["name"], "Осталось просрочек":info["left"],
                     "Следующая блокировка":consequence[info["cycle"] + info["left"]],
                     "Просрочено сейчас":info["active"], "Нарушений в цикле":info["cycle"],
                     "Блокировок ранее":len(info["history"])})
    return sorted(rows, key=lambda x:(x["Осталось просрочек"], -x["Просрочено сейчас"], -x["Нарушений в цикле"], x["Билет"]))


def history_rows(records,today):
    data = []
    for record in records:
        end = record["end"]
        reason = "4 просрочки" if record["reason"]=="4 просрочек" else record["reason"]
        if record["source"] == "Вручную" and record["note"]:
            reason = record["note"]
            if reason.startswith("Возобновление "):
                reason = reason.partition(". ")[2] or record["note"]
        data.append({"Билет":record["rid"], "Читатель":record["name"],
                     "Начало":record["start"].strftime("%d.%m.%Y"),
                     "Причина":reason, "Статус":"Завершена" if end and end <= today else "Действует",
                     "Окончание":end.strftime("%d.%m.%Y") if end else "До решения",
                     "Кто ввёл":record["actor"], "Основание":record["source"],
                     "Примечание":record["note"] or "—"})
    return data


def risk_lists(persons,stats,records,today):
    near = near_limits(persons,stats)
    ids = {x["Билет"] for x in near}
    previous = {b["rid"] for b in records}
    st.subheader("Кто близок к блокировке", help="Учитываются фактические просрочки с начала текущего цикла. Прогноз модели не вызывает блокировку.")
    if near:
        one = sum(row["Осталось просрочек"] == 1 for row in near)
        st.caption(f"Осталась одна просрочка — {one} чел. · Две просрочки — {len(near)-one} чел. · Ранее были заблокированы — {len(ids & previous)} из {len(near)}.")
        st.dataframe(pd.DataFrame(near), hide_index=True, use_container_width=True,
                     height=min(530,40+35*len(near)),
                     column_config={"Осталось просрочек":st.column_config.NumberColumn("До блокировки",help="Сколько новых просрочек осталось до ограничения",format="%d")})
    else:
        st.info("Сейчас никто из читателей с правом выдачи не приближается к порогу блокировки.")
    st.caption("Пороги в текущем цикле — 4, 8 и 12 просрочек. Каждую выдачу считаем один раз. Уже заблокированные читатели показаны в истории.")
    st.subheader("История блокировок")
    if not records:
        st.caption("Блокировок пока не было.")
        return
    scope = st.radio("Показать историю", ["Все читатели","Близки к блокировке","Действующие","Завершённые"],
                     horizontal=True, key="restriction_history_filter")
    history = history_rows(records,today)
    if scope=="Близки к блокировке":
        history = [b for b in history if b["Билет"] in ids]
    elif scope!="Все читатели":
        state = "Завершена" if scope=="Завершённые" else "Действует"
        history = [b for b in history if b["Статус"]==state]
    if history:
        counts = pd.Series([b["Билет"] for b in history]).value_counts()
        st.caption(f"Читателей — {len(counts)} · Блокировок — {len(history)} · С повторными блокировками — {int((counts>1).sum())} чел.")
        st.dataframe(pd.DataFrame(history), hide_index=True, use_container_width=True,
                     height=min(410,40+35*len(history)))
    else:
        st.info("В этой группе нет записей о блокировках.")


def risk_dashboard(db,today,director,model,metrics,risk_values):
    st.title("Риски и блокировки",help=RULES)
    persons=db.readers()
    if not persons:
        st.info("Добавьте читателя в разделе «Читатели».")
        return
    with db.connect() as conn:
        stats={p["id"]:db._discipline(conn,p["id"],today) for p in persons}
    persons.sort(key=lambda p:(resume_text(stats[p["id"]])=="Разрешена",-stats[p["id"]]["total"],p["id"]))
    records=[dict(b,name=p["name"],rid=p["id"]) for p in persons for b in stats[p["id"]]["history"]]
    records.sort(key=lambda b:b["start"],reverse=True)
    active=[b for b in records if b["end"] is None or b["end"]>today]
    blocked=[{"Билет":p["id"],"Читатель":p["name"],"Ограничение":resume_text(stats[p["id"]]),
              "Основание":" / ".join(dict.fromkeys(b["reason"] for b in stats[p["id"]]["history"]
                                if not b["end"] or b["end"]>today)) or "Решение руководителя"}
             for p in persons if resume_text(stats[p["id"]])!="Разрешена"]
    waiting=[row for row in blocked if stats[row["Билет"]]["permanent"]]
    pending=[l for l in db.loans(True) if l["due"]<today.isoformat()]
    md.metrics("restrictions",[
        ("Заблокировано сейчас",len(blocked),blocked,"Каждый читатель с ограничением учтён один раз."),
        ("До беседы",len(waiting),waiting,"Бессрочные ограничения до решения руководителя."),
        ("Блокировок за всё время",len(records),lambda:history_rows(records,today),"Все события, включая завершённые."),
        ("Просрочено сейчас",len(pending),lambda:md.loans_table(pending),"Считаются книги, а не количество читателей.")])
    risk_lists(persons,stats,records,today)
    if director:
        st.subheader("Причины блокировок")
        period=st.radio("Какие блокировки показать",["Действующие","За всё время"],horizontal=True)
        data=active if period=="Действующие" else records
        if data:
            st.bar_chart(pd.Series([b["reason"] for b in data]).value_counts().rename("Блокировок"),height=190)
        else:
            st.info("Нет блокировок в выбранной группе.")
    st.subheader("Читательский билет")
    rid = ticket_picker(persons, "risks", "Читатель")
    if rid is None:
        st.caption("Выберите билет для просмотра истории ограничений и оценки риска.")
        return
    discipline_panel(db,rid,True,"risks")
    reader_actions(db, persons, rid, "risks")
    if director and stats[rid]["permanent"]:
        with st.form(f"decision_{rid}"):
            confirmed=st.checkbox("Беседа состоялась · "+ticket_label(next(p for p in persons if p["id"] == rid)), key=f"met_{rid}")
            note=st.text_area("Решение руководителя и основание",max_chars=500,key=f"decision_note_{rid}")
            if st.form_submit_button("Снять бессрочную блокировку",
                    help="После беседы запишет решение руководителя и начнёт новый цикл учёта просрочек."):
                change(lambda:db.release_after_meeting(rid,note,confirmed),lambda _:"Решение записано. Начался новый цикл учёта просрочек.")
    st.subheader("Прогноз просрочки по книгам на руках",help="Случайный лес оценивает риск пропуска срока по каждой открытой выдаче. События из учебного архива в обучение не входят.")
    current={x["id"]:x for x in db.loans(True) if x["reader_id"]==rid and x["due"]>=today.isoformat()}
    frame=pd.DataFrame([x for x in db.risk_features() if x["id"] in current])
    if not frame.empty and model is not None:
        scores=risk_values(model,frame,metrics["feature_columns"])
        st.metric("Наибольший риск просрочки",f"{max(scores):.1%}".replace(".",","))
        md.details("Наибольший риск просрочки",f"{max(scores):.1%}".replace(".",","),
                   [{"Выдача":i,"Книга":current[i]["title"],"Срок":current[i]["due"],"Риск":f"{v:.1%}".replace(".",",")}
                    for i,v in sorted(zip(frame.id,scores),key=lambda pair:-pair[1])],
                   "max_risk","Максимальная оценка модели среди выдач, срок которых ещё не прошёл.")
        st.dataframe(pd.DataFrame([{"Книга":current[i]["title"],"Срок":current[i]["due"],"Риск просрочки":f"{v:.1%}"} for i,v in zip(frame.id,scores)]),hide_index=True,use_container_width=True)
    else:
        st.caption("У читателя нет книг с предстоящим сроком возврата." if frame.empty else "Модель недоступна.")
    st.subheader("Сводка по читателям")
    st.dataframe(pd.DataFrame([{"Читатель":p["name"],"Просрочек":s["total"],"Блокировок":len(s["history"]),
        "Выдача":resume_text(s),"Невозврат через 30 дней":risk_text(s),"Выдач в расчёте":s["observed"]}
        for p in persons for s in [stats[p["id"]]]]),hide_index=True,use_container_width=True)




def readers(db):
    st.header("Читатели")
    records = db.readers()
    with db.connect() as conn:
        from datetime import datetime
        from zoneinfo import ZoneInfo
        day = datetime.now(ZoneInfo("Asia/Yakutsk")).date()
        for row in records:
            status = db._discipline(conn,row["id"],day)
            row["overdue"] = status["active"]
            row["late_total"] = status["total"]
            row["resume"] = resume_text(status)
            row["blocks"] = len(status["history"])
            row["risk30"] = risk_text(status)
    query = st.text_input("Имя, номер билета или контакт")
    show_table(match(records, query, ("name", "id", "details")), {"id":"Номер","name":"Читатель",
               "genre":"Любимые жанры","theme":"Любимые темы","open_count":"Книг на руках",
               "overdue":"Просрочено сейчас","late_total":"Нарушений всего","blocks":"Блокировок","risk30":"Риск 30 дней","resume":"Выдача"})
    visible = match(records, query, ("name", "id", "details"))
    if visible:
        with st.container(border=True):
            st.subheader("Формуляр и история чтения")
            rid = ticket_picker(visible, "card", "Читательский билет")
            if rid is not None:
                person = next(p for p in visible if p["id"] == rid)
                st.text(person["details"] or "Контакт не указан")
                discipline_panel(db, rid, True, "card")
                reader_actions(db, visible, rid, "card")
                show_table([l for l in db.loans() if l["reader_id"]==rid],
                           {"title":"Книга","issued":"Выдана","due":"Срок","returned":"Возврат","rating":"Оценка"})
    with st.expander("Добавить или изменить читателя"):
        chosen = st.selectbox("Карточка читателя", [None, *records],
                              format_func=lambda r: f"{r['name']} · №{r['id']}" if r else "Новый читатель")
        row = chosen or {}
        with st.form(f"reader_{row.get('id',0)}"):
            details = st.text_input("Телефон или почта для связи", value=row.get("details",""), max_chars=120)
            name = st.text_input("Имя или обозначение", value=row.get("name",""), max_chars=100)
            genre,theme = interests_grid(db,row,"staff")
            save = st.form_submit_button("Сохранить читателя", type="primary",
                    help="Сохранит данные в выбранном формуляре или создаст новый читательский билет.")
        if save:
            change(lambda: db.save_reader(row.get("id"), name, genre, theme, details), lambda _: "Карточка сохранена.")


def circulation(db, today):
    st.header("Выдачи и возвраты")
    action = st.radio("Операция", ("Выдать книгу","Принять возврат","Журнал"), horizontal=True)
    if action == "Выдать книгу":
        people = db.readers()
        if not people:
            st.info("Добавьте читателя.")
            return
        reader = st.selectbox("Читатель", people, format_func=lambda r: f"{r['name']} · №{r['id']}")
        status = db.discipline(reader["id"])
        if status["permanent"] or status["director"]:
            st.error("Выдача приостановлена. "+resume_text(status)+". Подробности в разделе «Риски и блокировки».")
            return
        if status["until"]:
            st.error(f"Выдача приостановлена. Получить книгу можно с {status['until']:%d.%m.%Y}.")
            return
        if status["active"]:
            st.warning(f"Просрочено сейчас — {status['active']}. Всего нарушений — {status['total']}.")
        with db.connect() as c:
            own={r[0] for r in c.execute("SELECT book_id FROM shelf WHERE reader_id=? AND state='Бронь' AND until_day>=?",(reader["id"],today.isoformat()))}
        available = [r for r in db.stock(today) if r["free"]>0 or r["id"] in own]
        available.sort(key=lambda b:b["id"] not in own)
        if not available:
            st.info("Нет свободных экземпляров.")
            return
        with st.form(f"issue_{reader['id']}"):
            book = st.selectbox("Книга", available,
                                format_func=lambda r: f"{r['title']} · {r['author']} · "+("Ваша бронь" if r['id'] in own else f"свободно {r['free']}"))
            days = st.number_input("Срок в днях", min_value=1, max_value=365, value=14)
            issue = st.form_submit_button("Зарегистрировать выдачу", type="primary",
                    help="Закрепит экземпляр за читателем и запишет дату возврата.")
        if issue:
            due = today + timedelta(days=days)
            change(lambda: db.issue(book["id"], reader["id"], today, due),
                   lambda number: f"Выдача №{number} оформлена. Вернуть до {due:%d.%m.%Y}.")
    elif action == "Принять возврат":
        loans = db.loans(open_only=True)
        if not loans:
            st.info("Открытых выдач нет.")
            return
        with st.form("return"):
            chosen = st.selectbox("Открытая выдача", loans,
                                  format_func=lambda row: f"№{row['id']} · {row['title']} · {row['reader']}")
            score = st.selectbox("Оценка книги", (None, 1, 2, 3, 4, 5),
                                 format_func=lambda value: str(value) if value else "Без оценки")
            returned = st.form_submit_button("Подтвердить возврат", type="primary",
                    help="Закроет выдачу и вернёт книгу в фонд. Если указана оценка, она сохранится.")
        if returned:
            change(lambda: db.return_book(chosen["id"], today, score), lambda _: f"Выдача №{chosen['id']} закрыта.")
    else:
        rows = db.loans(st.checkbox("Только открытые"))
        query = st.text_input("Книга, читатель или номер выдачи")
        show_table(match(rows, query, ("id","title","reader")), {"id":"Выдача","title":"Книга","reader":"Читатель",
                   "issued":"Выдана","due":"Срок","returned":"Возврат","rating":"Оценка"})


QUEUE_ORDERS = ("По сроку возврата", "По истории читателя", "По оценке модели")


def display_queue(frame, order, columns, limit, threshold):
    """Входные строки содержат номер выдачи, срок и признаки на день её оформления."""
    view = frame.copy()
    by, ascending = ["due", "id"], [True, True]
    columns = dict(columns)
    if order == "По истории читателя":
        known = view["prior_reader_known"]
        view["history"] = view["prior_reader_late"].div(known.where(known.gt(0))).fillna(0)
        by.insert(0, "history")
        ascending.insert(0, False)
        view["past"] = [f"{late} из {total}" if total else "Нет истории"
                        for late, total in zip(view["prior_reader_late"], known)]
        columns["past"] = "Прошлые просрочки"
        st.caption("Выше в списке читатели с большей долей просрочек среди известных прошлых выдач. "
                   "Без истории доля для сортировки равна нулю.")
    elif order == "По оценке модели":
        by.insert(0, "risk")
        ascending.insert(0, False)
        columns["score"] = "Оценка модели"
        view["score"] = view["risk"].map(lambda x: f"{x:.1%}".replace(".", ",") if pd.notna(x) else "—")
        if st.checkbox("Только от рабочего порога"):
            view = view[view["risk"].ge(threshold)]
        st.caption("Выше в списке выдачи с большей оценкой случайного леса.")
    else:
        st.caption("Сначала ближайший срок. При совпадении срока первым идёт меньший номер выдачи.")
    view = view.sort_values(by, ascending=ascending).head(limit)
    if view.empty:
        st.info("Подходящих выдач нет.")
        return
    view["due"] = pd.to_datetime(view["due"]).dt.strftime("%d.%m.%Y")
    st.dataframe(view[list(columns)].rename(columns=columns), hide_index=True, use_container_width=True)


def reminders(db, today, model, metrics, risk_values):
    st.header("Напоминания")
    rows = db.loans(open_only=True)
    day = today.isoformat()
    overdue = [row for row in rows if row["due"] < day]
    ahead = [row for row in rows if row["due"] >= day]
    st.subheader("Просроченные выдачи")
    if overdue:
        for row in overdue:
            row["overdue"] = (today - date.fromisoformat(row["due"])).days
        show_table(sorted(overdue, key=lambda row: row["due"]), {"id":"Выдача","title":"Книга","reader":"Читатель",
                  "due":"Срок","overdue":"Дней просрочки"})
    else:
        st.info("Просроченных выдач нет.")
    st.subheader("Действующие выдачи")
    if not ahead:
        st.info("Действующих выдач пока нет.")
        return
    options = QUEUE_ORDERS if model is not None else QUEUE_ORDERS[:2]
    order = st.selectbox("Порядок очереди", options)
    frame = pd.DataFrame(ahead)
    if order != "По сроку возврата":
        features = pd.DataFrame(db.risk_features())
        if order == "По оценке модели" and not features.empty:
            features["risk"] = risk_values(model, features, metrics["feature_columns"])
        # Возврат из другого сеанса мог закрыть выдачу между двумя чтениями.
        if features.empty:
            st.info("Открытых выдач для расчёта уже нет.")
            return
        frame = frame.merge(features, on="id", how="inner")
    display_queue(frame, order, {"id":"Выдача","title":"Книга","reader":"Читатель","due":"Срок"},
                  len(frame), metrics.get("threshold", 0.5))
