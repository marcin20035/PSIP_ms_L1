"""Import county BDOT10k layers into PostgreSQL schema bdot in EPSG:3857.

Expected: archive downloaded/unpacked under /data/bdot10k. PostGIS is reached
through PGHOST, PGPORT, PGDATABASE, PGUSER and PGPASSWORD environment variables.
"""
# Wiersz 1 bloku — Tekst dokumentacji.
# Wiersz 2 bloku — Kolejna część danych lub definicji używanej w moduł.
# Wiersz 3 bloku — Dalsza część wyrażenia lub tekstu w moduł.
# Wiersz 4 bloku — Dalsza część wyrażenia lub tekstu w moduł.
import os
# Udostępnia os.
import re
# Udostępnia re.
import subprocess
# Udostępnia subprocess.
import sys
# Udostępnia sys.
from pathlib import Path
# Udostępnia Path z modułu pathlib.

from osgeo import ogr
# Udostępnia ogr z modułu osgeo.
import psycopg2
# Udostępnia psycopg2.
from psycopg2 import sql
# Udostępnia sql z modułu psycopg2.

ROOT = Path(os.environ.get("BDOT_DIR", "/data/bdot10k"))
# Zapisuje wynik w ROOT. Wywołuje Path z podanymi argumentami.
DB = dict(
# Zapisuje wynik w DB. Wywołuje dict z podanymi argumentami.
    host=os.environ.get("PGHOST", "host.docker.internal"),
    # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. host.
    port=os.environ.get("PGPORT", "5444"),
    # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. port.
    dbname=os.environ.get("PGDATABASE", "psip"),
    # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. dbname.
    user=os.environ.get("PGUSER", "psip"),
    # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. user.
    password=os.environ.get("PGPASSWORD", "psip"),
    # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. password.
)
# Domyka nawias wcześniejszego wyrażenia lub wywołania.


# [NAUKA] Zamienia nazwę warstwy na krótką nazwę tabeli z małych liter, cyfr i podkreśleń.
# Wejście: name.
# Ważne wywołania w tym bloku: re.sub, re.sub('_+', '_', stem).strip, name.lower.
def valid_name(name):
# Zamienia nazwę warstwy na krótką nazwę tabeli z małych liter, cyfr i podkreśleń.
    stem = re.sub(r"[^a-z0-9_]", "_", name.lower())
    # Zapisuje wynik w stem. Wywołuje re.sub z podanymi argumentami.
    stem = re.sub(r"_+", "_", stem).strip("_")
    # Zapisuje wynik w stem. Usuwa wskazane znaki z obu końców tekstu, domyślnie białe znaki.
    return stem[:58]
    # Kończy funkcję i zwraca stem[:58]. Pobiera element lub fragment z stem według indeksu lub klucza.


# [NAUKA] Klasyfikuje typ OGR jako polygon, line albo point; nieobsługiwany typ daje None.
# Wejście: ogr_type.
# Ważne wywołania w tym bloku: ogr.GT_Flatten.
def geom_kind(ogr_type):
# Klasyfikuje typ OGR jako polygon, line albo point; nieobsługiwany typ daje None.
    flat = ogr.GT_Flatten(ogr_type)
    # Zapisuje wynik w flat. Wywołuje ogr.GT_Flatten z podanymi argumentami.
    if flat in (ogr.wkbPolygon, ogr.wkbMultiPolygon):
    # Wykonuje blok, gdy flat in (ogr.wkbPolygon, ogr.wkbMultiPolygon).
        return "polygon"
        # Kończy funkcję i zwraca 'polygon'.
    if flat in (ogr.wkbLineString, ogr.wkbMultiLineString):
    # Wykonuje blok, gdy flat in (ogr.wkbLineString, ogr.wkbMultiLineString).
        return "line"
        # Kończy funkcję i zwraca 'line'.
    if flat in (ogr.wkbPoint, ogr.wkbMultiPoint):
    # Wykonuje blok, gdy flat in (ogr.wkbPoint, ogr.wkbMultiPoint).
        return "point"
        # Kończy funkcję i zwraca 'point'.
    return None
    # Kończy funkcję i zwraca None.


