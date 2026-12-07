"""Import county BDOT10k layers into PostgreSQL schema bdot in EPSG:3857.

Expected: archive downloaded/unpacked under /data/bdot10k. PostGIS is reached
through PGHOST, PGPORT, PGDATABASE, PGUSER and PGPASSWORD environment variables.
"""
import os
import re
import subprocess
import sys
from pathlib import Path

from osgeo import ogr
import psycopg2
from psycopg2 import sql

ROOT = Path(os.environ.get("BDOT_DIR", "/data/bdot10k"))
DB = dict(
    host=os.environ.get("PGHOST", "host.docker.internal"),
    port=os.environ.get("PGPORT", "5444"),
    dbname=os.environ.get("PGDATABASE", "psip"),
    user=os.environ.get("PGUSER", "psip"),
    password=os.environ.get("PGPASSWORD", "psip"),
)


# [NAUKA] Zamienia nazwę warstwy na krótką nazwę tabeli z małych liter, cyfr i podkreśleń.
# Wejście: name.
# Ważne wywołania w tym bloku: re.sub, re.sub('_+', '_', stem).strip, name.lower.
def valid_name(name):
    stem = re.sub(r"[^a-z0-9_]", "_", name.lower())
    stem = re.sub(r"_+", "_", stem).strip("_")
    return stem[:58]


# [NAUKA] Klasyfikuje typ OGR jako polygon, line albo point; nieobsługiwany typ daje None.
# Wejście: ogr_type.
# Ważne wywołania w tym bloku: ogr.GT_Flatten.
def geom_kind(ogr_type):
    flat = ogr.GT_Flatten(ogr_type)
    if flat in (ogr.wkbPolygon, ogr.wkbMultiPolygon):
        return "polygon"
    if flat in (ogr.wkbLineString, ogr.wkbMultiLineString):
        return "line"
    if flat in (ogr.wkbPoint, ogr.wkbMultiPoint):
        return "point"
    return None


# [NAUKA] Szuka plików GPKG w katalogu danych; jeśli ich nie ma, zwraca pliki SHP.
# Ważne wywołania w tym bloku: sorted, ROOT.is_dir, RuntimeError, ROOT.rglob.
def sources():
    if not ROOT.is_dir():
        raise RuntimeError("Brak katalogu /data/bdot10k z danymi GUGiK")
    gpkg_files = sorted(ROOT.rglob("*.gpkg"))
    if gpkg_files:
        return gpkg_files
    return sorted(ROOT.rglob("*.shp"))


# [NAUKA] Przygotowuje zmienne połączenia PostgreSQL dla uruchamianego procesu ogr2ogr.
# Ważne wywołania w tym bloku: os.environ.copy.
def pg_env():
    env = os.environ.copy()
    for key, value in [
        ("PGHOST", DB["host"]),
        ("PGPORT", DB["port"]),
        ("PGDATABASE", DB["dbname"]),
        ("PGUSER", DB["user"]),
        ("PGPASSWORD", DB["password"]),
    ]:
        env[key] = value
    return env


