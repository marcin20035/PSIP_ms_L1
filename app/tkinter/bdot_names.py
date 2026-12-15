"""Polskie nazwy klas BDOT10k (schemat 2021) do przyjaznego interfejsu.

Nazwy według GUGiK / WODGiK i rozporządzenia 27.07.2021.
Kody są zawsze dostępne w trybie profesjonalnym.
"""
# Wiersz 1 bloku — Tekst dokumentacji.
# Wiersz 2 bloku — Dalsza część wyrażenia lub tekstu w moduł.
# Wiersz 3 bloku — Dalsza część wyrażenia lub tekstu w moduł.
# Wiersz 4 bloku — Dalsza część wyrażenia lub tekstu w moduł.
from __future__ import annotations
# Udostępnia annotations z modułu __future__.
import re
# Udostępnia re.

BASE_NAMES = {
# Tworzy słownik dla BASE_NAMES.
    "ADJA": "Jednostki podziału administracyjnego",
    # Kolejna część danych lub definicji używanej w moduł.
    "ADMS": "Miejscowości",
    # Kolejna część danych lub definicji używanej w moduł.
    "BUBD": "Budynki",
    # Kolejna część danych lub definicji używanej w moduł.
    "BIUB": "Inne budowle (wariant oznaczenia BIUB)",
    # Kolejna część danych lub definicji używanej w moduł.
    "BUHD": "Budowle hydrotechniczne",
    # Kolejna część danych lub definicji używanej w moduł.
    "BUIB": "Inne budowle (np. perony, rampy)",
    # Kolejna część danych lub definicji używanej w moduł.
    "BUIN": "Budowle inżynierskie (np. mosty)",
    # Kolejna część danych lub definicji używanej w moduł.
    "BUIT": "Inne urządzenia techniczne",
    # Kolejna część danych lub definicji używanej w moduł.
    "BUSP": "Obiekty sportowe",
    # Kolejna część danych lub definicji używanej w moduł.
    "BUTR": "Urządzenia transportowe",
    # Kolejna część danych lub definicji używanej w moduł.
    "BUUO": "Umocnienia drogowe, kolejowe i wodne",
    # Kolejna część danych lub definicji używanej w moduł.
    "BUWT": "Wysokie budowle techniczne",
    # Kolejna część danych lub definicji używanej w moduł.
    "BUZM": "Budowle ziemne (np. wały, nasypy)",
    # Kolejna część danych lub definicji używanej w moduł.
    "BUZT": "Zbiorniki techniczne",
    # Kolejna część danych lub definicji używanej w moduł.
    "KUHO": "Kompleksy usług hotelarskich",
    # Kolejna część danych lub definicji używanej w moduł.
    "KUHU": "Bazary i targowiska",
    # Kolejna część danych lub definicji używanej w moduł.
    "KUKO": "Kompleksy komunikacyjne",
    # Kolejna część danych lub definicji używanej w moduł.
    "KUOS": "Kompleksy oświatowe",
    # Kolejna część danych lub definicji używanej w moduł.
    "KUOZ": "Kompleksy ochrony zdrowia i opieki",
    # Kolejna część danych lub definicji używanej w moduł.
    "KUPG": "Kompleksy przemysłowo-gospodarcze",
    # Kolejna część danych lub definicji używanej w moduł.
    "KUSC": "Kompleksy sakralne i cmentarze",
    # Kolejna część danych lub definicji używanej w moduł.
    "KUSK": "Kompleksy sportowe i rekreacyjne",
    # Kolejna część danych lub definicji używanej w moduł.
    "KUZA": "Kompleksy zabytkowo-historyczne",
    # Kolejna część danych lub definicji używanej w moduł.
    "OIKM": "Obiekty związane z komunikacją",
    # Kolejna część danych lub definicji używanej w moduł.
    "OIMK": "Mokradła",
    # Kolejna część danych lub definicji używanej w moduł.
    "OIOR": "Obiekty orientacyjne (np. pomniki)",
    # Kolejna część danych lub definicji używanej w moduł.
    "OIPR": "Obiekty przyrodnicze",
    # Kolejna część danych lub definicji używanej w moduł.
    "OISZ": "Szuwary",
    # Kolejna część danych lub definicji używanej w moduł.
    "PTGN": "Grunty nieużytkowane",
    # Kolejna część danych lub definicji używanej w moduł.
    "PTKM": "Tereny komunikacyjne",
    # Kolejna część danych lub definicji używanej w moduł.
    "PTLZ": "Lasy i zadrzewienia",
    # Kolejna część danych lub definicji używanej w moduł.
    "PTNZ": "Pozostałe tereny niezabudowane",
    # Kolejna część danych lub definicji używanej w moduł.
    "PTPL": "Place",
    # Kolejna część danych lub definicji używanej w moduł.
    "PTRK": "Roślinność krzewiasta",
    # Kolejna część danych lub definicji używanej w moduł.
    "PTSO": "Składowiska odpadów",
    # Kolejna część danych lub definicji używanej w moduł.
    "PTTR": "Trawy i uprawy rolne",
    # Kolejna część danych lub definicji używanej w moduł.
    "PTUT": "Uprawy trwałe (np. sady)",
    # Kolejna część danych lub definicji używanej w moduł.
    "PTWP": "Wody powierzchniowe",
    # Kolejna część danych lub definicji używanej w moduł.
    "PTWZ": "Wyrobiska i zwałowiska",
    # Kolejna część danych lub definicji używanej w moduł.
    "PTZB": "Tereny zabudowane",
    # Kolejna część danych lub definicji używanej w moduł.
    "SKDR": "Drogi",
    # Kolejna część danych lub definicji używanej w moduł.
    "SKJZ": "Jezdnie",
    # Kolejna część danych lub definicji używanej w moduł.
    "SKPP": "Przeprawy",
    # Kolejna część danych lub definicji używanej w moduł.
    "SKRP": "Ścieżki piesze i rowerowe",
    # Kolejna część danych lub definicji używanej w moduł.
    "SKRW": "Ronda i węzły drogowe",
    # Kolejna część danych lub definicji używanej w moduł.
    "SKTR": "Tory kolejowe i tramwajowe",
    # Kolejna część danych lub definicji używanej w moduł.
    "SULN": "Linie elektroenergetyczne",
    # Kolejna część danych lub definicji używanej w moduł.
    "SUPR": "Przewody rurowe",
    # Kolejna część danych lub definicji używanej w moduł.
    "SWKN": "Kanały",
    # Kolejna część danych lub definicji używanej w moduł.
    "SWRM": "Rowy melioracyjne",
    # Kolejna część danych lub definicji używanej w moduł.
    "SWRS": "Rzeki i strumienie",
    # Kolejna część danych lub definicji używanej w moduł.
    "TCON": "Obszary Natura 2000",
    # Kolejna część danych lub definicji używanej w moduł.
    "TCRZ": "Rezerwaty przyrody",
    # Kolejna część danych lub definicji używanej w moduł.
    "TCPK": "Parki krajobrazowe",
    # Kolejna część danych lub definicji używanej w moduł.
    "TCPN": "Parki narodowe",
    # Kolejna część danych lub definicji używanej w moduł.
}
# Domyka słownik lub zbiór.

