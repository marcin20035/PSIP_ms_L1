"""Model testowy IOP dla 64 metryk BDOT10K i H3 R7/R8/R9.

Uruchamiaj WYŁĄCZNIE w env-test. Domyślnie tryb kontroli bez zapisu.
  python3 /app/python/iop_passability.py --dry-run
  python3 /app/python/iop_passability.py --apply

Model: unormowane do [0,1] cechy x_j, IVRF_j [-1,1], priorytety p_j >= 0.
Wagi w_j = p_j * n / sum(p), n = liczba niezerowych priorytetów.
IOP_raw = sum_j(x_j * IVRF_j * w_j) / n, ograniczone do [-1,1].
IOP = 2*(IOP_raw-min)/(max-min)-1: skala względna, do wizualizacji [-1,1].
Jest to adaptacja metody Pokoniecznego 2018, nie dokładna replikacja.
"""
# Wiersz 1 bloku — Tekst dokumentacji.
# Wiersz 2 bloku — Dalsza część wyrażenia lub tekstu w moduł.
# Wiersz 3 bloku — Dalsza część wyrażenia lub tekstu w moduł.
# Wiersz 4 bloku — Dalsza część wyrażenia lub tekstu w moduł.
# Wiersz 5 bloku — Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. Model: unormowane do [0,1] cechy x_j, IV.
# Wiersz 6 bloku — Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. Wagi w_j .
# Wiersz 7 bloku — Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. IOP_raw .
# Wiersz 8 bloku — Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. IOP .
# Wiersz 9 bloku — Dalsza część wyrażenia lub tekstu w moduł.
# Wiersz 10 bloku — Dalsza część wyrażenia lub tekstu w moduł.
from __future__ import annotations
# Udostępnia annotations z modułu __future__.

import argparse
# Udostępnia argparse.
import json
# Udostępnia json.
import math
# Udostępnia math.
import os
# Udostępnia os.
from pathlib import Path
# Udostępnia Path z modułu pathlib.
import re
# Udostępnia re.
import sys
# Udostępnia sys.

CONFIG_PATH = Path(__file__).with_name("iop_weights.json")
# Zapisuje wynik w CONFIG_PATH. Wywołuje Path(__file__).with_name z podanymi argumentami.
EXPECTED_COUNTS = {7: 302, 8: 1885, 9: 12460}
# Tworzy słownik dla EXPECTED_COUNTS.
NAME_RE = re.compile(r"^[a-z][a-z0-9_]*$")
# Zapisuje wynik w NAME_RE. Wywołuje re.compile z podanymi argumentami.


# [NAUKA] Sprawdza nazwę identyfikatora SQL i otacza ją cudzysłowami; nie służy do wstawiania wartości danych.
# Wejście: name.
# Ważne wywołania w tym bloku: NAME_RE.fullmatch, ValueError.
def ident(name):
# Sprawdza nazwę identyfikatora SQL i otacza ją cudzysłowami; nie służy do wstawiania wartości danych.
    if not NAME_RE.fullmatch(name):
    # Wchodzi do bloku, jeśli NAME_RE.fullmatch(name) jest fałszywe lub puste.
        raise ValueError(f"Niebezpieczna lub niepoprawna nazwa SQL: {name!r}")
        # Zgłasza wyjątek i przerywa normalny przebieg.
    return '"' + name + '"'
    # Kończy funkcję i zwraca '"' + name + '"'. Oblicza '"' + name + '"'.


