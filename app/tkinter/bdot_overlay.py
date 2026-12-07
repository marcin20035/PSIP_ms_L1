"""Odczyt obiektow BDOT10K z PostGIS i rysowanie ich na mapie EPSG:3857.

Widoczne obiekty pobieramy tylko z aktualnego obszaru mapy, na zadanie
uzytkownika. Nie zmieniamy ani nie importujemy danych w PostgreSQL.
"""
from __future__ import annotations

from dataclasses import dataclass
from contextlib import closing
import json
import math

from PIL import Image, ImageDraw
from psycopg2 import sql


MIN_DETAIL_SCALE = 0.035  # px na metr EPSG:3857; szeroki widok powiatu pomija szczegoly
MAX_LAYER_FEATURES = 1700
MAX_VISIBLE_FEATURES = 18000

# Kolory sa dobierane na podstawie typu geometrii. Przezroczystosc H3
# ustawiana jest niezaleznie w glownym module aplikacji.
KIND_COLORS = {
    "polygon": (248, 198, 86, 174),
    "line": (238, 113, 81, 240),
    "point": (166, 111, 237, 245),
}

KNOWN_LABELS = {
    "ot_bubd_a": "Budynki",
    "ot_skdr_l": "Siec drogowa",
    "ot_swrm_l": "Siec wodna",
}


@dataclass(frozen=True)
class BDOTFeature:
    layer: str
    kind: str
    geometry: dict
    bbox: tuple | None = None


# [NAUKA] Cel funkcji opisuje także poniższy docstring. Funkcja realizuje operację _feature_bounds.
# Wejście: geom.
# Ważne wywołania w tym bloku: geom.get, walk, isinstance, min, max.
def _feature_bounds(geom):
    """Raz obliczamy ramkę obiektu; hover nie przegląda każdej geometrii przy każdym ruchu myszy."""
    coords = geom.get("coordinates", [])
    points = []
    # [NAUKA] Funkcja walk grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: x.
    # Ważne wywołania w tym bloku: isinstance, len, points.append, walk.
    def walk(x):
        if not isinstance(x, (list, tuple)) or not x:
            return
        if isinstance(x[0], (int, float)):
            if len(x)>=2:
                points.append((x[0],x[1]))
        else:
            for y in x:
                walk(y)
    walk(coords)
    if not points:
        return None
    return (min(p[0] for p in points),min(p[1] for p in points),
            max(p[0] for p in points),max(p[1] for p in points))


# [NAUKA] Otwiera połączenie z PostgreSQL według ustawień przekazanych w kodzie lub środowisku.
# Wejście: cfg.
# Ważne wywołania w tym bloku: psycopg2.connect, local_db_host.
def connect(cfg):
    import psycopg2
    from local_policy import local_db_host
    return psycopg2.connect(host=local_db_host(cfg["host"]), port=cfg["port"],
                            dbname=cfg["dbname"], user=cfg["user"],
                            password=cfg["password"], connect_timeout=8,
                            application_name="PSIP_Tkinter_BDOT_readonly",
                            options="-c default_transaction_read_only=on")


# [NAUKA] Funkcja list_layers grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: cfg.
# Ważne wywołania w tym bloku: closing, connect, conn.cursor, cur.execute, cur.fetchall.
def list_layers(cfg):
    with closing(connect(cfg)) as conn:
        with conn.cursor() as cur:
            cur.execute("""SELECT table_name, geometry_kind
                           FROM bdot._import_manifest
                           WHERE geometry_kind IN ('polygon','line','point')
                           ORDER BY table_name""")
            return cur.fetchall()


# [NAUKA] Funkcja viewport_bounds grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: center, scale, size, padding.
# Ważne wywołania w tym bloku: max.
def viewport_bounds(center, scale, size, padding=1.0):
    w, h = size
    cx, cy = center
    dx = w / (2 * max(scale, 1e-9)) * padding
    dy = h / (2 * max(scale, 1e-9)) * padding
    return (cx - dx, cy - dy, cx + dx, cy + dy)


# [NAUKA] Funkcja bounds_contains grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: outer, inner.
def bounds_contains(outer, inner):
    return (outer and outer[0] <= inner[0] and outer[1] <= inner[1]
            and outer[2] >= inner[2] and outer[3] >= inner[3])


