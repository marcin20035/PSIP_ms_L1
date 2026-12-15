"""PSIP: interaktywna mapa agregacji H3/BDOT10k w Tkinter.

Dane pozostaja w PostGIS. Wymaga: pillow, psycopg2-binary.
Uruchom z katalogu projektu za pomoca URUCHOM_MAPE_H3.bat.
"""
# Wiersz 1 bloku — Tekst dokumentacji.
# Wiersz 2 bloku — Kolejna część danych lub definicji używanej w moduł.
# Wiersz 3 bloku — Dalsza część wyrażenia lub tekstu w moduł.
# Wiersz 4 bloku — Dalsza część wyrażenia lub tekstu w moduł.
from __future__ import annotations
# Udostępnia annotations z modułu __future__.

import csv
# Udostępnia csv.
from contextlib import closing
# Udostępnia closing z modułu contextlib.
import json
# Udostępnia json.
import math
# Udostępnia math.
import queue
# Udostępnia queue.
import threading
# Udostępnia threading.
import tkinter as tk
# Udostępnia tkinter jako tk.
from dataclasses import dataclass, field
# Udostępnia dataclass, field z modułu dataclasses.
from collections import defaultdict
# Udostępnia defaultdict z modułu collections.
from functools import partial
# Udostępnia partial z modułu functools.
from pathlib import Path
# Udostępnia Path z modułu pathlib.
from tkinter import filedialog, messagebox, ttk
# Udostępnia filedialog, messagebox, ttk z modułu tkinter.

try:
# Rozpoczyna operacje, których błędy przechwyci except.
    import psycopg2
    # Udostępnia psycopg2.
    from psycopg2 import sql
    # Udostępnia sql z modułu psycopg2.
    from PIL import Image, ImageDraw, ImageTk
    # Udostępnia Image, ImageDraw, ImageTk z modułu PIL.
except ImportError as exc:
# Obsługuje wyjątek ImportError.
    raise SystemExit(
    # Zgłasza wyjątek i przerywa normalny przebieg.
        "Brak bibliotek. Uruchom URUCHOM_MAPE_H3.bat lub wpisz: "
        "py -3 -m pip install pillow psycopg2-binary reportlab"
        # Wiersz 1 bloku — Kolejna część danych lub definicji używanej w moduł.
        # Wiersz 2 bloku — Dalsza część wyrażenia lub tekstu w moduł.
    ) from exc
    # Domyka nawias wcześniejszego wyrażenia lub wywołania.

from osm_tiles import OSMTiles, OSM_ATTRIBUTION, ORTHO_TILE_URL, ORTHO_ATTRIBUTION
# Udostępnia OSMTiles, OSM_ATTRIBUTION, ORTHO_TILE_URL, ORTHO_ATTRIBUTION z modułu osm_tiles.
from eksport_h3 import prepare_export_image, export_pdf, fmt_num
# Udostępnia prepare_export_image, export_pdf, fmt_num z modułu eksport_h3.
from bdot_overlay import (list_layers, load_features, viewport_bounds, bounds_contains,
# Udostępnia list_layers, load_features, viewport_bounds, bounds_contains, draw_bdot, get_objects_at, MIN_DETAIL_SCALE, hover_feature z modułu bdot_overlay.
                          draw_bdot, get_objects_at, MIN_DETAIL_SCALE, hover_feature)
                          # Dalsza część wyrażenia lub tekstu w moduł.
from bdot_names import code_label, metric_label, attribute_label, preset_layers, group_of
# Udostępnia code_label, metric_label, attribute_label, preset_layers, group_of z modułu bdot_names.
from miejsce_search import find_place
# Udostępnia find_place z modułu miejsce_search.
from iop_ui import LoginView, iop_color, SIMPLE_METRICS, display_value
# Udostępnia LoginView, iop_color, SIMPLE_METRICS, display_value z modułu iop_ui.


APP_TITLE = "PSIP | H3 / BDOT10k — powiat miński [v5 • IOP v2]"
# Ustawia APP_TITLE na podany tekst.
BG = "#0c1621"
# Ustawia BG na podany tekst.
PANEL = "#142231"
# Ustawia PANEL na podany tekst.
EDGE = "#314355"
# Ustawia EDGE na podany tekst.
TXT = "#eff7fa"
# Ustawia TXT na podany tekst.
MUTED = "#9eb2c4"
# Ustawia MUTED na podany tekst.
GREEN = "#2ed77e"
# Ustawia GREEN na podany tekst.
GREEN_HOVER = "#23b768"
# Ustawia GREEN_HOVER na podany tekst.
MAP_BG = "#091824"
# Ustawia MAP_BG na podany tekst.
TABLES = {"R7": "iop_v2_r7", "R8": "iop_v2_r8", "R9": "iop_v2_r9"}
# Tworzy słownik dla TABLES.
RESOLUTION_COUNTS = {"R7": 302, "R8": 1885, "R9": 12460}
# Tworzy słownik dla RESOLUTION_COUNTS.


# [NAUKA] Funkcja fmt grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: value.
# Ważne wywołania w tym bloku: isinstance, str, f'{value:,.2f}'.replace(',', ' ').replace, int, f'{int(value):,}'.replace.
def fmt(value):
# Definiuje funkcję fmt. Ciało wykona się przy wywołaniu.
    if value is None:
    # Wykonuje blok, gdy value is None.
        return "—"
        # Kończy funkcję i zwraca '—'.
    if isinstance(value, (int, float)):
    # Wykonuje blok, gdy isinstance(value, (int, float)).
        if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        # Wykonuje blok, gdy isinstance(value, float) and (math.isnan(value) or math.isinf(value)).
            return "—"
            # Kończy funkcję i zwraca '—'.
        if value == int(value):
        # Wykonuje blok, gdy value == int(value).
            return f"{int(value):,}".replace(",", " ")
            # Kończy funkcję i zwraca f'{int(value):,}'.replace(',', ' '). Wywołuje f'{int(value):,}'.replace z podanymi argumentami.
        return f"{value:,.2f}".replace(",", " ").replace(".", ",")
        # Kończy funkcję i zwraca f'{value:,.2f}'.replace(',', ' ').replace('.', ','). Wywołuje f'{value:,.2f}'.replace(',', ' ').replace z podanymi argumentami.
    return str(value)
    # Kończy funkcję i zwraca str(value). Wywołuje str z podanymi argumentami.


# [NAUKA] Funkcja metric_display grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: name.
# Ważne wywołania w tym bloku: name.startswith, metric_label.
def metric_display(name):
# Definiuje funkcję metric_display. Ciało wykona się przy wywołaniu.
    if name.startswith("area_"):
    # Wykonuje blok, gdy name.startswith('area_').
        return metric_label(name)
        # Kończy funkcję i zwraca metric_label(name). Wywołuje metric_label z podanymi argumentami.
    if name.startswith("length_"):
    # Wykonuje blok, gdy name.startswith('length_').
        return metric_label(name)
        # Kończy funkcję i zwraca metric_label(name). Wywołuje metric_label z podanymi argumentami.
    if name.startswith("count_"):
    # Wykonuje blok, gdy name.startswith('count_').
        return metric_label(name)
        # Kończy funkcję i zwraca metric_label(name). Wywołuje metric_label z podanymi argumentami.
    return name
    # Kończy funkcję i zwraca name.


# [NAUKA] Funkcja metric_units grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: name.
# Ważne wywołania w tym bloku: name.endswith, name.startswith.
def metric_units(name):
# Definiuje funkcję metric_units. Ciało wykona się przy wywołaniu.
    if name == "iop_offroad": return "wskaźnik"
    # Wykonuje blok, gdy name == 'iop_offroad'. Kończy funkcję i zwraca 'wskaźnik'.
    if name.endswith("km_km2"): return "km/km²"
    # Wykonuje blok, gdy name.endswith('km_km2'). Kończy funkcję i zwraca 'km/km²'.
    if name.startswith("fraction_") or name == "unknown_fraction": return "udział 0–1"
    # Wykonuje blok, gdy name.startswith('fraction_') or name == 'unknown_fraction'. Kończy funkcję i zwraca 'udział 0–1'.
    return "m²" if name.startswith("area_") else "m" if name.startswith("length_") else "szt."
    # Kończy funkcję i zwraca 'm²' if name.startswith('area_') else 'm' if name.startswith('length_') else 'szt.'. Wybiera pierwszą wartość, gdy zachodzi name.startswith('area_'), w przeciwnym razie drugą.


# [NAUKA] Cel funkcji opisuje także poniższy docstring. Funkcja realizuje operację get_polygons.
# Wejście: geojson.
# Ważne wywołania w tym bloku: json.loads, geom.get.
def get_polygons(geojson):
# Cel funkcji opisuje także poniższy docstring. Funkcja realizuje operację get_polygons.
    """Zamienia GeoJSON Polygon/MultiPolygon na listę wielokątów z pierścieniami."""
    # Tekst dokumentacji.
    if not geojson:
    # Wchodzi do bloku, jeśli geojson jest fałszywe lub puste.
        return []
        # Kończy funkcję i zwraca [].
    geom = json.loads(geojson)
    # Zapisuje wynik w geom. Odczytuje dane z tekstu JSON.
    coords = geom.get("coordinates", [])
    # Zapisuje wynik w coords. Odczytuje wartość z obiektu. W słowniku drugi argument jest wartością zastępczą.
    typ = geom.get("type")
    # Zapisuje wynik w typ. Odczytuje wartość z obiektu. W słowniku drugi argument jest wartością zastępczą.
    if typ == "Polygon":
    # Wykonuje blok, gdy typ == 'Polygon'.
        return [coords]
        # Kończy funkcję i zwraca [coords].
    if typ == "MultiPolygon":
    # Wykonuje blok, gdy typ == 'MultiPolygon'.
        return coords
        # Kończy funkcję i zwraca coords.
    return []
    # Kończy funkcję i zwraca [].


# [NAUKA] Funkcja geometry_bbox grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: polygons.
# Ważne wywołania w tym bloku: float, min, max.
def geometry_bbox(polygons):
# Definiuje funkcję geometry_bbox. Ciało wykona się przy wywołaniu.
    minx = miny = float("inf")
    # Zapisuje wynik w minx, miny. Zamienia wartość na liczbę zmiennoprzecinkową.
    maxx = maxy = float("-inf")
    # Zapisuje wynik w maxx, maxy. Zamienia wartość na liczbę zmiennoprzecinkową.
    for poly in polygons:
    # Pobiera kolejno elementy z polygons i podstawia pod poly.
        for ring in poly:
        # Pobiera kolejno elementy z poly i podstawia pod ring.
            for point in ring:
            # Pobiera kolejno elementy z ring i podstawia pod point.
                x, y = point[:2]
                # Zapisuje wynik w (x, y). Pobiera element lub fragment z point według indeksu lub klucza.
                minx, miny = min(minx, x), min(miny, y)
                # Tworzy krotkę dla (minx, miny).
                maxx, maxy = max(maxx, x), max(maxy, y)
                # Tworzy krotkę dla (maxx, maxy).
    return minx, miny, maxx, maxy
    # Kończy funkcję i zwraca (minx, miny, maxx, maxy).


# [NAUKA] Funkcja in_ring grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: x, y, ring.
# Ważne wywołania w tym bloku: len, range.
def in_ring(x, y, ring):
# Definiuje funkcję in_ring. Ciało wykona się przy wywołaniu.
    inside = False
    # Ustawia inside na wartość logiczną False.
    n = len(ring)
    # Zapisuje wynik w n. Zlicza elementy lub znaki.
    for i in range(n):
    # Pobiera kolejno elementy z range(n) i podstawia pod i.
        x1, y1 = ring[i - 1][:2]
        # Zapisuje wynik w (x1, y1). Pobiera element lub fragment z ring[i - 1] według indeksu lub klucza.
        x2, y2 = ring[i][:2]
        # Zapisuje wynik w (x2, y2). Pobiera element lub fragment z ring[i] według indeksu lub klucza.
        if (y1 > y) != (y2 > y):
        # Wykonuje blok, gdy (y1 > y) != (y2 > y).
            cross_x = (x2 - x1) * (y - y1) / (y2 - y1) + x1
            # Zapisuje wynik w cross_x. Oblicza (x2 - x1) * (y - y1) / (y2 - y1) + x1.
            if x < cross_x:
            # Wykonuje blok, gdy x < cross_x.
                inside = not inside
                # Zapisuje wynik w inside.
    return inside
    # Kończy funkcję i zwraca inside.


# [NAUKA] Funkcja contains_point grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: feat, x, y.
# Ważne wywołania w tym bloku: in_ring, any.
def contains_point(feat, x, y):
# Definiuje funkcję contains_point. Ciało wykona się przy wywołaniu.
    bx0, by0, bx1, by1 = feat.bbox
    # Zapisuje wynik w (bx0, by0, bx1, by1).
    if not (bx0 <= x <= bx1 and by0 <= y <= by1):
    # Wchodzi do bloku, jeśli bx0 <= x <= bx1 and by0 <= y <= by1 jest fałszywe lub puste.
        return False
        # Kończy funkcję i zwraca False.
    for poly in feat.polygons:
    # Pobiera kolejno elementy z feat.polygons i podstawia pod poly.
        if poly and in_ring(x, y, poly[0]) and not any(in_ring(x, y, hole) for hole in poly[1:]):
        # Wykonuje blok, gdy poly and in_ring(x, y, poly[0]) and (not any((in_ring(x, y, hole) for hole in poly[1:]))).
            return True
            # Kończy funkcję i zwraca True.
    return False
    # Kończy funkcję i zwraca False.


@dataclass
# Dekorator zmienia sposób działania poniższej definicji.
class Feature:
# Definiuje klasę Feature.
    h3_id: str
    # Deklaruje h3_id typu str.
    polygons: list
    # Deklaruje polygons typu list.
    bbox: tuple
    # Deklaruje bbox typu tuple.


@dataclass
# Dekorator zmienia sposób działania poniższej definicji.
class Dataset:
# Definiuje klasę Dataset.
    table: str
    # Deklaruje table typu str.
    features: list[Feature]
    # Deklaruje features typu list[Feature].
    bounds: tuple
    # Deklaruje bounds typu tuple.
    metrics: dict[str, dict[str, float]] = field(default_factory=dict)
    # Deklaruje metrics typu dict[str, dict[str, float]].
    lookup: dict[str, Feature] = field(default_factory=dict)
    # Deklaruje lookup typu dict[str, Feature].
    spatial: dict[tuple[int, int], list[int]] = field(default_factory=dict)
    # Deklaruje spatial typu dict[tuple[int, int], list[int]].
    spatial_step: float = 5500.0
    # Deklaruje spatial_step typu float.

    # [NAUKA] Cel funkcji opisuje także poniższy docstring. Funkcja realizuje operację nearby.
    # Wejście: self, bounds. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: set, range, int, math.floor, self.spatial.get.
    def nearby(self, bounds):
    # Cel funkcji opisuje także poniższy docstring. Funkcja realizuje operację nearby.
        """Wyłącznie komórki H3 przecinające bieżące okno, zamiast 12 460 na klatkę."""
        # Tekst dokumentacji.
        x0, y0, x1, y1 = bounds
        # Zapisuje wynik w (x0, y0, x1, y1).
        k = self.spatial_step
        # Zapisuje wynik w k.
        xa, xb = int(math.floor(x0/k)), int(math.floor(x1/k))
        # Tworzy krotkę dla (xa, xb).
        ya, yb = int(math.floor(y0/k)), int(math.floor(y1/k))
        # Tworzy krotkę dla (ya, yb).
        if (xb-xa+1)*(yb-ya+1) > 3000:
        # Wykonuje blok, gdy (xb - xa + 1) * (yb - ya + 1) > 3000.
            return self.features
            # Kończy funkcję i zwraca self.features.
        seen = set()
        # Zapisuje wynik w seen. Ustawia wartość lub stan wskazanego obiektu.
        ids = []
        # Tworzy listę dla ids.
        for gx in range(xa, xb+1):
        # Pobiera kolejno elementy z range(xa, xb + 1) i podstawia pod gx.
            for gy in range(ya, yb+1):
            # Pobiera kolejno elementy z range(ya, yb + 1) i podstawia pod gy.
                for fid in self.spatial.get((gx, gy), ()):
                # Pobiera kolejno elementy z self.spatial.get((gx, gy), ()) i podstawia pod fid.
                    if fid not in seen:
                    # Wykonuje blok, gdy fid not in seen.
                        ids.append(fid)
                        # Dopisuje element na końcu listy.
                        seen.add(fid)
                        # Wywołuje seen.add z podanymi argumentami.
        return (self.features[i] for i in ids)
        # Kończy funkcję i zwraca (self.features[i] for i in ids). Przetwarza elementy w pętli zapisanej wewnątrz wyrażenia. Warunek if ogranicza wybór, jeśli występuje.


# [NAUKA] Otwiera lokalne połączenie do PostGIS w trybie tylko do odczytu, z limitami czasu zapytań.
# Wejście: cfg.
# Ważne wywołania w tym bloku: psycopg2.connect, local_db_host.
def open_db(cfg):
# Otwiera lokalne połączenie do PostGIS w trybie tylko do odczytu, z limitami czasu zapytań.
    from local_policy import local_db_host
    # Udostępnia local_db_host z modułu local_policy.
    return psycopg2.connect(
    # Kończy funkcję i zwraca psycopg2.connect(host=local_db_host(cfg['host']), port=cfg['port'], dbname=cfg['dbname'], user=. Nawiązuje połączenie według przekazanych ustawień.
        host=local_db_host(cfg["host"]), port=cfg["port"], dbname=cfg["dbname"],
        # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. host.
        user=cfg["user"], password=cfg["password"],
        # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. user.
        connect_timeout=8, application_name="PSIP_Tkinter_H3",
        # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. connect_timeout.
        options="-c default_transaction_read_only=on -c statement_timeout=30000",
        # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. options.
    )
    # Domyka nawias wcześniejszego wyrażenia lub wywołania.


# [NAUKA] Wczytuje geometrię i metrykę komórek z PostGIS, przygotowując dane do rysowania mapy.
# Wejście: cfg, table, metric.
# Ważne wywołania w tym bloku: float, Dataset, defaultdict, enumerate, dict.
#
# [BLOK FUNKCJI — PROSTYM JĘZYKIEM]
# PO CO: Przygotowanie danych z bazy do rysowania mapy.
# JAK DZIAŁA: Pobiera komórki, zamienia geometrię na postać użyteczną dla Pythona, oblicza ich
# prostokąty ograniczające i buduje indeks przestrzenny. Dołącza wartości wybranej metryki.
# EFEKT / CO POWIEDZIEĆ PROWADZĄCEMU: Zwraca Dataset, czyli zestaw danych w pamięci. Dzięki temu
# przesuwanie mapy nie wymaga ponownego pobrania wszystkich geometrii.
def load_geometry(cfg, table, metric):
# Definiuje funkcję load_geometry. Ciało wykona się przy wywołaniu.
    with closing(open_db(cfg)) as conn:
    # Otwiera kontekst i zapewnia jego zakończenie także przy błędzie.
        # [NAUKA] Kursor wysyła SQL i odbiera wynik; blok with zamyka kursor po zakończeniu.
        with conn.cursor() as cur:
        # Otwiera kontekst i zapewnia jego zakończenie także przy błędzie.
            cur.execute(sql.SQL(
            # Wysyła przygotowane polecenie SQL do PostgreSQL.
                'SELECT h3_id, {}, ST_AsGeoJSON(geom, 2) FROM grid.{} ORDER BY h3_id'
                # Określa dane pobierane z bazy.
            ).format(sql.Identifier(metric), sql.Identifier(table)))
            # Domyka nawias wcześniejszego wyrażenia lub wywołania.
            rows = cur.fetchall()
            # Zapisuje wynik w rows. Pobiera wszystkie pozostałe wiersze wyniku SQL.
    features = []
    # Tworzy listę dla features.
    values = {}
    # Tworzy słownik dla values.
    minx = miny = float("inf")
    # Zapisuje wynik w minx, miny. Zamienia wartość na liczbę zmiennoprzecinkową.
    maxx = maxy = float("-inf")
    # Zapisuje wynik w maxx, maxy. Zamienia wartość na liczbę zmiennoprzecinkową.
    for h3_id, value, geojson in rows:
    # Pobiera kolejno elementy z rows i podstawia pod (h3_id, value, geojson).
        polygons = get_polygons(geojson)
        # Zapisuje wynik w polygons. Wywołuje get_polygons z podanymi argumentami.
        if not polygons:
        # Wchodzi do bloku, jeśli polygons jest fałszywe lub puste.
            continue
            # Pomija resztę tej iteracji i przechodzi do następnej.
        bounds = geometry_bbox(polygons)
        # Zapisuje wynik w bounds. Wywołuje geometry_bbox z podanymi argumentami.
        if not all(map(math.isfinite, bounds)):
        # Wchodzi do bloku, jeśli all(map(math.isfinite, bounds)) jest fałszywe lub puste.
            continue
            # Pomija resztę tej iteracji i przechodzi do następnej.
        feat = Feature(str(h3_id), polygons, bounds)
        # Zapisuje wynik w feat. Wywołuje Feature z podanymi argumentami.
        features.append(feat)
        # Dopisuje element na końcu listy.
        values[feat.h3_id] = float(value or 0)
        # Zapisuje wynik w values[feat.h3_id]. Zamienia wartość na liczbę zmiennoprzecinkową.
        minx, miny = min(minx, bounds[0]), min(miny, bounds[1])
        # Tworzy krotkę dla (minx, miny).
        maxx, maxy = max(maxx, bounds[2]), max(maxy, bounds[3])
        # Tworzy krotkę dla (maxx, maxy).
    if not features:
    # Wchodzi do bloku, jeśli features jest fałszywe lub puste.
        raise RuntimeError(f"Tabela grid.{table} nie zawiera geometrii.")
        # Zgłasza wyjątek i przerywa normalny przebieg.
    ds = Dataset(table, features, (minx, miny, maxx, maxy))
    # Zapisuje wynik w ds. Wywołuje Dataset z podanymi argumentami.
    ds.lookup = {f.h3_id: f for f in features}
    # Zapisuje wynik w ds.lookup. Przetwarza elementy w pętli zapisanej wewnątrz wyrażenia. Warunek if ogranicza wybór, jeśli występuje.
    buckets = defaultdict(list)
    # Zapisuje wynik w buckets. Wywołuje defaultdict z podanymi argumentami.
    step = ds.spatial_step
    # Zapisuje wynik w step.
    for i, item in enumerate(features):
    # Pobiera kolejno elementy z enumerate(features) i podstawia pod (i, item).
        a, b, c, d = item.bbox
        # Zapisuje wynik w (a, b, c, d).
        for gx in range(math.floor(a / step), math.floor(c / step)+1):
        # Pobiera kolejno elementy z range(math.floor(a / step), math.floor(c / step) + 1) i podstawia pod gx.
            for gy in range(math.floor(b / step), math.floor(d / step)+1):
            # Pobiera kolejno elementy z range(math.floor(b / step), math.floor(d / step) + 1) i podstawia pod gy.
                buckets[(gx, gy)].append(i)
                # Dopisuje element na końcu listy.
    ds.spatial = dict(buckets)
    # Zapisuje wynik w ds.spatial. Wywołuje dict z podanymi argumentami.
    ds.metrics[metric] = values
    # Zapisuje wynik w ds.metrics[metric].
    return ds
    # Kończy funkcję i zwraca ds.


# [NAUKA] Pobiera wartości wybranej metryki z bazy dla już znanej geometrii.
# Wejście: cfg, table, metric.
# Ważne wywołania w tym bloku: closing, open_db, conn.cursor, cur.execute, sql.SQL('SELECT h3_id, {} FROM grid.{}').format.
#
# [BLOK FUNKCJI — PROSTYM JĘZYKIEM]
# PO CO: Zmiana wyświetlanego wskaźnika bez ponownego pobierania geometrii.
# JAK DZIAŁA: Wykonuje SELECT identyfikatora komórki i wybranej kolumny. Buduje słownik: identyfikator
# H3 -> wartość liczbowa.
# EFEKT / CO POWIEDZIEĆ PROWADZĄCEMU: Na przykład po przełączeniu wskaźnika aplikacja może użyć tych
# samych heksagonów, a zmienić tylko ich kolory.
def load_values(cfg, table, metric):
# Definiuje funkcję load_values. Ciało wykona się przy wywołaniu.
    with closing(open_db(cfg)) as conn:
    # Otwiera kontekst i zapewnia jego zakończenie także przy błędzie.
        # [NAUKA] Kursor wysyła SQL i odbiera wynik; blok with zamyka kursor po zakończeniu.
        with conn.cursor() as cur:
        # Otwiera kontekst i zapewnia jego zakończenie także przy błędzie.
            cur.execute(sql.SQL('SELECT h3_id, {} FROM grid.{}').format(
            # Wysyła przygotowane polecenie SQL do PostgreSQL.
                sql.Identifier(metric), sql.Identifier(table)))
                # Dalsza część wyrażenia lub tekstu w load_values.
            return {str(a): float(b or 0) for a, b in cur.fetchall()}
            # Kończy funkcję i zwraca {str(a): float(b or 0) for a, b in cur.fetchall()}. Przetwarza elementy w pętli zapisanej wewnątrz wyrażenia. Warunek if ogranicza wybór, jeśli występuje.


# [NAUKA] Funkcja interpolate_color grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: v, maxval.
# Ważne wywołania w tym bloku: min, tuple, int, math.log1p, len.
def interpolate_color(v, maxval):
# Definiuje funkcję interpolate_color. Ciało wykona się przy wywołaniu.
    if v <= 0:
    # Wykonuje blok, gdy v <= 0.
        return (28, 48, 64)
        # Kończy funkcję i zwraca (28, 48, 64).
    t = min(1.0, math.log1p(v) / math.log1p(max(1, maxval)))
    # Zapisuje wynik w t. Wybiera najmniejszą wartość.
    stops = ((29, 84, 86), (24, 148, 112), (48, 207, 123), (210, 247, 106))
    # Tworzy krotkę dla stops.
    scaled = t * (len(stops) - 1)
    # Zapisuje wynik w scaled. Oblicza t * (len(stops) - 1).
    i = min(int(scaled), len(stops) - 2)
    # Zapisuje wynik w i. Wybiera najmniejszą wartość.
    a, b = stops[i], stops[i + 1]
    # Tworzy krotkę dla (a, b).
    frac = scaled - i
    # Zapisuje wynik w frac. Oblicza scaled - i.
    return tuple(int(a[c] * (1 - frac) + b[c] * frac) for c in range(3))
    # Kończy funkcję i zwraca tuple((int(a[c] * (1 - frac) + b[c] * frac) for c in range(3))). Wywołuje tuple z podanymi argumentami.