# [NAUKA] Czyta 64 kryteria z JSON, sprawdza zakresy IVRF i priorytetów oraz oblicza wagi efektywne.
# Ważne wywołania w tym bloku: json.loads, set, len, sum, CONFIG_PATH.read_text.
#
# [BLOK FUNKCJI — PROSTYM JĘZYKIEM]
# PO CO: Przygotowanie wag modelu v1 z pliku JSON.
# JAK DZIAŁA: Sprawdza 64 różne klasy, poprawność nazw i zakresów liczb. Wybiera klasy z dodatnim
# priorytetem, sumuje priorytety i przelicza je na wagi efektywne.
# EFEKT / CO POWIEDZIEĆ PROWADZĄCEMU: Zwraca wiersze konfiguracji oraz liczbę aktywnych klas. Klasa
# obecna w pliku może mieć wagę zero i nie wpływać na wynik.
def read_config():
# Definiuje funkcję read_config. Ciało wykona się przy wywołaniu.
    data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    # Zapisuje wynik w data. Odczytuje dane z tekstu JSON.
    rows = data["rows"]
    # Zapisuje wynik w rows. Pobiera element lub fragment z data według indeksu lub klucza.
    if len(rows) != 64 or len({r["layer"] for r in rows}) != 64:
    # Wykonuje blok, gdy len(rows) != 64 or len({r['layer'] for r in rows}) != 64.
        raise RuntimeError("Macierz wag musi zawierać dokładnie 64 różne klasy.")
        # Zgłasza wyjątek i przerywa normalny przebieg.
    metric_columns = set()
    # Zapisuje wynik w metric_columns. Ustawia wartość lub stan wskazanego obiektu.
    for r in rows:
    # Pobiera kolejno elementy z rows i podstawia pod r.
        code, metric = r["layer"], r["metric_column"]
        # Tworzy krotkę dla (code, metric).
        ident(code)
        # Wywołuje ident z podanymi argumentami.
        ident(metric)
        # Wywołuje ident z podanymi argumentami.
        ident("norm_" + code)
        # Wywołuje ident z podanymi argumentami.
        if metric in metric_columns:
        # Wykonuje blok, gdy metric in metric_columns.
            raise RuntimeError("Zdublowany wskaźnik: " + metric)
            # Zgłasza wyjątek i przerywa normalny przebieg.
        metric_columns.add(metric)
        # Wywołuje metric_columns.add z podanymi argumentami.
        score, importance = float(r["ivrf"]), float(r["priority"])
        # Tworzy krotkę dla (score, importance).
        if not (math.isfinite(score) and -1 <= score <= 1):
        # Wchodzi do bloku, jeśli math.isfinite(score) and -1 <= score <= 1 jest fałszywe lub puste.
            raise RuntimeError("IVRF poza zakresem [-1,1]: " + code)
            # Zgłasza wyjątek i przerywa normalny przebieg.
        if not (math.isfinite(importance) and importance >= 0):
        # Wchodzi do bloku, jeśli math.isfinite(importance) and importance >= 0 jest fałszywe lub puste.
            raise RuntimeError("Waga priorytetu musi być nieujemna: " + code)
            # Zgłasza wyjątek i przerywa normalny przebieg.
        if (score == 0) != (importance == 0):
        # Wykonuje blok, gdy (score == 0) != (importance == 0).
            raise RuntimeError("IVRF i priorytet muszą być jednocześnie 0 lub niezerowe: " + code)
            # Zgłasza wyjątek i przerywa normalny przebieg.
    active = [r for r in rows if float(r["priority"]) > 0]
    # Zapisuje wynik w active. Przetwarza elementy w pętli zapisanej wewnątrz wyrażenia. Warunek if ogranicza wybór, jeśli występuje.
    if not active:
    # Wchodzi do bloku, jeśli active jest fałszywe lub puste.
        raise RuntimeError("Brak aktywnych kryteriów.")
        # Zgłasza wyjątek i przerywa normalny przebieg.
    n = len(active)
    # Zapisuje wynik w n. Zlicza elementy lub znaki.
    total_priority = sum(float(r["priority"]) for r in active)
    # Zapisuje wynik w total_priority. Dodaje kolejne wartości.
    for r in rows:
    # Pobiera kolejno elementy z rows i podstawia pod r.
        r["effective_weight"] = float(r["priority"]) * n / total_priority
        # Zapisuje wynik w r['effective_weight']. Oblicza float(r['priority']) * n / total_priority.
    if abs(sum(r["effective_weight"] for r in rows) - n) > 1e-8:
    # Wykonuje blok, gdy abs(sum((r['effective_weight'] for r in rows)) - n) > 1e-08.
        raise RuntimeError("Błąd normalizacji wag.")
        # Zgłasza wyjątek i przerywa normalny przebieg.
    return rows, n
    # Kończy funkcję i zwraca (rows, n).


# [NAUKA] Zwraca parametry połączenia z bazy zmiennych środowiskowych; domyślne wartości są zapisane w kodzie.
# Ważne wywołania w tym bloku: dict, os.environ.get.
def db_settings():
# Zwraca parametry połączenia z bazy zmiennych środowiskowych; domyślne wartości są zapisane w kodzie.
    return dict(host=os.environ.get("PGHOST", "postgis"),
    # Kończy funkcję i zwraca dict(host=os.environ.get('PGHOST', 'postgis'), port=os.environ.get('PGPORT', '5432'), dbname=os. Wywołuje dict z podanymi argumentami.
                port=os.environ.get("PGPORT", "5432"),
                # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. port.
                dbname=os.environ.get("PGDATABASE", "psip"),
                # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. dbname.
                user=os.environ.get("PGUSER", "psip"),
                # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. user.
                password=os.environ.get("PGPASSWORD", "psip"),
                # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. password.
                connect_timeout=10)
                # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. connect_timeout.