# [NAUKA] Cel funkcji opisuje także poniższy docstring. Funkcja realizuje operację load_features.
# Wejście: cfg, selected, bounds, scale, kinds.
# Ważne wywołania w tym bloku: max, min, closing, connect, conn.cursor.
def load_features(cfg, selected, bounds, scale, kinds):
    """Krotki odczyt BDOT z indeksem GiST i limitem liczby obiektow.

    Parametryzujemy bbox; nazwy tabel pochodza tylko z manifestu i sa cytowane.
    """
    if scale < MIN_DETAIL_SCALE or not selected:
        return [], 0
    xmin, ymin, xmax, ymax = bounds
    tolerance = max(0.0, min(18.0, 0.30 / scale))
    limit_left = MAX_VISIBLE_FEATURES
    result = []
    truncated = 0
    with closing(connect(cfg)) as conn:
        with conn.cursor() as cur:
            cur.execute("SET statement_timeout = '12000ms'")
            for name in selected:
                if name not in kinds or limit_left <= 0:
                    break
                limit = min(MAX_LAYER_FEATURES, limit_left)
                query = sql.SQL("""SELECT ST_AsGeoJSON(ST_SimplifyPreserveTopology(geom, %s), 1)
                    FROM bdot.{} WHERE geom && ST_MakeEnvelope(%s,%s,%s,%s,3857)
                    LIMIT %s""").format(sql.Identifier(name))
                try:
                    cur.execute(query, (tolerance, xmin, ymin, xmax, ymax, limit + 1))
                    rows = cur.fetchall()
                except Exception:
                    # Jedna uszkodzona geometria/klasa nie blokuje reszty aplikacji.
                    conn.rollback()
                    continue
                if len(rows) > limit:
                    truncated += 1
                for (raw,) in rows[:limit]:
                    if not raw:
                        continue
                    try:
                        geom = json.loads(raw)
                    except (ValueError, TypeError):
                        continue
                    if not geom or geom.get("type") == "GeometryCollection":
                        continue
                    result.append(BDOTFeature(name, kinds[name], geom, _feature_bounds(geom)))
                limit_left -= min(len(rows), limit)
    return result, truncated


# [NAUKA] Funkcja _coords_to_pixels grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: points, center, scale, size.
def _coords_to_pixels(points, center, scale, size):
    w, h = size
    cx, cy = center
    return [((p[0] - cx) * scale + w / 2,
             (cy - p[1]) * scale + h / 2) for p in points]


# [NAUKA] Funkcja _draw_line grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: draw, coords, center, scale, size, color, width.
# Ważne wywołania w tym bloku: _coords_to_pixels, draw.line, len.
def _draw_line(draw, coords, center, scale, size, color, width):
    if len(coords) < 2:
        return
    pts = _coords_to_pixels(coords, center, scale, size)
    draw.line(pts, fill=color, width=width, joint="curve")


# [NAUKA] Funkcja _draw_poly grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: draw, rings, center, scale, size, color, border.
# Ważne wywołania w tym bloku: _coords_to_pixels, draw.polygon, draw.line, len.
def _draw_poly(draw, rings, center, scale, size, color, border):
    if not rings or len(rings[0]) < 3:
        return
    pts = _coords_to_pixels(rings[0], center, scale, size)
    draw.polygon(pts, fill=color)
    draw.line(pts + pts[:1], fill=border, width=1)
    # Dla malych wielokatow otwory bywaja niewidoczne; rysujemy je przezroczysto.
    for hole in rings[1:]:
        if len(hole) >= 3:
            draw.polygon(_coords_to_pixels(hole, center, scale, size), fill=(0, 0, 0, 0))


# [NAUKA] Cel funkcji opisuje także poniższy docstring. Funkcja realizuje operację draw_bdot.
# Wejście: image, features, center, scale, size.
# Ważne wywołania w tym bloku: Image.new, ImageDraw.Draw, Image.alpha_composite(image.convert('RGBA'), layer).convert, KIND_COLORS.get, f.geometry.get.
def draw_bdot(image, features, center, scale, size):
    """Nanies obiekty BDOT na obraz H3 (bez wywolywania Tk)."""
    if not features:
        return image
    w, h = size
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    for f in features:
        typ, coords = f.geometry.get("type"), f.geometry.get("coordinates", [])
        base = KIND_COLORS.get(f.kind, (255, 255, 255, 225))
        try:
            if typ == "Polygon":
                _draw_poly(draw, coords, center, scale, size, base, (248, 220, 125, 230))
            elif typ == "MultiPolygon":
                for poly in coords:
                    _draw_poly(draw, poly, center, scale, size, base, (248, 220, 125, 230))
            elif typ == "LineString":
                _draw_line(draw, coords, center, scale, size, base, 2 if scale < .5 else 3)
            elif typ == "MultiLineString":
                for line in coords:
                    _draw_line(draw, line, center, scale, size, base, 2 if scale < .5 else 3)
            elif typ == "Point":
                for x, y in _coords_to_pixels([coords], center, scale, size):
                    draw.ellipse((x-3,y-3,x+3,y+3), fill=base, outline=(255,255,255,235))
            elif typ == "MultiPoint":
                for x, y in _coords_to_pixels(coords, center, scale, size):
                    draw.ellipse((x-3,y-3,x+3,y+3), fill=base, outline=(255,255,255,235))
        except (IndexError, TypeError, ValueError):
            continue
    return Image.alpha_composite(image.convert("RGBA"), layer).convert(image.mode)