GEOMETRY = {"a": "powierzchnia", "l": "linia", "p": "punkt"}
# Tworzy słownik dla GEOMETRY.
GROUPS = {
# Tworzy słownik dla GROUPS.
    "AD": "Administracja i miejscowości", "BU": "Budynki i infrastruktura",
    # Kolejna część danych lub definicji używanej w moduł.
    "KU": "Kompleksy użytkowania terenu", "OI": "Inne obiekty",
    # Kolejna część danych lub definicji używanej w moduł.
    "PT": "Pokrycie terenu", "SK": "Transport i komunikacja",
    # Kolejna część danych lub definicji używanej w moduł.
    "SU": "Sieci uzbrojenia terenu", "SW": "Wody i cieki",
    # Kolejna część danych lub definicji używanej w moduł.
    "TC": "Ochrona przyrody", "RT": "Rzeźba terenu",
    # Kolejna część danych lub definicji używanej w moduł.
}
# Domyka słownik lub zbiór.

# [NAUKA] Cel funkcji opisuje także poniższy docstring. Funkcja realizuje operację code_label.
# Wejście: layer, professional.
# Ważne wywołania w tym bloku: layer.lower().replace, key.split, parts[0].upper, BASE_NAMES.get, GEOMETRY.get.
def code_label(layer: str, professional: bool = False) -> str:
# Cel funkcji opisuje także poniższy docstring. Funkcja realizuje operację code_label.
    """Przykład: Budynki [OT_BUBD_A] — powierzchnia."""
    # Tekst dokumentacji.
    key = layer.lower().replace("ot_", "", 1)
    # Zapisuje wynik w key. Wywołuje layer.lower().replace z podanymi argumentami.
    parts = key.split("_")
    # Zapisuje wynik w parts. Dzieli tekst na części.
    base = parts[0].upper()
    # Zapisuje wynik w base. Wywołuje parts[0].upper z podanymi argumentami.
    name = BASE_NAMES.get(base, f"Klasa {base}")
    # Zapisuje wynik w name. Odczytuje wartość z obiektu. W słowniku drugi argument jest wartością zastępczą.
    if not professional:
    # Wchodzi do bloku, jeśli professional jest fałszywe lub puste.
        return name
        # Kończy funkcję i zwraca name.
    kind = GEOMETRY.get(parts[-1], "obiekt")
    # Zapisuje wynik w kind. Odczytuje wartość z obiektu. W słowniku drugi argument jest wartością zastępczą.
    return f"{name} [OT_{key.upper()}] — {kind}"
    # Kończy funkcję i zwraca f'{name} [OT_{key.upper()}] — {kind}'. Wstawia aktualne wartości do tekstu w miejscach oznaczonych klamrami.