# [NAUKA] Sprawdza zgodność źródeł, kolumn, liczby komórek i SRID przed obliczeniami; sama zgodność danych nie identyfikuje fizycznie środowiska.
# Wejście: conn, rows.
# Ważne wywołania w tym bloku: print, conn.cursor, cur.execute, cur.fetchone, EXPECTED_COUNTS.items.
#
# [BLOK FUNKCJI — PROSTYM JĘZYKIEM]
# PO CO: Kontrola danych przed uruchomieniem modelu.
# JAK DZIAŁA: Sprawdza bazę i użytkownika, listę klas, obecność tabel i kolumn oraz liczbę komórek i
# układ współrzędnych. Niezgodność powoduje wyjątek.
# EFEKT / CO POWIEDZIEĆ PROWADZĄCEMU: Nie zapisuje wyników. Odpowiada na pytanie: czy dane spełniają
# oczekiwania tego skryptu?
def connection_preflight(conn, rows):
# Definiuje funkcję connection_preflight. Ciało wykona się przy wywołaniu.
    """Weryfikacja 64 źródeł, portu, rozmiarów, CRS i schematu BEZ zmian."""
    # Tekst dokumentacji.
    # [NAUKA] Kursor wysyła SQL i odbiera wynik; blok with zamyka kursor po zakończeniu.
    with conn.cursor() as cur:
    # Otwiera kontekst i zapewnia jego zakończenie także przy błędzie.
        cur.execute("SELECT current_database(), current_user")
        # Wysyła przygotowane polecenie SQL do PostgreSQL.
        db, user = cur.fetchone()
        # Zapisuje wynik w (db, user). Pobiera następny wiersz wyniku albo None.
        if db != "psip" or user != "psip":
        # Wykonuje blok, gdy db != 'psip' or user != 'psip'.
            raise RuntimeError("Odmowa: oczekiwana baza psip i użytkownik psip.")
            # Zgłasza wyjątek i przerywa normalny przebieg.
        cur.execute("SELECT to_regclass('bdot._import_manifest')")
        # Wysyła przygotowane polecenie SQL do PostgreSQL.
        if cur.fetchone()[0] is None:
        # Wykonuje blok, gdy cur.fetchone()[0] is None.
            raise RuntimeError("Odmowa: brak BDOT10K. To prawdopodobnie nie env-test.")
            # Zgłasza wyjątek i przerywa normalny przebieg.
        cur.execute("SELECT table_name FROM bdot._import_manifest")
        # Wysyła przygotowane polecenie SQL do PostgreSQL.
        existing_layers = {r[0] for r in cur.fetchall()}
        # Zapisuje wynik w existing_layers. Przetwarza elementy w pętli zapisanej wewnątrz wyrażenia. Warunek if ogranicza wybór, jeśli występuje.
        expected_layers = {r["layer"] for r in rows}
        # Zapisuje wynik w expected_layers. Przetwarza elementy w pętli zapisanej wewnątrz wyrażenia. Warunek if ogranicza wybór, jeśli występuje.
        if existing_layers != expected_layers:
        # Wykonuje blok, gdy existing_layers != expected_layers.
            raise RuntimeError("Niezgodna lista 64 BDOT10K. Brakujące: " + str(sorted(expected_layers - existing_layers))
            # Zgłasza wyjątek i przerywa normalny przebieg.
                               + "; dodatkowe: " + str(sorted(existing_layers - expected_layers)))
                               # Kolejna część danych lub definicji używanej w connection_preflight.
        for res, expected_count in EXPECTED_COUNTS.items():
        # Pobiera kolejno elementy z EXPECTED_COUNTS.items() i podstawia pod (res, expected_count).
            tab = f"agg_h3_r{res}"
            # Zapisuje wynik w tab. Wstawia aktualne wartości do tekstu w miejscach oznaczonych klamrami.
            cur.execute("SELECT to_regclass(%s)", (f"grid.{tab}",))
            # Wysyła przygotowane polecenie SQL do PostgreSQL.
            if cur.fetchone()[0] is None:
            # Wykonuje blok, gdy cur.fetchone()[0] is None.
                raise RuntimeError(f"Brak grid.{tab}")
                # Zgłasza wyjątek i przerywa normalny przebieg.
            cur.execute("SELECT column_name FROM information_schema.columns "
                        "WHERE table_schema='grid' AND table_name=%s", (tab,))
            # Wiersz 1 bloku — Wysyła przygotowane polecenie SQL do PostgreSQL.
            # Wiersz 2 bloku — Ogranicza zbiór wierszy do spełniających warunek.
            cols = {x[0] for x in cur.fetchall()}
            # Zapisuje wynik w cols. Przetwarza elementy w pętli zapisanej wewnątrz wyrażenia. Warunek if ogranicza wybór, jeśli występuje.
            missing = {r["metric_column"] for r in rows} - cols
            # Zapisuje wynik w missing. Oblicza {r['metric_column'] for r in rows} - cols.
            if missing:
            # Wykonuje blok, gdy missing.
                raise RuntimeError(f"grid.{tab}: brak kolumn: {', '.join(sorted(missing))}")
                # Zgłasza wyjątek i przerywa normalny przebieg.
            cur.execute(f"SELECT COUNT(*), MIN(ST_SRID(geom)), MAX(ST_SRID(geom)) "
                        f"FROM grid.{ident(tab)}")
            # Wiersz 1 bloku — Wysyła przygotowane polecenie SQL do PostgreSQL.
            # Wiersz 2 bloku — Wskazuje źródło danych zapytania.
            size, srid_min, srid_max = cur.fetchone()
            # Zapisuje wynik w (size, srid_min, srid_max). Pobiera następny wiersz wyniku albo None.
            if size != expected_count or srid_min != 3857 or srid_max != 3857:
            # Wykonuje blok, gdy size != expected_count or srid_min != 3857 or srid_max != 3857.
                raise RuntimeError(f"grid.{tab}: {size} komórek, SRID={srid_min}/{srid_max}. "
                                   f"Oczekiwano {expected_count}, 3857.")
                # Wiersz 1 bloku — Zgłasza wyjątek i przerywa normalny przebieg.
                # Wiersz 2 bloku — Dalsza część wyrażenia lub tekstu w connection_preflight.
            if cur is not None:
            # Wykonuje blok, gdy cur is not None.
                max_expr = ", ".join(
                # Zapisuje wynik w max_expr. Łączy elementy lub czeka na wątek, zależnie od obiektu.
                    f"MAX(COALESCE({ident(r['metric_column'])},0)::double precision)"
                    # Bierze pierwszą wartość różną od NULL.
                    for r in rows)
                    # Dalsza część wyrażenia lub tekstu w connection_preflight.
                cur.execute(f"SELECT {max_expr} FROM grid.{ident(tab)}")
                # Wysyła przygotowane polecenie SQL do PostgreSQL.
                maxima = cur.fetchone()
                # Zapisuje wynik w maxima. Pobiera następny wiersz wyniku albo None.
                empty_active = [r["layer"] for r, mx in zip(rows, maxima)
                # Zapisuje wynik w empty_active. Przetwarza elementy w pętli zapisanej wewnątrz wyrażenia. Warunek if ogranicza wybór, jeśli występuje.
                                if float(r["priority"]) > 0 and (mx is None or mx <= 0)]
                                # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. if float(r["priority"]) > 0 and (mx is N.
                print(f"KONTROLA R{res}: {size} komórek, SRID 3857; "
                      f"aktywne wskaźniki z zerowym maksimum: {empty_active or 'brak'}")
                # Wiersz 1 bloku — Wyświetla komunikat lub wynik.
                # Wiersz 2 bloku — Kolejna część danych lub definicji używanej w connection_preflight.
    print("KONTROLA OK: 64 klasy i 3 kompletne agregacje env-test.", flush=True)
    # Wyświetla komunikat lub wynik.


