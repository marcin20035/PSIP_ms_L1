"""Aggregate BDOT10k classes into attributes on each H3 level.

Output geometries are stored in EPSG:3857. Metric area and length calculations
are performed in EPSG:2180 to avoid using Web Mercator for measurements.
"""
import os
# Pozwala czytać ustawienia środowiska.
import sys
# Udostępnia strumień błędów stderr.

import psycopg2
# Łączy Pythona z PostgreSQL.
from psycopg2 import sql
# Pozwala bezpiecznie wstawiać nazwy tabel do SQL.

DB = dict(
# Buduje słownik ustawień połączenia.
    host=os.environ.get("PGHOST", "host.docker.internal"),
    # Czyta adres serwera lub używa adresu hosta Dockera.
    port=os.environ.get("PGPORT", "5444"),
    # PGPORT ma pierwszeństwo przed portem 5444.
    dbname=os.environ.get("PGDATABASE", "psip"),
    # Wybiera bazę danych.
    user=os.environ.get("PGUSER", "psip"),
    # Odczytuje nazwę użytkownika.
    password=os.environ.get("PGPASSWORD", "psip"),
    # Pobiera hasło ze środowiska lub korzysta z domyślnego.
)
# Kończy definicję słownika DB.


# [NAUKA] Przycina H3 do powiatu, a następnie liczy powierzchnie, długości lub liczby obiektów BDOT w komórkach.
def main():
# Definiuje funkcję główną skryptu.
    conn = psycopg2.connect(**DB)
    # Rozpakowuje DB na nazwane argumenty i otwiera połączenie.
    conn.autocommit = True
    # Zatwierdza każde udane polecenie osobno. Późniejszy błąd nie cofnie wcześniejszych zmian.
    with conn.cursor() as cur:
    # Otwiera kursor. Po wyjściu z with Python go zamknie.
        cur.execute("SELECT table_name, geometry_kind FROM bdot._import_manifest ORDER BY table_name")
        # Czyta nazwy tabel i rodzaje geometrii ze spisu zaimportowanych warstw.
        layers = cur.fetchall()
        # Pobiera wszystkie pary nazwa–typ do listy.
    if not layers:
    # Sprawdza, czy lista jest pusta.
        raise RuntimeError("Brak zaimportowanych klas BDOT10k w bdot._import_manifest")
        # Przerywa pracę przy braku danych.

    for resolution in (7, 8, 9):
    # Powtarza obliczenia dla trzech rozdzielczości H3.
        grid = f"h3_r{resolution}"
        # Buduje nazwę siatki, np. h3_r7.
        aggregate = f"agg_h3_r{resolution}"
        # Buduje nazwę tabeli wynikowej, np. agg_h3_r7.
        print(f"Przygotowuje grid.{aggregate}", flush=True)
        # Pokazuje postęp od razu dzięki flush=True.

        with conn.cursor() as cur:
        # Otwiera kursor do przygotowania tabeli wynikowej.
            cur.execute(sql.SQL("DROP TABLE IF EXISTS grid.{}").format(sql.Identifier(aggregate)))
            # Usuwa poprzednią tabelę agregatów dla tego poziomu, jeżeli istnieje.
            cur.execute(
            # Wysyła poniższe polecenie tworzenia tabeli.
                sql.SQL(
                # Buduje szablon SQL z miejscami na nazwy tabel.
                    """CREATE TABLE grid.{} AS
                       WITH county_metric AS (
                         SELECT ST_UnaryUnion(ST_Collect(ST_Transform(geom, 2180))) AS geom
                         FROM public.powiat
                       ), clipped_metric AS (
                         SELECT h.h3_id, h.resolution,
                           ST_Multi(ST_CollectionExtract(
                             ST_Intersection(ST_Transform(h.geom, 2180), c.geom), 3
                           ))::geometry(MultiPolygon, 2180) AS geom
                         FROM grid.{} AS h CROSS JOIN county_metric AS c
                         WHERE ST_Intersects(ST_Transform(h.geom, 2180), c.geom)
                       )
                       SELECT h3_id, resolution,
                         ST_Transform(geom, 3857)::geometry(MultiPolygon, 3857) AS geom
                       FROM clipped_metric
                       WHERE NOT ST_IsEmpty(geom)"""
                    # SQL 1. Tworzy tabelę z wyniku SELECT.
                    # SQL 2. Rozpoczyna pomocnicze zapytanie county_metric.
                    # SQL 3. Przelicza geometrie na układ metryczny 2180, zbiera je i scala.
                    # SQL 4. Czyta granice z tabeli powiat.
                    # SQL 5. Rozpoczyna etap przycinania komórek.
                    # SQL 6. Zachowuje ID i rozdzielczość H3.
                    # SQL 7. Ujednolica wynik do geometrii wieloczęściowej.
                    # SQL 8. Przecina komórkę z powiatem. Kod 3 wybiera części powierzchniowe.
                    # SQL 9. Wymusza typ MultiPolygon w 2180.
                    # SQL 10. Zestawia komórki h z granicą powiatu c.
                    # SQL 11. Wybiera komórki mające wspólne punkty z powiatem.
                    # SQL 12. Kończy etap przycinania.
                    # SQL 13. Wybiera ID i rozdzielczość do wyniku.
                    # SQL 14. Przelicza geometrię na układ mapy 3857.
                    # SQL 15. Czyta przycięte komórki.
                    # SQL 16. Pomija puste powierzchnie.
                ).format(sql.Identifier(aggregate), sql.Identifier(grid))
                # Wstawia nazwy tabeli wynikowej i siatki jako identyfikatory SQL.
            )
            # Kończy wywołanie tworzące tabelę.
            cur.execute(sql.SQL("ALTER TABLE grid.{} ADD PRIMARY KEY (h3_id)").format(sql.Identifier(aggregate)))
            # Ustanawia h3_id kluczem głównym. Każda komórka musi mieć unikatowe ID.
            cur.execute(
            # Rozpoczyna tworzenie indeksu.
                sql.SQL("CREATE INDEX {} ON grid.{} USING GIST (geom)").format(
                # Indeks przestrzenny GiST ułatwia wyszukiwanie obiektów według położenia.
                    sql.Identifier("ix_" + aggregate + "_geom"), sql.Identifier(aggregate)
                    # Podaje nazwę indeksu i tabeli.
                )
                # Kończy podstawianie nazw.
            )
            # Kończy wywołanie tworzące indeks.
            cur.execute(sql.SQL("ANALYZE grid.{}").format(sql.Identifier(aggregate)))
            # Odświeża statystyki używane przez planer zapytań.

        for table, kind in layers:
        # Rozpakowuje każdą parę na nazwę tabeli i rodzaj geometrii.
            if kind == "polygon":
            # Sprawdza, czy warstwa zawiera poligony.
                column, datatype = "area_" + table + "_m2", "double precision"
                # Tworzy nazwę pola z jednostką m² i wybiera typ zmiennoprzecinkowy.
                expression = sql.SQL(
                # Buduje wzór do późniejszego użycia w SQL.
                    "SUM(ST_Area(ST_Intersection(ST_Transform(a.geom, 2180), "
                    # Sumuje pola części obiektów leżących w komórce a w układzie 2180.
                    "ST_Transform(ST_MakeValid(b.geom), 2180))))"
                    # Naprawia geometrię b i przelicza ją do tego samego układu.
                )
                # Kończy wzór powierzchni.
            elif kind == "line":
            # Wybiera obliczenia dla linii.
                column, datatype = "length_" + table + "_m", "double precision"
                # Wynik będzie długością w metrach z możliwością zapisu ułamków.
                expression = sql.SQL(
                # Zaczyna wzór dla linii.
                    "SUM(ST_Length(ST_Intersection(ST_Transform(a.geom, 2180), "
                    # Sumuje długość odcinków po przycięciu do komórki a.
                    "ST_Transform(ST_MakeValid(b.geom), 2180))))"
                    # Naprawia geometrię liniową b i przelicza ją do 2180.
                )
                # Kończy wzór długości.
            elif kind == "point":
            # Wybiera tę gałąź dla warstwy punktowej.
                column, datatype = "count_" + table, "bigint"
                # Tworzy nazwę kolumny z prefiksem count_ i typ bigint dla liczby całkowitej.
                expression = sql.SQL(
                # Buduje fragment SQL do zliczania punktów. Zapytanie wykona później cur.execute.
                    "SUM(ST_NumGeometries(ST_Intersection(ST_Transform(a.geom, 2180), "
                    # ST_NumGeometries liczy części przecięcia z komórką a, a SUM dodaje te liczby.
                    "ST_Transform(b.geom, 2180))))"
                    # Przelicza punkty b do 2180. Punkt na wspólnej granicy może trafić do obu komórek.
                )
                # Kończy definicję wzoru dla punktów.
            else:
            # Obsługuje przypadek, w którym żaden ze znanych typów nie pasuje.
                raise RuntimeError("Nieznany typ geometrii: " + kind)
                # Zatrzymuje obliczenia i podaje nierozpoznany typ.

            if len(column.encode("utf-8")) > 63:
            # Sprawdza długość nazwy w bajtach UTF-8. Standardowy limit PostgreSQL to 63 bajty.
                raise RuntimeError("Za dluga nazwa kolumny: " + column)
                # Przerywa pracę, aby baza nie skróciła zbyt długiej nazwy.
            print(f"  {table} -> {column}", flush=True)
            # Pokazuje, z której warstwy powstaje dana kolumna.

            with conn.cursor() as cur:
            # Otwiera kursor do dodania i wypełnienia kolumny bieżącej warstwy.
                cur.execute(
                # Uruchamia polecenie zmiany struktury tabeli.
                    sql.SQL("ALTER TABLE grid.{} ADD COLUMN {} {} NOT NULL DEFAULT 0").format(
                    # Dodaje kolumnę bez NULL. Komórki bez dopasowania zachowają domyślne zero.
                        sql.Identifier(aggregate), sql.Identifier(column), sql.SQL(datatype)
                        # Cytuje nazwy tabeli i pola. Typ SQL pochodzi ze stałych dobranych powyżej.
                    )
                    # Kończy podstawianie trzech elementów do ALTER TABLE.
                )
                # Kończy wywołanie dodające kolumnę.
                cur.execute(
                # Uruchamia zapytanie obliczające wyniki warstwy.
                    sql.SQL(
                    # Zaczyna szablon obliczeń i aktualizacji.
                        """WITH totals AS (
                             SELECT a.h3_id, {} AS value
                             FROM grid.{} AS a
                             JOIN bdot.{} AS b
                               ON a.geom && b.geom AND ST_Intersects(a.geom, b.geom)
                             GROUP BY a.h3_id
                           )
                           UPDATE grid.{} AS g SET {} = t.value
                           FROM totals AS t WHERE g.h3_id = t.h3_id"""
                        # SQL 1. Tworzy pomocniczy wynik totals na czas zapytania.
                        # SQL 2. Dla każdego ID oblicza wartość według wybranego wzoru.
                        # SQL 3. Nadaje tabeli komórek skrót a.
                        # SQL 4. Dołącza obiekty klasy BDOT pod skrótem b.
                        # SQL 5. Operator && sprawdza prostokąty ograniczające, a ST_Intersects rzeczywisty kontakt geometrii.
                        # SQL 6. Grupuje obiekty według ID, aby SUM liczyło osobno dla każdej komórki.
                        # SQL 7. Kończy definicję totals.
                        # SQL 8. Wpisuje wyliczoną wartość do kolumny tabeli g.
                        # SQL 9. Dopasowuje wynik t do komórki g po identycznym h3_id.
                    ).format(
                    # Zaczyna podstawianie wartości w miejsca oznaczone nawiasami klamrowymi.
                        expression,
                        # Pierwsze miejsce zajmuje wzór pola, długości lub liczby punktów.
                        sql.Identifier(aggregate),
                        # Drugie wskazuje tabelę komórek odczytywaną jako a.
                        sql.Identifier(table),
                        # Trzecie wskazuje tabelę klasy BDOT.
                        sql.Identifier(aggregate),
                        # Czwarte wskazuje tabelę agregatów jako cel UPDATE.
                        sql.Identifier(column),
                        # Piąte określa kolumnę, do której trafi wynik.
                    )
                    # Kończy składanie zapytania.
                )
                # Kończy wywołanie aktualizujące wartości warstwy.

        with conn.cursor() as cur:
        # Po przetworzeniu warstw otwiera kursor do kontroli poziomu H3.
            cur.execute(sql.SQL("SELECT COUNT(*) FROM grid.{}").format(sql.Identifier(aggregate)))
            # Liczy wiersze w tabeli wynikowej.
            count = cur.fetchone()[0]
            # Pobiera jeden wiersz i odczytuje pierwszą wartość, czyli liczbę komórek.
            cur.execute(sql.SQL("ANALYZE grid.{}").format(sql.Identifier(aggregate)))
            # Odświeża statystyki po wypełnieniu kolumn.
            print(f"ZAKONCZONO: grid.{aggregate} / {count} heksagonow (EPSG:3857)", flush=True)
            # Raportuje tabelę, liczbę komórek i układ geometrii.

    conn.close()
    # Po przetworzeniu trzech siatek zamyka połączenie.
    print("GOTOWE: agregacja H3; geometrie 3857, pomiary metryczne 2180.", flush=True)
    # Informuje o zakończeniu i przypomina, że pomiary wykonywano w 2180.


if __name__ == "__main__":
# Uruchamia poniższy blok tylko podczas bezpośredniego startu skryptu.
    try:
    # Pozwala obsłużyć wyjątek zgłoszony przez główną funkcję.
        main()
        # Rozpoczyna agregację.
    except Exception as exc:
    # Przechwytuje wyjątek i nadaje mu nazwę exc.
        print("BLAD AGREGACJI:", exc, file=sys.stderr)
        # Wysyła treść błędu do strumienia diagnostycznego.
        raise SystemExit(1)
        # Kończy proces kodem 1, aby program wywołujący rozpoznał niepowodzenie.
