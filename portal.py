"""Кабинеты и читательская витрина."""
from collections import Counter
import metric_details as md
from datetime import date, timedelta
from html import escape
import os
import math
import pandas as pd
import streamlit as st
from selection_model import matches, predict, errors, METHODS, ROOT
from staff_views import change, show_table, match, interests_grid, discipline_panel, ticket_picker, ticket_label, reader_actions

DIRECTOR = "Руководитель библиотеки"
STAFF = "Библиотекарь"
READER = "Читатель"
ADMIN = "Администратор"
MENUS = {
    ADMIN: ["Доступ","Личный кабинет"],
    DIRECTOR: ["Обзор фонда","Контроль работы","Спрос и закупки","Посетители","Спрос на книги","Доступ","Объявления","Оценка модели","Главная","Выдачи","Читатели","Каталог","Работа с долгами","Риски и блокировки","Подбор книг","Напоминания","Брони","Личный кабинет"],
    STAFF: ["Главная","Посетители","Спрос на книги","Выдачи","Брони","Подбор книг","Читатели","Каталог","Работа с долгами","Риски и блокировки","Напоминания","Личный кабинет"],
    READER: ["Для вас","Найти книгу","Моя полка","Мои интересы","Личный кабинет"],
}


def design():
    st.markdown("""<style>
    .stApp :is([data-testid=stButton],[data-testid=stDownloadButton],[data-testid=stFormSubmitButton]) button:not(:disabled):is(:hover,:focus-visible){
        outline:2px solid #65ecdb!important;outline-offset:1px;filter:brightness(1.17);
        box-shadow:0 0 15px #23c9c336!important;cursor:pointer}
    [data-testid=stTooltipContent]{font-size:15px;line-height:1.45;max-width:min(330px,85vw);white-space:normal}
    .stApp{background:radial-gradient(ellipse at 85% 0%,#13314c,transparent 52%),#08121f;color:#eef6ff}
    [data-testid=stHeader]{background:transparent}
    [data-testid=stSidebar]{background:#0b192a;border-right:1px solid #264359}
    [data-testid=stMainBlockContainer]{padding-top:3rem;max-width:1550px}
    [data-testid=stMetric]{background:linear-gradient(115deg,#112439,#102034);border:1px solid #28485e;border-radius:16px;padding:15px}
    [data-testid=stMetricValue]{color:#70edda;font-weight:650}
    [data-testid=stSidebar] [role=radiogroup] label{padding:7px 10px;width:100%;border-radius:8px}
    [data-testid=stSidebar] [role=radiogroup] label:has(input:checked){background:#174054;color:#85f8dd}
    .mast{padding:16px 25px;background:linear-gradient(112deg,#133546,#172747 76%,#302e59);border:1px solid #2f5268;border-radius:20px;margin:6px 0 18px}
    .mast b{font-size:clamp(23px,3vw,39px);line-height:1.15;display:block;margin:10px 0}
    .mast span{color:#72ecdb;letter-spacing:2px;font-size:12px}
    [data-testid=stSidebar] [role=radiogroup] {gap:0}
    .brand{font-size:13px;font-weight:750;color:#6ce4d6;letter-spacing:3px;margin:12px 0}
    .jacket{display:flex;flex-direction:column;justify-content:space-between;border-radius:4px 14px 14px 4px;
    box-shadow:inset 7px 0 #0002,inset 9px 0 #ffffff20,0 12px 22px #0002;min-height:218px;padding:18px 19px;color:#fff;overflow:hidden}
    .jacket strong{font:700 clamp(17px,1.52vw,25px)/1.13 Georgia;overflow-wrap:anywhere}
    .jacket small{font-size:12px;letter-spacing:1px;color:#fff}
    .page{background:#f6f1e7;color:#201f25;padding:6% 9%;white-space:pre-line;font:21px/1.65 Georgia;border-radius:8px}
    .stApp :is(h1,h2,h3,h4,label,p,[data-testid=stText],[data-testid=stMetricLabel],summary){color:#eaf4ff!important}
    .stApp [data-testid=stCaptionContainer] p{color:#b4cbe0!important}
    .stApp [data-testid=stSidebar] [role=radiogroup] label:has(input:checked) p{color:#71f6d5!important}
    .stApp :is([data-testid=stBaseButton-secondary],[data-testid=stBaseButton-secondaryFormSubmit], [data-testid=stDownloadButton] button:not([data-testid=stBaseButton-primary])){background:#193850!important;color:#eff8ff!important;border:1px solid #3b6780!important}
    .stApp :is([data-testid=stBaseButton-primary],[data-testid=stBaseButton-primaryFormSubmit]){background:#087567!important;border:1px solid #54dccc!important}
    .stApp [data-baseweb=select]>div,.stApp [data-baseweb=input],.stApp [data-baseweb=base-input],.stApp input,.stApp textarea{background:#13293c!important;color:#eafaff!important;-webkit-text-fill-color:#eafaff!important}
    .stApp [data-baseweb=select] svg,.stApp [data-baseweb=input] svg {fill:#8ee8db}
    .stApp [data-testid=stHeader]{background:transparent}
    .stApp [data-testid=stSidebar] [role=radiogroup] label{padding:3px 8px}
    .stApp [data-testid=stSidebarUserContent]{padding-top:2rem}
    .stApp [data-testid=stMainBlockContainer]{padding-top:2.6rem}
    .stApp [data-testid=stAlert] {background:#142c40}
    .stApp [data-testid=stAlert] p{color:#e2f2ff!important}
    .stApp [data-testid=stVerticalBlock]{gap:0.72rem}
    .stApp [data-testid=stMetric]{padding:10px 14px}
    .stApp [data-testid=stMetricValue]{font-size:1.75rem}
    .stApp [data-testid=stHeader] [data-testid=stDecoration]{background:linear-gradient(90deg,#35d5b9,#597fec)}
    .stApp [data-testid=stFileUploaderDropzone]{background:#153145}
    .stApp [data-testid=stFileUploaderDropzone] button{background:#173952;color:white}
    .stApp [data-testid=stMarkdownContainer] a{color:#7ee9ff}
    </style>""",unsafe_allow_html=True)


def chart_top(rows,books,personal=False):
    if not rows:
        st.info("Рейтинг появится после первой выдачи.")
        return
    by_id={b["id"]:b for b in books}
    for col,title,field in zip(st.columns(2),["Книги по числу выдач","Жанры по числу выдач"],["title","genre"]):
        col.subheader(title)
        counts=Counter(by_id[x["book_id"]][field] or "Без жанра" for x in rows)
        for pos,(label,n) in enumerate(counts.most_common(5)):
            col.progress(n/max(counts.values()),text=f"{label} · {n}")
            def ranking():
                selected=[l for l in rows if (by_id[l["book_id"]][field] or "Без жанра")==label]
                if not personal:
                    return md.loans_table(selected)
                tally=Counter((l["title"],l["issued"][:7]) for l in selected)
                return [{"Книга":k[0],"Месяц":k[1],"Выдач":v} for k,v in tally.most_common()]
            md.details(label,n,ranking,f"chart_{field}_{pos}",
                       "Количество выдач по книгам и месяцам." if personal else "Выдачи за выбранный период.",col)


def overview(db,today):
    st.title("Обзор фонда")
    books=db.stock(today)
    loans=db.loans()
    active=[l for l in loans if not l["returned"]]
    md.metrics("stock",[
        ("Экземпляров",sum(b["copies"] for b in books),lambda:md.stock_table(books,"copies"),
         "Количество экземпляров по названиям. Фонд складывается из свободных, выданных и забронированных книг."),
        ("Свободно",sum(b["free"] for b in books),lambda:md.stock_table(books,"free"),
         "В наличии после вычета выданных книг и действующих броней. Сложите столбец «Свободно»."),
        ("На руках",len(active),lambda:md.loans_table(active),"Все книги, возврат которых пока не зарегистрирован."),
        ("В брони",sum(b["held"] for b in books),lambda:md.reservations(db,today),"Действующие брони, включая последний день хранения.")])
    label=st.radio("Статистика выдач",["Всё время","30 дней","90 дней"],horizontal=True)
    period="Вся история выдач."
    if label!="Всё время":
        first=today-timedelta(days=int(label.split()[0])-1)
        loans=[l for l in loans if first.isoformat()<=l["issued"]<=today.isoformat()]
        period=f"С {first:%d.%m.%Y} по {today:%d.%m.%Y} включительно."
    late=[dict(l,days=(today-date.fromisoformat(l["due"])).days) for l in active if l["due"]<today.isoformat()]
    md.metrics("stats",[
        ("Выдано за период",len(loans),lambda:md.loans_table(loans),period+" Одна строка на выдачу, включая возвращённые книги."),
        ("Брали книги",len({l["reader_id"] for l in loans}),lambda:md.borrowers(loans),period+" Каждый читатель учтён один раз."),
        ("Просрочено сейчас",len(late),lambda:md.loans_table(sorted(late,key=lambda l:l["due"])),
         f"Невозвращённые книги со сроком до {today:%d.%m.%Y}. Учитываются выдачи за всё время.")])
    if label!="Всё время":
        st.caption("Период ограничивает выдачи, читателей и графики. Текущие остатки и долги показаны на сегодня.")
    if loans:
        mode=st.radio("Отчёт",["Книги и жанры","Выдачи по месяцам"],horizontal=True)
        if mode=="Книги и жанры":
            chart_top(loans,books)
        else:
            from matplotlib.figure import Figure
            df=pd.DataFrame(loans)
            months=df.groupby(df.issued.str[:7]).size().sort_index()
            fig=Figure(figsize=(11,3.8),facecolor="#102034",layout="constrained")
            ax=fig.subplots()
            ax.set_facecolor("#102034")
            bars=ax.bar(months.index,months.values,color="#57dfcc",width=.58)
            ax.bar_label(bars,padding=6,color="white",fontsize=13)
            ax.set_ylim(0,months.max()*1.23)
            ax.tick_params(colors="#b9d1e8",axis="x",labelrotation=25 if len(months)>9 else 0)
            ax.set_yticks([])
            ax.spines[:].set_visible(False)
            ax.set_title("Количество выдач по месяцам",loc="left",color="white",fontsize=16)
            st.pyplot(fig)
            month=st.selectbox("Показать выдачи за месяц",months.index.tolist(),index=len(months)-1)
            md.details("Выдачи за месяц",int(months[month]),
                       lambda:md.loans_table([l for l in loans if l["issued"][:7]==month]),
                       "month",month+" · "+period)
            st.download_button("Выгрузить статистику",months.rename("Выдачи").rename_axis("Месяц").to_csv().encode("utf-8-sig"),"months.csv",
                    help="Скачает таблицу выдач по месяцам за выбранный период в формате CSV.")
    st.subheader("Проверка подбора после возврата")
    live=pd.DataFrame([x for x in db.ratings() if x["model"] is not None])
    if live.empty:
        st.info("Пока нет оценённых возвратов с сохранённым прогнозом. Выдайте книгу через «Подбор книг» и укажите оценку при возврате.")
    else:
        st.write(f"Оценённых выдач через подбор — {len(live)}. Средний квадрат ошибки, меньше лучше.")
        md.details("Оценённые выдачи",len(live),lambda:live.rename(columns={"model":"Модель","liked":"Оценка 4 или 5","book_id":"Книга","reader_id":"Билет"}),"rated","Оценённые возвраты с сохранённым прогнозом.")
        st.dataframe(pd.Series(errors(live),name="Ошибка").round(3))
        st.caption("Только выбранные книги с оценкой. Эти данные не показывают эффект по всем предложенным книгам.")


def access(db,user):
    st.title("Управление доступом")
    accounts=db.rows("SELECT login,role,reader_id FROM access ORDER BY role")
    admin=db.identity(user)["role"]==ADMIN
    if not admin:
        accounts=[x for x in accounts if x["role"] in (STAFF,READER)]
    show_table(accounts,{"login":"Логин","role":"Роль","reader_id":"Билет"})
    if admin:
        st.caption("Администратор создаёт учётные записи, назначает новые пароли и отзывает доступ. Для отчётов нужен отдельный логин руководителя.")
        if not any(x["role"]==DIRECTOR for x in accounts):
            st.info("Создайте отдельную учётную запись руководителя библиотеки.")
        if os.environ.get("LIBRARY_EMPTY")!="1" and not any(x["role"] in (STAFF,READER) for x in accounts) and db.readers():
            with st.expander("Быстрая настройка для демонстрации"):
                st.write("Создайте два входа для демонстрации. Читатель получит доступ к первому свободному учебному билету.")
                with st.form("demo",clear_on_submit=True):
                    first=st.text_input("Пароль для librarian",type="password",max_chars=128)
                    second=st.text_input("Пароль для reader",type="password",max_chars=128)
                    if st.form_submit_button("Добавить две роли",
                            help="Создаст учебные учётные записи библиотекаря и читателя."):
                        if len(first)<10 or len(second)<10 or first==second or user in ("librarian","reader"):
                            st.error("Нужны два разных пароля от 10 символов и свободные логины librarian и reader.")
                        else:
                            try:
                                db.manage(user,"librarian",first,STAFF)
                                db.manage(user,"reader",second,READER,db.readers()[0]["id"])
                                st.session_state["staff_message"]="Доступ создан. Выйдите и войдите как librarian или reader."
                                st.rerun()
                            except ValueError as exc:
                                st.error(str(exc))
        st.subheader("Новая учётная запись")
        role=st.radio("Назначить роль",[DIRECTOR,STAFF,READER],horizontal=True)
        people=[p for p in db.readers() if p["id"] not in {x["reader_id"] for x in accounts}]
        reader=None
        if role==READER:
            if people:
                reader=st.selectbox("Связать с билетом",people,format_func=lambda r:f"№{r['id']} · {r['name']}")["id"]
            else:
                st.info("Сначала добавьте читателя в разделе «Читатели».")
        with st.form("create",clear_on_submit=True):
            login=st.text_input("Логин",max_chars=64)
            pw=st.text_input("Пароль от 10 символов",type="password",max_chars=128)
            if st.form_submit_button("Создать доступ",type="primary",disabled=role==READER and reader is None,
                    help="Создаст учётную запись с выбранной ролью."):
                change(lambda: db.manage(user,login,pw,role,reader),lambda _:"Учётная запись создана.")
    else:
        st.caption("Вы можете сбросить пароль читателя или библиотекаря. Созданием и отзывом доступа управляет администратор.")
    others=[x["login"] for x in accounts if x["login"]!=user]
    if others:
        with st.expander("Сменить пароль или отозвать доступ" if admin else "Сменить пароль"):
            name=st.selectbox("Учётная запись",others)
            st.caption("Передайте временный пароль только владельцу выбранной записи. При входе ему потребуется дважды ввести собственный новый пароль.")
            with st.form("password_"+name,clear_on_submit=True):
                new=st.text_input("Временный пароль от 10 символов",type="password",max_chars=128)
                if st.form_submit_button("Сбросить пароль",
                        help="Выдаст выбранному пользователю временный пароль. При входе его потребуется заменить."):
                    change(lambda:db.manage(user,name,new),lambda _:f"Для {name} установлен временный пароль. Старые сеансы завершены.")
            if admin and st.checkbox(f"Подтверждаю отзыв доступа для {name}"):
                if st.button("Отозвать доступ",
                        help="Закроет вход на портал для выбранной учётной записи. Формуляр читателя сохранится."):
                    change(lambda:db.manage(user,name),lambda _:"Доступ отозван. Формуляр сохранён.")


