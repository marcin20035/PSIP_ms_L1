"""Viewport-only OpenStreetMap raster background for the Tkinter H3 map.

Coordinates are EPSG:3857. Tiles are cached on disk and are requested only
for the displayed viewport. No offline download or bulk prefetch facility.
See https://operations.osmfoundation.org/policies/tiles/
"""
# Wiersz 1 bloku — Tekst dokumentacji.
# Wiersz 2 bloku — Kolejna część danych lub definicji używanej w moduł.
# Wiersz 3 bloku — Dalsza część wyrażenia lub tekstu w moduł.
# Wiersz 4 bloku — Kolejna część danych lub definicji używanej w moduł.
# Wiersz 5 bloku — Dalsza część wyrażenia lub tekstu w moduł.
from __future__ import annotations
# Udostępnia annotations z modułu __future__.

from collections import OrderedDict
# Udostępnia OrderedDict z modułu collections.
from concurrent.futures import ThreadPoolExecutor
# Udostępnia ThreadPoolExecutor z modułu concurrent.futures.
from datetime import datetime, timezone
# Udostępnia datetime, timezone z modułu datetime.
from email.utils import parsedate_to_datetime
# Udostępnia parsedate_to_datetime z modułu email.utils.
from io import BytesIO
# Udostępnia BytesIO z modułu io.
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
import threading
# Udostępnia threading.
import time
# Udostępnia time.
from urllib.error import HTTPError, URLError
# Udostępnia HTTPError, URLError z modułu urllib.error.
from urllib.request import Request, urlopen
# Udostępnia Request, urlopen z modułu urllib.request.

from PIL import Image
# Udostępnia Image z modułu PIL.

WEBMERC_HALF = 20037508.342789244
# Ustawia WEBMERC_HALF na 20037508.342789244.
WEBMERC_SIZE = WEBMERC_HALF * 2.0
# Zapisuje wynik w WEBMERC_SIZE. Oblicza WEBMERC_HALF * 2.0.
TILE_PX = 256
# Ustawia TILE_PX na 256.
SEVEN_DAYS = 7 * 24 * 3600
# Zapisuje wynik w SEVEN_DAYS. Oblicza 7 * 24 * 3600.
OSM_ATTRIBUTION = "© OpenStreetMap contributors"
# Ustawia OSM_ATTRIBUTION na podany tekst.
USER_AGENT = "PSIP-H3-BDOT10k-Tkinter/2.0 (+https://github.com/marcin20035/PSIP_ms_L1)"
# Ustawia USER_AGENT na podany tekst.
DEFAULT_TILE_URL = "https://tile.openstreetmap.org/{z}/{x}/{y}.png"
# Ustawia DEFAULT_TILE_URL na podany tekst.
ORTHO_TILE_URL = ("https://mapy.geoportal.gov.pl/wss/service/PZGIK/ORTO/WMTS/StandardResolution"
    "?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0&LAYER=ORTOFOTOMAPA&STYLE=default"
    "&FORMAT=image/jpeg&TILEMATRIXSET=EPSG:3857&TILEMATRIX=EPSG:3857:{z}&TILEROW={y}&TILECOL={x}")
# Wiersz 1 bloku — Ustawia ORTHO_TILE_URL na podany tekst.
# Wiersz 2 bloku — Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. "?SERVICE.
# Wiersz 3 bloku — Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. "&FORMAT.
ORTHO_ATTRIBUTION = "Ortofotomapa • GUGiK / Geoportal.gov.pl"
# Ustawia ORTHO_ATTRIBUTION na podany tekst.


