import os
# Udostępnia os.
import subprocess
# Udostępnia subprocess.

import psycopg2
# Udostępnia psycopg2.
from psycopg2 import sql
# Udostępnia sql z modułu psycopg2.

from h3_generator import main as generate_grids
# Udostępnia main jako generate_grids z modułu h3_generator.
from h3_generator import SOURCE, OUTPUT, RESOLUTIONS
# Udostępnia SOURCE, OUTPUT, RESOLUTIONS z modułu h3_generator.


# Domyslne ustawienia lokalne; srodowiska CI moga je nadpisac.
environment = os.environ.copy()
# Zapisuje wynik w environment. Wywołuje os.environ.copy z podanymi argumentami.
defaults = {
# Tworzy słownik dla defaults.
    "PGHOST": "postgis",
    # Kolejna część danych lub definicji używanej w moduł.
    "PGPORT": "5432",
    # Kolejna część danych lub definicji używanej w moduł.
    "PGDATABASE": "psip",
    # Kolejna część danych lub definicji używanej w moduł.
    "PGUSER": "psip",
    # Kolejna część danych lub definicji używanej w moduł.
    "PGPASSWORD": "psip",
    # Kolejna część danych lub definicji używanej w moduł.
}
# Domyka słownik lub zbiór.
for key, value in defaults.items():
# Pobiera kolejno elementy z defaults.items() i podstawia pod (key, value).
    environment.setdefault(key, value)
    # Wywołuje environment.setdefault z podanymi argumentami.


# [NAUKA] Otwiera połączenie z PostgreSQL według ustawień przekazanych w kodzie lub środowisku.
# Ważne wywołania w tym bloku: psycopg2.connect.
def connect():
# Otwiera połączenie z PostgreSQL według ustawień przekazanych w kodzie lub środowisku.
    return psycopg2.connect(
    # Kończy funkcję i zwraca psycopg2.connect(host=environment['PGHOST'], port=environment['PGPORT'], dbname=environment['PG. Nawiązuje połączenie według przekazanych ustawień.
        host=environment["PGHOST"],
        # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. host.
        port=environment["PGPORT"],
        # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. port.
        dbname=environment["PGDATABASE"],
        # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. dbname.
        user=environment["PGUSER"],
        # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. user.
        password=environment["PGPASSWORD"],
        # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. password.
    )
    # Domyka nawias wcześniejszego wyrażenia lub wywołania.


# [NAUKA] Uruchamia ogr2ogr: importuje plik do tabeli PostGIS i przelicza geometrię do target_crs. Opcja -overwrite zastępuje wskazaną tabelę.
# Wejście: path, table, target_crs.
# Ważne wywołania w tym bloku: subprocess.run, print, str.
#
# [BLOK FUNKCJI — PROSTYM JĘZYKIEM]
# PO CO: Przeniesienie pliku przestrzennego do PostGIS.
# JAK DZIAŁA: Buduje listę argumentów dla programu ogr2ogr. Określa plik wejściowy, tabelę docelową,
# układ współrzędnych i nazwę kolumny geometrii. Uruchamia program i czeka na zakończenie.
# EFEKT / CO POWIEDZIEĆ PROWADZĄCEMU: Efektem jest tabela w bazie. -overwrite oznacza zastąpienie
# dotychczasowej tabeli; check=True przerywa pracę po błędzie programu.
def import_layer(path, table, target_crs):
# Definiuje funkcję import_layer. Ciało wykona się przy wywołaniu.
    subprocess.run(
    # Wywołuje subprocess.run z podanymi argumentami.
        [
        # Dalsza część wyrażenia lub tekstu w import_layer.
            "ogr2ogr",
            # Dalsza część wyrażenia lub tekstu w import_layer.
            "-f", "PostgreSQL",
            # Dalsza część wyrażenia lub tekstu w import_layer.
            "PG:",
            # Kolejna część danych lub definicji używanej w import_layer.
            str(path),
            # Dalsza część wyrażenia lub tekstu w import_layer.
            "-nln", table,
            # Dalsza część wyrażenia lub tekstu w import_layer.
            "-t_srs", target_crs,
            # Dalsza część wyrażenia lub tekstu w import_layer.
            "-lco", "GEOMETRY_NAME=geom",
            # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. "-lco", "GEOMETRY_NAME.
            "-overwrite",
            # Dalsza część wyrażenia lub tekstu w import_layer.
        ],
        # Domyka listę.
        env=environment,
        # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. env.
        check=True,
        # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. check.
    )
    # Domyka nawias wcześniejszego wyrażenia lub wywołania.
    print(f"Zapisano: {table} ({target_crs})", flush=True)
    # Wyświetla komunikat lub wynik.