def news(db,today,editor=False):
    if editor:
        st.title("Объявления")
        with st.form("news",clear_on_submit=True):
            title=st.text_input("Заголовок",max_chars=85)
            text=st.text_area("Текст",max_chars=600)
            until=st.date_input("Показывать до",value=today+timedelta(days=14),min_value=today)
            if st.form_submit_button("Опубликовать на витрине",
                    help="Покажет объявление читателям в разделе «Для вас»."):
                if title.strip() and text.strip():
                    with db.connect(True) as c:
                        c.execute("INSERT INTO news(title,body,expires) VALUES (?,?,?)",(title,text,until.isoformat()))
                    st.rerun()
                else:st.warning("Заполните заголовок и текст.")
    for item in db.rows("SELECT * FROM news ORDER BY id DESC"):
        if item["expires"]>=today.isoformat():
            with st.container(border=True):
                st.subheader(item["title"])
                st.text(item["body"])
                if editor and st.button("Снять с витрины",key=f"n{item['id']}",
                        help="Скроет объявление от читателей."):
                    with db.connect(True) as c:c.execute("DELETE FROM news WHERE id=?",(item["id"],))
                    st.rerun()


def jacket(b,entry):
    if entry.get("cover"):
        st.image(entry["cover"],width=166)
        return
    colors=["#175a74","#354783","#88404d","#205c52","#794724","#593d82"]
    color=colors[b["id"]%len(colors)]
    st.markdown(f"""<div class="jacket" style="background:linear-gradient(145deg,{color},#0b1429)">
    <small>{escape(b["genre"].upper()[:25])}　/　{b["id"]:03d}</small>
    <strong>{escape(b["title"])}</strong><small>{escape(b["author"])}</small></div>""",unsafe_allow_html=True)


def edition_editor(db):
    with st.expander("Аннотация, обложка и отрывок"):
        books=db.books()
        if not books:return
        b=st.selectbox("Выберите издание",books,format_func=lambda b:f"{b['title']} · №{b['id']}")
        with db.connect() as c:
            old=dict(c.execute("SELECT * FROM editions WHERE book_id=?",(b["id"],)).fetchone() or {})
        with st.form(f"edition{b['id']}"):
            desc=st.text_area("Аннотация",old.get("description",""),max_chars=1400)
            sample=st.text_area("Разрешённый фрагмент для чтения",old.get("sample",""),max_chars=14000)
            source=st.text_input("Источник фрагмента",old.get("source",""),max_chars=420)
            cover=st.file_uploader("Обложка JPG или PNG до 2 МБ",type=["jpg","jpeg","png"])
            if st.form_submit_button("Сохранить оформление",
                    help="Сохранит аннотацию, обложку и фрагмент для пробного чтения."):
                image=old.get("cover")
                if cover:
                    from PIL import Image
                    try:
                        if cover.size>2000000:raise ValueError()
                        img=Image.open(cover)
                        if img.format not in ("JPEG","PNG") or img.width*img.height>12000000:raise ValueError()
                        img.verify()
                        image=cover.getvalue()
                    except (ValueError,OSError,Image.DecompressionBombError):
                        st.error("Выберите корректное изображение до 2 МБ и 12 мегапикселей.")
                        return
                with db.connect(True) as c:
                    c.execute("INSERT OR REPLACE INTO editions VALUES (?,?,?,?,?)",(b["id"],desc,sample,image,source))
                st.success("Оформление сохранено.")


def parts(text):
    pages=[]
    while text:
        end=min(len(text),max(1000,math.ceil(len(text)/(10-len(pages)))))
        if end<len(text) and len(pages)<9:end=max(end-80,text.rfind(" ",end-80,end+1))
        pages.append(text[:end].strip())
        text=text[end:].strip()
    return pages


