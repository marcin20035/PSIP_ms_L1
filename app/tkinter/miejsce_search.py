"""Jednorazowe wyszukiwanie miejscowości/adresów w OSM Nominatim.

Zgodnie z polityką publicznego serwera Nominatim: bez autocomplete,
bez masowych zapytań, pojedyncze wyszukiwanie po Enter/kliknięciu.
"""
# Wiersz 1 bloku — Tekst dokumentacji.
# Wiersz 2 bloku — Kolejna część danych lub definicji używanej w moduł.
# Wiersz 3 bloku — Dalsza część wyrażenia lub tekstu w moduł.
# Wiersz 4 bloku — Dalsza część wyrażenia lub tekstu w moduł.
from __future__ import annotations
# Udostępnia annotations z modułu __future__.
import json
# Udostępnia json.
import math
# Udostępnia math.
from urllib.parse import urlencode
# Udostępnia urlencode z modułu urllib.parse.
from urllib.request import Request, urlopen
# Udostępnia Request, urlopen z modułu urllib.request.

R = 6378137.0
# Ustawia R na 6378137.0.
MAX_LAT = 85.05112878
# Ustawia MAX_LAT na 85.05112878.
USER_AGENT = 'PSIP-Tkinter-H3/4.0 (https://github.com/marcin20035/PSIP_ms_L1)'
# Ustawia USER_AGENT na podany tekst.


# [NAUKA] Funkcja lonlat_to_merc grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: lon, lat.
# Ważne wywołania w tym bloku: max, min, float, math.radians, math.log.
def lonlat_to_merc(lon: float, lat: float) -> tuple[float, float]:
# Definiuje funkcję lonlat_to_merc. Ciało wykona się przy wywołaniu.
    lat = max(-MAX_LAT, min(MAX_LAT, float(lat)))
    # Zapisuje wynik w lat. Wybiera największą wartość.
    return (R * math.radians(float(lon)), R * math.log(math.tan(math.pi / 4 + math.radians(lat) / 2)))
    # Kończy funkcję i zwraca (R * math.radians(float(lon)), R * math.log(math.tan(math.pi / 4 + math.radians(lat) / 2))).


# [NAUKA] Funkcja merc_to_lonlat grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: x, y.
# Ważne wywołania w tym bloku: math.degrees, math.atan, math.exp.
def merc_to_lonlat(x: float, y: float) -> tuple[float, float]:
# Definiuje funkcję merc_to_lonlat. Ciało wykona się przy wywołaniu.
    return (math.degrees(x / R), math.degrees(2 * math.atan(math.exp(y / R)) - math.pi / 2))
    # Kończy funkcję i zwraca (math.degrees(x / R), math.degrees(2 * math.atan(math.exp(y / R)) - math.pi / 2)).


# [NAUKA] W aktualnym trybie lokalnym zgłasza komunikat o wyłączonym wyszukiwaniu internetowym.
# Wejście: text, bounds.
# Ważne wywołania w tym bloku: ValueError.
def find_place(text, bounds=None):
# W aktualnym trybie lokalnym zgłasza komunikat o wyłączonym wyszukiwaniu internetowym.
    raise ValueError('Tryb lokalny: wyszukiwanie internetowe wyłączone. Użyj „Szukaj atrybutów”.')
    # Zgłasza wyjątek i przerywa normalny przebieg.