class OSMTiles:
# Definiuje klasę OSMTiles.
    """Two concurrent tile requests at most; no access to Tk outside UI thread."""
    # Tekst dokumentacji.

    # [NAUKA] Inicjalizuje obiekt: zapisuje stan, tworzy potrzebne elementy i rejestruje obsługę zdarzeń.
    # Wejście: self, notify, cache_dir, base_url, attribution. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: Path, ThreadPoolExecutor, threading.Lock, OrderedDict, set.
    def __init__(self, notify, cache_dir=None, *, base_url=None, attribution=OSM_ATTRIBUTION):
    # Inicjalizuje obiekt: zapisuje stan, tworzy potrzebne elementy i rejestruje obsługę zdarzeń.
        self.notify = notify
        # Zapisuje wynik w self.notify.
        self.cache_dir = Path(cache_dir or Path.home() / ".psip_h3" / "osm_tiles")
        # Zapisuje wynik w self.cache_dir. Wywołuje Path z podanymi argumentami.
        self.base_url = base_url or os.environ.get("PSIP_OSM_TILE_URL", DEFAULT_TILE_URL)
        # Zapisuje wynik w self.base_url.
        self.attribution = attribution
        # Zapisuje wynik w self.attribution.
        self.executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="osm-tile")
        # Zapisuje wynik w self.executor. Wywołuje ThreadPoolExecutor z podanymi argumentami.
        self.lock = threading.Lock()
        # Zapisuje wynik w self.lock. Wywołuje threading.Lock z podanymi argumentami.
        self.memory = OrderedDict()
        # Zapisuje wynik w self.memory. Wywołuje OrderedDict z podanymi argumentami.
        self.pending = set()
        # Zapisuje wynik w self.pending. Ustawia wartość lub stan wskazanego obiektu.
        self.futures = {}
        # Tworzy słownik dla self.futures.
        self.failure_until = {}
        # Tworzy słownik dla self.failure_until.
        self.expiry_cache = {}
        # Tworzy słownik dla self.expiry_cache.
        self.visible_keys = set()
        # Zapisuje wynik w self.visible_keys. Ustawia wartość lub stan wskazanego obiektu.
        self.closed = False
        # Ustawia self.closed na wartość logiczną False.

    # [NAUKA] Funkcja zoom_for_scale grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: scale.
    # Ważne wywołania w tym bloku: max, min, round, math.log2.
    @staticmethod
    # Dekorator zmienia sposób działania poniższej definicji.
    def zoom_for_scale(scale):
    # Definiuje funkcję zoom_for_scale. Ciało wykona się przy wywołaniu.
        if scale <= 0:
        # Wykonuje blok, gdy scale <= 0.
            return 8
            # Kończy funkcję i zwraca 8.
        return max(2, min(17, round(math.log2(WEBMERC_SIZE * scale / (TILE_PX * 1.0)))))
        # Kończy funkcję i zwraca max(2, min(17, round(math.log2(WEBMERC_SIZE * scale / (TILE_PX * 1.0))))). Wybiera największą wartość.

    # [NAUKA] Funkcja tile_span grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: z.
    @staticmethod
    # Dekorator zmienia sposób działania poniższej definicji.
    def tile_span(z):
    # Definiuje funkcję tile_span. Ciało wykona się przy wywołaniu.
        return WEBMERC_SIZE / (2 ** z)
        # Kończy funkcję i zwraca WEBMERC_SIZE / 2 ** z. Oblicza WEBMERC_SIZE / 2 ** z.

    # [NAUKA] Funkcja viewport_tiles grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: center, scale, size, zoom.
    # Ważne wywołania w tym bloku: OSMTiles.tile_span, max, min, int, math.floor.
    @staticmethod
    # Dekorator zmienia sposób działania poniższej definicji.
    def viewport_tiles(center, scale, size, zoom):
    # Definiuje funkcję viewport_tiles. Ciało wykona się przy wywołaniu.
        w, h = size
        # Zapisuje wynik w (w, h).
        cx, cy = center
        # Zapisuje wynik w (cx, cy).
        span = OSMTiles.tile_span(zoom)
        # Zapisuje wynik w span. Wywołuje OSMTiles.tile_span z podanymi argumentami.
        west = cx - w / (2 * scale)
        # Zapisuje wynik w west. Oblicza cx - w / (2 * scale).
        east = cx + w / (2 * scale)
        # Zapisuje wynik w east. Oblicza cx + w / (2 * scale).
        south = cy - h / (2 * scale)
        # Zapisuje wynik w south. Oblicza cy - h / (2 * scale).
        north = cy + h / (2 * scale)
        # Zapisuje wynik w north. Oblicza cy + h / (2 * scale).
        max_tile = 2 ** zoom - 1
        # Zapisuje wynik w max_tile. Oblicza 2 ** zoom - 1.
        x0 = max(0, int(math.floor((west + WEBMERC_HALF) / span)))
        # Zapisuje wynik w x0. Wybiera największą wartość.
        x1 = min(max_tile, int(math.floor((east + WEBMERC_HALF) / span)))
        # Zapisuje wynik w x1. Wybiera najmniejszą wartość.
        y0 = max(0, int(math.floor((WEBMERC_HALF - north) / span)))
        # Zapisuje wynik w y0. Wybiera największą wartość.
        y1 = min(max_tile, int(math.floor((WEBMERC_HALF - south) / span)))
        # Zapisuje wynik w y1. Wybiera najmniejszą wartość.
        return x0, x1, y0, y1
        # Kończy funkcję i zwraca (x0, x1, y0, y1).

    # [NAUKA] Funkcja _tile_paths grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, key. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: str.
    def _tile_paths(self, key):
    # Definiuje funkcję _tile_paths. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        z, x, y = key
        # Zapisuje wynik w (z, x, y).
        folder = self.cache_dir / str(z) / str(x)
        # Zapisuje wynik w folder. Oblicza self.cache_dir / str(z) / str(x).
        return folder / f"{y}.png", folder / f"{y}.json"
        # Kończy funkcję i zwraca (folder / f'{y}.png', folder / f'{y}.json').

    # [NAUKA] Funkcja _remember grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, key, tile. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.memory.move_to_end, len, self.memory.popitem.
    def _remember(self, key, tile):
    # Definiuje funkcję _remember. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        with self.lock:
        # Otwiera kontekst i zapewnia jego zakończenie także przy błędzie.
            self.memory[key] = tile
            # Zapisuje wynik w self.memory[key].
            self.memory.move_to_end(key)
            # Wywołuje self.memory.move_to_end z podanymi argumentami.
            while len(self.memory) > 250:
            # Powtarza blok, dopóki len(self.memory) > 250.
                self.memory.popitem(last=False)
                # Wywołuje self.memory.popitem z podanymi argumentami.

    # [NAUKA] Funkcja _tile grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, key, allow_network. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self._tile_paths, self.memory.get, path.is_file, self._expiry, self.memory.move_to_end.
    def _tile(self, key, allow_network):
    # Definiuje funkcję _tile. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        with self.lock:
        # Otwiera kontekst i zapewnia jego zakończenie także przy błędzie.
            tile = self.memory.get(key)
            # Zapisuje wynik w tile. Odczytuje wartość z obiektu. W słowniku drugi argument jest wartością zastępczą.
            if tile is not None:
            # Wykonuje blok, gdy tile is not None.
                self.memory.move_to_end(key)
                # Wywołuje self.memory.move_to_end z podanymi argumentami.
        path, meta = self._tile_paths(key)
        # Zapisuje wynik w (path, meta). Wywołuje self._tile_paths z podanymi argumentami.
        if tile is None and path.is_file():
        # Wykonuje blok, gdy tile is None and path.is_file().
            try:
            # Rozpoczyna operacje, których błędy przechwyci except.
                with Image.open(path) as source:
                # Otwiera kontekst i zapewnia jego zakończenie także przy błędzie.
                    tile = source.convert("RGB")
                    # Zapisuje wynik w tile. Wywołuje source.convert z podanymi argumentami.
                    tile.load()
                    # Wywołuje tile.load z podanymi argumentami.
                self._remember(key, tile)
                # Wywołuje self._remember z podanymi argumentami.
            except (OSError, ValueError):
            # Obsługuje wyjątek (OSError, ValueError).
                tile = None
                # Ustawia tile na brak wartości (None).
        if allow_network:
        # Wykonuje blok, gdy allow_network.
            expiry = self._expiry(meta)
            # Zapisuje wynik w expiry. Wywołuje self._expiry z podanymi argumentami.
            if tile is None or expiry < time.time():
            # Wykonuje blok, gdy tile is None or expiry < time.time().
                self._schedule(key)
                # Wywołuje self._schedule z podanymi argumentami.
        return tile
        # Kończy funkcję i zwraca tile.

    # [NAUKA] Funkcja _read_meta grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: path.
    # Ważne wywołania w tym bloku: json.loads, path.read_text.
    @staticmethod
    # Dekorator zmienia sposób działania poniższej definicji.
    def _read_meta(path):
    # Definiuje funkcję _read_meta. Ciało wykona się przy wywołaniu.
        try:
        # Rozpoczyna operacje, których błędy przechwyci except.
            return json.loads(path.read_text(encoding="utf-8"))
            # Kończy funkcję i zwraca json.loads(path.read_text(encoding='utf-8')). Odczytuje dane z tekstu JSON.
        except (OSError, ValueError):
        # Obsługuje wyjątek (OSError, ValueError).
            return {}
            # Kończy funkcję i zwraca {}.

    # [NAUKA] Funkcja _expiry grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, path. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self._read_meta, float, meta.get.
    def _expiry(self, path):
    # Definiuje funkcję _expiry. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        with self.lock:
        # Otwiera kontekst i zapewnia jego zakończenie także przy błędzie.
            if path in self.expiry_cache:
            # Wykonuje blok, gdy path in self.expiry_cache.
                return self.expiry_cache[path]
                # Kończy funkcję i zwraca self.expiry_cache[path]. Pobiera element lub fragment z self.expiry_cache według indeksu lub klucza.
        meta = self._read_meta(path)
        # Zapisuje wynik w meta. Wywołuje self._read_meta z podanymi argumentami.
        expiry = float(meta.get("expires", 0))
        # Zapisuje wynik w expiry. Zamienia wartość na liczbę zmiennoprzecinkową.
        with self.lock:
        # Otwiera kontekst i zapewnia jego zakończenie także przy błędzie.
            self.expiry_cache[path] = expiry
            # Zapisuje wynik w self.expiry_cache[path].
        return expiry
        # Kończy funkcję i zwraca expiry.

    # [NAUKA] Cel funkcji opisuje także poniższy docstring. Funkcja realizuje operację _schedule.
    # Wejście: self, key. self to bieżący obiekt klasy.
    def _schedule(self, key):
    # Cel funkcji opisuje także poniższy docstring. Funkcja realizuje operację _schedule.
        """Offline mode: missing tiles are never downloaded."""
        # Tekst dokumentacji.
        return
        # Kończy funkcję bez wartości wyniku (None).

    # [NAUKA] Funkcja _compute_expiry grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: headers.
    # Ważne wywołania w tym bloku: time.time, headers.get, re.search, max, int.
    @staticmethod
    # Dekorator zmienia sposób działania poniższej definicji.
    def _compute_expiry(headers):
    # Definiuje funkcję _compute_expiry. Ciało wykona się przy wywołaniu.
        now = time.time()
        # Zapisuje wynik w now. Wywołuje time.time z podanymi argumentami.
        cc = headers.get("Cache-Control", "")
        # Zapisuje wynik w cc. Odczytuje wartość z obiektu. W słowniku drugi argument jest wartością zastępczą.
        match = re.search(r"max-age\s*=\s*(\d+)", cc, re.I)
        # Zapisuje wynik w match. Wywołuje re.search z podanymi argumentami.
        if match:
        # Wykonuje blok, gdy match.
            return now + max(0, int(match.group(1)))
            # Kończy funkcję i zwraca now + max(0, int(match.group(1))). Oblicza now + max(0, int(match.group(1))).
        expires = headers.get("Expires")
        # Zapisuje wynik w expires. Odczytuje wartość z obiektu. W słowniku drugi argument jest wartością zastępczą.
        if expires:
        # Wykonuje blok, gdy expires.
            try:
            # Rozpoczyna operacje, których błędy przechwyci except.
                return max(now, parsedate_to_datetime(expires).timestamp())
                # Kończy funkcję i zwraca max(now, parsedate_to_datetime(expires).timestamp()). Wybiera największą wartość.
            except (ValueError, TypeError):
            # Obsługuje wyjątek (ValueError, TypeError).
                pass
                # Nie wykonuje żadnej czynności.
        return now + SEVEN_DAYS
        # Kończy funkcję i zwraca now + SEVEN_DAYS. Oblicza now + SEVEN_DAYS.

    # [NAUKA] Cel funkcji opisuje także poniższy docstring. Funkcja realizuje operację _fetch.
    # Wejście: self, key. self to bieżący obiekt klasy.
    def _fetch(self, key):
    # Cel funkcji opisuje także poniższy docstring. Funkcja realizuje operację _fetch.
        """Offline mode also blocks direct fetch calls."""
        # Tekst dokumentacji.
        return
        # Kończy funkcję bez wartości wyniku (None).

    # [NAUKA] Cel funkcji opisuje także poniższy docstring. Funkcja realizuje operację cancel_obsolete.
    # Wejście: self, visible. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: set, list, self.futures.items, future.done, self.pending.discard.
    def cancel_obsolete(self, visible=()):
    # Cel funkcji opisuje także poniższy docstring. Funkcja realizuje operację cancel_obsolete.
        """Cancel queued requests; active downloads may finish and enter cache."""
        # Tekst dokumentacji.
        with self.lock:
        # Otwiera kontekst i zapewnia jego zakończenie także przy błędzie.
            self.visible_keys = set(visible)
            # Zapisuje wynik w self.visible_keys. Ustawia wartość lub stan wskazanego obiektu.
            for key, future in list(self.futures.items()):
            # Pobiera kolejno elementy z list(self.futures.items()) i podstawia pod (key, future).
                if future.done() or (key not in self.visible_keys and future.cancel()):
                # Wykonuje blok, gdy future.done() or (key not in self.visible_keys and future.cancel()).
                    self.pending.discard(key)
                    # Wywołuje self.pending.discard z podanymi argumentami.
                    self.futures.pop(key, None)
                    # Wywołuje self.futures.pop z podanymi argumentami.

    # [NAUKA] Cel funkcji opisuje także poniższy docstring. Funkcja realizuje operację _cached_parent.
    # Wejście: self, key. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: range, self._tile, min, parent.crop((left, top, left + span, top + span)).resize, parent.crop.
    def _cached_parent(self, key):
    # Cel funkcji opisuje także poniższy docstring. Funkcja realizuje operację _cached_parent.
        """Preview from already cached coarser tiles; never fetch extra tiles."""
        # Tekst dokumentacji.
        z, x, y = key
        # Zapisuje wynik w (z, x, y).
        for depth in range(1, min(4, z-1)+1):
        # Pobiera kolejno elementy z range(1, min(4, z - 1) + 1) i podstawia pod depth.
            factor = 2**depth
            # Zapisuje wynik w factor. Oblicza 2 ** depth.
            parent = self._tile((z-depth, x//factor, y//factor), False)
            # Zapisuje wynik w parent. Wywołuje self._tile z podanymi argumentami.
            if parent is not None:
            # Wykonuje blok, gdy parent is not None.
                span = TILE_PX/factor
                # Zapisuje wynik w span. Oblicza TILE_PX / factor.
                left, top = (x % factor)*span, (y % factor)*span
                # Tworzy krotkę dla (left, top).
                return parent.crop((left, top, left+span, top+span)).resize(
                # Kończy funkcję i zwraca parent.crop((left, top, left + span, top + span)).resize((TILE_PX, TILE_PX), Image.Resampling.B. Wywołuje parent.crop((left, top, left + span, top + span)).resize z podanymi argumentami.
                    (TILE_PX, TILE_PX), Image.Resampling.BILINEAR)
                    # Dalsza część wyrażenia lub tekstu w _cached_parent.
        return None
        # Kończy funkcję i zwraca None.

    # [NAUKA] Funkcja compose grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, center, scale, size, allow_network, zoom_override. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: Image.new, self.viewport_tiles, self.tile_span, sorted, self.zoom_for_scale.
    def compose(self, center, scale, size, allow_network=True, zoom_override=None):
    # Definiuje funkcję compose. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        w, h = size
        # Zapisuje wynik w (w, h).
        result = Image.new("RGB", (w, h), "#e4e8e5")
        # Zapisuje wynik w result. Wywołuje Image.new z podanymi argumentami.
        zoom = self.zoom_for_scale(scale) if zoom_override is None else zoom_override
        # Zapisuje wynik w zoom. Wybiera pierwszą wartość, gdy zachodzi zoom_override is None, w przeciwnym razie drugą.
        x0, x1, y0, y1 = self.viewport_tiles(center, scale, size, zoom)
        # Zapisuje wynik w (x0, x1, y0, y1). Wywołuje self.viewport_tiles z podanymi argumentami.
        tiles_count = (x1 - x0 + 1) * (y1 - y0 + 1)
        # Zapisuje wynik w tiles_count. Oblicza (x1 - x0 + 1) * (y1 - y0 + 1).
        # Protect tile servers and the app from pathological zoom/window extents.
        while tiles_count > 50 and zoom > 2:
        # Powtarza blok, dopóki tiles_count > 50 and zoom > 2.
            zoom -= 1
            # Aktualizuje zoom z użyciem poprzedniej wartości i 1.
            x0, x1, y0, y1 = self.viewport_tiles(center, scale, size, zoom)
            # Zapisuje wynik w (x0, x1, y0, y1). Wywołuje self.viewport_tiles z podanymi argumentami.
            tiles_count = (x1 - x0 + 1) * (y1 - y0 + 1)
            # Zapisuje wynik w tiles_count. Oblicza (x1 - x0 + 1) * (y1 - y0 + 1).
        if x0 > x1 or y0 > y1:
        # Wykonuje blok, gdy x0 > x1 or y0 > y1.
            return result
            # Kończy funkcję i zwraca result.
        if allow_network:
        # Wykonuje blok, gdy allow_network.
            self.cancel_obsolete({(zoom, x, y) for x in range(x0, x1+1) for y in range(y0, y1+1)})
            # Wywołuje self.cancel_obsolete z podanymi argumentami.
        cx, cy = center
        # Zapisuje wynik w (cx, cy).
        span = self.tile_span(zoom)
        # Zapisuje wynik w span. Wywołuje self.tile_span z podanymi argumentami.
        px_span = span * scale
        # Zapisuje wynik w px_span. Oblicza span * scale.
        # Request centre of the visible map first, not its top-left corner.
        coords = sorted(((x,y) for y in range(y0,y1+1) for x in range(x0,x1+1)),
        # Zapisuje wynik w coords. Tworzy nową uporządkowaną listę.
                        key=lambda p: (p[0]-(x0+x1)/2)**2+(p[1]-(y0+y1)/2)**2)
                        # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. key.
        for x, y in coords:
        # Pobiera kolejno elementy z coords i podstawia pod (x, y).
                tile = self._tile((zoom, x, y), allow_network)
                # Zapisuje wynik w tile. Wywołuje self._tile z podanymi argumentami.
                if tile is None:
                # Wykonuje blok, gdy tile is None.
                    tile = self._cached_parent((zoom,x,y))
                    # Zapisuje wynik w tile. Wywołuje self._cached_parent z podanymi argumentami.
                    if tile is None:
                    # Wykonuje blok, gdy tile is None.
                        continue
                        # Pomija resztę tej iteracji i przechodzi do następnej.
                left = round(((x * span - WEBMERC_HALF) - cx) * scale + w / 2)
                # Zapisuje wynik w left. Zaokrągla liczbę do wskazanej dokładności.
                top = round((cy - (WEBMERC_HALF - y * span)) * scale + h / 2)
                # Zapisuje wynik w top. Zaokrągla liczbę do wskazanej dokładności.
                right = round(((x + 1) * span - WEBMERC_HALF - cx) * scale + w / 2)
                # Zapisuje wynik w right. Zaokrągla liczbę do wskazanej dokładności.
                bottom = round((cy - (WEBMERC_HALF - (y + 1) * span)) * scale + h / 2)
                # Zapisuje wynik w bottom. Zaokrągla liczbę do wskazanej dokładności.
                width, height = max(1, right - left), max(1, bottom - top)
                # Tworzy krotkę dla (width, height).
                # Crop source first to avoid huge images at extreme zoom.
                if width > 6000 or height > 6000:
                # Wykonuje blok, gdy width > 6000 or height > 6000.
                    continue
                    # Pomija resztę tej iteracji i przechodzi do następnej.
                patch = tile.resize((width, height), Image.Resampling.BILINEAR)
                # Zapisuje wynik w patch. Wywołuje tile.resize z podanymi argumentami.
                result.paste(patch, (left, top))
                # Wywołuje result.paste z podanymi argumentami.
        return result
        # Kończy funkcję i zwraca result.

    # [NAUKA] Funkcja shutdown grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.executor.shutdown.
    def shutdown(self):
    # Definiuje funkcję shutdown. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        with self.lock:
        # Otwiera kontekst i zapewnia jego zakończenie także przy błędzie.
            self.closed = True
            # Ustawia self.closed na wartość logiczną True.
        self.executor.shutdown(wait=False, cancel_futures=True)
        # Wywołuje self.executor.shutdown z podanymi argumentami.