# Ссылки на ознакомительные страницы. Тексты издателей остаются у источника.
READING = {
    ('Евгений Онегин', 'Александр Пушкин'): ('Как меняется смысл писем Татьяны и Онегина, когда их роли меняются местами?', 'https://www.litres.ru/book/aleksandr-pushkin/evgeniy-onegin-72098089/chitat-onlayn/'),
    ('Мастер и Маргарита', 'Михаил Булгаков'): ('Сравните, как ведут себя москвичи при встрече с Воландом. Что о каждом из них говорит первое желание?', 'https://www.litres.ru/book/mihail-bulgakov/master-i-margarita-74182066/chitat-onlayn/'),
    ('Собачье сердце', 'Михаил Булгаков'): ('Профессор берётся изменить природу живого существа. Где для него заканчивается эксперимент и начинается ответственность?', 'https://www.litres.ru/book/mihail-bulgakov/sobache-serdce-74184826/chitat-onlayn/'),
    ('Тихий Дон', 'Михаил Шолохов'): ('Понаблюдайте за Григорием дома и на войне. В какие моменты верность семье и верность товарищам требуют разных решений?', 'https://www.litres.ru/book/mihail-sholohov/tihiy-don-9361839/chitat-onlayn/'),
    ('Как закалялась сталь', 'Николай Островский'): ('Что помогает Павлу Корчагину продолжать работу, когда привычное дело становится ему недоступно?', 'https://www.litres.ru/book/nikolay-ostrovskiy/kak-zakalyalas-stal-73982377/chitat-onlayn/'),
    ('Доктор Живаго', 'Борис Пастернак'): ('Как меняется восприятие исторических событий, когда на них смотрит врач и поэт?', 'https://www.litres.ru/book/boris-pasternak/doktor-zhivago-134194/chitat-onlayn/'),
    ('Архипелаг ГУЛАГ', 'Александр Солженицын'): ('Как автор соединяет собственный опыт со свидетельствами других заключённых?', 'https://www.litres.ru/book/aleksandr-isaevich-solzhenicyn/arhipelag-gulag-23948492/chitat-onlayn/'),
    ('Один день Ивана Денисовича', 'Александр Солженицын'): ('Проследите, из каких небольших удач складывается день Шухова. Что значит для него хорошо выполнить работу?', 'https://www.litres.ru/book/aleksandr-isaevich-solzhenicyn/odin-den-ivana-denisovicha-68074832/chitat-onlayn/'),
    ('Мы', 'Евгений Замятин'): ('В первых записях Д-503 почти всё объясняет числами. Где его привычный язык впервые даёт сбой?', 'https://www.litres.ru/book/evgeniy-zamyatin/my-72213355/chitat-onlayn/'),
    ('Пикник на обочине', 'Аркадий и Борис Стругацкие'): ('У Зоны свои правила, которые приходится узнавать на ходу. Чего Рэдрик боится сильнее, чем опасностей самой Зоны?', 'https://www.litres.ru/book/arkadiy-i-boris-strugackie/piknik-na-obochine-127607/chitat-onlayn/'),
    ('Трудно быть богом', 'Аркадий и Борис Стругацкие'): ('Румата способен спасти тех, кто рядом с ним. В какой момент помощь одному человеку становится вмешательством в историю?', 'https://www.litres.ru/book/arkadiy-i-boris-strugackie/trudno-byt-bogom-127578/chitat-onlayn/'),
    ('Понедельник начинается в субботу', 'Аркадий и Борис Стругацкие'): ('Как герои сочетают чудеса и самую обычную работу в институте? Вспомните, почему им так не хочется уходить домой.', 'https://www.litres.ru/book/arkadiy-i-boris-strugackie/ponedelnik-nachinaetsya-v-subbotu-121724/chitat-onlayn/'),
    ('Солярис', 'Станислав Лем'): ('Учёные пытаются понять океан Соляриса. Что в итоге им приходится узнать о самих себе?', 'https://www.litres.ru/book/stanislav-lem/solyaris-131925/chitat-onlayn/'),
    ('451 градус по Фаренгейту', 'Рэй Брэдбери'): ('Обратите внимание на вопросы Клариссы. Почему Монтэгу так трудно ответить на самые простые из них?', 'https://www.litres.ru/book/rey-bredberi/fahrenheit-451-451-gradus-po-farengeytu-71703643/chitat-onlayn/'),
    ('Марсианские хроники', 'Рэй Брэдбери'): ('Что земляне переносят на Марс вместе с привычками и названиями родных городов?', 'https://www.litres.ru/book/rey-bredberi/marsianskie-hroniki-127506/chitat-onlayn/'),
    ('Дюна', 'Фрэнк Герберт'): ('Почему один и тот же жест с водой может показаться чужаку оскорблением, а жителю пустыни — проявлением уважения?', 'https://www.litres.ru/book/frenk-gerbert/duna-55339991/chitat-onlayn/'),
    ('1984', 'Джордж Оруэлл'): ('Как меняется память о прошлом, если любую старую газетную статью можно переписать?', 'https://www.litres.ru/book/dzhordzh-oruell/1984-63422937/chitat-onlayn/'),
    ('Скотный двор', 'Джордж Оруэлл'): ('Проследите за надписями на стене амбара. Как небольшая правка меняет правило для всех обитателей фермы?', 'https://www.litres.ru/book/dzhordzh-oruell/skotnyy-dvor-63765952/chitat-onlayn/'),
    ('О дивный новый мир', 'Олдос Хаксли'): ('Чем герои готовы пожертвовать ради спокойствия, если их желания определяют с детства?', 'https://www.litres.ru/book/oldos-leonard-haksli/o-divnyi-novyi-mir-brave-new-world-adaptirovannaia-kn-74179638/chitat-onlayn/'),
    ('Игра Эндера', 'Орсон Скотт Кард'): ('Наблюдайте за тем, как Эндер командует другими детьми. Что он узнаёт о противнике, пытаясь его понять?', 'https://www.litres.ru/book/orson-skott-kard/igra-endera-122405/chitat-onlayn/'),
    ('Нейромант', 'Уильям Гибсон'): ('Кейс умеет свободно перемещаться по сети. От чего зависит его свобода за пределами киберпространства?', 'https://www.litres.ru/book/uilyam-gibson/neyromant-8738832/chitat-onlayn/'),
    ('Левая рука тьмы', 'Урсула Ле Гуин'): ('Посланнику приходится пересматривать привычные представления о людях. Как совместное путешествие меняет его суждения?', 'https://www.penguinrandomhouse.com/books/342990/the-left-hand-of-darkness-by-ursula-k-le-guin-with-a-new-foreword-by-david-mitchell-and-a-new-afterword-by-charlie-jane-anders/9780441007318/'),
    ('Автостопом по Галактике', 'Дуглас Адамс'): ('Что точнее описывает нелепость происходящего с Артуром — сам рассказ или деловой тон путеводителя?', 'https://www.litres.ru/book/duglas-adams/avtostopom-po-galaktike-restoran-u-konca-vselennoy-166312/chitat-onlayn/'),
    ('Марсианин', 'Энди Вейер'): ('Как Марк разбивает задачу выживания на отдельные расчёты? Попробуйте найти уязвимое место в одном из его планов.', 'https://www.litres.ru/book/endi-veyer/marsianin-8348342/chitat-onlayn/'),
    ('Убийство в Восточном экспрессе', 'Агата Кристи'): ('Составьте собственную хронологию ночи в поезде. Какие показания пассажиров невозможно согласовать между собой?', 'https://www.litres.ru/book/agata-kristi/ubiistvo-v-vostochnom-ekspresse-murder-on-the-orient-express-74179708/chitat-onlayn/'),
    ('И никого не стало', 'Агата Кристи'): ('Что меняется в поведении гостей, когда оказывается, что покинуть остров нельзя?', 'https://www.litres.ru/book/agata-kristi/i-nikogo-ne-stalo-and-there-were-none-adaptirovannaia-kniga-n-74179703/chitat-onlayn/'),
    ('Собака Баскервилей', 'Артур Конан Дойл'): ('Отделите наблюдения Ватсона на болотах от местных преданий. Какие детали требуют объяснения независимо от легенды?', 'https://www.litres.ru/book/arthur-konan-doyle/sobaka-baskerviley-73800878/chitat-onlayn/'),
    ('Этюд в багровых тонах', 'Артур Конан Дойл'): ('Какие выводы о Холмсе Ватсон делает в начале знакомства? Сравните их с тем, как сам Холмс изучает людей.', 'https://www.litres.ru/book/arthur-konan-doyle/krasnoe-po-belomu-etud-v-bagrovyh-tonah-73801113/chitat-onlayn/'),
    ('Знак четырёх', 'Артур Конан Дойл'): ('Проследите путь одной вещи из далёкого прошлого в лондонский дом. Кто считает себя её законным владельцем?', 'https://www.litres.ru/book/arthur-konan-doyle/znak-chetyreh-73982317/chitat-onlayn/'),
    ('Имя розы', 'Умберто Эко'): ('Как устройство монастырской библиотеки связано с тем, кто может получить доступ к знаниям?', 'https://www.litres.ru/book/umberto-eko/imya-rozy-120303/chitat-onlayn/'),
    ('Девушка с татуировкой дракона', 'Стиг Ларссон'): ('Какие детали старых фотографий помогают восстановить ход событий на острове?', 'https://www.litres.ru/book/stig-larsson/devushka-s-tatuirovkoy-drakona-9825426/chitat-onlayn/'),
    ('Молчание ягнят', 'Томас Харрис'): ('Обратите внимание на разговоры Кларисы с Лектером. Какую цену ей приходится платить за каждую подсказку?', 'https://www.litres.ru/book/tomas-harris/molchanie-yagnyat-125704/chitat-onlayn/'),
    ('Властелин колец. Братство Кольца', 'Джон Р. Р. Толкин'): ('Почему такой разной группе путешественников приходится доверить судьбу похода самому неприметному участнику?', 'https://www.litres.ru/book/dzhon-tolkin/bratstvo-kolca-147165/chitat-onlayn/'),
    ('Хоббит, или Туда и обратно', 'Джон Р. Р. Толкин'): ('В какой момент Бильбо начинает сам находить выход из опасных ситуаций, удивляя спутников?', 'https://www.litres.ru/book/dzhon-tolkin/hobbit-ili-tuda-i-obratno-122257/chitat-onlayn/'),
    ('Гарри Поттер и философский камень', 'Джоан Роулинг'): ('Какие решения Гарри принимает сам, когда окружающие уже составили о нём мнение по одной фамилии?', 'https://cdn.azbooka.ru/fg/4809f908-bc1a-4276-bd57-9c6fd18d25ad.pdf'),
    ('Гарри Поттер и Тайная комната', 'Джоан Роулинг'): ('Как слухи о Тайной комнате меняют отношения между учениками и кому становится труднее доверять?', 'https://cdn.azbooka.ru/fg/dfa81a41-3bb4-43d9-a77d-d2abc2e004b6.pdf'),
    ('Последнее желание', 'Анджей Сапковский'): ('Сравните поступки людей и чудовищ в разных историях. Как Геральт решает, кого ему следует защищать?', 'https://www.litres.ru/book/andzhey-sapkovskiy/poslednee-zhelanie-19487529/chitat-onlayn/'),
    ('Игра престолов', 'Джордж Мартин'): ('Проследите за одним событием глазами представителей разных домов. Почему каждый уверен в своей правоте?', 'https://www.litres.ru/book/dzhordzh-r-r-martin-45006/igra-prestolov-248812/chitat-onlayn/'),
    ('Лев, колдунья и платяной шкаф', 'Клайв Льюис'): ('Как меняется отношение детей к Нарнии после того, как первые впечатления сменяются ответственностью за друзей?', 'https://www.litres.ru/book/klayv-luis/lev-koldunya-i-platyanoy-shkaf-123230/chitat-onlayn/'),
    ('Маленький принц', 'Антуан де Сент-Экзюпери'): ('Почему взрослые на разных планетах заняты такими важными делами и при этом кажутся одинокими?', 'https://www.litres.ru/book/antuan-de-sent-ekzuperi/malenkiy-princ-9815607/chitat-onlayn/'),
    ('Малыш и Карлсон, который живёт на крыше', 'Астрид Линдгрен'): ('Вспомните проделку Карлсона и посмотрите на неё глазами Малыша. Кому приходится отвечать за последствия?', 'https://www.litres.ru/book/astrid-lindgren/malysh-i-karlson-kotoryy-zhivet-na-kryshe-6283725/chitat-onlayn/'),
    ('Пеппи Длинныйчулок', 'Астрид Линдгрен'): ('Какие привычные правила Пеппи заставляет взрослых объяснять заново?', 'https://www.litres.ru/book/astrid-lindgren/peppi-dlinnyychulok-poselyaetsya-na-ville-kurica-148050/chitat-onlayn/'),
    ('Винни-Пух и все-все-все', 'Алан Милн'): ('Как Пух и его друзья объясняют свои неудачи? Попробуйте пересказать одно приключение от лица Пятачка.', 'https://cdn.ast.ru/v2/AST000000000009099/read/full?logo_type=ast#features/'),
    ('Приключения Тома Сойера', 'Марк Твен'): ('Как Том меняет отношение других мальчишек к покраске забора, хотя сама работа остаётся прежней?', 'https://www.litres.ru/book/mark-twain/priklucheniya-toma-soyera-72476662/chitat-onlayn/'),
    ('Приключения Гекльберри Финна', 'Марк Твен'): ('Когда Геку приходится выбирать между усвоенными правилами и дружбой с Джимом, на что он опирается?', 'https://www.litres.ru/book/mark-twain/priklucheniya-geklberri-finna-73027082/chitat-onlayn/'),
    ('Старик Хоттабыч', 'Лазарь Лагин'): ('Почему искреннее желание Хоттабыча помочь Вольке так часто приводит к неожиданным неприятностям?', 'https://www.litres.ru/book/lazar-lagin/starik-hottabych-121752/chitat-onlayn/'),
    ('Денискины рассказы', 'Виктор Драгунский'): ('Вспомните случай, когда Дениска рассчитывал на один результат, а получил совсем другой. Что первым замечает читатель?', 'https://www.litres.ru/book/viktor-dragunskiy/deniskiny-rasskazy-617785/chitat-onlayn/'),
    ('Тимур и его команда', 'Аркадий Гайдар'): ('Как команде Тимура удаётся распределять работу и оставлять свою помощь в тайне?', 'https://www.litres.ru/book/arkadiy-gaydar/timur-i-ego-komanda-73801023/chitat-onlayn/'),
    ('Чук и Гек', 'Аркадий Гайдар'): ('Какой след в путешествии братьев оставляет одно потерянное сообщение?', 'https://www.litres.ru/book/arkadiy-gaydar/chuk-i-gek-64499751/chitat-onlayn/'),
    ('Волшебник Изумрудного города', 'Александр Волков'): ('В каких поступках спутников Элли уже видны качества, за которыми они отправились к волшебнику?', 'https://www.litres.ru/book/aleksandr-melentevich-volkov/volshebnik-izumrudnogo-goroda-141943/chitat-onlayn/'),
    ('Приключения Незнайки и его друзей', 'Николай Носов'): ('Почему Незнайке так трудно освоить новое занятие, даже когда рядом есть хороший учитель?', 'https://www.litres.ru/book/nikolay-nosov/priklucheniya-neznayki-i-ego-druzey-48611582/chitat-onlayn/'),
    ('Незнайка на Луне', 'Николай Носов'): ('Как через приключения коротышек автор объясняет работу денег, рекламы и рынка акций?', 'https://www.litres.ru/book/nikolay-nosov/neznayka-na-lune-72099673/chitat-onlayn/'),
    ('Конёк-Горбунок', 'Пётр Ершов'): ('В каких испытаниях Ивану помогает находчивость, а в каких всё решает верность Конька?', 'https://www.litres.ru/book/petr-ershov/konek-gorbunok-41963917/chitat-onlayn/'),
    ('Остров сокровищ', 'Роберт Льюис Стивенсон'): ('Какие поступки Сильвера мешают Джиму окончательно решить, можно ли ему доверять?', 'https://www.litres.ru/book/robert-luis-stivenson/ostrov-sokrovisch-72630757/chitat-onlayn/'),
    ('Три мушкетёра', 'Александр Дюма'): ('За что мушкетёры сначала собираются драться с д’Артаньяном и что вскоре делает их союзниками?', 'https://www.litres.ru/book/aleksandr-duma/tri-mushketera-72798818/chitat-onlayn/'),
    ('Граф Монте-Кристо', 'Александр Дюма'): ('Как Дантес проверяет, кто остался ему верен? Что происходит, когда его план затрагивает посторонних людей?', 'https://www.litres.ru/book/aleksandr-duma/graf-monte-kristo-72505861/chitat-onlayn/'),
    ('Робинзон Крузо', 'Даниель Дефо'): ('В каком порядке Робинзон обустраивает остров? Какие предметы с корабля оказываются особенно ценными?', 'https://www.litres.ru/book/daniel-defo/robinzon-kruzo-73800788/chitat-onlayn/'),
    ('Двадцать тысяч лье под водой', 'Жюль Верн'): ('Почему один и тот же подводный корабль даёт капитану Немо свободу, а его гостям кажется тюрьмой?', 'https://www.litres.ru/book/zhul-vern/dvadcat-tysyach-le-pod-vodoy-121781/chitat-onlayn/'),
    ('Дети капитана Гранта', 'Жюль Верн'): ('Как несколько уцелевших слов в записке определяют маршрут поисков и какие толкования оказываются ошибочными?', 'https://www.litres.ru/book/zhul-vern/deti-kapitana-granta-73797733/chitat-onlayn/'),
    ('Таинственный остров', 'Жюль Верн'): ('С чего начинает инженер Сайрес Смит, когда у колонистов почти нет инструментов?', 'https://www.litres.ru/book/zhul-vern/tainstvennyy-ostrov-73320508/chitat-onlayn/'),
    ('Белый клык', 'Джек Лондон'): ('Как Белый Клык учится различать угрозу и заботу после встреч с разными хозяевами?', 'https://www.litres.ru/book/dzhek-london/belyy-klyk-72578542/chitat-onlayn/'),
    ('Зов предков', 'Джек Лондон'): ('Какие навыки прежней жизни Бэка теряют смысл на Севере и чем их приходится заменить?', 'https://www.litres.ru/book/dzhek-london/zov-predkov-72716761/chitat-onlayn/'),
    ('Копи царя Соломона', 'Генри Райдер Хаггард'): ('Какие опасности на пути к копям можно предвидеть по карте и где героям приходится полагаться на проводников?', 'https://www.litres.ru/book/genri-haggard/kopi-carya-solomona-72697513/chitat-onlayn/'),
    ('Пётр Первый', 'Алексей Толстой'): ('Сравните взгляд Петра на перемены с тем, как их переживают люди из семьи Бровкиных.', 'https://www.litres.ru/book/aleksey-tolstoy-54277/petr-pervyy-kniga-1-72798359/chitat-onlayn/'),
    ('Чингисхан', 'Василий Ян'): ('Как вести о приближении монгольского войска меняют решения правителей и простых жителей?', 'https://www.litres.ru/book/vasiliy-yan/chingishan-141019/chitat-onlayn/'),
    ('Батый', 'Василий Ян'): ('Почему соседним городам трудно объединить усилия, даже когда им грозит общая опасность?', 'https://www.litres.ru/book/vasiliy-yan/batyy-141020/chitat-onlayn/'),
    ('Слово и дело', 'Валентин Пикуль'): ('Как при дворе Анны Иоанновны меняется цена случайно сказанного слова?', 'https://www.litres.ru/book/valentin-pikul/slovo-i-delo-kniga-pervaya-carica-prestrashnogo-zraku-tom-1-122535/chitat-onlayn/'),
    ('Фаворит', 'Валентин Пикуль'): ('Как личные отношения Екатерины и Потёмкина влияют на государственные решения?', 'https://www.litres.ru/book/valentin-pikul/favorit-kniga-pervaya-ego-imperatrica-tom-1-122509/chitat-onlayn/'),
    ('Август Четырнадцатого', 'Александр Солженицын'): ('Как одно военное решение выглядит в штабе и на передовой? Какой информации не хватает каждой стороне?', 'https://www.litres.ru/book/aleksandr-isaevich-solzhenicyn/avgust-chetyrnadcatogo-7343735/chitat-onlayn/'),
    ('Думай медленно... решай быстро', 'Даниэль Канеман'): ('Попробуйте сначала ответить на задачу интуитивно, а затем проверить расчёт. На каком шаге возникает ошибка?', 'https://www.litres.ru/book/daniel-kaneman/dumay-medlenno-reshay-bystro-6444517/chitat-onlayn/'),
    ('Психология влияния', 'Роберт Чалдини'): ('Вспомните покупку, на которую повлияли дефицит или мнение других людей. Что именно убедило вас согласиться?', 'https://www.litres.ru/book/robert-chaldini/psihologiya-vliyaniya-7-e-rasshirennoe-izdanie-6994167/chitat-onlayn/'),
    ('Эмоциональный интеллект', 'Дэниел Гоулман'): ('Как меняется исход разговора, если человек успевает распознать собственную эмоцию до резкого ответа?', 'https://www.litres.ru/book/deniel-goulman/emocionalnyy-intellekt-pochemu-on-mozhet-znachit-bolshe-che-5024477/chitat-onlayn/'),
    ('Человек в поисках смысла', 'Виктор Франкл'): ('Какие примеры Франкл приводит, когда говорит о возможности выбирать своё отношение к происходящему?', 'https://cdn.penguin.co.uk/dam-assets/books/9781846047879/9781846047879-sample.pdf'),
    ('Игры, в которые играют люди', 'Эрик Берн'): ('Обратите внимание на разговор, который каждый раз заканчивается одинаково. Какие роли берут на себя участники?', 'https://www.litres.ru/book/erik-bern/igry-v-kotorye-igraut-ludi-73470133/chitat-onlayn/'),
    ('Как перестать беспокоиться и начать жить', 'Дейл Карнеги'): ('Какие из приведённых приёмов помогают отделить решаемую сегодня задачу от тревоги о будущем?', 'https://www.litres.ru/book/deyl-karnegi/kak-perestat-bespokoitsya-i-nachat-zhit-21128756/chitat-onlayn/'),
    ('Атомные привычки', 'Джеймс Клир'): ('Как изменить обстановку, чтобы нужное действие было проще начать и повторить завтра?', 'https://www.litres.ru/book/dzheyms-klir/atomnye-privychki-kak-priobresti-horoshie-privychki-i-izbavit-48514275/chitat-onlayn/'),
    ('Поток. Психология оптимального переживания', 'Михай Чиксентмихайи'): ('Вспомните занятие, за которым вы теряли счёт времени. Как в нём сочетались сложность задачи и ваш опыт?', 'https://www.litres.ru/book/mihay-chiksentmihayi/potok-psihologiya-optimalnogo-perezhivaniya-4244565/chitat-onlayn/'),
    ('Совершенный код', 'Стив Макконнелл'): ('Какие решения при проектировании программы помогают другому человеку найти ошибку через полгода?', 'https://bhv.ru/wp-content/uploads/wpallimport/files/pdfki/view_1921_978-5-9909805-1-8.pdf'),
    ('Чистый код', 'Роберт Мартин'): ('Сравните два варианта функции. Насколько хорошо её имя и структура объясняют назначение без комментариев?', 'https://www.litres.ru/book/robert-s-martin/chistyy-kod-sozdanie-analiz-i-refaktoring-pdf-epub-70729888/chitat-onlayn/'),
    ('Грокаем алгоритмы', 'Адитья Бхаргава'): ('Попробуйте найти одно имя в телефонной книге двумя способами. Как изменится число шагов, если книга станет вдвое толще?', 'https://www.litres.ru/book/aditya-bhargava/grokaem-algoritmy-71518519/chitat-onlayn/'),
    ('Изучаем Python', 'Марк Лутц'): ('Что произойдёт с двумя переменными, если они указывают на один список и вы измените его содержимое?', 'https://www.litres.ru/book/mark-lutc/izuchaem-python-4-e-izdanie-24500334/chitat-onlayn/'),
    ('Python и анализ данных', 'Уэс Маккинни'): ('Как собрать из журнала выдач таблицу популярности книг? Обратите внимание на группировку строк и пропуски в данных.', 'https://www.litres.ru/book/ues-makkinni-10688670/python-i-analiz-dannyh-22805830/chitat-onlayn/'),
    ('PostgreSQL изнутри', 'Егор Рогов'): ('Как разные пользователи одновременно читают и меняют одну таблицу? Проследите, какие версии строк видит каждый.', 'https://www.litres.ru/book/egor-rogov/postgresql-16-iznutri-73756928/chitat-onlayn/'),
    ('Алгоритмы. Построение и анализ', 'Томас Кормен'): ('Как подобрать алгоритм, если входных данных станет в сто раз больше? Сравните затраты на время и память.', 'https://books.google.com/books?id=i-bUBQAAQBAJ&printsec=frontcover'),
    ('Искусство программирования. Том 1', 'Дональд Кнут'): ('Как выбор способа хранения данных меняет стоимость вставки, удаления и поиска элемента?', 'https://www.litres.ru/book/donald-e-knut/iskusstvo-programmirovaniya-tom-1-osnovnye-algoritmy-38842138/chitat-onlayn/'),
    ('Богатый папа, бедный папа', 'Роберт Кийосаки'): ('Как автор различает доход и денежный поток? Попробуйте проверить одно из его рассуждений на простом семейном бюджете.', 'https://www.litres.ru/book/robert-kiyosaki/bogatyy-papa-bednyy-papa-119256/chitat-onlayn/'),
    ('Капитал. Критика политической экономии', 'Карл Маркс'): ('Почему одну и ту же вещь можно рассматривать с точки зрения её полезности и возможности обмена?', 'https://www.litres.ru/book/karl-marks/kapital-kritika-politicheskoy-ekonomii-tom-i-26335624/chitat-onlayn/'),
    ('Чёрный лебедь', 'Нассим Талеб'): ('Вспомните событие, которое казалось очевидным только после того, как произошло. Что мешало предвидеть его заранее?', 'https://www.litres.ru/book/nassim-nikolas-taleb/chernyy-lebed-pod-znakom-nepredskazuemosti-4234345/chitat-onlayn/'),
    ('От нуля к единице', 'Питер Тиль'): ('Какая разница между расширением уже работающего дела и созданием продукта, у которого ещё нет готового рынка?', 'https://www.litres.ru/book/bleyk-masters/ot-nulya-k-edinice-kak-sozdat-startap-kotoryy-izmenit-budusc-8639319/chitat-onlayn/'),
    ('Экономика всего. Как институты определяют нашу жизнь', 'Александр Аузан'): ('Какие неписаные правила помогают незнакомым людям договориться и что происходит при исчезновении доверия?', 'https://www.litres.ru/book/aleksandr-auzan/ekonomika-vsego-6370983/chitat-onlayn/'),
    ('Стив Джобс', 'Уолтер Айзексон'): ('Как требовательность Джобса к деталям отражалась одновременно на качестве продукта и отношениях в команде?', 'https://www.corpus.ru/files/products/Pages%20from%20Isaakson-JOBBS-verstka_FIN.pdf'),
    ('Эйнштейн. Его жизнь и его вселенная', 'Уолтер Айзексон'): ('Как воображаемые эксперименты помогали Эйнштейну формулировать вопросы о времени и движении?', 'https://www.litres.ru/book/uolter-ayzekson/eynshteyn-ego-zhizn-i-ego-vselennaya-9740253/chitat-onlayn/'),
    ('Дневник Анны Франк', 'Анна Франк'): ('Обратите внимание, как рядом с тревожными новостями в дневнике остаются мечты, обиды и планы на будущее.', 'https://www.litres.ru/book/anna-frank/dnevnik-anny-frank-122671/chitat-onlayn/'),
    ('Воспоминания', 'Андрей Сахаров'): ('Какие события заставили Сахарова пересмотреть личную ответственность учёного за применение его открытий?', 'https://www.sakharov.space/lib/vospominaniya-tom-i-chast-pervaya'),
    ('Екатерина Великая. Портрет женщины', 'Роберт Мэсси'): ('Как менялись возможности Екатерины при дворе и чему ей пришлось научиться ещё до вступления на престол?', 'https://www.litres.ru/book/robert-k-messi/ekaterina-velikaya-portret-zhenschiny-40502547/chitat-onlayn/'),
    ('Пётр Великий. Жизнь и мир', 'Роберт Мэсси'): ('Что Пётр стремился перенять во время поездок по Европе и как эти замыслы воспринимали в России?', 'https://www.penguinrandomhouse.com/books/108903/peter-the-great-his-life-and-world-by-robert-k-massie/'),
}


