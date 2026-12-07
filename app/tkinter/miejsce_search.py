"""Jednorazowe wyszukiwanie miejscowości/adresów w OSM Nominatim.

Zgodnie z polityką publicznego serwera Nominatim: bez autocomplete,
bez masowych zapytań, pojedyncze wyszukiwanie po Enter/kliknięciu.
"""
from __future__ import annotations
import json
import math
from urllib.parse import urlencode
from urllib.request import Request, urlopen

R = 6378137.0
MAX_LAT = 85.05112878
USER_AGENT = 'PSIP-Tkinter-H3/4.0 (https://github.com/marcin20035/PSIP_ms_L1)'


# [NAUKA] Funkcja lonlat_to_merc grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: lon, lat.
# Ważne wywołania w tym bloku: max, min, float, math.radians, math.log.
def lonlat_to_merc(lon: float, lat: float) -> tuple[float, float]:
    lat = max(-MAX_LAT, min(MAX_LAT, float(lat)))
    return (R * math.radians(float(lon)), R * math.log(math.tan(math.pi / 4 + math.radians(lat) / 2)))


# [NAUKA] Funkcja merc_to_lonlat grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: x, y.
# Ważne wywołania w tym bloku: math.degrees, math.atan, math.exp.
def merc_to_lonlat(x: float, y: float) -> tuple[float, float]:
    return (math.degrees(x / R), math.degrees(2 * math.atan(math.exp(y / R)) - math.pi / 2))


# [NAUKA] W aktualnym trybie lokalnym zgłasza komunikat o wyłączonym wyszukiwaniu internetowym.
# Wejście: text, bounds.
# Ważne wywołania w tym bloku: ValueError.
def find_place(text, bounds=None):
    raise ValueError('Tryb lokalny: wyszukiwanie internetowe wyłączone. Użyj „Szukaj atrybutów”.')
