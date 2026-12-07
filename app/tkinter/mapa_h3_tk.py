"""PSIP: interaktywna mapa agregacji H3/BDOT10k w Tkinter.

Dane pozostaja w PostGIS. Wymaga: pillow, psycopg2-binary.
Uruchom z katalogu projektu za pomoca URUCHOM_MAPE_H3.bat.
"""
from __future__ import annotations

import csv
from contextlib import closing
import json
import math
import queue
import threading
import tkinter as tk
from dataclasses import dataclass, field
from collections import defaultdict
from functools import partial
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

try:
    import psycopg2
    from psycopg2 import sql
    from PIL import Image, ImageDraw, ImageTk
except ImportError as exc:
    raise SystemExit(
        "Brak bibliotek. Uruchom URUCHOM_MAPE_H3.bat lub wpisz: "
        "py -3 -m pip install pillow psycopg2-binary reportlab"
    ) from exc

from osm_tiles import OSMTiles, OSM_ATTRIBUTION, ORTHO_TILE_URL, ORTHO_ATTRIBUTION
from eksport_h3 import prepare_export_image, export_pdf, fmt_num
from bdot_overlay import (list_layers, load_features, viewport_bounds, bounds_contains,
                          draw_bdot, get_objects_at, MIN_DETAIL_SCALE, hover_feature)
from bdot_names import code_label, metric_label, attribute_label, preset_layers, group_of
from miejsce_search import find_place
from iop_ui import LoginView, iop_color, SIMPLE_METRICS, display_value


APP_TITLE = "PSIP | H3 / BDOT10k — powiat miński [v5 • IOP v2]"
BG = "#0c1621"
PANEL = "#142231"
EDGE = "#314355"
TXT = "#eff7fa"
MUTED = "#9eb2c4"
GREEN = "#2ed77e"
GREEN_HOVER = "#23b768"
MAP_BG = "#091824"
TABLES = {"R7": "iop_v2_r7", "R8": "iop_v2_r8", "R9": "iop_v2_r9"}
RESOLUTION_COUNTS = {"R7": 302, "R8": 1885, "R9": 12460}


# [NAUKA] Funkcja fmt grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: value.
# Ważne wywołania w tym bloku: isinstance, str, f'{value:,.2f}'.replace(',', ' ').replace, int, f'{int(value):,}'.replace.
def fmt(value):
    if value is None:
        return "—"
    if isinstance(value, (int, float)):
        if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
            return "—"
        if value == int(value):
            return f"{int(value):,}".replace(",", " ")
        return f"{value:,.2f}".replace(",", " ").replace(".", ",")
    return str(value)


# [NAUKA] Funkcja metric_display grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: name.
# Ważne wywołania w tym bloku: name.startswith, metric_label.
def metric_display(name):
    if name.startswith("area_"):
        return metric_label(name)
    if name.startswith("length_"):
        return metric_label(name)
    if name.startswith("count_"):
        return metric_label(name)
    return name


# [NAUKA] Funkcja metric_units grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: name.
# Ważne wywołania w tym bloku: name.endswith, name.startswith.
def metric_units(name):
    if name == "iop_offroad": return "wskaźnik"
    if name.endswith("km_km2"): return "km/km²"
    if name.startswith("fraction_") or name == "unknown_fraction": return "udział 0–1"
    return "m²" if name.startswith("area_") else "m" if name.startswith("length_") else "szt."


# [NAUKA] Cel funkcji opisuje także poniższy docstring. Funkcja realizuje operację get_polygons.
# Wejście: geojson.
# Ważne wywołania w tym bloku: json.loads, geom.get.
def get_polygons(geojson):
    """Zamienia GeoJSON Polygon/MultiPolygon na listę wielokątów z pierścieniami."""
    if not geojson:
        return []
    geom = json.loads(geojson)
    coords = geom.get("coordinates", [])
    typ = geom.get("type")
    if typ == "Polygon":
        return [coords]
    if typ == "MultiPolygon":
        return coords
    return []


# [NAUKA] Funkcja geometry_bbox grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: polygons.
# Ważne wywołania w tym bloku: float, min, max.
def geometry_bbox(polygons):
    minx = miny = float("inf")
    maxx = maxy = float("-inf")
    for poly in polygons:
        for ring in poly:
            for point in ring:
                x, y = point[:2]
                minx, miny = min(minx, x), min(miny, y)
                maxx, maxy = max(maxx, x), max(maxy, y)
    return minx, miny, maxx, maxy


# [NAUKA] Funkcja in_ring grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: x, y, ring.
# Ważne wywołania w tym bloku: len, range.
def in_ring(x, y, ring):
    inside = False
    n = len(ring)
    for i in range(n):
        x1, y1 = ring[i - 1][:2]
        x2, y2 = ring[i][:2]
        if (y1 > y) != (y2 > y):
            cross_x = (x2 - x1) * (y - y1) / (y2 - y1) + x1
            if x < cross_x:
                inside = not inside
    return inside


# [NAUKA] Funkcja contains_point grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: feat, x, y.
# Ważne wywołania w tym bloku: in_ring, any.
def contains_point(feat, x, y):
    bx0, by0, bx1, by1 = feat.bbox
    if not (bx0 <= x <= bx1 and by0 <= y <= by1):
        return False
    for poly in feat.polygons:
        if poly and in_ring(x, y, poly[0]) and not any(in_ring(x, y, hole) for hole in poly[1:]):
            return True
    return False


@dataclass
class Feature:
    h3_id: str
    polygons: list
    bbox: tuple


@dataclass
class Dataset:
    table: str
    features: list[Feature]
    bounds: tuple
    metrics: dict[str, dict[str, float]] = field(default_factory=dict)
    lookup: dict[str, Feature] = field(default_factory=dict)
    spatial: dict[tuple[int, int], list[int]] = field(default_factory=dict)
    spatial_step: float = 5500.0

    # [NAUKA] Cel funkcji opisuje także poniższy docstring. Funkcja realizuje operację nearby.
    # Wejście: self, bounds. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: set, range, int, math.floor, self.spatial.get.
    def nearby(self, bounds):
        """Wyłącznie komórki H3 przecinające bieżące okno, zamiast 12 460 na klatkę."""
        x0, y0, x1, y1 = bounds
        k = self.spatial_step
        xa, xb = int(math.floor(x0/k)), int(math.floor(x1/k))
        ya, yb = int(math.floor(y0/k)), int(math.floor(y1/k))
        if (xb-xa+1)*(yb-ya+1) > 3000:
            return self.features
        seen = set()
        ids = []
        for gx in range(xa, xb+1):
            for gy in range(ya, yb+1):
                for fid in self.spatial.get((gx, gy), ()):
                    if fid not in seen:
                        ids.append(fid)
                        seen.add(fid)
        return (self.features[i] for i in ids)


# [NAUKA] Otwiera lokalne połączenie do PostGIS w trybie tylko do odczytu, z limitami czasu zapytań.
# Wejście: cfg.
# Ważne wywołania w tym bloku: psycopg2.connect, local_db_host.
def open_db(cfg):
    from local_policy import local_db_host
    return psycopg2.connect(
        host=local_db_host(cfg["host"]), port=cfg["port"], dbname=cfg["dbname"],
        user=cfg["user"], password=cfg["password"],
        connect_timeout=8, application_name="PSIP_Tkinter_H3",
        options="-c default_transaction_read_only=on -c statement_timeout=30000",
    )


# [NAUKA] Wczytuje geometrię i metrykę komórek z PostGIS, przygotowując dane do rysowania mapy.
# Wejście: cfg, table, metric.
# Ważne wywołania w tym bloku: float, Dataset, defaultdict, enumerate, dict.
def load_geometry(cfg, table, metric):
    with closing(open_db(cfg)) as conn:
        # [NAUKA] Kursor wysyła SQL i odbiera wynik; blok with zamyka kursor po zakończeniu.
        with conn.cursor() as cur:
            cur.execute(sql.SQL(
                'SELECT h3_id, {}, ST_AsGeoJSON(geom, 2) FROM grid.{} ORDER BY h3_id'
            ).format(sql.Identifier(metric), sql.Identifier(table)))
            rows = cur.fetchall()
    features = []
    values = {}
    minx = miny = float("inf")
    maxx = maxy = float("-inf")
    for h3_id, value, geojson in rows:
        polygons = get_polygons(geojson)
        if not polygons:
            continue
        bounds = geometry_bbox(polygons)
        if not all(map(math.isfinite, bounds)):
            continue
        feat = Feature(str(h3_id), polygons, bounds)
        features.append(feat)
        values[feat.h3_id] = float(value or 0)
        minx, miny = min(minx, bounds[0]), min(miny, bounds[1])
        maxx, maxy = max(maxx, bounds[2]), max(maxy, bounds[3])
    if not features:
        raise RuntimeError(f"Tabela grid.{table} nie zawiera geometrii.")
    ds = Dataset(table, features, (minx, miny, maxx, maxy))
    ds.lookup = {f.h3_id: f for f in features}
    buckets = defaultdict(list)
    step = ds.spatial_step
    for i, item in enumerate(features):
        a, b, c, d = item.bbox
        for gx in range(math.floor(a / step), math.floor(c / step)+1):
            for gy in range(math.floor(b / step), math.floor(d / step)+1):
                buckets[(gx, gy)].append(i)
    ds.spatial = dict(buckets)
    ds.metrics[metric] = values
    return ds


# [NAUKA] Pobiera wartości wybranej metryki z bazy dla już znanej geometrii.
# Wejście: cfg, table, metric.
# Ważne wywołania w tym bloku: closing, open_db, conn.cursor, cur.execute, sql.SQL('SELECT h3_id, {} FROM grid.{}').format.
def load_values(cfg, table, metric):
    with closing(open_db(cfg)) as conn:
        # [NAUKA] Kursor wysyła SQL i odbiera wynik; blok with zamyka kursor po zakończeniu.
        with conn.cursor() as cur:
            cur.execute(sql.SQL('SELECT h3_id, {} FROM grid.{}').format(
                sql.Identifier(metric), sql.Identifier(table)))
            return {str(a): float(b or 0) for a, b in cur.fetchall()}


# [NAUKA] Funkcja interpolate_color grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: v, maxval.
# Ważne wywołania w tym bloku: min, tuple, int, math.log1p, len.
def interpolate_color(v, maxval):
    if v <= 0:
        return (28, 48, 64)
    t = min(1.0, math.log1p(v) / math.log1p(max(1, maxval)))
    stops = ((29, 84, 86), (24, 148, 112), (48, 207, 123), (210, 247, 106))
    scaled = t * (len(stops) - 1)
    i = min(int(scaled), len(stops) - 2)
    a, b = stops[i], stops[i + 1]
    frac = scaled - i
    return tuple(int(a[c] * (1 - frac) + b[c] * frac) for c in range(3))


# [NAUKA] Rysuje geometrię H3 i kolory metryki na obrazie Pillow. Obraz trafia następnie do widżetu mapy.
# Wejście: ds, metric, center, scale, size, osm, show_osm, overlay_alpha, request_tiles, tile_zoom, bdot_features, show_h3, transparent, color_fn.
# Ważne wywołania w tym bloku: bool, max, Image.new, ImageDraw.Draw, ds.nearby.
def draw_map(ds, metric, center, scale, size, osm=None, show_osm=False,
             overlay_alpha=175, request_tiles=True, tile_zoom=None,
             bdot_features=(), show_h3=True, transparent=False, color_fn=None):
    """Draw current EPSG:3857 viewport; load only OSM tiles currently visible."""
    w, h = size
    w, h = max(w, 16), max(h, 16)
    cx, cy = center
    use_osm = bool(show_osm and osm is not None)
    use_overlay = use_osm or transparent
    if use_overlay:
        img = osm.compose(center, scale, (w, h),
                          allow_network=request_tiles, zoom_override=tile_zoom) if use_osm else None
        # Draw a translucent vector H3 layer over the OSM street map.
        overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)
    else:
        img = Image.new("RGB", (w, h), MAP_BG)
        draw = ImageDraw.Draw(img)
    values = ds.metrics[metric]
    maxval = max((v for v in values.values() if math.isfinite(v)), default=0)
    x0, x1 = cx - w / (2 * scale), cx + w / (2 * scale)
    y0, y1 = cy - h / (2 * scale), cy + h / (2 * scale)
    visible = 0
    for f in ds.nearby((x0, y0, x1, y1)) if show_h3 else ():
        fx0, fy0, fx1, fy1 = f.bbox
        if fx1 < x0 or fx0 > x1 or fy1 < y0 or fy0 > y1:
            continue
        visible += 1
        value = values.get(f.h3_id, 0)
        fill = color_fn(value) if color_fn else iop_color(value) if metric == "iop_offroad" else interpolate_color(value, maxval)
        if use_overlay:
            # Null values are gray rather than black; high values are vivid green.
            color = (*fill, overlay_alpha) if color_fn or metric == "iop_offroad" or value > 0 else (105, 119, 128, max(45, overlay_alpha - 55))
            border = (32, 55, 63, min(230, overlay_alpha + 30))
        else:
            color = fill
            border = (13, 37, 44)
        for poly in f.polygons:
            if not poly:
                continue
            outer = [((p[0] - cx) * scale + w / 2, (cy - p[1]) * scale + h / 2)
                     for p in poly[0]]
            if len(outer) >= 3:
                draw.polygon(outer, fill=color)
                if max(fx1 - fx0, fy1 - fy0) * scale > 7:
                    draw.line(outer + outer[:1], fill=border, width=1)
            for hole in poly[1:]:
                hole_px = [((p[0] - cx) * scale + w / 2, (cy - p[1]) * scale + h / 2)
                           for p in hole]
                if len(hole_px) >= 3:
                    draw.polygon(hole_px, fill=(0, 0, 0, 0) if use_overlay else MAP_BG)
    if transparent:
        img = overlay
    elif use_osm:
        img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
    if bdot_features:
        img = draw_bdot(img, bdot_features, center, scale, (w, h))
    return img, visible, maxval


