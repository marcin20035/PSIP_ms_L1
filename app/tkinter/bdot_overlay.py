"""Odczyt obiektow BDOT10K z PostGIS i rysowanie ich na mapie EPSG:3857.

Widoczne obiekty pobieramy tylko z aktualnego obszaru mapy, na zadanie
uzytkownika. Nie zmieniamy ani nie importujemy danych w PostgreSQL.
"""
# Wiersz 1 bloku — Tekst dokumentacji.
# Wiersz 2 bloku — Dalsza część wyrażenia lub tekstu w moduł.
# Wiersz 3 bloku — Dalsza część wyrażenia lub tekstu w moduł.
# Wiersz 4 bloku — Dalsza część wyrażenia lub tekstu w moduł.
from __future__ import annotations
# Udostępnia annotations z modułu __future__.

from dataclasses import dataclass
# Udostępnia dataclass z modułu dataclasses.
from contextlib import closing
# Udostępnia closing z modułu contextlib.
import json
# Udostępnia json.
import math
# Udostępnia math.

from PIL import Image, ImageDraw
# Udostępnia Image, ImageDraw z modułu PIL.
from psycopg2 import sql
# Udostępnia sql z modułu psycopg2.


MIN_DETAIL_SCALE = 0.035  # px na metr EPSG:3857; szeroki widok powiatu pomija szczegoly
# Ustawia MIN_DETAIL_SCALE na 0.035.
MAX_LAYER_FEATURES = 1700
# Ustawia MAX_LAYER_FEATURES na 1700.
MAX_VISIBLE_FEATURES = 18000
# Ustawia MAX_VISIBLE_FEATURES na 18000.

# Kolory sa dobierane na podstawie typu geometrii. Przezroczystosc H3
# ustawiana jest niezaleznie w glownym module aplikacji.
KIND_COLORS = {
# Tworzy słownik dla KIND_COLORS.
    "polygon": (248, 198, 86, 174),
    # Kolejna część danych lub definicji używanej w moduł.
    "line": (238, 113, 81, 240),
    # Kolejna część danych lub definicji używanej w moduł.
    "point": (166, 111, 237, 245),
    # Kolejna część danych lub definicji używanej w moduł.
}
# Domyka słownik lub zbiór.

KNOWN_LABELS = {
# Tworzy słownik dla KNOWN_LABELS.
    "ot_bubd_a": "Budynki",
    # Kolejna część danych lub definicji używanej w moduł.
    "ot_skdr_l": "Siec drogowa",
    # Kolejna część danych lub definicji używanej w moduł.
    "ot_swrm_l": "Siec wodna",
    # Kolejna część danych lub definicji używanej w moduł.
}
# Domyka słownik lub zbiór.


@dataclass(frozen=True)
# Dekorator zmienia sposób działania poniższej definicji.
class BDOTFeature:
# Definiuje klasę BDOTFeature.
    layer: str
    # Deklaruje layer typu str.
    kind: str
    # Deklaruje kind typu str.
    geometry: dict
    # Deklaruje geometry typu dict.
    bbox: tuple | None = None
    # Deklaruje bbox typu tuple | None.