# [NAUKA] Cel funkcji opisuje także poniższy docstring. Funkcja realizuje operację get_objects_at.
# Wejście: cfg, selected, kinds, x, y, radius.
# Ważne wywołania w tym bloku: closing, connect, conn.cursor, cur.execute, sql.Identifier.
def get_objects_at(cfg, selected, kinds, x, y, radius):
    """Oryginalne atrybuty obiektow BDOT blisko punktu (Shift + klik)."""
    results = []
    with closing(connect(cfg)) as conn:
        with conn.cursor() as cur:
            cur.execute("SET statement_timeout = '6000ms'")
            for table in selected:
                if table not in kinds:
                    continue
                q = sql.SQL("""SELECT (to_jsonb(b) - 'geom')::text
                    FROM bdot.{} AS b
                    WHERE b.geom && ST_Expand(ST_SetSRID(ST_MakePoint(%s,%s),3857),%s)
                    AND ST_DWithin(b.geom,ST_SetSRID(ST_MakePoint(%s,%s),3857),%s)
                    LIMIT 5""").format(sql.Identifier(table))
                try:
                    cur.execute(q, (x, y, radius, x, y, radius))
                    for (raw,) in cur.fetchall():
                        results.append((table, json.loads(raw)))
                        if len(results) >= 35:
                            return results
                except Exception:
                    conn.rollback()
                    continue
    return results


# [NAUKA] Cel funkcji opisuje także poniższy docstring. Funkcja realizuje operację hover_feature.
# Wejście: features, x, y, tolerance.
# Ważne wywołania w tym bloku: reversed, f.geometry.get, hypot, max, min.
def hover_feature(features, x, y, tolerance):
    """Wyszukaj widoczny obiekt BDOT przy kursorze bez zapytań do bazy.

    Dla linii i punktów używamy odległości w metrach EPSG:3857,
    dla poligonów zasady even-odd (bez otworów uproszczonych).
    """
    from math import hypot
    # [NAUKA] Funkcja on_ring grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: ring.
    def on_ring(ring):
        inside = False
        if not ring:
            return False
        x1, y1 = ring[-1][:2]
        for pt in ring:
            x2, y2 = pt[:2]
            if (y1 > y) != (y2 > y):
                if x < x1 + (y-y1)*(x2-x1)/(y2-y1):
                    inside = not inside
            x1, y1 = x2, y2
        return inside
    # [NAUKA] Funkcja near_line grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: points.
    # Ważne wywołania w tym bloku: hypot, max, min.
    def near_line(points):
        if not points:
            return False
        xa, ya = points[0][:2]
        if hypot(x-xa,y-ya)<=tolerance:
            return True
        for b in points[1:]:
            xb,yb=b[:2]
            dx,dy=xb-xa,yb-ya
            t=max(0,min(1,((x-xa)*dx+(y-ya)*dy)/max(1e-16,dx*dx+dy*dy)))
            if hypot(x-(xa+dx*t),y-(ya+dy*t)) <= tolerance:
                return True
            xa,ya=xb,yb
        return False
    for f in reversed(features):
        if f.bbox is not None:
            x0,y0,x1,y1=f.bbox
            if x < x0-tolerance or x > x1+tolerance or y < y0-tolerance or y > y1+tolerance:
                continue
        typ=f.geometry.get('type')
        coords=f.geometry.get('coordinates',[])
        if not coords:
            continue
        try:
            if typ == 'Point' and hypot(x-coords[0], y-coords[1]) <= tolerance:
                return f
            if typ == 'MultiPoint' and any(hypot(x-c[0],y-c[1]) <= tolerance for c in coords):
                return f
            if typ == 'LineString' and near_line(coords):
                return f
            if typ == 'MultiLineString' and any(near_line(segment) for segment in coords):
                return f
            polys = [coords] if typ == 'Polygon' else coords if typ == 'MultiPolygon' else []
            for poly in polys:
                if poly and on_ring(poly[0]) and not any(on_ring(r) for r in poly[1:]):
                    return f
        except (ValueError, TypeError, IndexError, ZeroDivisionError):
            continue
    return None