class H3App:
    # [NAUKA] Inicjalizuje obiekt: zapisuje stan, tworzy potrzebne elementy i rejestruje obsługę zdarzeń.
    # Wejście: self, root, mode. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: root.title, root.geometry, root.minsize, root.configure, queue.Queue.
    def __init__(self, root, mode="Prosty"):
        self.root = root
        root.title(APP_TITLE)
        root.geometry("1430x880")
        root.minsize(990, 650)
        root.configure(bg=BG)
        self.messages = queue.Queue()
        self.datasets = {}
        self.available_metrics = []
        self.metric_labels = {}
        self.connected = False
        self.cfg = None
        self.active_level = "R7"
        self.active_metric = None
        self.current_ds = None
        self.center = (0.0, 0.0)
        self.scale = 1.0
        self.fit_done = False
        self.load_version = 0
        self.render_version = 0
        self.render_busy = False
        self.preview_source = None
        self.preview_small = None
        self.preview_busy = False
        self.preview_epoch = 0
        self.vector_cache = None
        self.tile_dirty = False
        self.preview_last = 0.0
        self.simple_mode = mode == "Prosty"
        self.initial_mode = mode
        self.show_h3 = tk.BooleanVar(value=True)
        self.compare_mode = False
        self.compare_ids = []
        self.hover_job = None
        self.hover_coords = None
        self.tooltip_id = None
        self.tooltip_bg = None
        self.place_req = 0
        self.search_entries = []
        self.photo = None
        self.image_item = None
        self.render_after_id = None
        self.drag_start = None
        self.drag_distance = 0
        self.selected_id = None
        self.selection_lines = []
        self.table_window = None
        self.table_rows = []
        self.table_page = 0
        self.table_page_size = 100
        self.table_req = 0
        self.backgrounds = {
            "Zwykła mapa": OSMTiles(lambda: self.messages.put(("osm_tile",))),
            "Ortofotomapa": OSMTiles(lambda: self.messages.put(("osm_tile",)),
                cache_dir=Path.home() / ".psip_h3" / "geoportal_orto_tiles",
                base_url=ORTHO_TILE_URL, attribution=ORTHO_ATTRIBUTION),
        }
        self.osm_tiles = self.backgrounds["Zwykła mapa"]
        self.zoom_goal = None
        self.zoom_after = None
        self.preview_after = None
        self.preview_shown = False
        self.bdot_kinds = {}
        self.bdot_selected = set()
        self.bdot_features = ()
        self.bdot_bounds = None
        self.bdot_cache_selection = ()
        self.bdot_busy = False
        self.bdot_version = 0
        self.bdot_after = None
        self.bdot_limit_reached = 0
        self.bdot_layers_window = None
        self.bdot_objects_window = None
        self._build_ui()
        self.on_mode_changed()
        root.after(150, self.connect)
        root.after(70, self._poll)
        root.protocol("WM_DELETE_WINDOW", self._close)

    # [NAUKA] Funkcja _label grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, parent, text, size, color, bold. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: tk.Label, parent.cget.
    def _label(self, parent, text, size=10, color=TXT, bold=False, **kwargs):
        return tk.Label(parent, text=text, bg=parent.cget("bg"), fg=color,
                        font=("Segoe UI", size, "bold" if bold else "normal"), **kwargs)

    # [NAUKA] Funkcja _build_ui grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: tk.Frame, header.pack, tk.StringVar, ttk.Combobox, self.mode_select.pack.
    def _build_ui(self):
        header = tk.Frame(self.root, bg=BG, padx=22, pady=15)
        header.pack(fill="x")
        self._label(header, "⬡  PSIP  /  H3 + BDOT10K", 18, bold=True).pack(side="left")
        self._label(header, "  POWIAT MIŃSKI   •   EPSG:3857", 10, MUTED).pack(side="left", padx=12)
        self.mode_var = tk.StringVar(value=self.initial_mode)
        self.mode_select = ttk.Combobox(header, textvariable=self.mode_var,
                           values=["Prosty", "Profesjonalny"], state="readonly", width=17)
        self.mode_select.pack(side="right", padx=(8, 0))
        self.mode_select.bind("<<ComboboxSelected>>", self.on_mode_changed)
        self._label(header, "TRYB:", 9, GREEN, bold=True).pack(side="right")

        outer = tk.Frame(self.root, bg=BG)
        outer.pack(fill="both", expand=True, padx=15, pady=(0, 13))
        sidebar = tk.Frame(outer, bg=PANEL, width=325)
        sidebar.pack(side="left", fill="y", padx=(0, 11))
        sidebar.pack_propagate(False)
        sidebar_canvas = tk.Canvas(sidebar, bg=PANEL, highlightthickness=0,
                                   borderwidth=0)
        sidebar_scroll = ttk.Scrollbar(sidebar, orient="vertical", command=sidebar_canvas.yview)
        sidebar_canvas.configure(yscrollcommand=sidebar_scroll.set)
        sidebar_scroll.pack(side="right", fill="y")
        sidebar_canvas.pack(side="left", fill="both", expand=True)
        controls = tk.Frame(sidebar_canvas, bg=PANEL, padx=17, pady=17)
        window_id = sidebar_canvas.create_window((0, 0), anchor="nw", window=controls)
        controls.bind("<Configure>", lambda _e: sidebar_canvas.configure(scrollregion=sidebar_canvas.bbox("all")))
        sidebar_canvas.bind("<Configure>", lambda e: sidebar_canvas.itemconfig(window_id, width=e.width))

        # [NAUKA] Funkcja scroll_sidebar grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Wejście: e.
        # Ważne wywołania w tym bloku: sidebar_canvas.yview_scroll.
        def scroll_sidebar(e):
            sidebar_canvas.yview_scroll(-1 if e.delta > 0 else 1, "units")
        # Capture scroll only when pointer is above the side panel (not the map).
        sidebar.bind("<Enter>", lambda _e: sidebar_canvas.bind_all("<MouseWheel>", scroll_sidebar))
        sidebar.bind("<Leave>", lambda _e: sidebar_canvas.unbind_all("<MouseWheel>"))

        self._label(controls, "ŹRÓDŁO DANYCH • TYLKO ODCZYT", 10, bold=True).pack(anchor="w")
        self.env_var = tk.StringVar(value="test • 5444")
        self.env_box = ttk.Combobox(controls, textvariable=self.env_var,
            values=["test • 5444", "qa • 5446", "main • 5447"], state="readonly")
        self.env_box.pack(fill="x", pady=8)
        self.env_box.bind("<<ComboboxSelected>>", self.change_environment)
        self.connection_panel = tk.Frame(controls, bg=PANEL)
        self.connection_panel.pack(fill="x")
        self._label(self.connection_panel, "POŁĄCZENIE Z POSTGIS", 11, bold=True).pack(anchor="w", pady=(0, 9))
        fields = (("host", "Serwer", "localhost"), ("port", "Port", "5444"),
                  ("dbname", "Baza danych", "psip"), ("user", "Login", "psip"),
                  ("password", "Hasło", "psip"))
        self.vars = {}
        for key, title, val in fields:
            self._label(self.connection_panel, title, 9, MUTED).pack(anchor="w", pady=(6, 2))
            var = tk.StringVar(value=val)
            self.vars[key] = var
            ent = tk.Entry(self.connection_panel, textvariable=var, font=("Segoe UI", 11),
                           bg="#0c1b28", fg=TXT, insertbackground=TXT,
                           relief="flat", highlightthickness=1,
                           highlightbackground=EDGE, highlightcolor=GREEN,
                           show="●" if key == "password" else "")
            ent.pack(fill="x", ipady=6)

        self.btn_connect = tk.Button(controls, text="▶  URUCHOM MAPĘ", bg=GREEN,
                                     activebackground=GREEN_HOVER, fg="#062016",
                                     activeforeground="#062016", relief="flat", cursor="hand2",
                                     font=("Segoe UI", 12, "bold"), pady=12,
                                     command=self.connect)
        self.btn_connect.pack(fill="x", pady=(20, 10))

        self._label(controls, "SZUKAJ MIEJSCOWOŚCI LUB ADRESU", 10, bold=True).pack(anchor="w", pady=(9, 6))
        self.place_var = tk.StringVar()
        self.place_input = tk.Entry(controls, textvariable=self.place_var, font=("Segoe UI", 10),
                  bg="#0c1b28", fg=TXT, insertbackground=TXT, relief="flat")
        self.place_input.pack(fill="x", ipady=7)
        self.place_input.bind("<Return>", self.search_place)
        self.search_btn = tk.Button(controls, text="⌕  Znajdź na mapie", command=self.search_place,
                         bg="#264152", fg=TXT, relief="flat", pady=7)
        self.search_btn.pack(fill="x", pady=(4, 9))

        self._label(controls, "ROZDZIELCZOŚĆ H3", 10, bold=True).pack(anchor="w", pady=(6, 8))
        self.level_var = tk.StringVar(value="R7")
        radios = tk.Frame(controls, bg=PANEL)
        radios.pack(fill="x")
        for key in TABLES:
            rb = tk.Radiobutton(radios, text=key, value=key, variable=self.level_var,
                                command=self.change_dataset, indicatoron=False,
                                font=("Segoe UI", 11, "bold"),
                                bg="#253647", activebackground="#345467",
                                fg=TXT, activeforeground=TXT, selectcolor="#16754c",
                                relief="flat", borderwidth=0, pady=8)
            rb.pack(side="left", fill="x", expand=True, padx=2)

        self._label(controls, "ATRYBUT DO KOLOROWANIA", 10, bold=True).pack(anchor="w", pady=(22, 7))
        self.metric_var = tk.StringVar()
        self.metric_box = ttk.Combobox(controls, textvariable=self.metric_var,
                                        values=[], state="readonly", height=18)
        self.metric_box.pack(fill="x", ipady=4)
        self.metric_box.bind("<<ComboboxSelected>>", self.change_metric)
        self._label(controls, "IOP v2 • drogi • bariery • pokrycie terenu", 9, MUTED).pack(anchor="w", pady=(6, 12))

        self.btn_fit = tk.Button(controls, text="⌖  Dopasuj mapę", command=self.fit_map,
                                 bg="#264152", fg=TXT, activebackground="#355d70",
                                 relief="flat", font=("Segoe UI", 10), pady=7)
        self.btn_fit.pack(fill="x", pady=(5, 7))
        self.btn_table = tk.Button(controls, text="▦  Pełna tabela atrybutów", command=self.open_table,
                                   bg="#264152", fg=TXT, activebackground="#355d70",
                                   relief="flat", font=("Segoe UI", 10), pady=7)
        self.btn_table.pack(fill="x", pady=(0, 7))
        self.btn_export = tk.Button(controls, text="↓  Eksport CSV (wszystkie pola)", command=self.export_csv,
                                    bg="#264152", fg=TXT, activebackground="#355d70",
                                    relief="flat", font=("Segoe UI", 10), pady=7)
        self.btn_export.pack(fill="x")
        self.compare_btn = tk.Button(controls, text="⇄  PORÓWNAJ DWA HEKSAGONY",
               command=self.start_compare, bg="#236b5c", fg=TXT, relief="flat",
               font=("Segoe UI", 10, "bold"), pady=9)
        self.compare_btn.pack(fill="x", pady=(10, 2))
        self._label(controls, "Po włączeniu kliknij komórkę A, a potem B.", 8, MUTED).pack(anchor="w")

        self._label(controls, "OBIEKTY BDOT10K", 10, bold=True).pack(anchor="w", pady=(15, 5))
        self.bdot_var = tk.BooleanVar(value=True)
        tk.Checkbutton(controls, text="Wyświetl oryginalne obiekty BDOT",
                       variable=self.bdot_var, command=self._on_bdot_changed,
                       bg=PANEL, fg=TXT, selectcolor="#253647", activebackground=PANEL,
                       activeforeground=TXT, font=("Segoe UI", 9)).pack(anchor="w")
        self.bdot_btn = tk.Button(controls, text="▤  Warstwy BDOT10K (64 klasy)",
                                  command=self.open_bdot_layers,
                                  bg="#335069", fg=TXT, relief="flat",
                                  activebackground="#456780", font=("Segoe UI", 10), pady=7)
        self.bdot_btn.pack(fill="x", pady=(5, 2))
        self._label(controls, "SZYBKIE WARSTWY (WŁ./WYŁ.)", 8, MUTED).pack(anchor="w", pady=(10,4))
        self.quick_vars = {}
        for title in ("Budynki", "Drogi i kolej", "Wody", "Lasy i teren"):
            bv = tk.BooleanVar(value=title in ("Budynki", "Drogi i kolej", "Wody"))
            self.quick_vars[title] = bv
            tk.Checkbutton(controls, text=title, variable=bv,
                    command=lambda n=title: self.toggle_quick_layer(n),
                    bg=PANEL, fg=TXT, activebackground=PANEL, activeforeground=TXT,
                    selectcolor="#253647", font=("Segoe UI", 9)).pack(anchor="w")
        self.bdot_label = self._label(controls, "Zbliż mapę, aby zobaczyć budynki i drogi.", 8, MUTED,
                                      wraplength=275, justify="left")
        self.bdot_label.pack(anchor="w", pady=(1, 3))

        legend = tk.Frame(controls, bg=PANEL)
        legend.pack(fill="x", pady=(25, 0))
        self._label(legend, "LEGENDA", 9, MUTED, bold=True).pack(anchor="w", pady=(0, 7))
        self.legend_canvas = tk.Canvas(legend, height=15, highlightthickness=0, bg=PANEL)
        self.legend_canvas.pack(fill="x")
        self.legend_canvas.bind("<Configure>", lambda _e: self._legend_draw())
        self.legend_label = self._label(legend, "0 — maksimum dla wybranego atrybutu", 9, MUTED)
        self.legend_label.configure(wraplength=270, justify="left")
        self.legend_label.pack(anchor="w", pady=5)
        tk.Button(controls, text="☆  Zapamiętaj widok", command=self.save_view,
                  bg="#264152", fg=TXT, relief="flat", pady=7).pack(fill="x", pady=(12,4))
        tk.Button(controls, text="↩  Wróć do zapisanego widoku", command=self.restore_view,
                  bg="#264152", fg=TXT, relief="flat", pady=7).pack(fill="x", pady=4)
        tk.Button(controls, text="?  Jak czytać mapę", command=self.show_help,
                  bg="#264152", fg=TXT, relief="flat", pady=7).pack(fill="x", pady=4)
        self._label(controls, "Kółko myszy: płynne przybliżanie", 9, MUTED).pack(anchor="w", pady=(22, 2))
        self._label(controls, "Lewy przycisk: przesuwanie mapy", 9, MUTED).pack(anchor="w")
        self._label(controls, "Kliknij heksagon: 64 agregacje", 9, MUTED).pack(anchor="w", pady=(2, 0))
        self._label(controls, "Shift + klik: oryginalne atrybuty BDOT", 9, MUTED).pack(anchor="w", pady=(2, 0))

        right = tk.Frame(outer, bg=BG)
        right.pack(side="left", fill="both", expand=True)

        toolbar = tk.Frame(right, bg=PANEL, padx=11, pady=7)
        toolbar.pack(fill="x", pady=(0, 8))
        self.osm_var = tk.BooleanVar(value=True)
        self.osm_toggle = tk.Checkbutton(
            toolbar, text="Podkład", variable=self.osm_var,
            command=self._on_osm_changed, bg=PANEL, fg=TXT,
            activebackground=PANEL, activeforeground=TXT, selectcolor="#253647",
            font=("Segoe UI", 10, "bold"))
        self.osm_toggle.pack(side="left", padx=(0, 4))
        self.background_var = tk.StringVar(value="Zwykła mapa")
        self.background_box = ttk.Combobox(toolbar, textvariable=self.background_var,
            values=list(self.backgrounds), state="readonly", width=15)
        self.background_box.pack(side="left", padx=(0, 10))
        self.background_box.bind("<<ComboboxSelected>>", self.change_background)
        tk.Checkbutton(toolbar, text="H3", variable=self.show_h3,
              command=lambda: self.schedule_render(0), bg=PANEL, fg=TXT,
              activebackground=PANEL, activeforeground=TXT,
              selectcolor="#253647", font=("Segoe UI", 10, "bold")).pack(side="left", padx=(0,12))
        self._label(toolbar, "H3:", 9, MUTED).pack(side="left")
        self.opacity_var = tk.IntVar(value=178)
        self.opacity_slider = tk.Scale(toolbar, from_=65, to=230, orient="horizontal",
                                       variable=self.opacity_var, command=self._on_opacity_changed,
                                       showvalue=False, bg=PANEL, fg=TXT, troughcolor="#2a4655",
                                       highlightthickness=0, bd=0, length=115)
        self.opacity_slider.pack(side="left", padx=(4, 13))
        self.btn_pdf = tk.Button(toolbar, text="▤  Raport PDF", command=self.export_report_pdf,
                                 bg="#296553", fg=TXT, activebackground="#378a71",
                                 relief="flat", font=("Segoe UI", 10, "bold"), padx=12, pady=6)
        self.btn_pdf.pack(side="right", padx=(6, 0))
        self.btn_png = tk.Button(toolbar, text="▧  Eksport mapy PNG", command=self.export_map_png,
                                 bg="#294154", fg=TXT, activebackground="#355d70",
                                 relief="flat", font=("Segoe UI", 10), padx=12, pady=6)
        self.btn_png.pack(side="right")

        map_wrap = tk.Frame(right, bg=MAP_BG, highlightthickness=1, highlightbackground=EDGE)
        map_wrap.pack(fill="both", expand=True)
        self.canvas = tk.Canvas(map_wrap, bg=MAP_BG, highlightthickness=0, cursor="fleur")
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", self.on_resize)
        self.canvas.bind("<ButtonPress-1>", self.on_press)
        self.canvas.bind("<B1-Motion>", self.on_drag)
        self.canvas.bind("<ButtonRelease-1>", self.on_release)
        self.canvas.bind("<Shift-Button-1>", self.on_bdot_inspect)
        self.canvas.bind("<MouseWheel>", self.on_wheel)
        self.canvas.bind("<Motion>", self.on_hover)
        self.canvas.bind("<Leave>", self.hide_hover)
        self.canvas.bind("<Control-Button-1>", self.on_compare_click)
        self.canvas.bind("<Button-4>", lambda e: self.zoom(e.x, e.y, 1))
        self.canvas.bind("<Button-5>", lambda e: self.zoom(e.x, e.y, -1))
        self.osm_attribution = tk.Label(self.canvas, text=OSM_ATTRIBUTION,
                                        fg="#243847", bg="#ffffff", padx=5, pady=2,
                                        font=("Segoe UI", 8))
        self.osm_attribution.place(relx=1.0, rely=1.0, x=-8, y=-8, anchor="se")
        self.map_key = tk.Frame(self.canvas, bg="#142231", padx=10, pady=7)
        self.map_key.place(relx=0, rely=1, x=12, y=-12, anchor="sw")
        tk.Label(self.map_key, text="IOP v2 • poza drogami", bg=PANEL, fg=TXT,
                 font=("Segoe UI", 9, "bold")).pack(anchor="w")
        key_row = tk.Frame(self.map_key, bg=PANEL)
        key_row.pack(fill="x", pady=(4,0))
        for color, title in [("#d73027", "Ograniczenia"), ("#ffffff", "Neutralny"), ("#1a9850", "Korzystne")]:
            tk.Label(key_row, text="  ", bg=color).pack(side="left", padx=(0,3))
            tk.Label(key_row, text=title, bg=PANEL, fg=TXT, font=("Segoe UI", 8)).pack(side="left", padx=(0,8))
        self.canvas.bind("<plus>", lambda _e: self.zoom_center(1))
        self.canvas.bind("<minus>", lambda _e: self.zoom_center(-1))
        self.root.bind("<Control-Home>", lambda _e: self.fit_map())
        self.canvas.create_text(50, 60, anchor="nw", text="Kliknij zielony przycisk «URUCHOM MAPĘ»",
                                font=("Segoe UI", 17, "bold"), fill="#b4d9ca")

        detail = tk.Frame(right, bg=PANEL, height=178, padx=13, pady=10)
        detail.pack(fill="x", pady=(10, 0))
        detail.pack_propagate(False)
        self.selected_label = self._label(detail, "WYBRANY HEKSAGON — kliknij komórkę na mapie", 10, bold=True)
        self.selected_label.pack(anchor="w", pady=(0, 7))
        self.details = ttk.Treeview(detail, columns=("pole", "wartosc"), show="headings", height=5)
        self.details.heading("pole", text="Atrybut")
        self.details.heading("wartosc", text="Wartość")
        self.details.column("pole", width=430, stretch=True)
        self.details.column("wartosc", width=160, anchor="e")
        sc = ttk.Scrollbar(detail, orient="vertical", command=self.details.yview)
        self.details.configure(yscrollcommand=sc.set)
        self.details.pack(side="left", fill="both", expand=True)
        sc.pack(side="right", fill="y")

        self.status_var = tk.StringVar(value="Gotowe do połączenia z localhost:5444")
        statusbar = tk.Frame(self.root, bg="#101f2b", height=29)
        statusbar.pack(fill="x")
        self._label(statusbar, "  ● ", 9, GREEN).pack(side="left")
        self._label(statusbar, "  ", 9, MUTED).pack(side="right")
        tk.Label(statusbar, textvariable=self.status_var, bg="#101f2b", fg=MUTED,
                 font=("Segoe UI", 9), anchor="w").pack(fill="x", pady=5)
        self._set_style()

    # [NAUKA] Funkcja _set_style grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: ttk.Style, style.theme_use, style.configure, style.map, self.root.option_add.
    def _set_style(self):
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure("Treeview", background="#112536", fieldbackground="#112536",
                        foreground=TXT, rowheight=25, bordercolor=EDGE)
        style.configure("Treeview.Heading", background="#294154", foreground=TXT,
                        relief="flat", font=("Segoe UI", 9, "bold"))
        style.map("Treeview", background=[("selected", "#216648")])
        style.configure("TCombobox", fieldbackground="#102333", background="#294154",
                        foreground=TXT, arrowcolor=TXT)
        style.map("TCombobox", fieldbackground=[("readonly", "#102333")],
                  foreground=[("readonly", TXT)], selectbackground=[("readonly", "#102333")],
                  selectforeground=[("readonly", TXT)])
        self.root.option_add("*TCombobox*Listbox.background", "#142231")
        self.root.option_add("*TCombobox*Listbox.foreground", TXT)

    # [NAUKA] Funkcja on_mode_changed grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, _event. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self._set_status, self.mode_var.get, self.connection_panel.pack_forget, self.btn_table.pack_forget, self.btn_export.pack_forget.
    def on_mode_changed(self, _event=None):
        self.simple_mode = self.mode_var.get() == "Prosty"
        if self.simple_mode:
            self.connection_panel.pack_forget()
            self.btn_table.pack_forget()
            self.btn_export.pack_forget()
        else:
            self.connection_panel.pack(fill="x", before=self.btn_connect)
            self.btn_table.pack(fill="x", pady=(0,7), before=self.compare_btn)
            self.btn_export.pack(fill="x", before=self.compare_btn)
        if self.available_metrics:
            cols = SIMPLE_METRICS if self.simple_mode else self.available_metrics
            self.metric_labels = {metric_label(c, not self.simple_mode): c for c in cols if c in self.available_metrics}
            self.metric_box['values'] = list(self.metric_labels)
            previous = self.active_metric
            if previous not in self.metric_labels.values():
                previous = "iop_offroad"
            self.metric_var.set(metric_label(previous, not self.simple_mode))
            if previous != self.active_metric:
                self.change_metric()
            if self.selected_id and self.current_ds:
                self._async(self._selection_worker, self.load_version, self.current_ds.table, self.selected_id)
        self._set_status("Tryb prosty — najważniejsze wskaźniki" if self.simple_mode else "Tryb profesjonalny — pełne dane i ustawienia")

    # [NAUKA] Funkcja change_environment grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, _event. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.vars['port'].set, self.connect, self.env_var.get().split('•')[-1].strip, self.env_var.get().split, self.env_var.get.
    def change_environment(self, _event=None):
        self.vars["port"].set(self.env_var.get().split("•")[-1].strip())
        self.connect()

    # [NAUKA] Funkcja save_view grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: dict, path.write_text, self._set_status, self.opacity_var.get, self.background_var.get.
    def save_view(self):
        if not self.current_ds:
            return
        path = Path(__file__).resolve().parents[2] / "data" / "tkinter_view.json"
        data = dict(center=self.center, scale=self.scale, level=self.active_level,
                    metric=self.active_metric, opacity=self.opacity_var.get(), background=self.background_var.get())
        try:
            path.write_text(json.dumps(data), encoding="utf-8")
            self._set_status("Zapamiętano widok mapy — bez zapisywania hasła.")
        except OSError as exc:
            messagebox.showerror("Zapis widoku", str(exc))

    # [NAUKA] Funkcja restore_view grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: json.loads, float, tuple, self.level_var.set, self.metric_var.set.
    def restore_view(self):
        if not self.current_ds:
            return
        path = Path(__file__).resolve().parents[2] / "data" / "tkinter_view.json"
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            scale = float(data['scale'])
            center = tuple(float(v) for v in data['center'])
            if len(center) != 2 or not all(math.isfinite(v) and abs(v)<21000000 for v in center) or not .00001<=scale<=25:
                raise ValueError("Nieprawidłowy zapis widoku")
            self.zoom_goal = None
            self.center, self.scale = center, scale
            self.level_var.set(data['level'] if data['level'] in TABLES else 'R7')
            metric = data['metric'] if data['metric'] in self.metric_labels.values() else 'iop_offroad'
            self.metric_var.set(metric_label(metric, not self.simple_mode))
            self.opacity_var.set(max(65,min(230,int(data.get('opacity',178)))))
            self.background_var.set(data.get('background', 'Zwykła mapa') if data.get('background', 'Zwykła mapa') in self.backgrounds else 'Zwykła mapa')
            self.change_background()
            self.change_dataset()
        except (OSError, ValueError, KeyError, TypeError) as exc:
            messagebox.showinfo("Zapisany widok", "Najpierw zapamiętaj widok.\n" + str(exc))

    # [NAUKA] Funkcja show_help grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: messagebox.showinfo.
    def show_help(self):
        messagebox.showinfo("Jak czytać mapę", "IOP v2: czerwony = ograniczenia, biały = blisko zera, zielony = korzystniejsze warunki.\n\n"
            "To wskaźnik warunków pozadrogowych, nie procent ani gwarancja przejazdu. Drogi i potencjalne bariery oglądasz osobno.\n\n"
            "Kółko: zoom pod kursorem. Przeciąganie: przesuwanie. Kliknięcie: dane komórki. Ctrl+Home: cały powiat.\n\n"
            "Tryb prosty: najważniejsze wskaźniki. Profesjonalny: pełne atrybuty i ustawienia bazy. Każdy tryb tylko odczytuje dane.\n\n"
            "Podkłady: OpenStreetMap lub ortofotomapa GUGiK / Geoportal. Wybierz nad mapą. Internet potrzebny do nowych kafelków i wyszukiwania adresów.")

    # [NAUKA] Funkcja toggle_quick_layer grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, title. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: preset_layers, self.quick_vars[title].get, self._invalidate_bdot, self.schedule_render, self.bdot_kinds.keys.
    def toggle_quick_layer(self, title):
        group = preset_layers(self.bdot_kinds.keys(), title)
        if self.quick_vars[title].get():
            self.bdot_selected |= group
        else:
            self.bdot_selected -= group
        self._invalidate_bdot()
        self.schedule_render(0)

    # [NAUKA] Funkcja sync_quick_layers grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.quick_vars.items, preset_layers, state.set, self.bdot_kinds.keys, bool.
    def sync_quick_layers(self):
        for title, state in self.quick_vars.items():
            names = preset_layers(self.bdot_kinds.keys(), title)
            state.set(bool(names and names.issubset(self.bdot_selected)))

    # [NAUKA] Funkcja _legend_draw grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: c.delete, max, range, c.winfo_width, c.create_line.
    def _legend_draw(self):
        c = self.legend_canvas
        c.delete("all")
        w = max(1, c.winfo_width())
        maxval = 100
        for x in range(w):
            t = x / max(1, w - 1)
            color = iop_color(2*t-1) if self.active_metric == "iop_offroad" else interpolate_color(math.expm1(t * math.log1p(maxval)), maxval)
            c.create_line(x, 0, x, 15, fill="#%02x%02x%02x" % color)

    # [NAUKA] Funkcja _async grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, fn. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: threading.Thread(target=fn, args=args, daemon=True).start, threading.Thread.
    def _async(self, fn, *args):
        threading.Thread(target=fn, args=args, daemon=True).start()

    # [NAUKA] Funkcja _set_status grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, value. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.status_var.set.
    def _set_status(self, value):
        self.status_var.set(value)

    # [NAUKA] Funkcja change_background grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, _event. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.osm_var.set, self.osm_attribution.configure, self.backgrounds.values, self._on_osm_changed, self._set_status.
    def change_background(self, _event=None):
        self.osm_tiles = self.backgrounds[self.background_var.get()]
        self.osm_var.set(True)
        self.osm_attribution.configure(text=self.osm_tiles.attribution)
        self.preview_source = None
        self.preview_small = None
        self.preview_epoch += 1
        for provider in self.backgrounds.values():
            provider.cancel_obsolete()
        self._on_osm_changed()
        self._set_status("Podkład: " + self.background_var.get() + " • pobieranie widocznych kafelków…")

    # [NAUKA] Funkcja _on_osm_changed grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.osm_var.get, self.schedule_render, self.osm_attribution.place, self.osm_attribution.place_forget.
    def _on_osm_changed(self):
        if self.osm_var.get():
            self.osm_attribution.place(relx=1.0, rely=1.0, x=-8, y=-8, anchor="se")
        else:
            self.osm_attribution.place_forget()
        self.schedule_render(0)

    # [NAUKA] Funkcja _on_opacity_changed grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, _value. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.osm_var.get, self.schedule_render.
    def _on_opacity_changed(self, _value=None):
        if self.current_ds and self.osm_var.get():
            self.schedule_render(130)

    # [NAUKA] Funkcja _close grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.backgrounds.values, self.root.destroy, provider.shutdown.
    def _close(self):
        for provider in self.backgrounds.values():
            provider.shutdown()
        self.root.destroy()

    # [NAUKA] Funkcja _on_bdot_changed grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.schedule_render, self.bdot_var.get, self.bdot_label.config, self._invalidate_bdot.
    def _on_bdot_changed(self):
        if not self.bdot_var.get():
            self.bdot_features = ()
            self.bdot_label.config(text="Warstwy BDOT są ukryte.")
        else:
            self._invalidate_bdot()
        self.schedule_render(0)

    # [NAUKA] Funkcja _invalidate_bdot grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self._schedule_bdot.
    def _invalidate_bdot(self):
        self.bdot_bounds = None
        self.bdot_features = ()
        self.bdot_version += 1
        self._schedule_bdot(100)

    # [NAUKA] Funkcja _schedule_bdot grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, delay. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.root.after, self.root.after_cancel.
    def _schedule_bdot(self, delay=240):
        if self.bdot_after is not None:
            self.root.after_cancel(self.bdot_after)
        self.bdot_after = self.root.after(delay, self._request_bdot)

    # [NAUKA] Funkcja _request_bdot grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: viewport_bounds, tuple, self.bdot_label.config, self._async, self._canvas_size.
    def _request_bdot(self):
        self.bdot_after = None
        if not self.connected or not self.current_ds or not self.bdot_var.get():
            return
        if self.zoom_goal is not None or self.drag_start is not None:
            return
        if not self.bdot_selected:
            self.bdot_label.config(text="Wybierz klasy BDOT w panelu warstw.")
            return
        if self.scale < MIN_DETAIL_SCALE:
            self.bdot_features = ()
            self.bdot_bounds = None
            self.bdot_label.config(text="Zbliż mapę, aby wyświetlić szczegółowe obiekty BDOT.")
            return
        bbox = viewport_bounds(self.center, self.scale, self._canvas_size())
        selected = tuple(sorted(self.bdot_selected))
        if self.bdot_cache_selection == selected and bounds_contains(self.bdot_bounds, bbox):
            return
        self.bdot_version += 1
        if self.bdot_busy:
            return
        version = self.bdot_version
        padded = viewport_bounds(self.center, self.scale, self._canvas_size(), padding=1.5)
        self.bdot_busy = True
        self.bdot_label.config(text=f"Pobieranie {len(selected)} klas BDOT z bieżącego widoku…")
        self._async(self._bdot_worker, version, selected, padded, self.scale)

    # [NAUKA] Wykonuje etap pracy poza głównym przepływem GUI; wynik jest przekazywany przez mechanizm komunikacji użyty poniżej.
    # Wejście: self, version, selected, bounds, scale. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: load_features, self.messages.put, str.
    def _bdot_worker(self, version, selected, bounds, scale):
        try:
            features, limited = load_features(self.cfg, selected, bounds, scale, self.bdot_kinds)
            self.messages.put(("bdot_data", version, selected, bounds, features, limited, None))
        except Exception as exc:
            self.messages.put(("bdot_data", version, selected, bounds, (), 0, str(exc)))

    # [NAUKA] Funkcja open_bdot_layers grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: tk.Toplevel, win.title, win.geometry, win.configure, tk.Frame.
    def open_bdot_layers(self):
        if not self.connected:
            messagebox.showinfo("BDOT10K", "Najpierw połącz się z bazą env-test.")
            return
        if self.bdot_layers_window and self.bdot_layers_window.winfo_exists():
            self.bdot_layers_window.lift()
            return
        win = tk.Toplevel(self.root)
        self.bdot_layers_window = win
        win.title("Warstwy BDOT10K — 64 klasy obiektowe")
        win.geometry("550x650")
        win.configure(bg=PANEL)
        bar = tk.Frame(win, bg=PANEL, padx=12, pady=12)
        bar.pack(fill="x")
        self._label(bar, "WYBIERZ KLASY BDOT10K", 13, bold=True).pack(anchor="w")
        self._label(bar, "Budynki, drogi, woda oraz pozostałe poligony, linie i punkty.", 9, MUTED).pack(anchor="w", pady=5)
        search = tk.StringVar()
        entry = tk.Entry(bar, textvariable=search, bg="#0c1b28", fg=TXT, insertbackground=TXT)
        entry.pack(fill="x", ipady=6, pady=8)
        toolbar = tk.Frame(bar, bg=PANEL)
        toolbar.pack(fill="x")
        window_vars = {k: tk.BooleanVar(value=k in self.bdot_selected) for k in self.bdot_kinds}

        scroller = tk.Frame(win, bg=PANEL)
        scroller.pack(fill="both", expand=True, padx=10)
        scroll = tk.Canvas(scroller, bg=PANEL, highlightthickness=0)
        sb = ttk.Scrollbar(scroller, orient="vertical", command=scroll.yview)
        inner = tk.Frame(scroll, bg=PANEL)
        inner.bind("<Configure>", lambda e: scroll.configure(scrollregion=scroll.bbox("all")))
        scroll.create_window((0, 0), window=inner, anchor="nw", tags="inner")
        scroll.bind("<Configure>", lambda e: scroll.itemconfigure("inner", width=e.width))
        scroll.configure(yscrollcommand=sb.set)
        scroll.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

        # [NAUKA] Funkcja repaint grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Ważne wywołania w tym bloku: inner.winfo_children, search.get().strip().lower, self.bdot_kinds.items, child.destroy, code_label.
        def repaint(*_):
            for child in inner.winfo_children():
                child.destroy()
            term = search.get().strip().lower()
            for layer, kind in self.bdot_kinds.items():
                label = code_label(layer, not self.simple_mode)
                text = f"{label}  •  {group_of(layer)}"
                if term and term not in text.lower():
                    continue
                tk.Checkbutton(inner, text=text, variable=window_vars[layer],
                               anchor="w", bg=PANEL, fg=TXT,
                               selectcolor="#253647", activebackground=PANEL,
                               activeforeground=TXT, font=("Segoe UI", 10)).pack(fill="x", pady=2)
        search.trace_add("write", repaint)

        # [NAUKA] Funkcja set_all grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Wejście: value.
        # Ważne wywołania w tym bloku: window_vars.values, v.set.
        def set_all(value):
            for v in window_vars.values():
                v.set(value)

        tk.Button(toolbar, text="Wybierz wszystkie 64", command=lambda: set_all(True),
                  bg="#355368", fg=TXT, relief="flat").pack(side="left", padx=3)
        tk.Button(toolbar, text="Odznacz", command=lambda: set_all(False),
                  bg="#355368", fg=TXT, relief="flat").pack(side="left", padx=3)
        tk.Button(toolbar, text="Budynki + drogi", command=lambda: [v.set(k in ("ot_bubd_a", "ot_skdr_l")) for k, v in window_vars.items()],
                  bg="#355368", fg=TXT, relief="flat").pack(side="left", padx=3)
        repaint()

        # [NAUKA] Zapisuje wagi i wyniki IOP v1 dla trzech siatek. Zatwierdza transakcję dopiero po kontrolach wyników.
        # Ważne wywołania w tym bloku: self.sync_quick_layers, win.destroy, self._invalidate_bdot, self.schedule_render, window_vars.items.
        def apply():
            self.bdot_selected = {k for k, v in window_vars.items() if v.get()}
            self.sync_quick_layers()
            win.destroy()
            self._invalidate_bdot()
            self.schedule_render(0)
        tk.Button(win, text="✓  ZASTOSUJ WARSTWY", command=apply, bg=GREEN,
                  fg="#062016", relief="flat", font=("Segoe UI", 11, "bold"),
                  pady=11).pack(fill="x", padx=12, pady=11)

    # [NAUKA] Funkcja on_bdot_inspect grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, event. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self._canvas_size, min, self._set_status, self._async, max.
    def on_bdot_inspect(self, event):
        if not self.connected or not self.bdot_selected:
            return "break"
        w, h = self._canvas_size()
        x = self.center[0] + (event.x - w/2) / self.scale
        y = self.center[1] - (event.y - h/2) / self.scale
        # Klikniecie ma mala tolerancje przestrzenna (4 piksele).
        radius = min(250.0, max(1.0, 4.0/self.scale))
        self._set_status("Wyszukiwanie oryginalnych atrybutów BDOT w punkcie…")
        self._async(self._inspect_worker, x, y, radius, tuple(self.bdot_selected))
        return "break"

    # [NAUKA] Wykonuje etap pracy poza głównym przepływem GUI; wynik jest przekazywany przez mechanizm komunikacji użyty poniżej.
    # Wejście: self, x, y, radius, selected. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: get_objects_at, self.messages.put, str.
    def _inspect_worker(self, x, y, radius, selected):
        try:
            rows = get_objects_at(self.cfg, selected, self.bdot_kinds, x, y, radius)
            self.messages.put(("inspect", rows, None))
        except Exception as exc:
            self.messages.put(("inspect", None, str(exc)))

    # [NAUKA] Funkcja _show_inspect grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, rows. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: tk.Toplevel, win.title, win.geometry, win.configure, tk.Frame.
    def _show_inspect(self, rows):
        win = tk.Toplevel(self.root)
        win.title("BDOT10K — atrybuty oryginalnych obiektów")
        win.geometry("950x590")
        win.configure(bg=PANEL)
        if not rows:
            self._label(win, "Brak obiektów w pobliżu kliknięcia (spośród wybranych klas).",
                        12, TXT).pack(padx=20, pady=20)
            return
        self._label(win, f"Znalezione obiekty: {len(rows)}  •  komplet pól źródłowych BDOT10K",
                    11, TXT, bold=True).pack(anchor="w", padx=12, pady=10)
        frame = tk.Frame(win, bg=PANEL)
        frame.pack(fill="both", expand=True, padx=12, pady=10)
        tree = ttk.Treeview(frame, columns=("layer", "field", "value"), show="headings")
        for key, heading, width in (("layer", "Klasa BDOT", 160), ("field", "Atrybut", 230), ("value", "Wartość", 510)):
            tree.heading(key, text=heading)
            tree.column(key, width=width)
        sb = ttk.Scrollbar(frame, command=tree.yview)
        tree.configure(yscrollcommand=sb.set)
        tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        for no, (layer, attributes) in enumerate(rows, 1):
            for key, value in attributes.items():
                tree.insert("", "end", values=(code_label(layer, not self.simple_mode)
                       if key == next(iter(attributes)) else "",
                       attribute_label(key, not self.simple_mode), str(value)[:300]))


    # [NAUKA] Otwiera połączenie z PostgreSQL według ustawień przekazanych w kodzie lub środowisku.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.datasets.clear, set, self.btn_connect.config, self._set_status, self._async.
    def connect(self):
        cfg = {k: v.get().strip() for k, v in self.vars.items()}
        try:
            port = int(cfg["port"])
            if not (1 <= port <= 65535):
                raise ValueError
            cfg["port"] = port
        except ValueError:
            messagebox.showerror("Nieprawidłowy port", "Podaj numer portu, np. 5444.")
            return
        self.connected = False
        self.cfg = cfg
        self.load_version += 1
        self.render_version += 1
        self.datasets.clear()
        self.current_ds = None
        self.fit_done = False
        self.bdot_features = ()
        self.bdot_bounds = None
        self.bdot_selected = set()
        self.bdot_version += 1
        self.btn_connect.config(state="disabled", text="ŁĄCZENIE…")
        self._set_status("Łączenie z PostGIS i odczyt 64 atrybutów…")
        self._async(self._connect_worker, cfg)

    # [NAUKA] Wykonuje etap pracy poza głównym przepływem GUI; wynik jest przekazywany przez mechanizm komunikacji użyty poniżej.
    # Wejście: self, cfg. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.messages.put, closing, list_layers, open_db, conn.cursor.
    def _connect_worker(self, cfg):
        try:
            with closing(open_db(cfg)) as conn:
                # [NAUKA] Kursor wysyła SQL i odbiera wynik; blok with zamyka kursor po zakończeniu.
                with conn.cursor() as cur:
                    cur.execute("""SELECT column_name FROM information_schema.columns
                        WHERE table_schema = 'grid' AND table_name = 'iop_v2_r7'
                        AND (column_name LIKE 'area_%' OR column_name LIKE 'length_%'
                             OR column_name LIKE 'count_%' OR column_name LIKE 'fraction_%'
                             OR column_name IN ('iop_offroad','road_km_km2','barrier_km_km2','unknown_fraction'))
                             AND column_name <> 'area_m2' ORDER BY column_name""")
                    cols = [row[0] for row in cur.fetchall()]
                    if not cols:
                        raise RuntimeError("Nie znaleziono grid.iop_v2_r7. Sprawdź bazę i port (env-test: 5444).")
                    for table in TABLES.values():
                        cur.execute(sql.SQL("SELECT ST_SRID(geom) FROM grid.{} LIMIT 1").format(sql.Identifier(table)))
                        row = cur.fetchone()
                        if row is None or row[0] != 3857:
                            raise RuntimeError(f"grid.{table}: oczekiwano EPSG:3857.")
            try:
                layer_list = list_layers(cfg)
            except Exception:
                layer_list = []
            self.messages.put(("connected", cfg, cols, layer_list))
        except Exception as exc:
            self.messages.put(("connection_error", str(exc)))

    # [NAUKA] Odbiera komunikaty wątku roboczego i aktualizuje widok aplikacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.root.after, range, self.osm_var.get, self.schedule_render, self.messages.get_nowait.
    def _poll(self):
        try:
            for _ in range(12):
                msg = self.messages.get_nowait()
                kind = msg[0]
                if kind == "connected":
                    _, cfg, cols, layers = msg
                    if cfg != self.cfg:
                        continue
                    self.bdot_kinds = dict(layers)
                    self.bdot_selected = {k for k in ("ot_bubd_a", "ot_skdr_l", "ot_swrm_l") if k in self.bdot_kinds}
                    self.bdot_label.config(text=f"Dostępne klasy BDOT: {len(self.bdot_kinds)}. Zbliż mapę, aby je zobaczyć.")
                    self.connected = True
                    self.available_metrics = cols
                    self.metric_labels = {metric_label(n, not self.simple_mode): n for n in (SIMPLE_METRICS if self.simple_mode else cols) if n in cols}
                    self.sync_quick_layers()
                    self.metric_box["values"] = list(self.metric_labels)
                    default = "iop_offroad" if "iop_offroad" in cols else cols[0]
                    self.active_metric = default
                    self.metric_var.set(metric_label(default, not self.simple_mode))
                    self.btn_connect.config(state="normal", text="✓  POŁĄCZONO  /  ODŚWIEŻ")
                    self._set_status(f"Połączono • {len(cols)} atrybuty BDOT10K • EPSG:3857")
                    self.change_dataset()
                elif kind == "connection_error":
                    self.btn_connect.config(state="normal", text="▶  URUCHOM MAPĘ")
                    self._set_status("Błąd połączenia. Sprawdź port i dane logowania.")
                    messagebox.showerror("Połączenie z PostGIS", msg[1])
                elif kind == "dataset":
                    _, version, table, metric, ds, values, error = msg
                    if version != self.load_version:
                        continue
                    if error:
                        self._set_status("Błąd pobierania siatki.")
                        messagebox.showerror("Dane H3", error)
                        continue
                    if ds is not None:
                        self.datasets[table] = ds
                    else:
                        ds = self.datasets[table]
                        ds.metrics[metric] = values
                    self.current_ds = ds
                    self.active_metric = metric
                    self.selected_id = None
                    self.selected_label.config(text="WYBRANY HEKSAGON — kliknij komórkę na mapie")
                    self.details.delete(*self.details.get_children())
                    if not self.fit_done:
                        self._fit_to(ds)
                        self.fit_done = True
                    self._set_status(f"H3 {self.active_level} • {len(ds.features):,} heksagonów • {len(self.available_metrics)} atrybuty".replace(",", " "))
                    self.schedule_render(0)
                    self._schedule_bdot(150)
                elif kind == "render":
                    _, version, img, small, center, scale, size, visible, maxval = msg
                    self.render_busy = False
                    if version != self.render_version:
                        # Za każdym razem co najwyżej JEDEN worker; po zmianie widoku
                        # narysuj najnowsze żądanie, zamiast kolejkować stare bitmapy.
                        if self.zoom_goal is None and self.drag_start is None:
                            self.schedule_render(25)
                        continue
                    self.preview_source = (img, center, scale)
                    self.preview_small = small
                    self.preview_epoch += 1
                    self._show_image(img)
                    self._legend_draw()
                    if self.active_metric == "iop_offroad" and self.show_h3.get():
                        self.map_key.place(relx=0, rely=1, x=12, y=-12, anchor="sw")
                    else:
                        self.map_key.place_forget()
                    self.legend_label.config(text="−1 ograniczenia  •  0 neutralny  •  +1 korzystne\nBiały: −0,05 do +0,05. To nie procent przejazdu." if self.active_metric == "iop_offroad" else f"0 → {fmt(maxval)} {metric_units(self.active_metric)} (maksimum)")
                    self._set_status(f"H3 {self.active_level} • widocznych heksagonów: {visible} / {len(self.current_ds.features)} • kółko = zoom, przeciąganie = panorama")
                elif kind == "preview":
                    _, epoch, frame, view = msg
                    self.preview_busy = False
                    if epoch == self.preview_epoch and self.drag_start is None:
                        if frame is not None:
                            self._show_image(frame)
                        if view != (self.center, self.scale, self._canvas_size()):
                            self.preview()
                elif kind == "render_error":
                    self.render_busy = False
                    self._set_status("Błąd rysowania: " + str(msg[1])[:150])
                elif kind == "selection":
                    _, version, h3_id, cols, row, error = msg
                    if h3_id != self.selected_id or version != self.load_version:
                        continue
                    if error:
                        self._set_status("Błąd odczytu atrybutów: " + error)
                    else:
                        self.details.delete(*self.details.get_children())
                        for col, val in zip(cols, row):
                            if self.simple_mode and col not in SIMPLE_METRICS:
                                continue
                            self.details.insert("", "end", values=(attribute_label(col, not self.simple_mode), display_value(col, val, fmt)))
                elif kind == "table_page":
                    _, req, cols, rows, error = msg
                    if req != self.table_req or not self.table_window or not self.table_window.winfo_exists():
                        continue
                    if error:
                        messagebox.showerror("Tabela atrybutów", error)
                    else:
                        self._table_show(cols, rows)
                elif kind == "export":
                    _, path, total, error = msg
                    if error:
                        messagebox.showerror("Eksport CSV", error)
                    else:
                        messagebox.showinfo("Eksport CSV", f"Zapisano {total} rekordów:\n{path}")
                    self._set_status("Eksport zakończony." if not error else "Eksport nie powiódł się.")
                elif kind == "bdot_data":
                    _, version, selected, bounds, features, limited, error = msg
                    self.bdot_busy = False
                    if version != self.bdot_version:
                        self._schedule_bdot(80)
                        continue
                    if error:
                        self.bdot_label.config(text="Błąd odczytu obiektów BDOT: " + str(error)[:90])
                    else:
                        self.bdot_features = tuple(features)
                        self.bdot_bounds = bounds
                        self.bdot_cache_selection = selected
                        self.bdot_limit_reached = limited
                        suffix = " (część obiektów — zbliż mapę)" if limited else ""
                        self.bdot_label.config(text=f"BDOT: {len(features)} obiektów • {len(selected)} klas{suffix}")
                        if self.zoom_goal is None and self.drag_start is None:
                            self.schedule_render(0)
                elif kind == "inspect":
                    _, rows, error = msg
                    if error:
                        messagebox.showerror("Obiekty BDOT10K", error)
                    else:
                        self._show_inspect(rows)
                        self._set_status(f"Obiekty BDOT znalezione w punkcie: {len(rows)}")
                elif kind == "place_results":
                    _, req, result, error = msg
                    if req != self.place_req:
                        continue
                    self.search_btn.config(state="normal", text="⌕  Znajdź na mapie")
                    if error:
                        messagebox.showerror("Wyszukiwanie adresów", error)
                    elif not result:
                        messagebox.showinfo("Wyszukiwanie", "Brak wyników na obszarze powiatu. Spróbuj innej nazwy.")
                    elif len(result) == 1:
                        self.goto_place(result[0])
                    else:
                        self.show_places(result)
                elif kind == "comparison":
                    _, level, ids, fields, rows, error = msg
                    if error:
                        messagebox.showerror("Porównanie", error)
                    elif level == self.active_level:
                        self.show_comparison(ids, fields, rows)
                elif kind == "osm_tile":
                    self.tile_dirty = True
                elif kind == "file_export":
                    _, kind_name, path, error = msg
                    if error:
                        messagebox.showerror(kind_name, error)
                        self._set_status("Eksport nie powiódł się.")
                    else:
                        messagebox.showinfo(kind_name, f"Zapisano plik:\n{path}")
                        self._set_status(f"Zapisano: {path}")
        except queue.Empty:
            pass
        # Tile arrivals do not invalidate an in-flight view or postpone it indefinitely.
        if (self.tile_dirty and self.osm_var.get() and self.current_ds and
                self.zoom_goal is None and self.drag_start is None and
                not self.render_busy and self.render_after_id is None):
            self.tile_dirty = False
            self.schedule_render(90)
        self.root.after(12, self._poll)

    # [NAUKA] Funkcja change_dataset grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.compare_btn.config, self.level_var.get, self.metric_labels.get, self._set_status, self._async.
    def change_dataset(self):
        self.compare_mode = False
        self.compare_ids = []
        self.compare_btn.config(text="⇄  PORÓWNAJ DWA HEKSAGONY")
        self.active_level = self.level_var.get()
        if not self.connected:
            return
        self.load_version += 1
        version = self.load_version
        metric = self.metric_labels.get(self.metric_var.get(), self.active_metric)
        table = TABLES[self.active_level]
        if table in self.datasets and metric in self.datasets[table].metrics:
            self.current_ds = self.datasets[table]
            self.active_metric = metric
            self.selected_id = None
            self.details.delete(*self.details.get_children())
            if not self.fit_done:
                self._fit_to(self.current_ds)
                self.fit_done = True
            self.schedule_render(0)
            self._schedule_bdot(130)
            return
        self._set_status(f"Wczytywanie grid.{table}…")
        self._async(self._dataset_worker, version, table, metric)

    # [NAUKA] Funkcja change_metric grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, _event. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.change_dataset.
    def change_metric(self, _event=None):
        self.change_dataset()

    # [NAUKA] Wykonuje etap pracy poza głównym przepływem GUI; wynik jest przekazywany przez mechanizm komunikacji użyty poniżej.
    # Wejście: self, version, table, metric. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: load_values, self.messages.put, load_geometry, str.
    def _dataset_worker(self, version, table, metric):
        try:
            if table in self.datasets:
                values = load_values(self.cfg, table, metric)
                self.messages.put(("dataset", version, table, metric, None, values, None))
            else:
                ds = load_geometry(self.cfg, table, metric)
                self.messages.put(("dataset", version, table, metric, ds, None, None))
        except Exception as exc:
            self.messages.put(("dataset", version, table, metric, None, None, str(exc)))

    # [NAUKA] Funkcja _fit_to grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, ds. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self._canvas_size, min, max.
    def _fit_to(self, ds):
        w, h = self._canvas_size()
        xmin, ymin, xmax, ymax = ds.bounds
        self.center = ((xmin + xmax) / 2, (ymin + ymax) / 2)
        self.scale = min(w / max(1, (xmax - xmin) * 1.12),
                         h / max(1, (ymax - ymin) * 1.12))
        self.zoom_goal = None

    # [NAUKA] Funkcja fit_map grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self._fit_to, self.schedule_render, self._schedule_bdot, self.preview.
    def fit_map(self):
        if self.current_ds:
            self._fit_to(self.current_ds)
            self.schedule_render(0)
            self._schedule_bdot(200)
            self.preview()

    # [NAUKA] Funkcja _canvas_size grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: max, self.canvas.winfo_width, self.canvas.winfo_height.
    def _canvas_size(self):
        return max(16, self.canvas.winfo_width()), max(16, self.canvas.winfo_height())

    # [NAUKA] Funkcja on_resize grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, _event. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.schedule_render.
    def on_resize(self, _event):
        if self.current_ds:
            self.schedule_render(230)

    # [NAUKA] Planuje rysowanie z opóźnieniem, ograniczając liczbę obliczeń przy serii szybkich zdarzeń.
    # Wejście: self, delay. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.root.after, self.root.after_cancel, self._start_render.
    def schedule_render(self, delay=170):
        if not self.current_ds or self.active_metric not in self.current_ds.metrics:
            return
        self.render_version += 1
        version = self.render_version
        if self.render_after_id is not None:
            self.root.after_cancel(self.render_after_id)
        self.render_after_id = self.root.after(delay, lambda: self._start_render(version))

    # [NAUKA] Funkcja _start_render grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, version. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.osm_var.get, self.opacity_var.get, self._async, self._canvas_size, self.show_h3.get.
    def _start_render(self, version):
        self.render_after_id = None
        if not self.current_ds or version != self.render_version:
            return
        if self.zoom_goal is not None or self.drag_start is not None:
            return
        if self.render_busy:
            return
        self.render_busy = True
        ds = self.current_ds
        metric = self.active_metric
        center, scale, size = self.center, self.scale, self._canvas_size()
        show_osm = self.osm_var.get()
        opacity = self.opacity_var.get()
        overlay = self.bdot_features if self.bdot_var.get() and scale >= MIN_DETAIL_SCALE else ()
        self._async(self._render_worker, version, ds, metric, center, scale, size,
                    show_osm, opacity, overlay, self.show_h3.get(), self.osm_tiles)

    # [NAUKA] Wykonuje etap pracy poza głównym przepływem GUI; wynik jest przekazywany przez mechanizm komunikacji użyty poniżej.
    # Wejście: self, version, ds, metric, center, scale, size, show_osm, opacity, overlay, show_h3, provider. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: img.resize, self.messages.put, provider.compose, Image.alpha_composite(background.convert('RGBA'), layer).convert, draw_map.
    def _render_worker(self, version, ds, metric, center, scale, size, show_osm, opacity, overlay, show_h3, provider):
        try:
            if show_osm:
                key = (id(ds), metric, center, scale, size, opacity, id(overlay), show_h3)
                if self.vector_cache is None or self.vector_cache[0] != key:
                    layer, count, mx = draw_map(ds, metric, center, scale, size,
                        overlay_alpha=opacity, bdot_features=overlay, show_h3=show_h3, transparent=True)
                    self.vector_cache = (key, layer, count, mx, ds, overlay)
                _, layer, count, mx, _, _ = self.vector_cache
                background = provider.compose(center, scale, size)
                img = Image.alpha_composite(background.convert("RGBA"), layer).convert("RGB")
            else:
                img, count, mx = draw_map(ds, metric, center, scale, size,
                    bdot_features=overlay, show_h3=show_h3)
            small = img.resize((max(8,img.width//2), max(8,img.height//2)), Image.Resampling.BILINEAR)
            self.messages.put(("render", version, img, small, center, scale, size, count, mx))
        except Exception as exc:
            self.messages.put(("render_error", str(exc)))

    # [NAUKA] Funkcja _show_image grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, img. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: ImageTk.PhotoImage, self.canvas.coords, self._selection_outline, self.canvas.delete, self.canvas.create_image.
    def _show_image(self, img):
        self.photo = ImageTk.PhotoImage(img)
        if self.image_item is None:
            self.canvas.delete("all")
            self.image_item = self.canvas.create_image(0, 0, anchor="nw", image=self.photo)
        else:
            self.canvas.itemconfig(self.image_item, image=self.photo)
        self.canvas.coords(self.image_item, 0, 0)
        self._selection_outline()

    # [NAUKA] Cel funkcji opisuje także poniższy docstring. Funkcja realizuje operację preview.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.root.after.
    def preview(self):
        """Coalesce previews without blocking the wheel event queue."""
        if not self.preview_source or self.preview_after is not None:
            return
        self.preview_after = self.root.after(12, self._preview_frame)

    # [NAUKA] Funkcja _preview_frame grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self._async, self._canvas_size.
    def _preview_frame(self):
        self.preview_after = None
        if not self.preview_source or self.preview_busy or self.drag_start is not None:
            return
        self.preview_busy = True
        self._async(self._preview_worker, self.preview_epoch, self.preview_source,
                    self.preview_small, (self.center, self.scale, self._canvas_size()))

    # [NAUKA] Wykonuje etap pracy poza głównym przepływem GUI; wynik jest przekazywany przez mechanizm komunikacji użyty poniżej.
    # Wejście: self, epoch, source, low, view. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: low.transform, frame.resize, self.messages.put, image.resize, max.
    def _preview_worker(self, epoch, source, low, view):
        # Pillow work only. Tk is touched exclusively by _poll on the main thread.
        image, prev_center, prev_scale = source
        center, scale, (w,h) = view
        frame = None
        try:
            a = prev_scale/scale
            c = (center[0]-prev_center[0])*prev_scale+image.width/2-w*a/2
            f = (prev_center[1]-center[1])*prev_scale+image.height/2-h*a/2
            if low is None:
                low = image.resize((max(8,image.width//2),max(8,image.height//2)), Image.Resampling.BILINEAR)
            pw, ph = max(8,w//2), max(8,h//2)
            frame = low.transform((pw,ph), Image.Transform.AFFINE,
                (a*low.width/image.width*w/pw,0,c*low.width/image.width,
                 0,a*low.height/image.height*h/ph,f*low.height/image.height),
                resample=Image.Resampling.BILINEAR,fillcolor=MAP_BG)
            frame = frame.resize((w,h),Image.Resampling.NEAREST)
        finally:
            self.messages.put(("preview",epoch,frame,view))

    # [NAUKA] Funkcja on_wheel grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, event. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.zoom, abs.
    def on_wheel(self, event):
        if not self.current_ds:
            return
        delta = event.delta / 120 if abs(event.delta) >= 120 else event.delta / 80
        self.zoom(event.x, event.y, delta)

    # [NAUKA] Funkcja zoom_center grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, direction. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self._canvas_size, self.zoom.
    def zoom_center(self, direction):
        w, h = self._canvas_size()
        self.zoom(w / 2, h / 2, direction)

    # [NAUKA] Wyznacza docelowe przybliżenie mapy i położenie środka względem wskazanego punktu.
    # Wejście: self, x, y, turns. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self._canvas_size, max, min, self.root.after_cancel, self.osm_tiles.cancel_obsolete.
    def zoom(self, x, y, turns):
        if not self.current_ds:
            return
        w, h = self._canvas_size()
        turns = max(-5, min(5, turns))
        # Kolo myszy aktualizuje cel animacji, nie blokuje UI przeliczaniem mapy.
        base_scale, base_center = (self.zoom_goal if self.zoom_goal else
                                    (self.scale, self.center))
        old_scale = base_scale
        wx = base_center[0] + (x - w/2) / old_scale
        wy = base_center[1] - (y - h/2) / old_scale
        new_scale = min(25.0, max(0.00001, old_scale * (1.18 ** turns)))
        new_center = (wx - (x - w/2)/new_scale,
                      wy + (y - h/2)/new_scale)
        self.zoom_goal = (new_scale, new_center)
        # Kazdy ruch uniewaznia poprzednie bitmapy renderowane w tle.
        self.render_version += 1
        if self.render_after_id is not None:
            self.root.after_cancel(self.render_after_id)
            self.render_after_id = None
        if self.zoom_after is None:
            self.osm_tiles.cancel_obsolete()
            self.zoom_after = self.root.after(14, self._animate_zoom)

    # [NAUKA] Wykonuje kolejne kroki animacji przybliżenia zamiast skokowo zmienić cały widok.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.preview, self.schedule_render, self._schedule_bdot, self.root.after, abs.
    def _animate_zoom(self):
        self.zoom_after = None
        if not self.zoom_goal:
            return
        target_scale, (tx, ty) = self.zoom_goal
        # Smooth exponential easing on scale gives steady motion in screen space.
        k = 0.42
        old_scale = self.scale
        self.scale *= (target_scale / self.scale) ** k
        inverse_delta = 1/target_scale - 1/old_scale
        fraction = (1/self.scale - 1/old_scale)/inverse_delta if abs(inverse_delta)>1e-15 else k
        self.center = (self.center[0] + (tx - self.center[0])*fraction,
                       self.center[1] + (ty - self.center[1])*fraction)
        self.preview()
        if (abs(math.log(max(self.scale,1e-12) / target_scale)) < 0.003
                and abs(self.center[0]-tx)*self.scale < 0.4
                and abs(self.center[1]-ty)*self.scale < 0.4):
            self.scale, self.center = target_scale, (tx, ty)
            self.zoom_goal = None
            self.preview()
            self.schedule_render(30)
            self._schedule_bdot(300)
        else:
            self.zoom_after = self.root.after(16, self._animate_zoom)

    # [NAUKA] Funkcja on_press grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, event. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.hide_hover, self.osm_tiles.cancel_obsolete, self.canvas.focus_set, self.root.after_cancel.
    def on_press(self, event):
        if self.current_ds:
            self.zoom_goal = None
            if self.zoom_after is not None:
                self.root.after_cancel(self.zoom_after)
                self.zoom_after = None
            self.hide_hover()
            self.preview_epoch += 1
            self.osm_tiles.cancel_obsolete()
            self.canvas.focus_set()
            self.render_version += 1
            self.drag_start = (event.x, event.y)
            self.drag_distance = 0

    # [NAUKA] Reaguje na przeciąganie myszą i przesuwa podgląd mapy.
    # Wejście: self, event. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: abs, self.canvas.move.
    def on_drag(self, event):
        if not self.drag_start:
            return
        old_x, old_y = self.drag_start
        dx, dy = event.x - old_x, event.y - old_y
        self.drag_distance += abs(dx) + abs(dy)
        self.drag_start = (event.x, event.y)
        self.center = (self.center[0] - dx / self.scale,
                       self.center[1] + dy / self.scale)
        # Translation is handled by Tk's canvas: no bitmap transform per mouse event.
        if self.image_item is not None:
            self.canvas.move(self.image_item, dx, dy)
            self.canvas.move("selection", dx, dy)

    # [NAUKA] Funkcja on_release grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, event. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.select_at, self.schedule_render, self._schedule_bdot.
    def on_release(self, event):
        if not self.drag_start:
            return
        self.drag_start = None
        if self.drag_distance < 5:
            self.select_at(event.x, event.y)
        else:
            self.schedule_render(70)
            self._schedule_bdot(270)

    # [NAUKA] Funkcja select_at grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, x, y. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self._canvas_size, next, self.selected_label.config, self._selection_outline, self._async.
    def select_at(self, x, y):
        if not self.current_ds:
            return
        w, h = self._canvas_size()
        px = self.center[0] + (x - w / 2) / self.scale
        py = self.center[1] - (y - h / 2) / self.scale
        chosen = next((feat for feat in reversed(self.current_ds.features)
                       if contains_point(feat, px, py)), None)
        if chosen is None:
            return
        self.selected_id = chosen.h3_id
        if self.compare_mode:
            if chosen.h3_id not in self.compare_ids:
                self.compare_ids.append(chosen.h3_id)
            if len(self.compare_ids) >= 2:
                self.compare_mode = False
                ids = tuple(self.compare_ids[:2])
                self._set_status("Porównuję heksagony A i B — pobieram atrybuty…")
                self._async(self._comparison_worker, self.active_level, self.current_ds.table, ids)
            else:
                self._set_status(f"Wybrano A: {chosen.h3_id}. Wskaż heksagon B.")
        self.selected_label.config(text=f"HEKSAGON {self.active_level}:  {chosen.h3_id}")
        self._selection_outline()
        self._async(self._selection_worker, self.load_version, self.current_ds.table, chosen.h3_id)

    # [NAUKA] Funkcja _selection_outline grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.canvas.delete, self._canvas_size, self.current_ds.lookup.get, self.canvas.create_text, enumerate.
    def _selection_outline(self):
        self.canvas.delete("selection")
        if not self.current_ds:
            return
        selections = [(self.selected_id, "#ffffff", "") ] if self.selected_id else []
        if self.compare_ids:
            selections = [(hid, "#65d9fa" if i == 0 else "#fff078", "A" if i == 0 else "B")
                          for i, hid in enumerate(self.compare_ids[:2])]
        w, h = self._canvas_size()
        for hid, color, tag in selections:
            feat = self.current_ds.lookup.get(hid)
            if not feat:
                continue
            a,b,c,d=feat.bbox
            if c < self.center[0]-w/self.scale or a > self.center[0]+w/self.scale:
                continue
            for poly in feat.polygons:
                for ring in poly:
                    xy = []
                    for pt in ring:
                        xy.extend(((pt[0] - self.center[0]) * self.scale + w / 2,
                                   (self.center[1] - pt[1]) * self.scale + h / 2))
                    if len(xy) >= 6:
                        self.canvas.create_line(*xy, fill=color, width=3,
                                                tags="selection", smooth=False)
            if tag:
                px = ((a+c)/2 - self.center[0])*self.scale+w/2
                py = (self.center[1] - (b+d)/2)*self.scale+h/2
                self.canvas.create_text(px,py,text=tag,fill=color,
                                        font=("Segoe UI",17,"bold"),tags="selection")


    # [NAUKA] Wykonuje etap pracy poza głównym przepływem GUI; wynik jest przekazywany przez mechanizm komunikacji użyty poniżej.
    # Wejście: self, version, table, h3_id. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.messages.put, closing, RuntimeError, open_db, conn.cursor.
    def _selection_worker(self, version, table, h3_id):
        try:
            fields = ["h3_id", "resolution", *self.available_metrics]
            with closing(open_db(self.cfg)) as conn:
                # [NAUKA] Kursor wysyła SQL i odbiera wynik; blok with zamyka kursor po zakończeniu.
                with conn.cursor() as cur:
                    cur.execute(sql.SQL("SELECT {} FROM grid.{} WHERE h3_id=%s").format(
                        sql.SQL(", ").join(map(sql.Identifier, fields)), sql.Identifier(table)),
                        (h3_id,))
                    record = cur.fetchone()
            if record is None:
                raise RuntimeError("Nie znaleziono wskazanego heksagonu.")
            self.messages.put(("selection", version, h3_id, fields, record, None))
        except Exception as exc:
            self.messages.put(("selection", version, h3_id, None, None, str(exc)))

    # [NAUKA] Funkcja open_table grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: tk.Toplevel, self.table_window.title, self.table_window.geometry, self.table_window.configure, tk.Frame.
    def open_table(self):
        if not self.connected or not self.current_ds:
            messagebox.showinfo("Brak danych", "Najpierw uruchom mapę.")
            return
        if self.table_window and self.table_window.winfo_exists():
            self.table_window.lift()
            return
        self.table_window = tk.Toplevel(self.root)
        self.table_window.title(f"Tabela atrybutów • H3 {self.active_level} • BDOT10K")
        self.table_window.geometry("1190x570")
        self.table_window.configure(bg=PANEL)
        self.table_level = self.active_level
        bar = tk.Frame(self.table_window, bg=PANEL, pady=8, padx=10)
        bar.pack(fill="x")
        tk.Button(bar, text="◀ Poprzednia", command=lambda: self.change_page(-1),
                  bg="#294154", fg=TXT, relief="flat", padx=14).pack(side="left")
        tk.Button(bar, text="Następna ▶", command=lambda: self.change_page(1),
                  bg="#294154", fg=TXT, relief="flat", padx=14).pack(side="left", padx=8)
        self.page_label = self._label(bar, "Ładowanie…", 10, MUTED)
        self.page_label.pack(side="left", padx=18)
        pane = tk.Frame(self.table_window, bg=PANEL)
        pane.pack(fill="both", expand=True, padx=10, pady=10)
        cols = ["h3_id", "resolution", *self.available_metrics]
        self.full_tree = ttk.Treeview(pane, columns=cols, show="headings")
        for col in cols:
            self.full_tree.heading(col, text=attribute_label(col, not self.simple_mode))
            self.full_tree.column(col, width=170 if col != "h3_id" else 190, anchor="e" if col != "h3_id" else "w")
        xsc = ttk.Scrollbar(pane, orient="horizontal", command=self.full_tree.xview)
        ysc = ttk.Scrollbar(pane, orient="vertical", command=self.full_tree.yview)
        self.full_tree.configure(xscrollcommand=xsc.set, yscrollcommand=ysc.set)
        self.full_tree.grid(row=0, column=0, sticky="nsew")
        xsc.grid(row=1, column=0, sticky="ew")
        ysc.grid(row=0, column=1, sticky="ns")
        pane.grid_rowconfigure(0, weight=1)
        pane.grid_columnconfigure(0, weight=1)
        self.table_page = 0
        self.request_table_page()

    # [NAUKA] Funkcja change_page grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, direction. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: len, self.request_table_page.
    def change_page(self, direction):
        count = len(self.datasets[TABLES[self.table_level]].features)
        new_page = self.table_page + direction
        if 0 <= new_page * self.table_page_size < count:
            self.table_page = new_page
            self.request_table_page()

    # [NAUKA] Funkcja request_table_page grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.page_label.config, self._async, self.table_window.winfo_exists.
    def request_table_page(self):
        if not self.table_window or not self.table_window.winfo_exists():
            return
        self.table_req += 1
        request = self.table_req
        table = TABLES[self.table_level]
        offset = self.table_page * self.table_page_size
        self.page_label.config(text=f"Wczytywanie rekordów od {offset + 1}…")
        self._async(self._table_worker, request, table, offset)

    # [NAUKA] Wykonuje etap pracy poza głównym przepływem GUI; wynik jest przekazywany przez mechanizm komunikacji użyty poniżej.
    # Wejście: self, request, table, offset. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.messages.put, closing, open_db, conn.cursor, cur.execute.
    def _table_worker(self, request, table, offset):
        try:
            cols = ["h3_id", "resolution", *self.available_metrics]
            with closing(open_db(self.cfg)) as conn:
                # [NAUKA] Kursor wysyła SQL i odbiera wynik; blok with zamyka kursor po zakończeniu.
                with conn.cursor() as cur:
                    cur.execute(sql.SQL("SELECT {} FROM grid.{} ORDER BY h3_id LIMIT %s OFFSET %s").format(
                        sql.SQL(", ").join(map(sql.Identifier, cols)), sql.Identifier(table)),
                        (self.table_page_size, offset))
                    rows = cur.fetchall()
            self.messages.put(("table_page", request, cols, rows, None))
        except Exception as exc:
            self.messages.put(("table_page", request, None, None, str(exc)))

    # [NAUKA] Funkcja _table_show grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, cols, rows. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.full_tree.delete, self.page_label.config, self.full_tree.insert, self.table_window.winfo_exists, self.full_tree.get_children.
    def _table_show(self, cols, rows):
        if not self.table_window or not self.table_window.winfo_exists():
            return
        self.full_tree.delete(*self.full_tree.get_children())
        for row in rows:
            self.full_tree.insert("", "end", values=[fmt(cell) for cell in row])
        first = self.table_page * self.table_page_size + 1
        self.page_label.config(text=f"H3 {self.table_level} • rekordy {first}–{first + len(rows)-1} / {len(self.datasets[TABLES[self.table_level]].features)} • {len(cols)} kolumn")

    # [NAUKA] Funkcja export_csv grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: filedialog.asksaveasfilename, self._set_status, self._async, messagebox.showinfo.
    def export_csv(self):
        if not self.connected or not self.current_ds:
            messagebox.showinfo("Brak danych", "Najpierw uruchom mapę.")
            return
        name = f"BDOT10K_H3_{self.active_level}_EPSG3857.csv"
        output = filedialog.asksaveasfilename(
            title="Zapisz tabelę agregacji do CSV", defaultextension=".csv",
            initialfile=name, filetypes=[("Pliki CSV", "*.csv")])
        if not output:
            return
        self._set_status("Eksport wszystkich heksagonów do CSV…")
        self._async(self._export_worker, self.current_ds.table, output)

    # [NAUKA] Wykonuje etap pracy poza głównym przepływem GUI; wynik jest przekazywany przez mechanizm komunikacji użyty poniżej.
    # Wejście: self, table, path. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.messages.put, closing, open_db, conn.cursor, cur.execute.
    def _export_worker(self, table, path):
        total = 0
        try:
            cols = ["h3_id", "resolution", *self.available_metrics]
            with closing(open_db(self.cfg)) as conn:
                with conn.cursor(name="h3_tk_export") as cur:
                    cur.itersize = 500
                    cur.execute(sql.SQL("SELECT {} FROM grid.{} ORDER BY h3_id").format(
                        sql.SQL(", ").join(map(sql.Identifier, cols)), sql.Identifier(table)))
                    with open(path, "w", newline="", encoding="utf-8-sig") as f:
                        writer = csv.writer(f, delimiter=";")
                        writer.writerow(cols)
                        for row in cur:
                            writer.writerow(["" if v is None else str(v) for v in row])
                            total += 1
            self.messages.put(("export", path, total, None))
        except Exception as exc:
            self.messages.put(("export", path, total, str(exc)))


    # [NAUKA] Funkcja _export_snapshot grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: tuple, self._canvas_size, self.osm_var.get, self.opacity_var.get, self.show_h3.get.
    def _export_snapshot(self):
        overlay = tuple(self.bdot_features) if self.bdot_var.get() and self.scale >= MIN_DETAIL_SCALE else ()
        return (self.current_ds, self.active_metric, self.active_level,
                self.center, self.scale, self._canvas_size(),
                self.osm_var.get(), self.opacity_var.get(), self.selected_id, overlay, self.show_h3.get(), self.osm_tiles)

    # [NAUKA] Funkcja export_map_png grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: filedialog.asksaveasfilename, self._export_snapshot, self._set_status, self._async, messagebox.showinfo.
    def export_map_png(self):
        if not self.current_ds or self.active_metric not in self.current_ds.metrics:
            messagebox.showinfo("Mapa H3", "Najpierw uruchom mapę.")
            return
        name = f"Mapa_BDOT10K_H3_{self.active_level}_EPSG3857.png"
        output = filedialog.asksaveasfilename(title="Eksport mapy PNG", initialfile=name,
                                               defaultextension=".png",
                                               filetypes=[("Obraz PNG", "*.png")])
        if not output:
            return
        snapshot = self._export_snapshot()
        self._set_status("Tworzenie mapy PNG w wysokiej rozdzielczości…")
        self._async(self._export_map_worker, output, snapshot)

    # [NAUKA] Funkcja _create_map_image grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, snapshot. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: prepare_export_image, partial, metric_label, metric_units.
    def _create_map_image(self, snapshot):
        ds, metric, level, center, scale, size, use_osm, opacity, selected, bdot, show_h3, provider = snapshot
        return prepare_export_image(partial(draw_map, show_h3=show_h3), ds, metric, level, center, scale, size,
                                    provider, use_osm, opacity,
                                    metric_label(metric, not self.simple_mode), metric_units(metric), selected,
                                    bdot_features=bdot)

    # [NAUKA] Wykonuje etap pracy poza głównym przepływem GUI; wynik jest przekazywany przez mechanizm komunikacji użyty poniżej.
    # Wejście: self, path, snapshot. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self._create_map_image, image.save, self.messages.put, str.
    def _export_map_worker(self, path, snapshot):
        try:
            image = self._create_map_image(snapshot)
            image.save(path, format="PNG", optimize=True)
            self.messages.put(("file_export", "Eksport PNG", path, None))
        except Exception as exc:
            self.messages.put(("file_export", "Eksport PNG", path, str(exc)))

    # [NAUKA] Funkcja export_report_pdf grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: filedialog.asksaveasfilename, self._export_snapshot, dict, self._set_status, self._async.
    def export_report_pdf(self):
        if not self.current_ds or self.active_metric not in self.current_ds.metrics:
            messagebox.showinfo("Raport H3", "Najpierw uruchom mapę.")
            return
        name = f"Raport_BDOT10K_H3_{self.active_level}_EPSG3857.pdf"
        output = filedialog.asksaveasfilename(title="Eksport raportu PDF", initialfile=name,
                                               defaultextension=".pdf",
                                               filetypes=[("Dokument PDF", "*.pdf")])
        if not output:
            return
        snapshot = self._export_snapshot()
        cfg = dict(self.cfg)
        cols = [c for c in self.available_metrics if c.startswith(("area_", "length_", "count_"))]
        self._set_status("Przygotowywanie raportu PDF ze statystykami BDOT10K…")
        self._async(self._report_worker, output, snapshot, cfg, cols)

    # [NAUKA] Wykonuje etap pracy poza głównym przepływem GUI; wynik jest przekazywany przez mechanizm komunikacji użyty poniżej.
    # Wejście: self, path, snapshot, cfg, cols. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: dict, self._create_map_image, export_pdf, self.messages.put, sql.SQL('COALESCE(SUM({}), 0)').format.
    def _report_worker(self, path, snapshot, cfg, cols):
        try:
            ds, metric, level, *_args = snapshot
            # Read-only aggregation of 64 already-computed columns, NO table updates.
            expressions = [sql.SQL("COALESCE(SUM({}), 0)").format(sql.Identifier(col))
                           for col in cols]
            with closing(open_db(cfg)) as conn:
                # [NAUKA] Kursor wysyła SQL i odbiera wynik; blok with zamyka kursor po zakończeniu.
                with conn.cursor() as cur:
                    cur.execute(sql.SQL("SELECT {} FROM grid.{}").format(
                        sql.SQL(", ").join(expressions), sql.Identifier(ds.table)))
                    result = cur.fetchone()
            totals = dict(zip(cols, result))
            image = self._create_map_image(snapshot)
            export_pdf(path, image, level, ds.table, metric, metric_label(metric, not self.simple_mode),
                       metric_units(metric), ds.metrics[metric], totals, cols,
                       selected_id=snapshot[8], osm_enabled=snapshot[6], attribution=snapshot[11].attribution,
                       connection_label=f"{cfg['host']}:{cfg['port']} / {cfg['dbname']}")
            self.messages.put(("file_export", "Raport PDF", path, None))
        except Exception as exc:
            self.messages.put(("file_export", "Raport PDF", path, str(exc)))



    # ------------------ Wyszukiwanie lokalizacji ------------------
    # [NAUKA] Funkcja search_place grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, _event. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.place_var.get().strip, self.search_btn.config, self._set_status, self._async, messagebox.showinfo.
    def search_place(self, _event=None):
        if not self.current_ds:
            messagebox.showinfo("Wyszukiwarka", "Najpierw połącz się z PostGIS.")
            return
        query = self.place_var.get().strip()
        if len(query) < 3:
            messagebox.showinfo("Wyszukiwarka", "Podaj nazwę miejscowości lub ulicy (minimum 3 znaki).")
            return
        self.place_req += 1
        req = self.place_req
        self.search_btn.config(state="disabled", text="Wyszukiwanie…")
        self._set_status("Wyszukiwanie w OpenStreetMap Nominatim…")
        self._async(self._place_worker, req, query, self.current_ds.bounds)

    # [NAUKA] Wykonuje etap pracy poza głównym przepływem GUI; wynik jest przekazywany przez mechanizm komunikacji użyty poniżej.
    # Wejście: self, req, query, bounds. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: find_place, self.messages.put, str.
    def _place_worker(self, req, query, bounds):
        try:
            results = find_place(query, bounds)
            self.messages.put(("place_results", req, results, None))
        except Exception as exc:
            self.messages.put(("place_results", req, [], str(exc)))

    # [NAUKA] Funkcja show_places grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, results. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: tk.Toplevel, dlg.title, dlg.geometry, dlg.configure, tk.Listbox.
    def show_places(self, results):
        dlg = tk.Toplevel(self.root)
        dlg.title("Wybierz wynik wyszukiwania")
        dlg.geometry("670x280")
        dlg.configure(bg=PANEL)
        self._label(dlg, "ZNALEZIONE MIEJSCA — kliknij dwukrotnie", 12, bold=True).pack(padx=14,pady=12)
        lb = tk.Listbox(dlg, bg="#102333", fg=TXT, selectbackground="#246a51",
                        font=("Segoe UI", 10), selectmode="browse")
        lb.pack(fill="both", expand=True, padx=12, pady=9)
        for result in results:
            lb.insert(tk.END, result['name'])
        # [NAUKA] Funkcja choose grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Wejście: _.
        # Ważne wywołania w tym bloku: lb.curselection, dlg.destroy, self.goto_place.
        def choose(_=None):
            sel = lb.curselection()
            if sel:
                dlg.destroy()
                self.goto_place(results[sel[0]])
        lb.bind("<Double-Button-1>", choose)
        tk.Button(dlg, text="PRZEJDŹ DO MIEJSCA", command=choose,
                  bg=GREEN, fg="#062016", relief="flat", pady=8).pack(fill="x", padx=12,pady=9)

    # [NAUKA] Funkcja goto_place grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, result. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: max, self.schedule_render, self.preview, self._schedule_bdot, self._set_status.
    def goto_place(self, result):
        self.zoom_goal = None
        self.center = result['point']
        self.scale = max(self.scale, 0.25)
        self.selected_id = None
        self.schedule_render(0)
        self.preview()
        self._schedule_bdot(360)
        self._set_status("Znaleziono: " + result['name'][:140])

    # -------------------- Porównanie dwóch heksagonów --------------------
    # [NAUKA] Funkcja start_compare grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.compare_btn.config, self._selection_outline, self._set_status, messagebox.showinfo.
    def start_compare(self):
        if not self.current_ds:
            messagebox.showinfo("Porównanie", "Najpierw połącz się z bazą.")
            return
        self.compare_ids = []
        self.compare_mode = True
        self.compare_btn.config(text="A → B: kliknij dwie komórki")
        self._selection_outline()
        self._set_status("TRYB PORÓWNYWANIA: kliknij pierwszy heksagon (A).")

    # [NAUKA] Funkcja on_compare_click grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, event. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.select_at, self.start_compare.
    def on_compare_click(self, event):
        if not self.compare_mode:
            self.start_compare()
        self.select_at(event.x, event.y)
        return "break"

    # [NAUKA] Wykonuje etap pracy poza głównym przepływem GUI; wynik jest przekazywany przez mechanizm komunikacji użyty poniżej.
    # Wejście: self, level, table, ids. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.messages.put, closing, len, RuntimeError, open_db.
    def _comparison_worker(self, level, table, ids):
        try:
            fields = ["h3_id", "resolution", *self.available_metrics]
            with closing(open_db(self.cfg)) as conn:
                # [NAUKA] Kursor wysyła SQL i odbiera wynik; blok with zamyka kursor po zakończeniu.
                with conn.cursor() as cur:
                    cur.execute(sql.SQL("SELECT {} FROM grid.{} WHERE h3_id = ANY(%s)").format(
                        sql.SQL(",").join(map(sql.Identifier, fields)),sql.Identifier(table)), (list(ids),))
                    rows = {str(row[0]): row for row in cur.fetchall()}
            if len(rows) != 2:
                raise RuntimeError("Nie znaleziono obu heksagonów w tabeli agregacji.")
            self.messages.put(("comparison",level,ids,fields,rows,None))
        except Exception as exc:
            self.messages.put(("comparison",level,ids,None,None,str(exc)))

    # [NAUKA] Funkcja show_comparison grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, ids, fields, rows. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.compare_btn.config, tk.Toplevel, dlg.title, dlg.geometry, dlg.configure.
    def show_comparison(self, ids, fields, rows):
        self.compare_btn.config(text="⇄  PORÓWNAJ DWA HEKSAGONY")
        dlg = tk.Toplevel(self.root)
        dlg.title(f"Porównanie heksagonów H3 {self.active_level}")
        dlg.geometry("1180x650")
        dlg.configure(bg=PANEL)
        self._label(dlg, "PORÓWNANIE OBSZARÓW — wszystkie 64 agregacje BDOT10K", 13, bold=True).pack(anchor="w",padx=15,pady=13)
        self._label(dlg, f"A: {ids[0]}     B: {ids[1]}     •    różnica = B − A", 10, MUTED).pack(anchor="w",padx=15)
        frame=tk.Frame(dlg,bg=PANEL)
        frame.pack(fill="both",expand=True,padx=12,pady=12)
        tree=ttk.Treeview(frame,columns=("a","b","diff"),show="tree headings")
        tree.heading("#0",text="Atrybut BDOT10K")
        tree.heading("a",text="Obszar A")
        tree.heading("b",text="Obszar B")
        tree.heading("diff",text="Różnica (B − A)")
        tree.column("#0",width=600,stretch=True)
        for c in ("a","b","diff"):
            tree.column(c,width=150,anchor="e")
        sb=ttk.Scrollbar(frame,command=tree.yview)
        tree.configure(yscrollcommand=sb.set)
        tree.pack(side="left",fill="both",expand=True)
        sb.pack(side="right",fill="y")
        for index, col in enumerate(fields):
            va,vb=rows[ids[0]][index],rows[ids[1]][index]
            diff=(float(vb or 0)-float(va or 0)) if index>1 else None
            tree.insert("","end",text=attribute_label(col,not self.simple_mode),
                 values=(fmt(va),fmt(vb),fmt(diff)))
        self._set_status("Porównano dwie komórki H3.")

    # -------------------- Podpowiedzi przy kursorze --------------------
    # [NAUKA] Funkcja hide_hover grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, _event. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.canvas.delete, self.root.after_cancel.
    def hide_hover(self, _event=None):
        if self.hover_job is not None:
            self.root.after_cancel(self.hover_job)
            self.hover_job = None
        self.canvas.delete("hover_tip")

    # [NAUKA] Funkcja on_hover grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, event. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.hide_hover, self.root.after, self._show_hover.
    def on_hover(self, event):
        if self.drag_start or self.zoom_goal or not self.current_ds:
            self.hide_hover()
            return
        self.hide_hover()
        x, y = event.x, event.y
        self.hover_job = self.root.after(200,lambda: self._show_hover(x,y))

    # [NAUKA] Funkcja _show_hover grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, x, y. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self._canvas_size, self.canvas.create_text, self.canvas.bbox, self.bdot_var.get, hover_feature.
    def _show_hover(self,x,y):
        self.hover_job = None
        if not self.current_ds or self.drag_start or self.zoom_goal:
            return
        w,h=self._canvas_size()
        px=self.center[0]+(x-w/2)/self.scale
        py=self.center[1]-(y-h/2)/self.scale
        text=''
        if self.bdot_var.get() and self.bdot_features and self.scale >= MIN_DETAIL_SCALE:
            obj=hover_feature(self.bdot_features,px,py,5/self.scale)
            if obj:
                text=code_label(obj.layer,not self.simple_mode)
        if not text and self.show_h3.get():
            for feat in self.current_ds.nearby((px,py,px,py)):
                if contains_point(feat,px,py):
                    v=self.current_ds.metrics[self.active_metric].get(feat.h3_id,0)
                    text=f"H3 {self.active_level}  |  {metric_label(self.active_metric,not self.simple_mode)}: {fmt(v)}"
                    if not self.simple_mode:
                        text+=f"  |  ID {feat.h3_id}"
                    break
        if not text:
            return
        # Dymek nie może być poza widokiem mapy.
        text=text[:120]
        tx,ty=min(x+18,max(10,w-400)), min(y+18,max(10,h-45))
        font=("Segoe UI", 9)
        tid=self.canvas.create_text(tx+9,ty+8,text=text,anchor="nw",font=font,
                                    fill=TXT,tags="hover_tip",width=min(460,w-35))
        rect=self.canvas.bbox(tid)
        if rect:
            bgid=self.canvas.create_rectangle(rect[0]-7,rect[1]-4,rect[2]+7,rect[3]+4,
                       fill="#102b33",outline=GREEN,width=1,tags="hover_tip")
            self.canvas.tag_lower(bgid,tid)

# [NAUKA] Tworzy główne okno Tkinter, pokazuje logowanie i uruchamia pętlę zdarzeń mainloop.
# Ważne wywołania w tym bloku: tk.Tk, LoginView, root.mainloop, GISApp.
def main():
    root = tk.Tk()
    from gis_app import GISApp
    LoginView(root, lambda mode: GISApp(root, mode))
    # [NAUKA] Główna pętla obsługuje kliknięcia, odświeżanie i callbacki; działa do zamknięcia aplikacji.
    root.mainloop()


# [NAUKA] Kod uruchomi się tutaj tylko przy bezpośrednim wykonaniu pliku, nie przy jego zwykłym imporcie.
if __name__ == "__main__":
    main()