# [NAUKA] Cel funkcji opisuje także poniższy docstring. Funkcja realizuje operację _feature_bounds.
# Wejście: geom.
# Ważne wywołania w tym bloku: geom.get, walk, isinstance, min, max.
def _feature_bounds(geom):
# Cel funkcji opisuje także poniższy docstring. Funkcja realizuje operację _feature_bounds.
    """Raz obliczamy ramkę obiektu; hover nie przegląda każdej geometrii przy każdym ruchu myszy."""
    # Tekst dokumentacji.
    coords = geom.get("coordinates", [])
    # Zapisuje wynik w coords. Odczytuje wartość z obiektu. W słowniku drugi argument jest wartością zastępczą.
    points = []
    # Tworzy listę dla points.
    # [NAUKA] Funkcja walk grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: x.
    # Ważne wywołania w tym bloku: isinstance, len, points.append, walk.
    def walk(x):
    # Definiuje funkcję walk. Ciało wykona się przy wywołaniu.
        if not isinstance(x, (list, tuple)) or not x:
        # Wykonuje blok, gdy not isinstance(x, (list, tuple)) or not x.
            return
            # Kończy funkcję bez wartości wyniku (None).
        if isinstance(x[0], (int, float)):
        # Wykonuje blok, gdy isinstance(x[0], (int, float)).
            if len(x)>=2:
            # Wykonuje blok, gdy len(x) >= 2.
                points.append((x[0],x[1]))
                # Dopisuje element na końcu listy.
        else:
        # Wariant alternatywny.
            for y in x:
            # Pobiera kolejno elementy z x i podstawia pod y.
                walk(y)
                # Wywołuje walk z podanymi argumentami.
    walk(coords)
    # Wywołuje walk z podanymi argumentami.
    if not points:
    # Wchodzi do bloku, jeśli points jest fałszywe lub puste.
        return None
        # Kończy funkcję i zwraca None.
    return (min(p[0] for p in points),min(p[1] for p in points),
    # Kończy funkcję i zwraca (min((p[0] for p in points)), min((p[1] for p in points)), max((p[0] for p in points)), max((p[.
            max(p[0] for p in points),max(p[1] for p in points))
            # Dalsza część wyrażenia lub tekstu w _feature_bounds.


# [NAUKA] Otwiera połączenie z PostgreSQL według ustawień przekazanych w kodzie lub środowisku.
# Wejście: cfg.
# Ważne wywołania w tym bloku: psycopg2.connect, local_db_host.
def connect(cfg):
# Otwiera połączenie z PostgreSQL według ustawień przekazanych w kodzie lub środowisku.
    import psycopg2
    # Udostępnia psycopg2.
    from local_policy import local_db_host
    # Udostępnia local_db_host z modułu local_policy.
    return psycopg2.connect(host=local_db_host(cfg["host"]), port=cfg["port"],
    # Kończy funkcję i zwraca psycopg2.connect(host=local_db_host(cfg['host']), port=cfg['port'], dbname=cfg['dbname'], user=. Nawiązuje połączenie według przekazanych ustawień.
                            dbname=cfg["dbname"], user=cfg["user"],
                            # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. dbname.
                            password=cfg["password"], connect_timeout=8,
                            # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. password.
                            application_name="PSIP_Tkinter_BDOT_readonly",
                            # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. application_name.
                            options="-c default_transaction_read_only=on")
                            # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. options.


# [NAUKA] Funkcja list_layers grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: cfg.
# Ważne wywołania w tym bloku: closing, connect, conn.cursor, cur.execute, cur.fetchall.
def list_layers(cfg):
# Definiuje funkcję list_layers. Ciało wykona się przy wywołaniu.
    with closing(connect(cfg)) as conn:
    # Otwiera kontekst i zapewnia jego zakończenie także przy błędzie.
        with conn.cursor() as cur:
        # Otwiera kontekst i zapewnia jego zakończenie także przy błędzie.
            cur.execute("""SELECT table_name, geometry_kind
                           FROM bdot._import_manifest
                           WHERE geometry_kind IN ('polygon','line','point')
                           ORDER BY table_name""")
            # Wiersz 1 bloku — Wysyła przygotowane polecenie SQL do PostgreSQL.
            # Wiersz 2 bloku — Wskazuje źródło danych zapytania.
            # Wiersz 3 bloku — Ogranicza zbiór wierszy do spełniających warunek.
            # Wiersz 4 bloku — Dalsza część wyrażenia lub tekstu w list_layers.
            return cur.fetchall()
            # Kończy funkcję i zwraca cur.fetchall(). Pobiera wszystkie pozostałe wiersze wyniku SQL.


