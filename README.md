# PSIP_ms_L1
- Marcin - minski
- Jakub - chełmski
- Stanisław - turecki
- Jan - warszawski
- Bartek - radomszczański
- Jan - miński
- Dominik - koniński
- Kacper - legnicki
- Tymoteusz - toruński
- Dawid - bocheński
- Daniel - sochaczewksi
- Julia - hajnowski
- Michał - biłgorajski
- maciej - kutnowski


## Aplikacja mapowa i analiza IOP

Kod przygotowania danych znajduje się w `app/python`, a aplikacja desktopowa
w `app/tkinter`. Uruchomienie na Windows: `URUCHOM_MAPE_H3.bat` lub
`py -3 app/tkinter/mapa_h3_tk.py`. Zależności: `requirements_tkinter.txt`.
Login demonstracyjny: `psip`, hasło: `psip`.

- [Aktualna instrukcja aplikacji](README_TKINTER_V7.md)
- [Narzędzia GIS i style punktów](README_TKINTER_V6.md)
- [Metoda IOP v2](README_IOP_V2.md)
- [Objaśnienia projektu do nauki w PyCharmie](OMOWIENIE_PROJEKTU.py)

Wersja lokalna mapy używa zapisanych kafli podkładu; pobieranie nowych kafli
jest wyłączone. Baza PostGIS musi być uruchomiona lokalnie i zawierać dane
projektu. Samo sklonowanie repozytorium nie kopiuje zawartości bazy.
Opcjonalny asystent mapy jest częścią aplikacji GIS. Osobna aplikacja
`Moj_LLM`, jej modele i historia rozmów nie należą do tego repozytorium.

Testy: `py -m unittest discover -s tests`.
Gałęzie środowisk pozostają `env-test`, `env-qa`, `main`.
Istniejący workflow uruchamia PostGIS i kontroluje siatki H3; nie przelicza
samoczynnie całego IOP v2 po każdym pushu.