# [NAUKA] Generuje H3, importuje granicę i siatki do PostGIS, tworzy indeksy i sprawdza liczby rekordów.
# Ważne wywołania w tym bloku: generate_grids, import_layer, print, connect, connection.cursor.
def main():
# Generuje H3, importuje granicę i siatki do PostGIS, tworzy indeksy i sprawdza liczby rekordów.
    # H3 jest generowane w GeoJSON WGS84; zapis geometrii w bazie jest 3857.
    generate_grids()
    # Wywołuje generate_grids z podanymi argumentami.

    # [NAUKA] Kontekst połączenia psycopg2 zarządza transakcją; sam ten zapis nie oznacza zamknięcia połączenia.
    with connect() as connection:
    # Otwiera kontekst i zapewnia jego zakończenie także przy błędzie.
        # [NAUKA] Kursor służy do wykonania SQL; zostanie zamknięty po wyjściu z bloku.
        with connection.cursor() as cursor:
        # Otwiera kontekst i zapewnia jego zakończenie także przy błędzie.
            cursor.execute("CREATE SCHEMA IF NOT EXISTS grid")
            # Wysyła przygotowane polecenie SQL do PostgreSQL.

    import_layer(SOURCE, "public.powiat", "EPSG:3857")
    # Wywołuje import_layer z podanymi argumentami.

    for resolution in RESOLUTIONS:
    # Pobiera kolejno elementy z RESOLUTIONS i podstawia pod resolution.
        name = f"h3_r{resolution}"
        # Zapisuje wynik w name. Wstawia aktualne wartości do tekstu w miejscach oznaczonych klamrami.
        path = OUTPUT / f"{name}.geojson"
        # Zapisuje wynik w path. Oblicza OUTPUT / f'{name}.geojson'.
        import_layer(path, f"grid.{name}", "EPSG:3857")
        # Wywołuje import_layer z podanymi argumentami.

        # [NAUKA] Kontekst połączenia psycopg2 zarządza transakcją; sam ten zapis nie oznacza zamknięcia połączenia.
        with connect() as connection:
        # Otwiera kontekst i zapewnia jego zakończenie także przy błędzie.
            # [NAUKA] Kursor służy do wykonania SQL; zostanie zamknięty po wyjściu z bloku.
            with connection.cursor() as cursor:
            # Otwiera kontekst i zapewnia jego zakończenie także przy błędzie.
                cursor.execute(
                # Wysyła przygotowane polecenie SQL do PostgreSQL.
                    sql.SQL("CREATE UNIQUE INDEX {} ON grid.{} (h3_id)").format(
                    # Dalsza część wyrażenia lub tekstu w main.
                        sql.Identifier(f"{name}_h3_id_idx"),
                        # Dalsza część wyrażenia lub tekstu w main.
                        sql.Identifier(name),
                        # Dalsza część wyrażenia lub tekstu w main.
                    )
                    # Domyka nawias wcześniejszego wyrażenia lub wywołania.
                )
                # Domyka nawias wcześniejszego wyrażenia lub wywołania.
                cursor.execute(
                # Wysyła przygotowane polecenie SQL do PostgreSQL.
                    sql.SQL("CREATE INDEX {} ON grid.{} USING GIST (geom)").format(
                    # Dalsza część wyrażenia lub tekstu w main.
                        sql.Identifier(f"ix_{name}_geom"),
                        # Dalsza część wyrażenia lub tekstu w main.
                        sql.Identifier(name),
                        # Dalsza część wyrażenia lub tekstu w main.
                    )
                    # Domyka nawias wcześniejszego wyrażenia lub wywołania.
                )
                # Domyka nawias wcześniejszego wyrażenia lub wywołania.
                cursor.execute(
                # Wysyła przygotowane polecenie SQL do PostgreSQL.
                    sql.SQL("SELECT COUNT(*) FROM grid.{}").format(sql.Identifier(name))
                    # Określa dane pobierane z bazy.
                )
                # Domyka nawias wcześniejszego wyrażenia lub wywołania.
                count = cursor.fetchone()[0]
                # Zapisuje wynik w count. Pobiera element lub fragment z cursor.fetchone() według indeksu lub klucza.

        print(f"grid.{name}: {count} komorek w bazie", flush=True)
        # Wyświetla komunikat lub wynik.

    print("Gotowe: granica i trzy siatki zapisane w EPSG:3857.", flush=True)
    # Wyświetla komunikat lub wynik.


# [NAUKA] Kod uruchomi się tutaj tylko przy bezpośrednim wykonaniu pliku, nie przy jego zwykłym imporcie.
if __name__ == "__main__":
# Przy bezpośrednim uruchomieniu warunek jest prawdziwy. Import modułu nie otworzy drugiego okna.
    main()
    # Rozpoczyna tworzenie okna aplikacji.