# [NAUKA] Funkcja viewport_bounds grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: center, scale, size, padding.
# Ważne wywołania w tym bloku: max.
def viewport_bounds(center, scale, size, padding=1.0):
# Definiuje funkcję viewport_bounds. Ciało wykona się przy wywołaniu.
    w, h = size
    # Zapisuje wynik w (w, h).
    cx, cy = center
    # Zapisuje wynik w (cx, cy).
    dx = w / (2 * max(scale, 1e-9)) * padding
    # Zapisuje wynik w dx. Oblicza w / (2 * max(scale, 1e-09)) * padding.
    dy = h / (2 * max(scale, 1e-9)) * padding
    # Zapisuje wynik w dy. Oblicza h / (2 * max(scale, 1e-09)) * padding.
    return (cx - dx, cy - dy, cx + dx, cy + dy)
    # Kończy funkcję i zwraca (cx - dx, cy - dy, cx + dx, cy + dy).


# [NAUKA] Funkcja bounds_contains grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: outer, inner.
def bounds_contains(outer, inner):
# Definiuje funkcję bounds_contains. Ciało wykona się przy wywołaniu.
    return (outer and outer[0] <= inner[0] and outer[1] <= inner[1]
    # Kończy funkcję i zwraca outer and outer[0] <= inner[0] and (outer[1] <= inner[1]) and (outer[2] >= inner[2]) and (outer.
            and outer[2] >= inner[2] and outer[3] >= inner[3])
            # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. and outer[2] >.


# [NAUKA] Cel funkcji opisuje także poniższy docstring. Funkcja realizuje operację load_features.
# Wejście: cfg, selected, bounds, scale, kinds.
# Ważne wywołania w tym bloku: max, min, closing, connect, conn.cursor.
def load_features(cfg, selected, bounds, scale, kinds):
# Cel funkcji opisuje także poniższy docstring. Funkcja realizuje operację load_features.
    """Krotki odczyt BDOT z indeksem GiST i limitem liczby obiektow.

    Parametryzujemy bbox; nazwy tabel pochodza tylko z manifestu i sa cytowane.
    """
    # Wiersz 1 bloku — Tekst dokumentacji.
    # Wiersz 2 bloku — Dalsza część wyrażenia lub tekstu w load_features.
    # Wiersz 3 bloku — Dalsza część wyrażenia lub tekstu w load_features.
    if scale < MIN_DETAIL_SCALE or not selected:
    # Wykonuje blok, gdy scale < MIN_DETAIL_SCALE or not selected.
        return [], 0
        # Kończy funkcję i zwraca ([], 0).
    xmin, ymin, xmax, ymax = bounds
    # Zapisuje wynik w (xmin, ymin, xmax, ymax).
    tolerance = max(0.0, min(18.0, 0.30 / scale))
    # Zapisuje wynik w tolerance. Wybiera największą wartość.
    limit_left = MAX_VISIBLE_FEATURES
    # Zapisuje wynik w limit_left.
    result = []
    # Tworzy listę dla result.
    truncated = 0
    # Ustawia truncated na 0.
    with closing(connect(cfg)) as conn:
    # Otwiera kontekst i zapewnia jego zakończenie także przy błędzie.
        with conn.cursor() as cur:
        # Otwiera kontekst i zapewnia jego zakończenie także przy błędzie.
            cur.execute("SET statement_timeout = '12000ms'")
            # Wysyła przygotowane polecenie SQL do PostgreSQL.
            for name in selected:
            # Pobiera kolejno elementy z selected i podstawia pod name.
                if name not in kinds or limit_left <= 0:
                # Wykonuje blok, gdy name not in kinds or limit_left <= 0.
                    break
                    # Wychodzi z najbliższej pętli.
                limit = min(MAX_LAYER_FEATURES, limit_left)
                # Zapisuje wynik w limit. Wybiera najmniejszą wartość.
                query = sql.SQL("""SELECT ST_AsGeoJSON(ST_SimplifyPreserveTopology(geom, %s), 1)
                    FROM bdot.{} WHERE geom && ST_MakeEnvelope(%s,%s,%s,%s,3857)
                    LIMIT %s""").format(sql.Identifier(name))
                # Wiersz 1 bloku — Zapisuje wynik w query. Wywołuje sql.SQL('SELECT ST_AsGeoJSON(ST_SimplifyPreserveTopology(geom, %s), 1)\n                    FRO z podanymi argumentami.
                # Wiersz 2 bloku — Ogranicza zbiór wierszy do spełniających warunek.
                # Wiersz 3 bloku — Dalsza część wyrażenia lub tekstu w load_features.
                try:
                # Rozpoczyna operacje, których błędy przechwyci except.
                    cur.execute(query, (tolerance, xmin, ymin, xmax, ymax, limit + 1))
                    # Wysyła przygotowane polecenie SQL do PostgreSQL.
                    rows = cur.fetchall()
                    # Zapisuje wynik w rows. Pobiera wszystkie pozostałe wiersze wyniku SQL.
                except Exception:
                # Obsługuje wyjątek Exception.
                    # Jedna uszkodzona geometria/klasa nie blokuje reszty aplikacji.
                    conn.rollback()
                    # Wycofuje niezatwierdzone operacje transakcji.
                    continue
                    # Pomija resztę tej iteracji i przechodzi do następnej.
                if len(rows) > limit:
                # Wykonuje blok, gdy len(rows) > limit.
                    truncated += 1
                    # Aktualizuje truncated z użyciem poprzedniej wartości i 1.
                for (raw,) in rows[:limit]:
                # Pobiera kolejno elementy z rows[:limit] i podstawia pod (raw,).
                    if not raw:
                    # Wchodzi do bloku, jeśli raw jest fałszywe lub puste.
                        continue
                        # Pomija resztę tej iteracji i przechodzi do następnej.
                    try:
                    # Rozpoczyna operacje, których błędy przechwyci except.
                        geom = json.loads(raw)
                        # Zapisuje wynik w geom. Odczytuje dane z tekstu JSON.
                    except (ValueError, TypeError):
                    # Obsługuje wyjątek (ValueError, TypeError).
                        continue
                        # Pomija resztę tej iteracji i przechodzi do następnej.
                    if not geom or geom.get("type") == "GeometryCollection":
                    # Wykonuje blok, gdy not geom or geom.get('type') == 'GeometryCollection'.
                        continue
                        # Pomija resztę tej iteracji i przechodzi do następnej.
                    result.append(BDOTFeature(name, kinds[name], geom, _feature_bounds(geom)))
                    # Dopisuje element na końcu listy.
                limit_left -= min(len(rows), limit)
                # Aktualizuje limit_left z użyciem poprzedniej wartości i min(len(rows), limit).
    return result, truncated
    # Kończy funkcję i zwraca (result, truncated).