def reader_edition(b):
    return READING.get((b["title"],b["author"]),("",""))


def turn_page(key,index):
    st.session_state[key] = index


def flip(book,edition,books):
    question,url = reader_edition(book)
    sample = (edition.get("sample") or "").strip()
    if sample:
        pages = parts(sample)
        st.markdown("#### Пробное чтение")
    else:
        if url:
            st.link_button("Читать фрагмент ↗",url,type="primary",
                           help="Откроет текст на сайте источника в новой вкладке. Для чтения нужен интернет.")
            if "penguinrandomhouse.com/" in url:
                st.caption("На сайте издателя нажмите Read Sample. Фрагмент на английском языке.")
            elif "penguin.co.uk/" in url:
                st.caption("Откроется PDF издателя на английском языке.")
            elif "books.google.com/" in url:
                st.caption("Откроется ознакомительный фрагмент третьего издания в Google Книгах на английском языке.")
            else:
                st.caption("Фрагмент откроется у источника в новой вкладке. Здесь можно полистать обзор библиотеки.")
        else:
            st.caption("Для этого издания доступен обзор библиотеки. Отрывка в каталоге пока нет.")
        related = sorted((x for x in books if x["id"]!=book["id"] and
                          (x["genre"]==book["genre"] or x["theme"]==book["theme"])),
                         key=lambda x:(x["free"]<=0,x["theme"]!=book["theme"],-x["issued_count"],x["title"]))[:3]
        pages = ["О книге\n\n"+(edition.get("description") or book["theme"] or book["genre"])]
        if question:
            pages.append("На что обратить внимание\n\n"+question)
        if related:
            pages.append("Похожие книги\n\n"+"\n\n".join(
                f'«{x["title"]}» · {x["author"]}\n'+("Можно взять" if x["free"] else "Сейчас на руках или в брони") for x in related))
        st.markdown("#### Обзор библиотеки")
    key=f"page{book['id']}"
    ix=min(st.session_state.get(key,0),len(pages)-1)
    left,center,right=st.columns([1,1.3,1])
    left.button("Назад",key=f"prev_{book['id']}",disabled=ix==0,on_click=turn_page,args=(key,ix-1),
                help="Вернуться на предыдущую страницу.",use_container_width=True)
    center.write(f"Страница {ix+1} из {len(pages)}")
    right.button("Далее",key=f"next_{book['id']}",disabled=ix>=len(pages)-1,on_click=turn_page,args=(key,ix+1),
                 help="Перейти на следующую страницу.",use_container_width=True)
    st.markdown('<div class="page">'+escape(pages[ix])+'</div>',unsafe_allow_html=True)
    if sample and edition.get("source"):
        st.caption(edition["source"])


def open_book(db,b,reader,today):
    @st.dialog("Карточка книги",width="large")
    def dialog():
        detail(db,b,reader,today)
        if st.button("Закрыть книгу",key=f"close_book_{b['id']}",help="Вернуться к полке или списку книг."):
            st.rerun()
    dialog()


def reading_hint(b,entry):
    if entry.get("pages"):
        return "Откроет аннотацию и страницы книги для пробного чтения."
    if reader_edition(b)[1]:
        return "Откроет обзор и ссылку на текст книги в новой вкладке."
    return "Откроет обзор книги и похожие издания."


def reader_titles(db,person,books,loans,entries,seen,today,browse):
    reader=person["id"]
    if browse:
        q=st.text_input("Название, автор, жанр или тема")
        books=match(books,q,("title","author","genre","theme"))
        left,right=st.columns(2)
        if left.checkbox("Фрагмент без интернета"):
            books=[b for b in books if entries.get(b["id"],{}).get("pages")]
        if right.checkbox("Только свободные"):
            books=[b for b in books if b["free"]>0]
        if books:
            page=st.selectbox(f"Книг найдено — {len(books)}. Страница",range(1,math.ceil(len(books)/6)+1))
            books=books[(page-1)*6:page*6]
    else:
        methods=["Топ-10 по спросу","Топ-10 по интересам","По прогнозу модели","Редкие находки"]
        method=st.radio("Подборка",methods,horizontal=True,key="reader_collection")
        free=st.checkbox("Только свободные",key="rec_free")
        new=st.checkbox("Только те, что я ещё не брал",key="rec_unseen")
        demand={r["Код"]:r["Спрос"] for r in demand_rows(books,loans,db.rows("SELECT day,reader_id,book_id FROM requests"),today)}
        for b in books:
            b.update(matches(b,person),demand=demand[b["id"]])
        books=[b for b in books if (not free or b["free"]>0) and (not new or b["id"] not in seen)]
        if method==methods[0]:
            st.caption("В спрос входят выдачи и запросы, когда не хватило экземпляров. По каждой книге учитывается один запрос на билет в день.")
            books=sorted((b for b in books if b["demand"]),key=lambda b:(-b["demand"],-b["issued_count"],b["title"].casefold()))
        elif method==methods[1]:
            st.caption("Сначала совпадения по любимым темам, затем по жанрам. Выбор можно изменить в разделе «Мои интересы».")
            books=sorted((b for b in books if b["theme_match"] or b["genre_match"]),
                         key=lambda b:(-b["theme_match"],-b["genre_match"],-b["demand"],b["title"].casefold()))
            if not books:
                st.info("Совпадений пока нет. Добавьте любимые темы и жанры в разделе «Мои интересы» или снимите фильтры.")
                return
        elif method==methods[2]:
            history=pd.DataFrame(db.ratings())
            books=[b for b in books if b["id"] not in seen and b["free"]>0]
            if len(history)<30 or history.liked.nunique()<2:
                st.info("Для прогноза нужно не менее 30 оценок и оба класса ответов. Пока доступны подборки по спросу и интересам.")
                return
            st.caption("Модель оценивает шанс, что вы поставите 4 или 5. Здесь только свободные книги, которые вы ещё не брали.")
            if books:
                frame=pd.DataFrame([dict(book_id=b["id"],**matches(b,person)) for b in books])
                scores=predict(history,frame).set_index("book_id").model
                for b in books:b["model"]=scores[b["id"]]
                books.sort(key=lambda b:(-b["model"],-b["demand"],b["title"].casefold()))
        else:
            st.caption("Вы ещё не брали эти книги. Они свободны не менее 90 дней после последнего возврата и получили в среднем от 4 баллов из 5.")
            books=[b for b in quiet_books(books,loans,today) if b["votes"] and b["id"] not in seen]
        books=books[:10]
    if not books:
        st.info("По этим условиям книг пока нет. Попробуйте изменить фильтры.")
        return
    for start in range(0,len(books),2):
        for rank,(col,b) in enumerate(zip(st.columns(2),books[start:start+2]),start+1):
            entry=entries.get(b["id"],{})
            with col, st.container(border=True):
                if not browse:
                    note=f'№ {rank} · Спрос за всё время — {b["demand"]}'
                    if method==methods[1]:
                        note=f'№ {rank} · '+("Тема · "+b["theme"] if b["theme_match"] else "Жанр · "+b["genre"])
                    elif method==methods[2]:note=f'№ {rank} · Прогноз оценки 4–5 · {b["model"]:.0%}'
                    elif method==methods[3]:note=f'№ {rank} · Дней на полке — {b["days_idle"]} · Оценок — {b["votes"]}'
                    st.caption(note)
                jacket(b,entry)
                if entry.get("cover"):
                    st.text(b["title"]+" · "+b["author"])
                st.text(entry.get("description") or " · ".join(filter(None,[b["genre"],b["theme"]])) or "Аннотация пока не добавлена.")
                kind="Текст книги" if entry.get("pages") else ("Обзор и фрагмент онлайн" if reader_edition(b)[1] else "Обзор")
                st.caption(f'{kind} · Свободно {b["free"]} из {b["copies"]}')
                if st.button("Листать",key=f'read{b["id"]}',use_container_width=True,help=reading_hint(b,entry)):
                    open_book(db,b,reader,today)