# [NAUKA] Importuje wszystkie obsługiwane warstwy BDOT i zapisuje manifest określający źródło oraz rodzaj geometrii.
# Ważne wywołania w tym bloku: ogr.UseExceptions, sources, psycopg2.connect, set, conn.close.
def main():
    # [NAUKA] OGR będzie zgłaszać wyjątki Python zamiast tylko zwracać kod błędu.
    ogr.UseExceptions()
    found = sources()
    if not found:
        raise RuntimeError("Nie znaleziono plikow *.gpkg ani *.shp w katalogu BDOT10k.")

    conn = psycopg2.connect(**DB)
    # [NAUKA] Każda instrukcja SQL jest zatwierdzana osobno; błąd późniejszego kroku nie cofa wcześniejszych.
    conn.autocommit = True
    # [NAUKA] Kursor wysyła SQL i odbiera wynik; blok with zamyka kursor po zakończeniu.
    with conn.cursor() as cur:
        cur.execute("CREATE SCHEMA IF NOT EXISTS bdot")
        cur.execute(
            """CREATE TABLE IF NOT EXISTS bdot._import_manifest (
                table_name text PRIMARY KEY,
                source_name text NOT NULL,
                source_layer text NOT NULL,
                geometry_kind text NOT NULL,
                imported_at timestamptz NOT NULL DEFAULT now()
            )"""
        )

    loaded = 0
    used = set()
    for file in found:
        dataset = ogr.Open(str(file))
        if dataset is None:
            print("Pomijam plik, ktorego nie moze otworzyc OGR:", file, flush=True)
            continue

        for index in range(dataset.GetLayerCount()):
            layer = dataset.GetLayerByIndex(index)
            layer_name = layer.GetName()
            kind = geom_kind(layer.GetGeomType())
            if kind is None:
                print("Pomijam warstwe bez obslugiwanej geometrii:", layer_name, flush=True)
                continue
            if not layer.GetSpatialRef():
                raise RuntimeError(f"Warstwa bez ukladu wspolrzednych: {file} / {layer_name}")

            name = valid_name(layer_name if file.suffix.lower() == ".gpkg" else file.stem)
            if not name:
                raise RuntimeError(f"Niepoprawna nazwa warstwy: {layer_name}")
            if name in used:
                raise RuntimeError(
                    f"Powtarza sie nazwa tabeli bdot.{name}. Uzyj paczki jednego powiatu i jednego formatu."
                )
            used.add(name)

            cmd = [
                "ogr2ogr", "-f", "PostgreSQL", "PG:", str(file),
                "-nln", f"bdot.{name}",
                "-t_srs", "EPSG:3857",
                "-lco", "GEOMETRY_NAME=geom",
                "-overwrite", "-progress",
            ]
            if file.suffix.lower() == ".gpkg":
                cmd.append(layer_name)

            print(f"Import {layer_name} -> bdot.{name} ({kind}, EPSG:3857)", flush=True)
            subprocess.run(cmd, env=pg_env(), check=True)
            # [NAUKA] Kursor wysyła SQL i odbiera wynik; blok with zamyka kursor po zakończeniu.
            with conn.cursor() as cur:
                cur.execute(
                    sql.SQL("CREATE INDEX IF NOT EXISTS {} ON {}.{} USING GIST (geom)").format(
                        sql.Identifier("ix_" + name[:50] + "_geom"),
                        sql.Identifier("bdot"),
                        sql.Identifier(name),
                    )
                )
                cur.execute(sql.SQL("ANALYZE {}.{}").format(sql.Identifier("bdot"), sql.Identifier(name)))
                cur.execute(
                    """INSERT INTO bdot._import_manifest
                       (table_name, source_name, source_layer, geometry_kind, imported_at)
                       VALUES (%s, %s, %s, %s, now())
                       ON CONFLICT (table_name) DO UPDATE SET
                         source_name = EXCLUDED.source_name,
                         source_layer = EXCLUDED.source_layer,
                         geometry_kind = EXCLUDED.geometry_kind,
                         imported_at = now()""",
                    (name, str(file.relative_to(ROOT)), layer_name, kind),
                )
            loaded += 1

    # [NAUKA] Zwolnienie połączenia z bazą. Niezatwierdzona transakcja nie zostaje utrwalona.
    conn.close()
    if loaded == 0:
        raise RuntimeError("Nie znaleziono zadnej klasy przestrzennej BDOT10k do importu.")
    print(f"GOTOWE: {loaded} klas BDOT10k w schemacie bdot, EPSG:3857.", flush=True)


# [NAUKA] Kod uruchomi się tutaj tylko przy bezpośrednim wykonaniu pliku, nie przy jego zwykłym imporcie.
if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("BLAD IMPORTU:", exc, file=sys.stderr)
        raise SystemExit(1)
