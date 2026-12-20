"""Данные и операции мини-библиотеки."""
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import date, datetime
from zoneinfo import ZoneInfo
from hashlib import scrypt
from hmac import compare_digest
import json
from pathlib import Path
import secrets
import sqlite3
import time
import os

SCHEMA = """
CREATE TABLE IF NOT EXISTS staff (login TEXT PRIMARY KEY, salt BLOB NOT NULL, digest BLOB NOT NULL);
CREATE TABLE IF NOT EXISTS password_pending (
    login TEXT PRIMARY KEY REFERENCES staff(login) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS books (
    id INTEGER PRIMARY KEY, title TEXT NOT NULL, author TEXT NOT NULL,
    genre TEXT NOT NULL, theme TEXT NOT NULL, copies INTEGER NOT NULL CHECK(copies > 0)
);
CREATE TABLE IF NOT EXISTS readers (
    id INTEGER PRIMARY KEY, name TEXT NOT NULL, genre TEXT NOT NULL, theme TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS loans (
    id INTEGER PRIMARY KEY, book_id INTEGER NOT NULL REFERENCES books,
    reader_id INTEGER NOT NULL REFERENCES readers, issued TEXT NOT NULL, due TEXT NOT NULL,
    returned TEXT, rating INTEGER CHECK(rating BETWEEN 1 AND 5),
    CHECK(due >= issued), CHECK(returned IS NULL OR returned >= issued)
);
CREATE INDEX IF NOT EXISTS loans_book ON loans(book_id, issued);
CREATE INDEX IF NOT EXISTS loans_reader ON loans(reader_id, issued);
CREATE TABLE IF NOT EXISTS access (
    login TEXT PRIMARY KEY REFERENCES staff(login), role TEXT NOT NULL, reader_id INTEGER UNIQUE REFERENCES readers(id));
CREATE TABLE IF NOT EXISTS shelf (
    reader_id INTEGER REFERENCES readers(id), book_id INTEGER REFERENCES books(id),
    state TEXT NOT NULL, until_day TEXT, PRIMARY KEY(reader_id,book_id));
CREATE TABLE IF NOT EXISTS editions (
    book_id INTEGER PRIMARY KEY REFERENCES books(id), description TEXT, sample TEXT, cover BLOB, source TEXT);
CREATE TABLE IF NOT EXISTS news (
    id INTEGER PRIMARY KEY, title TEXT NOT NULL, body TEXT NOT NULL, expires TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS contact (
    reader_id INTEGER PRIMARY KEY REFERENCES readers(id), details TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS actions (
    id INTEGER PRIMARY KEY, loan_id INTEGER NOT NULL REFERENCES loans(id),
    day TEXT NOT NULL, result TEXT NOT NULL, follow TEXT);
CREATE TABLE IF NOT EXISTS loan_profile (
    loan_id INTEGER PRIMARY KEY REFERENCES loans(id), genre_match INTEGER, theme_match INTEGER,
    method TEXT, overall REAL, book_rate REAL, theme_rate REAL, model REAL);
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS audit (
    id INTEGER PRIMARY KEY, day TEXT NOT NULL, stamp TEXT NOT NULL,
    actor TEXT NOT NULL, event TEXT NOT NULL, reader_id INTEGER NOT NULL REFERENCES readers(id),
    loan_id INTEGER REFERENCES loans(id), detail TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS audit_day ON audit(day, event);
CREATE TABLE IF NOT EXISTS audit_start (day TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS requests (
    day TEXT NOT NULL, reader_id INTEGER NOT NULL REFERENCES readers(id),
    book_id INTEGER NOT NULL REFERENCES books(id), actor TEXT NOT NULL,
    PRIMARY KEY(day, reader_id, book_id));
CREATE TABLE IF NOT EXISTS restrictions (
    reader_id INTEGER PRIMARY KEY REFERENCES readers(id), reason TEXT NOT NULL,
    actor TEXT NOT NULL, stamp TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS notices (
    id INTEGER PRIMARY KEY, loan_id INTEGER NOT NULL REFERENCES loans(id),
    reader_id INTEGER NOT NULL REFERENCES readers(id), actor TEXT NOT NULL,
    stamp TEXT NOT NULL, message TEXT NOT NULL, confirmed TEXT);
CREATE INDEX IF NOT EXISTS notices_reader ON notices(reader_id, confirmed);
"""
BOOKS = """
SELECT b.*, count(l.id) AS issued_count, avg(l.rating) AS average_rating,
       b.copies - count(CASE WHEN l.returned IS NULL THEN l.id END) AS free
FROM books b LEFT JOIN loans l ON l.book_id=b.id GROUP BY b.id ORDER BY b.title, b.id
"""
LOANS = """
SELECT l.*, b.title, r.name AS reader
FROM loans l JOIN books b ON b.id=l.book_id JOIN readers r ON r.id=l.reader_id
"""
FEATURES = """
SELECT l.id, b.genre AS zhanr, b.theme AS tema,
 (b.genre<>'' AND instr(' | '||r.genre||' | ', ' | '||b.genre||' | ')>0 OR b.theme<>'' AND instr(' | '||r.theme||' | ', ' | '||b.theme||' | ')>0) AS v_predpochteniyah,
 (SELECT count(*) FROM loans p WHERE p.reader_id=l.reader_id AND p.issued<l.issued) AS prior_reader_loans,
 (SELECT count(*) FROM loans p WHERE p.reader_id=l.reader_id AND p.issued<l.issued
    AND (p.returned<l.issued OR p.due<l.issued)) AS prior_reader_known,
 (SELECT count(*) FROM loans p WHERE p.reader_id=l.reader_id AND p.issued<l.issued
    AND p.due<l.issued AND (p.returned IS NULL OR p.returned>p.due)) AS prior_reader_late,
 (SELECT count(*) FROM loans p WHERE p.book_id=l.book_id AND p.issued<l.issued) AS prior_book_loans,
 (SELECT round(avg(p.rating),3) FROM loans p WHERE p.book_id=l.book_id
    AND p.issued<l.issued AND p.returned<l.issued) AS prior_book_mean_rating
FROM loans l JOIN books b ON b.id=l.book_id JOIN readers r ON r.id=l.reader_id
WHERE l.returned IS NULL
"""