def detail(db,b,reader,today):
    with db.connect() as c:
        entry=dict(c.execute("SELECT * FROM editions WHERE book_id=?",(b["id"],)).fetchone() or {})
        saved=c.execute("SELECT * FROM shelf WHERE reader_id=? AND book_id=?",(reader,b["id"])).fetchone()
    st.subheader(b["title"])
    st.caption(f'{b["author"]} · {b["genre"]} · {b["theme"]} · свободно {b["free"]}')
    if entry.get("sample"):
        st.text(entry.get("description") or "Аннотация пока не добавлена.")
    reserved=saved and saved["state"]=="Бронь" and saved["until_day"]>=today.isoformat()
    if reserved:st.success(f'Бронь действует по {saved["until_day"]} включительно.')
    one,two=st.columns(2)
    if one.button("Убрать с полки" if saved else "Хочу прочитать",key=f"save{b['id']}",
            help="Уберёт книгу из сохранённых и отменит её бронь." if saved else "Добавит книгу на полку без бронирования."):
        change(lambda:db.choose(reader,b["id"],"Убрать" if saved else "Хочу прочитать",today),lambda _:"Полка обновлена.")
    if not reserved and two.button("Забронировать",key=f"hold{b['id']}",disabled=b["free"]<1,type="primary",
            help="Отложит свободный экземпляр по вашему билету. Срок получения появится на полке."):
        change(lambda:db.choose(reader,b["id"],"Бронь",today),lambda _:"Книга отложена. Дата указана на полке.")
    flip(b,entry,db.stock(today))


def shelf(db,today,reader=None):
    rows=db.rows("""SELECT s.*, b.title,r.name FROM shelf s JOIN books b ON s.book_id=b.id
                    JOIN readers r ON s.reader_id=r.id ORDER BY s.until_day,s.book_id""")
    if reader is None:
        st.title("Брони к выдаче")
        show_table([x for x in rows if x["state"]=="Бронь" and x["until_day"]>=today.isoformat()],
                   {"title":"Книга","name":"Читатель","reader_id":"Билет","until_day":"Забрать до"})
        st.caption("В разделе «Выдачи» выберите книгу и владельца брони. После выдачи бронь снимается.")
        return
    st.title("Моя полка")
    st.caption("Нажмите на название или «Листать», чтобы открыть книгу. Бронь действует до конца второго дня после оформления.")
    books={x["id"]:x for x in db.stock(today)}
    entries={x["book_id"]:x for x in db.rows("SELECT book_id,description,length(sample) AS pages FROM editions")}
    saved=[r for r in rows if r["reader_id"]==reader]
    if not saved:
        st.info("Добавьте книгу из раздела «Для вас» или «Найти книгу».")
    for row in saved:
        k=row["book_id"]
        b=books[k]
        entry=entries.get(k,{})
        reserved=row["state"]=="Бронь" and row["until_day"]>=today.isoformat()
        state=("Бронь до "+date.fromisoformat(row["until_day"]).strftime("%d.%m.%Y") if reserved else
               "Бронь истекла" if row["until_day"] else "Хочу прочитать")
        with st.container(border=True):
            if st.button(b["title"],key=f"open_shelf{k}",help="Открыть аннотацию и просмотр книги.",type="tertiary"):
                open_book(db,b,reader,today)
            st.caption(f'{b["author"]} · {b["genre"]} · {state}')
            st.text(entry.get("description") or b["theme"] or "Аннотация пока не добавлена.")
            preview,hold,remove=st.columns(3)
            if preview.button("Листать",key=f"shelf_read{k}",help=reading_hint(b,entry),use_container_width=True,type="primary"):
                open_book(db,b,reader,today)
            if not reserved:
                if hold.button("Забронировать",key=f"res{k}",disabled=b["free"]<1,use_container_width=True,
                               help="Отложит свободный экземпляр по вашему билету."):
                    change(lambda:db.choose(reader,k,"Бронь",today),lambda _:"Бронь подтверждена.")
            if remove.button("Снять с полки",key=f"rm{k}",use_container_width=True,
                             help="Уберёт книгу с вашей полки и отменит бронь, если она есть."):
                change(lambda:db.choose(reader,k,"Убрать",today),lambda _:"Полка обновлена.")
    st.subheader("Мои выдачи")
    issued=[x for x in db.loans() if x["reader_id"]==reader]
    show_table(issued,{"title":"Книга","issued":"Взята","due":"Срок","returned":"Возврат","rating":"Оценка"})
    if issued:
        history=st.selectbox("Открыть книгу из истории выдач",list(dict.fromkeys(l["book_id"] for l in issued)),
                             format_func=lambda k:books[k]["title"],index=None,placeholder="Выберите название")
        if history is not None and st.button("Листать",key="loan_read",help=reading_hint(books[history],entries.get(history,{}))):
            open_book(db,books[history],reader,today)


def selection(db,today,reader=None,browse=False):
    people=db.readers()
    if not people:
        st.info("Добавьте читателя для подбора.")
        return
    staff=reader is None
    if staff:
        st.title("Подбор книг")
        person=st.selectbox("Читатель",people,format_func=lambda x:f"№{x['id']} · {x['name']}")
        reader=person["id"]
    else:
        person=next(x for x in people if x["id"]==reader)
    books=db.stock(today)
    loans=db.loans()
    own=[l for l in loans if l["reader_id"]==reader]
    seen={x["book_id"] for x in own}
    if staff:
        quiet_notice(books,loans,today,person)
    if not staff and not browse:
        st.markdown('<div class="mast"><span>МОЯ БИБЛИОТЕКА</span><b>Для вас</b>Подборки, ближайшие возвраты и новые объявления</div>',unsafe_allow_html=True)
        st.text(person["name"]+"  /  Билет №"+str(reader))
        active=[l for l in own if not l["returned"]]
        past=[l for l in own if l["returned"]]
        late=[l for l in active if l["due"]<today.isoformat()]
        md.metrics("mine",[
            ("Возвращено",len(past),lambda:md.loans_table(past,True),"Все возвраты по вашему билету."),
            ("На руках",len(active),lambda:md.loans_table(active,True),"Эти книги ещё нужно вернуть."),
            ("Срок прошёл",len(late),lambda:md.loans_table(late,True),"Книги, которые нужно было вернуть до сегодняшнего дня.")])
        if late:
            st.warning(f"Пора вернуть книги. Просрочено — {len(late)}. Ближайший пропущенный срок — {min(l['due'] for l in late)}.")
        upcoming=[l for l in active if l["due"]>=today.isoformat()]
        if upcoming:
            nearest=min(upcoming,key=lambda l:l["due"])
            st.info(f"Ближайший срок возврата · {nearest['title']} · {nearest['due']}")
        news(db,today)
        st.subheader("Что почитать сейчас")
        st.caption("Выберите подборку и нажмите «Листать». Настроить любимые жанры и темы можно в разделе «Мои интересы».")
    elif browse:st.title("Найти книгу")
    entries={x["book_id"]:x for x in db.rows("SELECT book_id,description,cover,length(sample) AS pages FROM editions")}
    if not staff:
        reader_titles(db,person,books,loans,entries,seen,today,browse)
        if not browse:
            st.divider()
            st.caption("По всем выдачам библиотеки за всё время")
            chart_top(loans,books,personal=True)
        return
    books=[b for b in books if b["id"] not in seen and b["free"]>0]
    history=pd.DataFrame(db.ratings())
    use_model=not history.empty and len(history)>=30 and history.liked.nunique()==2
    mode="Тема и жанр"
    if use_model:
        mode=st.radio("Порядок предложений",["Число выдач","Тема и жанр","Прогноз модели"],horizontal=True)
        if mode=="Прогноз модели":
            st.caption("Прогноз учитывает совпадение жанра и темы с вашими интересами. При равной оценке книги идут по названию.")
    if books:
        frame=pd.DataFrame([dict(book_id=b["id"],**matches(b,person)) for b in books])
        if use_model:frame=predict(history,frame)
        forecasts=frame.set_index("book_id").to_dict("index")
        for b in books:b.update(forecasts[b["id"]])
        if mode=="Прогноз модели":books.sort(key=lambda b:-b["model"])
        elif mode=="Число выдач":books.sort(key=lambda b:-b["issued_count"])
        else:books.sort(key=lambda b:(-b["theme_match"],-b["genre_match"],-b["issued_count"]))
        books=books[:3]
        st.caption("Прогноз — оценка шанса получить 4 или 5 при возврате. Учебная модель не гарантирует выбор книги." if use_model else "Для модели нужны 30 оценок и оба класса. Пока работает подбор по интересам.")
        for start in range(0,len(books),3):
            for col,b in zip(st.columns(3),books[start:start+3]):
                with col:
                    entry=entries.get(b["id"],{})
                    jacket(b,entry)
                    st.markdown("**"+escape(b["title"])+"**")
                    st.caption(b["author"])
                    st.caption("Совпадает тема · "+b["theme"] if b["theme_match"] else ("Ваш жанр · "+b["genre"] if b["genre_match"] else "Популярное в фонде" if b["issued_count"] else "Из каталога"))
                    if use_model:st.write(f'Прогноз 4–5 · {b["model"]:.0%}')
                    st.text(entry.get("description") or b["genre"])
                    if st.button("Выбрать",key=f"read{b['id']}",use_container_width=True,
                                 help="Откроет оформление выдачи выбранной книги."):
                        st.session_state["selected"]=b["id"]
        selected=next((x for x in books if x["id"]==st.session_state.get("selected")),None)
        if selected:st.text(entries.get(selected["id"],{}).get("description",""))
        with st.form("selected_book"):
            chosen=st.selectbox("Книга для выдачи",books,index=books.index(selected) if selected else 0,format_func=lambda x:x["title"])
            days=st.number_input("Срок в днях",1,365,14)
            if st.form_submit_button("Выдать выбранную книгу",type="primary",
                    help="Запишет выдачу выбранной книги на билет читателя с указанным сроком возврата."):
                change(lambda:db.issue(chosen["id"],reader,today,today+timedelta(days=days),dict(chosen,method=mode)),
                       lambda n:f"Выдача №{n} зарегистрирована. Прогноз сохранён." if use_model else f"Выдача №{n} оформлена.")
    else:st.info("Книг для этого запроса пока нет.")


def interests(db,reader):
    person=next(r for r in db.readers() if r["id"]==reader)
    st.title("Мои интересы")
    with st.form(f"taste_{reader}"):
        genre,theme=interests_grid(db,person,"self")
        if st.form_submit_button("Сохранить интересы",
                help="Сохранит жанры и темы для подбора книг в разделе «Для вас»."):
            change(lambda:db.save_reader(reader,person["name"],genre,theme),lambda _:"Подбор обновлён.")


def follow_up(db,today):
    st.title("Работа с долгами")
    loans=sorted(db.loans(True),key=lambda l:l["due"])
    actions=db.rows("SELECT * FROM actions ORDER BY id DESC")
    last={a["loan_id"]:a for a in reversed(actions)}
    for l in loans:
        a=last.get(l["id"],{})
        l["follow"]=a.get("follow")
        l["result"]=a.get("result","Нет контакта")
    overdue=[l for l in loans if l["due"]<today.isoformat()]
    todo=[l for l in overdue if not l["follow"] or l["follow"]<=today.isoformat()]
    later=[l for l in overdue if l["follow"] and l["follow"]>today.isoformat()]
    md.metrics("follow",[
        ("Просрочено",len(overdue),lambda:md.loans_table(overdue),"Открытые выдачи с истёкшим сроком."),
        ("Связаться",len(todo),lambda:md.loans_table(todo),"Дата контакта наступила или ещё не назначена."),
        ("Отложено",len(later),lambda:md.loans_table(later),"Следующий контакт запланирован на будущую дату.")])
    show_table(todo,{"id":"№","reader":"Читатель","title":"Книга","due":"Срок","result":"Результат","follow":"Повтор"})
    if not loans:return
    focus=st.session_state.pop("focus_loan",None)
    position=next((i for i,x in enumerate(loans) if x["id"]==focus),0)
    l=st.selectbox("Выдача",loans,index=position,format_func=lambda l:f"№{l['id']} · {l['title']} · {l['reader']} · {l['due']}")
    person=next(x for x in db.readers() if x["id"]==l["reader_id"])
    st.text(person["details"] or "Контакт не указан. Добавьте его в формуляре читателя.")
    if st.button("Отправить напоминание на портал",
            help="Отправит читателю сообщение о сроке возврата выбранной книги."):
        change(lambda:db.notify(l["id"]),lambda _:"Сообщение доступно на портале читателя.")
    notices=db.rows("SELECT * FROM notices WHERE loan_id=? ORDER BY id DESC",(l["id"],))
    if notices:
        show_table(notices,{"stamp":"Отправлено","actor":"Сотрудник","confirmed":"Подтверждение читателя"})
    with st.form("call"):
        result=st.selectbox("Итог разговора",["Не дозвонился","Напомнил","Обещан возврат","Отправлено сообщение"])
        when=st.date_input("Связаться повторно",today+timedelta(days=2),min_value=today+timedelta(days=1))
        if st.form_submit_button("Записать результат",
                help="Сохранит итог разговора и дату следующего контакта по этой выдаче."):
            change(lambda:db.record_action(l["id"],today,result,when),lambda _:"Результат записан. Сообщения автоматически не отправляются.")
    with st.form("extend"):
        days=st.number_input("Продлить на дней от текущего срока или от сегодня при просрочке",1,30,7)
        if st.form_submit_button("Подтвердить продление",
                help="Изменит срок возврата выбранной книги. Прошлая просрочка останется в истории."):
            change(lambda:db.record_action(l["id"],today,"",extend_days=days),lambda _:"Срок продлён.")
    show_table([a for a in actions if a["loan_id"]==l["id"]],{"day":"Дата","result":"Действие","follow":"Повтор"})