# [NAUKA] Rysuje geometrię H3 i kolory metryki na obrazie Pillow. Obraz trafia następnie do widżetu mapy.
# Wejście: ds, metric, center, scale, size, osm, show_osm, overlay_alpha, request_tiles, tile_zoom, bdot_features, show_h3, transparent, color_fn.
# Ważne wywołania w tym bloku: bool, max, Image.new, ImageDraw.Draw, ds.nearby.
#
# [BLOK FUNKCJI — PROSTYM JĘZYKIEM]
# PO CO: Narysowanie aktualnego widoku heksagonów na obrazie.
# JAK DZIAŁA: Zna rozmiar okna, środek mapy i skalę. Wybiera widoczne obiekty, przelicza ich
# współrzędne na piksele i nadaje kolory według wartości wskaźnika.
# EFEKT / CO POWIEDZIEĆ PROWADZĄCEMU: Tworzy obraz, a nie tabelę w bazie. Ustawienia przezroczystości
# określają, jak mocno kolor komórki przykrywa podkład.
def draw_map(ds, metric, center, scale, size, osm=None, show_osm=False,
# Definiuje funkcję draw_map. Ciało wykona się przy wywołaniu.
             overlay_alpha=175, request_tiles=True, tile_zoom=None,
             # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. overlay_alpha.
             bdot_features=(), show_h3=True, transparent=False, color_fn=None):
             # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. bdot_features.
    """Draw current EPSG:3857 viewport; load only OSM tiles currently visible."""
    # Tekst dokumentacji.
    w, h = size
    # Zapisuje wynik w (w, h).
    w, h = max(w, 16), max(h, 16)
    # Tworzy krotkę dla (w, h).
    cx, cy = center
    # Zapisuje wynik w (cx, cy).
    use_osm = bool(show_osm and osm is not None)
    # Zapisuje wynik w use_osm. Wywołuje bool z podanymi argumentami.
    use_overlay = use_osm or transparent
    # Zapisuje wynik w use_overlay.
    if use_overlay:
    # Wykonuje blok, gdy use_overlay.
        img = osm.compose(center, scale, (w, h),
        # Zapisuje wynik w img. Wybiera pierwszą wartość, gdy zachodzi use_osm, w przeciwnym razie drugą.
                          allow_network=request_tiles, zoom_override=tile_zoom) if use_osm else None
                          # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. allow_network.
        # Draw a translucent vector H3 layer over the OSM street map.
        overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        # Zapisuje wynik w overlay. Wywołuje Image.new z podanymi argumentami.
        draw = ImageDraw.Draw(overlay)
        # Zapisuje wynik w draw. Wywołuje ImageDraw.Draw z podanymi argumentami.
    else:
    # Wariant alternatywny.
        img = Image.new("RGB", (w, h), MAP_BG)
        # Zapisuje wynik w img. Wywołuje Image.new z podanymi argumentami.
        draw = ImageDraw.Draw(img)
        # Zapisuje wynik w draw. Wywołuje ImageDraw.Draw z podanymi argumentami.
    values = ds.metrics[metric]
    # Zapisuje wynik w values. Pobiera element lub fragment z ds.metrics według indeksu lub klucza.
    maxval = max((v for v in values.values() if math.isfinite(v)), default=0)
    # Zapisuje wynik w maxval. Wybiera największą wartość.
    x0, x1 = cx - w / (2 * scale), cx + w / (2 * scale)
    # Tworzy krotkę dla (x0, x1).
    y0, y1 = cy - h / (2 * scale), cy + h / (2 * scale)
    # Tworzy krotkę dla (y0, y1).
    visible = 0
    # Ustawia visible na 0.
    for f in ds.nearby((x0, y0, x1, y1)) if show_h3 else ():
    # Pobiera kolejno elementy z ds.nearby((x0, y0, x1, y1)) if show_h3 else () i podstawia pod f.
        fx0, fy0, fx1, fy1 = f.bbox
        # Zapisuje wynik w (fx0, fy0, fx1, fy1).
        if fx1 < x0 or fx0 > x1 or fy1 < y0 or fy0 > y1:
        # Wykonuje blok, gdy fx1 < x0 or fx0 > x1 or fy1 < y0 or (fy0 > y1).
            continue
            # Pomija resztę tej iteracji i przechodzi do następnej.
        visible += 1
        # Aktualizuje visible z użyciem poprzedniej wartości i 1.
        value = values.get(f.h3_id, 0)
        # Zapisuje wynik w value. Odczytuje wartość z obiektu. W słowniku drugi argument jest wartością zastępczą.
        fill = color_fn(value) if color_fn else iop_color(value) if metric == "iop_offroad" else interpolate_color(value, maxval)
        # Zapisuje wynik w fill. Wybiera pierwszą wartość, gdy zachodzi color_fn, w przeciwnym razie drugą.
        if use_overlay:
        # Wykonuje blok, gdy use_overlay.
            # Null values are gray rather than black; high values are vivid green.
            color = (*fill, overlay_alpha) if color_fn or metric == "iop_offroad" or value > 0 else (105, 119, 128, max(45, overlay_alpha - 55))
            # Zapisuje wynik w color. Wybiera pierwszą wartość, gdy zachodzi color_fn or metric == 'iop_offroad' or value > 0, w przeciwnym razie drugą.
            border = (32, 55, 63, min(230, overlay_alpha + 30))
            # Tworzy krotkę dla border.
        else:
        # Wariant alternatywny.
            color = fill
            # Zapisuje wynik w color.
            border = (13, 37, 44)
            # Tworzy krotkę dla border.
        for poly in f.polygons:
        # Pobiera kolejno elementy z f.polygons i podstawia pod poly.
            if not poly:
            # Wchodzi do bloku, jeśli poly jest fałszywe lub puste.
                continue
                # Pomija resztę tej iteracji i przechodzi do następnej.
            outer = [((p[0] - cx) * scale + w / 2, (cy - p[1]) * scale + h / 2)
            # Zapisuje wynik w outer. Przetwarza elementy w pętli zapisanej wewnątrz wyrażenia. Warunek if ogranicza wybór, jeśli występuje.
                     for p in poly[0]]
                     # Dalsza część wyrażenia lub tekstu w draw_map.
            if len(outer) >= 3:
            # Wykonuje blok, gdy len(outer) >= 3.
                draw.polygon(outer, fill=color)
                # Wywołuje draw.polygon z podanymi argumentami.
                if max(fx1 - fx0, fy1 - fy0) * scale > 7:
                # Wykonuje blok, gdy max(fx1 - fx0, fy1 - fy0) * scale > 7.
                    draw.line(outer + outer[:1], fill=border, width=1)
                    # Wywołuje draw.line z podanymi argumentami.
            for hole in poly[1:]:
            # Pobiera kolejno elementy z poly[1:] i podstawia pod hole.
                hole_px = [((p[0] - cx) * scale + w / 2, (cy - p[1]) * scale + h / 2)
                # Zapisuje wynik w hole_px. Przetwarza elementy w pętli zapisanej wewnątrz wyrażenia. Warunek if ogranicza wybór, jeśli występuje.
                           for p in hole]
                           # Dalsza część wyrażenia lub tekstu w draw_map.
                if len(hole_px) >= 3:
                # Wykonuje blok, gdy len(hole_px) >= 3.
                    draw.polygon(hole_px, fill=(0, 0, 0, 0) if use_overlay else MAP_BG)
                    # Wywołuje draw.polygon z podanymi argumentami.
    if transparent:
    # Wykonuje blok, gdy transparent.
        img = overlay
        # Zapisuje wynik w img.
    elif use_osm:
    # Wykonuje blok, gdy use_osm.
        img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
        # Zapisuje wynik w img. Wywołuje Image.alpha_composite(img.convert('RGBA'), overlay).convert z podanymi argumentami.
    if bdot_features:
    # Wykonuje blok, gdy bdot_features.
        img = draw_bdot(img, bdot_features, center, scale, (w, h))
        # Zapisuje wynik w img. Wywołuje draw_bdot z podanymi argumentami.
    return img, visible, maxval
    # Kończy funkcję i zwraca (img, visible, maxval).