# [NAUKA] Buduje tekst SQL dla v1: normalizuje metryki maksimum, liczy sumę ważoną i rozciąga końcowy wynik do zakresu [-1,1]. Nie wykonuje jeszcze zapytania.
# Wejście: res, rows, n.
# Ważne wywołania w tym bloku: ident, ',\n         '.join, ',\n        '.join, normalized.append, ' + '.join.
#
# [BLOK FUNKCJI — PROSTYM JĘZYKIEM]
# PO CO: Ułożenie zapytania obliczającego IOP v1.
# JAK DZIAŁA: Pierwszy etap SQL wyznacza maksima cech. Drugi dzieli wartości przez te maksima. Trzeci
# sumuje ich wpływ z wagami. Końcowy SELECT skaluje wyniki względem minimum i maksimum.
# EFEKT / CO POWIEDZIEĆ PROWADZĄCEMU: Zwraca tekst SQL. Dopiero cursor.execute uruchomi obliczenia. To
# metoda v1, a nie powierzchniowa metoda v2.
def make_create_sql(res, rows, n):
# Definiuje funkcję make_create_sql. Ciało wykona się przy wywołaniu.
    source = ident(f"agg_h3_r{res}")
    # Zapisuje wynik w source. Wywołuje ident z podanymi argumentami.
    output = ident(f"iop_r{res}")
    # Zapisuje wynik w output. Wywołuje ident z podanymi argumentami.
    maxima = ",\n         ".join(
    # Zapisuje wynik w maxima. Łączy elementy lub czeka na wątek, zależnie od obiektu.
        f"MAX(COALESCE({ident(r['metric_column'])},0)::double precision) AS "
        f"{ident('max_' + r['layer'])}"
        # Wiersz 1 bloku — Bierze pierwszą wartość różną od NULL.
        # Wiersz 2 bloku — Dalsza część wyrażenia lub tekstu w make_create_sql.
        for r in rows)
        # Dalsza część wyrażenia lub tekstu w make_create_sql.
    normalized = []
    # Tworzy listę dla normalized.
    for r in rows:
    # Pobiera kolejno elementy z rows i podstawia pod r.
        col = ident(r["metric_column"])
        # Zapisuje wynik w col. Wywołuje ident z podanymi argumentami.
        maximum = ident("max_" + r["layer"])
        # Zapisuje wynik w maximum. Wywołuje ident z podanymi argumentami.
        newcol = ident("norm_" + r["layer"])
        # Zapisuje wynik w newcol. Wywołuje ident z podanymi argumentami.
        normalized.append(
        # Dopisuje element na końcu listy.
            f"CASE WHEN m.{maximum} > 0 THEN "
            f"LEAST(1.0, GREATEST(0.0, COALESCE(a.{col},0)::double precision / m.{maximum})) "
            f"ELSE 0.0 END AS {newcol}")
            # Wiersz 1 bloku — Dalsza część wyrażenia lub tekstu w make_create_sql.
            # Wiersz 2 bloku — Bierze pierwszą wartość różną od NULL.
            # Wiersz 3 bloku — Dalsza część wyrażenia lub tekstu w make_create_sql.
    norm_select = ",\n        ".join(normalized)
    # Zapisuje wynik w norm_select. Łączy elementy lub czeka na wątek, zależnie od obiektu.
    terms = [f"({r['ivrf']:.12g} * {r['effective_weight']:.12g} * "
             f"n.{ident('norm_' + r['layer'])})"
    # Wiersz 1 bloku — Zapisuje wynik w terms. Przetwarza elementy w pętli zapisanej wewnątrz wyrażenia. Warunek if ogranicza wybór, jeśli występuje.
    # Wiersz 2 bloku — Dalsza część wyrażenia lub tekstu w make_create_sql.
             for r in rows if r["priority"] > 0]
             # Dalsza część wyrażenia lub tekstu w make_create_sql.
    raw_expr = '(' + ' + '.join(terms) + f') / {n}.0'
    # Zapisuje wynik w raw_expr. Oblicza '(' + ' + '.join(terms) + f') / {n}.0'.
    return f"""CREATE TABLE grid.{output} AS
WITH maxima AS (
    SELECT {maxima}
    FROM grid.{source}
),
normalized AS (
    SELECT a.*, {norm_select}
    FROM grid.{source} a CROSS JOIN maxima m
),
scored AS (
    SELECT n.*, ({raw_expr})::double precision AS iop_raw
    FROM normalized n
)
SELECT s.*,
   CASE WHEN MAX(s.iop_raw) OVER () > MIN(s.iop_raw) OVER () THEN
      (2.0 * (s.iop_raw - MIN(s.iop_raw) OVER ()) /
       (MAX(s.iop_raw) OVER () - MIN(s.iop_raw) OVER ()) - 1.0)::double precision
   ELSE 0.0::double precision END AS iop
FROM scored s"""
    # Wiersz 1 bloku — Kończy funkcję i zwraca f'CREATE TABLE grid.{output} AS\nWITH maxima AS (\n    SELECT {maxima}\n    FROM grid.{source}\. Wstawia aktualne wartości do tekstu w miejscach oznaczonych klamrami.
    # Wiersz 2 bloku — Dalsza część wyrażenia lub tekstu w make_create_sql.
    # Wiersz 3 bloku — Określa dane pobierane z bazy.
    # Wiersz 4 bloku — Wskazuje źródło danych zapytania.
    # Wiersz 5 bloku — Domyka nawias wcześniejszego wyrażenia lub wywołania.
    # Wiersz 6 bloku — Dalsza część wyrażenia lub tekstu w make_create_sql.
    # Wiersz 7 bloku — Określa dane pobierane z bazy.
    # Wiersz 8 bloku — Łączy pasujące rekordy z dwóch źródeł.
    # Wiersz 9 bloku — Domyka nawias wcześniejszego wyrażenia lub wywołania.
    # Wiersz 10 bloku — Dalsza część wyrażenia lub tekstu w make_create_sql.
    # Wiersz 11 bloku — Określa dane pobierane z bazy.
    # Wiersz 12 bloku — Wskazuje źródło danych zapytania.
    # Wiersz 13 bloku — Domyka nawias wcześniejszego wyrażenia lub wywołania.
    # Wiersz 14 bloku — Określa dane pobierane z bazy.
    # Wiersz 15 bloku — Dalsza część wyrażenia lub tekstu w make_create_sql.
    # Wiersz 16 bloku — Dalsza część wyrażenia lub tekstu w make_create_sql.
    # Wiersz 17 bloku — Kolejna część danych lub definicji używanej w make_create_sql.
    # Wiersz 18 bloku — Kolejna część danych lub definicji używanej w make_create_sql.
    # Wiersz 19 bloku — Wskazuje źródło danych zapytania.


