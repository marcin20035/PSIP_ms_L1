"""Polskie nazwy klas BDOT10k (schemat 2021) do przyjaznego interfejsu.

Nazwy według GUGiK / WODGiK i rozporządzenia 27.07.2021.
Kody są zawsze dostępne w trybie profesjonalnym.
"""
from __future__ import annotations
import re

BASE_NAMES = {
    "ADJA": "Jednostki podziału administracyjnego",
    "ADMS": "Miejscowości",
    "BUBD": "Budynki",
    "BIUB": "Inne budowle (wariant oznaczenia BIUB)",
    "BUHD": "Budowle hydrotechniczne",
    "BUIB": "Inne budowle (np. perony, rampy)",
    "BUIN": "Budowle inżynierskie (np. mosty)",
    "BUIT": "Inne urządzenia techniczne",
    "BUSP": "Obiekty sportowe",
    "BUTR": "Urządzenia transportowe",
    "BUUO": "Umocnienia drogowe, kolejowe i wodne",
    "BUWT": "Wysokie budowle techniczne",
    "BUZM": "Budowle ziemne (np. wały, nasypy)",
    "BUZT": "Zbiorniki techniczne",
    "KUHO": "Kompleksy usług hotelarskich",
    "KUHU": "Bazary i targowiska",
    "KUKO": "Kompleksy komunikacyjne",
    "KUOS": "Kompleksy oświatowe",
    "KUOZ": "Kompleksy ochrony zdrowia i opieki",
    "KUPG": "Kompleksy przemysłowo-gospodarcze",
    "KUSC": "Kompleksy sakralne i cmentarze",
    "KUSK": "Kompleksy sportowe i rekreacyjne",
    "KUZA": "Kompleksy zabytkowo-historyczne",
    "OIKM": "Obiekty związane z komunikacją",
    "OIMK": "Mokradła",
    "OIOR": "Obiekty orientacyjne (np. pomniki)",
    "OIPR": "Obiekty przyrodnicze",
    "OISZ": "Szuwary",
    "PTGN": "Grunty nieużytkowane",
    "PTKM": "Tereny komunikacyjne",
    "PTLZ": "Lasy i zadrzewienia",
    "PTNZ": "Pozostałe tereny niezabudowane",
    "PTPL": "Place",
    "PTRK": "Roślinność krzewiasta",
    "PTSO": "Składowiska odpadów",
    "PTTR": "Trawy i uprawy rolne",
    "PTUT": "Uprawy trwałe (np. sady)",
    "PTWP": "Wody powierzchniowe",
    "PTWZ": "Wyrobiska i zwałowiska",
    "PTZB": "Tereny zabudowane",
    "SKDR": "Drogi",
    "SKJZ": "Jezdnie",
    "SKPP": "Przeprawy",
    "SKRP": "Ścieżki piesze i rowerowe",
    "SKRW": "Ronda i węzły drogowe",
    "SKTR": "Tory kolejowe i tramwajowe",
    "SULN": "Linie elektroenergetyczne",
    "SUPR": "Przewody rurowe",
    "SWKN": "Kanały",
    "SWRM": "Rowy melioracyjne",
    "SWRS": "Rzeki i strumienie",
    "TCON": "Obszary Natura 2000",
    "TCRZ": "Rezerwaty przyrody",
    "TCPK": "Parki krajobrazowe",
    "TCPN": "Parki narodowe",
}

GEOMETRY = {"a": "powierzchnia", "l": "linia", "p": "punkt"}
GROUPS = {
    "AD": "Administracja i miejscowości", "BU": "Budynki i infrastruktura",
    "KU": "Kompleksy użytkowania terenu", "OI": "Inne obiekty",
    "PT": "Pokrycie terenu", "SK": "Transport i komunikacja",
    "SU": "Sieci uzbrojenia terenu", "SW": "Wody i cieki",
    "TC": "Ochrona przyrody", "RT": "Rzeźba terenu",
}