# [NAUKA] Funkcja metric_label grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: name, professional.
# Ważne wywołania w tym bloku: re.fullmatch, match.groups, code_label.
def metric_label(name: str, professional: bool = False) -> str:
# Definiuje funkcję metric_label. Ciało wykona się przy wywołaniu.
    from iop_ui import LABELS
    # Udostępnia LABELS z modułu iop_ui.
    if name in LABELS:
    # Wykonuje blok, gdy name in LABELS.
        return LABELS[name] + (f" [{name}]" if professional else "")
        # Kończy funkcję i zwraca LABELS[name] + (f' [{name}]' if professional else ''). Oblicza LABELS[name] + (f' [{name}]' if professional else '').
    match = re.fullmatch(r"(area|length|count)_([a-z0-9_]+?)(?:_(m2|m))?", name)
    # Zapisuje wynik w match. Wywołuje re.fullmatch z podanymi argumentami.
    if not match:
    # Wchodzi do bloku, jeśli match jest fałszywe lub puste.
        return name
        # Kończy funkcję i zwraca name.
    operation, layer, _ = match.groups()
    # Zapisuje wynik w (operation, layer, _). Wywołuje match.groups z podanymi argumentami.
    operation_label = {"area": "Powierzchnia", "length": "Długość", "count": "Liczba"}[operation]
    # Zapisuje wynik w operation_label. Pobiera element lub fragment z {'area': 'Powierzchnia', 'length': 'Długość', 'count': 'Liczba'} według indeksu lub klucza.
    unit = {"area": "m²", "length": "m", "count": "szt."}[operation]
    # Zapisuje wynik w unit. Pobiera element lub fragment z {'area': 'm²', 'length': 'm', 'count': 'szt.'} według indeksu lub klucza.
    return f"{operation_label}: {code_label(layer, professional)} ({unit})"
    # Kończy funkcję i zwraca f'{operation_label}: {code_label(layer, professional)} ({unit})'. Wstawia aktualne wartości do tekstu w miejscach oznaczonych klamrami.