# [NAUKA] Szuka plików GPKG w katalogu danych; jeśli ich nie ma, zwraca pliki SHP.
# Ważne wywołania w tym bloku: sorted, ROOT.is_dir, RuntimeError, ROOT.rglob.
def sources():
# Szuka plików GPKG w katalogu danych; jeśli ich nie ma, zwraca pliki SHP.
    if not ROOT.is_dir():
    # Wchodzi do bloku, jeśli ROOT.is_dir() jest fałszywe lub puste.
        raise RuntimeError("Brak katalogu /data/bdot10k z danymi GUGiK")
        # Zgłasza wyjątek i przerywa normalny przebieg.
    gpkg_files = sorted(ROOT.rglob("*.gpkg"))
    # Zapisuje wynik w gpkg_files. Tworzy nową uporządkowaną listę.
    if gpkg_files:
    # Wykonuje blok, gdy gpkg_files.
        return gpkg_files
        # Kończy funkcję i zwraca gpkg_files.
    return sorted(ROOT.rglob("*.shp"))
    # Kończy funkcję i zwraca sorted(ROOT.rglob('*.shp')). Tworzy nową uporządkowaną listę.


# [NAUKA] Przygotowuje zmienne połączenia PostgreSQL dla uruchamianego procesu ogr2ogr.
# Ważne wywołania w tym bloku: os.environ.copy.
def pg_env():
# Przygotowuje zmienne połączenia PostgreSQL dla uruchamianego procesu ogr2ogr.
    env = os.environ.copy()
    # Zapisuje wynik w env. Wywołuje os.environ.copy z podanymi argumentami.
    for key, value in [
    # Pobiera kolejno elementy z [('PGHOST', DB['host']), ('PGPORT', DB['port']), ('PGDATABASE', DB['dbname']), ('PGUSER', DB['u i podstawia pod (key, value).
        ("PGHOST", DB["host"]),
        # Dalsza część wyrażenia lub tekstu w pg_env.
        ("PGPORT", DB["port"]),
        # Dalsza część wyrażenia lub tekstu w pg_env.
        ("PGDATABASE", DB["dbname"]),
        # Dalsza część wyrażenia lub tekstu w pg_env.
        ("PGUSER", DB["user"]),
        # Dalsza część wyrażenia lub tekstu w pg_env.
        ("PGPASSWORD", DB["password"]),
        # Dalsza część wyrażenia lub tekstu w pg_env.
    ]:
    # Domyka listę.
        env[key] = value
        # Zapisuje wynik w env[key].
    return env
    # Kończy funkcję i zwraca env.