@st.cache_data(show_spinner=False)
def comparison():
    from selection_model import august_summary, control_errors, control_loans
    return august_summary(), control_errors(control_loans())


def validation():
    st.subheader("Как точно модель предсказывает оценку 4 или 5?")
    rows=pd.read_csv(ROOT/"results/selection.csv")
    st.write("47 выдач с оценкой. Для каждой даты использованы только более ранние возвраты. Чем меньше средний квадрат ошибки, тем лучше.")
    st.dataframe(pd.Series(errors(rows),name="Ошибка Брайера").round(3),use_container_width=True)
    st.caption("Прогноз точнее истории книги, но правило по теме дало меньшую ошибку. Это проверка оценок уже взятых книг.")
    audit, simulation = comparison()
    st.subheader("Как часто выбранная книга попадает в тройку?")
    st.write("Август 2026 года. Для каждой выдачи я восстановил список свободных книг на начало дня. Модель обучена на 69 оценках до августа.")
    st.dataframe(pd.Series(audit["hits"],name="Совпадения из 21"))
    st.caption("Поэтому первым идёт список по числу выдач. Из 21 выдачи только у шести есть оценка. Выбор книги и оценка после возврата — разные результаты.")
    with st.expander("Книги без выдач · учебный эксперимент"):
        st.write("20 читателей × 71 книга = 1 420 условных пар. Для одних и тех же пар я задал три сценария и сравнил ошибки Брайера. Меньше — лучше.")
        st.dataframe(simulation.round(3))
        st.caption("При связи оценки с интересами лучше регрессия. Без связи лучше общая доля. При снижении доли высоких оценок лучше правило по теме. Параметры сценариев приведены в блокноте. Эти строки не входят в журнал.")


def demand_rows(books,loans,requests,today,days=None):
    """Как в расчёте закупок, одна потребность на билет, книгу и день."""
    start = (today-timedelta(days=days-1)).isoformat() if days else ""
    end = today.isoformat()
    issued = {(l["issued"],l["reader_id"],l["book_id"]) for l in loans if start<=l["issued"]<=end}
    missed = {(r["day"],r["reader_id"],r["book_id"]) for r in requests if start<=r["day"]<=end} - issued
    counts = Counter(k for _,_,k in issued)
    refusals = Counter(k for _,_,k in missed)
    rows = []
    for b in books:
        k = b["id"]
        rows.append({"Название":b["title"],"Автор":b["author"],"Жанр":b["genre"] or "Без жанра",
                     "Спрос":counts[k]+refusals[k],"Выдано":counts[k],"Не хватило":refusals[k],
                     "Фонд":b["copies"],"Свободно":b["free"],"Код":k})
    return sorted(rows,key=lambda x:(-x["Спрос"],-x["Выдано"],x["Название"].casefold(),x["Код"]))


def quiet_books(books,loans,today,days=90):
    """Срок на полке считаем от последнего возврата, если свободны все экземпляры."""
    last, ratings = {}, {}
    for loan in loans:
        if not loan["returned"] or loan["returned"]>today.isoformat():
            continue
        k = loan["book_id"]
        last[k] = max(last.get(k,""), loan["returned"])
        if loan["rating"] is not None:
            ratings.setdefault(k,[]).append(loan["rating"])
    result = []
    for b in books:
        k = b["id"]
        if not b["free"] or b["free"]!=b["copies"] or k not in last:
            continue
        idle = (today-date.fromisoformat(last[k])).days
        marks = ratings.get(k,[])
        score = sum(marks)/len(marks) if marks else None
        if idle>=days and (score is None or score>=4):
            result.append(dict(b,days_idle=idle,last_return=last[k],score=score,votes=len(marks)))
    return sorted(result,key=lambda b:(-(b["score"] or 0),-b["votes"],-b["days_idle"],b["title"]))


def quiet_notice(books,loans,today,person=None):
    options = [b for b in quiet_books(books,loans,today) if b["votes"]]
    if person is not None:
        read = {l["book_id"] for l in loans if l["reader_id"]==person["id"]}
        options = [b for b in options if b["id"] not in read and any(matches(b,person).values())]
    if not options:
        return
    book = options[today.toordinal() % len(options)]
    score = f'{book["score"]:.1f}'.replace(".",",")
    why = "Совпадает с интересами читателя. " if person else ""
    st.info(f'Стоит предложить читателю · «{book["title"]}» · {book["author"]}. '
            f'{why}Дней на полке — {book["days_idle"]}. Оценка — {score} из 5, отзывов — {book["votes"]}. '
            'Другие варианты — в разделе «Спрос на книги».')


def book_note(db,book_id):
    rows = db.rows("SELECT description FROM editions WHERE book_id=?",(book_id,))
    if rows and rows[0]["description"]:
        st.text(rows[0]["description"])


def demand_view(db,signals,today):
    st.title("Спрос на книги")
    books = db.stock(today)
    loans = db.loans()
    periods = {"Всё время":None,"30 дней":30,"90 дней":90,"Год":365}
    left, middle, right = st.columns([1,1.3,1])
    period = left.selectbox("Период",list(periods),key="demand_period")
    genres = sorted({b["genre"] or "Без жанра" for b in books})
    genre = middle.selectbox("Жанр",["Все жанры",*genres],key="demand_genre")
    sizes = {"Топ-5":5,"Топ-10":10,"Топ-20":20,"Весь фонд":None}
    size = right.selectbox("Сколько книг показать",list(sizes),index=1,key="demand_size")
    rows = demand_rows(books,loans,db.rows("SELECT day,reader_id,book_id FROM requests"),today,periods[period])
    chosen = [r for r in rows if genre=="Все жанры" or r["Жанр"]==genre]
    scope = f"{genre} · {period}. "
    md.metrics("demand",[
        ("Экземпляров",sum(r["Фонд"] for r in chosen),chosen,genre+". Все экземпляры по названиям на сегодня."),
        ("Свободно",sum(r["Свободно"] for r in chosen),[r for r in chosen if r["Свободно"]>0],genre+". Можно выдать сегодня."),
        ("Выдано",sum(r["Выдано"] for r in chosen),[r for r in chosen if r["Выдано"]],scope+"Выдачи по названиям, один раз за день на билет и книгу."),
        ("Не хватило",sum(r["Не хватило"] for r in chosen),[r for r in chosen if r["Не хватило"]],scope+"Запросы без выдачи в тот же день.")])
    st.subheader("Какие книги спрашивают чаще всего")
    st.caption("Спрос складывается из выдач и запросов, когда книги не хватило. На один билет книгу считаем один раз в день. Остатки показаны на сегодня.")
    available = st.checkbox("Только книги, которые можно выдать сейчас",key="demand_free")
    visible = [r for r in chosen if (not available or r["Свободно"]>0) and (r["Спрос"] or size=="Весь фонд")]
    top = visible[:sizes[size]]
    if top:
        frame = pd.DataFrame(top)[["Название","Автор","Спрос","Свободно","Фонд","Жанр","Выдано","Не хватило"]]
        frame.insert(0,"Место",range(1,len(frame)+1))
        st.dataframe(frame, hide_index=True, use_container_width=True, height=min(460,40+35*len(frame)),
                     column_config={"Спрос":st.column_config.ProgressColumn("Спрос",min_value=0,
                                    max_value=max(1,top[0]["Спрос"]),format="%d")})
    else:
        st.info("По выбранным условиям книг нет. Выберите «Весь фонд», проверьте наличие или измените период.")
    candidates = [r for r in chosen if r["Свободно"]>0]
    if candidates:
        st.markdown("**Можно предложить сегодня**")
        rec = st.selectbox("Книга для рекомендации",candidates,
                           format_func=lambda r:f'{r["Название"]} · {r["Автор"]} · свободно {r["Свободно"]}')
        if not rec["Спрос"]:
            st.caption("По этой книге в выбранном периоде не было запросов. Она доступна в фонде.")
        book_note(db,rec["Код"])
    else:
        st.caption("В выбранной группе свободных экземпляров нет.")

    st.subheader("Стоит напомнить читателю")
    days = st.radio("Сколько дней книга стоит на полке", [60,90,180],index=1,horizontal=True,key="quiet_days")
    st.caption("От последнего возврата отсчитываем дни, пока свободны все экземпляры. В подборку входят книги со средней оценкой от 4 из 5 за всё время. Здесь действует фильтр жанра.")
    allowed = {r["Код"] for r in chosen}
    quiet = [b for b in quiet_books(books,loans,today,days) if b["id"] in allowed]
    rated = [b for b in quiet if b["votes"]]
    if rated:
        st.dataframe(pd.DataFrame([{"Название":b["title"],"Автор":b["author"],"Жанр":b["genre"],
                       "Оценка из 5":round(b["score"],2),"Оценок":b["votes"],"Дней на полке":b["days_idle"],
                       "Последний возврат":date.fromisoformat(b["last_return"]).strftime("%d.%m.%Y")} for b in rated]),
                     hide_index=True,use_container_width=True,height=min(310,40+35*len(rated)))
        pick = st.selectbox("О какой книге рассказать",rated,format_func=lambda b:f'{b["title"]} · {b["author"]}')
        book_note(db,pick["id"])
    else:
        st.caption("Книг с такими оценками и сроком на полке пока нет.")
    unrated = [b for b in quiet if not b["votes"]]
    if unrated:
        with st.expander("Давно на полке, пока без оценок"):
            show_table(unrated,{"title":"Книга","author":"Автор","days_idle":"Дней на полке"})
    st.subheader("Спрос по жанрам")
    st.caption("Вся библиотека за выбранный период. Чтобы увидеть рейтинг книг внутри жанра, выберите его вверху страницы.")
    if rows:
        by_genre = pd.DataFrame(rows).groupby("Жанр",as_index=False)[["Спрос","Выдано","Не хватило","Фонд","Свободно"]].sum()
        st.dataframe(by_genre.sort_values(["Спрос","Жанр"],ascending=[False,True]), hide_index=True,use_container_width=True)
    st.subheader("Кому предложить досрочный возврат")
    st.caption("Сигналы по всей библиотеке на сегодня. Выбор периода и жанра на них не влияет.")
    st.caption("Только книги без свободных экземпляров до срока возврата. «Книгу ждут» означает запрос другого читателя за 7 дней без последующей выдачи или брони. «Высокий спрос» означает больше двух выдач на экземпляр за 28 дней.")
    if not signals:
        st.info("Сейчас нет оснований просить о досрочном возврате.")
        return
    for x in signals:
        x["status"]="Книгу ждут" if x["waiting"] else "Высокий спрос"
    show_table(signals,{"status":"Причина","title":"Книга","waiting":"Запросили","count28":"Выдач за 28 дней","copies":"Фонд","name":"На руках у","due":"Срок"})
    row=st.selectbox("Кому предложить ранний возврат",signals,format_func=lambda x:f"№ {x['id']} · {x['title']} · {x['name']}")
    st.text(f"Если вы уже дочитали «{row['title']}», пожалуйста, верните книгу по возможности раньше. На неё есть спрос. Если ещё читаете, срок остаётся прежним — {date.fromisoformat(row['due']):%d.%m.%Y}.")
    st.caption("Это добровольная просьба. Срок и статус выдачи не меняются. Отправка на портал не чаще одного раза за 7 дней по каждой выдаче.")
    if st.button("Отправить просьбу читателю",
            help="Попросит вернуть востребованную книгу, если её уже дочитали. Срок возврата не изменится."):
        change(lambda:db.notify(row["id"],early=True),lambda _:"Просьба отправлена на портал.")
    history=db.rows("SELECT * FROM notices WHERE loan_id=? ORDER BY id DESC",(row["id"],))
    if history:
        show_table(history,{"stamp":"Отправлено","actor":"Сотрудник","confirmed":"Подтверждено"})


def reception(db,today,director):
    st.title("Работа с посетителями")
    readers=db.readers()
    if not readers:
        st.info("Сначала оформите читательский билет.")
        return
    rid = ticket_picker(readers, "visit", "Читательский билет")
    if rid is None:
        st.info("Выберите читателя, чтобы отметить визит, проверить сроки возврата или приостановить выдачу.")
        return
    person = next(p for p in readers if p["id"] == rid)
    if st.button("Зарегистрировать очный визит",key=f"visit_{rid}",
            help="Добавит одно посещение библиотеки по выбранному билету. Отмечайте визит один раз за приход."):
        change(lambda:db.visit(rid),lambda _:"Посещение зарегистрировано.")
    st.caption("Регистрируйте один визит при входе, независимо от количества взятых книг.")
    missing=[b for b in db.stock(today) if b["free"]<=0]
    if missing:
        book=st.selectbox("Какой книги не хватило?",missing,format_func=lambda b:f"{b['title']} · {b['author']}")
        if st.button("Записать неудовлетворённый запрос",key=f"request_{rid}",
                help="Запишет, какую книгу читателю не удалось получить. Запрос учтётся при расчёте закупок."):
            change(lambda:db.request_book(rid,book["id"]),lambda _:"Запрос учтён в плане комплектования.")
    discipline_panel(db,rid,True,"visit")
    reader_actions(db, readers, rid, "visit", director)
    st.subheader("Журнал читателя")
    st.text(ticket_label(person))
    show_table(db.rows("SELECT * FROM audit WHERE reader_id=? ORDER BY id DESC LIMIT 25",(rid,)),
               {"stamp":"Время","event":"Событие","actor":"Логин","loan_id":"Выдача","detail":"Запись"})