# [NAUKA] Zapisuje wagi i wyniki IOP v1 dla trzech siatek. Zatwierdza transakcję dopiero po kontrolach wyników.
# Wejście: conn, rows, n.
# Ważne wywołania w tym bloku: conn.commit, print, conn.cursor, cur.execute, cur.executemany.
def apply(conn, rows, n):
# Zapisuje wagi i wyniki IOP v1 dla trzech siatek. Zatwierdza transakcję dopiero po kontrolach wyników.
    # [NAUKA] Kursor wysyła SQL i odbiera wynik; blok with zamyka kursor po zakończeniu.
    with conn.cursor() as cur:
    # Otwiera kontekst i zapewnia jego zakończenie także przy błędzie.
        # Transakcja obejmuje wszystkie 3 wyniki. W razie wyjątku rollback
        # przywróci poprzednie tabele wyjściowe.
        cur.execute("DROP TABLE IF EXISTS grid.iop_weights")
        # Wysyła przygotowane polecenie SQL do PostgreSQL.
        cur.execute("""CREATE TABLE grid.iop_weights (
            layer text PRIMARY KEY,
            metric_column text UNIQUE NOT NULL,
            name_pl text NOT NULL,
            geom_kind text NOT NULL,
            ivrf double precision NOT NULL,
            priority double precision NOT NULL,
            weight double precision NOT NULL,
            source text NOT NULL,
            reason text NOT NULL,
            CONSTRAINT c_ivrf CHECK (ivrf BETWEEN -1 AND 1),
            CONSTRAINT c_priority CHECK (priority >= 0),
            CONSTRAINT c_weight CHECK (weight >= 0)
        )""")
        # Wiersz 1 bloku — Wysyła przygotowane polecenie SQL do PostgreSQL.
        # Wiersz 2 bloku — Dalsza część wyrażenia lub tekstu w apply.
        # Wiersz 3 bloku — Dalsza część wyrażenia lub tekstu w apply.
        # Wiersz 4 bloku — Dalsza część wyrażenia lub tekstu w apply.
        # Wiersz 5 bloku — Dalsza część wyrażenia lub tekstu w apply.
        # Wiersz 6 bloku — Dalsza część wyrażenia lub tekstu w apply.
        # Wiersz 7 bloku — Dalsza część wyrażenia lub tekstu w apply.
        # Wiersz 8 bloku — Dalsza część wyrażenia lub tekstu w apply.
        # Wiersz 9 bloku — Dalsza część wyrażenia lub tekstu w apply.
        # Wiersz 10 bloku — Dalsza część wyrażenia lub tekstu w apply.
        # Wiersz 11 bloku — Dalsza część wyrażenia lub tekstu w apply.
        # Wiersz 12 bloku — Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. CONSTRAINT c_priority CHECK (priority >.
        # Wiersz 13 bloku — Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. CONSTRAINT c_weight CHECK (weight >.
        # Wiersz 14 bloku — Domyka nawias wcześniejszego wyrażenia lub wywołania.
        # [NAUKA] Wstawia wiele zestawów wartości według jednego parametryzowanego zapytania.
        cur.executemany(
        # Wywołuje cur.executemany z podanymi argumentami.
            "INSERT INTO grid.iop_weights "
            "(layer,metric_column,name_pl,geom_kind,ivrf,priority,weight,source,reason) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
            # Dalsza część wyrażenia lub tekstu w apply.
            [(r["layer"],r["metric_column"],r["name_pl"],r["geom_kind"],
            # Dalsza część wyrażenia lub tekstu w apply.
              r["ivrf"],r["priority"],r["effective_weight"],r["source"],r["reason"])
              # Dalsza część wyrażenia lub tekstu w apply.
             for r in rows])
             # Dalsza część wyrażenia lub tekstu w apply.
        for res, expected_count in EXPECTED_COUNTS.items():
        # Pobiera kolejno elementy z EXPECTED_COUNTS.items() i podstawia pod (res, expected_count).
            print(f"Obliczam IOP R{res}...", flush=True)
            # Wyświetla komunikat lub wynik.
            tab = f"iop_r{res}"
            # Zapisuje wynik w tab. Wstawia aktualne wartości do tekstu w miejscach oznaczonych klamrami.
            cur.execute(f"DROP TABLE IF EXISTS grid.{ident(tab)}")
            # Wysyła przygotowane polecenie SQL do PostgreSQL.
            cur.execute(make_create_sql(res, rows, n))
            # Wysyła przygotowane polecenie SQL do PostgreSQL.
            cur.execute(f"ALTER TABLE grid.{ident(tab)} ADD PRIMARY KEY (h3_id)")
            # Wysyła przygotowane polecenie SQL do PostgreSQL.
            cur.execute(f"CREATE INDEX {ident('ix_' + tab + '_geom')} "
                        f"ON grid.{ident(tab)} USING GIST (geom)")
            # Wiersz 1 bloku — Wysyła przygotowane polecenie SQL do PostgreSQL.
            # Wiersz 2 bloku — Dalsza część wyrażenia lub tekstu w apply.
            cur.execute(f"ALTER TABLE grid.{ident(tab)} ADD CONSTRAINT "
                        f"{ident('chk_' + tab + '_bounds')} CHECK ("
                        "iop BETWEEN -1.00000001 AND 1.00000001 AND "
                        "iop_raw BETWEEN -1.00000001 AND 1.00000001)")
            # Wiersz 1 bloku — Wysyła przygotowane polecenie SQL do PostgreSQL.
            # Wiersz 2 bloku — Dalsza część wyrażenia lub tekstu w apply.
            # Wiersz 3 bloku — Dalsza część wyrażenia lub tekstu w apply.
            # Wiersz 4 bloku — Dalsza część wyrażenia lub tekstu w apply.
            cur.execute(f"SELECT COUNT(*), MIN(iop_raw), MAX(iop_raw), MIN(iop), MAX(iop), "
                        f"COUNT(*) FILTER (WHERE iop IS NULL OR iop_raw IS NULL) "
                        f"FROM grid.{ident(tab)}")
            # Wiersz 1 bloku — Wysyła przygotowane polecenie SQL do PostgreSQL.
            # Wiersz 2 bloku — Ogranicza zbiór wierszy do spełniających warunek.
            # Wiersz 3 bloku — Wskazuje źródło danych zapytania.
            count, raw_min, raw_max, io_min, io_max, nulls = cur.fetchone()
            # Zapisuje wynik w (count, raw_min, raw_max, io_min, io_max, nulls). Pobiera następny wiersz wyniku albo None.
            if count != expected_count or nulls:
            # Wykonuje blok, gdy count != expected_count or nulls.
                raise RuntimeError(f"Niezgodna tabela {tab}: count={count}, nulls={nulls}")
                # Zgłasza wyjątek i przerywa normalny przebieg.
            print(f"  R{res}: {count} heksagonów; surowy "
                  f"[{raw_min:.6f}, {raw_max:.6f}], skala mapy "
                  f"[{io_min:.6f}, {io_max:.6f}]", flush=True)
            # Wiersz 1 bloku — Wyświetla komunikat lub wynik.
            # Wiersz 2 bloku — Kolejna część danych lub definicji używanej w apply.
            # Wiersz 3 bloku — Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. f"[{io_min:.6f}, {io_max:.6f}]", flush.
            cur.execute(f"ANALYZE grid.{ident(tab)}")
            # Wysyła przygotowane polecenie SQL do PostgreSQL.
    # [NAUKA] Zatwierdzenie dotychczasowych zmian transakcji w bazie.
    conn.commit()
    # Zatwierdza zmiany w bieżącej transakcji.
    print("SUKCES: 3 tabele IOP + 64 wagi zapisano TYLKO w env-test.", flush=True)
    # Wyświetla komunikat lub wynik.


