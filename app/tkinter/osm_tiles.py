"""Viewport-only OpenStreetMap raster background for the Tkinter H3 map.

Coordinates are EPSG:3857. Tiles are cached on disk and are requested only
for the displayed viewport. No offline download or bulk prefetch facility.
See https://operations.osmfoundation.org/policies/tiles/
"""
from __future__ import annotations

from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from io import BytesIO
import json
import math
import os
from pathlib import Path
import re
import threading
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from PIL import Image

WEBMERC_HALF = 20037508.342789244
WEBMERC_SIZE = WEBMERC_HALF * 2.0
TILE_PX = 256
SEVEN_DAYS = 7 * 24 * 3600
OSM_ATTRIBUTION = "© OpenStreetMap contributors"
USER_AGENT = "PSIP-H3-BDOT10k-Tkinter/2.0 (+https://github.com/marcin20035/PSIP_ms_L1)"
DEFAULT_TILE_URL = "https://tile.openstreetmap.org/{z}/{x}/{y}.png"
ORTHO_TILE_URL = ("https://mapy.geoportal.gov.pl/wss/service/PZGIK/ORTO/WMTS/StandardResolution"
    "?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0&LAYER=ORTOFOTOMAPA&STYLE=default"
    "&FORMAT=image/jpeg&TILEMATRIXSET=EPSG:3857&TILEMATRIX=EPSG:3857:{z}&TILEROW={y}&TILECOL={x}")
ORTHO_ATTRIBUTION = "Ortofotomapa • GUGiK / Geoportal.gov.pl"