def inbox(db,reader):
    discipline_panel(db,reader)
    if db.rows("SELECT reader_id FROM restrictions WHERE reader_id=?",(reader,)):
        st.warning("Новые выдачи и брони приостановлены. Свяжитесь с библиотекарем.")
    pending=db.rows("""SELECT n.* FROM notices n JOIN loans l ON n.loan_id=l.id
                       WHERE n.reader_id=? AND n.confirmed IS NULL AND l.returned IS NULL
                       ORDER BY n.id DESC""",(reader,))
    if pending:
        st.subheader("Сообщения библиотеки")
    for n in pending:
        st.text(n["stamp"]+" · "+n["message"])
        if st.button("Подтверждаю получение",key=f"ack_{n['id']}",
                help="Сообщит библиотекарю, что вы прочитали уведомление."):
            change(lambda:db.acknowledge(n["id"]),lambda _:"Подтверждение передано библиотекарю.")


def supervision(db,today):
    st.title("Контроль работы")
    period=st.selectbox("Период в днях",[7,30,90],index=1)
    since=(today-timedelta(days=period-1)).isoformat()
    events=db.rows("SELECT * FROM audit WHERE day>=? ORDER BY id DESC",(since,))
    visits=[e for e in events if e["event"]=="Визит"]
    online=[e for e in events if e["event"]=="Вход"]
    span=f"За {period} дн. с {date.fromisoformat(since):%d.%m.%Y} по {today:%d.%m.%Y}."
    md.metrics("audit",[
        ("Очные визиты",len(visits),lambda:md.event_table(visits),span+" Все зарегистрированные посещения."),
        ("Посетители",len({e["reader_id"] for e in visits}),lambda:md.event_table(visits,True),span+" Один билет считается один раз."),
        ("Входы на портал",len(online),lambda:md.event_table(online),span+" Успешные входы читателей."),
        ("Читатели онлайн за период",len({e["reader_id"] for e in online}),lambda:md.event_table(online,True),span+" Один билет считается один раз.")])
    st.caption("Очные визиты отмечает сотрудник. Входы читателей регистрируются при авторизации. Повторный вход не добавляет очный визит.")
    st.subheader("Действия сотрудников")
    work=[e for e in events if e["event"] not in ("Вход","Подтверждение")]
    if work:
        df=pd.DataFrame(work)
        st.dataframe(pd.crosstab(df.actor,df.event).rename_axis("Логин"))
    notices=db.rows("SELECT * FROM notices WHERE stamp>=? ORDER BY id DESC",(since,))
    confirmed=sum(bool(n["confirmed"]) for n in notices)
    md.metrics("messages",[
        ("Отправлено на портал",len(notices),lambda:md.notice_table(notices),span),
        ("Подтверждено",confirmed,lambda:md.notice_table([n for n in notices if n["confirmed"]]),span+" Читатель подтвердил получение."),
        ("Без подтверждения",len(notices)-confirmed,lambda:md.notice_table([n for n in notices if not n["confirmed"]]),span+" Подтверждение ещё не поступило.")])
    st.caption("Контакт — запись сотрудника о попытке связи. Подтверждение делает сам читатель. Старые операции без логина сотрудника в сводку не входят.")
    if notices:
        show_table(notices,{"actor":"Отправил","loan_id":"Выдача","stamp":"Отправлено","confirmed":"Подтверждено"})
    limit=st.number_input("Проверить риск невозврата при задержке от указанного числа дней",1,365,30)
    overdue=[l for l in db.loans(True) if (today-date.fromisoformat(l["due"])).days>=limit]
    st.subheader("Длительные задержки")
    st.caption("Порог задаёт руководитель. Это повод связаться с читателем, а не прогноз утраты книги.")
    show_table(overdue,{"id":"Выдача","reader":"Читатель","title":"Книга","due":"Срок"})
    issues=db.rows("""SELECT a.loan_id,a.actor,a.event,a.stamp FROM audit a LEFT JOIN loans l ON l.id=a.loan_id
        WHERE a.day>=? AND a.loan_id IS NOT NULL AND
        (l.id IS NULL OR a.reader_id<>l.reader_id OR (a.event='Возврат' AND l.returned IS NULL))""",(since,))
    stock=[b for b in db.stock(today) if b["free"]<0]
    st.subheader("Сверка записей")
    md.metrics("audit_errors",[
        ("Расхождения за период",len(issues),issues,span+" Операции, не совпадающие с выдачами или возвратами."),
        ("Отрицательные остатки",len(stock),lambda:md.stock_table(stock,"free"),"Текущие остатки меньше нуля.")])
    with st.expander("Журнал операций"):
        show_table(events,{"stamp":"Время","actor":"Логин","event":"Операция","reader_id":"Билет","loan_id":"Выдача","detail":"Подробности"})


@st.cache_data(show_spinner=False, max_entries=16, ttl=600)
def printable_order(items,today,start,duration,weeks,source):
    from planning import order_pdf
    return order_pdf(items,today,start,duration,weeks,source)