# [NAUKA] Importuje wszystkie obsługiwane warstwy BDOT i zapisuje manifest określający źródło oraz rodzaj geometrii.
# Ważne wywołania w tym bloku: ogr.UseExceptions, sources, psycopg2.connect, set, conn.close.
def main():
# Importuje wszystkie obsługiwane warstwy BDOT i zapisuje manifest określający źródło oraz rodzaj geometrii.
    # [NAUKA] OGR będzie zgłaszać wyjątki Python zamiast tylko zwracać kod błędu.
    ogr.UseExceptions()
    # Wywołuje ogr.UseExceptions z podanymi argumentami.
    found = sources()
    # Zapisuje wynik w found. Wywołuje sources z podanymi argumentami.
    if not found:
    # Wchodzi do bloku, jeśli found jest fałszywe lub puste.
        raise RuntimeError("Nie znaleziono plikow *.gpkg ani *.shp w katalogu BDOT10k.")
        # Zgłasza wyjątek i przerywa normalny przebieg.

    conn = psycopg2.connect(**DB)
    # Zapisuje wynik w conn. Nawiązuje połączenie według przekazanych ustawień.
    # [NAUKA] Każda instrukcja SQL jest zatwierdzana osobno; błąd późniejszego kroku nie cofa wcześniejszych.
    conn.autocommit = True
    # Ustawia conn.autocommit na wartość logiczną True.
    # [NAUKA] Kursor wysyła SQL i odbiera wynik; blok with zamyka kursor po zakończeniu.
    with conn.cursor() as cur:
    # Otwiera kontekst i zapewnia jego zakończenie także przy błędzie.
        cur.execute("CREATE SCHEMA IF NOT EXISTS bdot")
        # Wysyła przygotowane polecenie SQL do PostgreSQL.
        cur.execute(
        # Wysyła przygotowane polecenie SQL do PostgreSQL.
            """CREATE TABLE IF NOT EXISTS bdot._import_manifest (
                table_name text PRIMARY KEY,
                source_name text NOT NULL,
                source_layer text NOT NULL,
                geometry_kind text NOT NULL,
                imported_at timestamptz NOT NULL DEFAULT now()
            )"""
            # Wiersz 1 bloku — Dalsza część wyrażenia lub tekstu w main.
            # Wiersz 2 bloku — Dalsza część wyrażenia lub tekstu w main.
            # Wiersz 3 bloku — Dalsza część wyrażenia lub tekstu w main.
            # Wiersz 4 bloku — Dalsza część wyrażenia lub tekstu w main.
            # Wiersz 5 bloku — Dalsza część wyrażenia lub tekstu w main.
            # Wiersz 6 bloku — Dalsza część wyrażenia lub tekstu w main.
            # Wiersz 7 bloku — Domyka nawias wcześniejszego wyrażenia lub wywołania.
        )
        # Domyka nawias wcześniejszego wyrażenia lub wywołania.

    loaded = 0
    # Ustawia loaded na 0.
    used = set()
    # Zapisuje wynik w used. Ustawia wartość lub stan wskazanego obiektu.
    for file in found:
    # Pobiera kolejno elementy z found i podstawia pod file.
        dataset = ogr.Open(str(file))
        # Zapisuje wynik w dataset. Wywołuje ogr.Open z podanymi argumentami.
        if dataset is None:
        # Wykonuje blok, gdy dataset is None.
            print("Pomijam plik, ktorego nie moze otworzyc OGR:", file, flush=True)
            # Wyświetla komunikat lub wynik.
            continue
            # Pomija resztę tej iteracji i przechodzi do następnej.

        for index in range(dataset.GetLayerCount()):
        # Pobiera kolejno elementy z range(dataset.GetLayerCount()) i podstawia pod index.
            layer = dataset.GetLayerByIndex(index)
            # Zapisuje wynik w layer. Wywołuje dataset.GetLayerByIndex z podanymi argumentami.
            layer_name = layer.GetName()
            # Zapisuje wynik w layer_name. Wywołuje layer.GetName z podanymi argumentami.
            kind = geom_kind(layer.GetGeomType())
            # Zapisuje wynik w kind. Wywołuje geom_kind z podanymi argumentami.
            if kind is None:
            # Wykonuje blok, gdy kind is None.
                print("Pomijam warstwe bez obslugiwanej geometrii:", layer_name, flush=True)
                # Wyświetla komunikat lub wynik.
                continue
                # Pomija resztę tej iteracji i przechodzi do następnej.
            if not layer.GetSpatialRef():
            # Wchodzi do bloku, jeśli layer.GetSpatialRef() jest fałszywe lub puste.
                raise RuntimeError(f"Warstwa bez ukladu wspolrzednych: {file} / {layer_name}")
                # Zgłasza wyjątek i przerywa normalny przebieg.

            name = valid_name(layer_name if file.suffix.lower() == ".gpkg" else file.stem)
            # Zapisuje wynik w name. Wywołuje valid_name z podanymi argumentami.
            if not name:
            # Wchodzi do bloku, jeśli name jest fałszywe lub puste.
                raise RuntimeError(f"Niepoprawna nazwa warstwy: {layer_name}")
                # Zgłasza wyjątek i przerywa normalny przebieg.
            if name in used:
            # Wykonuje blok, gdy name in used.
                raise RuntimeError(
                # Zgłasza wyjątek i przerywa normalny przebieg.
                    f"Powtarza sie nazwa tabeli bdot.{name}. Uzyj paczki jednego powiatu i jednego formatu."
                    # Dalsza część wyrażenia lub tekstu w main.
                )
                # Domyka nawias wcześniejszego wyrażenia lub wywołania.
            used.add(name)
            # Wywołuje used.add z podanymi argumentami.

            cmd = [
            # Tworzy listę dla cmd.
                "ogr2ogr", "-f", "PostgreSQL", "PG:", str(file),
                # Kolejna część danych lub definicji używanej w main.
                "-nln", f"bdot.{name}",
                # Dalsza część wyrażenia lub tekstu w main.
                "-t_srs", "EPSG:3857",
                # Kolejna część danych lub definicji używanej w main.
                "-lco", "GEOMETRY_NAME=geom",
                # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. "-lco", "GEOMETRY_NAME.
                "-overwrite", "-progress",
                # Dalsza część wyrażenia lub tekstu w main.
            ]
            # Domyka listę.
            if file.suffix.lower() == ".gpkg":
            # Wykonuje blok, gdy file.suffix.lower() == '.gpkg'.
                cmd.append(layer_name)
                # Dopisuje element na końcu listy.

            print(f"Import {layer_name} -> bdot.{name} ({kind}, EPSG:3857)", flush=True)
            # Wyświetla komunikat lub wynik.
            subprocess.run(cmd, env=pg_env(), check=True)
            # Wywołuje subprocess.run z podanymi argumentami.
            # [NAUKA] Kursor wysyła SQL i odbiera wynik; blok with zamyka kursor po zakończeniu.
            with conn.cursor() as cur:
            # Otwiera kontekst i zapewnia jego zakończenie także przy błędzie.
                cur.execute(
                # Wysyła przygotowane polecenie SQL do PostgreSQL.
                    sql.SQL("CREATE INDEX IF NOT EXISTS {} ON {}.{} USING GIST (geom)").format(
                    # Dalsza część wyrażenia lub tekstu w main.
                        sql.Identifier("ix_" + name[:50] + "_geom"),
                        # Kolejna część danych lub definicji używanej w main.
                        sql.Identifier("bdot"),
                        # Dalsza część wyrażenia lub tekstu w main.
                        sql.Identifier(name),
                        # Dalsza część wyrażenia lub tekstu w main.
                    )
                    # Domyka nawias wcześniejszego wyrażenia lub wywołania.
                )
                # Domyka nawias wcześniejszego wyrażenia lub wywołania.
                cur.execute(sql.SQL("ANALYZE {}.{}").format(sql.Identifier("bdot"), sql.Identifier(name)))
                # Wysyła przygotowane polecenie SQL do PostgreSQL.
                cur.execute(
                # Wysyła przygotowane polecenie SQL do PostgreSQL.
                    """INSERT INTO bdot._import_manifest
                       (table_name, source_name, source_layer, geometry_kind, imported_at)
                       VALUES (%s, %s, %s, %s, now())
                       ON CONFLICT (table_name) DO UPDATE SET
                         source_name = EXCLUDED.source_name,
                         source_layer = EXCLUDED.source_layer,
                         geometry_kind = EXCLUDED.geometry_kind,
                         imported_at = now()""",
                    # Wiersz 1 bloku — Dalsza część wyrażenia lub tekstu w main.
                    # Wiersz 2 bloku — Dalsza część wyrażenia lub tekstu w main.
                    # Wiersz 3 bloku — Dalsza część wyrażenia lub tekstu w main.
                    # Wiersz 4 bloku — Dalsza część wyrażenia lub tekstu w main.
                    # Wiersz 5 bloku — Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. source_name .
                    # Wiersz 6 bloku — Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. source_layer .
                    # Wiersz 7 bloku — Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. geometry_kind .
                    # Wiersz 8 bloku — Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. imported_at .
                    (name, str(file.relative_to(ROOT)), layer_name, kind),
                    # Dalsza część wyrażenia lub tekstu w main.
                )
                # Domyka nawias wcześniejszego wyrażenia lub wywołania.
            loaded += 1
            # Aktualizuje loaded z użyciem poprzedniej wartości i 1.

    # [NAUKA] Zwolnienie połączenia z bazą. Niezatwierdzona transakcja nie zostaje utrwalona.
    conn.close()
    # Zamyka używany zasób.
    if loaded == 0:
    # Wykonuje blok, gdy loaded == 0.
        raise RuntimeError("Nie znaleziono zadnej klasy przestrzennej BDOT10k do importu.")
        # Zgłasza wyjątek i przerywa normalny przebieg.
    print(f"GOTOWE: {loaded} klas BDOT10k w schemacie bdot, EPSG:3857.", flush=True)
    # Wyświetla komunikat lub wynik.


# [NAUKA] Kod uruchomi się tutaj tylko przy bezpośrednim wykonaniu pliku, nie przy jego zwykłym imporcie.
if __name__ == "__main__":
# Przy bezpośrednim uruchomieniu warunek jest prawdziwy. Import modułu nie otworzy drugiego okna.
    try:
    # Rozpoczyna operacje, których błędy przechwyci except.
        main()
        # Rozpoczyna tworzenie okna aplikacji.
    except Exception as exc:
    # Obsługuje wyjątek Exception.
        print("BLAD IMPORTU:", exc, file=sys.stderr)
        # Wyświetla komunikat lub wynik.
        raise SystemExit(1)
        # Zgłasza wyjątek i przerywa normalny przebieg.
