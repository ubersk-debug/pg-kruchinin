"""Получение обезличенных снимков из PostgreSQL в транзакции только для чтения."""
import argparse
import csv
from datetime import date
import os
from pathlib import Path

import psycopg
from psycopg import IsolationLevel

ROOT = Path(__file__).resolve().parent


def read_query(cursor, name, as_of):
    query = (ROOT / 'sql' / name).read_text(encoding='utf-8-sig')
    cursor.execute(query, {'as_of': as_of})
    return [field.name for field in cursor.description], cursor.fetchall()


def save_csv(target, columns, rows, as_of):
    if not rows:
        raise ValueError(f'На {as_of} база не вернула ни одной записи для {target.name}.')
    with target.open('w', encoding='utf-8', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(columns)
        writer.writerows(rows)
    print(f'{len(rows)} строк на {as_of}: {target}')


def export(as_of, destination=None, books_destination=None):
    with psycopg.connect(os.environ.get('BIBLIOTEKA_DSN', ''), connect_timeout=7) as connection:
        connection.isolation_level = IsolationLevel.REPEATABLE_READ
        connection.read_only = True
        with connection.cursor() as cursor:
            features = read_query(cursor, 'priznaki.sql', as_of)
            catalogue = read_query(cursor, 'katalog.sql', as_of)
    save_csv(destination or ROOT / 'data' / 'priznaki.csv', *features, as_of)
    save_csv(books_destination or ROOT / 'data' / 'books.csv', *catalogue, as_of)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--as-of', type=date.fromisoformat, default=date(2026, 12, 2))
    parser.add_argument('--output', type=Path)
    parser.add_argument('--books-output', type=Path)
    args = parser.parse_args()
    export(args.as_of, args.output, args.books_output)