def planning_view(db,today):
    from planning import weekly,backtest,stock_plan
    st.title("Спрос и закупки")
    first=date.fromisoformat(db.rows("SELECT day FROM audit_start LIMIT 1")[0]["day"])
    visits=db.rows("SELECT day,event FROM audit WHERE event IN ('Визит','Вход')")
    st.subheader("Посещаемость на ближайшие 7 дней")
    st.caption(f"Учёт с {first:%d.%m.%Y}. Среднее за полные недели до сегодняшнего дня, максимум за четыре.")
    if (today-first).days<7:
        st.info(f"До первой полной недели осталось дней: {7-(today-first).days}. Входы и очные визиты уже видны в разделе «Контроль работы».")
    else:
        count=min(4,(today-first).days//7)
        def week_rows(event):
            data=[]
            for j in range(count,0,-1):
                left=today-timedelta(weeks=j)
                end=left+timedelta(days=6)
                n=sum(v["event"]==event and left.isoformat()<=v["day"]<=end.isoformat() for v in visits)
                data.append({"С":left.isoformat(),"По":end.isoformat(),"Событий":n})
            return data
        md.metrics("weeks",[(label,round(weekly([v["day"] for v in visits if v["event"]==event],today,first),1),
                             week_rows(event),f"Сумма событий за полные недели, делённая на {count}.")
                            for label,event in [("Очные визиты","Визит"),("Входы читателей","Вход")]])
    st.subheader("Спрос по авторам и названиям")
    history=st.radio("Источник",["Текущий журнал","Учебный пример на 1 сентября 2026 года"],horizontal=True)
    if history=="Текущий журнал":
        start=today
        books=db.books()
        loans=db.loans()
        requests=db.rows("SELECT * FROM requests")
        if not loans and not requests:
            st.info("Для расчёта нужны выдачи или неудовлетворённые запросы.")
            return
        first=min([first]+[date.fromisoformat(l["issued"]) for l in loans])
        weeks=min(4,(today-first).days//7)
        if weeks<1:
            st.info("Спрос можно оценить после первой полной недели.")
            return
    else:
        import json
        data=json.loads((ROOT/"data/staff_seed.json").read_text(encoding="utf-8-sig"))
        start=date(2026,9,1)
        books=[dict(id=b[0],title=b[1],author=b[2],copies=b[5]) for b in data["books"]]
        loans=[dict(issued=x[3],reader_id=x[2],book_id=x[1]) for x in data["loans"]]
        requests=[]
        weeks=4
        st.caption("В учебном примере учтены только выдачи. Неудовлетворённые запросы тогда не регистрировались.")
    duration=st.slider("Плановый срок пользования, дней",1,60,14)
    rows=stock_plan(books,loans,requests,start,duration,weeks)
    if not rows:
        st.info("За расчётный период записей нет. Проверьте полноту журнала или откройте учебный пример.")
        return
    df=pd.DataFrame(rows)
    period=f"{start-timedelta(weeks=weeks):%d.%m.%Y} — {start-timedelta(days=1):%d.%m.%Y}. Все авторы."
    md.metrics("plan",[
        ("Запросов за неделю",round(df["В неделю"].sum(),1),df[["Автор","Название","Выдано","Не хватило","В неделю"]],
         period+f" Выдачи и неудовлетворённые запросы делим на число недель ({weeks})."),
        ("Не хватило за период",int(df["Не хватило"].sum()),df.loc[df["Не хватило"]>0,["Автор","Название","Не хватило"]],
         period+" Один билет, название и день учитываются один раз."),
        ("Доп. экземпляры",int(df["Докупить"].sum()),df.loc[df["Докупить"]>0,["Автор","Название","В фонде","Докупить"]],
         period+f" Плановый срок — {duration} дн. Сумма положительных разниц между потребностью и фондом.")])
    st.caption(f"Период с {start-timedelta(weeks=weeks):%d.%m.%Y} по {start-timedelta(days=1):%d.%m.%Y}. Один запрос на книгу, билет и день. Потребность равна спросу за день, умноженному на срок пользования, с округлением вверх. Из неё вычитается фонд каждого названия.")
    by_author=df.groupby("Автор")[["Выдано","Не хватило","В неделю","Докупить"]].sum().sort_values(["Докупить","В неделю"],ascending=False)
    author=st.selectbox("Показать книги",["Все авторы",*by_author.index])
    selected=df if author=="Все авторы" else df[df["Автор"]==author]
    order=selected[selected["Докупить"]>0]
    with st.container(border=True):
        st.subheader("Заказ книг")
        if order.empty:
            st.info("При выбранном сроке и фильтре запасов достаточно. Заказ не требуется.")
        else:
            amount=int(order["Докупить"].sum())
            st.write(f"Наименований — **{len(order)}** · К заказу — **{amount} экз.**")
            st.caption("В заказ попадут только недостающие книги. Сводка выше учитывает всех авторов.")
            form=printable_order(order.to_dict("records"),today,start,duration,weeks,history)
            prefix="пример" if history!="Текущий журнал" else "заказ"
            st.download_button("Сформировать заказ",form,
                               file_name=f"{prefix}-{today:%Y-%m-%d}-{duration}д-{amount}экз.pdf",
                               mime="application/pdf",type="primary",on_click="ignore",
                               help="Скачать заявку для печати на листе А4. Отправки поставщику нет.")
            with st.expander("Посмотреть состав заказа"):
                st.dataframe(order[["Автор","Название","В фонде","Докупить"]],hide_index=True,
                             use_container_width=True)
    if author=="Все авторы":
        st.dataframe(by_author)
    st.dataframe(selected,hide_index=True)
    st.caption("Это ориентир для проверки наличия. При неравномерном спросе и задержках расчёт не гарантирует выдачу в день обращения.")
    checks=backtest([x["issued"] for x in loans],start)
    if checks:
        with st.expander("Проверка прогноза числа выдач по неделям"):
            st.dataframe(pd.DataFrame(checks,columns=["Начало","Прогноз","Факт","Ошибка по модулю"]),hide_index=True)
            st.write(f"Средняя абсолютная ошибка в выдачах: {sum(x[3] for x in checks)/len(checks):.2f}.")



def profile(db,user,identity):
    from staff_views import sign_out
    st.title("Личный кабинет")
    st.text("Логин · "+user)
    st.text("Роль · "+identity["role"])
    if identity.get("reader_id"):
        st.text(f"Читательский билет № {identity['reader_id']}")
    st.subheader("Сменить пароль")
    st.caption("После изменения войдите заново на всех устройствах.")
    with st.form("personal_password",clear_on_submit=True):
        current=st.text_input("Текущий пароль",type="password",max_chars=128)
        new=st.text_input("Новый пароль",type="password",max_chars=128,help="От 10 до 128 символов")
        repeat=st.text_input("Повторите новый пароль",type="password",max_chars=128)
        if st.form_submit_button("Сменить пароль",type="primary",
                help="Сохранит новый пароль для следующего входа на портал."):
            if new!=repeat:
                st.error("Пароли не совпадают.")
                return
            try:
                db.change_own_password(st.session_state.get("session_version"), current,new)
            except ValueError as exc:
                st.error(str(exc))
                return
            sign_out()
            st.session_state["auth_message"]="Пароль изменён. Войдите с новым паролем."
            st.rerun()
    if identity["role"]==ADMIN:
        st.info("Для смены пароля другого пользователя откройте «Доступ» → «Сменить пароль или отозвать доступ».")
    elif identity["role"]==DIRECTOR:
        st.info("Свой доступ можно восстановить у администратора. Пароли библиотекарей и читателей меняются в разделе «Доступ».")
    else:
        st.info("Если забыли пароль, руководитель библиотеки может назначить новый.")


def menu_hints(role):
    """Подсказки следуют за порядком разделов текущей роли."""
    import json
    tips = {
        "Обзор фонда": "Проверьте, сколько книг свободно, на руках и в брони. Сравните выдачи за разные периоды.",
        "Контроль работы": "Сверьте посещения, действия сотрудников и подтверждения от читателей.",
        "Спрос и закупки": "Выберите срок выдачи, оцените нехватку книг и сформируйте заказ в PDF.",
        "Посетители": "Выберите читателя, чтобы отметить визит, записать запрос или ограничить выдачу.",
        "Спрос на книги": "Сравните спрос по жанрам и выберите свободную книгу для читателя.",
        "Объявления": "Опубликуйте новость для читателей или снимите её с витрины.",
        "Оценка модели": "Сравните прогнозы с фактическими возвратами и проверьте качество рекомендаций.",
        "Главная": "Посмотрите сводку дня и узнайте, кому пора напомнить о возврате.",
        "Выдачи": "Оформите выдачу, примите возврат или проверьте журнал операций.",
        "Читатели": "Найдите читателя по билету, проверьте историю выдач или заведите новый формуляр.",
        "Каталог": "Найдите книгу, добавьте новое издание или измените число экземпляров.",
        "Работа с долгами": "Найдите просроченные книги, запишите результат звонка или продлите срок.",
        "Риски и блокировки": "Проверьте просрочки, риск задержки и причины ограничений.",
        "Подбор книг": "Выберите читательский билет и сравните рекомендации по интересам и прогнозу модели.",
        "Напоминания": "Узнайте, кому напомнить о возврате в первую очередь с учётом срока и риска просрочки.",
        "Брони": "Проверьте, кто забронировал книгу и до какого дня её нужно забрать.",
        "Для вас": "Посмотрите личные рекомендации, сообщения и популярные книги.",
        "Найти книгу": "Найдите книгу, прочитайте отрывок и забронируйте свободный экземпляр.",
        "Моя полка": "Проверьте свои брони, отложенные книги и сроки возврата.",
        "Мои интересы": "Отметьте любимые жанры и темы для персональных рекомендаций.",
        "Личный кабинет": "Проверьте данные своей учётной записи или смените пароль.",
    }
    if role == DIRECTOR:
        tips["Риски и блокировки"] = "Изучите причины блокировок и оформите решение после беседы с читателем."
    if role == ADMIN:
        tips["Доступ"] = "Создайте учётную запись, сбросьте пароль или отзовите доступ."
    elif role == DIRECTOR:
        tips["Доступ"] = "Сбросьте пароль читателя или библиотекаря и выдайте временный пароль."
    # Значения берём только из словаря приложения. Наведение не запускает Python.
    sidebar = ".stApp [data-testid=stSidebar]"
    group = ".st-key-library_menu [role=radiogroup] > label"
    items = f"{sidebar} {group}"
    active = (f":is({items}:hover, {sidebar} summary:hover, "
              f"{sidebar}:not(:has(label:hover,button:hover,summary:hover)) "
              f":is({group}:has(input:focus-visible),summary:focus-visible))")
    rules = [f"{items}:nth-of-type({i}){{--hint:{json.dumps(tips[name],ensure_ascii=False)}}}"
             for i,name in enumerate(MENUS[role],1)]
    css = """
    ITEM {cursor:pointer;transition:background-color .14s,box-shadow .14s}
    ITEM:has(input:focus-visible) {outline:2px solid #78f7e6;outline-offset:-2px}
    ITEM:is(:hover,:has(input:focus-visible)) {
        background:#1b4457;box-shadow:inset 3px 0 #67edd7,inset 0 0 0 1px #408791;
    }
    ITEM:is(:hover,:has(input:focus-visible)) p {color:#b4fff3!important}
    ITEM:has(input:checked):hover {background:#205466}
    .stApp [data-testid=stSidebar] summary {
        --hint:"Откройте инструкции по работе с разделами вашего меню.";
    }
    @media (hover:hover) {
        ACTIVE {anchor-name:--menu-item}
        ACTIVE::after {
            content:var(--hint);pointer-events:none;position:fixed;z-index:100000;
            left:clamp(8px,350px,100vw - 18rem);top:40vh;width:min(17rem,80vw);box-sizing:border-box;
            font:500 14px/1.45 "Source Sans Pro",sans-serif;white-space:normal;
            color:#e4fffa;background:#102e43;border:1px solid #40878e;
            border-left:3px solid #5ae6d0;border-radius:12px;padding:12px 15px;
            box-shadow:0 10px 24px #02091366;animation:menu-hint-in .12s .28s backwards;
        }
        @supports (top:anchor(center)) {
            ACTIVE::after {
                position-anchor:--menu-item;left:clamp(8px,calc(anchor(right) + 32px),100vw - 18rem);
                top:clamp(10px,calc(anchor(center) - 30px),100dvh - 128px);bottom:auto;
            }
        }
        @keyframes menu-hint-in {from {opacity:0} to {opacity:1}}
    }
    @media (hover:none) {
        ITEM:has(input:checked) [data-testid=stMarkdownContainer]::after {
            content:var(--hint);display:block;white-space:normal;
            color:#c2dfe9;font:400 14px/1.4 "Source Sans Pro",sans-serif;margin:4px 0;
        }
    }
    @media (prefers-reduced-motion:reduce) {
        ITEM,ACTIVE::after {animation:none!important;transition:none}
    }
    .stApp [data-testid=stSidebar] :is(summary,[data-testid=stButton] button):hover {
        background:#1b4457!important;box-shadow:inset 0 0 0 1px #52cabd;border-radius:8px;
    }
    """
    st.html("<style>"+"".join(rules)+css.replace("ITEM",items).replace("ACTIVE",active)+"</style>")


def role_help(role, section):
    """В боковой панели доступны только инструкции для текущей роли."""
    menu_hints(role)
    guide = {
        "Личный кабинет": "Введите текущий пароль. Дважды введите новый пароль длиной от 10 символов и нажмите «Сменить пароль». Закончив работу на общем компьютере, нажмите «Выйти».",
        "Для вас": "Сначала проверьте сообщения и ближайшую дату возврата. Нажмите «Подтверждаю получение», чтобы библиотекарь узнал, что вы прочитали сообщение. Выберите топ по спросу или интересам, прогноз модели или редкие находки. Включите фильтры, чтобы оставить только доступные или ещё не прочитанные книги. Нажмите «Листать» у нужной книги.",
        "Найти книгу": "Введите автора, название, тему или жанр. Чтобы читать без сети, отметьте «Фрагмент без интернета». Нажмите «Листать», затем «Далее». В обзоре книги кнопка «Читать фрагмент» открывает текст у источника в новой вкладке. Кнопка «Хочу прочитать» сохраняет название без брони. Чтобы отложить экземпляр, нажмите «Забронировать».",
        "Моя полка": "Нажмите на название или «Листать». Посмотрите аннотацию и фрагмент. Дату получения смотрите на полке. Заберите книгу по билету до конца второго дня после оформления брони. Если планы изменились, нажмите «Снять с полки». В «Моих выдачах» проверьте срок каждой книги. За продлением обратитесь к библиотекарю.",
        "Мои интересы": "Отметьте несколько жанров и тем. Нажмите «Сохранить интересы», затем откройте «Для вас». При подборе учитывается совпадение с любым выбранным вариантом. Чтобы убрать предпочтения, снимите все галочки и сохраните выбор.",
        "Главная": "Нажмите «Подробнее» под нужным показателем. Для связи по одной выдаче выберите её номер и откройте карточку. Для массового напоминания проверьте список просрочек и нажмите кнопку отправки. Повторное напоминание по той же просрочке в этот день не требуется.",
        "Посетители": "Найдите читателя по имени или номеру билета. Отметьте один визит при входе. В разделе «Предупреждения и ограничения» можно сменить читателя. Оба списка, статистика и журнал относятся к одному билету. Перед приостановкой укажите причину и подтвердите имя и номер билета. Если экземпляров не хватило, выберите книгу и запишите запрос. При просрочке проверьте историю читателя. Можно отправить предупреждение или указать причину досрочной приостановки выдач.",
        "Спрос на книги": "Выберите период, жанр и размер рейтинга. В «Весь фонд» входят и книги без запросов. Чтобы рекомендовать книгу, проверьте наличие и прочитайте аннотацию. В блоке «Стоит напомнить читателю» выберите срок с последнего возврата. Ниже проверьте, какие книги нужны другим читателям. Выберите выдачу и отправьте просьбу вернуть книгу, если её уже дочитали. Срок действующей выдачи при этом сохраняется.",
        "Выдачи": "Выберите «Выдать книгу», проверьте билет, экземпляр и срок. Нажмите «Зарегистрировать выдачу». При возврате выберите «Принять возврат», сверьте номер выдачи, укажите дату и оценку читателя, если он её сообщил. Подтвердите возврат и проверьте журнал.",
        "Брони": "Сверьте номер билета и дату в столбце «Забрать до». Перейдите в «Выдачи», выберите владельца брони и нужную книгу. После оформления выдачи бронь снимается автоматически.",
        "Подбор книг": "Выберите билет. Сравните варианты по числу выдач, интересам и прогнозу модели. Нажмите «Выбрать», согласуйте срок и оформите выдачу. При возврате запишите оценку, чтобы проверить качество подбора.",
        "Читатели": "Найдите читателя по имени, билету или контакту. Раскройте формуляр, проверьте историю и просрочки. Для нового билета раскройте «Добавить или изменить читателя», выберите «Новый читатель», заполните данные и сохраните. Для входа на портал администратор связывает логин с билетом.",
        "Каталог": "Сначала поищите книгу в фонде. Выберите существующую запись или добавьте новую. Укажите автора, название, жанр, тему и общее число экземпляров. Сохраните книгу. Аннотацию, обложку и фрагмент для чтения сохраните отдельно в оформлении.",
        "Работа с долгами": "Выберите просроченную выдачу. Отправьте напоминание в кабинет читателя или запишите результат разговора и дату следующего контакта. При согласованном продлении укажите число дней и подтвердите новый срок. Прошлая задержка останется в истории.",
        "Напоминания": "Вверху проверьте уже просроченные выдачи. Для книг, срок которых ещё не прошёл, выберите порядок очереди. Случайный лес оценивает риск пропустить срок. Используйте эту оценку для выбора очерёдности связи. Блокировки зависят от фактов нарушения.",
        "Риски и блокировки": "Сначала проверьте список тех, кому до блокировки осталась одна или две просрочки. В истории можно показать только эту группу, все события или отдельный статус. Сверьте номер билета, даты и основания. Показатель за 30 дней показывает, какая доля книг оставалась у читателя через 30 дней после срока. В расчёт входят только выдачи, для которых эти 30 дней уже прошли. Смотрите и на размер выборки. Один случай из двух и пять из десяти дают одинаковые 50 %. Это история задержек, по ней нельзя установить утрату книги.",
        "Обзор фонда": "Выберите период. Сравните популярные книги и жанры, затем откройте выдачи по месяцам. Для проверки подбора посмотрите на число оценённых возвратов и средний квадрат ошибки. При одинаковой выборке меньшая ошибка означает более точный прогноз.",
        "Контроль работы": "Выберите период и сравните очные визиты и входы на портал. Сверьте действия сотрудников с подтверждениями читателей. Укажите число дней задержки для проверки, затем откройте журнал операций. Установленный здесь порог меняет только отчёт.",
        "Спрос и закупки": "Для текущего плана выберите «Текущий журнал». Измените плановый срок пользования и сравните потребность в экземплярах с запасом. Перед закупкой проверьте неудовлетворённые запросы. В поле «Показать книги» выберите автора или весь фонд. Проверьте состав заказа и нажмите «Сформировать заказ». Откройте скачанный PDF и выберите печать на А4. В заявку включены только недостающие экземпляры. При нулевой потребности заявка не создаётся. Учебный пример позволяет проверить расчёт на фиксированной дате.",
        "Объявления": "Заполните форму и нажмите «Опубликовать на витрине». Проверьте текст в списке. Когда объявление утратит актуальность, нажмите «Снять с витрины».",
        "Оценка модели": "В «Результате проверки» посмотрите метрики модели просрочки. В «Историческом примере» сравните порядок напоминаний на одних и тех же выдачах. В «Подборе книг» отдельно оцените прогноз читательских оценок.",
    }
    reset = "Выберите логин, задайте временный пароль от 10 символов и нажмите «Сбросить пароль». Передайте его лично владельцу. При следующем входе он дважды введёт свой новый пароль."
    if role == ADMIN:
        guide["Доступ"] = "Выберите роль. Для читателя выберите свободный билет. Введите уникальный логин и пароль от 10 символов и нажмите «Создать доступ». Для отчётов нужен отдельный вход руководителя.\n\n" + reset + "\n\nЧтобы закрыть доступ, проверьте логин, отметьте подтверждение и нажмите «Отозвать доступ». Формуляр сохраняется."
    elif role == DIRECTOR:
        guide["Доступ"] = "Вы можете сбросить пароль библиотекаря или читателя. " + reset + " Создать или отозвать доступ может администратор."
        guide["Посетители"] += " Для отдельной приостановки выдач и броней укажите основание. После проверки снимите это ограничение вручную."
        guide["Риски и блокировки"] += " Сравните причины ограничений. При бессрочной блокировке сначала проведите беседу с читателем, затем оформите решение о снятии. После снятия начинается новый цикл нарушений."
    with st.sidebar.expander("❓ Справка"):
        st.caption("Здесь собраны инструкции для вашей роли. На телефоне краткая подсказка появится под выбранным разделом.")
        st.markdown(f"**{section}**")
        st.write(guide.get(section, "Выберите раздел в боковом меню."))
        if role!=ADMIN:
            st.caption("Кнопка «Подробнее» под показателем открывает его состав и пояснение. Для длинного списка доступен поиск. Закройте окно, чтобы вернуться к тем же фильтрам.")
            st.markdown("**Как считаются просрочки**")
            st.write("Задержка считается со следующего дня после срока. Одна выдача даёт одно нарушение независимо от числа дней задержки. Вернуть книги можно и во время блокировки.")
            st.markdown("- 4-я просрочка — месяц без новых выдач.\n- 8-я — три месяца.\n- 12-я — запрет новых выдач и броней до беседы с руководителем и его решения о снятии блокировки.")
            st.write("Предупреждения и ручные ограничения учитываются отдельно. При задержке свяжитесь с библиотекарем." if role == READER else "Ручные ограничения учитываются отдельно. Проверьте все действующие основания перед выдачей.")
        st.markdown(f"**Другие разделы · {role}**")
        for item in MENUS[role]:
            if item != section and item in guide:
                st.markdown(f"**{item}**")
                st.write(guide[item])