# [NAUKA] Funkcja _coords_to_pixels grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: points, center, scale, size.
def _coords_to_pixels(points, center, scale, size):
# Definiuje funkcję _coords_to_pixels. Ciało wykona się przy wywołaniu.
    w, h = size
    # Zapisuje wynik w (w, h).
    cx, cy = center
    # Zapisuje wynik w (cx, cy).
    return [((p[0] - cx) * scale + w / 2,
    # Kończy funkcję i zwraca [((p[0] - cx) * scale + w / 2, (cy - p[1]) * scale + h / 2) for p in points]. Przetwarza elementy w pętli zapisanej wewnątrz wyrażenia. Warunek if ogranicza wybór, jeśli występuje.
             (cy - p[1]) * scale + h / 2) for p in points]
             # Dalsza część wyrażenia lub tekstu w _coords_to_pixels.


# [NAUKA] Funkcja _draw_line grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: draw, coords, center, scale, size, color, width.
# Ważne wywołania w tym bloku: _coords_to_pixels, draw.line, len.
def _draw_line(draw, coords, center, scale, size, color, width):
# Definiuje funkcję _draw_line. Ciało wykona się przy wywołaniu.
    if len(coords) < 2:
    # Wykonuje blok, gdy len(coords) < 2.
        return
        # Kończy funkcję bez wartości wyniku (None).
    pts = _coords_to_pixels(coords, center, scale, size)
    # Zapisuje wynik w pts. Wywołuje _coords_to_pixels z podanymi argumentami.
    draw.line(pts, fill=color, width=width, joint="curve")
    # Wywołuje draw.line z podanymi argumentami.


