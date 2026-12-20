"""Снимок каталога, псевдонимы читателей и выдачи из учебной PostgreSQL."""
import argparse
from collections import Counter, defaultdict
from datetime import date
import json
import os
from pathlib import Path

import psycopg
from psycopg import IsolationLevel

OUTPUT = Path(__file__).resolve().parent / "data" / "staff_seed.json"


def export(as_of, output):
    with psycopg.connect(os.environ.get("BIBLIOTEKA_DSN", ""), connect_timeout=7) as conn:
        conn.read_only = True
        conn.isolation_level = IsolationLevel.REPEATABLE_READ
        books = conn.execute("""
            SELECT kniga_id,nazvanie,coalesce(avtor,''),coalesce(zhanr,''),coalesce(tema,'')
            FROM kniga ORDER BY kniga_id
        """).fetchall()
        readers = conn.execute("""
            SELECT chitatel_id,coalesce(lyubimyy_zhanr,''),coalesce(lyubimaya_tema,'')
            FROM chitatel ORDER BY chitatel_id
        """).fetchall()
        loans = conn.execute("""
            SELECT vydacha_id,kniga_id,chitatel_id,data_vydachi,srok_sdachi,
                CASE WHEN data_vozvrata<=%(day)s THEN data_vozvrata END,
                CASE WHEN data_vozvrata<=%(day)s THEN otsenka END
            FROM vydacha WHERE data_vydachi<=%(day)s ORDER BY vydacha_id
        """, {"day": as_of}).fetchall()
    changes = defaultdict(Counter)
    for _, book, _, issued, _, returned, _ in loans:
        changes[book][issued] += 1
        if returned:
            changes[book][returned] -= 1
    copies = {}
    for book, events in changes.items():
        current = peak = 0
        for day in sorted(events):
            current += events[day]
            peak = max(peak, current)
        copies[book] = peak
    data = {
        "as_of": as_of.isoformat(),
        "books": [(*row, max(1, copies.get(row[0], 1))) for row in books],
        "readers": [(key, f"Читатель {key:02d}", genre, theme) for key, genre, theme in readers],
        "loans": loans,
    }
    output.write_text(json.dumps(data, ensure_ascii=False, default=date.isoformat, indent=2) + "\n", encoding="utf-8")
    print(f"Книг: {len(books)}, читателей: {len(readers)}, выдач: {len(loans)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--as-of", type=date.fromisoformat, default=date(2026, 12, 2))
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    export(args.as_of, args.output)