class OSMTiles:
    """Two concurrent tile requests at most; no access to Tk outside UI thread."""

    # [NAUKA] Inicjalizuje obiekt: zapisuje stan, tworzy potrzebne elementy i rejestruje obsługę zdarzeń.
    # Wejście: self, notify, cache_dir, base_url, attribution. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: Path, ThreadPoolExecutor, threading.Lock, OrderedDict, set.
    def __init__(self, notify, cache_dir=None, *, base_url=None, attribution=OSM_ATTRIBUTION):
        self.notify = notify
        self.cache_dir = Path(cache_dir or Path.home() / ".psip_h3" / "osm_tiles")
        self.base_url = base_url or os.environ.get("PSIP_OSM_TILE_URL", DEFAULT_TILE_URL)
        self.attribution = attribution
        self.executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="osm-tile")
        self.lock = threading.Lock()
        self.memory = OrderedDict()
        self.pending = set()
        self.futures = {}
        self.failure_until = {}
        self.expiry_cache = {}
        self.visible_keys = set()
        self.closed = False

    # [NAUKA] Funkcja zoom_for_scale grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: scale.
    # Ważne wywołania w tym bloku: max, min, round, math.log2.
    @staticmethod
    def zoom_for_scale(scale):
        if scale <= 0:
            return 8
        return max(2, min(17, round(math.log2(WEBMERC_SIZE * scale / (TILE_PX * 1.0)))))

    # [NAUKA] Funkcja tile_span grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: z.
    @staticmethod
    def tile_span(z):
        return WEBMERC_SIZE / (2 ** z)

    # [NAUKA] Funkcja viewport_tiles grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: center, scale, size, zoom.
    # Ważne wywołania w tym bloku: OSMTiles.tile_span, max, min, int, math.floor.
    @staticmethod
    def viewport_tiles(center, scale, size, zoom):
        w, h = size
        cx, cy = center
        span = OSMTiles.tile_span(zoom)
        west = cx - w / (2 * scale)
        east = cx + w / (2 * scale)
        south = cy - h / (2 * scale)
        north = cy + h / (2 * scale)
        max_tile = 2 ** zoom - 1
        x0 = max(0, int(math.floor((west + WEBMERC_HALF) / span)))
        x1 = min(max_tile, int(math.floor((east + WEBMERC_HALF) / span)))
        y0 = max(0, int(math.floor((WEBMERC_HALF - north) / span)))
        y1 = min(max_tile, int(math.floor((WEBMERC_HALF - south) / span)))
        return x0, x1, y0, y1

    # [NAUKA] Funkcja _tile_paths grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, key. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: str.
    def _tile_paths(self, key):
        z, x, y = key
        folder = self.cache_dir / str(z) / str(x)
        return folder / f"{y}.png", folder / f"{y}.json"

    # [NAUKA] Funkcja _remember grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, key, tile. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.memory.move_to_end, len, self.memory.popitem.
    def _remember(self, key, tile):
        with self.lock:
            self.memory[key] = tile
            self.memory.move_to_end(key)
            while len(self.memory) > 250:
                self.memory.popitem(last=False)

    # [NAUKA] Funkcja _tile grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, key, allow_network. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self._tile_paths, self.memory.get, path.is_file, self._expiry, self.memory.move_to_end.
    def _tile(self, key, allow_network):
        with self.lock:
            tile = self.memory.get(key)
            if tile is not None:
                self.memory.move_to_end(key)
        path, meta = self._tile_paths(key)
        if tile is None and path.is_file():
            try:
                with Image.open(path) as source:
                    tile = source.convert("RGB")
                    tile.load()
                self._remember(key, tile)
            except (OSError, ValueError):
                tile = None
        if allow_network:
            expiry = self._expiry(meta)
            if tile is None or expiry < time.time():
                self._schedule(key)
        return tile

    # [NAUKA] Funkcja _read_meta grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: path.
    # Ważne wywołania w tym bloku: json.loads, path.read_text.
    @staticmethod
    def _read_meta(path):
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    # [NAUKA] Funkcja _expiry grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, path. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self._read_meta, float, meta.get.
    def _expiry(self, path):
        with self.lock:
            if path in self.expiry_cache:
                return self.expiry_cache[path]
        meta = self._read_meta(path)
        expiry = float(meta.get("expires", 0))
        with self.lock:
            self.expiry_cache[path] = expiry
        return expiry

    # [NAUKA] Cel funkcji opisuje także poniższy docstring. Funkcja realizuje operację _schedule.
    # Wejście: self, key. self to bieżący obiekt klasy.
    def _schedule(self, key):
        """Offline mode: missing tiles are never downloaded."""
        return

    # [NAUKA] Funkcja _compute_expiry grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: headers.
    # Ważne wywołania w tym bloku: time.time, headers.get, re.search, max, int.
    @staticmethod
    def _compute_expiry(headers):
        now = time.time()
        cc = headers.get("Cache-Control", "")
        match = re.search(r"max-age\s*=\s*(\d+)", cc, re.I)
        if match:
            return now + max(0, int(match.group(1)))
        expires = headers.get("Expires")
        if expires:
            try:
                return max(now, parsedate_to_datetime(expires).timestamp())
            except (ValueError, TypeError):
                pass
        return now + SEVEN_DAYS

    # [NAUKA] Cel funkcji opisuje także poniższy docstring. Funkcja realizuje operację _fetch.
    # Wejście: self, key. self to bieżący obiekt klasy.
    def _fetch(self, key):
        """Offline mode also blocks direct fetch calls."""
        return

    # [NAUKA] Cel funkcji opisuje także poniższy docstring. Funkcja realizuje operację cancel_obsolete.
    # Wejście: self, visible. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: set, list, self.futures.items, future.done, self.pending.discard.
    def cancel_obsolete(self, visible=()):
        """Cancel queued requests; active downloads may finish and enter cache."""
        with self.lock:
            self.visible_keys = set(visible)
            for key, future in list(self.futures.items()):
                if future.done() or (key not in self.visible_keys and future.cancel()):
                    self.pending.discard(key)
                    self.futures.pop(key, None)

    # [NAUKA] Cel funkcji opisuje także poniższy docstring. Funkcja realizuje operację _cached_parent.
    # Wejście: self, key. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: range, self._tile, min, parent.crop((left, top, left + span, top + span)).resize, parent.crop.
    def _cached_parent(self, key):
        """Preview from already cached coarser tiles; never fetch extra tiles."""
        z, x, y = key
        for depth in range(1, min(4, z-1)+1):
            factor = 2**depth
            parent = self._tile((z-depth, x//factor, y//factor), False)
            if parent is not None:
                span = TILE_PX/factor
                left, top = (x % factor)*span, (y % factor)*span
                return parent.crop((left, top, left+span, top+span)).resize(
                    (TILE_PX, TILE_PX), Image.Resampling.BILINEAR)
        return None

    # [NAUKA] Funkcja compose grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, center, scale, size, allow_network, zoom_override. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: Image.new, self.viewport_tiles, self.tile_span, sorted, self.zoom_for_scale.
    def compose(self, center, scale, size, allow_network=True, zoom_override=None):
        w, h = size
        result = Image.new("RGB", (w, h), "#e4e8e5")
        zoom = self.zoom_for_scale(scale) if zoom_override is None else zoom_override
        x0, x1, y0, y1 = self.viewport_tiles(center, scale, size, zoom)
        tiles_count = (x1 - x0 + 1) * (y1 - y0 + 1)
        # Protect tile servers and the app from pathological zoom/window extents.
        while tiles_count > 50 and zoom > 2:
            zoom -= 1
            x0, x1, y0, y1 = self.viewport_tiles(center, scale, size, zoom)
            tiles_count = (x1 - x0 + 1) * (y1 - y0 + 1)
        if x0 > x1 or y0 > y1:
            return result
        if allow_network:
            self.cancel_obsolete({(zoom, x, y) for x in range(x0, x1+1) for y in range(y0, y1+1)})
        cx, cy = center
        span = self.tile_span(zoom)
        px_span = span * scale
        # Request centre of the visible map first, not its top-left corner.
        coords = sorted(((x,y) for y in range(y0,y1+1) for x in range(x0,x1+1)),
                        key=lambda p: (p[0]-(x0+x1)/2)**2+(p[1]-(y0+y1)/2)**2)
        for x, y in coords:
                tile = self._tile((zoom, x, y), allow_network)
                if tile is None:
                    tile = self._cached_parent((zoom,x,y))
                    if tile is None:
                        continue
                left = round(((x * span - WEBMERC_HALF) - cx) * scale + w / 2)
                top = round((cy - (WEBMERC_HALF - y * span)) * scale + h / 2)
                right = round(((x + 1) * span - WEBMERC_HALF - cx) * scale + w / 2)
                bottom = round((cy - (WEBMERC_HALF - (y + 1) * span)) * scale + h / 2)
                width, height = max(1, right - left), max(1, bottom - top)
                # Crop source first to avoid huge images at extreme zoom.
                if width > 6000 or height > 6000:
                    continue
                patch = tile.resize((width, height), Image.Resampling.BILINEAR)
                result.paste(patch, (left, top))
        return result

    # [NAUKA] Funkcja shutdown grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.executor.shutdown.
    def shutdown(self):
        with self.lock:
            self.closed = True
        self.executor.shutdown(wait=False, cancel_futures=True)