class H3App:
# Definiuje klasę H3App.
    # [NAUKA] Inicjalizuje obiekt: zapisuje stan, tworzy potrzebne elementy i rejestruje obsługę zdarzeń.
    # Wejście: self, root, mode. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: root.title, root.geometry, root.minsize, root.configure, queue.Queue.
    def __init__(self, root, mode="Prosty"):
    # Inicjalizuje obiekt: zapisuje stan, tworzy potrzebne elementy i rejestruje obsługę zdarzeń.
        self.root = root
        # Zapisuje wynik w self.root.
        root.title(APP_TITLE)
        # Wywołuje root.title z podanymi argumentami.
        root.geometry("1430x880")
        # Wywołuje root.geometry z podanymi argumentami.
        root.minsize(990, 650)
        # Wywołuje root.minsize z podanymi argumentami.
        root.configure(bg=BG)
        # Zmienia właściwości istniejącego elementu.
        self.messages = queue.Queue()
        # Zapisuje wynik w self.messages. Tworzy kolejkę do wymiany danych między wątkami.
        self.datasets = {}
        # Tworzy słownik dla self.datasets.
        self.available_metrics = []
        # Tworzy listę dla self.available_metrics.
        self.metric_labels = {}
        # Tworzy słownik dla self.metric_labels.
        self.connected = False
        # Ustawia self.connected na wartość logiczną False.
        self.cfg = None
        # Ustawia self.cfg na brak wartości (None).
        self.active_level = "R7"
        # Ustawia self.active_level na podany tekst.
        self.active_metric = None
        # Ustawia self.active_metric na brak wartości (None).
        self.current_ds = None
        # Ustawia self.current_ds na brak wartości (None).
        self.center = (0.0, 0.0)
        # Tworzy krotkę dla self.center.
        self.scale = 1.0
        # Ustawia self.scale na 1.0.
        self.fit_done = False
        # Ustawia self.fit_done na wartość logiczną False.
        self.load_version = 0
        # Ustawia self.load_version na 0.
        self.render_version = 0
        # Ustawia self.render_version na 0.
        self.render_busy = False
        # Ustawia self.render_busy na wartość logiczną False.
        self.preview_source = None
        # Ustawia self.preview_source na brak wartości (None).
        self.preview_small = None
        # Ustawia self.preview_small na brak wartości (None).
        self.preview_busy = False
        # Ustawia self.preview_busy na wartość logiczną False.
        self.preview_epoch = 0
        # Ustawia self.preview_epoch na 0.
        self.vector_cache = None
        # Ustawia self.vector_cache na brak wartości (None).
        self.tile_dirty = False
        # Ustawia self.tile_dirty na wartość logiczną False.
        self.preview_last = 0.0
        # Ustawia self.preview_last na 0.0.
        self.simple_mode = mode == "Prosty"
        # Zapisuje wynik w self.simple_mode. Wynikiem porównania jest True albo False.
        self.initial_mode = mode
        # Zapisuje wynik w self.initial_mode.
        self.show_h3 = tk.BooleanVar(value=True)
        # Zapisuje wynik w self.show_h3. Przechowuje stan włączony lub wyłączony w Tk.
        self.compare_mode = False
        # Ustawia self.compare_mode na wartość logiczną False.
        self.compare_ids = []
        # Tworzy listę dla self.compare_ids.
        self.hover_job = None
        # Ustawia self.hover_job na brak wartości (None).
        self.hover_coords = None
        # Ustawia self.hover_coords na brak wartości (None).
        self.tooltip_id = None
        # Ustawia self.tooltip_id na brak wartości (None).
        self.tooltip_bg = None
        # Ustawia self.tooltip_bg na brak wartości (None).
        self.place_req = 0
        # Ustawia self.place_req na 0.
        self.search_entries = []
        # Tworzy listę dla self.search_entries.
        self.photo = None
        # Ustawia self.photo na brak wartości (None).
        self.image_item = None
        # Ustawia self.image_item na brak wartości (None).
        self.render_after_id = None
        # Ustawia self.render_after_id na brak wartości (None).
        self.drag_start = None
        # Ustawia self.drag_start na brak wartości (None).
        self.drag_distance = 0
        # Ustawia self.drag_distance na 0.
        self.selected_id = None
        # Ustawia self.selected_id na brak wartości (None).
        self.selection_lines = []
        # Tworzy listę dla self.selection_lines.
        self.table_window = None
        # Ustawia self.table_window na brak wartości (None).
        self.table_rows = []
        # Tworzy listę dla self.table_rows.
        self.table_page = 0
        # Ustawia self.table_page na 0.
        self.table_page_size = 100
        # Ustawia self.table_page_size na 100.
        self.table_req = 0
        # Ustawia self.table_req na 0.
        self.backgrounds = {
        # Tworzy słownik dla self.backgrounds.
            "Zwykła mapa": OSMTiles(lambda: self.messages.put(("osm_tile",))),
            # Kolejna część danych lub definicji używanej w __init__.
            "Ortofotomapa": OSMTiles(lambda: self.messages.put(("osm_tile",)),
            # Kolejna część danych lub definicji używanej w __init__.
                cache_dir=Path.home() / ".psip_h3" / "geoportal_orto_tiles",
                # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. cache_dir.
                base_url=ORTHO_TILE_URL, attribution=ORTHO_ATTRIBUTION),
                # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. base_url.
        }
        # Domyka słownik lub zbiór.
        self.osm_tiles = self.backgrounds["Zwykła mapa"]
        # Zapisuje wynik w self.osm_tiles. Pobiera element lub fragment z self.backgrounds według indeksu lub klucza.
        self.zoom_goal = None
        # Ustawia self.zoom_goal na brak wartości (None).
        self.zoom_after = None
        # Ustawia self.zoom_after na brak wartości (None).
        self.preview_after = None
        # Ustawia self.preview_after na brak wartości (None).
        self.preview_shown = False
        # Ustawia self.preview_shown na wartość logiczną False.
        self.bdot_kinds = {}
        # Tworzy słownik dla self.bdot_kinds.
        self.bdot_selected = set()
        # Zapisuje wynik w self.bdot_selected. Ustawia wartość lub stan wskazanego obiektu.
        self.bdot_features = ()
        # Tworzy krotkę dla self.bdot_features.
        self.bdot_bounds = None
        # Ustawia self.bdot_bounds na brak wartości (None).
        self.bdot_cache_selection = ()
        # Tworzy krotkę dla self.bdot_cache_selection.
        self.bdot_busy = False
        # Ustawia self.bdot_busy na wartość logiczną False.
        self.bdot_version = 0
        # Ustawia self.bdot_version na 0.
        self.bdot_after = None
        # Ustawia self.bdot_after na brak wartości (None).
        self.bdot_limit_reached = 0
        # Ustawia self.bdot_limit_reached na 0.
        self.bdot_layers_window = None
        # Ustawia self.bdot_layers_window na brak wartości (None).
        self.bdot_objects_window = None
        # Ustawia self.bdot_objects_window na brak wartości (None).
        self._build_ui()
        # Wywołuje self._build_ui z podanymi argumentami.
        self.on_mode_changed()
        # Wywołuje self.on_mode_changed z podanymi argumentami.
        root.after(150, self.connect)
        # Planuje wywołanie w pętli Tk po podanym czasie w milisekundach.
        root.after(70, self._poll)
        # Planuje wywołanie w pętli Tk po podanym czasie w milisekundach.
        root.protocol("WM_DELETE_WINDOW", self._close)
        # Wywołuje root.protocol z podanymi argumentami.

    # [NAUKA] Funkcja _label grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, parent, text, size, color, bold. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: tk.Label, parent.cget.
    def _label(self, parent, text, size=10, color=TXT, bold=False, **kwargs):
    # Definiuje funkcję _label. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        return tk.Label(parent, text=text, bg=parent.cget("bg"), fg=color,
        # Kończy funkcję i zwraca tk.Label(parent, text=text, bg=parent.cget('bg'), fg=color, font=('Segoe UI', size, 'bold' if b. Tworzy etykietę z tekstem lub obrazem.
                        font=("Segoe UI", size, "bold" if bold else "normal"), **kwargs)
                        # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. font.

    # [NAUKA] Funkcja _build_ui grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: tk.Frame, header.pack, tk.StringVar, ttk.Combobox, self.mode_select.pack.
    def _build_ui(self):
    # Definiuje funkcję _build_ui. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        header = tk.Frame(self.root, bg=BG, padx=22, pady=15)
        # Zapisuje wynik w header. Grupuje elementy interfejsu w jednym kontenerze.
        header.pack(fill="x")
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        self._label(header, "⬡  PSIP  /  H3 + BDOT10K", 18, bold=True).pack(side="left")
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        self._label(header, "  POWIAT MIŃSKI   •   EPSG:3857", 10, MUTED).pack(side="left", padx=12)
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        self.mode_var = tk.StringVar(value=self.initial_mode)
        # Zapisuje wynik w self.mode_var. Tworzy zmienną tekstową synchronizowaną z kontrolką Tk.
        self.mode_select = ttk.Combobox(header, textvariable=self.mode_var,
        # Zapisuje wynik w self.mode_select. Wywołuje ttk.Combobox z podanymi argumentami.
                           values=["Prosty", "Profesjonalny"], state="readonly", width=17)
                           # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. values.
        self.mode_select.pack(side="right", padx=(8, 0))
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        self.mode_select.bind("<<ComboboxSelected>>", self.on_mode_changed)
        # Łączy zdarzenie z funkcją obsługi. Tk poda jej obiekt zdarzenia.
        self._label(header, "TRYB:", 9, GREEN, bold=True).pack(side="right")
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.

        outer = tk.Frame(self.root, bg=BG)
        # Zapisuje wynik w outer. Grupuje elementy interfejsu w jednym kontenerze.
        outer.pack(fill="both", expand=True, padx=15, pady=(0, 13))
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        sidebar = tk.Frame(outer, bg=PANEL, width=325)
        # Zapisuje wynik w sidebar. Grupuje elementy interfejsu w jednym kontenerze.
        sidebar.pack(side="left", fill="y", padx=(0, 11))
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        sidebar.pack_propagate(False)
        # Wywołuje sidebar.pack_propagate z podanymi argumentami.
        sidebar_canvas = tk.Canvas(sidebar, bg=PANEL, highlightthickness=0,
        # Zapisuje wynik w sidebar_canvas. Wywołuje tk.Canvas z podanymi argumentami.
                                   borderwidth=0)
                                   # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. borderwidth.
        sidebar_scroll = ttk.Scrollbar(sidebar, orient="vertical", command=sidebar_canvas.yview)
        # Zapisuje wynik w sidebar_scroll. Wywołuje ttk.Scrollbar z podanymi argumentami.
        sidebar_canvas.configure(yscrollcommand=sidebar_scroll.set)
        # Zmienia właściwości istniejącego elementu.
        sidebar_scroll.pack(side="right", fill="y")
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        sidebar_canvas.pack(side="left", fill="both", expand=True)
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        controls = tk.Frame(sidebar_canvas, bg=PANEL, padx=17, pady=17)
        # Zapisuje wynik w controls. Grupuje elementy interfejsu w jednym kontenerze.
        window_id = sidebar_canvas.create_window((0, 0), anchor="nw", window=controls)
        # Zapisuje wynik w window_id. Wywołuje sidebar_canvas.create_window z podanymi argumentami.
        controls.bind("<Configure>", lambda _e: sidebar_canvas.configure(scrollregion=sidebar_canvas.bbox("all")))
        # Łączy zdarzenie z funkcją obsługi. Tk poda jej obiekt zdarzenia.
        sidebar_canvas.bind("<Configure>", lambda e: sidebar_canvas.itemconfig(window_id, width=e.width))
        # Łączy zdarzenie z funkcją obsługi. Tk poda jej obiekt zdarzenia.

        # [NAUKA] Funkcja scroll_sidebar grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Wejście: e.
        # Ważne wywołania w tym bloku: sidebar_canvas.yview_scroll.
        def scroll_sidebar(e):
        # Definiuje funkcję scroll_sidebar. Ciało wykona się przy wywołaniu.
            sidebar_canvas.yview_scroll(-1 if e.delta > 0 else 1, "units")
            # Wywołuje sidebar_canvas.yview_scroll z podanymi argumentami.
        # Capture scroll only when pointer is above the side panel (not the map).
        sidebar.bind("<Enter>", lambda _e: sidebar_canvas.bind_all("<MouseWheel>", scroll_sidebar))
        # Łączy zdarzenie z funkcją obsługi. Tk poda jej obiekt zdarzenia.
        sidebar.bind("<Leave>", lambda _e: sidebar_canvas.unbind_all("<MouseWheel>"))
        # Łączy zdarzenie z funkcją obsługi. Tk poda jej obiekt zdarzenia.

        self._label(controls, "ŹRÓDŁO DANYCH • TYLKO ODCZYT", 10, bold=True).pack(anchor="w")
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        self.env_var = tk.StringVar(value="test • 5444")
        # Zapisuje wynik w self.env_var. Tworzy zmienną tekstową synchronizowaną z kontrolką Tk.
        self.env_box = ttk.Combobox(controls, textvariable=self.env_var,
        # Zapisuje wynik w self.env_box. Wywołuje ttk.Combobox z podanymi argumentami.
            values=["test • 5444", "qa • 5446", "main • 5447"], state="readonly")
            # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. values.
        self.env_box.pack(fill="x", pady=8)
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        self.env_box.bind("<<ComboboxSelected>>", self.change_environment)
        # Łączy zdarzenie z funkcją obsługi. Tk poda jej obiekt zdarzenia.
        self.connection_panel = tk.Frame(controls, bg=PANEL)
        # Zapisuje wynik w self.connection_panel. Grupuje elementy interfejsu w jednym kontenerze.
        self.connection_panel.pack(fill="x")
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        self._label(self.connection_panel, "POŁĄCZENIE Z POSTGIS", 11, bold=True).pack(anchor="w", pady=(0, 9))
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        fields = (("host", "Serwer", "localhost"), ("port", "Port", "5444"),
        # Tworzy krotkę dla fields.
                  ("dbname", "Baza danych", "psip"), ("user", "Login", "psip"),
                  # Dalsza część wyrażenia lub tekstu w _build_ui.
                  ("password", "Hasło", "psip"))
                  # Dalsza część wyrażenia lub tekstu w _build_ui.
        self.vars = {}
        # Tworzy słownik dla self.vars.
        for key, title, val in fields:
        # Pobiera kolejno elementy z fields i podstawia pod (key, title, val).
            self._label(self.connection_panel, title, 9, MUTED).pack(anchor="w", pady=(6, 2))
            # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
            var = tk.StringVar(value=val)
            # Zapisuje wynik w var. Tworzy zmienną tekstową synchronizowaną z kontrolką Tk.
            self.vars[key] = var
            # Zapisuje wynik w self.vars[key].
            ent = tk.Entry(self.connection_panel, textvariable=var, font=("Segoe UI", 11),
            # Zapisuje wynik w ent. Tworzy jednoliniowe pole do wpisywania tekstu.
                           bg="#0c1b28", fg=TXT, insertbackground=TXT,
                           # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. bg.
                           relief="flat", highlightthickness=1,
                           # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. relief.
                           highlightbackground=EDGE, highlightcolor=GREEN,
                           # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. highlightbackground.
                           show="●" if key == "password" else "")
                           # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. show.
            ent.pack(fill="x", ipady=6)
            # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.

        self.btn_connect = tk.Button(controls, text="▶  URUCHOM MAPĘ", bg=GREEN,
        # Zapisuje wynik w self.btn_connect. Tworzy przycisk. command wskazuje działanie po kliknięciu.
                                     activebackground=GREEN_HOVER, fg="#062016",
                                     # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. activebackground.
                                     activeforeground="#062016", relief="flat", cursor="hand2",
                                     # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. activeforeground.
                                     font=("Segoe UI", 12, "bold"), pady=12,
                                     # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. font.
                                     command=self.connect)
                                     # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. command.
        self.btn_connect.pack(fill="x", pady=(20, 10))
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.

        self._label(controls, "SZUKAJ MIEJSCOWOŚCI LUB ADRESU", 10, bold=True).pack(anchor="w", pady=(9, 6))
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        self.place_var = tk.StringVar()
        # Zapisuje wynik w self.place_var. Tworzy zmienną tekstową synchronizowaną z kontrolką Tk.
        self.place_input = tk.Entry(controls, textvariable=self.place_var, font=("Segoe UI", 10),
        # Zapisuje wynik w self.place_input. Tworzy jednoliniowe pole do wpisywania tekstu.
                  bg="#0c1b28", fg=TXT, insertbackground=TXT, relief="flat")
                  # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. bg.
        self.place_input.pack(fill="x", ipady=7)
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        self.place_input.bind("<Return>", self.search_place)
        # Łączy zdarzenie z funkcją obsługi. Tk poda jej obiekt zdarzenia.
        self.search_btn = tk.Button(controls, text="⌕  Znajdź na mapie", command=self.search_place,
        # Zapisuje wynik w self.search_btn. Tworzy przycisk. command wskazuje działanie po kliknięciu.
                         bg="#264152", fg=TXT, relief="flat", pady=7)
                         # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. bg.
        self.search_btn.pack(fill="x", pady=(4, 9))
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.

        self._label(controls, "ROZDZIELCZOŚĆ H3", 10, bold=True).pack(anchor="w", pady=(6, 8))
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        self.level_var = tk.StringVar(value="R7")
        # Zapisuje wynik w self.level_var. Tworzy zmienną tekstową synchronizowaną z kontrolką Tk.
        radios = tk.Frame(controls, bg=PANEL)
        # Zapisuje wynik w radios. Grupuje elementy interfejsu w jednym kontenerze.
        radios.pack(fill="x")
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        for key in TABLES:
        # Pobiera kolejno elementy z TABLES i podstawia pod key.
            rb = tk.Radiobutton(radios, text=key, value=key, variable=self.level_var,
            # Zapisuje wynik w rb. Wywołuje tk.Radiobutton z podanymi argumentami.
                                command=self.change_dataset, indicatoron=False,
                                # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. command.
                                font=("Segoe UI", 11, "bold"),
                                # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. font.
                                bg="#253647", activebackground="#345467",
                                # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. bg.
                                fg=TXT, activeforeground=TXT, selectcolor="#16754c",
                                # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. fg.
                                relief="flat", borderwidth=0, pady=8)
                                # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. relief.
            rb.pack(side="left", fill="x", expand=True, padx=2)
            # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.

        self._label(controls, "ATRYBUT DO KOLOROWANIA", 10, bold=True).pack(anchor="w", pady=(22, 7))
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        self.metric_var = tk.StringVar()
        # Zapisuje wynik w self.metric_var. Tworzy zmienną tekstową synchronizowaną z kontrolką Tk.
        self.metric_box = ttk.Combobox(controls, textvariable=self.metric_var,
        # Zapisuje wynik w self.metric_box. Wywołuje ttk.Combobox z podanymi argumentami.
                                        values=[], state="readonly", height=18)
                                        # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. values.
        self.metric_box.pack(fill="x", ipady=4)
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        self.metric_box.bind("<<ComboboxSelected>>", self.change_metric)
        # Łączy zdarzenie z funkcją obsługi. Tk poda jej obiekt zdarzenia.
        self._label(controls, "IOP v2 • drogi • bariery • pokrycie terenu", 9, MUTED).pack(anchor="w", pady=(6, 12))
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.

        self.btn_fit = tk.Button(controls, text="⌖  Dopasuj mapę", command=self.fit_map,
        # Zapisuje wynik w self.btn_fit. Tworzy przycisk. command wskazuje działanie po kliknięciu.
                                 bg="#264152", fg=TXT, activebackground="#355d70",
                                 # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. bg.
                                 relief="flat", font=("Segoe UI", 10), pady=7)
                                 # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. relief.
        self.btn_fit.pack(fill="x", pady=(5, 7))
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        self.btn_table = tk.Button(controls, text="▦  Pełna tabela atrybutów", command=self.open_table,
        # Zapisuje wynik w self.btn_table. Tworzy przycisk. command wskazuje działanie po kliknięciu.
                                   bg="#264152", fg=TXT, activebackground="#355d70",
                                   # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. bg.
                                   relief="flat", font=("Segoe UI", 10), pady=7)
                                   # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. relief.
        self.btn_table.pack(fill="x", pady=(0, 7))
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        self.btn_export = tk.Button(controls, text="↓  Eksport CSV (wszystkie pola)", command=self.export_csv,
        # Zapisuje wynik w self.btn_export. Tworzy przycisk. command wskazuje działanie po kliknięciu.
                                    bg="#264152", fg=TXT, activebackground="#355d70",
                                    # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. bg.
                                    relief="flat", font=("Segoe UI", 10), pady=7)
                                    # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. relief.
        self.btn_export.pack(fill="x")
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        self.compare_btn = tk.Button(controls, text="⇄  PORÓWNAJ DWA HEKSAGONY",
        # Zapisuje wynik w self.compare_btn. Tworzy przycisk. command wskazuje działanie po kliknięciu.
               command=self.start_compare, bg="#236b5c", fg=TXT, relief="flat",
               # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. command.
               font=("Segoe UI", 10, "bold"), pady=9)
               # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. font.
        self.compare_btn.pack(fill="x", pady=(10, 2))
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        self._label(controls, "Po włączeniu kliknij komórkę A, a potem B.", 8, MUTED).pack(anchor="w")
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.

        self._label(controls, "OBIEKTY BDOT10K", 10, bold=True).pack(anchor="w", pady=(15, 5))
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        self.bdot_var = tk.BooleanVar(value=True)
        # Zapisuje wynik w self.bdot_var. Przechowuje stan włączony lub wyłączony w Tk.
        tk.Checkbutton(controls, text="Wyświetl oryginalne obiekty BDOT",
        # Wywołuje tk.Checkbutton(controls, text='Wyświetl oryginalne obiekty BDOT', variable=self.bdot_var, comma z podanymi argumentami.
                       variable=self.bdot_var, command=self._on_bdot_changed,
                       # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. variable.
                       bg=PANEL, fg=TXT, selectcolor="#253647", activebackground=PANEL,
                       # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. bg.
                       activeforeground=TXT, font=("Segoe UI", 9)).pack(anchor="w")
                       # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. activeforeground.
        self.bdot_btn = tk.Button(controls, text="▤  Warstwy BDOT10K (64 klasy)",
        # Zapisuje wynik w self.bdot_btn. Tworzy przycisk. command wskazuje działanie po kliknięciu.
                                  command=self.open_bdot_layers,
                                  # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. command.
                                  bg="#335069", fg=TXT, relief="flat",
                                  # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. bg.
                                  activebackground="#456780", font=("Segoe UI", 10), pady=7)
                                  # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. activebackground.
        self.bdot_btn.pack(fill="x", pady=(5, 2))
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        self._label(controls, "SZYBKIE WARSTWY (WŁ./WYŁ.)", 8, MUTED).pack(anchor="w", pady=(10,4))
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        self.quick_vars = {}
        # Tworzy słownik dla self.quick_vars.
        for title in ("Budynki", "Drogi i kolej", "Wody", "Lasy i teren"):
        # Pobiera kolejno elementy z ('Budynki', 'Drogi i kolej', 'Wody', 'Lasy i teren') i podstawia pod title.
            bv = tk.BooleanVar(value=title in ("Budynki", "Drogi i kolej", "Wody"))
            # Zapisuje wynik w bv. Przechowuje stan włączony lub wyłączony w Tk.
            self.quick_vars[title] = bv
            # Zapisuje wynik w self.quick_vars[title].
            tk.Checkbutton(controls, text=title, variable=bv,
            # Wywołuje tk.Checkbutton(controls, text=title, variable=bv, command=lambda n=title: self.toggle_quick_lay z podanymi argumentami.
                    command=lambda n=title: self.toggle_quick_layer(n),
                    # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. command.
                    bg=PANEL, fg=TXT, activebackground=PANEL, activeforeground=TXT,
                    # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. bg.
                    selectcolor="#253647", font=("Segoe UI", 9)).pack(anchor="w")
                    # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. selectcolor.
        self.bdot_label = self._label(controls, "Zbliż mapę, aby zobaczyć budynki i drogi.", 8, MUTED,
        # Zapisuje wynik w self.bdot_label. Wywołuje self._label z podanymi argumentami.
                                      wraplength=275, justify="left")
                                      # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. wraplength.
        self.bdot_label.pack(anchor="w", pady=(1, 3))
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.

        legend = tk.Frame(controls, bg=PANEL)
        # Zapisuje wynik w legend. Grupuje elementy interfejsu w jednym kontenerze.
        legend.pack(fill="x", pady=(25, 0))
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        self._label(legend, "LEGENDA", 9, MUTED, bold=True).pack(anchor="w", pady=(0, 7))
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        self.legend_canvas = tk.Canvas(legend, height=15, highlightthickness=0, bg=PANEL)
        # Zapisuje wynik w self.legend_canvas. Wywołuje tk.Canvas z podanymi argumentami.
        self.legend_canvas.pack(fill="x")
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        self.legend_canvas.bind("<Configure>", lambda _e: self._legend_draw())
        # Łączy zdarzenie z funkcją obsługi. Tk poda jej obiekt zdarzenia.
        self.legend_label = self._label(legend, "0 — maksimum dla wybranego atrybutu", 9, MUTED)
        # Zapisuje wynik w self.legend_label. Wywołuje self._label z podanymi argumentami.
        self.legend_label.configure(wraplength=270, justify="left")
        # Zmienia właściwości istniejącego elementu.
        self.legend_label.pack(anchor="w", pady=5)
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        tk.Button(controls, text="☆  Zapamiętaj widok", command=self.save_view,
        # Wywołuje tk.Button(controls, text='☆  Zapamiętaj widok', command=self.save_view, bg='#264152', fg=TXT, r z podanymi argumentami.
                  bg="#264152", fg=TXT, relief="flat", pady=7).pack(fill="x", pady=(12,4))
                  # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. bg.
        tk.Button(controls, text="↩  Wróć do zapisanego widoku", command=self.restore_view,
        # Wywołuje tk.Button(controls, text='↩  Wróć do zapisanego widoku', command=self.restore_view, bg='#264152 z podanymi argumentami.
                  bg="#264152", fg=TXT, relief="flat", pady=7).pack(fill="x", pady=4)
                  # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. bg.
        tk.Button(controls, text="?  Jak czytać mapę", command=self.show_help,
        # Wywołuje tk.Button(controls, text='?  Jak czytać mapę', command=self.show_help, bg='#264152', fg=TXT, re z podanymi argumentami.
                  bg="#264152", fg=TXT, relief="flat", pady=7).pack(fill="x", pady=4)
                  # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. bg.
        self._label(controls, "Kółko myszy: płynne przybliżanie", 9, MUTED).pack(anchor="w", pady=(22, 2))
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        self._label(controls, "Lewy przycisk: przesuwanie mapy", 9, MUTED).pack(anchor="w")
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        self._label(controls, "Kliknij heksagon: 64 agregacje", 9, MUTED).pack(anchor="w", pady=(2, 0))
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        self._label(controls, "Shift + klik: oryginalne atrybuty BDOT", 9, MUTED).pack(anchor="w", pady=(2, 0))
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.

        right = tk.Frame(outer, bg=BG)
        # Zapisuje wynik w right. Grupuje elementy interfejsu w jednym kontenerze.
        right.pack(side="left", fill="both", expand=True)
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.

        toolbar = tk.Frame(right, bg=PANEL, padx=11, pady=7)
        # Zapisuje wynik w toolbar. Grupuje elementy interfejsu w jednym kontenerze.
        toolbar.pack(fill="x", pady=(0, 8))
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        self.osm_var = tk.BooleanVar(value=True)
        # Zapisuje wynik w self.osm_var. Przechowuje stan włączony lub wyłączony w Tk.
        self.osm_toggle = tk.Checkbutton(
        # Zapisuje wynik w self.osm_toggle. Wywołuje tk.Checkbutton z podanymi argumentami.
            toolbar, text="Podkład", variable=self.osm_var,
            # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. toolbar, text.
            command=self._on_osm_changed, bg=PANEL, fg=TXT,
            # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. command.
            activebackground=PANEL, activeforeground=TXT, selectcolor="#253647",
            # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. activebackground.
            font=("Segoe UI", 10, "bold"))
            # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. font.
        self.osm_toggle.pack(side="left", padx=(0, 4))
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        self.background_var = tk.StringVar(value="Zwykła mapa")
        # Zapisuje wynik w self.background_var. Tworzy zmienną tekstową synchronizowaną z kontrolką Tk.
        self.background_box = ttk.Combobox(toolbar, textvariable=self.background_var,
        # Zapisuje wynik w self.background_box. Wywołuje ttk.Combobox z podanymi argumentami.
            values=list(self.backgrounds), state="readonly", width=15)
            # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. values.
        self.background_box.pack(side="left", padx=(0, 10))
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        self.background_box.bind("<<ComboboxSelected>>", self.change_background)
        # Łączy zdarzenie z funkcją obsługi. Tk poda jej obiekt zdarzenia.
        tk.Checkbutton(toolbar, text="H3", variable=self.show_h3,
        # Wywołuje tk.Checkbutton(toolbar, text='H3', variable=self.show_h3, command=lambda: self.schedule_render( z podanymi argumentami.
              command=lambda: self.schedule_render(0), bg=PANEL, fg=TXT,
              # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. command.
              activebackground=PANEL, activeforeground=TXT,
              # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. activebackground.
              selectcolor="#253647", font=("Segoe UI", 10, "bold")).pack(side="left", padx=(0,12))
              # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. selectcolor.
        self._label(toolbar, "H3:", 9, MUTED).pack(side="left")
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        self.opacity_var = tk.IntVar(value=178)
        # Zapisuje wynik w self.opacity_var. Wywołuje tk.IntVar z podanymi argumentami.
        self.opacity_slider = tk.Scale(toolbar, from_=65, to=230, orient="horizontal",
        # Zapisuje wynik w self.opacity_slider. Wywołuje tk.Scale z podanymi argumentami.
                                       variable=self.opacity_var, command=self._on_opacity_changed,
                                       # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. variable.
                                       showvalue=False, bg=PANEL, fg=TXT, troughcolor="#2a4655",
                                       # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. showvalue.
                                       highlightthickness=0, bd=0, length=115)
                                       # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. highlightthickness.
        self.opacity_slider.pack(side="left", padx=(4, 13))
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        self.btn_pdf = tk.Button(toolbar, text="▤  Raport PDF", command=self.export_report_pdf,
        # Zapisuje wynik w self.btn_pdf. Tworzy przycisk. command wskazuje działanie po kliknięciu.
                                 bg="#296553", fg=TXT, activebackground="#378a71",
                                 # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. bg.
                                 relief="flat", font=("Segoe UI", 10, "bold"), padx=12, pady=6)
                                 # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. relief.
        self.btn_pdf.pack(side="right", padx=(6, 0))
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        self.btn_png = tk.Button(toolbar, text="▧  Eksport mapy PNG", command=self.export_map_png,
        # Zapisuje wynik w self.btn_png. Tworzy przycisk. command wskazuje działanie po kliknięciu.
                                 bg="#294154", fg=TXT, activebackground="#355d70",
                                 # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. bg.
                                 relief="flat", font=("Segoe UI", 10), padx=12, pady=6)
                                 # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. relief.
        self.btn_png.pack(side="right")
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.

        map_wrap = tk.Frame(right, bg=MAP_BG, highlightthickness=1, highlightbackground=EDGE)
        # Zapisuje wynik w map_wrap. Grupuje elementy interfejsu w jednym kontenerze.
        map_wrap.pack(fill="both", expand=True)
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        self.canvas = tk.Canvas(map_wrap, bg=MAP_BG, highlightthickness=0, cursor="fleur")
        # Zapisuje wynik w self.canvas. Wywołuje tk.Canvas z podanymi argumentami.
        self.canvas.pack(fill="both", expand=True)
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        self.canvas.bind("<Configure>", self.on_resize)
        # Łączy zdarzenie z funkcją obsługi. Tk poda jej obiekt zdarzenia.
        self.canvas.bind("<ButtonPress-1>", self.on_press)
        # Łączy zdarzenie z funkcją obsługi. Tk poda jej obiekt zdarzenia.
        self.canvas.bind("<B1-Motion>", self.on_drag)
        # Łączy zdarzenie z funkcją obsługi. Tk poda jej obiekt zdarzenia.
        self.canvas.bind("<ButtonRelease-1>", self.on_release)
        # Łączy zdarzenie z funkcją obsługi. Tk poda jej obiekt zdarzenia.
        self.canvas.bind("<Shift-Button-1>", self.on_bdot_inspect)
        # Łączy zdarzenie z funkcją obsługi. Tk poda jej obiekt zdarzenia.
        self.canvas.bind("<MouseWheel>", self.on_wheel)
        # Łączy zdarzenie z funkcją obsługi. Tk poda jej obiekt zdarzenia.
        self.canvas.bind("<Motion>", self.on_hover)
        # Łączy zdarzenie z funkcją obsługi. Tk poda jej obiekt zdarzenia.
        self.canvas.bind("<Leave>", self.hide_hover)
        # Łączy zdarzenie z funkcją obsługi. Tk poda jej obiekt zdarzenia.
        self.canvas.bind("<Control-Button-1>", self.on_compare_click)
        # Łączy zdarzenie z funkcją obsługi. Tk poda jej obiekt zdarzenia.
        self.canvas.bind("<Button-4>", lambda e: self.zoom(e.x, e.y, 1))
        # Łączy zdarzenie z funkcją obsługi. Tk poda jej obiekt zdarzenia.
        self.canvas.bind("<Button-5>", lambda e: self.zoom(e.x, e.y, -1))
        # Łączy zdarzenie z funkcją obsługi. Tk poda jej obiekt zdarzenia.
        self.osm_attribution = tk.Label(self.canvas, text=OSM_ATTRIBUTION,
        # Zapisuje wynik w self.osm_attribution. Tworzy etykietę z tekstem lub obrazem.
                                        fg="#243847", bg="#ffffff", padx=5, pady=2,
                                        # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. fg.
                                        font=("Segoe UI", 8))
                                        # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. font.
        self.osm_attribution.place(relx=1.0, rely=1.0, x=-8, y=-8, anchor="se")
        # Ustawia pozycję elementu w obrębie rodzica.
        self.map_key = tk.Frame(self.canvas, bg="#142231", padx=10, pady=7)
        # Zapisuje wynik w self.map_key. Grupuje elementy interfejsu w jednym kontenerze.
        self.map_key.place(relx=0, rely=1, x=12, y=-12, anchor="sw")
        # Ustawia pozycję elementu w obrębie rodzica.
        tk.Label(self.map_key, text="IOP v2 • poza drogami", bg=PANEL, fg=TXT,
        # Wywołuje tk.Label(self.map_key, text='IOP v2 • poza drogami', bg=PANEL, fg=TXT, font=('Segoe UI', 9, 'bo z podanymi argumentami.
                 font=("Segoe UI", 9, "bold")).pack(anchor="w")
                 # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. font.
        key_row = tk.Frame(self.map_key, bg=PANEL)
        # Zapisuje wynik w key_row. Grupuje elementy interfejsu w jednym kontenerze.
        key_row.pack(fill="x", pady=(4,0))
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        for color, title in [("#d73027", "Ograniczenia"), ("#ffffff", "Neutralny"), ("#1a9850", "Korzystne")]:
        # Pobiera kolejno elementy z [('#d73027', 'Ograniczenia'), ('#ffffff', 'Neutralny'), ('#1a9850', 'Korzystne')] i podstawia pod (color, title).
            tk.Label(key_row, text="  ", bg=color).pack(side="left", padx=(0,3))
            # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
            tk.Label(key_row, text=title, bg=PANEL, fg=TXT, font=("Segoe UI", 8)).pack(side="left", padx=(0,8))
            # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        self.canvas.bind("<plus>", lambda _e: self.zoom_center(1))
        # Łączy zdarzenie z funkcją obsługi. Tk poda jej obiekt zdarzenia.
        self.canvas.bind("<minus>", lambda _e: self.zoom_center(-1))
        # Łączy zdarzenie z funkcją obsługi. Tk poda jej obiekt zdarzenia.
        self.root.bind("<Control-Home>", lambda _e: self.fit_map())
        # Łączy zdarzenie z funkcją obsługi. Tk poda jej obiekt zdarzenia.
        self.canvas.create_text(50, 60, anchor="nw", text="Kliknij zielony przycisk «URUCHOM MAPĘ»",
        # Rysuje napis na płótnie i zwraca jego identyfikator.
                                font=("Segoe UI", 17, "bold"), fill="#b4d9ca")
                                # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. font.

        detail = tk.Frame(right, bg=PANEL, height=178, padx=13, pady=10)
        # Zapisuje wynik w detail. Grupuje elementy interfejsu w jednym kontenerze.
        detail.pack(fill="x", pady=(10, 0))
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        detail.pack_propagate(False)
        # Wywołuje detail.pack_propagate z podanymi argumentami.
        self.selected_label = self._label(detail, "WYBRANY HEKSAGON — kliknij komórkę na mapie", 10, bold=True)
        # Zapisuje wynik w self.selected_label. Wywołuje self._label z podanymi argumentami.
        self.selected_label.pack(anchor="w", pady=(0, 7))
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        self.details = ttk.Treeview(detail, columns=("pole", "wartosc"), show="headings", height=5)
        # Zapisuje wynik w self.details. Wywołuje ttk.Treeview z podanymi argumentami.
        self.details.heading("pole", text="Atrybut")
        # Wywołuje self.details.heading z podanymi argumentami.
        self.details.heading("wartosc", text="Wartość")
        # Wywołuje self.details.heading z podanymi argumentami.
        self.details.column("pole", width=430, stretch=True)
        # Wywołuje self.details.column z podanymi argumentami.
        self.details.column("wartosc", width=160, anchor="e")
        # Wywołuje self.details.column z podanymi argumentami.
        sc = ttk.Scrollbar(detail, orient="vertical", command=self.details.yview)
        # Zapisuje wynik w sc. Wywołuje ttk.Scrollbar z podanymi argumentami.
        self.details.configure(yscrollcommand=sc.set)
        # Zmienia właściwości istniejącego elementu.
        self.details.pack(side="left", fill="both", expand=True)
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        sc.pack(side="right", fill="y")
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.

        self.status_var = tk.StringVar(value="Gotowe do połączenia z localhost:5444")
        # Zapisuje wynik w self.status_var. Tworzy zmienną tekstową synchronizowaną z kontrolką Tk.
        statusbar = tk.Frame(self.root, bg="#101f2b", height=29)
        # Zapisuje wynik w statusbar. Grupuje elementy interfejsu w jednym kontenerze.
        statusbar.pack(fill="x")
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        self._label(statusbar, "  ● ", 9, GREEN).pack(side="left")
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        self._label(statusbar, "  ", 9, MUTED).pack(side="right")
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        tk.Label(statusbar, textvariable=self.status_var, bg="#101f2b", fg=MUTED,
        # Wywołuje tk.Label(statusbar, textvariable=self.status_var, bg='#101f2b', fg=MUTED, font=('Segoe UI', 9), z podanymi argumentami.
                 font=("Segoe UI", 9), anchor="w").pack(fill="x", pady=5)
                 # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. font.
        self._set_style()
        # Wywołuje self._set_style z podanymi argumentami.

    # [NAUKA] Funkcja _set_style grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: ttk.Style, style.theme_use, style.configure, style.map, self.root.option_add.
    def _set_style(self):
    # Definiuje funkcję _set_style. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        style = ttk.Style(self.root)
        # Zapisuje wynik w style. Wywołuje ttk.Style z podanymi argumentami.
        style.theme_use("clam")
        # Wywołuje style.theme_use z podanymi argumentami.
        style.configure("Treeview", background="#112536", fieldbackground="#112536",
        # Zmienia właściwości istniejącego elementu.
                        foreground=TXT, rowheight=25, bordercolor=EDGE)
                        # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. foreground.
        style.configure("Treeview.Heading", background="#294154", foreground=TXT,
        # Zmienia właściwości istniejącego elementu.
                        relief="flat", font=("Segoe UI", 9, "bold"))
                        # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. relief.
        style.map("Treeview", background=[("selected", "#216648")])
        # Wywołuje style.map z podanymi argumentami.
        style.configure("TCombobox", fieldbackground="#102333", background="#294154",
        # Zmienia właściwości istniejącego elementu.
                        foreground=TXT, arrowcolor=TXT)
                        # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. foreground.
        style.map("TCombobox", fieldbackground=[("readonly", "#102333")],
        # Wywołuje style.map z podanymi argumentami.
                  foreground=[("readonly", TXT)], selectbackground=[("readonly", "#102333")],
                  # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. foreground.
                  selectforeground=[("readonly", TXT)])
                  # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. selectforeground.
        self.root.option_add("*TCombobox*Listbox.background", "#142231")
        # Wywołuje self.root.option_add z podanymi argumentami.
        self.root.option_add("*TCombobox*Listbox.foreground", TXT)
        # Wywołuje self.root.option_add z podanymi argumentami.

    # [NAUKA] Funkcja on_mode_changed grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, _event. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self._set_status, self.mode_var.get, self.connection_panel.pack_forget, self.btn_table.pack_forget, self.btn_export.pack_forget.
    def on_mode_changed(self, _event=None):
    # Definiuje funkcję on_mode_changed. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        self.simple_mode = self.mode_var.get() == "Prosty"
        # Zapisuje wynik w self.simple_mode. Wynikiem porównania jest True albo False.
        if self.simple_mode:
        # Wykonuje blok, gdy self.simple_mode.
            self.connection_panel.pack_forget()
            # Wywołuje self.connection_panel.pack_forget z podanymi argumentami.
            self.btn_table.pack_forget()
            # Wywołuje self.btn_table.pack_forget z podanymi argumentami.
            self.btn_export.pack_forget()
            # Wywołuje self.btn_export.pack_forget z podanymi argumentami.
        else:
        # Wariant alternatywny.
            self.connection_panel.pack(fill="x", before=self.btn_connect)
            # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
            self.btn_table.pack(fill="x", pady=(0,7), before=self.compare_btn)
            # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
            self.btn_export.pack(fill="x", before=self.compare_btn)
            # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        if self.available_metrics:
        # Wykonuje blok, gdy self.available_metrics.
            cols = SIMPLE_METRICS if self.simple_mode else self.available_metrics
            # Zapisuje wynik w cols. Wybiera pierwszą wartość, gdy zachodzi self.simple_mode, w przeciwnym razie drugą.
            self.metric_labels = {metric_label(c, not self.simple_mode): c for c in cols if c in self.available_metrics}
            # Zapisuje wynik w self.metric_labels. Przetwarza elementy w pętli zapisanej wewnątrz wyrażenia. Warunek if ogranicza wybór, jeśli występuje.
            self.metric_box['values'] = list(self.metric_labels)
            # Zapisuje wynik w self.metric_box['values']. Wywołuje list z podanymi argumentami.
            previous = self.active_metric
            # Zapisuje wynik w previous.
            if previous not in self.metric_labels.values():
            # Wykonuje blok, gdy previous not in self.metric_labels.values().
                previous = "iop_offroad"
                # Ustawia previous na podany tekst.
            self.metric_var.set(metric_label(previous, not self.simple_mode))
            # Ustawia wartość lub stan wskazanego obiektu.
            if previous != self.active_metric:
            # Wykonuje blok, gdy previous != self.active_metric.
                self.change_metric()
                # Wywołuje self.change_metric z podanymi argumentami.
            if self.selected_id and self.current_ds:
            # Wykonuje blok, gdy self.selected_id and self.current_ds.
                self._async(self._selection_worker, self.load_version, self.current_ds.table, self.selected_id)
                # Wywołuje self._async z podanymi argumentami.
        self._set_status("Tryb prosty — najważniejsze wskaźniki" if self.simple_mode else "Tryb profesjonalny — pełne dane i ustawienia")
        # Wywołuje self._set_status z podanymi argumentami.

    # [NAUKA] Funkcja change_environment grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, _event. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.vars['port'].set, self.connect, self.env_var.get().split('•')[-1].strip, self.env_var.get().split, self.env_var.get.
    def change_environment(self, _event=None):
    # Definiuje funkcję change_environment. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        self.vars["port"].set(self.env_var.get().split("•")[-1].strip())
        # Ustawia wartość lub stan wskazanego obiektu.
        self.connect()
        # Nawiązuje połączenie według przekazanych ustawień.

    # [NAUKA] Funkcja save_view grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: dict, path.write_text, self._set_status, self.opacity_var.get, self.background_var.get.
    def save_view(self):
    # Definiuje funkcję save_view. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        if not self.current_ds:
        # Sprawdza, czy brakuje aktywnego zbioru danych. Wtedy dalsza obsługa mapy może zostać pominięta.
            return
            # Kończy funkcję bez wartości wyniku (None).
        path = Path(__file__).resolve().parents[2] / "data" / "tkinter_view.json"
        # Zapisuje wynik w path. Oblicza Path(__file__).resolve().parents[2] / 'data' / 'tkinter_view.json'.
        data = dict(center=self.center, scale=self.scale, level=self.active_level,
        # Zapisuje wynik w data. Wywołuje dict z podanymi argumentami.
                    metric=self.active_metric, opacity=self.opacity_var.get(), background=self.background_var.get())
                    # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. metric.
        try:
        # Rozpoczyna operacje, których błędy przechwyci except.
            path.write_text(json.dumps(data), encoding="utf-8")
            # Zapisuje tekst do pliku.
            self._set_status("Zapamiętano widok mapy — bez zapisywania hasła.")
            # Wywołuje self._set_status z podanymi argumentami.
        except OSError as exc:
        # Obsługuje wyjątek OSError.
            messagebox.showerror("Zapis widoku", str(exc))
            # Wywołuje messagebox.showerror z podanymi argumentami.

    # [NAUKA] Funkcja restore_view grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: json.loads, float, tuple, self.level_var.set, self.metric_var.set.
    def restore_view(self):
    # Definiuje funkcję restore_view. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        if not self.current_ds:
        # Sprawdza, czy brakuje aktywnego zbioru danych. Wtedy dalsza obsługa mapy może zostać pominięta.
            return
            # Kończy funkcję bez wartości wyniku (None).
        path = Path(__file__).resolve().parents[2] / "data" / "tkinter_view.json"
        # Zapisuje wynik w path. Oblicza Path(__file__).resolve().parents[2] / 'data' / 'tkinter_view.json'.
        try:
        # Rozpoczyna operacje, których błędy przechwyci except.
            data = json.loads(path.read_text(encoding="utf-8"))
            # Zapisuje wynik w data. Odczytuje dane z tekstu JSON.
            scale = float(data['scale'])
            # Zapisuje wynik w scale. Zamienia wartość na liczbę zmiennoprzecinkową.
            center = tuple(float(v) for v in data['center'])
            # Zapisuje wynik w center. Wywołuje tuple z podanymi argumentami.
            if len(center) != 2 or not all(math.isfinite(v) and abs(v)<21000000 for v in center) or not .00001<=scale<=25:
            # Wykonuje blok, gdy len(center) != 2 or not all((math.isfinite(v) and abs(v) < 21000000 for v in center)) or (not 1.
                raise ValueError("Nieprawidłowy zapis widoku")
                # Zgłasza wyjątek i przerywa normalny przebieg.
            self.zoom_goal = None
            # Ustawia self.zoom_goal na brak wartości (None).
            self.center, self.scale = center, scale
            # Tworzy krotkę dla (self.center, self.scale).
            self.level_var.set(data['level'] if data['level'] in TABLES else 'R7')
            # Ustawia wartość lub stan wskazanego obiektu.
            metric = data['metric'] if data['metric'] in self.metric_labels.values() else 'iop_offroad'
            # Zapisuje wynik w metric. Wybiera pierwszą wartość, gdy zachodzi data['metric'] in self.metric_labels.values(), w przeciwnym razie drugą.
            self.metric_var.set(metric_label(metric, not self.simple_mode))
            # Ustawia wartość lub stan wskazanego obiektu.
            self.opacity_var.set(max(65,min(230,int(data.get('opacity',178)))))
            # Ustawia wartość lub stan wskazanego obiektu.
            self.background_var.set(data.get('background', 'Zwykła mapa') if data.get('background', 'Zwykła mapa') in self.backgrounds else 'Zwykła mapa')
            # Ustawia wartość lub stan wskazanego obiektu.
            self.change_background()
            # Wywołuje self.change_background z podanymi argumentami.
            self.change_dataset()
            # Wywołuje self.change_dataset z podanymi argumentami.
        except (OSError, ValueError, KeyError, TypeError) as exc:
        # Obsługuje wyjątek (OSError, ValueError, KeyError, TypeError).
            messagebox.showinfo("Zapisany widok", "Najpierw zapamiętaj widok.\n" + str(exc))
            # Wywołuje messagebox.showinfo z podanymi argumentami.

    # [NAUKA] Funkcja show_help grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: messagebox.showinfo.
    def show_help(self):
    # Definiuje funkcję show_help. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        messagebox.showinfo("Jak czytać mapę", "IOP v2: czerwony = ograniczenia, biały = blisko zera, zielony = korzystniejsze warunki.\n\n"
            "To wskaźnik warunków pozadrogowych, nie procent ani gwarancja przejazdu. Drogi i potencjalne bariery oglądasz osobno.\n\n"
            "Kółko: zoom pod kursorem. Przeciąganie: przesuwanie. Kliknięcie: dane komórki. Ctrl+Home: cały powiat.\n\n"
            "Tryb prosty: najważniejsze wskaźniki. Profesjonalny: pełne atrybuty i ustawienia bazy. Każdy tryb tylko odczytuje dane.\n\n"
            "Podkłady: OpenStreetMap lub ortofotomapa GUGiK / Geoportal. Wybierz nad mapą. Internet potrzebny do nowych kafelków i wyszukiwania adresów.")
        # Wiersz 1 bloku — Wywołuje messagebox.showinfo z podanymi argumentami.
        # Wiersz 2 bloku — Dalsza część wyrażenia lub tekstu w show_help.
        # Wiersz 3 bloku — Kolejna część danych lub definicji używanej w show_help.
        # Wiersz 4 bloku — Kolejna część danych lub definicji używanej w show_help.
        # Wiersz 5 bloku — Kolejna część danych lub definicji używanej w show_help.

    # [NAUKA] Funkcja toggle_quick_layer grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, title. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: preset_layers, self.quick_vars[title].get, self._invalidate_bdot, self.schedule_render, self.bdot_kinds.keys.
    def toggle_quick_layer(self, title):
    # Definiuje funkcję toggle_quick_layer. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        group = preset_layers(self.bdot_kinds.keys(), title)
        # Zapisuje wynik w group. Wywołuje preset_layers z podanymi argumentami.
        if self.quick_vars[title].get():
        # Wykonuje blok, gdy self.quick_vars[title].get().
            self.bdot_selected |= group
            # Aktualizuje self.bdot_selected z użyciem poprzedniej wartości i group.
        else:
        # Wariant alternatywny.
            self.bdot_selected -= group
            # Aktualizuje self.bdot_selected z użyciem poprzedniej wartości i group.
        self._invalidate_bdot()
        # Wywołuje self._invalidate_bdot z podanymi argumentami.
        self.schedule_render(0)
        # Zleca ponowne rysowanie mapy z opóźnieniem.

    # [NAUKA] Funkcja sync_quick_layers grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.quick_vars.items, preset_layers, state.set, self.bdot_kinds.keys, bool.
    def sync_quick_layers(self):
    # Definiuje funkcję sync_quick_layers. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        for title, state in self.quick_vars.items():
        # Pobiera kolejno elementy z self.quick_vars.items() i podstawia pod (title, state).
            names = preset_layers(self.bdot_kinds.keys(), title)
            # Zapisuje wynik w names. Wywołuje preset_layers z podanymi argumentami.
            state.set(bool(names and names.issubset(self.bdot_selected)))
            # Ustawia wartość lub stan wskazanego obiektu.

    # [NAUKA] Funkcja _legend_draw grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: c.delete, max, range, c.winfo_width, c.create_line.
    def _legend_draw(self):
    # Definiuje funkcję _legend_draw. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        c = self.legend_canvas
        # Zapisuje wynik w c.
        c.delete("all")
        # Wywołuje c.delete z podanymi argumentami.
        w = max(1, c.winfo_width())
        # Zapisuje wynik w w. Wybiera największą wartość.
        maxval = 100
        # Ustawia maxval na 100.
        for x in range(w):
        # Pobiera kolejno elementy z range(w) i podstawia pod x.
            t = x / max(1, w - 1)
            # Zapisuje wynik w t. Oblicza x / max(1, w - 1).
            color = iop_color(2*t-1) if self.active_metric == "iop_offroad" else interpolate_color(math.expm1(t * math.log1p(maxval)), maxval)
            # Zapisuje wynik w color. Wybiera pierwszą wartość, gdy zachodzi self.active_metric == 'iop_offroad', w przeciwnym razie drugą.
            c.create_line(x, 0, x, 15, fill="#%02x%02x%02x" % color)
            # Wywołuje c.create_line z podanymi argumentami.

    # [NAUKA] Funkcja _async grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, fn. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: threading.Thread(target=fn, args=args, daemon=True).start, threading.Thread.
    def _async(self, fn, *args):
    # Definiuje funkcję _async. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        threading.Thread(target=fn, args=args, daemon=True).start()
        # Uruchamia przygotowane zadanie.

    # [NAUKA] Funkcja _set_status grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, value. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.status_var.set.
    def _set_status(self, value):
    # Definiuje funkcję _set_status. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        self.status_var.set(value)
        # Ustawia wartość lub stan wskazanego obiektu.

    # [NAUKA] Funkcja change_background grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, _event. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.osm_var.set, self.osm_attribution.configure, self.backgrounds.values, self._on_osm_changed, self._set_status.
    def change_background(self, _event=None):
    # Definiuje funkcję change_background. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        self.osm_tiles = self.backgrounds[self.background_var.get()]
        # Zapisuje wynik w self.osm_tiles. Pobiera element lub fragment z self.backgrounds według indeksu lub klucza.
        self.osm_var.set(True)
        # Ustawia wartość lub stan wskazanego obiektu.
        self.osm_attribution.configure(text=self.osm_tiles.attribution)
        # Zmienia właściwości istniejącego elementu.
        self.preview_source = None
        # Ustawia self.preview_source na brak wartości (None).
        self.preview_small = None
        # Ustawia self.preview_small na brak wartości (None).
        self.preview_epoch += 1
        # Aktualizuje self.preview_epoch z użyciem poprzedniej wartości i 1.
        for provider in self.backgrounds.values():
        # Pobiera kolejno elementy z self.backgrounds.values() i podstawia pod provider.
            provider.cancel_obsolete()
            # Wywołuje provider.cancel_obsolete z podanymi argumentami.
        self._on_osm_changed()
        # Wywołuje self._on_osm_changed z podanymi argumentami.
        self._set_status("Podkład: " + self.background_var.get() + " • pobieranie widocznych kafelków…")
        # Wywołuje self._set_status z podanymi argumentami.

    # [NAUKA] Funkcja _on_osm_changed grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.osm_var.get, self.schedule_render, self.osm_attribution.place, self.osm_attribution.place_forget.
    def _on_osm_changed(self):
    # Definiuje funkcję _on_osm_changed. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        if self.osm_var.get():
        # Wykonuje blok, gdy self.osm_var.get().
            self.osm_attribution.place(relx=1.0, rely=1.0, x=-8, y=-8, anchor="se")
            # Ustawia pozycję elementu w obrębie rodzica.
        else:
        # Wariant alternatywny.
            self.osm_attribution.place_forget()
            # Wywołuje self.osm_attribution.place_forget z podanymi argumentami.
        self.schedule_render(0)
        # Zleca ponowne rysowanie mapy z opóźnieniem.

    # [NAUKA] Funkcja _on_opacity_changed grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, _value. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.osm_var.get, self.schedule_render.
    def _on_opacity_changed(self, _value=None):
    # Definiuje funkcję _on_opacity_changed. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        if self.current_ds and self.osm_var.get():
        # Wykonuje blok, gdy self.current_ds and self.osm_var.get().
            self.schedule_render(130)
            # Zleca ponowne rysowanie mapy z opóźnieniem.

    # [NAUKA] Funkcja _close grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.backgrounds.values, self.root.destroy, provider.shutdown.
    def _close(self):
    # Definiuje funkcję _close. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        for provider in self.backgrounds.values():
        # Pobiera kolejno elementy z self.backgrounds.values() i podstawia pod provider.
            provider.shutdown()
            # Wywołuje provider.shutdown z podanymi argumentami.
        self.root.destroy()
        # Usuwa element razem z jego dziećmi.

    # [NAUKA] Funkcja _on_bdot_changed grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.schedule_render, self.bdot_var.get, self.bdot_label.config, self._invalidate_bdot.
    def _on_bdot_changed(self):
    # Definiuje funkcję _on_bdot_changed. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        if not self.bdot_var.get():
        # Wchodzi do bloku, jeśli self.bdot_var.get() jest fałszywe lub puste.
            self.bdot_features = ()
            # Tworzy krotkę dla self.bdot_features.
            self.bdot_label.config(text="Warstwy BDOT są ukryte.")
            # Wywołuje self.bdot_label.config z podanymi argumentami.
        else:
        # Wariant alternatywny.
            self._invalidate_bdot()
            # Wywołuje self._invalidate_bdot z podanymi argumentami.
        self.schedule_render(0)
        # Zleca ponowne rysowanie mapy z opóźnieniem.

    # [NAUKA] Funkcja _invalidate_bdot grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self._schedule_bdot.
    def _invalidate_bdot(self):
    # Definiuje funkcję _invalidate_bdot. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        self.bdot_bounds = None
        # Ustawia self.bdot_bounds na brak wartości (None).
        self.bdot_features = ()
        # Tworzy krotkę dla self.bdot_features.
        self.bdot_version += 1
        # Aktualizuje self.bdot_version z użyciem poprzedniej wartości i 1.
        self._schedule_bdot(100)
        # Wywołuje self._schedule_bdot z podanymi argumentami.

    # [NAUKA] Funkcja _schedule_bdot grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, delay. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.root.after, self.root.after_cancel.
    def _schedule_bdot(self, delay=240):
    # Definiuje funkcję _schedule_bdot. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        if self.bdot_after is not None:
        # Wykonuje blok, gdy self.bdot_after is not None.
            self.root.after_cancel(self.bdot_after)
            # Anuluje wcześniej zaplanowane wywołanie.
        self.bdot_after = self.root.after(delay, self._request_bdot)
        # Zapisuje wynik w self.bdot_after. Planuje wywołanie w pętli Tk po podanym czasie w milisekundach.

    # [NAUKA] Funkcja _request_bdot grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: viewport_bounds, tuple, self.bdot_label.config, self._async, self._canvas_size.
    def _request_bdot(self):
    # Definiuje funkcję _request_bdot. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        self.bdot_after = None
        # Ustawia self.bdot_after na brak wartości (None).
        if not self.connected or not self.current_ds or not self.bdot_var.get():
        # Wykonuje blok, gdy not self.connected or not self.current_ds or (not self.bdot_var.get()).
            return
            # Kończy funkcję bez wartości wyniku (None).
        if self.zoom_goal is not None or self.drag_start is not None:
        # Wykonuje blok, gdy self.zoom_goal is not None or self.drag_start is not None.
            return
            # Kończy funkcję bez wartości wyniku (None).
        if not self.bdot_selected:
        # Wchodzi do bloku, jeśli self.bdot_selected jest fałszywe lub puste.
            self.bdot_label.config(text="Wybierz klasy BDOT w panelu warstw.")
            # Wywołuje self.bdot_label.config z podanymi argumentami.
            return
            # Kończy funkcję bez wartości wyniku (None).
        if self.scale < MIN_DETAIL_SCALE:
        # Wykonuje blok, gdy self.scale < MIN_DETAIL_SCALE.
            self.bdot_features = ()
            # Tworzy krotkę dla self.bdot_features.
            self.bdot_bounds = None
            # Ustawia self.bdot_bounds na brak wartości (None).
            self.bdot_label.config(text="Zbliż mapę, aby wyświetlić szczegółowe obiekty BDOT.")
            # Wywołuje self.bdot_label.config z podanymi argumentami.
            return
            # Kończy funkcję bez wartości wyniku (None).
        bbox = viewport_bounds(self.center, self.scale, self._canvas_size())
        # Zapisuje wynik w bbox. Wywołuje viewport_bounds z podanymi argumentami.
        selected = tuple(sorted(self.bdot_selected))
        # Zapisuje wynik w selected. Wywołuje tuple z podanymi argumentami.
        if self.bdot_cache_selection == selected and bounds_contains(self.bdot_bounds, bbox):
        # Wykonuje blok, gdy self.bdot_cache_selection == selected and bounds_contains(self.bdot_bounds, bbox).
            return
            # Kończy funkcję bez wartości wyniku (None).
        self.bdot_version += 1
        # Aktualizuje self.bdot_version z użyciem poprzedniej wartości i 1.
        if self.bdot_busy:
        # Wykonuje blok, gdy self.bdot_busy.
            return
            # Kończy funkcję bez wartości wyniku (None).
        version = self.bdot_version
        # Zapisuje wynik w version.
        padded = viewport_bounds(self.center, self.scale, self._canvas_size(), padding=1.5)
        # Zapisuje wynik w padded. Wywołuje viewport_bounds z podanymi argumentami.
        self.bdot_busy = True
        # Ustawia self.bdot_busy na wartość logiczną True.
        self.bdot_label.config(text=f"Pobieranie {len(selected)} klas BDOT z bieżącego widoku…")
        # Wywołuje self.bdot_label.config z podanymi argumentami.
        self._async(self._bdot_worker, version, selected, padded, self.scale)
        # Wywołuje self._async z podanymi argumentami.

    # [NAUKA] Wykonuje etap pracy poza głównym przepływem GUI; wynik jest przekazywany przez mechanizm komunikacji użyty poniżej.
    # Wejście: self, version, selected, bounds, scale. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: load_features, self.messages.put, str.
    def _bdot_worker(self, version, selected, bounds, scale):
    # Wykonuje etap pracy poza głównym przepływem GUI; wynik jest przekazywany przez mechanizm komunikacji użyty poniżej.
        try:
        # Rozpoczyna operacje, których błędy przechwyci except.
            features, limited = load_features(self.cfg, selected, bounds, scale, self.bdot_kinds)
            # Zapisuje wynik w (features, limited). Wywołuje load_features z podanymi argumentami.
            self.messages.put(("bdot_data", version, selected, bounds, features, limited, None))
            # Dodaje wiadomość do kolejki do późniejszego odebrania.
        except Exception as exc:
        # Obsługuje wyjątek Exception.
            self.messages.put(("bdot_data", version, selected, bounds, (), 0, str(exc)))
            # Dodaje wiadomość do kolejki do późniejszego odebrania.

    # [NAUKA] Funkcja open_bdot_layers grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: tk.Toplevel, win.title, win.geometry, win.configure, tk.Frame.
    def open_bdot_layers(self):
    # Definiuje funkcję open_bdot_layers. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        if not self.connected:
        # Wchodzi do bloku, jeśli self.connected jest fałszywe lub puste.
            messagebox.showinfo("BDOT10K", "Najpierw połącz się z bazą env-test.")
            # Wywołuje messagebox.showinfo z podanymi argumentami.
            return
            # Kończy funkcję bez wartości wyniku (None).
        if self.bdot_layers_window and self.bdot_layers_window.winfo_exists():
        # Wykonuje blok, gdy self.bdot_layers_window and self.bdot_layers_window.winfo_exists().
            self.bdot_layers_window.lift()
            # Wywołuje self.bdot_layers_window.lift z podanymi argumentami.
            return
            # Kończy funkcję bez wartości wyniku (None).
        win = tk.Toplevel(self.root)
        # Zapisuje wynik w win. Wywołuje tk.Toplevel z podanymi argumentami.
        self.bdot_layers_window = win
        # Zapisuje wynik w self.bdot_layers_window.
        win.title("Warstwy BDOT10K — 64 klasy obiektowe")
        # Wywołuje win.title z podanymi argumentami.
        win.geometry("550x650")
        # Wywołuje win.geometry z podanymi argumentami.
        win.configure(bg=PANEL)
        # Zmienia właściwości istniejącego elementu.
        bar = tk.Frame(win, bg=PANEL, padx=12, pady=12)
        # Zapisuje wynik w bar. Grupuje elementy interfejsu w jednym kontenerze.
        bar.pack(fill="x")
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        self._label(bar, "WYBIERZ KLASY BDOT10K", 13, bold=True).pack(anchor="w")
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        self._label(bar, "Budynki, drogi, woda oraz pozostałe poligony, linie i punkty.", 9, MUTED).pack(anchor="w", pady=5)
        # Wywołuje self._label(bar, 'Budynki, drogi, woda oraz pozostałe poligony, linie i punkty.', 9, MUTED).pac z podanymi argumentami.
        search = tk.StringVar()
        # Zapisuje wynik w search. Tworzy zmienną tekstową synchronizowaną z kontrolką Tk.
        entry = tk.Entry(bar, textvariable=search, bg="#0c1b28", fg=TXT, insertbackground=TXT)
        # Zapisuje wynik w entry. Tworzy jednoliniowe pole do wpisywania tekstu.
        entry.pack(fill="x", ipady=6, pady=8)
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        toolbar = tk.Frame(bar, bg=PANEL)
        # Zapisuje wynik w toolbar. Grupuje elementy interfejsu w jednym kontenerze.
        toolbar.pack(fill="x")
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        window_vars = {k: tk.BooleanVar(value=k in self.bdot_selected) for k in self.bdot_kinds}
        # Zapisuje wynik w window_vars. Przetwarza elementy w pętli zapisanej wewnątrz wyrażenia. Warunek if ogranicza wybór, jeśli występuje.

        scroller = tk.Frame(win, bg=PANEL)
        # Zapisuje wynik w scroller. Grupuje elementy interfejsu w jednym kontenerze.
        scroller.pack(fill="both", expand=True, padx=10)
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        scroll = tk.Canvas(scroller, bg=PANEL, highlightthickness=0)
        # Zapisuje wynik w scroll. Wywołuje tk.Canvas z podanymi argumentami.
        sb = ttk.Scrollbar(scroller, orient="vertical", command=scroll.yview)
        # Zapisuje wynik w sb. Wywołuje ttk.Scrollbar z podanymi argumentami.
        inner = tk.Frame(scroll, bg=PANEL)
        # Zapisuje wynik w inner. Grupuje elementy interfejsu w jednym kontenerze.
        inner.bind("<Configure>", lambda e: scroll.configure(scrollregion=scroll.bbox("all")))
        # Łączy zdarzenie z funkcją obsługi. Tk poda jej obiekt zdarzenia.
        scroll.create_window((0, 0), window=inner, anchor="nw", tags="inner")
        # Wywołuje scroll.create_window z podanymi argumentami.
        scroll.bind("<Configure>", lambda e: scroll.itemconfigure("inner", width=e.width))
        # Łączy zdarzenie z funkcją obsługi. Tk poda jej obiekt zdarzenia.
        scroll.configure(yscrollcommand=sb.set)
        # Zmienia właściwości istniejącego elementu.
        scroll.pack(side="left", fill="both", expand=True)
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        sb.pack(side="right", fill="y")
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.

        # [NAUKA] Funkcja repaint grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Ważne wywołania w tym bloku: inner.winfo_children, search.get().strip().lower, self.bdot_kinds.items, child.destroy, code_label.
        def repaint(*_):
        # Definiuje funkcję repaint. Ciało wykona się przy wywołaniu.
            for child in inner.winfo_children():
            # Pobiera kolejno elementy z inner.winfo_children() i podstawia pod child.
                child.destroy()
                # Usuwa element razem z jego dziećmi.
            term = search.get().strip().lower()
            # Zapisuje wynik w term. Zamienia litery na małe.
            for layer, kind in self.bdot_kinds.items():
            # Pobiera kolejno elementy z self.bdot_kinds.items() i podstawia pod (layer, kind).
                label = code_label(layer, not self.simple_mode)
                # Zapisuje wynik w label. Wywołuje code_label z podanymi argumentami.
                text = f"{label}  •  {group_of(layer)}"
                # Zapisuje wynik w text. Wstawia aktualne wartości do tekstu w miejscach oznaczonych klamrami.
                if term and term not in text.lower():
                # Wykonuje blok, gdy term and term not in text.lower().
                    continue
                    # Pomija resztę tej iteracji i przechodzi do następnej.
                tk.Checkbutton(inner, text=text, variable=window_vars[layer],
                # Wywołuje tk.Checkbutton(inner, text=text, variable=window_vars[layer], anchor='w', bg=PANEL, fg=TXT, sel z podanymi argumentami.
                               anchor="w", bg=PANEL, fg=TXT,
                               # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. anchor.
                               selectcolor="#253647", activebackground=PANEL,
                               # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. selectcolor.
                               activeforeground=TXT, font=("Segoe UI", 10)).pack(fill="x", pady=2)
                               # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. activeforeground.
        search.trace_add("write", repaint)
        # Wywołuje search.trace_add z podanymi argumentami.

        # [NAUKA] Funkcja set_all grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Wejście: value.
        # Ważne wywołania w tym bloku: window_vars.values, v.set.
        def set_all(value):
        # Definiuje funkcję set_all. Ciało wykona się przy wywołaniu.
            for v in window_vars.values():
            # Pobiera kolejno elementy z window_vars.values() i podstawia pod v.
                v.set(value)
                # Ustawia wartość lub stan wskazanego obiektu.

        tk.Button(toolbar, text="Wybierz wszystkie 64", command=lambda: set_all(True),
        # Wywołuje tk.Button(toolbar, text='Wybierz wszystkie 64', command=lambda: set_all(True), bg='#355368', fg z podanymi argumentami.
                  bg="#355368", fg=TXT, relief="flat").pack(side="left", padx=3)
                  # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. bg.
        tk.Button(toolbar, text="Odznacz", command=lambda: set_all(False),
        # Wywołuje tk.Button(toolbar, text='Odznacz', command=lambda: set_all(False), bg='#355368', fg=TXT, relief z podanymi argumentami.
                  bg="#355368", fg=TXT, relief="flat").pack(side="left", padx=3)
                  # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. bg.
        tk.Button(toolbar, text="Budynki + drogi", command=lambda: [v.set(k in ("ot_bubd_a", "ot_skdr_l")) for k, v in window_vars.items()],
        # Wywołuje tk.Button(toolbar, text='Budynki + drogi', command=lambda: [v.set(k in ('ot_bubd_a', 'ot_skdr_l z podanymi argumentami.
                  bg="#355368", fg=TXT, relief="flat").pack(side="left", padx=3)
                  # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. bg.
        repaint()
        # Wywołuje repaint z podanymi argumentami.

        # [NAUKA] Zapisuje wagi i wyniki IOP v1 dla trzech siatek. Zatwierdza transakcję dopiero po kontrolach wyników.
        # Ważne wywołania w tym bloku: self.sync_quick_layers, win.destroy, self._invalidate_bdot, self.schedule_render, window_vars.items.
        def apply():
        # Zapisuje wagi i wyniki IOP v1 dla trzech siatek. Zatwierdza transakcję dopiero po kontrolach wyników.
            self.bdot_selected = {k for k, v in window_vars.items() if v.get()}
            # Zapisuje wynik w self.bdot_selected. Przetwarza elementy w pętli zapisanej wewnątrz wyrażenia. Warunek if ogranicza wybór, jeśli występuje.
            self.sync_quick_layers()
            # Wywołuje self.sync_quick_layers z podanymi argumentami.
            win.destroy()
            # Usuwa element razem z jego dziećmi.
            self._invalidate_bdot()
            # Wywołuje self._invalidate_bdot z podanymi argumentami.
            self.schedule_render(0)
            # Zleca ponowne rysowanie mapy z opóźnieniem.
        tk.Button(win, text="✓  ZASTOSUJ WARSTWY", command=apply, bg=GREEN,
        # Wywołuje tk.Button(win, text='✓  ZASTOSUJ WARSTWY', command=apply, bg=GREEN, fg='#062016', relief='flat' z podanymi argumentami.
                  fg="#062016", relief="flat", font=("Segoe UI", 11, "bold"),
                  # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. fg.
                  pady=11).pack(fill="x", padx=12, pady=11)
                  # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. pady.

    # [NAUKA] Funkcja on_bdot_inspect grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, event. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self._canvas_size, min, self._set_status, self._async, max.
    def on_bdot_inspect(self, event):
    # Definiuje funkcję on_bdot_inspect. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        if not self.connected or not self.bdot_selected:
        # Wykonuje blok, gdy not self.connected or not self.bdot_selected.
            return "break"
            # Kończy funkcję i zwraca 'break'.
        w, h = self._canvas_size()
        # Pobiera szerokość i wysokość płótna w pikselach.
        x = self.center[0] + (event.x - w/2) / self.scale
        # Zapisuje wynik w x. Oblicza self.center[0] + (event.x - w / 2) / self.scale.
        y = self.center[1] - (event.y - h/2) / self.scale
        # Zapisuje wynik w y. Oblicza self.center[1] - (event.y - h / 2) / self.scale.
        # Klikniecie ma mala tolerancje przestrzenna (4 piksele).
        radius = min(250.0, max(1.0, 4.0/self.scale))
        # Zapisuje wynik w radius. Wybiera najmniejszą wartość.
        self._set_status("Wyszukiwanie oryginalnych atrybutów BDOT w punkcie…")
        # Wywołuje self._set_status z podanymi argumentami.
        self._async(self._inspect_worker, x, y, radius, tuple(self.bdot_selected))
        # Wywołuje self._async z podanymi argumentami.
        return "break"
        # Kończy funkcję i zwraca 'break'.

    # [NAUKA] Wykonuje etap pracy poza głównym przepływem GUI; wynik jest przekazywany przez mechanizm komunikacji użyty poniżej.
    # Wejście: self, x, y, radius, selected. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: get_objects_at, self.messages.put, str.
    def _inspect_worker(self, x, y, radius, selected):
    # Wykonuje etap pracy poza głównym przepływem GUI; wynik jest przekazywany przez mechanizm komunikacji użyty poniżej.
        try:
        # Rozpoczyna operacje, których błędy przechwyci except.
            rows = get_objects_at(self.cfg, selected, self.bdot_kinds, x, y, radius)
            # Zapisuje wynik w rows. Wywołuje get_objects_at z podanymi argumentami.
            self.messages.put(("inspect", rows, None))
            # Dodaje wiadomość do kolejki do późniejszego odebrania.
        except Exception as exc:
        # Obsługuje wyjątek Exception.
            self.messages.put(("inspect", None, str(exc)))
            # Dodaje wiadomość do kolejki do późniejszego odebrania.

    # [NAUKA] Funkcja _show_inspect grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, rows. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: tk.Toplevel, win.title, win.geometry, win.configure, tk.Frame.
    def _show_inspect(self, rows):
    # Definiuje funkcję _show_inspect. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        win = tk.Toplevel(self.root)
        # Zapisuje wynik w win. Wywołuje tk.Toplevel z podanymi argumentami.
        win.title("BDOT10K — atrybuty oryginalnych obiektów")
        # Wywołuje win.title z podanymi argumentami.
        win.geometry("950x590")
        # Wywołuje win.geometry z podanymi argumentami.
        win.configure(bg=PANEL)
        # Zmienia właściwości istniejącego elementu.
        if not rows:
        # Wchodzi do bloku, jeśli rows jest fałszywe lub puste.
            self._label(win, "Brak obiektów w pobliżu kliknięcia (spośród wybranych klas).",
            # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
                        12, TXT).pack(padx=20, pady=20)
                        # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. 12, TXT).pack(padx.
            return
            # Kończy funkcję bez wartości wyniku (None).
        self._label(win, f"Znalezione obiekty: {len(rows)}  •  komplet pól źródłowych BDOT10K",
        # Wywołuje self._label(win, f'Znalezione obiekty: {len(rows)}  •  komplet pól źródłowych BDOT10K', 11, TXT z podanymi argumentami.
                    11, TXT, bold=True).pack(anchor="w", padx=12, pady=10)
                    # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. 11, TXT, bold.
        frame = tk.Frame(win, bg=PANEL)
        # Zapisuje wynik w frame. Grupuje elementy interfejsu w jednym kontenerze.
        frame.pack(fill="both", expand=True, padx=12, pady=10)
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        tree = ttk.Treeview(frame, columns=("layer", "field", "value"), show="headings")
        # Zapisuje wynik w tree. Wywołuje ttk.Treeview z podanymi argumentami.
        for key, heading, width in (("layer", "Klasa BDOT", 160), ("field", "Atrybut", 230), ("value", "Wartość", 510)):
        # Pobiera kolejno elementy z (('layer', 'Klasa BDOT', 160), ('field', 'Atrybut', 230), ('value', 'Wartość', 510)) i podstawia pod (key, heading, width).
            tree.heading(key, text=heading)
            # Wywołuje tree.heading z podanymi argumentami.
            tree.column(key, width=width)
            # Wywołuje tree.column z podanymi argumentami.
        sb = ttk.Scrollbar(frame, command=tree.yview)
        # Zapisuje wynik w sb. Wywołuje ttk.Scrollbar z podanymi argumentami.
        tree.configure(yscrollcommand=sb.set)
        # Zmienia właściwości istniejącego elementu.
        tree.pack(side="left", fill="both", expand=True)
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        sb.pack(side="right", fill="y")
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        for no, (layer, attributes) in enumerate(rows, 1):
        # Pobiera kolejno elementy z enumerate(rows, 1) i podstawia pod (no, (layer, attributes)).
            for key, value in attributes.items():
            # Pobiera kolejno elementy z attributes.items() i podstawia pod (key, value).
                tree.insert("", "end", values=(code_label(layer, not self.simple_mode)
                # Wywołuje tree.insert z podanymi argumentami.
                       if key == next(iter(attributes)) else "",
                       # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. if key .
                       attribute_label(key, not self.simple_mode), str(value)[:300]))
                       # Kolejna część danych lub definicji używanej w _show_inspect.


    # [NAUKA] Otwiera połączenie z PostgreSQL według ustawień przekazanych w kodzie lub środowisku.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.datasets.clear, set, self.btn_connect.config, self._set_status, self._async.
    def connect(self):
    # Otwiera połączenie z PostgreSQL według ustawień przekazanych w kodzie lub środowisku.
        cfg = {k: v.get().strip() for k, v in self.vars.items()}
        # Zapisuje wynik w cfg. Przetwarza elementy w pętli zapisanej wewnątrz wyrażenia. Warunek if ogranicza wybór, jeśli występuje.
        try:
        # Rozpoczyna operacje, których błędy przechwyci except.
            port = int(cfg["port"])
            # Zapisuje wynik w port. Zamienia wartość na liczbę całkowitą.
            if not (1 <= port <= 65535):
            # Wchodzi do bloku, jeśli 1 <= port <= 65535 jest fałszywe lub puste.
                raise ValueError
                # Zgłasza wyjątek i przerywa normalny przebieg.
            cfg["port"] = port
            # Zapisuje wynik w cfg['port'].
        except ValueError:
        # Obsługuje wyjątek ValueError.
            messagebox.showerror("Nieprawidłowy port", "Podaj numer portu, np. 5444.")
            # Wywołuje messagebox.showerror z podanymi argumentami.
            return
            # Kończy funkcję bez wartości wyniku (None).
        self.connected = False
        # Ustawia self.connected na wartość logiczną False.
        self.cfg = cfg
        # Zapisuje wynik w self.cfg.
        self.load_version += 1
        # Aktualizuje self.load_version z użyciem poprzedniej wartości i 1.
        self.render_version += 1
        # Aktualizuje self.render_version z użyciem poprzedniej wartości i 1.
        self.datasets.clear()
        # Usuwa zawartość kolekcji.
        self.current_ds = None
        # Ustawia self.current_ds na brak wartości (None).
        self.fit_done = False
        # Ustawia self.fit_done na wartość logiczną False.
        self.bdot_features = ()
        # Tworzy krotkę dla self.bdot_features.
        self.bdot_bounds = None
        # Ustawia self.bdot_bounds na brak wartości (None).
        self.bdot_selected = set()
        # Zapisuje wynik w self.bdot_selected. Ustawia wartość lub stan wskazanego obiektu.
        self.bdot_version += 1
        # Aktualizuje self.bdot_version z użyciem poprzedniej wartości i 1.
        self.btn_connect.config(state="disabled", text="ŁĄCZENIE…")
        # Wywołuje self.btn_connect.config z podanymi argumentami.
        self._set_status("Łączenie z PostGIS i odczyt 64 atrybutów…")
        # Wywołuje self._set_status z podanymi argumentami.
        self._async(self._connect_worker, cfg)
        # Wywołuje self._async z podanymi argumentami.

    # [NAUKA] Wykonuje etap pracy poza głównym przepływem GUI; wynik jest przekazywany przez mechanizm komunikacji użyty poniżej.
    # Wejście: self, cfg. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.messages.put, closing, list_layers, open_db, conn.cursor.
    def _connect_worker(self, cfg):
    # Wykonuje etap pracy poza głównym przepływem GUI; wynik jest przekazywany przez mechanizm komunikacji użyty poniżej.
        try:
        # Rozpoczyna operacje, których błędy przechwyci except.
            with closing(open_db(cfg)) as conn:
            # Otwiera kontekst i zapewnia jego zakończenie także przy błędzie.
                # [NAUKA] Kursor wysyła SQL i odbiera wynik; blok with zamyka kursor po zakończeniu.
                with conn.cursor() as cur:
                # Otwiera kontekst i zapewnia jego zakończenie także przy błędzie.
                    cur.execute("""SELECT column_name FROM information_schema.columns
                        WHERE table_schema = 'grid' AND table_name = 'iop_v2_r7'
                        AND (column_name LIKE 'area_%' OR column_name LIKE 'length_%'
                             OR column_name LIKE 'count_%' OR column_name LIKE 'fraction_%'
                             OR column_name IN ('iop_offroad','road_km_km2','barrier_km_km2','unknown_fraction'))
                             AND column_name <> 'area_m2' ORDER BY column_name""")
                    # Wiersz 1 bloku — Wysyła przygotowane polecenie SQL do PostgreSQL.
                    # Wiersz 2 bloku — Ogranicza zbiór wierszy do spełniających warunek.
                    # Wiersz 3 bloku — Dalsza część wyrażenia lub tekstu w _connect_worker.
                    # Wiersz 4 bloku — Dalsza część wyrażenia lub tekstu w _connect_worker.
                    # Wiersz 5 bloku — Dalsza część wyrażenia lub tekstu w _connect_worker.
                    # Wiersz 6 bloku — Dalsza część wyrażenia lub tekstu w _connect_worker.
                    cols = [row[0] for row in cur.fetchall()]
                    # Zapisuje wynik w cols. Przetwarza elementy w pętli zapisanej wewnątrz wyrażenia. Warunek if ogranicza wybór, jeśli występuje.
                    if not cols:
                    # Wchodzi do bloku, jeśli cols jest fałszywe lub puste.
                        raise RuntimeError("Nie znaleziono grid.iop_v2_r7. Sprawdź bazę i port (env-test: 5444).")
                        # Zgłasza wyjątek i przerywa normalny przebieg.
                    for table in TABLES.values():
                    # Pobiera kolejno elementy z TABLES.values() i podstawia pod table.
                        cur.execute(sql.SQL("SELECT ST_SRID(geom) FROM grid.{} LIMIT 1").format(sql.Identifier(table)))
                        # Wysyła przygotowane polecenie SQL do PostgreSQL.
                        row = cur.fetchone()
                        # Zapisuje wynik w row. Pobiera następny wiersz wyniku albo None.
                        if row is None or row[0] != 3857:
                        # Wykonuje blok, gdy row is None or row[0] != 3857.
                            raise RuntimeError(f"grid.{table}: oczekiwano EPSG:3857.")
                            # Zgłasza wyjątek i przerywa normalny przebieg.
            try:
            # Rozpoczyna operacje, których błędy przechwyci except.
                layer_list = list_layers(cfg)
                # Zapisuje wynik w layer_list. Wywołuje list_layers z podanymi argumentami.
            except Exception:
            # Obsługuje wyjątek Exception.
                layer_list = []
                # Tworzy listę dla layer_list.
            self.messages.put(("connected", cfg, cols, layer_list))
            # Dodaje wiadomość do kolejki do późniejszego odebrania.
        except Exception as exc:
        # Obsługuje wyjątek Exception.
            self.messages.put(("connection_error", str(exc)))
            # Dodaje wiadomość do kolejki do późniejszego odebrania.

    # [NAUKA] Odbiera komunikaty wątku roboczego i aktualizuje widok aplikacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.root.after, range, self.osm_var.get, self.schedule_render, self.messages.get_nowait.
    def _poll(self):
    # Odbiera komunikaty wątku roboczego i aktualizuje widok aplikacji.
        try:
        # Rozpoczyna operacje, których błędy przechwyci except.
            for _ in range(12):
            # Pobiera kolejno elementy z range(12) i podstawia pod _.
                msg = self.messages.get_nowait()
                # Zapisuje wynik w msg. Odbiera wiadomość bez czekania. Pusta kolejka zgłasza Empty.
                kind = msg[0]
                # Zapisuje wynik w kind. Pobiera element lub fragment z msg według indeksu lub klucza.
                if kind == "connected":
                # Wykonuje blok, gdy kind == 'connected'.
                    _, cfg, cols, layers = msg
                    # Zapisuje wynik w (_, cfg, cols, layers).
                    if cfg != self.cfg:
                    # Wykonuje blok, gdy cfg != self.cfg.
                        continue
                        # Pomija resztę tej iteracji i przechodzi do następnej.
                    self.bdot_kinds = dict(layers)
                    # Zapisuje wynik w self.bdot_kinds. Wywołuje dict z podanymi argumentami.
                    self.bdot_selected = {k for k in ("ot_bubd_a", "ot_skdr_l", "ot_swrm_l") if k in self.bdot_kinds}
                    # Zapisuje wynik w self.bdot_selected. Przetwarza elementy w pętli zapisanej wewnątrz wyrażenia. Warunek if ogranicza wybór, jeśli występuje.
                    self.bdot_label.config(text=f"Dostępne klasy BDOT: {len(self.bdot_kinds)}. Zbliż mapę, aby je zobaczyć.")
                    # Wywołuje self.bdot_label.config z podanymi argumentami.
                    self.connected = True
                    # Ustawia self.connected na wartość logiczną True.
                    self.available_metrics = cols
                    # Zapisuje wynik w self.available_metrics.
                    self.metric_labels = {metric_label(n, not self.simple_mode): n for n in (SIMPLE_METRICS if self.simple_mode else cols) if n in cols}
                    # Zapisuje wynik w self.metric_labels. Przetwarza elementy w pętli zapisanej wewnątrz wyrażenia. Warunek if ogranicza wybór, jeśli występuje.
                    self.sync_quick_layers()
                    # Wywołuje self.sync_quick_layers z podanymi argumentami.
                    self.metric_box["values"] = list(self.metric_labels)
                    # Zapisuje wynik w self.metric_box['values']. Wywołuje list z podanymi argumentami.
                    default = "iop_offroad" if "iop_offroad" in cols else cols[0]
                    # Zapisuje wynik w default. Wybiera pierwszą wartość, gdy zachodzi 'iop_offroad' in cols, w przeciwnym razie drugą.
                    self.active_metric = default
                    # Zapisuje wynik w self.active_metric.
                    self.metric_var.set(metric_label(default, not self.simple_mode))
                    # Ustawia wartość lub stan wskazanego obiektu.
                    self.btn_connect.config(state="normal", text="✓  POŁĄCZONO  /  ODŚWIEŻ")
                    # Wywołuje self.btn_connect.config z podanymi argumentami.
                    self._set_status(f"Połączono • {len(cols)} atrybuty BDOT10K • EPSG:3857")
                    # Wywołuje self._set_status z podanymi argumentami.
                    self.change_dataset()
                    # Wywołuje self.change_dataset z podanymi argumentami.
                elif kind == "connection_error":
                # Wykonuje blok, gdy kind == 'connection_error'.
                    self.btn_connect.config(state="normal", text="▶  URUCHOM MAPĘ")
                    # Wywołuje self.btn_connect.config z podanymi argumentami.
                    self._set_status("Błąd połączenia. Sprawdź port i dane logowania.")
                    # Wywołuje self._set_status z podanymi argumentami.
                    messagebox.showerror("Połączenie z PostGIS", msg[1])
                    # Wywołuje messagebox.showerror z podanymi argumentami.
                elif kind == "dataset":
                # Wykonuje blok, gdy kind == 'dataset'.
                    _, version, table, metric, ds, values, error = msg
                    # Zapisuje wynik w (_, version, table, metric, ds, values, error).
                    if version != self.load_version:
                    # Wykonuje blok, gdy version != self.load_version.
                        continue
                        # Pomija resztę tej iteracji i przechodzi do następnej.
                    if error:
                    # Wykonuje blok, gdy error.
                        self._set_status("Błąd pobierania siatki.")
                        # Wywołuje self._set_status z podanymi argumentami.
                        messagebox.showerror("Dane H3", error)
                        # Wywołuje messagebox.showerror z podanymi argumentami.
                        continue
                        # Pomija resztę tej iteracji i przechodzi do następnej.
                    if ds is not None:
                    # Wykonuje blok, gdy ds is not None.
                        self.datasets[table] = ds
                        # Zapisuje wynik w self.datasets[table].
                    else:
                    # Wariant alternatywny.
                        ds = self.datasets[table]
                        # Zapisuje wynik w ds. Pobiera element lub fragment z self.datasets według indeksu lub klucza.
                        ds.metrics[metric] = values
                        # Zapisuje wynik w ds.metrics[metric].
                    self.current_ds = ds
                    # Zapisuje wynik w self.current_ds.
                    self.active_metric = metric
                    # Zapisuje wynik w self.active_metric.
                    self.selected_id = None
                    # Ustawia self.selected_id na brak wartości (None).
                    self.selected_label.config(text="WYBRANY HEKSAGON — kliknij komórkę na mapie")
                    # Wywołuje self.selected_label.config z podanymi argumentami.
                    self.details.delete(*self.details.get_children())
                    # Wywołuje self.details.delete z podanymi argumentami.
                    if not self.fit_done:
                    # Wchodzi do bloku, jeśli self.fit_done jest fałszywe lub puste.
                        self._fit_to(ds)
                        # Wywołuje self._fit_to z podanymi argumentami.
                        self.fit_done = True
                        # Ustawia self.fit_done na wartość logiczną True.
                    self._set_status(f"H3 {self.active_level} • {len(ds.features):,} heksagonów • {len(self.available_metrics)} atrybuty".replace(",", " "))
                    # Wywołuje self._set_status z podanymi argumentami.
                    self.schedule_render(0)
                    # Zleca ponowne rysowanie mapy z opóźnieniem.
                    self._schedule_bdot(150)
                    # Wywołuje self._schedule_bdot z podanymi argumentami.
                elif kind == "render":
                # Wykonuje blok, gdy kind == 'render'.
                    _, version, img, small, center, scale, size, visible, maxval = msg
                    # Zapisuje wynik w (_, version, img, small, center, scale, size, visible, maxval).
                    self.render_busy = False
                    # Ustawia self.render_busy na wartość logiczną False.
                    if version != self.render_version:
                    # Wykonuje blok, gdy version != self.render_version.
                        # Za każdym razem co najwyżej JEDEN worker; po zmianie widoku
                        # narysuj najnowsze żądanie, zamiast kolejkować stare bitmapy.
                        if self.zoom_goal is None and self.drag_start is None:
                        # Wykonuje blok, gdy self.zoom_goal is None and self.drag_start is None.
                            self.schedule_render(25)
                            # Zleca ponowne rysowanie mapy z opóźnieniem.
                        continue
                        # Pomija resztę tej iteracji i przechodzi do następnej.
                    self.preview_source = (img, center, scale)
                    # Tworzy krotkę dla self.preview_source.
                    self.preview_small = small
                    # Zapisuje wynik w self.preview_small.
                    self.preview_epoch += 1
                    # Aktualizuje self.preview_epoch z użyciem poprzedniej wartości i 1.
                    self._show_image(img)
                    # Wywołuje self._show_image z podanymi argumentami.
                    self._legend_draw()
                    # Wywołuje self._legend_draw z podanymi argumentami.
                    if self.active_metric == "iop_offroad" and self.show_h3.get():
                    # Wykonuje blok, gdy self.active_metric == 'iop_offroad' and self.show_h3.get().
                        self.map_key.place(relx=0, rely=1, x=12, y=-12, anchor="sw")
                        # Ustawia pozycję elementu w obrębie rodzica.
                    else:
                    # Wariant alternatywny.
                        self.map_key.place_forget()
                        # Wywołuje self.map_key.place_forget z podanymi argumentami.
                    self.legend_label.config(text="−1 ograniczenia  •  0 neutralny  •  +1 korzystne\nBiały: −0,05 do +0,05. To nie procent przejazdu." if self.active_metric == "iop_offroad" else f"0 → {fmt(maxval)} {metric_units(self.active_metric)} (maksimum)")
                    # Wywołuje self.legend_label.config z podanymi argumentami.
                    self._set_status(f"H3 {self.active_level} • widocznych heksagonów: {visible} / {len(self.current_ds.features)} • kółko = zoom, przeciąganie = panorama")
                    # Wywołuje self._set_status z podanymi argumentami.
                elif kind == "preview":
                # Wykonuje blok, gdy kind == 'preview'.
                    _, epoch, frame, view = msg
                    # Zapisuje wynik w (_, epoch, frame, view).
                    self.preview_busy = False
                    # Ustawia self.preview_busy na wartość logiczną False.
                    if epoch == self.preview_epoch and self.drag_start is None:
                    # Wykonuje blok, gdy epoch == self.preview_epoch and self.drag_start is None.
                        if frame is not None:
                        # Wykonuje blok, gdy frame is not None.
                            self._show_image(frame)
                            # Wywołuje self._show_image z podanymi argumentami.
                        if view != (self.center, self.scale, self._canvas_size()):
                        # Wykonuje blok, gdy view != (self.center, self.scale, self._canvas_size()).
                            self.preview()
                            # Wywołuje self.preview z podanymi argumentami.
                elif kind == "render_error":
                # Wykonuje blok, gdy kind == 'render_error'.
                    self.render_busy = False
                    # Ustawia self.render_busy na wartość logiczną False.
                    self._set_status("Błąd rysowania: " + str(msg[1])[:150])
                    # Wywołuje self._set_status z podanymi argumentami.
                elif kind == "selection":
                # Wykonuje blok, gdy kind == 'selection'.
                    _, version, h3_id, cols, row, error = msg
                    # Zapisuje wynik w (_, version, h3_id, cols, row, error).
                    if h3_id != self.selected_id or version != self.load_version:
                    # Wykonuje blok, gdy h3_id != self.selected_id or version != self.load_version.
                        continue
                        # Pomija resztę tej iteracji i przechodzi do następnej.
                    if error:
                    # Wykonuje blok, gdy error.
                        self._set_status("Błąd odczytu atrybutów: " + error)
                        # Wywołuje self._set_status z podanymi argumentami.
                    else:
                    # Wariant alternatywny.
                        self.details.delete(*self.details.get_children())
                        # Wywołuje self.details.delete z podanymi argumentami.
                        for col, val in zip(cols, row):
                        # Pobiera kolejno elementy z zip(cols, row) i podstawia pod (col, val).
                            if self.simple_mode and col not in SIMPLE_METRICS:
                            # Wykonuje blok, gdy self.simple_mode and col not in SIMPLE_METRICS.
                                continue
                                # Pomija resztę tej iteracji i przechodzi do następnej.
                            self.details.insert("", "end", values=(attribute_label(col, not self.simple_mode), display_value(col, val, fmt)))
                            # Wywołuje self.details.insert z podanymi argumentami.
                elif kind == "table_page":
                # Wykonuje blok, gdy kind == 'table_page'.
                    _, req, cols, rows, error = msg
                    # Zapisuje wynik w (_, req, cols, rows, error).
                    if req != self.table_req or not self.table_window or not self.table_window.winfo_exists():
                    # Wykonuje blok, gdy req != self.table_req or not self.table_window or (not self.table_window.winfo_exists()).
                        continue
                        # Pomija resztę tej iteracji i przechodzi do następnej.
                    if error:
                    # Wykonuje blok, gdy error.
                        messagebox.showerror("Tabela atrybutów", error)
                        # Wywołuje messagebox.showerror z podanymi argumentami.
                    else:
                    # Wariant alternatywny.
                        self._table_show(cols, rows)
                        # Wywołuje self._table_show z podanymi argumentami.
                elif kind == "export":
                # Wykonuje blok, gdy kind == 'export'.
                    _, path, total, error = msg
                    # Zapisuje wynik w (_, path, total, error).
                    if error:
                    # Wykonuje blok, gdy error.
                        messagebox.showerror("Eksport CSV", error)
                        # Wywołuje messagebox.showerror z podanymi argumentami.
                    else:
                    # Wariant alternatywny.
                        messagebox.showinfo("Eksport CSV", f"Zapisano {total} rekordów:\n{path}")
                        # Wywołuje messagebox.showinfo z podanymi argumentami.
                    self._set_status("Eksport zakończony." if not error else "Eksport nie powiódł się.")
                    # Wywołuje self._set_status z podanymi argumentami.
                elif kind == "bdot_data":
                # Wykonuje blok, gdy kind == 'bdot_data'.
                    _, version, selected, bounds, features, limited, error = msg
                    # Zapisuje wynik w (_, version, selected, bounds, features, limited, error).
                    self.bdot_busy = False
                    # Ustawia self.bdot_busy na wartość logiczną False.
                    if version != self.bdot_version:
                    # Wykonuje blok, gdy version != self.bdot_version.
                        self._schedule_bdot(80)
                        # Wywołuje self._schedule_bdot z podanymi argumentami.
                        continue
                        # Pomija resztę tej iteracji i przechodzi do następnej.
                    if error:
                    # Wykonuje blok, gdy error.
                        self.bdot_label.config(text="Błąd odczytu obiektów BDOT: " + str(error)[:90])
                        # Wywołuje self.bdot_label.config z podanymi argumentami.
                    else:
                    # Wariant alternatywny.
                        self.bdot_features = tuple(features)
                        # Zapisuje wynik w self.bdot_features. Wywołuje tuple z podanymi argumentami.
                        self.bdot_bounds = bounds
                        # Zapisuje wynik w self.bdot_bounds.
                        self.bdot_cache_selection = selected
                        # Zapisuje wynik w self.bdot_cache_selection.
                        self.bdot_limit_reached = limited
                        # Zapisuje wynik w self.bdot_limit_reached.
                        suffix = " (część obiektów — zbliż mapę)" if limited else ""
                        # Zapisuje wynik w suffix. Wybiera pierwszą wartość, gdy zachodzi limited, w przeciwnym razie drugą.
                        self.bdot_label.config(text=f"BDOT: {len(features)} obiektów • {len(selected)} klas{suffix}")
                        # Wywołuje self.bdot_label.config z podanymi argumentami.
                        if self.zoom_goal is None and self.drag_start is None:
                        # Wykonuje blok, gdy self.zoom_goal is None and self.drag_start is None.
                            self.schedule_render(0)
                            # Zleca ponowne rysowanie mapy z opóźnieniem.
                elif kind == "inspect":
                # Wykonuje blok, gdy kind == 'inspect'.
                    _, rows, error = msg
                    # Zapisuje wynik w (_, rows, error).
                    if error:
                    # Wykonuje blok, gdy error.
                        messagebox.showerror("Obiekty BDOT10K", error)
                        # Wywołuje messagebox.showerror z podanymi argumentami.
                    else:
                    # Wariant alternatywny.
                        self._show_inspect(rows)
                        # Wywołuje self._show_inspect z podanymi argumentami.
                        self._set_status(f"Obiekty BDOT znalezione w punkcie: {len(rows)}")
                        # Wywołuje self._set_status z podanymi argumentami.
                elif kind == "place_results":
                # Wykonuje blok, gdy kind == 'place_results'.
                    _, req, result, error = msg
                    # Zapisuje wynik w (_, req, result, error).
                    if req != self.place_req:
                    # Wykonuje blok, gdy req != self.place_req.
                        continue
                        # Pomija resztę tej iteracji i przechodzi do następnej.
                    self.search_btn.config(state="normal", text="⌕  Znajdź na mapie")
                    # Wywołuje self.search_btn.config z podanymi argumentami.
                    if error:
                    # Wykonuje blok, gdy error.
                        messagebox.showerror("Wyszukiwanie adresów", error)
                        # Wywołuje messagebox.showerror z podanymi argumentami.
                    elif not result:
                    # Wchodzi do bloku, jeśli result jest fałszywe lub puste.
                        messagebox.showinfo("Wyszukiwanie", "Brak wyników na obszarze powiatu. Spróbuj innej nazwy.")
                        # Wywołuje messagebox.showinfo z podanymi argumentami.
                    elif len(result) == 1:
                    # Wykonuje blok, gdy len(result) == 1.
                        self.goto_place(result[0])
                        # Wywołuje self.goto_place z podanymi argumentami.
                    else:
                    # Wariant alternatywny.
                        self.show_places(result)
                        # Wywołuje self.show_places z podanymi argumentami.
                elif kind == "comparison":
                # Wykonuje blok, gdy kind == 'comparison'.
                    _, level, ids, fields, rows, error = msg
                    # Zapisuje wynik w (_, level, ids, fields, rows, error).
                    if error:
                    # Wykonuje blok, gdy error.
                        messagebox.showerror("Porównanie", error)
                        # Wywołuje messagebox.showerror z podanymi argumentami.
                    elif level == self.active_level:
                    # Wykonuje blok, gdy level == self.active_level.
                        self.show_comparison(ids, fields, rows)
                        # Wywołuje self.show_comparison z podanymi argumentami.
                elif kind == "osm_tile":
                # Wykonuje blok, gdy kind == 'osm_tile'.
                    self.tile_dirty = True
                    # Ustawia self.tile_dirty na wartość logiczną True.
                elif kind == "file_export":
                # Wykonuje blok, gdy kind == 'file_export'.
                    _, kind_name, path, error = msg
                    # Zapisuje wynik w (_, kind_name, path, error).
                    if error:
                    # Wykonuje blok, gdy error.
                        messagebox.showerror(kind_name, error)
                        # Wywołuje messagebox.showerror z podanymi argumentami.
                        self._set_status("Eksport nie powiódł się.")
                        # Wywołuje self._set_status z podanymi argumentami.
                    else:
                    # Wariant alternatywny.
                        messagebox.showinfo(kind_name, f"Zapisano plik:\n{path}")
                        # Wywołuje messagebox.showinfo z podanymi argumentami.
                        self._set_status(f"Zapisano: {path}")
                        # Wywołuje self._set_status z podanymi argumentami.
        except queue.Empty:
        # Obsługuje wyjątek queue.Empty.
            pass
            # Nie wykonuje żadnej czynności.
        # Tile arrivals do not invalidate an in-flight view or postpone it indefinitely.
        if (self.tile_dirty and self.osm_var.get() and self.current_ds and
        # Wykonuje blok, gdy self.tile_dirty and self.osm_var.get() and self.current_ds and (self.zoom_goal is None) and (se.
                self.zoom_goal is None and self.drag_start is None and
                # Dalsza część wyrażenia lub tekstu w _poll.
                not self.render_busy and self.render_after_id is None):
                # Kolejna część danych lub definicji używanej w _poll.
            self.tile_dirty = False
            # Ustawia self.tile_dirty na wartość logiczną False.
            self.schedule_render(90)
            # Zleca ponowne rysowanie mapy z opóźnieniem.
        self.root.after(12, self._poll)
        # Planuje wywołanie w pętli Tk po podanym czasie w milisekundach.

    # [NAUKA] Funkcja change_dataset grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.compare_btn.config, self.level_var.get, self.metric_labels.get, self._set_status, self._async.
    def change_dataset(self):
    # Definiuje funkcję change_dataset. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        self.compare_mode = False
        # Ustawia self.compare_mode na wartość logiczną False.
        self.compare_ids = []
        # Tworzy listę dla self.compare_ids.
        self.compare_btn.config(text="⇄  PORÓWNAJ DWA HEKSAGONY")
        # Wywołuje self.compare_btn.config z podanymi argumentami.
        self.active_level = self.level_var.get()
        # Zapisuje wynik w self.active_level. Odczytuje wartość z obiektu. W słowniku drugi argument jest wartością zastępczą.
        if not self.connected:
        # Wchodzi do bloku, jeśli self.connected jest fałszywe lub puste.
            return
            # Kończy funkcję bez wartości wyniku (None).
        self.load_version += 1
        # Aktualizuje self.load_version z użyciem poprzedniej wartości i 1.
        version = self.load_version
        # Zapisuje wynik w version.
        metric = self.metric_labels.get(self.metric_var.get(), self.active_metric)
        # Zapisuje wynik w metric. Odczytuje wartość z obiektu. W słowniku drugi argument jest wartością zastępczą.
        table = TABLES[self.active_level]
        # Zapisuje wynik w table. Pobiera element lub fragment z TABLES według indeksu lub klucza.
        if table in self.datasets and metric in self.datasets[table].metrics:
        # Wykonuje blok, gdy table in self.datasets and metric in self.datasets[table].metrics.
            self.current_ds = self.datasets[table]
            # Zapisuje wynik w self.current_ds. Pobiera element lub fragment z self.datasets według indeksu lub klucza.
            self.active_metric = metric
            # Zapisuje wynik w self.active_metric.
            self.selected_id = None
            # Ustawia self.selected_id na brak wartości (None).
            self.details.delete(*self.details.get_children())
            # Wywołuje self.details.delete z podanymi argumentami.
            if not self.fit_done:
            # Wchodzi do bloku, jeśli self.fit_done jest fałszywe lub puste.
                self._fit_to(self.current_ds)
                # Wywołuje self._fit_to z podanymi argumentami.
                self.fit_done = True
                # Ustawia self.fit_done na wartość logiczną True.
            self.schedule_render(0)
            # Zleca ponowne rysowanie mapy z opóźnieniem.
            self._schedule_bdot(130)
            # Wywołuje self._schedule_bdot z podanymi argumentami.
            return
            # Kończy funkcję bez wartości wyniku (None).
        self._set_status(f"Wczytywanie grid.{table}…")
        # Wywołuje self._set_status z podanymi argumentami.
        self._async(self._dataset_worker, version, table, metric)
        # Wywołuje self._async z podanymi argumentami.

    # [NAUKA] Funkcja change_metric grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, _event. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.change_dataset.
    def change_metric(self, _event=None):
    # Definiuje funkcję change_metric. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        self.change_dataset()
        # Wywołuje self.change_dataset z podanymi argumentami.

    # [NAUKA] Wykonuje etap pracy poza głównym przepływem GUI; wynik jest przekazywany przez mechanizm komunikacji użyty poniżej.
    # Wejście: self, version, table, metric. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: load_values, self.messages.put, load_geometry, str.
    def _dataset_worker(self, version, table, metric):
    # Wykonuje etap pracy poza głównym przepływem GUI; wynik jest przekazywany przez mechanizm komunikacji użyty poniżej.
        try:
        # Rozpoczyna operacje, których błędy przechwyci except.
            if table in self.datasets:
            # Wykonuje blok, gdy table in self.datasets.
                values = load_values(self.cfg, table, metric)
                # Zapisuje wynik w values. Wywołuje load_values z podanymi argumentami.
                self.messages.put(("dataset", version, table, metric, None, values, None))
                # Dodaje wiadomość do kolejki do późniejszego odebrania.
            else:
            # Wariant alternatywny.
                ds = load_geometry(self.cfg, table, metric)
                # Zapisuje wynik w ds. Wczytuje geometrię komórek i dane wybranej miary.
                self.messages.put(("dataset", version, table, metric, ds, None, None))
                # Dodaje wiadomość do kolejki do późniejszego odebrania.
        except Exception as exc:
        # Obsługuje wyjątek Exception.
            self.messages.put(("dataset", version, table, metric, None, None, str(exc)))
            # Dodaje wiadomość do kolejki do późniejszego odebrania.

    # [NAUKA] Funkcja _fit_to grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, ds. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self._canvas_size, min, max.
    def _fit_to(self, ds):
    # Definiuje funkcję _fit_to. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        w, h = self._canvas_size()
        # Pobiera szerokość i wysokość płótna w pikselach.
        xmin, ymin, xmax, ymax = ds.bounds
        # Zapisuje wynik w (xmin, ymin, xmax, ymax).
        self.center = ((xmin + xmax) / 2, (ymin + ymax) / 2)
        # Tworzy krotkę dla self.center.
        self.scale = min(w / max(1, (xmax - xmin) * 1.12),
        # Zapisuje wynik w self.scale. Wybiera najmniejszą wartość.
                         h / max(1, (ymax - ymin) * 1.12))
                         # Dalsza część wyrażenia lub tekstu w _fit_to.
        self.zoom_goal = None
        # Ustawia self.zoom_goal na brak wartości (None).

    # [NAUKA] Funkcja fit_map grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self._fit_to, self.schedule_render, self._schedule_bdot, self.preview.
    def fit_map(self):
    # Definiuje funkcję fit_map. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        if self.current_ds:
        # Wykonuje blok, gdy self.current_ds.
            self._fit_to(self.current_ds)
            # Wywołuje self._fit_to z podanymi argumentami.
            self.schedule_render(0)
            # Zleca ponowne rysowanie mapy z opóźnieniem.
            self._schedule_bdot(200)
            # Wywołuje self._schedule_bdot z podanymi argumentami.
            self.preview()
            # Wywołuje self.preview z podanymi argumentami.

    # [NAUKA] Funkcja _canvas_size grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: max, self.canvas.winfo_width, self.canvas.winfo_height.
    def _canvas_size(self):
    # Definiuje funkcję _canvas_size. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        return max(16, self.canvas.winfo_width()), max(16, self.canvas.winfo_height())
        # Kończy funkcję i zwraca (max(16, self.canvas.winfo_width()), max(16, self.canvas.winfo_height())).

    # [NAUKA] Funkcja on_resize grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, _event. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.schedule_render.
    def on_resize(self, _event):
    # Definiuje funkcję on_resize. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        if self.current_ds:
        # Wykonuje blok, gdy self.current_ds.
            self.schedule_render(230)
            # Zleca ponowne rysowanie mapy z opóźnieniem.

    # [NAUKA] Planuje rysowanie z opóźnieniem, ograniczając liczbę obliczeń przy serii szybkich zdarzeń.
    # Wejście: self, delay. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.root.after, self.root.after_cancel, self._start_render.
    def schedule_render(self, delay=170):
    # Planuje rysowanie z opóźnieniem, ograniczając liczbę obliczeń przy serii szybkich zdarzeń.
        if not self.current_ds or self.active_metric not in self.current_ds.metrics:
        # Wykonuje blok, gdy not self.current_ds or self.active_metric not in self.current_ds.metrics.
            return
            # Kończy funkcję bez wartości wyniku (None).
        self.render_version += 1
        # Aktualizuje self.render_version z użyciem poprzedniej wartości i 1.
        version = self.render_version
        # Zapisuje wynik w version.
        if self.render_after_id is not None:
        # Wykonuje blok, gdy self.render_after_id is not None.
            self.root.after_cancel(self.render_after_id)
            # Anuluje wcześniej zaplanowane wywołanie.
        self.render_after_id = self.root.after(delay, lambda: self._start_render(version))
        # Zapisuje wynik w self.render_after_id. Planuje wywołanie w pętli Tk po podanym czasie w milisekundach.

    # [NAUKA] Funkcja _start_render grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, version. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.osm_var.get, self.opacity_var.get, self._async, self._canvas_size, self.show_h3.get.
    def _start_render(self, version):
    # Definiuje funkcję _start_render. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        self.render_after_id = None
        # Ustawia self.render_after_id na brak wartości (None).
        if not self.current_ds or version != self.render_version:
        # Wykonuje blok, gdy not self.current_ds or version != self.render_version.
            return
            # Kończy funkcję bez wartości wyniku (None).
        if self.zoom_goal is not None or self.drag_start is not None:
        # Wykonuje blok, gdy self.zoom_goal is not None or self.drag_start is not None.
            return
            # Kończy funkcję bez wartości wyniku (None).
        if self.render_busy:
        # Wykonuje blok, gdy self.render_busy.
            return
            # Kończy funkcję bez wartości wyniku (None).
        self.render_busy = True
        # Ustawia self.render_busy na wartość logiczną True.
        ds = self.current_ds
        # Zapisuje wynik w ds.
        metric = self.active_metric
        # Zapisuje wynik w metric.
        center, scale, size = self.center, self.scale, self._canvas_size()
        # Tworzy krotkę dla (center, scale, size).
        show_osm = self.osm_var.get()
        # Zapisuje wynik w show_osm. Odczytuje wartość z obiektu. W słowniku drugi argument jest wartością zastępczą.
        opacity = self.opacity_var.get()
        # Zapisuje wynik w opacity. Odczytuje wartość z obiektu. W słowniku drugi argument jest wartością zastępczą.
        overlay = self.bdot_features if self.bdot_var.get() and scale >= MIN_DETAIL_SCALE else ()
        # Zapisuje wynik w overlay. Wybiera pierwszą wartość, gdy zachodzi self.bdot_var.get() and scale >= MIN_DETAIL_SCALE, w przeciwnym razie drugą.
        self._async(self._render_worker, version, ds, metric, center, scale, size,
        # Wywołuje self._async z podanymi argumentami.
                    show_osm, opacity, overlay, self.show_h3.get(), self.osm_tiles)
                    # Dalsza część wyrażenia lub tekstu w _start_render.

    # [NAUKA] Wykonuje etap pracy poza głównym przepływem GUI; wynik jest przekazywany przez mechanizm komunikacji użyty poniżej.
    # Wejście: self, version, ds, metric, center, scale, size, show_osm, opacity, overlay, show_h3, provider. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: img.resize, self.messages.put, provider.compose, Image.alpha_composite(background.convert('RGBA'), layer).convert, draw_map.
    def _render_worker(self, version, ds, metric, center, scale, size, show_osm, opacity, overlay, show_h3, provider):
    # Wykonuje etap pracy poza głównym przepływem GUI; wynik jest przekazywany przez mechanizm komunikacji użyty poniżej.
        try:
        # Rozpoczyna operacje, których błędy przechwyci except.
            if show_osm:
            # Wykonuje blok, gdy show_osm.
                key = (id(ds), metric, center, scale, size, opacity, id(overlay), show_h3)
                # Tworzy krotkę dla key.
                if self.vector_cache is None or self.vector_cache[0] != key:
                # Wykonuje blok, gdy self.vector_cache is None or self.vector_cache[0] != key.
                    layer, count, mx = draw_map(ds, metric, center, scale, size,
                    # Zapisuje wynik w (layer, count, mx). Wywołuje draw_map z podanymi argumentami.
                        overlay_alpha=opacity, bdot_features=overlay, show_h3=show_h3, transparent=True)
                        # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. overlay_alpha.
                    self.vector_cache = (key, layer, count, mx, ds, overlay)
                    # Tworzy krotkę dla self.vector_cache.
                _, layer, count, mx, _, _ = self.vector_cache
                # Zapisuje wynik w (_, layer, count, mx, _, _).
                background = provider.compose(center, scale, size)
                # Zapisuje wynik w background. Wywołuje provider.compose z podanymi argumentami.
                img = Image.alpha_composite(background.convert("RGBA"), layer).convert("RGB")
                # Zapisuje wynik w img. Wywołuje Image.alpha_composite(background.convert('RGBA'), layer).convert z podanymi argumentami.
            else:
            # Wariant alternatywny.
                img, count, mx = draw_map(ds, metric, center, scale, size,
                # Zapisuje wynik w (img, count, mx). Wywołuje draw_map z podanymi argumentami.
                    bdot_features=overlay, show_h3=show_h3)
                    # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. bdot_features.
            small = img.resize((max(8,img.width//2), max(8,img.height//2)), Image.Resampling.BILINEAR)
            # Zapisuje wynik w small. Wywołuje img.resize z podanymi argumentami.
            self.messages.put(("render", version, img, small, center, scale, size, count, mx))
            # Dodaje wiadomość do kolejki do późniejszego odebrania.
        except Exception as exc:
        # Obsługuje wyjątek Exception.
            self.messages.put(("render_error", str(exc)))
            # Dodaje wiadomość do kolejki do późniejszego odebrania.

    # [NAUKA] Funkcja _show_image grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, img. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: ImageTk.PhotoImage, self.canvas.coords, self._selection_outline, self.canvas.delete, self.canvas.create_image.
    def _show_image(self, img):
    # Definiuje funkcję _show_image. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        self.photo = ImageTk.PhotoImage(img)
        # Zapisuje wynik w self.photo. Przygotowuje obraz do wyświetlenia przez Tk.
        if self.image_item is None:
        # Wykonuje blok, gdy self.image_item is None.
            self.canvas.delete("all")
            # Wywołuje self.canvas.delete z podanymi argumentami.
            self.image_item = self.canvas.create_image(0, 0, anchor="nw", image=self.photo)
            # Zapisuje wynik w self.image_item. Umieszcza obraz na płótnie Tk.
        else:
        # Wariant alternatywny.
            self.canvas.itemconfig(self.image_item, image=self.photo)
            # Wywołuje self.canvas.itemconfig z podanymi argumentami.
        self.canvas.coords(self.image_item, 0, 0)
        # Wywołuje self.canvas.coords z podanymi argumentami.
        self._selection_outline()
        # Wywołuje self._selection_outline z podanymi argumentami.

    # [NAUKA] Cel funkcji opisuje także poniższy docstring. Funkcja realizuje operację preview.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.root.after.
    def preview(self):
    # Cel funkcji opisuje także poniższy docstring. Funkcja realizuje operację preview.
        """Coalesce previews without blocking the wheel event queue."""
        # Tekst dokumentacji.
        if not self.preview_source or self.preview_after is not None:
        # Wykonuje blok, gdy not self.preview_source or self.preview_after is not None.
            return
            # Kończy funkcję bez wartości wyniku (None).
        self.preview_after = self.root.after(12, self._preview_frame)
        # Zapisuje wynik w self.preview_after. Planuje wywołanie w pętli Tk po podanym czasie w milisekundach.

    # [NAUKA] Funkcja _preview_frame grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self._async, self._canvas_size.
    def _preview_frame(self):
    # Definiuje funkcję _preview_frame. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        self.preview_after = None
        # Ustawia self.preview_after na brak wartości (None).
        if not self.preview_source or self.preview_busy or self.drag_start is not None:
        # Wykonuje blok, gdy not self.preview_source or self.preview_busy or self.drag_start is not None.
            return
            # Kończy funkcję bez wartości wyniku (None).
        self.preview_busy = True
        # Ustawia self.preview_busy na wartość logiczną True.
        self._async(self._preview_worker, self.preview_epoch, self.preview_source,
        # Wywołuje self._async z podanymi argumentami.
                    self.preview_small, (self.center, self.scale, self._canvas_size()))
                    # Dalsza część wyrażenia lub tekstu w _preview_frame.

    # [NAUKA] Wykonuje etap pracy poza głównym przepływem GUI; wynik jest przekazywany przez mechanizm komunikacji użyty poniżej.
    # Wejście: self, epoch, source, low, view. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: low.transform, frame.resize, self.messages.put, image.resize, max.
    def _preview_worker(self, epoch, source, low, view):
    # Wykonuje etap pracy poza głównym przepływem GUI; wynik jest przekazywany przez mechanizm komunikacji użyty poniżej.
        # Pillow work only. Tk is touched exclusively by _poll on the main thread.
        image, prev_center, prev_scale = source
        # Zapisuje wynik w (image, prev_center, prev_scale).
        center, scale, (w,h) = view
        # Zapisuje wynik w (center, scale, (w, h)).
        frame = None
        # Ustawia frame na brak wartości (None).
        try:
        # Rozpoczyna operacje, których błędy przechwyci except.
            a = prev_scale/scale
            # Zapisuje wynik w a. Oblicza prev_scale / scale.
            c = (center[0]-prev_center[0])*prev_scale+image.width/2-w*a/2
            # Zapisuje wynik w c. Oblicza (center[0] - prev_center[0]) * prev_scale + image.width / 2 - w * a / 2.
            f = (prev_center[1]-center[1])*prev_scale+image.height/2-h*a/2
            # Zapisuje wynik w f. Oblicza (prev_center[1] - center[1]) * prev_scale + image.height / 2 - h * a / 2.
            if low is None:
            # Wykonuje blok, gdy low is None.
                low = image.resize((max(8,image.width//2),max(8,image.height//2)), Image.Resampling.BILINEAR)
                # Zapisuje wynik w low. Wywołuje image.resize z podanymi argumentami.
            pw, ph = max(8,w//2), max(8,h//2)
            # Tworzy krotkę dla (pw, ph).
            frame = low.transform((pw,ph), Image.Transform.AFFINE,
            # Zapisuje wynik w frame. Przelicza współrzędne między układami.
                (a*low.width/image.width*w/pw,0,c*low.width/image.width,
                # Dalsza część wyrażenia lub tekstu w _preview_worker.
                 0,a*low.height/image.height*h/ph,f*low.height/image.height),
                 # Dalsza część wyrażenia lub tekstu w _preview_worker.
                resample=Image.Resampling.BILINEAR,fillcolor=MAP_BG)
                # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. resample.
            frame = frame.resize((w,h),Image.Resampling.NEAREST)
            # Zapisuje wynik w frame. Wywołuje frame.resize z podanymi argumentami.
        finally:
        # Blok wykonywany również po wystąpieniu wyjątku.
            self.messages.put(("preview",epoch,frame,view))
            # Dodaje wiadomość do kolejki do późniejszego odebrania.

    # [NAUKA] Funkcja on_wheel grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, event. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.zoom, abs.
    def on_wheel(self, event):
    # Definiuje funkcję on_wheel. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        if not self.current_ds:
        # Sprawdza, czy brakuje aktywnego zbioru danych. Wtedy dalsza obsługa mapy może zostać pominięta.
            return
            # Kończy funkcję bez wartości wyniku (None).
        delta = event.delta / 120 if abs(event.delta) >= 120 else event.delta / 80
        # Przelicza obrót kółka na zmianę zoomu. Dzieli duże wartości przez 120, mniejsze przez 80. Znak określa kierunek.
        self.zoom(event.x, event.y, delta)
        # Przekazuje punkt odniesienia i zmianę przybliżenia do obliczeń widoku.

    # [NAUKA] Funkcja zoom_center grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, direction. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self._canvas_size, self.zoom.
    def zoom_center(self, direction):
    # Definiuje funkcję zoom_center. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        w, h = self._canvas_size()
        # Pobiera szerokość i wysokość płótna w pikselach.
        self.zoom(w / 2, h / 2, direction)
        # Przekazuje punkt odniesienia i zmianę przybliżenia do obliczeń widoku.

    # [NAUKA] Wyznacza docelowe przybliżenie mapy i położenie środka względem wskazanego punktu.
    # Wejście: self, x, y, turns. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self._canvas_size, max, min, self.root.after_cancel, self.osm_tiles.cancel_obsolete.
    def zoom(self, x, y, turns):
    # Wyznacza docelowe przybliżenie mapy i położenie środka względem wskazanego punktu.
        if not self.current_ds:
        # Sprawdza, czy brakuje aktywnego zbioru danych. Wtedy dalsza obsługa mapy może zostać pominięta.
            return
            # Kończy funkcję bez wartości wyniku (None).
        w, h = self._canvas_size()
        # Pobiera szerokość i wysokość płótna w pikselach.
        turns = max(-5, min(5, turns))
        # Ogranicza pojedynczą zmianę zoomu do przedziału od −5 do 5.
        # Kolo myszy aktualizuje cel animacji, nie blokuje UI przeliczaniem mapy.
        base_scale, base_center = (self.zoom_goal if self.zoom_goal else
        # Zapisuje wynik w (base_scale, base_center). Wybiera pierwszą wartość, gdy zachodzi self.zoom_goal, w przeciwnym razie drugą.
                                    (self.scale, self.center))
                                    # Dalsza część wyrażenia lub tekstu w zoom.
        old_scale = base_scale
        # Zapisuje wynik w old_scale.
        wx = base_center[0] + (x - w/2) / old_scale
        # Zapisuje wynik w wx. Oblicza base_center[0] + (x - w / 2) / old_scale.
        wy = base_center[1] - (y - h/2) / old_scale
        # Zapisuje wynik w wy. Oblicza base_center[1] - (y - h / 2) / old_scale.
        new_scale = min(25.0, max(0.00001, old_scale * (1.18 ** turns)))
        # Zapisuje wynik w new_scale. Wybiera najmniejszą wartość.
        new_center = (wx - (x - w/2)/new_scale,
        # Tworzy krotkę dla new_center.
                      wy + (y - h/2)/new_scale)
                      # Dalsza część wyrażenia lub tekstu w zoom.
        self.zoom_goal = (new_scale, new_center)
        # Tworzy krotkę dla self.zoom_goal.
        # Kazdy ruch uniewaznia poprzednie bitmapy renderowane w tle.
        self.render_version += 1
        # Aktualizuje self.render_version z użyciem poprzedniej wartości i 1.
        if self.render_after_id is not None:
        # Wykonuje blok, gdy self.render_after_id is not None.
            self.root.after_cancel(self.render_after_id)
            # Anuluje wcześniej zaplanowane wywołanie.
            self.render_after_id = None
            # Ustawia self.render_after_id na brak wartości (None).
        if self.zoom_after is None:
        # Wykonuje blok, gdy self.zoom_after is None.
            self.osm_tiles.cancel_obsolete()
            # Wywołuje self.osm_tiles.cancel_obsolete z podanymi argumentami.
            self.zoom_after = self.root.after(14, self._animate_zoom)
            # Zapisuje wynik w self.zoom_after. Planuje wywołanie w pętli Tk po podanym czasie w milisekundach.

    # [NAUKA] Wykonuje kolejne kroki animacji przybliżenia zamiast skokowo zmienić cały widok.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.preview, self.schedule_render, self._schedule_bdot, self.root.after, abs.
    def _animate_zoom(self):
    # Wykonuje kolejne kroki animacji przybliżenia zamiast skokowo zmienić cały widok.
        self.zoom_after = None
        # Ustawia self.zoom_after na brak wartości (None).
        if not self.zoom_goal:
        # Wchodzi do bloku, jeśli self.zoom_goal jest fałszywe lub puste.
            return
            # Kończy funkcję bez wartości wyniku (None).
        target_scale, (tx, ty) = self.zoom_goal
        # Zapisuje wynik w (target_scale, (tx, ty)).
        # Smooth exponential easing on scale gives steady motion in screen space.
        k = 0.42
        # Ustawia k na 0.42.
        old_scale = self.scale
        # Zapisuje wynik w old_scale.
        self.scale *= (target_scale / self.scale) ** k
        # Aktualizuje self.scale z użyciem poprzedniej wartości i (target_scale / self.scale) ** k.
        inverse_delta = 1/target_scale - 1/old_scale
        # Zapisuje wynik w inverse_delta. Oblicza 1 / target_scale - 1 / old_scale.
        fraction = (1/self.scale - 1/old_scale)/inverse_delta if abs(inverse_delta)>1e-15 else k
        # Zapisuje wynik w fraction. Wybiera pierwszą wartość, gdy zachodzi abs(inverse_delta) > 1e-15, w przeciwnym razie drugą.
        self.center = (self.center[0] + (tx - self.center[0])*fraction,
        # Tworzy krotkę dla self.center.
                       self.center[1] + (ty - self.center[1])*fraction)
                       # Dalsza część wyrażenia lub tekstu w _animate_zoom.
        self.preview()
        # Wywołuje self.preview z podanymi argumentami.
        if (abs(math.log(max(self.scale,1e-12) / target_scale)) < 0.003
        # Wykonuje blok, gdy abs(math.log(max(self.scale, 1e-12) / target_scale)) < 0.003 and abs(self.center[0] - tx) * sel.
                and abs(self.center[0]-tx)*self.scale < 0.4
                # Dalsza część wyrażenia lub tekstu w _animate_zoom.
                and abs(self.center[1]-ty)*self.scale < 0.4):
                # Kolejna część danych lub definicji używanej w _animate_zoom.
            self.scale, self.center = target_scale, (tx, ty)
            # Tworzy krotkę dla (self.scale, self.center).
            self.zoom_goal = None
            # Ustawia self.zoom_goal na brak wartości (None).
            self.preview()
            # Wywołuje self.preview z podanymi argumentami.
            self.schedule_render(30)
            # Zleca ponowne rysowanie mapy z opóźnieniem.
            self._schedule_bdot(300)
            # Wywołuje self._schedule_bdot z podanymi argumentami.
        else:
        # Wariant alternatywny.
            self.zoom_after = self.root.after(16, self._animate_zoom)
            # Zapisuje wynik w self.zoom_after. Planuje wywołanie w pętli Tk po podanym czasie w milisekundach.

    # [NAUKA] Funkcja on_press grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, event. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.hide_hover, self.osm_tiles.cancel_obsolete, self.canvas.focus_set, self.root.after_cancel.
    def on_press(self, event):
    # Definiuje funkcję on_press. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        if self.current_ds:
        # Wykonuje blok, gdy self.current_ds.
            self.zoom_goal = None
            # Ustawia self.zoom_goal na brak wartości (None).
            if self.zoom_after is not None:
            # Wykonuje blok, gdy self.zoom_after is not None.
                self.root.after_cancel(self.zoom_after)
                # Anuluje wcześniej zaplanowane wywołanie.
                self.zoom_after = None
                # Ustawia self.zoom_after na brak wartości (None).
            self.hide_hover()
            # Wywołuje self.hide_hover z podanymi argumentami.
            self.preview_epoch += 1
            # Aktualizuje self.preview_epoch z użyciem poprzedniej wartości i 1.
            self.osm_tiles.cancel_obsolete()
            # Wywołuje self.osm_tiles.cancel_obsolete z podanymi argumentami.
            self.canvas.focus_set()
            # Kieruje klawiaturę do tego pola.
            self.render_version += 1
            # Aktualizuje self.render_version z użyciem poprzedniej wartości i 1.
            self.drag_start = (event.x, event.y)
            # Tworzy krotkę dla self.drag_start.
            self.drag_distance = 0
            # Ustawia self.drag_distance na 0.

    # [NAUKA] Reaguje na przeciąganie myszą i przesuwa podgląd mapy.
    # Wejście: self, event. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: abs, self.canvas.move.
    def on_drag(self, event):
    # Reaguje na przeciąganie myszą i przesuwa podgląd mapy.
        if not self.drag_start:
        # Wchodzi do bloku, jeśli self.drag_start jest fałszywe lub puste.
            return
            # Kończy funkcję bez wartości wyniku (None).
        old_x, old_y = self.drag_start
        # Zapisuje wynik w (old_x, old_y).
        dx, dy = event.x - old_x, event.y - old_y
        # Tworzy krotkę dla (dx, dy).
        self.drag_distance += abs(dx) + abs(dy)
        # Aktualizuje self.drag_distance z użyciem poprzedniej wartości i abs(dx) + abs(dy).
        self.drag_start = (event.x, event.y)
        # Tworzy krotkę dla self.drag_start.
        self.center = (self.center[0] - dx / self.scale,
        # Tworzy krotkę dla self.center.
                       self.center[1] + dy / self.scale)
                       # Dalsza część wyrażenia lub tekstu w on_drag.
        # Translation is handled by Tk's canvas: no bitmap transform per mouse event.
        if self.image_item is not None:
        # Wykonuje blok, gdy self.image_item is not None.
            self.canvas.move(self.image_item, dx, dy)
            # Wywołuje self.canvas.move z podanymi argumentami.
            self.canvas.move("selection", dx, dy)
            # Wywołuje self.canvas.move z podanymi argumentami.

    # [NAUKA] Funkcja on_release grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, event. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.select_at, self.schedule_render, self._schedule_bdot.
    def on_release(self, event):
    # Definiuje funkcję on_release. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        if not self.drag_start:
        # Wchodzi do bloku, jeśli self.drag_start jest fałszywe lub puste.
            return
            # Kończy funkcję bez wartości wyniku (None).
        self.drag_start = None
        # Ustawia self.drag_start na brak wartości (None).
        if self.drag_distance < 5:
        # Wykonuje blok, gdy self.drag_distance < 5.
            self.select_at(event.x, event.y)
            # Wywołuje self.select_at z podanymi argumentami.
        else:
        # Wariant alternatywny.
            self.schedule_render(70)
            # Zleca ponowne rysowanie mapy z opóźnieniem.
            self._schedule_bdot(270)
            # Wywołuje self._schedule_bdot z podanymi argumentami.

    # [NAUKA] Funkcja select_at grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, x, y. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self._canvas_size, next, self.selected_label.config, self._selection_outline, self._async.
    def select_at(self, x, y):
    # Definiuje funkcję select_at. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        if not self.current_ds:
        # Sprawdza, czy brakuje aktywnego zbioru danych. Wtedy dalsza obsługa mapy może zostać pominięta.
            return
            # Kończy funkcję bez wartości wyniku (None).
        w, h = self._canvas_size()
        # Pobiera szerokość i wysokość płótna w pikselach.
        px = self.center[0] + (x - w / 2) / self.scale
        # Zapisuje wynik w px. Oblicza self.center[0] + (x - w / 2) / self.scale.
        py = self.center[1] - (y - h / 2) / self.scale
        # Zapisuje wynik w py. Oblicza self.center[1] - (y - h / 2) / self.scale.
        chosen = next((feat for feat in reversed(self.current_ds.features)
        # Zapisuje wynik w chosen. Wywołuje next z podanymi argumentami.
                       if contains_point(feat, px, py)), None)
                       # Dalsza część wyrażenia lub tekstu w select_at.
        if chosen is None:
        # Wykonuje blok, gdy chosen is None.
            return
            # Kończy funkcję bez wartości wyniku (None).
        self.selected_id = chosen.h3_id
        # Zapisuje wynik w self.selected_id.
        if self.compare_mode:
        # Wykonuje blok, gdy self.compare_mode.
            if chosen.h3_id not in self.compare_ids:
            # Wykonuje blok, gdy chosen.h3_id not in self.compare_ids.
                self.compare_ids.append(chosen.h3_id)
                # Dopisuje element na końcu listy.
            if len(self.compare_ids) >= 2:
            # Wykonuje blok, gdy len(self.compare_ids) >= 2.
                self.compare_mode = False
                # Ustawia self.compare_mode na wartość logiczną False.
                ids = tuple(self.compare_ids[:2])
                # Zapisuje wynik w ids. Wywołuje tuple z podanymi argumentami.
                self._set_status("Porównuję heksagony A i B — pobieram atrybuty…")
                # Wywołuje self._set_status z podanymi argumentami.
                self._async(self._comparison_worker, self.active_level, self.current_ds.table, ids)
                # Wywołuje self._async z podanymi argumentami.
            else:
            # Wariant alternatywny.
                self._set_status(f"Wybrano A: {chosen.h3_id}. Wskaż heksagon B.")
                # Wywołuje self._set_status z podanymi argumentami.
        self.selected_label.config(text=f"HEKSAGON {self.active_level}:  {chosen.h3_id}")
        # Wywołuje self.selected_label.config z podanymi argumentami.
        self._selection_outline()
        # Wywołuje self._selection_outline z podanymi argumentami.
        self._async(self._selection_worker, self.load_version, self.current_ds.table, chosen.h3_id)
        # Wywołuje self._async z podanymi argumentami.

    # [NAUKA] Funkcja _selection_outline grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.canvas.delete, self._canvas_size, self.current_ds.lookup.get, self.canvas.create_text, enumerate.
    def _selection_outline(self):
    # Definiuje funkcję _selection_outline. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        self.canvas.delete("selection")
        # Wywołuje self.canvas.delete z podanymi argumentami.
        if not self.current_ds:
        # Sprawdza, czy brakuje aktywnego zbioru danych. Wtedy dalsza obsługa mapy może zostać pominięta.
            return
            # Kończy funkcję bez wartości wyniku (None).
        selections = [(self.selected_id, "#ffffff", "") ] if self.selected_id else []
        # Zapisuje wynik w selections. Wybiera pierwszą wartość, gdy zachodzi self.selected_id, w przeciwnym razie drugą.
        if self.compare_ids:
        # Wykonuje blok, gdy self.compare_ids.
            selections = [(hid, "#65d9fa" if i == 0 else "#fff078", "A" if i == 0 else "B")
            # Zapisuje wynik w selections. Przetwarza elementy w pętli zapisanej wewnątrz wyrażenia. Warunek if ogranicza wybór, jeśli występuje.
                          for i, hid in enumerate(self.compare_ids[:2])]
                          # Kolejna część danych lub definicji używanej w _selection_outline.
        w, h = self._canvas_size()
        # Pobiera szerokość i wysokość płótna w pikselach.
        for hid, color, tag in selections:
        # Pobiera kolejno elementy z selections i podstawia pod (hid, color, tag).
            feat = self.current_ds.lookup.get(hid)
            # Zapisuje wynik w feat. Odczytuje wartość z obiektu. W słowniku drugi argument jest wartością zastępczą.
            if not feat:
            # Wchodzi do bloku, jeśli feat jest fałszywe lub puste.
                continue
                # Pomija resztę tej iteracji i przechodzi do następnej.
            a,b,c,d=feat.bbox
            # Zapisuje wynik w (a, b, c, d).
            if c < self.center[0]-w/self.scale or a > self.center[0]+w/self.scale:
            # Wykonuje blok, gdy c < self.center[0] - w / self.scale or a > self.center[0] + w / self.scale.
                continue
                # Pomija resztę tej iteracji i przechodzi do następnej.
            for poly in feat.polygons:
            # Pobiera kolejno elementy z feat.polygons i podstawia pod poly.
                for ring in poly:
                # Pobiera kolejno elementy z poly i podstawia pod ring.
                    xy = []
                    # Tworzy listę dla xy.
                    for pt in ring:
                    # Pobiera kolejno elementy z ring i podstawia pod pt.
                        xy.extend(((pt[0] - self.center[0]) * self.scale + w / 2,
                        # Dopisuje kolejne elementy do listy.
                                   (self.center[1] - pt[1]) * self.scale + h / 2))
                                   # Dalsza część wyrażenia lub tekstu w _selection_outline.
                    if len(xy) >= 6:
                    # Wykonuje blok, gdy len(xy) >= 6.
                        self.canvas.create_line(*xy, fill=color, width=3,
                        # Wywołuje self.canvas.create_line z podanymi argumentami.
                                                tags="selection", smooth=False)
                                                # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. tags.
            if tag:
            # Wykonuje blok, gdy tag.
                px = ((a+c)/2 - self.center[0])*self.scale+w/2
                # Zapisuje wynik w px. Oblicza ((a + c) / 2 - self.center[0]) * self.scale + w / 2.
                py = (self.center[1] - (b+d)/2)*self.scale+h/2
                # Zapisuje wynik w py. Oblicza (self.center[1] - (b + d) / 2) * self.scale + h / 2.
                self.canvas.create_text(px,py,text=tag,fill=color,
                # Rysuje napis na płótnie i zwraca jego identyfikator.
                                        font=("Segoe UI",17,"bold"),tags="selection")
                                        # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. font.


    # [NAUKA] Wykonuje etap pracy poza głównym przepływem GUI; wynik jest przekazywany przez mechanizm komunikacji użyty poniżej.
    # Wejście: self, version, table, h3_id. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.messages.put, closing, RuntimeError, open_db, conn.cursor.
    def _selection_worker(self, version, table, h3_id):
    # Wykonuje etap pracy poza głównym przepływem GUI; wynik jest przekazywany przez mechanizm komunikacji użyty poniżej.
        try:
        # Rozpoczyna operacje, których błędy przechwyci except.
            fields = ["h3_id", "resolution", *self.available_metrics]
            # Tworzy listę dla fields.
            with closing(open_db(self.cfg)) as conn:
            # Otwiera kontekst i zapewnia jego zakończenie także przy błędzie.
                # [NAUKA] Kursor wysyła SQL i odbiera wynik; blok with zamyka kursor po zakończeniu.
                with conn.cursor() as cur:
                # Otwiera kontekst i zapewnia jego zakończenie także przy błędzie.
                    cur.execute(sql.SQL("SELECT {} FROM grid.{} WHERE h3_id=%s").format(
                    # Wysyła przygotowane polecenie SQL do PostgreSQL.
                        sql.SQL(", ").join(map(sql.Identifier, fields)), sql.Identifier(table)),
                        # Dalsza część wyrażenia lub tekstu w _selection_worker.
                        (h3_id,))
                        # Dalsza część wyrażenia lub tekstu w _selection_worker.
                    record = cur.fetchone()
                    # Zapisuje wynik w record. Pobiera następny wiersz wyniku albo None.
            if record is None:
            # Wykonuje blok, gdy record is None.
                raise RuntimeError("Nie znaleziono wskazanego heksagonu.")
                # Zgłasza wyjątek i przerywa normalny przebieg.
            self.messages.put(("selection", version, h3_id, fields, record, None))
            # Dodaje wiadomość do kolejki do późniejszego odebrania.
        except Exception as exc:
        # Obsługuje wyjątek Exception.
            self.messages.put(("selection", version, h3_id, None, None, str(exc)))
            # Dodaje wiadomość do kolejki do późniejszego odebrania.

    # [NAUKA] Funkcja open_table grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: tk.Toplevel, self.table_window.title, self.table_window.geometry, self.table_window.configure, tk.Frame.
    def open_table(self):
    # Definiuje funkcję open_table. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        if not self.connected or not self.current_ds:
        # Wykonuje blok, gdy not self.connected or not self.current_ds.
            messagebox.showinfo("Brak danych", "Najpierw uruchom mapę.")
            # Wywołuje messagebox.showinfo z podanymi argumentami.
            return
            # Kończy funkcję bez wartości wyniku (None).
        if self.table_window and self.table_window.winfo_exists():
        # Wykonuje blok, gdy self.table_window and self.table_window.winfo_exists().
            self.table_window.lift()
            # Wywołuje self.table_window.lift z podanymi argumentami.
            return
            # Kończy funkcję bez wartości wyniku (None).
        self.table_window = tk.Toplevel(self.root)
        # Zapisuje wynik w self.table_window. Wywołuje tk.Toplevel z podanymi argumentami.
        self.table_window.title(f"Tabela atrybutów • H3 {self.active_level} • BDOT10K")
        # Wywołuje self.table_window.title z podanymi argumentami.
        self.table_window.geometry("1190x570")
        # Wywołuje self.table_window.geometry z podanymi argumentami.
        self.table_window.configure(bg=PANEL)
        # Zmienia właściwości istniejącego elementu.
        self.table_level = self.active_level
        # Zapisuje wynik w self.table_level.
        bar = tk.Frame(self.table_window, bg=PANEL, pady=8, padx=10)
        # Zapisuje wynik w bar. Grupuje elementy interfejsu w jednym kontenerze.
        bar.pack(fill="x")
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        tk.Button(bar, text="◀ Poprzednia", command=lambda: self.change_page(-1),
        # Wywołuje tk.Button(bar, text='◀ Poprzednia', command=lambda: self.change_page(-1), bg='#294154', fg=TXT, z podanymi argumentami.
                  bg="#294154", fg=TXT, relief="flat", padx=14).pack(side="left")
                  # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. bg.
        tk.Button(bar, text="Następna ▶", command=lambda: self.change_page(1),
        # Wywołuje tk.Button(bar, text='Następna ▶', command=lambda: self.change_page(1), bg='#294154', fg=TXT, re z podanymi argumentami.
                  bg="#294154", fg=TXT, relief="flat", padx=14).pack(side="left", padx=8)
                  # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. bg.
        self.page_label = self._label(bar, "Ładowanie…", 10, MUTED)
        # Zapisuje wynik w self.page_label. Wywołuje self._label z podanymi argumentami.
        self.page_label.pack(side="left", padx=18)
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        pane = tk.Frame(self.table_window, bg=PANEL)
        # Zapisuje wynik w pane. Grupuje elementy interfejsu w jednym kontenerze.
        pane.pack(fill="both", expand=True, padx=10, pady=10)
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        cols = ["h3_id", "resolution", *self.available_metrics]
        # Tworzy listę dla cols.
        self.full_tree = ttk.Treeview(pane, columns=cols, show="headings")
        # Zapisuje wynik w self.full_tree. Wywołuje ttk.Treeview z podanymi argumentami.
        for col in cols:
        # Pobiera kolejno elementy z cols i podstawia pod col.
            self.full_tree.heading(col, text=attribute_label(col, not self.simple_mode))
            # Wywołuje self.full_tree.heading z podanymi argumentami.
            self.full_tree.column(col, width=170 if col != "h3_id" else 190, anchor="e" if col != "h3_id" else "w")
            # Wywołuje self.full_tree.column z podanymi argumentami.
        xsc = ttk.Scrollbar(pane, orient="horizontal", command=self.full_tree.xview)
        # Zapisuje wynik w xsc. Wywołuje ttk.Scrollbar z podanymi argumentami.
        ysc = ttk.Scrollbar(pane, orient="vertical", command=self.full_tree.yview)
        # Zapisuje wynik w ysc. Wywołuje ttk.Scrollbar z podanymi argumentami.
        self.full_tree.configure(xscrollcommand=xsc.set, yscrollcommand=ysc.set)
        # Zmienia właściwości istniejącego elementu.
        self.full_tree.grid(row=0, column=0, sticky="nsew")
        # Umieszcza element w wierszu i kolumnie siatki interfejsu.
        xsc.grid(row=1, column=0, sticky="ew")
        # Umieszcza element w wierszu i kolumnie siatki interfejsu.
        ysc.grid(row=0, column=1, sticky="ns")
        # Umieszcza element w wierszu i kolumnie siatki interfejsu.
        pane.grid_rowconfigure(0, weight=1)
        # Wywołuje pane.grid_rowconfigure z podanymi argumentami.
        pane.grid_columnconfigure(0, weight=1)
        # Wywołuje pane.grid_columnconfigure z podanymi argumentami.
        self.table_page = 0
        # Ustawia self.table_page na 0.
        self.request_table_page()
        # Wywołuje self.request_table_page z podanymi argumentami.

    # [NAUKA] Funkcja change_page grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, direction. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: len, self.request_table_page.
    def change_page(self, direction):
    # Definiuje funkcję change_page. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        count = len(self.datasets[TABLES[self.table_level]].features)
        # Zapisuje wynik w count. Zlicza elementy lub znaki.
        new_page = self.table_page + direction
        # Zapisuje wynik w new_page. Oblicza self.table_page + direction.
        if 0 <= new_page * self.table_page_size < count:
        # Wykonuje blok, gdy 0 <= new_page * self.table_page_size < count.
            self.table_page = new_page
            # Zapisuje wynik w self.table_page.
            self.request_table_page()
            # Wywołuje self.request_table_page z podanymi argumentami.

    # [NAUKA] Funkcja request_table_page grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.page_label.config, self._async, self.table_window.winfo_exists.
    def request_table_page(self):
    # Definiuje funkcję request_table_page. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        if not self.table_window or not self.table_window.winfo_exists():
        # Wykonuje blok, gdy not self.table_window or not self.table_window.winfo_exists().
            return
            # Kończy funkcję bez wartości wyniku (None).
        self.table_req += 1
        # Aktualizuje self.table_req z użyciem poprzedniej wartości i 1.
        request = self.table_req
        # Zapisuje wynik w request.
        table = TABLES[self.table_level]
        # Zapisuje wynik w table. Pobiera element lub fragment z TABLES według indeksu lub klucza.
        offset = self.table_page * self.table_page_size
        # Zapisuje wynik w offset. Oblicza self.table_page * self.table_page_size.
        self.page_label.config(text=f"Wczytywanie rekordów od {offset + 1}…")
        # Wywołuje self.page_label.config z podanymi argumentami.
        self._async(self._table_worker, request, table, offset)
        # Wywołuje self._async z podanymi argumentami.

    # [NAUKA] Wykonuje etap pracy poza głównym przepływem GUI; wynik jest przekazywany przez mechanizm komunikacji użyty poniżej.
    # Wejście: self, request, table, offset. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.messages.put, closing, open_db, conn.cursor, cur.execute.
    def _table_worker(self, request, table, offset):
    # Wykonuje etap pracy poza głównym przepływem GUI; wynik jest przekazywany przez mechanizm komunikacji użyty poniżej.
        try:
        # Rozpoczyna operacje, których błędy przechwyci except.
            cols = ["h3_id", "resolution", *self.available_metrics]
            # Tworzy listę dla cols.
            with closing(open_db(self.cfg)) as conn:
            # Otwiera kontekst i zapewnia jego zakończenie także przy błędzie.
                # [NAUKA] Kursor wysyła SQL i odbiera wynik; blok with zamyka kursor po zakończeniu.
                with conn.cursor() as cur:
                # Otwiera kontekst i zapewnia jego zakończenie także przy błędzie.
                    cur.execute(sql.SQL("SELECT {} FROM grid.{} ORDER BY h3_id LIMIT %s OFFSET %s").format(
                    # Wysyła przygotowane polecenie SQL do PostgreSQL.
                        sql.SQL(", ").join(map(sql.Identifier, cols)), sql.Identifier(table)),
                        # Dalsza część wyrażenia lub tekstu w _table_worker.
                        (self.table_page_size, offset))
                        # Dalsza część wyrażenia lub tekstu w _table_worker.
                    rows = cur.fetchall()
                    # Zapisuje wynik w rows. Pobiera wszystkie pozostałe wiersze wyniku SQL.
            self.messages.put(("table_page", request, cols, rows, None))
            # Dodaje wiadomość do kolejki do późniejszego odebrania.
        except Exception as exc:
        # Obsługuje wyjątek Exception.
            self.messages.put(("table_page", request, None, None, str(exc)))
            # Dodaje wiadomość do kolejki do późniejszego odebrania.

    # [NAUKA] Funkcja _table_show grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, cols, rows. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.full_tree.delete, self.page_label.config, self.full_tree.insert, self.table_window.winfo_exists, self.full_tree.get_children.
    def _table_show(self, cols, rows):
    # Definiuje funkcję _table_show. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        if not self.table_window or not self.table_window.winfo_exists():
        # Wykonuje blok, gdy not self.table_window or not self.table_window.winfo_exists().
            return
            # Kończy funkcję bez wartości wyniku (None).
        self.full_tree.delete(*self.full_tree.get_children())
        # Wywołuje self.full_tree.delete z podanymi argumentami.
        for row in rows:
        # Pobiera kolejno elementy z rows i podstawia pod row.
            self.full_tree.insert("", "end", values=[fmt(cell) for cell in row])
            # Wywołuje self.full_tree.insert z podanymi argumentami.
        first = self.table_page * self.table_page_size + 1
        # Zapisuje wynik w first. Oblicza self.table_page * self.table_page_size + 1.
        self.page_label.config(text=f"H3 {self.table_level} • rekordy {first}–{first + len(rows)-1} / {len(self.datasets[TABLES[self.table_level]].features)} • {len(cols)} kolumn")
        # Wywołuje self.page_label.config z podanymi argumentami.

    # [NAUKA] Funkcja export_csv grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: filedialog.asksaveasfilename, self._set_status, self._async, messagebox.showinfo.
    def export_csv(self):
    # Definiuje funkcję export_csv. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        if not self.connected or not self.current_ds:
        # Wykonuje blok, gdy not self.connected or not self.current_ds.
            messagebox.showinfo("Brak danych", "Najpierw uruchom mapę.")
            # Wywołuje messagebox.showinfo z podanymi argumentami.
            return
            # Kończy funkcję bez wartości wyniku (None).
        name = f"BDOT10K_H3_{self.active_level}_EPSG3857.csv"
        # Zapisuje wynik w name. Wstawia aktualne wartości do tekstu w miejscach oznaczonych klamrami.
        output = filedialog.asksaveasfilename(
        # Zapisuje wynik w output. Wywołuje filedialog.asksaveasfilename z podanymi argumentami.
            title="Zapisz tabelę agregacji do CSV", defaultextension=".csv",
            # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. title.
            initialfile=name, filetypes=[("Pliki CSV", "*.csv")])
            # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. initialfile.
        if not output:
        # Wchodzi do bloku, jeśli output jest fałszywe lub puste.
            return
            # Kończy funkcję bez wartości wyniku (None).
        self._set_status("Eksport wszystkich heksagonów do CSV…")
        # Wywołuje self._set_status z podanymi argumentami.
        self._async(self._export_worker, self.current_ds.table, output)
        # Wywołuje self._async z podanymi argumentami.

    # [NAUKA] Wykonuje etap pracy poza głównym przepływem GUI; wynik jest przekazywany przez mechanizm komunikacji użyty poniżej.
    # Wejście: self, table, path. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.messages.put, closing, open_db, conn.cursor, cur.execute.
    def _export_worker(self, table, path):
    # Wykonuje etap pracy poza głównym przepływem GUI; wynik jest przekazywany przez mechanizm komunikacji użyty poniżej.
        total = 0
        # Ustawia total na 0.
        try:
        # Rozpoczyna operacje, których błędy przechwyci except.
            cols = ["h3_id", "resolution", *self.available_metrics]
            # Tworzy listę dla cols.
            with closing(open_db(self.cfg)) as conn:
            # Otwiera kontekst i zapewnia jego zakończenie także przy błędzie.
                with conn.cursor(name="h3_tk_export") as cur:
                # Otwiera kontekst i zapewnia jego zakończenie także przy błędzie.
                    cur.itersize = 500
                    # Ustawia cur.itersize na 500.
                    cur.execute(sql.SQL("SELECT {} FROM grid.{} ORDER BY h3_id").format(
                    # Wysyła przygotowane polecenie SQL do PostgreSQL.
                        sql.SQL(", ").join(map(sql.Identifier, cols)), sql.Identifier(table)))
                        # Dalsza część wyrażenia lub tekstu w _export_worker.
                    with open(path, "w", newline="", encoding="utf-8-sig") as f:
                    # Otwiera kontekst i zapewnia jego zakończenie także przy błędzie.
                        writer = csv.writer(f, delimiter=";")
                        # Zapisuje wynik w writer. Wywołuje csv.writer z podanymi argumentami.
                        writer.writerow(cols)
                        # Wywołuje writer.writerow z podanymi argumentami.
                        for row in cur:
                        # Pobiera kolejno elementy z cur i podstawia pod row.
                            writer.writerow(["" if v is None else str(v) for v in row])
                            # Wywołuje writer.writerow z podanymi argumentami.
                            total += 1
                            # Aktualizuje total z użyciem poprzedniej wartości i 1.
            self.messages.put(("export", path, total, None))
            # Dodaje wiadomość do kolejki do późniejszego odebrania.
        except Exception as exc:
        # Obsługuje wyjątek Exception.
            self.messages.put(("export", path, total, str(exc)))
            # Dodaje wiadomość do kolejki do późniejszego odebrania.


    # [NAUKA] Funkcja _export_snapshot grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: tuple, self._canvas_size, self.osm_var.get, self.opacity_var.get, self.show_h3.get.
    def _export_snapshot(self):
    # Definiuje funkcję _export_snapshot. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        overlay = tuple(self.bdot_features) if self.bdot_var.get() and self.scale >= MIN_DETAIL_SCALE else ()
        # Zapisuje wynik w overlay. Wybiera pierwszą wartość, gdy zachodzi self.bdot_var.get() and self.scale >= MIN_DETAIL_SCALE, w przeciwnym razie drugą.
        return (self.current_ds, self.active_metric, self.active_level,
        # Kończy funkcję i zwraca (self.current_ds, self.active_metric, self.active_level, self.center, self.scale, self._canvas_.
                self.center, self.scale, self._canvas_size(),
                # Dalsza część wyrażenia lub tekstu w _export_snapshot.
                self.osm_var.get(), self.opacity_var.get(), self.selected_id, overlay, self.show_h3.get(), self.osm_tiles)
                # Dalsza część wyrażenia lub tekstu w _export_snapshot.

    # [NAUKA] Funkcja export_map_png grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: filedialog.asksaveasfilename, self._export_snapshot, self._set_status, self._async, messagebox.showinfo.
    def export_map_png(self):
    # Definiuje funkcję export_map_png. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        if not self.current_ds or self.active_metric not in self.current_ds.metrics:
        # Wykonuje blok, gdy not self.current_ds or self.active_metric not in self.current_ds.metrics.
            messagebox.showinfo("Mapa H3", "Najpierw uruchom mapę.")
            # Wywołuje messagebox.showinfo z podanymi argumentami.
            return
            # Kończy funkcję bez wartości wyniku (None).
        name = f"Mapa_BDOT10K_H3_{self.active_level}_EPSG3857.png"
        # Zapisuje wynik w name. Wstawia aktualne wartości do tekstu w miejscach oznaczonych klamrami.
        output = filedialog.asksaveasfilename(title="Eksport mapy PNG", initialfile=name,
        # Zapisuje wynik w output. Wywołuje filedialog.asksaveasfilename z podanymi argumentami.
                                               defaultextension=".png",
                                               # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. defaultextension.
                                               filetypes=[("Obraz PNG", "*.png")])
                                               # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. filetypes.
        if not output:
        # Wchodzi do bloku, jeśli output jest fałszywe lub puste.
            return
            # Kończy funkcję bez wartości wyniku (None).
        snapshot = self._export_snapshot()
        # Zapisuje wynik w snapshot. Wywołuje self._export_snapshot z podanymi argumentami.
        self._set_status("Tworzenie mapy PNG w wysokiej rozdzielczości…")
        # Wywołuje self._set_status z podanymi argumentami.
        self._async(self._export_map_worker, output, snapshot)
        # Wywołuje self._async z podanymi argumentami.

    # [NAUKA] Funkcja _create_map_image grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, snapshot. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: prepare_export_image, partial, metric_label, metric_units.
    def _create_map_image(self, snapshot):
    # Definiuje funkcję _create_map_image. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        ds, metric, level, center, scale, size, use_osm, opacity, selected, bdot, show_h3, provider = snapshot
        # Zapisuje wynik w (ds, metric, level, center, scale, size, use_osm, opacity, selected, bdot, show_h3, provider).
        return prepare_export_image(partial(draw_map, show_h3=show_h3), ds, metric, level, center, scale, size,
        # Kończy funkcję i zwraca prepare_export_image(partial(draw_map, show_h3=show_h3), ds, metric, level, center, scale, size. Wywołuje prepare_export_image z podanymi argumentami.
                                    provider, use_osm, opacity,
                                    # Dalsza część wyrażenia lub tekstu w _create_map_image.
                                    metric_label(metric, not self.simple_mode), metric_units(metric), selected,
                                    # Dalsza część wyrażenia lub tekstu w _create_map_image.
                                    bdot_features=bdot)
                                    # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. bdot_features.

    # [NAUKA] Wykonuje etap pracy poza głównym przepływem GUI; wynik jest przekazywany przez mechanizm komunikacji użyty poniżej.
    # Wejście: self, path, snapshot. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self._create_map_image, image.save, self.messages.put, str.
    def _export_map_worker(self, path, snapshot):
    # Wykonuje etap pracy poza głównym przepływem GUI; wynik jest przekazywany przez mechanizm komunikacji użyty poniżej.
        try:
        # Rozpoczyna operacje, których błędy przechwyci except.
            image = self._create_map_image(snapshot)
            # Zapisuje wynik w image. Wywołuje self._create_map_image z podanymi argumentami.
            image.save(path, format="PNG", optimize=True)
            # Wywołuje image.save z podanymi argumentami.
            self.messages.put(("file_export", "Eksport PNG", path, None))
            # Dodaje wiadomość do kolejki do późniejszego odebrania.
        except Exception as exc:
        # Obsługuje wyjątek Exception.
            self.messages.put(("file_export", "Eksport PNG", path, str(exc)))
            # Dodaje wiadomość do kolejki do późniejszego odebrania.

    # [NAUKA] Funkcja export_report_pdf grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: filedialog.asksaveasfilename, self._export_snapshot, dict, self._set_status, self._async.
    def export_report_pdf(self):
    # Definiuje funkcję export_report_pdf. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        if not self.current_ds or self.active_metric not in self.current_ds.metrics:
        # Wykonuje blok, gdy not self.current_ds or self.active_metric not in self.current_ds.metrics.
            messagebox.showinfo("Raport H3", "Najpierw uruchom mapę.")
            # Wywołuje messagebox.showinfo z podanymi argumentami.
            return
            # Kończy funkcję bez wartości wyniku (None).
        name = f"Raport_BDOT10K_H3_{self.active_level}_EPSG3857.pdf"
        # Zapisuje wynik w name. Wstawia aktualne wartości do tekstu w miejscach oznaczonych klamrami.
        output = filedialog.asksaveasfilename(title="Eksport raportu PDF", initialfile=name,
        # Zapisuje wynik w output. Wywołuje filedialog.asksaveasfilename z podanymi argumentami.
                                               defaultextension=".pdf",
                                               # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. defaultextension.
                                               filetypes=[("Dokument PDF", "*.pdf")])
                                               # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. filetypes.
        if not output:
        # Wchodzi do bloku, jeśli output jest fałszywe lub puste.
            return
            # Kończy funkcję bez wartości wyniku (None).
        snapshot = self._export_snapshot()
        # Zapisuje wynik w snapshot. Wywołuje self._export_snapshot z podanymi argumentami.
        cfg = dict(self.cfg)
        # Zapisuje wynik w cfg. Wywołuje dict z podanymi argumentami.
        cols = [c for c in self.available_metrics if c.startswith(("area_", "length_", "count_"))]
        # Zapisuje wynik w cols. Przetwarza elementy w pętli zapisanej wewnątrz wyrażenia. Warunek if ogranicza wybór, jeśli występuje.
        self._set_status("Przygotowywanie raportu PDF ze statystykami BDOT10K…")
        # Wywołuje self._set_status z podanymi argumentami.
        self._async(self._report_worker, output, snapshot, cfg, cols)
        # Wywołuje self._async z podanymi argumentami.

    # [NAUKA] Wykonuje etap pracy poza głównym przepływem GUI; wynik jest przekazywany przez mechanizm komunikacji użyty poniżej.
    # Wejście: self, path, snapshot, cfg, cols. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: dict, self._create_map_image, export_pdf, self.messages.put, sql.SQL('COALESCE(SUM({}), 0)').format.
    def _report_worker(self, path, snapshot, cfg, cols):
    # Wykonuje etap pracy poza głównym przepływem GUI; wynik jest przekazywany przez mechanizm komunikacji użyty poniżej.
        try:
        # Rozpoczyna operacje, których błędy przechwyci except.
            ds, metric, level, *_args = snapshot
            # Zapisuje wynik w (ds, metric, level, *_args).
            # Read-only aggregation of 64 already-computed columns, NO table updates.
            expressions = [sql.SQL("COALESCE(SUM({}), 0)").format(sql.Identifier(col))
            # Zapisuje wynik w expressions. Przetwarza elementy w pętli zapisanej wewnątrz wyrażenia. Warunek if ogranicza wybór, jeśli występuje.
                           for col in cols]
                           # Dalsza część wyrażenia lub tekstu w _report_worker.
            with closing(open_db(cfg)) as conn:
            # Otwiera kontekst i zapewnia jego zakończenie także przy błędzie.
                # [NAUKA] Kursor wysyła SQL i odbiera wynik; blok with zamyka kursor po zakończeniu.
                with conn.cursor() as cur:
                # Otwiera kontekst i zapewnia jego zakończenie także przy błędzie.
                    cur.execute(sql.SQL("SELECT {} FROM grid.{}").format(
                    # Wysyła przygotowane polecenie SQL do PostgreSQL.
                        sql.SQL(", ").join(expressions), sql.Identifier(ds.table)))
                        # Dalsza część wyrażenia lub tekstu w _report_worker.
                    result = cur.fetchone()
                    # Zapisuje wynik w result. Pobiera następny wiersz wyniku albo None.
            totals = dict(zip(cols, result))
            # Zapisuje wynik w totals. Wywołuje dict z podanymi argumentami.
            image = self._create_map_image(snapshot)
            # Zapisuje wynik w image. Wywołuje self._create_map_image z podanymi argumentami.
            export_pdf(path, image, level, ds.table, metric, metric_label(metric, not self.simple_mode),
            # Wywołuje export_pdf z podanymi argumentami.
                       metric_units(metric), ds.metrics[metric], totals, cols,
                       # Dalsza część wyrażenia lub tekstu w _report_worker.
                       selected_id=snapshot[8], osm_enabled=snapshot[6], attribution=snapshot[11].attribution,
                       # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. selected_id.
                       connection_label=f"{cfg['host']}:{cfg['port']} / {cfg['dbname']}")
                       # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. connection_label.
            self.messages.put(("file_export", "Raport PDF", path, None))
            # Dodaje wiadomość do kolejki do późniejszego odebrania.
        except Exception as exc:
        # Obsługuje wyjątek Exception.
            self.messages.put(("file_export", "Raport PDF", path, str(exc)))
            # Dodaje wiadomość do kolejki do późniejszego odebrania.



    # ------------------ Wyszukiwanie lokalizacji ------------------
    # [NAUKA] Funkcja search_place grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, _event. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.place_var.get().strip, self.search_btn.config, self._set_status, self._async, messagebox.showinfo.
    def search_place(self, _event=None):
    # Definiuje funkcję search_place. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        if not self.current_ds:
        # Sprawdza, czy brakuje aktywnego zbioru danych. Wtedy dalsza obsługa mapy może zostać pominięta.
            messagebox.showinfo("Wyszukiwarka", "Najpierw połącz się z PostGIS.")
            # Wywołuje messagebox.showinfo z podanymi argumentami.
            return
            # Kończy funkcję bez wartości wyniku (None).
        query = self.place_var.get().strip()
        # Zapisuje wynik w query. Usuwa wskazane znaki z obu końców tekstu, domyślnie białe znaki.
        if len(query) < 3:
        # Wykonuje blok, gdy len(query) < 3.
            messagebox.showinfo("Wyszukiwarka", "Podaj nazwę miejscowości lub ulicy (minimum 3 znaki).")
            # Wywołuje messagebox.showinfo z podanymi argumentami.
            return
            # Kończy funkcję bez wartości wyniku (None).
        self.place_req += 1
        # Aktualizuje self.place_req z użyciem poprzedniej wartości i 1.
        req = self.place_req
        # Zapisuje wynik w req.
        self.search_btn.config(state="disabled", text="Wyszukiwanie…")
        # Wywołuje self.search_btn.config z podanymi argumentami.
        self._set_status("Wyszukiwanie w OpenStreetMap Nominatim…")
        # Wywołuje self._set_status z podanymi argumentami.
        self._async(self._place_worker, req, query, self.current_ds.bounds)
        # Wywołuje self._async z podanymi argumentami.

    # [NAUKA] Wykonuje etap pracy poza głównym przepływem GUI; wynik jest przekazywany przez mechanizm komunikacji użyty poniżej.
    # Wejście: self, req, query, bounds. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: find_place, self.messages.put, str.
    def _place_worker(self, req, query, bounds):
    # Wykonuje etap pracy poza głównym przepływem GUI; wynik jest przekazywany przez mechanizm komunikacji użyty poniżej.
        try:
        # Rozpoczyna operacje, których błędy przechwyci except.
            results = find_place(query, bounds)
            # Zapisuje wynik w results. Wywołuje find_place z podanymi argumentami.
            self.messages.put(("place_results", req, results, None))
            # Dodaje wiadomość do kolejki do późniejszego odebrania.
        except Exception as exc:
        # Obsługuje wyjątek Exception.
            self.messages.put(("place_results", req, [], str(exc)))
            # Dodaje wiadomość do kolejki do późniejszego odebrania.

    # [NAUKA] Funkcja show_places grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, results. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: tk.Toplevel, dlg.title, dlg.geometry, dlg.configure, tk.Listbox.
    def show_places(self, results):
    # Definiuje funkcję show_places. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        dlg = tk.Toplevel(self.root)
        # Zapisuje wynik w dlg. Wywołuje tk.Toplevel z podanymi argumentami.
        dlg.title("Wybierz wynik wyszukiwania")
        # Wywołuje dlg.title z podanymi argumentami.
        dlg.geometry("670x280")
        # Wywołuje dlg.geometry z podanymi argumentami.
        dlg.configure(bg=PANEL)
        # Zmienia właściwości istniejącego elementu.
        self._label(dlg, "ZNALEZIONE MIEJSCA — kliknij dwukrotnie", 12, bold=True).pack(padx=14,pady=12)
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        lb = tk.Listbox(dlg, bg="#102333", fg=TXT, selectbackground="#246a51",
        # Zapisuje wynik w lb. Wywołuje tk.Listbox z podanymi argumentami.
                        font=("Segoe UI", 10), selectmode="browse")
                        # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. font.
        lb.pack(fill="both", expand=True, padx=12, pady=9)
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        for result in results:
        # Pobiera kolejno elementy z results i podstawia pod result.
            lb.insert(tk.END, result['name'])
            # Wywołuje lb.insert z podanymi argumentami.
        # [NAUKA] Funkcja choose grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Wejście: _.
        # Ważne wywołania w tym bloku: lb.curselection, dlg.destroy, self.goto_place.
        def choose(_=None):
        # Definiuje funkcję choose. Ciało wykona się przy wywołaniu.
            sel = lb.curselection()
            # Zapisuje wynik w sel. Wywołuje lb.curselection z podanymi argumentami.
            if sel:
            # Wykonuje blok, gdy sel.
                dlg.destroy()
                # Usuwa element razem z jego dziećmi.
                self.goto_place(results[sel[0]])
                # Wywołuje self.goto_place z podanymi argumentami.
        lb.bind("<Double-Button-1>", choose)
        # Łączy zdarzenie z funkcją obsługi. Tk poda jej obiekt zdarzenia.
        tk.Button(dlg, text="PRZEJDŹ DO MIEJSCA", command=choose,
        # Wywołuje tk.Button(dlg, text='PRZEJDŹ DO MIEJSCA', command=choose, bg=GREEN, fg='#062016', relief='flat' z podanymi argumentami.
                  bg=GREEN, fg="#062016", relief="flat", pady=8).pack(fill="x", padx=12,pady=9)
                  # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. bg.

    # [NAUKA] Funkcja goto_place grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, result. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: max, self.schedule_render, self.preview, self._schedule_bdot, self._set_status.
    def goto_place(self, result):
    # Definiuje funkcję goto_place. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        self.zoom_goal = None
        # Ustawia self.zoom_goal na brak wartości (None).
        self.center = result['point']
        # Zapisuje wynik w self.center. Pobiera element lub fragment z result według indeksu lub klucza.
        self.scale = max(self.scale, 0.25)
        # Zapisuje wynik w self.scale. Wybiera największą wartość.
        self.selected_id = None
        # Ustawia self.selected_id na brak wartości (None).
        self.schedule_render(0)
        # Zleca ponowne rysowanie mapy z opóźnieniem.
        self.preview()
        # Wywołuje self.preview z podanymi argumentami.
        self._schedule_bdot(360)
        # Wywołuje self._schedule_bdot z podanymi argumentami.
        self._set_status("Znaleziono: " + result['name'][:140])
        # Wywołuje self._set_status z podanymi argumentami.

    # -------------------- Porównanie dwóch heksagonów --------------------
    # [NAUKA] Funkcja start_compare grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.compare_btn.config, self._selection_outline, self._set_status, messagebox.showinfo.
    def start_compare(self):
    # Definiuje funkcję start_compare. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        if not self.current_ds:
        # Sprawdza, czy brakuje aktywnego zbioru danych. Wtedy dalsza obsługa mapy może zostać pominięta.
            messagebox.showinfo("Porównanie", "Najpierw połącz się z bazą.")
            # Wywołuje messagebox.showinfo z podanymi argumentami.
            return
            # Kończy funkcję bez wartości wyniku (None).
        self.compare_ids = []
        # Tworzy listę dla self.compare_ids.
        self.compare_mode = True
        # Ustawia self.compare_mode na wartość logiczną True.
        self.compare_btn.config(text="A → B: kliknij dwie komórki")
        # Wywołuje self.compare_btn.config z podanymi argumentami.
        self._selection_outline()
        # Wywołuje self._selection_outline z podanymi argumentami.
        self._set_status("TRYB PORÓWNYWANIA: kliknij pierwszy heksagon (A).")
        # Wywołuje self._set_status z podanymi argumentami.

    # [NAUKA] Funkcja on_compare_click grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, event. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.select_at, self.start_compare.
    def on_compare_click(self, event):
    # Definiuje funkcję on_compare_click. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        if not self.compare_mode:
        # Wchodzi do bloku, jeśli self.compare_mode jest fałszywe lub puste.
            self.start_compare()
            # Wywołuje self.start_compare z podanymi argumentami.
        self.select_at(event.x, event.y)
        # Wywołuje self.select_at z podanymi argumentami.
        return "break"
        # Kończy funkcję i zwraca 'break'.

    # [NAUKA] Wykonuje etap pracy poza głównym przepływem GUI; wynik jest przekazywany przez mechanizm komunikacji użyty poniżej.
    # Wejście: self, level, table, ids. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.messages.put, closing, len, RuntimeError, open_db.
    def _comparison_worker(self, level, table, ids):
    # Wykonuje etap pracy poza głównym przepływem GUI; wynik jest przekazywany przez mechanizm komunikacji użyty poniżej.
        try:
        # Rozpoczyna operacje, których błędy przechwyci except.
            fields = ["h3_id", "resolution", *self.available_metrics]
            # Tworzy listę dla fields.
            with closing(open_db(self.cfg)) as conn:
            # Otwiera kontekst i zapewnia jego zakończenie także przy błędzie.
                # [NAUKA] Kursor wysyła SQL i odbiera wynik; blok with zamyka kursor po zakończeniu.
                with conn.cursor() as cur:
                # Otwiera kontekst i zapewnia jego zakończenie także przy błędzie.
                    cur.execute(sql.SQL("SELECT {} FROM grid.{} WHERE h3_id = ANY(%s)").format(
                    # Wysyła przygotowane polecenie SQL do PostgreSQL.
                        sql.SQL(",").join(map(sql.Identifier, fields)),sql.Identifier(table)), (list(ids),))
                        # Dalsza część wyrażenia lub tekstu w _comparison_worker.
                    rows = {str(row[0]): row for row in cur.fetchall()}
                    # Zapisuje wynik w rows. Przetwarza elementy w pętli zapisanej wewnątrz wyrażenia. Warunek if ogranicza wybór, jeśli występuje.
            if len(rows) != 2:
            # Wykonuje blok, gdy len(rows) != 2.
                raise RuntimeError("Nie znaleziono obu heksagonów w tabeli agregacji.")
                # Zgłasza wyjątek i przerywa normalny przebieg.
            self.messages.put(("comparison",level,ids,fields,rows,None))
            # Dodaje wiadomość do kolejki do późniejszego odebrania.
        except Exception as exc:
        # Obsługuje wyjątek Exception.
            self.messages.put(("comparison",level,ids,None,None,str(exc)))
            # Dodaje wiadomość do kolejki do późniejszego odebrania.

    # [NAUKA] Funkcja show_comparison grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, ids, fields, rows. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.compare_btn.config, tk.Toplevel, dlg.title, dlg.geometry, dlg.configure.
    def show_comparison(self, ids, fields, rows):
    # Definiuje funkcję show_comparison. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        self.compare_btn.config(text="⇄  PORÓWNAJ DWA HEKSAGONY")
        # Wywołuje self.compare_btn.config z podanymi argumentami.
        dlg = tk.Toplevel(self.root)
        # Zapisuje wynik w dlg. Wywołuje tk.Toplevel z podanymi argumentami.
        dlg.title(f"Porównanie heksagonów H3 {self.active_level}")
        # Wywołuje dlg.title z podanymi argumentami.
        dlg.geometry("1180x650")
        # Wywołuje dlg.geometry z podanymi argumentami.
        dlg.configure(bg=PANEL)
        # Zmienia właściwości istniejącego elementu.
        self._label(dlg, "PORÓWNANIE OBSZARÓW — wszystkie 64 agregacje BDOT10K", 13, bold=True).pack(anchor="w",padx=15,pady=13)
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        self._label(dlg, f"A: {ids[0]}     B: {ids[1]}     •    różnica = B − A", 10, MUTED).pack(anchor="w",padx=15)
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        frame=tk.Frame(dlg,bg=PANEL)
        # Zapisuje wynik w frame. Grupuje elementy interfejsu w jednym kontenerze.
        frame.pack(fill="both",expand=True,padx=12,pady=12)
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        tree=ttk.Treeview(frame,columns=("a","b","diff"),show="tree headings")
        # Zapisuje wynik w tree. Wywołuje ttk.Treeview z podanymi argumentami.
        tree.heading("#0",text="Atrybut BDOT10K")
        # Wywołuje tree.heading z podanymi argumentami.
        tree.heading("a",text="Obszar A")
        # Wywołuje tree.heading z podanymi argumentami.
        tree.heading("b",text="Obszar B")
        # Wywołuje tree.heading z podanymi argumentami.
        tree.heading("diff",text="Różnica (B − A)")
        # Wywołuje tree.heading z podanymi argumentami.
        tree.column("#0",width=600,stretch=True)
        # Wywołuje tree.column z podanymi argumentami.
        for c in ("a","b","diff"):
        # Pobiera kolejno elementy z ('a', 'b', 'diff') i podstawia pod c.
            tree.column(c,width=150,anchor="e")
            # Wywołuje tree.column z podanymi argumentami.
        sb=ttk.Scrollbar(frame,command=tree.yview)
        # Zapisuje wynik w sb. Wywołuje ttk.Scrollbar z podanymi argumentami.
        tree.configure(yscrollcommand=sb.set)
        # Zmienia właściwości istniejącego elementu.
        tree.pack(side="left",fill="both",expand=True)
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        sb.pack(side="right",fill="y")
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        for index, col in enumerate(fields):
        # Pobiera kolejno elementy z enumerate(fields) i podstawia pod (index, col).
            va,vb=rows[ids[0]][index],rows[ids[1]][index]
            # Tworzy krotkę dla (va, vb).
            diff=(float(vb or 0)-float(va or 0)) if index>1 else None
            # Zapisuje wynik w diff. Wybiera pierwszą wartość, gdy zachodzi index > 1, w przeciwnym razie drugą.
            tree.insert("","end",text=attribute_label(col,not self.simple_mode),
            # Wywołuje tree.insert z podanymi argumentami.
                 values=(fmt(va),fmt(vb),fmt(diff)))
                 # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. values.
        self._set_status("Porównano dwie komórki H3.")
        # Wywołuje self._set_status z podanymi argumentami.

    # -------------------- Podpowiedzi przy kursorze --------------------
    # [NAUKA] Funkcja hide_hover grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, _event. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.canvas.delete, self.root.after_cancel.
    def hide_hover(self, _event=None):
    # Definiuje funkcję hide_hover. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        if self.hover_job is not None:
        # Wykonuje blok, gdy self.hover_job is not None.
            self.root.after_cancel(self.hover_job)
            # Anuluje wcześniej zaplanowane wywołanie.
            self.hover_job = None
            # Ustawia self.hover_job na brak wartości (None).
        self.canvas.delete("hover_tip")
        # Wywołuje self.canvas.delete z podanymi argumentami.

    # [NAUKA] Funkcja on_hover grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, event. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.hide_hover, self.root.after, self._show_hover.
    def on_hover(self, event):
    # Definiuje funkcję on_hover. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        if self.drag_start or self.zoom_goal or not self.current_ds:
        # Wykonuje blok, gdy self.drag_start or self.zoom_goal or (not self.current_ds).
            self.hide_hover()
            # Wywołuje self.hide_hover z podanymi argumentami.
            return
            # Kończy funkcję bez wartości wyniku (None).
        self.hide_hover()
        # Wywołuje self.hide_hover z podanymi argumentami.
        x, y = event.x, event.y
        # Tworzy krotkę dla (x, y).
        self.hover_job = self.root.after(200,lambda: self._show_hover(x,y))
        # Zapisuje wynik w self.hover_job. Planuje wywołanie w pętli Tk po podanym czasie w milisekundach.

    # [NAUKA] Funkcja _show_hover grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, x, y. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self._canvas_size, self.canvas.create_text, self.canvas.bbox, self.bdot_var.get, hover_feature.
    def _show_hover(self,x,y):
    # Definiuje funkcję _show_hover. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        self.hover_job = None
        # Ustawia self.hover_job na brak wartości (None).
        if not self.current_ds or self.drag_start or self.zoom_goal:
        # Wykonuje blok, gdy not self.current_ds or self.drag_start or self.zoom_goal.
            return
            # Kończy funkcję bez wartości wyniku (None).
        w,h=self._canvas_size()
        # Zapisuje wynik w (w, h). Wywołuje self._canvas_size z podanymi argumentami.
        px=self.center[0]+(x-w/2)/self.scale
        # Zapisuje wynik w px. Oblicza self.center[0] + (x - w / 2) / self.scale.
        py=self.center[1]-(y-h/2)/self.scale
        # Zapisuje wynik w py. Oblicza self.center[1] - (y - h / 2) / self.scale.
        text=''
        # Ustawia text na pusty tekst.
        if self.bdot_var.get() and self.bdot_features and self.scale >= MIN_DETAIL_SCALE:
        # Wykonuje blok, gdy self.bdot_var.get() and self.bdot_features and (self.scale >= MIN_DETAIL_SCALE).
            obj=hover_feature(self.bdot_features,px,py,5/self.scale)
            # Zapisuje wynik w obj. Wywołuje hover_feature z podanymi argumentami.
            if obj:
            # Wykonuje blok, gdy obj.
                text=code_label(obj.layer,not self.simple_mode)
                # Zapisuje wynik w text. Wywołuje code_label z podanymi argumentami.
        if not text and self.show_h3.get():
        # Wykonuje blok, gdy not text and self.show_h3.get().
            for feat in self.current_ds.nearby((px,py,px,py)):
            # Pobiera kolejno elementy z self.current_ds.nearby((px, py, px, py)) i podstawia pod feat.
                if contains_point(feat,px,py):
                # Wykonuje blok, gdy contains_point(feat, px, py).
                    v=self.current_ds.metrics[self.active_metric].get(feat.h3_id,0)
                    # Zapisuje wynik w v. Odczytuje wartość z obiektu. W słowniku drugi argument jest wartością zastępczą.
                    text=f"H3 {self.active_level}  |  {metric_label(self.active_metric,not self.simple_mode)}: {fmt(v)}"
                    # Zapisuje wynik w text. Wstawia aktualne wartości do tekstu w miejscach oznaczonych klamrami.
                    if not self.simple_mode:
                    # Wchodzi do bloku, jeśli self.simple_mode jest fałszywe lub puste.
                        text+=f"  |  ID {feat.h3_id}"
                        # Aktualizuje text z użyciem poprzedniej wartości i f'  |  ID {feat.h3_id}'.
                    break
                    # Wychodzi z najbliższej pętli.
        if not text:
        # Wchodzi do bloku, jeśli text jest fałszywe lub puste.
            return
            # Kończy funkcję bez wartości wyniku (None).
        # Dymek nie może być poza widokiem mapy.
        text=text[:120]
        # Zapisuje wynik w text. Pobiera element lub fragment z text według indeksu lub klucza.
        tx,ty=min(x+18,max(10,w-400)), min(y+18,max(10,h-45))
        # Tworzy krotkę dla (tx, ty).
        font=("Segoe UI", 9)
        # Tworzy krotkę dla font.
        tid=self.canvas.create_text(tx+9,ty+8,text=text,anchor="nw",font=font,
        # Zapisuje wynik w tid. Rysuje napis na płótnie i zwraca jego identyfikator.
                                    fill=TXT,tags="hover_tip",width=min(460,w-35))
                                    # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. fill.
        rect=self.canvas.bbox(tid)
        # Zapisuje wynik w rect. Wyznacza prostokąt obejmujący wskazany element.
        if rect:
        # Wykonuje blok, gdy rect.
            bgid=self.canvas.create_rectangle(rect[0]-7,rect[1]-4,rect[2]+7,rect[3]+4,
            # Zapisuje wynik w bgid. Wywołuje self.canvas.create_rectangle z podanymi argumentami.
                       fill="#102b33",outline=GREEN,width=1,tags="hover_tip")
                       # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. fill.
            self.canvas.tag_lower(bgid,tid)
            # Przenosi element pod inny obiekt na płótnie.

# [NAUKA] Tworzy główne okno Tkinter, pokazuje logowanie i uruchamia pętlę zdarzeń mainloop.
# Ważne wywołania w tym bloku: tk.Tk, LoginView, root.mainloop, GISApp.
def main():
# Tworzy główne okno Tkinter, pokazuje logowanie i uruchamia pętlę zdarzeń mainloop.
    root = tk.Tk()
    # Tworzy główne okno i interpreter Tk.
    from gis_app import GISApp
    # Udostępnia GISApp z modułu gis_app.
    LoginView(root, lambda mode: GISApp(root, mode))
    # Pokazuje formularz. Lambda utworzy GISApp dopiero po udanym logowaniu i przekaże wybrany tryb.
    # [NAUKA] Główna pętla obsługuje kliknięcia, odświeżanie i callbacki; działa do zamknięcia aplikacji.
    root.mainloop()
    # Czeka na zdarzenia i wywołuje ich obsługę aż do zamknięcia okna.


# [NAUKA] Kod uruchomi się tutaj tylko przy bezpośrednim wykonaniu pliku, nie przy jego zwykłym imporcie.
if __name__ == "__main__":
# Przy bezpośrednim uruchomieniu warunek jest prawdziwy. Import modułu nie otworzy drugiego okna.
    main()
    # Rozpoczyna tworzenie okna aplikacji.