class Library:
    def __init__(self, path, seed):
        self.path = Path(path)
        self.seed = Path(seed)
        # Один объект базы может обслуживать несколько сеансов Streamlit.
        self._actor = ContextVar("library_actor", default=None)

    @property
    def actor(self):
        return self._actor.get()

    def set_actor(self, login):
        self._actor.set(login)

    def _require(self, conn, *roles):
        user = conn.execute("SELECT * FROM access WHERE login=?", (self.actor,)).fetchone()
        if not user or user["role"] not in roles:
            raise ValueError("Недостаточно прав для этой операции.")
        return user

    def _log(self, conn, event, reader, loan=None, detail="", actor=None):
        stamp = datetime.now(ZoneInfo("Asia/Yakutsk")).isoformat(" ", timespec="seconds")
        conn.execute("""INSERT INTO audit(day, stamp, actor, event, reader_id, loan_id, detail)
                        VALUES (?,?,?,?,?,?,?)""",
                     (stamp[:10], stamp, actor or self.actor or "Без учётной записи",
                      event, reader, loan, detail))
        return stamp

    @staticmethod
    def _check_reader(conn, reader):
        if not conn.execute("SELECT 1 FROM readers WHERE id=?", (reader,)).fetchone():
            raise ValueError("Читатель не найден.")

    @staticmethod
    def _check_restriction(conn, reader):
        if conn.execute("SELECT 1 FROM restrictions WHERE reader_id=?", (reader,)).fetchone():
            raise ValueError("Новые выдачи и брони временно ограничены. Обратитесь к библиотекарю.")

    @staticmethod
    def _month_after(day,months=1):
        from calendar import monthrange
        y, m = divmod(day.year*12+day.month-1+months,12)
        m+=1
        return date(y, m, min(day.day, monthrange(y, m)[1]))

    @classmethod
    def _discipline(cls, conn, rid, today):
        from datetime import timedelta
        # Один случай на выдачу. Продление после срока сохраняет первое нарушение.
        late = {r["id"]:date.fromisoformat(r["due"]) for r in conn.execute(
            "SELECT id,due FROM loans WHERE reader_id=? AND due<? AND (returned IS NULL OR returned>due)",
            (rid, today.isoformat()))}
        for row in conn.execute("""SELECT a.loan_id,a.day,a.result FROM actions a JOIN loans l ON l.id=a.loan_id
                WHERE l.reader_id=? AND a.day<=? AND a.result LIKE 'Продление с %'""",(rid,today.isoformat())):
            try:
                due = date.fromisoformat(row["result"].split()[2])
            except (ValueError, IndexError):
                continue
            if due.isoformat() < row["day"]:
                late[row["loan_id"]] = min(due,late.get(row["loan_id"],due))
        # Отдельный архив старых формуляров существует только в демонстрационной базе.
        history = {r["id"]:(date.fromisoformat(r["due"]),date.fromisoformat(r["returned"]) if r["returned"] else None)
                   for r in conn.execute("SELECT id,due,returned FROM loans WHERE reader_id=?",(rid,))}
        demo = rid in (4,12) and bool(conn.execute("SELECT 1 FROM settings WHERE key='demo_logins'").fetchone())
        if demo:
            batches = [date(2026,7,18),date(2026,11,7)]
            if rid==12:
                batches.insert(0,date(2025,12,10))
            for batch,day in enumerate(batches):
                for i in range(4):
                    due=day-timedelta(days=4-i)
                    if due<today:
                        key=-(1+4*batch+i)
                        late[key]=due
                        delay=36 if i < (2 if rid==4 else 3) else 6
                        history[key]=(due,due+timedelta(days=delay))
        for key,due in late.items():
            history[key]=(due,history[key][1])
        observed=[(due,returned) for due,returned in history.values() if due+timedelta(days=30)<=today]
        missing=sum(returned is None or returned>due+timedelta(days=30) for due,returned in observed)
        events=sorted((due+timedelta(days=1),loan) for loan,due in late.items())
        journal=list(conn.execute("""SELECT day,event,detail,loan_id,actor FROM audit WHERE reader_id=?
            AND event IN ('Предупреждение','Пауза выдач','Ограничение','Снятие','После беседы')
            AND day<=? ORDER BY id""",(rid,today.isoformat())))
        releases=[r for r in journal if r["event"]=="После беседы"]
        blocks=[]
        count=0
        permanent=False
        until=None
        manual=False
        warning=None
        released=None
        for day,loan in events:
            if permanent or (released and day<=released):
                continue
            count+=1
            if count not in (4,8,12):
                continue
            end=cls._month_after(day,1 if count==4 else 3) if count<12 else None
            note=""
            permanent=count==12
            if permanent and releases and date.fromisoformat(releases[0]["day"])>=day:
                decision=releases.pop(0)
                end=date.fromisoformat(decision["day"])
                note=decision["actor"]+" · "+decision["detail"]
                permanent=False
            blocks.append(dict(start=day,end=end,reason=f"{count} просрочек",actor="Автоматически",
                               note=note,source="Архив (демо)" if loan<0 else f"Выдача № {loan}"))
            if note:
                released=end
                count=0
            until=end
        director=None
        for row in journal:
            day=date.fromisoformat(row["day"])
            kind=row["event"]
            if kind=="Предупреждение":
                if events and row["loan_id"]==events[-1][1]:
                    warning=row["day"]
            elif kind=="Снятие":
                if director:
                    director["end"]=day
                    director=None
            elif kind in ("Пауза выдач","Ограничение"):
                end=cls._month_after(day) if kind=="Пауза выдач" else None
                record=dict(start=day,end=end,reason=kind,actor=row["actor"],note=row["detail"],source="Вручную")
                blocks.append(record)
                if end is None:
                    director=record
                elif not until or end>until:
                    until,manual=end,True
        active=conn.execute("SELECT count(*) FROM loans WHERE reader_id=? AND returned IS NULL AND due<?",
                            (rid,today.isoformat())).fetchone()[0]
        return dict(total=len(late),left=0 if permanent else 4-count%4,cycle=count,
                    until=until if until and today<until and not permanent else None,
                    warning=warning,manual=manual,last=events[-1][1] if events and events[-1][1]>0 else None,
                    active=active,permanent=permanent,history=sorted(blocks,key=lambda b:b["start"],reverse=True),
                    director=director,missing=missing,observed=len(observed),demo=demo,
                    risk=100*missing/len(observed) if observed else None,
                    as_of=today,
                    return_details={k:dict(late=k in late,due=due.isoformat(),
                       returned=ret.isoformat() if ret and ret<=today else None,
                       observed=due+timedelta(days=30)<=today,
                       missing=ret is None or ret>due+timedelta(days=30))
                       for k,(due,ret) in history.items()},
                    archive=[{"Срок":due.isoformat(),"Возврат":ret.isoformat() if ret<=today else "—",
                              "Дней задержки":(min(ret,today)-due).days}
                             for k,(due,ret) in history.items() if k<0])

    def release_after_meeting(self,rid,decision,confirmed):
        with self.connect(write=True) as conn:
            self._require(conn,"Руководитель библиотеки")
            info=self._discipline(conn,rid,datetime.now(ZoneInfo("Asia/Yakutsk")).date())
            if not info["permanent"] or not confirmed or not decision.strip():
                raise ValueError("Для снятия бессрочной блокировки подтвердите беседу и запишите решение.")
            self._log(conn,"После беседы",rid,detail=decision.strip()[:500])



    def discipline(self,rid):
        with self.connect() as conn:
            return self._discipline(conn,rid,datetime.now(ZoneInfo("Asia/Yakutsk")).date())

    def overdue_action(self,rid,block=False,reason=""):
        with self.connect(write=True) as conn:
            self._require(conn,"Библиотекарь","Руководитель библиотеки")
            today = datetime.now(ZoneInfo("Asia/Yakutsk")).date()
            info = self._discipline(conn,rid,today)
            if not info["active"]:
                raise ValueError("У читателя нет текущих просрочек.")
            if block:
                if info["permanent"] or info["until"] or info["director"] or not reason.strip():
                    raise ValueError("Проверьте срок блокировки и укажите причину.")
                self._log(conn,"Пауза выдач",rid,info["last"],f"Возобновление {self._month_after(today)}. {reason.strip()[:300]}")
            else:
                if info["warning"]==today.isoformat():
                    raise ValueError("Сегодня предупреждение уже отправлено.")
                self._log(conn,"Предупреждение",rid,info["last"],f"Просрочек за всё время — {info['total']}")

    def visit(self, reader_id):
        with self.connect(write=True) as conn:
            self._require(conn, "Руководитель библиотеки", "Библиотекарь")
            self._check_reader(conn, reader_id)
            self._log(conn, "Визит", reader_id)

    def request_book(self, reader_id, book_id):
        """Невыполненный запрос. Не создаёт очередь, бронь или выдачу."""
        with self.connect(write=True) as conn:
            self._require(conn, "Руководитель библиотеки", "Библиотекарь")
            self._check_reader(conn, reader_id)
            day = datetime.now(ZoneInfo("Asia/Yakutsk")).date().isoformat()
            book = conn.execute("""SELECT title, copies -
                                  (SELECT count(*) FROM loans WHERE book_id=? AND returned IS NULL) -
                                  (SELECT count(*) FROM shelf WHERE book_id=? AND state='Бронь'
                                   AND until_day>=? AND reader_id<>?) AS available
                                  FROM books WHERE id=?""",
                                (book_id, book_id, day, reader_id, book_id)).fetchone()
            if not book:
                raise ValueError("Книга не найдена.")
            if book["available"] > 0:
                raise ValueError("Есть экземпляр, доступный этому читателю.")
            if not conn.execute("INSERT OR IGNORE INTO requests VALUES (?,?,?,?)",
                                (day, reader_id, book_id, self.actor)).rowcount:
                raise ValueError("Сегодня запрос этого читателя на эту книгу уже учтён.")
            self._log(conn, "Нет книги", reader_id, detail=f"№{book_id} · {book['title']}")

    def restrict(self, reader_id, reason):
        with self.connect(write=True) as conn:
            self._require(conn, "Руководитель библиотеки")
            self._check_reader(conn, reader_id)
            if reason is None:
                removed = conn.execute("DELETE FROM restrictions WHERE reader_id=? RETURNING reason",
                                       (reader_id,)).fetchone()
                if not removed:
                    raise ValueError("Ограничение уже снято.")
                self._log(conn, "Снятие", reader_id, detail=removed["reason"])
                return
            reason = reason.strip()
            if not reason or len(reason) > 500:
                raise ValueError("Укажите причину ограничения, не более 500 символов.")
            stamp = self._log(conn, "Ограничение", reader_id, detail=reason)
            conn.execute("INSERT OR REPLACE INTO restrictions VALUES (?,?,?,?)",
                         (reader_id, reason, self.actor, stamp))

    @staticmethod
    def _demand(conn, day):
        from datetime import timedelta
        return [dict(r) for r in conn.execute("""
            WITH busy AS (
              SELECT b.*, (SELECT count(*) FROM loans WHERE book_id=b.id AND issued>=? AND issued<=?) AS count28
              FROM books b WHERE b.copies <=
                (SELECT count(*) FROM loans WHERE book_id=b.id AND returned IS NULL) +
                (SELECT count(*) FROM shelf WHERE book_id=b.id AND state='Бронь' AND until_day>=?)
            ), pending AS (
              SELECT DISTINCT q.reader_id,q.book_id FROM requests q
              WHERE q.day>=? AND q.day<=? AND NOT EXISTS
                (SELECT 1 FROM loans l WHERE l.reader_id=q.reader_id AND l.book_id=q.book_id
                 AND (l.issued>=q.day OR l.returned IS NULL))
                AND NOT EXISTS (SELECT 1 FROM shelf s WHERE s.reader_id=q.reader_id AND s.book_id=q.book_id
                                AND s.state='Бронь' AND s.until_day>=?)
            )
            SELECT l.id,l.reader_id,l.due,b.title,b.count28,b.copies,r.name,
              (SELECT count(*) FROM pending p WHERE p.book_id=b.id AND p.reader_id<>l.reader_id) AS waiting
            FROM loans l JOIN busy b ON b.id=l.book_id JOIN readers r ON r.id=l.reader_id
            WHERE l.returned IS NULL AND l.due>?
              AND (b.count28>2*b.copies OR EXISTS
                (SELECT 1 FROM pending p WHERE p.book_id=b.id AND p.reader_id<>l.reader_id))
            ORDER BY waiting DESC,b.count28 DESC,l.due,l.id""",
            ((day-timedelta(days=27)).isoformat(),day.isoformat(),day.isoformat(),
             (day-timedelta(days=6)).isoformat(),day.isoformat(),day.isoformat(),day.isoformat()))]

    def demand(self, today):
        with self.connect() as conn:
            return self._demand(conn,today)

    def notify(self, loan_id, early=False, overdue_only=False):
        """Напоминание внутри портала, только по действующей выдаче."""
        with self.connect(write=True) as conn:
            self._require(conn, "Руководитель библиотеки", "Библиотекарь")
            row = conn.execute("""SELECT l.reader_id,l.due,b.title FROM loans l
                               JOIN books b ON b.id=l.book_id WHERE l.id=? AND l.returned IS NULL""",
                               (loan_id,)).fetchone()
            if not row:
                raise ValueError("Выдача уже закрыта или отсутствует.")
            reader = row["reader_id"]
            if not conn.execute("SELECT 1 FROM access WHERE reader_id=? AND role='Читатель'",
                                (reader,)).fetchone():
                raise ValueError("У читателя нет доступа к порталу. Выберите другой способ связи.")
            due = date.fromisoformat(row["due"]).strftime("%d.%m.%Y")
            text = f"«{row['title']}». Срок возврата — {due}. Для продления обратитесь к библиотекарю."
            current_day=datetime.now(ZoneInfo("Asia/Yakutsk")).date().isoformat()
            if overdue_only and row["due"]>=current_day:
                raise ValueError("Срок ещё не прошёл.")
            if not early and row["due"]<current_day:
                text=f"Срок возврата книги «{row['title']}» истёк {due}. Пожалуйста, верните книгу или свяжитесь с библиотекарем для продления."
            if not early and conn.execute("""SELECT 1 FROM notices WHERE loan_id=? AND substr(stamp,1,10)=?
                                          AND message NOT LIKE 'Если вы уже дочитали%'""",(loan_id,current_day)).fetchone():
                raise ValueError("Сегодня напоминание уже отправляли.")
            if early:
                from datetime import timedelta
                day = datetime.now(ZoneInfo("Asia/Yakutsk")).date()
                signal = next((x for x in self._demand(conn,day) if x["id"]==loan_id),None)
                if not signal:
                    raise ValueError("Спрос или доступность изменились. Обновите список.")
                if conn.execute("""SELECT 1 FROM notices WHERE loan_id=? AND message LIKE 'Если вы уже дочитали%'
                                   AND stamp>=?""",(loan_id,(day-timedelta(days=6)).isoformat())).fetchone():
                    raise ValueError("За последние семь дней просьбу о досрочном возврате уже отправляли.")
                text = (f"Если вы уже дочитали «{row['title']}», пожалуйста, верните книгу по возможности раньше. "
                        f"На неё есть спрос. Если ещё читаете, срок остаётся прежним — {due}.")
            stamp = self._log(conn, "Уведомление", reader, loan_id, text)
            if conn.execute("""SELECT 1 FROM notices WHERE loan_id=? AND message=?
                             AND substr(stamp,1,10)=?""", (loan_id, text, stamp[:10])).fetchone():
                raise ValueError("Сегодня такое напоминание уже отправляли.")
            return conn.execute("""INSERT INTO notices(loan_id,reader_id,actor,stamp,message)
                                 VALUES (?,?,?,?,?)""", (loan_id, reader, self.actor, stamp, text)).lastrowid

    def acknowledge(self, notice_id):
        with self.connect(write=True) as conn:
            reader = self._require(conn, "Читатель")["reader_id"]
            row = conn.execute("""SELECT loan_id FROM notices WHERE id=? AND reader_id=?
                               AND confirmed IS NULL""", (notice_id, reader)).fetchone()
            if not row:
                raise ValueError("Уведомление недоступно или уже подтверждено.")
            stamp = self._log(conn, "Подтверждение", reader, row["loan_id"], f"Уведомление №{notice_id}")
            conn.execute("UPDATE notices SET confirmed=? WHERE id=?", (stamp, notice_id))

    @contextmanager
    def connect(self, write=False):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.path, timeout=8)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA foreign_keys=ON")
            if write:
                conn.execute("BEGIN IMMEDIATE")
            with conn:
                yield conn
        finally:
            conn.close()

    def initialize(self):
        with self.connect() as conn:
            conn.executescript(SCHEMA)
        with self.connect(write=True) as conn:
            conn.execute("""INSERT INTO audit_start(day)
                            SELECT coalesce((SELECT min(day) FROM audit),?)
                            WHERE NOT EXISTS (SELECT 1 FROM audit_start)""",
                         (datetime.now(ZoneInfo("Asia/Yakutsk")).date().isoformat(),))
            conn.execute("""INSERT OR IGNORE INTO access(login,role)
                            SELECT login,'Администратор' FROM staff
                            WHERE NOT EXISTS (SELECT 1 FROM access)""")
            if not conn.execute("SELECT 1 FROM access WHERE role='Администратор'").fetchone():
                conn.execute("""UPDATE access SET role='Администратор' WHERE login=(
                    SELECT login FROM access WHERE role='Руководитель библиотеки'
                    ORDER BY login='admin' DESC,login LIMIT 1)""")
            if not conn.execute("SELECT 1 FROM settings WHERE key='seed_loaded'").fetchone():
                if os.environ.get("LIBRARY_EMPTY") != "1":
                    seed = json.loads(self.seed.read_text(encoding="utf-8-sig"))
                    conn.executemany("INSERT INTO books VALUES (?, ?, ?, ?, ?, ?)", seed["books"])
                    conn.executemany("INSERT INTO readers VALUES (?, ?, ?, ?)", seed["readers"])
                    conn.executemany("INSERT INTO loans VALUES (?, ?, ?, ?, ?, ?, ?)", seed["loans"])
                conn.execute("INSERT INTO settings VALUES ('seed_loaded')")
            if not conn.execute("SELECT 1 FROM settings WHERE key='editions1'").fetchone():
                extra = self.seed.parent / "editions.json"
                if extra.is_file() and self.seed.is_file():
                    titles = {b[0]:b[1:3] for b in json.loads(self.seed.read_text(encoding="utf-8-sig"))["books"]}
                    for k,item in json.loads(extra.read_text(encoding="utf8")).items():
                        conn.execute("""INSERT OR IGNORE INTO editions(book_id,description,sample,source)
                             SELECT id,?,?,? FROM books WHERE id=? AND title=? AND author=?""",
                             (item["description"],item.get("text",""),item.get("source",""),int(k),*titles[int(k)]))
                conn.execute("INSERT INTO settings VALUES ('editions1')")
            conn.execute("""INSERT OR IGNORE INTO loan_profile(loan_id,genre_match,theme_match)
                SELECT l.id, b.genre<>'' AND instr(' | '||r.genre||' | ', ' | '||b.genre||' | ')>0, b.theme<>'' AND instr(' | '||r.theme||' | ', ' | '||b.theme||' | ')>0
                FROM loans l JOIN readers r ON r.id=l.reader_id JOIN books b ON b.id=l.book_id""")

    def account_exists(self):
        with self.connect() as conn:
            return conn.execute("SELECT 1 FROM staff LIMIT 1").fetchone() is not None

    @staticmethod
    def digest(password, salt):
        return scrypt(password.encode("utf-8"), salt=salt, n=2**14, r=8, p=1, dklen=32)

    def create_account(self, login, password):
        login = login.strip().casefold()
        if not (3 <= len(login) <= 64 and not any(char.isspace() for char in login)):
            raise ValueError("Логин должен содержать от 3 до 64 символов без пробелов.")
        if not 10 <= len(password) <= 128:
            raise ValueError("Пароль должен содержать от 10 до 128 символов.")
        salt = secrets.token_bytes(16)
        with self.connect(write=True) as conn:
            if conn.execute("SELECT 1 FROM staff LIMIT 1").fetchone():
                raise ValueError("Учётная запись уже создана.")
            conn.execute("INSERT INTO staff VALUES (?, ?, ?)", (login, salt, self.digest(password, salt)))
            conn.execute("INSERT INTO access VALUES (?, 'Администратор',NULL)", (login,))
        return login

    def authenticate(self, login, password, *, session=False):
        if len(login) > 64 or len(password) > 128:
            return None
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM staff WHERE login=?", (login.strip().casefold(),)).fetchone()
        digest = self.digest(password, row["salt"] if row else bytes(16))
        if row and compare_digest(digest, row["digest"]):
            if session:
                with self.connect(write=True) as conn:
                    reader = conn.execute("""SELECT reader_id FROM access JOIN staff USING(login)
                                          WHERE login=? AND salt=? AND role='Читатель'""",
                                          (row["login"], row["salt"])).fetchone()
                    if reader:
                        self._log(conn, "Вход", reader["reader_id"], actor=row["login"])
            return (row["login"], row["salt"]) if session else row["login"]
        return None

    def session_valid(self, login, version):
        with self.connect() as conn:
            return conn.execute("SELECT 1 FROM staff WHERE login=? AND salt=?",
                                (login, version)).fetchone() is not None

    def identity(self, login):
        with self.connect() as c:
            row = c.execute("SELECT * FROM access WHERE login=?", (login,)).fetchone()
            return dict(row) if row else {}

    def must_change_password(self):
        with self.connect() as c:
            return c.execute("SELECT 1 FROM password_pending WHERE login=?", (self.actor,)).fetchone() is not None

    def finish_password_reset(self, version, new, repeated):
        if new != repeated:
            raise ValueError("Пароли не совпадают. Введите новый пароль дважды.")
        if not 10 <= len(new) <= 128 or not new.strip():
            raise ValueError("Длина нового пароля должна быть от 10 до 128 символов.")
        with self.connect(write=True) as c:
            row=c.execute("""SELECT salt,digest FROM staff JOIN password_pending USING(login)
                             WHERE login=? AND salt=?""",(self.actor,version)).fetchone()
            if not row:
                raise ValueError("Временный пароль уже изменён. Войдите заново.")
            if compare_digest(self.digest(new,row["salt"]),row["digest"]):
                raise ValueError("Выберите пароль, который отличается от временного.")
            salt=secrets.token_bytes(16)
            c.execute("UPDATE staff SET salt=?,digest=? WHERE login=?",(salt,self.digest(new,salt),self.actor))
            c.execute("DELETE FROM password_pending WHERE login=?",(self.actor,))

    def change_own_password(self, version, current, new):
        if not current or len(current)>128 or not 10<=len(new)<=128:
            raise ValueError("Укажите текущий пароль и новый пароль от 10 до 128 символов.")
        if current == new:
            raise ValueError("Новый пароль должен отличаться от текущего.")
        with self.connect(write=True) as conn:
            row=conn.execute("SELECT salt,digest FROM staff WHERE login=? AND salt=?",
                             (self.actor,version)).fetchone()
            if not row or not compare_digest(self.digest(current,row["salt"]),row["digest"]):
                raise ValueError("Проверьте текущий пароль. Если пароль уже изменён, войдите заново.")
            salt=secrets.token_bytes(16)
            conn.execute("UPDATE staff SET salt=?,digest=? WHERE login=?",
                         (salt,self.digest(new,salt),self.actor))
            if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='recovery'").fetchone():
                conn.execute("DELETE FROM recovery WHERE login=?",(self.actor,))

    def manage(self, owner, login, password=None, role=None, reader=None):
        login = login.strip().casefold()
        if not (3 <= len(login) <= 64) or any(t.isspace() for t in login):
            raise ValueError("Логин должен содержать 3–64 символа без пробелов.")
        if password is not None and not 10 <= len(password) <= 128:
            raise ValueError("Пароль должен содержать 10–128 символов.")
        with self.connect(write=True) as c:
            if owner!=self.actor:
                raise ValueError("Недостаточно прав.")
            actor=self._require(c,"Администратор","Руководитель библиотеки")
            target=c.execute("SELECT role FROM access WHERE login=?",(login,)).fetchone()
            if login==owner or (target and target["role"]=="Администратор"):
                raise ValueError("Собственный пароль меняется в личном кабинете.")
            if actor["role"]=="Руководитель библиотеки" and (
                    role or password is None or not target or target["role"] not in ("Библиотекарь","Читатель")):
                raise ValueError("Руководитель может менять только пароли библиотекарей и читателей.")
            if not role and not target:
                raise ValueError("Учетная запись не найдена.")
            if role:
                if role not in ("Читатель","Библиотекарь","Руководитель библиотеки") or password is None:
                    raise ValueError("Недопустимая роль.")
                if role=="Читатель":
                    if not c.execute("SELECT 1 FROM readers WHERE id=?", (reader,)).fetchone():
                        raise ValueError("Сначала создайте карточку читателя.")
                    if c.execute("SELECT 1 FROM access WHERE reader_id=?", (reader,)).fetchone():
                        raise ValueError("Этот читатель уже имеет доступ.")
                else:
                    reader=None
                if c.execute("SELECT 1 FROM staff WHERE login=?", (login,)).fetchone():
                    raise ValueError("Логин занят.")
                salt=secrets.token_bytes(16)
                c.execute("INSERT INTO staff VALUES (?,?,?)",(login,salt,self.digest(password,salt)))
                c.execute("INSERT INTO access VALUES (?,?,?)",(login,role,reader))
            elif password is None:
                c.execute("DELETE FROM access WHERE login=?", (login,))
                c.execute("DELETE FROM staff WHERE login=?", (login,))
            else:
                salt=secrets.token_bytes(16)
                if not password.strip():
                    raise ValueError("Временный пароль не может состоять из пробелов.")
                c.execute("UPDATE staff SET salt=?,digest=? WHERE login=?", (salt,self.digest(password,salt),login))
                c.execute("INSERT OR IGNORE INTO password_pending(login) VALUES (?)",(login,))

    def stock(self, today):
        counts = {r["book_id"]:r["n"] for r in self.rows(
            "SELECT book_id,count(*) AS n FROM shelf WHERE state='Бронь' AND until_day>='"+today.isoformat()+"' GROUP BY book_id")}
        books=self.books()
        for b in books:
            b["held"]=counts.get(b["id"],0)
            b["free"]-=b["held"]
        return books

    def choose(self, reader, book, state, today):
        from datetime import timedelta
        with self.connect(write=True) as c:
            if state=="Убрать":
                c.execute("DELETE FROM shelf WHERE reader_id=? AND book_id=?",(reader,book))
                return
            if c.execute("SELECT 1 FROM loans WHERE reader_id=? AND book_id=? AND returned IS NULL",(reader,book)).fetchone():
                raise ValueError("Эта книга уже у вас.")
            until=None
            if state=="Бронь":
                self._check_restriction(c, reader)
                if self._discipline(c,reader,datetime.now(ZoneInfo("Asia/Yakutsk")).date())["permanent"]:
                    raise ValueError("Бронирование закрыто до беседы и решения руководителя.")
                n=c.execute("""SELECT copies-(SELECT count(*) FROM loans WHERE book_id=? AND returned IS NULL)
                          -(SELECT count(*) FROM shelf WHERE book_id=? AND state='Бронь' AND until_day>=?)
                          FROM books WHERE id=?""",(book,book,today.isoformat(),book)).fetchone()
                if not n or n[0]<1:
                    raise ValueError("Свободных экземпляров нет. Можно сохранить книгу на потом.")
                until=(today+timedelta(days=2)).isoformat()
            c.execute("INSERT OR REPLACE INTO shelf VALUES (?,?,?,?)",(reader,book,state,until))

    def issue_reset_code(self):
        """Вызывается только локально из консоли владельца базы."""
        code = secrets.token_hex(8).upper()
        with self.connect(write=True) as conn:
            row = conn.execute("SELECT login FROM access WHERE role='Администратор'").fetchone()
            if not row:
                raise ValueError("Сначала создайте учётную запись в приложении.")
            conn.execute("CREATE TABLE IF NOT EXISTS recovery (login TEXT PRIMARY KEY, "
                         "salt BLOB, digest BLOB, expires INTEGER, attempts INTEGER)")
            salt = secrets.token_bytes(16)
            conn.execute("INSERT OR REPLACE INTO recovery VALUES (?, ?, ?, ?, 5)",
                         (row["login"], salt, self.digest(code, salt), int(time.time()) + 600))
        return code

    def reset_password(self, code, password):
        if not 10 <= len(password) <= 128:
            raise ValueError("Пароль должен содержать от 10 до 128 символов.")
        with self.connect(write=True) as conn:
            if not conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='recovery'").fetchone():
                return False
            row = conn.execute("SELECT * FROM recovery").fetchone()
            if not row:
                return False
            if row["expires"] <= time.time():
                conn.execute("DELETE FROM recovery")
                return False
            if not compare_digest(self.digest(code.strip().upper(), row["salt"]), row["digest"]):
                conn.execute("UPDATE recovery SET attempts=attempts-1")
                conn.execute("DELETE FROM recovery WHERE attempts<=0")
                return False
            salt = secrets.token_bytes(16)
            changed = conn.execute("UPDATE staff SET salt=?, digest=? WHERE login=?",
                                   (salt, self.digest(password, salt), row["login"]))
            conn.execute("DELETE FROM recovery")
            return changed.rowcount == 1

    def rows(self, query, params=()):
        with self.connect() as conn:
            return [dict(row) for row in conn.execute(query, params)]

    def books(self):
        return self.rows(BOOKS)

    def readers(self):
        return self.rows("""
            SELECT r.*, coalesce((SELECT details FROM contact WHERE reader_id=r.id),'') AS details, count(CASE WHEN l.returned IS NULL THEN l.id END) AS open_count
            FROM readers r LEFT JOIN loans l ON l.reader_id=r.id
            GROUP BY r.id ORDER BY r.name, r.id
        """)

    def loans(self, open_only=False):
        return self.rows(LOANS + (" WHERE l.returned IS NULL" if open_only else "") + " ORDER BY l.issued DESC, l.id DESC")

    def risk_features(self):
        return self.rows(FEATURES)

    def save_book(self, book_id, title, author, genre, theme, copies):
        if not title.strip() or copies < 1:
            raise ValueError("Введите название и укажите хотя бы один экземпляр.")
        values = (title.strip(), author.strip(), genre.strip(), theme.strip(), int(copies))
        with self.connect(write=True) as conn:
            if book_id is None:
                return conn.execute("INSERT INTO books(title,author,genre,theme,copies) VALUES (?,?,?,?,?)", values).lastrowid
            borrowed = conn.execute("SELECT count(*) FROM loans WHERE book_id=? AND returned IS NULL", (book_id,)).fetchone()[0]
            from datetime import date
            borrowed += conn.execute("SELECT count(*) FROM shelf WHERE book_id=? AND state='Бронь' AND until_day>=?",
                                     (book_id,date.today().isoformat())).fetchone()[0]
            if copies < borrowed:
                raise ValueError(f"Сейчас выдано или забронировано {borrowed} экз. Укажите количество не меньше этого.")
            conn.execute("UPDATE books SET title=?,author=?,genre=?,theme=?,copies=? WHERE id=?", (*values, book_id))
            return book_id

    def save_reader(self, reader_id, name, genre, theme, details=None):
        if not name.strip():
            raise ValueError("Введите имя или обозначение читателя.")
        values = (name.strip(), genre.strip(), theme.strip())
        with self.connect(write=True) as conn:
            if reader_id is None:
                reader_id = conn.execute("INSERT INTO readers(name,genre,theme) VALUES (?,?,?)", values).lastrowid
            else:
                conn.execute("UPDATE readers SET name=?,genre=?,theme=? WHERE id=?", (*values, reader_id))
            if details is not None:
                conn.execute("INSERT OR REPLACE INTO contact VALUES (?,?)", (reader_id, details.strip()))
            return reader_id

    def record_action(self, loan_id, today, result, follow=None, extend_days=0):
        with self.connect(write=True) as conn:
            row = conn.execute("SELECT due, reader_id FROM loans WHERE id=? AND returned IS NULL", (loan_id,)).fetchone()
            if not row:
                raise ValueError("Выдача уже закрыта. Обновите список.")
            if follow and follow <= today:
                raise ValueError("Выберите дату после сегодняшнего дня.")
            if extend_days:
                from datetime import timedelta
                if not 1 <= extend_days <= 30:
                    raise ValueError("Продление возможно на 1–30 дней.")
                due = max(today, date.fromisoformat(row["due"])) + timedelta(days=extend_days)
                result = f"Продление с {row['due']} до {due.isoformat()}"
                conn.execute("UPDATE loans SET due=? WHERE id=?", (due.isoformat(), loan_id))
            conn.execute("INSERT INTO actions(loan_id,day,result,follow) VALUES (?,?,?,?)",
                         (loan_id, today.isoformat(), result, follow.isoformat() if follow else None))
            detail = result + (f". Повторный контакт {follow.isoformat()}" if follow else "")
            self._log(conn, "Продление" if extend_days else "Контакт", row["reader_id"], loan_id, detail)

    def ratings(self):
        return self.rows("""
            SELECT l.id, l.book_id, l.rating>=4 AS liked, p.method,
              p.overall,p.book_rate,p.theme_rate,p.model,
              coalesce(p.genre_match, b.genre<>'' AND instr(' | '||r.genre||' | ', ' | '||b.genre||' | ')>0) AS genre_match,
              coalesce(p.theme_match, b.theme<>'' AND instr(' | '||r.theme||' | ', ' | '||b.theme||' | ')>0) AS theme_match
            FROM loans l JOIN readers r ON r.id=l.reader_id JOIN books b ON b.id=l.book_id
            LEFT JOIN loan_profile p ON p.loan_id=l.id
            WHERE l.returned IS NOT NULL AND l.rating IS NOT NULL""")

    def issue(self, book_id, reader_id, issued, due, prediction=None):
        if due < issued:
            raise ValueError("Срок возврата не может быть раньше даты выдачи.")
        with self.connect(write=True) as conn:
            self._check_restriction(conn, reader_id)
            info = self._discipline(conn,reader_id,datetime.now(ZoneInfo("Asia/Yakutsk")).date())
            if info["permanent"]:
                raise ValueError("Выдача закрыта до беседы и решения руководителя.")
            until = info["until"]
            if until:
                raise ValueError(f"Выдача приостановлена. Получить книгу можно с {until:%d.%m.%Y}.")
            available = conn.execute("""
                SELECT copies - (SELECT count(*) FROM loans WHERE book_id=? AND returned IS NULL)
                FROM books WHERE id=?
            """, (book_id, book_id)).fetchone()
            reserved = conn.execute("""SELECT count(*) FROM shelf WHERE book_id=? AND state='Бронь'
                                    AND until_day>=? AND reader_id<>?""", (book_id,issued.isoformat(),reader_id)).fetchone()[0]
            if available is None or available[0] <= reserved:
                raise ValueError("Свободных экземпляров нет. Обновите список книг.")
            if not conn.execute("SELECT 1 FROM readers WHERE id=?", (reader_id,)).fetchone():
                raise ValueError("Читатель не найден.")
            loan_id = conn.execute(
                "INSERT INTO loans(book_id,reader_id,issued,due) VALUES (?,?,?,?)",
                (book_id, reader_id, issued.isoformat(), due.isoformat()),
            ).lastrowid

            conn.execute("DELETE FROM shelf WHERE book_id=? AND reader_id=?", (book_id,reader_id))
            from selection_model import matches
            book = conn.execute("SELECT * FROM books WHERE id=?", (book_id,)).fetchone()
            person = conn.execute("SELECT * FROM readers WHERE id=?", (reader_id,)).fetchone()
            flags = matches(book, person)
            info = prediction or {}
            conn.execute("INSERT INTO loan_profile VALUES (?,?,?,?,?,?,?,?)",
                         (loan_id, flags["genre_match"], flags["theme_match"], info.get("method"),
                          info.get("overall"), info.get("book_rate"), info.get("theme_rate"), info.get("model")))
            self._log(conn, "Выдача", reader_id, loan_id, f"Выдано {issued.isoformat()}, срок {due.isoformat()}")
            return loan_id

    def return_book(self, loan_id, returned, rating):
        with self.connect(write=True) as conn:
            row = conn.execute("SELECT issued, returned, reader_id FROM loans WHERE id=?", (loan_id,)).fetchone()
            if row is None or row["returned"] is not None:
                raise ValueError("Выдача уже закрыта или отсутствует.")
            if returned < date.fromisoformat(row["issued"]):
                raise ValueError("Дата возврата раньше даты выдачи.")
            conn.execute("UPDATE loans SET returned=?,rating=? WHERE id=?", (returned.isoformat(), rating, loan_id))
            self._log(conn, "Возврат", row["reader_id"], loan_id, f"Возвращено {returned.isoformat()}")


if __name__ == "__main__":
    import os
    import sys

    if sys.argv[1:] != ["--reset-code"]:
        sys.exit("Для получения кода запустите python library.py --reset-code")
    root = Path(__file__).resolve().parent
    path = Path(os.environ.get("LIBRARY_DB", root / ".library-data/library.sqlite3")).expanduser().resolve()
    if not path.is_file():
        print("В этой папке нет выбранной базы:", path)
        if path.name == "work.sqlite3":
            print("Эта команда только для отдельной рабочей библиотеки.")
        print("Если портал уже открыт, нажмите «Забыли пароль?» и запустите файл по указанному там пути.")
        print("Для учебной базы нужен «Сброс пароля.cmd» из папки запущенного приложения.")
        sys.exit("Данные и пароль не изменены.")
    try:
        token = Library(path, root / "data/staff_seed.json").issue_reset_code()
    except (ValueError, sqlite3.Error) as exc:
        sys.exit(str(exc))
    print("База:", path)
    print("Одноразовый код для восстановления пароля:", token)
    print("Код действует 10 минут. Введите его в разделе «Забыли пароль?».")
    print("Не передавайте код другим людям. После ввода закройте это окно.")