# [NAUKA] Rozróżnia kontrolę --dry-run od zapisu --apply, kontroluje warunki i cofa transakcję po błędzie.
# Ważne wywołania w tym bloku: argparse.ArgumentParser, parser.add_mutually_exclusive_group, flag.add_argument, parser.parse_args, read_config.
def main():
# Rozróżnia kontrolę --dry-run od zapisu --apply, kontroluje warunki i cofa transakcję po błędzie.
    parser = argparse.ArgumentParser(description="IOP H3 BDOT10K, tylko env-test")
    # Zapisuje wynik w parser. Wywołuje argparse.ArgumentParser z podanymi argumentami.
    flag = parser.add_mutually_exclusive_group(required=True)
    # Zapisuje wynik w flag. Wywołuje parser.add_mutually_exclusive_group z podanymi argumentami.
    flag.add_argument("--dry-run", action="store_true", help="wyłącznie odczyt bazy")
    # Wywołuje flag.add_argument z podanymi argumentami.
    flag.add_argument("--apply", action="store_true", help="zapisuje tylko grid.iop_* i grid.iop_weights")
    # Wywołuje flag.add_argument z podanymi argumentami.
    args = parser.parse_args()
    # Zapisuje wynik w args. Wywołuje parser.parse_args z podanymi argumentami.
    rows, n = read_config()
    # Zapisuje wynik w (rows, n). Wywołuje read_config z podanymi argumentami.
    print(f"Macierz: {len(rows)} klas, {n} aktywnych, "
          f"suma wag efektywnych={sum(r['effective_weight'] for r in rows):.8f}")
    # Wiersz 1 bloku — Wyświetla komunikat lub wynik.
    # Wiersz 2 bloku — Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. f"suma wag efektywnych.
    print("Źródłowe IVRF z artykułu: PTLZ=-0.8, PTWP=-1.0, SKDR=+0.7")
    # Wyświetla komunikat lub wynik.
    if args.apply and os.environ.get("PSIP_IOP_CONFIRM", "") != "ENV_TEST_ONLY":
    # Wykonuje blok, gdy args.apply and os.environ.get('PSIP_IOP_CONFIRM', '') != 'ENV_TEST_ONLY'.
        raise RuntimeError("Dla zapisu wymagane PSIP_IOP_CONFIRM=ENV_TEST_ONLY")
        # Zgłasza wyjątek i przerywa normalny przebieg.
    import psycopg2
    # Udostępnia psycopg2.
    conn = psycopg2.connect(**db_settings())
    # Zapisuje wynik w conn. Nawiązuje połączenie według przekazanych ustawień.
    try:
    # Rozpoczyna operacje, których błędy przechwyci except.
        connection_preflight(conn, rows)
        # Wywołuje connection_preflight z podanymi argumentami.
        if args.dry_run:
        # Wykonuje blok, gdy args.dry_run.
            # [NAUKA] Wycofanie niezakończonej transakcji po błędzie lub kontroli tylko do odczytu.
            conn.rollback()  # wyłącznie odczyt, nawet bez transakcyjnego śladu
            # Wycofuje niezatwierdzone operacje transakcji.
            print("DRY-RUN OK: żadna tabela nie została zmieniona.")
            # Wyświetla komunikat lub wynik.
            return
            # Kończy funkcję bez wartości wyniku (None).
        # Poprzedni SELECT rozpoczął transakcję. Zapis jest dalej w tej samej
        # transakcji i kończy się COMMIT tylko po pozytywnej kontroli wszystkich R.
        apply(conn, rows, n)
        # Wywołuje apply z podanymi argumentami.
    except Exception:
    # Obsługuje wyjątek Exception.
        # [NAUKA] Wycofanie niezakończonej transakcji po błędzie lub kontroli tylko do odczytu.
        conn.rollback()
        # Wycofuje niezatwierdzone operacje transakcji.
        raise
        # Zgłasza wyjątek i przerywa normalny przebieg.
    finally:
    # Blok wykonywany również po wystąpieniu wyjątku.
        # [NAUKA] Zwolnienie połączenia z bazą. Niezatwierdzona transakcja nie zostaje utrwalona.
        conn.close()
        # Zamyka używany zasób.


# [NAUKA] Kod uruchomi się tutaj tylko przy bezpośrednim wykonaniu pliku, nie przy jego zwykłym imporcie.
if __name__ == "__main__":
# Przy bezpośrednim uruchomieniu warunek jest prawdziwy. Import modułu nie otworzy drugiego okna.
    try:
    # Rozpoczyna operacje, których błędy przechwyci except.
        main()
        # Rozpoczyna tworzenie okna aplikacji.
    except Exception as exc:
    # Obsługuje wyjątek Exception.
        print("BŁĄD IOP:", exc, file=sys.stderr)
        # Wyświetla komunikat lub wynik.
        sys.exit(1)
        # Wywołuje sys.exit z podanymi argumentami.
