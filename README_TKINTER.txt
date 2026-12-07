PSIP H3 + BDOT10K — WERSJA 4 (TKINTER)
======================================
Projekt: PSIP_ms_L1 / powiat miński / EPSG:3857

INSTALACJA W ISTNIEJĄCYM PROJEKCIE — WINDOWS 11
1. Zamknij uruchomioną aplikację PSIP.
2. Uruchom Docker Desktop. Kontener remote-db-env-test-postgis-1 ma być HEALTHY,
   z mapowaniem 0.0.0.0:5444->5432/tcp.
3. Dla bezpieczeństwa zrób kopię dotychczasowego folderu app/tkinter.
4. Rozpakuj CAŁY ZIP bezpośrednio do folderu:
      C:\Users\hello\PSIP_ms_L1
   Nadpisz pliki poprzedniej aplikacji. Nie twórz dodatkowego podfolderu.
5. Uruchom poprzedni zielony skrót MAPA H3 – START z pulpitu.
   Jeżeli skrótu nie ma: uruchom ZROB_ZIELONY_SKROT.bat, a następnie skrót.
   Alternatywa: URUCHOM_MAPE_H3.bat.
6. Gdyby brakowało zależności, skrypt BAT zainstaluje Pillow,
   psycopg2-binary i reportlab (internet potrzebny tylko do instalacji).

POŁĄCZENIE (DOMYŚLNE)
localhost | port 5444 | baza psip | użytkownik psip | hasło psip
Można ręcznie zmienić te wartości w formularzu.
Aplikacja działa w TRYBIE ODCZYTU, korzysta z istniejących tabel
PostGIS grid.agg_h3_r7, grid.agg_h3_r8, grid.agg_h3_r9 i bdot.*.
Nie wykonuje zmian w bazie ani repozytorium, nic nie commituje.

CO NOWEGO W V4
• Płynniejszy zoom kółkiem pod kursorem; tani podgląd obrazu w ruchu,
  tylko jeden pełny render w tle, a dokładne odświeżenie po zakończeniu.
• Wydajniejsze wyszukiwanie widocznych heksagonów dzięki indeksowi siatki
  w pamięci; na zbliżeniach nie rysuje całych 12 460 heksagonów R9.
• Tryby PROSTY i PROFESJONALNY w górnym pasku:
    Prosty: Budynki, Drogi, Tereny leśne itd.
    Profesjonalny: nazwa + dokładny kod BDOT w nawiasie, np. OT_BUBD_A.
  Oryginalne kolumny SQL pozostają niezmienione.
• Dymki po zatrzymaniu kursora: warstwa BDOT lub numer i wartość H3.
• Wyszukiwarka miejscowości i adresów: wpisz nazwę, naciśnij Enter
  lub „Znajdź na mapie”. Pokazuje wyniki w granicach okolic powiatu.
• Przełączniki warstw: OSM, H3, obiekty BDOT, Budynki, Drogi i kolej,
  Wody, Lasy i teren oraz szczegółowy wybór wszystkich 64 klas BDOT.
• Przycisk PORÓWNAJ DWA HEKSAGONY: kliknij A i B na mapie,
  zobacz różnice we wszystkich 64 agregacjach. Zaznaczenia A i B
  pojawiają się na mapie na niebiesko i żółto.

ZACHOWANE FUNKCJE
• H3 R7 / R8 / R9 i ich agregacje BDOT10K.
• Kliknięcie heksagonu: 64 wartości BDOT10K, przewijana tabela.
• Shift + kliknięcie: źródłowe atrybuty pobliskich obiektów BDOT.
• Przeciąganie myszą: przesuwanie mapy, „Dopasuj mapę”.
• Kolorowanie H3 wg wybranego atrybutu i przezroczystość warstwy.
• Podkład OpenStreetMap; dane z cache przy kolejnych otwarciach.
• Eksport mapy PNG, raport PDF i pełne CSV.

WAŻNE
1. Budynki i inne szczegóły BDOT są pobierane tylko dla widocznego
   obszaru, po przybliżeniu. Przy zbyt wielu obiektach działają limity
   wydajności (zostanie pokazany komunikat o części wyników).
2. OSM i wyszukiwanie adresów wymagają internetu.
   Szukanie korzysta z publicznego Nominatim OSM; każde wyszukanie
   przesyła tam wpisany tekst, bez automatycznych sugestii.
   Zasady: https://operations.osmfoundation.org/policies/nominatim/
3. Dane OSM mają atrybucję © OpenStreetMap contributors.
   Kafelki: https://operations.osmfoundation.org/policies/tiles/
4. Tkinter używa renderowania CPU i nie jest silnikiem GPU Google Maps.
   V4 ogranicza zacięcia, ale płynność zależy od wydajności komputera,
   rozdzielczości monitora oraz liczby aktywnych obiektów BDOT.
5. Raport zachowuje jednostki m² / m / szt. Agregacje w bazie były
   liczone metrycznie w EPSG:2180, a geometrie przechowywane są w 3857.
6. Kody BDOT mapowane są na polskie nazwy według klasyfikacji BDOT10k.
   W otrzymanych danych występuje nietypowe oznaczenie OT_BIUB_L;
   prezentujemy je z wyraźną adnotacją, nie udając pewności jego znaczenia.

ŹRÓDŁA NAZW KLAS BDOT10K
https://www.geoportal.gov.pl/pl/dane/baza-danych-obiektow-topograficznych-bdot10k/
https://www.wodgik.katowice.pl/www/pobierz/VADEMECUM_UZYTKOWNIKA_BDOT10k.pdf

ZMIANY W PROJEKCIE
Nadpisywane: app/tkinter/mapa_h3_tk.py, app/tkinter/bdot_overlay.py,
             app/tkinter/eksport_h3.py oraz README_TKINTER.txt.
Dodawane: app/tkinter/bdot_names.py, app/tkinter/miejsce_search.py.
Pliki bat i ikona są dostarczone dla kompletności.
Pliki w app/python, SQL, docker-compose, Docker oraz GitHub Actions
nie są modyfikowane przez tę paczkę.