# [NAUKA] Funkcja _draw_poly grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: draw, rings, center, scale, size, color, border.
# Ważne wywołania w tym bloku: _coords_to_pixels, draw.polygon, draw.line, len.
def _draw_poly(draw, rings, center, scale, size, color, border):
# Definiuje funkcję _draw_poly. Ciało wykona się przy wywołaniu.
    if not rings or len(rings[0]) < 3:
    # Wykonuje blok, gdy not rings or len(rings[0]) < 3.
        return
        # Kończy funkcję bez wartości wyniku (None).
    pts = _coords_to_pixels(rings[0], center, scale, size)
    # Zapisuje wynik w pts. Wywołuje _coords_to_pixels z podanymi argumentami.
    draw.polygon(pts, fill=color)
    # Wywołuje draw.polygon z podanymi argumentami.
    draw.line(pts + pts[:1], fill=border, width=1)
    # Wywołuje draw.line z podanymi argumentami.
    # Dla malych wielokatow otwory bywaja niewidoczne; rysujemy je przezroczysto.
    for hole in rings[1:]:
    # Pobiera kolejno elementy z rings[1:] i podstawia pod hole.
        if len(hole) >= 3:
        # Wykonuje blok, gdy len(hole) >= 3.
            draw.polygon(_coords_to_pixels(hole, center, scale, size), fill=(0, 0, 0, 0))
            # Wywołuje draw.polygon z podanymi argumentami.


# [NAUKA] Cel funkcji opisuje także poniższy docstring. Funkcja realizuje operację draw_bdot.
# Wejście: image, features, center, scale, size.
# Ważne wywołania w tym bloku: Image.new, ImageDraw.Draw, Image.alpha_composite(image.convert('RGBA'), layer).convert, KIND_COLORS.get, f.geometry.get.
def draw_bdot(image, features, center, scale, size):
# Cel funkcji opisuje także poniższy docstring. Funkcja realizuje operację draw_bdot.
    """Nanies obiekty BDOT na obraz H3 (bez wywolywania Tk)."""
    # Tekst dokumentacji.
    if not features:
    # Wchodzi do bloku, jeśli features jest fałszywe lub puste.
        return image
        # Kończy funkcję i zwraca image.
    w, h = size
    # Zapisuje wynik w (w, h).
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    # Zapisuje wynik w layer. Wywołuje Image.new z podanymi argumentami.
    draw = ImageDraw.Draw(layer)
    # Zapisuje wynik w draw. Wywołuje ImageDraw.Draw z podanymi argumentami.
    for f in features:
    # Pobiera kolejno elementy z features i podstawia pod f.
        typ, coords = f.geometry.get("type"), f.geometry.get("coordinates", [])
        # Tworzy krotkę dla (typ, coords).
        base = KIND_COLORS.get(f.kind, (255, 255, 255, 225))
        # Zapisuje wynik w base. Odczytuje wartość z obiektu. W słowniku drugi argument jest wartością zastępczą.
        try:
        # Rozpoczyna operacje, których błędy przechwyci except.
            if typ == "Polygon":
            # Wykonuje blok, gdy typ == 'Polygon'.
                _draw_poly(draw, coords, center, scale, size, base, (248, 220, 125, 230))
                # Wywołuje _draw_poly z podanymi argumentami.
            elif typ == "MultiPolygon":
            # Wykonuje blok, gdy typ == 'MultiPolygon'.
                for poly in coords:
                # Pobiera kolejno elementy z coords i podstawia pod poly.
                    _draw_poly(draw, poly, center, scale, size, base, (248, 220, 125, 230))
                    # Wywołuje _draw_poly z podanymi argumentami.
            elif typ == "LineString":
            # Wykonuje blok, gdy typ == 'LineString'.
                _draw_line(draw, coords, center, scale, size, base, 2 if scale < .5 else 3)
                # Wywołuje _draw_line z podanymi argumentami.
            elif typ == "MultiLineString":
            # Wykonuje blok, gdy typ == 'MultiLineString'.
                for line in coords:
                # Pobiera kolejno elementy z coords i podstawia pod line.
                    _draw_line(draw, line, center, scale, size, base, 2 if scale < .5 else 3)
                    # Wywołuje _draw_line z podanymi argumentami.
            elif typ == "Point":
            # Wykonuje blok, gdy typ == 'Point'.
                for x, y in _coords_to_pixels([coords], center, scale, size):
                # Pobiera kolejno elementy z _coords_to_pixels([coords], center, scale, size) i podstawia pod (x, y).
                    draw.ellipse((x-3,y-3,x+3,y+3), fill=base, outline=(255,255,255,235))
                    # Wywołuje draw.ellipse z podanymi argumentami.
            elif typ == "MultiPoint":
            # Wykonuje blok, gdy typ == 'MultiPoint'.
                for x, y in _coords_to_pixels(coords, center, scale, size):
                # Pobiera kolejno elementy z _coords_to_pixels(coords, center, scale, size) i podstawia pod (x, y).
                    draw.ellipse((x-3,y-3,x+3,y+3), fill=base, outline=(255,255,255,235))
                    # Wywołuje draw.ellipse z podanymi argumentami.
        except (IndexError, TypeError, ValueError):
        # Obsługuje wyjątek (IndexError, TypeError, ValueError).
            continue
            # Pomija resztę tej iteracji i przechodzi do następnej.
    return Image.alpha_composite(image.convert("RGBA"), layer).convert(image.mode)
    # Kończy funkcję i zwraca Image.alpha_composite(image.convert('RGBA'), layer).convert(image.mode). Wywołuje Image.alpha_composite(image.convert('RGBA'), layer).convert z podanymi argumentami.