# [NAUKA] Cel funkcji opisuje także poniższy docstring. Funkcja realizuje operację code_label.
# Wejście: layer, professional.
# Ważne wywołania w tym bloku: layer.lower().replace, key.split, parts[0].upper, BASE_NAMES.get, GEOMETRY.get.
def code_label(layer: str, professional: bool = False) -> str:
    """Przykład: Budynki [OT_BUBD_A] — powierzchnia."""
    key = layer.lower().replace("ot_", "", 1)
    parts = key.split("_")
    base = parts[0].upper()
    name = BASE_NAMES.get(base, f"Klasa {base}")
    if not professional:
        return name
    kind = GEOMETRY.get(parts[-1], "obiekt")
    return f"{name} [OT_{key.upper()}] — {kind}"


# [NAUKA] Funkcja metric_label grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: name, professional.
# Ważne wywołania w tym bloku: re.fullmatch, match.groups, code_label.
def metric_label(name: str, professional: bool = False) -> str:
    from iop_ui import LABELS
    if name in LABELS:
        return LABELS[name] + (f" [{name}]" if professional else "")
    match = re.fullmatch(r"(area|length|count)_([a-z0-9_]+?)(?:_(m2|m))?", name)
    if not match:
        return name
    operation, layer, _ = match.groups()
    operation_label = {"area": "Powierzchnia", "length": "Długość", "count": "Liczba"}[operation]
    unit = {"area": "m²", "length": "m", "count": "szt."}[operation]
    return f"{operation_label}: {code_label(layer, professional)} ({unit})"


# [NAUKA] Funkcja attribute_label grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: name, professional.
# Ważne wywołania w tym bloku: name.startswith, common.get, metric_label, name.lower().replace, name.replace.
def attribute_label(name: str, professional: bool = False) -> str:
    from iop_ui import LABELS
    if name in LABELS:
        return metric_label(name, professional)
    common = {
        "h3_id": "Identyfikator heksagonu H3",
        "resolution": "Rozdzielczość H3",
        "rodzaj": "Rodzaj obiektu", "nazwa": "Nazwa",
        "funkcjaogolna": "Funkcja ogólna", "id": "Identyfikator",
        "kategoriezarzadzania": "Kategoria zarządzania",
        "klasadrogi": "Klasa drogi",
        "wysokosc": "Wysokość", "liczbakondygnacji": "Liczba kondygnacji",
        "lokalnyid": "Identyfikator źródłowy", "uwagi": "Uwagi",
        "status": "Status", "powierzchnia": "Powierzchnia",
        "dlugosc": "Długość", "szerokosc": "Szerokość",
    }
    if name.startswith(("area_", "length_", "count_")):
        return metric_label(name, professional)
    label = common.get(name.lower().replace("_", ""), name.replace("_", " "))
    return f"{label} [{name}]" if professional and label != name else label


# [NAUKA] Funkcja group_of grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: layer.
# Ważne wywołania w tym bloku: layer.lower().split, GROUPS.get, parts[1][:2].upper, layer.lower, len.
def group_of(layer: str) -> str:
    parts = layer.lower().split("_")
    category = parts[1][:2].upper() if len(parts) > 1 else ""
    return GROUPS.get(category, "Pozostałe obiekty")


# [NAUKA] Funkcja preset_layers grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: names, preset.
# Ważne wywołania w tym bloku: set, choices.intersection, groups.get.
def preset_layers(names, preset):
    choices = set(names)
    groups = {
        "Budynki": {"ot_bubd_a"},
        "Drogi i kolej": {"ot_skdr_l", "ot_skjz_l", "ot_skrp_l", "ot_sktr_l", "ot_skrw_p"},
        "Wody": {"ot_swrs_l", "ot_swkn_l", "ot_swrm_l", "ot_ptwp_a"},
        "Lasy i teren": {"ot_ptlz_a", "ot_pttr_a", "ot_ptrk_a", "ot_ptzb_a", "ot_ptut_a", "ot_ptgn_a"},
        "Wszystkie": choices,
        "Brak": set(),
    }
    return choices.intersection(groups.get(preset, set()))