# [NAUKA] Funkcja attribute_label grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: name, professional.
# Ważne wywołania w tym bloku: name.startswith, common.get, metric_label, name.lower().replace, name.replace.
def attribute_label(name: str, professional: bool = False) -> str:
# Definiuje funkcję attribute_label. Ciało wykona się przy wywołaniu.
    from iop_ui import LABELS
    # Udostępnia LABELS z modułu iop_ui.
    if name in LABELS:
    # Wykonuje blok, gdy name in LABELS.
        return metric_label(name, professional)
        # Kończy funkcję i zwraca metric_label(name, professional). Wywołuje metric_label z podanymi argumentami.
    common = {
    # Tworzy słownik dla common.
        "h3_id": "Identyfikator heksagonu H3",
        # Kolejna część danych lub definicji używanej w attribute_label.
        "resolution": "Rozdzielczość H3",
        # Kolejna część danych lub definicji używanej w attribute_label.
        "rodzaj": "Rodzaj obiektu", "nazwa": "Nazwa",
        # Kolejna część danych lub definicji używanej w attribute_label.
        "funkcjaogolna": "Funkcja ogólna", "id": "Identyfikator",
        # Kolejna część danych lub definicji używanej w attribute_label.
        "kategoriezarzadzania": "Kategoria zarządzania",
        # Kolejna część danych lub definicji używanej w attribute_label.
        "klasadrogi": "Klasa drogi",
        # Kolejna część danych lub definicji używanej w attribute_label.
        "wysokosc": "Wysokość", "liczbakondygnacji": "Liczba kondygnacji",
        # Kolejna część danych lub definicji używanej w attribute_label.
        "lokalnyid": "Identyfikator źródłowy", "uwagi": "Uwagi",
        # Kolejna część danych lub definicji używanej w attribute_label.
        "status": "Status", "powierzchnia": "Powierzchnia",
        # Kolejna część danych lub definicji używanej w attribute_label.
        "dlugosc": "Długość", "szerokosc": "Szerokość",
        # Kolejna część danych lub definicji używanej w attribute_label.
    }
    # Domyka słownik lub zbiór.
    if name.startswith(("area_", "length_", "count_")):
    # Wykonuje blok, gdy name.startswith(('area_', 'length_', 'count_')).
        return metric_label(name, professional)
        # Kończy funkcję i zwraca metric_label(name, professional). Wywołuje metric_label z podanymi argumentami.
    label = common.get(name.lower().replace("_", ""), name.replace("_", " "))
    # Zapisuje wynik w label. Odczytuje wartość z obiektu. W słowniku drugi argument jest wartością zastępczą.
    return f"{label} [{name}]" if professional and label != name else label
    # Kończy funkcję i zwraca f'{label} [{name}]' if professional and label != name else label. Wybiera pierwszą wartość, gdy zachodzi professional and label != name, w przeciwnym razie drugą.


# [NAUKA] Funkcja group_of grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: layer.
# Ważne wywołania w tym bloku: layer.lower().split, GROUPS.get, parts[1][:2].upper, layer.lower, len.
def group_of(layer: str) -> str:
# Definiuje funkcję group_of. Ciało wykona się przy wywołaniu.
    parts = layer.lower().split("_")
    # Zapisuje wynik w parts. Dzieli tekst na części.
    category = parts[1][:2].upper() if len(parts) > 1 else ""
    # Zapisuje wynik w category. Wybiera pierwszą wartość, gdy zachodzi len(parts) > 1, w przeciwnym razie drugą.
    return GROUPS.get(category, "Pozostałe obiekty")
    # Kończy funkcję i zwraca GROUPS.get(category, 'Pozostałe obiekty'). Odczytuje wartość z obiektu. W słowniku drugi argument jest wartością zastępczą.


# [NAUKA] Funkcja preset_layers grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: names, preset.
# Ważne wywołania w tym bloku: set, choices.intersection, groups.get.
def preset_layers(names, preset):
# Definiuje funkcję preset_layers. Ciało wykona się przy wywołaniu.
    choices = set(names)
    # Zapisuje wynik w choices. Ustawia wartość lub stan wskazanego obiektu.
    groups = {
    # Tworzy słownik dla groups.
        "Budynki": {"ot_bubd_a"},
        # Kolejna część danych lub definicji używanej w preset_layers.
        "Drogi i kolej": {"ot_skdr_l", "ot_skjz_l", "ot_skrp_l", "ot_sktr_l", "ot_skrw_p"},
        # Kolejna część danych lub definicji używanej w preset_layers.
        "Wody": {"ot_swrs_l", "ot_swkn_l", "ot_swrm_l", "ot_ptwp_a"},
        # Kolejna część danych lub definicji używanej w preset_layers.
        "Lasy i teren": {"ot_ptlz_a", "ot_pttr_a", "ot_ptrk_a", "ot_ptzb_a", "ot_ptut_a", "ot_ptgn_a"},
        # Kolejna część danych lub definicji używanej w preset_layers.
        "Wszystkie": choices,
        # Kolejna część danych lub definicji używanej w preset_layers.
        "Brak": set(),
        # Kolejna część danych lub definicji używanej w preset_layers.
    }
    # Domyka słownik lub zbiór.
    return choices.intersection(groups.get(preset, set()))
    # Kończy funkcję i zwraca choices.intersection(groups.get(preset, set())). Wywołuje choices.intersection z podanymi argumentami.