# [NAUKA] Cel funkcji opisuje także poniższy docstring. Funkcja realizuje operację get_objects_at.
# Wejście: cfg, selected, kinds, x, y, radius.
# Ważne wywołania w tym bloku: closing, connect, conn.cursor, cur.execute, sql.Identifier.
def get_objects_at(cfg, selected, kinds, x, y, radius):
# Cel funkcji opisuje także poniższy docstring. Funkcja realizuje operację get_objects_at.
    """Oryginalne atrybuty obiektow BDOT blisko punktu (Shift + klik)."""
    # Tekst dokumentacji.
    results = []
    # Tworzy listę dla results.
    with closing(connect(cfg)) as conn:
    # Otwiera kontekst i zapewnia jego zakończenie także przy błędzie.
        with conn.cursor() as cur:
        # Otwiera kontekst i zapewnia jego zakończenie także przy błędzie.
            cur.execute("SET statement_timeout = '6000ms'")
            # Wysyła przygotowane polecenie SQL do PostgreSQL.
            for table in selected:
            # Pobiera kolejno elementy z selected i podstawia pod table.
                if table not in kinds:
                # Wykonuje blok, gdy table not in kinds.
                    continue
                    # Pomija resztę tej iteracji i przechodzi do następnej.
                q = sql.SQL("""SELECT (to_jsonb(b) - 'geom')::text
                    FROM bdot.{} AS b
                    WHERE b.geom && ST_Expand(ST_SetSRID(ST_MakePoint(%s,%s),3857),%s)
                    AND ST_DWithin(b.geom,ST_SetSRID(ST_MakePoint(%s,%s),3857),%s)
                    LIMIT 5""").format(sql.Identifier(table))
                # Wiersz 1 bloku — Zapisuje wynik w q. Wywołuje sql.SQL("SELECT (to_jsonb(b) - 'geom')::text\n                    FROM bdot.{} AS b\n           z podanymi argumentami.
                # Wiersz 2 bloku — Wskazuje źródło danych zapytania.
                # Wiersz 3 bloku — Ogranicza zbiór wierszy do spełniających warunek.
                # Wiersz 4 bloku — Dalsza część wyrażenia lub tekstu w get_objects_at.
                # Wiersz 5 bloku — Dalsza część wyrażenia lub tekstu w get_objects_at.
                try:
                # Rozpoczyna operacje, których błędy przechwyci except.
                    cur.execute(q, (x, y, radius, x, y, radius))
                    # Wysyła przygotowane polecenie SQL do PostgreSQL.
                    for (raw,) in cur.fetchall():
                    # Pobiera kolejno elementy z cur.fetchall() i podstawia pod (raw,).
                        results.append((table, json.loads(raw)))
                        # Dopisuje element na końcu listy.
                        if len(results) >= 35:
                        # Wykonuje blok, gdy len(results) >= 35.
                            return results
                            # Kończy funkcję i zwraca results.
                except Exception:
                # Obsługuje wyjątek Exception.
                    conn.rollback()
                    # Wycofuje niezatwierdzone operacje transakcji.
                    continue
                    # Pomija resztę tej iteracji i przechodzi do następnej.
    return results
    # Kończy funkcję i zwraca results.


# [NAUKA] Cel funkcji opisuje także poniższy docstring. Funkcja realizuje operację hover_feature.
# Wejście: features, x, y, tolerance.
# Ważne wywołania w tym bloku: reversed, f.geometry.get, hypot, max, min.
def hover_feature(features, x, y, tolerance):
# Cel funkcji opisuje także poniższy docstring. Funkcja realizuje operację hover_feature.
    """Wyszukaj widoczny obiekt BDOT przy kursorze bez zapytań do bazy.

    Dla linii i punktów używamy odległości w metrach EPSG:3857,
    dla poligonów zasady even-odd (bez otworów uproszczonych).
    """
    # Wiersz 1 bloku — Tekst dokumentacji.
    # Wiersz 2 bloku — Kolejna część danych lub definicji używanej w hover_feature.
    # Wiersz 3 bloku — Dalsza część wyrażenia lub tekstu w hover_feature.
    # Wiersz 4 bloku — Dalsza część wyrażenia lub tekstu w hover_feature.
    from math import hypot
    # Udostępnia hypot z modułu math.
    # [NAUKA] Funkcja on_ring grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: ring.
    def on_ring(ring):
    # Definiuje funkcję on_ring. Ciało wykona się przy wywołaniu.
        inside = False
        # Ustawia inside na wartość logiczną False.
        if not ring:
        # Wchodzi do bloku, jeśli ring jest fałszywe lub puste.
            return False
            # Kończy funkcję i zwraca False.
        x1, y1 = ring[-1][:2]
        # Zapisuje wynik w (x1, y1). Pobiera element lub fragment z ring[-1] według indeksu lub klucza.
        for pt in ring:
        # Pobiera kolejno elementy z ring i podstawia pod pt.
            x2, y2 = pt[:2]
            # Zapisuje wynik w (x2, y2). Pobiera element lub fragment z pt według indeksu lub klucza.
            if (y1 > y) != (y2 > y):
            # Wykonuje blok, gdy (y1 > y) != (y2 > y).
                if x < x1 + (y-y1)*(x2-x1)/(y2-y1):
                # Wykonuje blok, gdy x < x1 + (y - y1) * (x2 - x1) / (y2 - y1).
                    inside = not inside
                    # Zapisuje wynik w inside.
            x1, y1 = x2, y2
            # Tworzy krotkę dla (x1, y1).
        return inside
        # Kończy funkcję i zwraca inside.
    # [NAUKA] Funkcja near_line grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: points.
    # Ważne wywołania w tym bloku: hypot, max, min.
    def near_line(points):
    # Definiuje funkcję near_line. Ciało wykona się przy wywołaniu.
        if not points:
        # Wchodzi do bloku, jeśli points jest fałszywe lub puste.
            return False
            # Kończy funkcję i zwraca False.
        xa, ya = points[0][:2]
        # Zapisuje wynik w (xa, ya). Pobiera element lub fragment z points[0] według indeksu lub klucza.
        if hypot(x-xa,y-ya)<=tolerance:
        # Wykonuje blok, gdy hypot(x - xa, y - ya) <= tolerance.
            return True
            # Kończy funkcję i zwraca True.
        for b in points[1:]:
        # Pobiera kolejno elementy z points[1:] i podstawia pod b.
            xb,yb=b[:2]
            # Zapisuje wynik w (xb, yb). Pobiera element lub fragment z b według indeksu lub klucza.
            dx,dy=xb-xa,yb-ya
            # Tworzy krotkę dla (dx, dy).
            t=max(0,min(1,((x-xa)*dx+(y-ya)*dy)/max(1e-16,dx*dx+dy*dy)))
            # Zapisuje wynik w t. Wybiera największą wartość.
            if hypot(x-(xa+dx*t),y-(ya+dy*t)) <= tolerance:
            # Wykonuje blok, gdy hypot(x - (xa + dx * t), y - (ya + dy * t)) <= tolerance.
                return True
                # Kończy funkcję i zwraca True.
            xa,ya=xb,yb
            # Tworzy krotkę dla (xa, ya).
        return False
        # Kończy funkcję i zwraca False.
    for f in reversed(features):
    # Pobiera kolejno elementy z reversed(features) i podstawia pod f.
        if f.bbox is not None:
        # Wykonuje blok, gdy f.bbox is not None.
            x0,y0,x1,y1=f.bbox
            # Zapisuje wynik w (x0, y0, x1, y1).
            if x < x0-tolerance or x > x1+tolerance or y < y0-tolerance or y > y1+tolerance:
            # Wykonuje blok, gdy x < x0 - tolerance or x > x1 + tolerance or y < y0 - tolerance or (y > y1 + tolerance).
                continue
                # Pomija resztę tej iteracji i przechodzi do następnej.
        typ=f.geometry.get('type')
        # Zapisuje wynik w typ. Odczytuje wartość z obiektu. W słowniku drugi argument jest wartością zastępczą.
        coords=f.geometry.get('coordinates',[])
        # Zapisuje wynik w coords. Odczytuje wartość z obiektu. W słowniku drugi argument jest wartością zastępczą.
        if not coords:
        # Wchodzi do bloku, jeśli coords jest fałszywe lub puste.
            continue
            # Pomija resztę tej iteracji i przechodzi do następnej.
        try:
        # Rozpoczyna operacje, których błędy przechwyci except.
            if typ == 'Point' and hypot(x-coords[0], y-coords[1]) <= tolerance:
            # Wykonuje blok, gdy typ == 'Point' and hypot(x - coords[0], y - coords[1]) <= tolerance.
                return f
                # Kończy funkcję i zwraca f.
            if typ == 'MultiPoint' and any(hypot(x-c[0],y-c[1]) <= tolerance for c in coords):
            # Wykonuje blok, gdy typ == 'MultiPoint' and any((hypot(x - c[0], y - c[1]) <= tolerance for c in coords)).
                return f
                # Kończy funkcję i zwraca f.
            if typ == 'LineString' and near_line(coords):
            # Wykonuje blok, gdy typ == 'LineString' and near_line(coords).
                return f
                # Kończy funkcję i zwraca f.
            if typ == 'MultiLineString' and any(near_line(segment) for segment in coords):
            # Wykonuje blok, gdy typ == 'MultiLineString' and any((near_line(segment) for segment in coords)).
                return f
                # Kończy funkcję i zwraca f.
            polys = [coords] if typ == 'Polygon' else coords if typ == 'MultiPolygon' else []
            # Zapisuje wynik w polys. Wybiera pierwszą wartość, gdy zachodzi typ == 'Polygon', w przeciwnym razie drugą.
            for poly in polys:
            # Pobiera kolejno elementy z polys i podstawia pod poly.
                if poly and on_ring(poly[0]) and not any(on_ring(r) for r in poly[1:]):
                # Wykonuje blok, gdy poly and on_ring(poly[0]) and (not any((on_ring(r) for r in poly[1:]))).
                    return f
                    # Kończy funkcję i zwraca f.
        except (ValueError, TypeError, IndexError, ZeroDivisionError):
        # Obsługuje wyjątek (ValueError, TypeError, IndexError, ZeroDivisionError).
            continue
            # Pomija resztę tej iteracji i przechodzi do następnej.
    return None
    # Kończy funkcję i zwraca None.
