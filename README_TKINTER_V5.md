# PSIP Atlas terenu — Tkinter v5

## Uruchomienie

W katalogu `C:\Users\hello\PSIP_ms_L1` uruchom `URUCHOM_MAPE_H3.bat`.
Login: **psip**, hasło: **psip**. Wybierz tryb Prosty lub Profesjonalny.
Po poprawnym logowaniu mapa łączy się automatycznie z test (localhost:5444).
Docker musi być uruchomiony. Dostępne środowiska: test 5444, qa 5446, main 5447.
Każde połączenie aplikacji działa tylko do odczytu.

To lokalna bramka logowania z jednym wspólnym kontem, nie system indywidualnych
kont ani zabezpieczenie serwera. Hasło aplikacji nie nadaje ról w PostGIS.
Tryby oznaczają poziom szczegółowości interfejsu, a nie uprawnienia użytkownika.

## Nowe działanie

- Tabele `grid.iop_v2_r7/r8/r9`; domyślnie `iop_offroad`.
- Stała paleta zgodna ze stylem QGIS: czerwony → biały → zielony.
- Biały obejmuje -0,05 do +0,05. IOP nie jest procentem przejazdu.
- Prosty: sześć czytelnie nazwanych wskaźników, ukryte ustawienia bazy i narzędzia tabelaryczne.
- Profesjonalny: pełne agregacje, udziały powierzchni, gęstości, kody BDOT, tabela i CSV.
- Udziały w szczegółach komórki są wyświetlane jako procent powierzchni, IOP jako wskaźnik.
- Widoczna na mapie legenda, pomoc, zapamiętywanie i przywracanie widoku.
- Widok zapisuje się lokalnie w `data/tkinter_view.json`; bez danych logowania.
- Podkład OSM, wyszukiwanie, oryginalne obiekty BDOT, porównanie A/B, PNG i PDF.
- Poprawione opisy IOP w eksportach. Raport sumuje wyłącznie agregacje BDOT, nie IOP ani udziały.

## Płynność

Zoom animowany wokół kursora; w trakcie ruchu przekształcany jest ostatni obraz,
a szczegółowy render wraca po zakończeniu. Nieaktualny render nie zastępuje
bieżącej animacji. Działa jeden pełny render w tle. Indeks w pamięci ogranicza
rysowanie do widocznych komórek. Kafelki mają cache pamięciowy i dyskowy;
metadane cache nie są czytane z dysku przy każdym renderze. Nieaktualne oczekujące
pobrania są pomijane po zmianie widoku. Maksymalnie dwa pobrania jednocześnie.

Płynność OSM zależy też od internetu i serwera. Aplikacja nie pobiera całego
obszaru na zapas. Podkład: © OpenStreetMap contributors.

## Sterowanie

Kółko: zoom. Przeciąganie: przesuwanie. Kliknięcie: dane komórki.
Ctrl+Home: cały powiat. Shift+klik: oryginalne obiekty BDOT.
Przycisk porównania: wybór A i B. Tryb można zmieniać bez ponownego logowania.

## Sprawdzenie

`py -m unittest discover -s tests -p test_tkinter_v5.py`

Sprawdzono logowanie poprawne i błędne, zgodność palety z QGIS, ujemne wartości
IOP, jednostki udziałów, inicjalizację okna, tryby, wczytanie R9 i animację zoomu.
Odczyt pełnych siatek: 302 / 1885 / 12460 komórek. Test renderu bez sieci,
1100×750 px: około 0,006 / 0,013 / 0,049 s na komputerze użytkownika.
To czas rysowania warstwy, nie pomiar FPS ani czas pobrania OSM.

## Proponowane kolejne funkcje

1. Pomiar odległości i powierzchni w metrycznym układzie EPSG:2180.
2. Porównanie dwóch map obok siebie: IOP, drogi, bariery lub różne siatki.
3. Scenariusze pojazdu i pogody, po ustaleniu oraz walidacji parametrów.
4. Własne notatki i zapis punktów terenowych do GeoJSON/CSV.
5. Osobne konta użytkowników i historia operacji, jeżeli aplikacja ma być współdzielona.

Wyznaczanie przejezdnej trasy wymaga osobnej analizy sieci, przejść i ograniczeń;
obecna mapa nie udaje nawigacji.

## Wybór podkładu — mapa i ortofotomapa

Na górnym pasku obok „Podkład” wybierz „Zwykła mapa” (OpenStreetMap)
albo „Ortofotomapa” (GUGiK / Geoportal). Checkbox pozwala wyłączyć podkład.
Przezroczystość H3 zmieniasz suwakiem; odznacz H3, aby obejrzeć same zdjęcia.
Zmiana zachowuje położenie, powiększenie i siatkę. Podkłady mają osobne cache.
PNG/PDF zachowują podkład wybrany przy rozpoczęciu eksportu i jego atrybucję.
Usługa orto wymaga internetu dla nowych kafelków; zdjęcia nie są obrazem na żywo.
Źródło: https://www.geoportal.gov.pl/pl/dane/ortofotomapa-orto/
Zweryfikowano GetCapabilities EPSG:3857 oraz pobranie kafla JPEG w okolicy Mińska Mazowieckiego.

## Usprawnienie płynności

- Przeciąganie przesuwa gotowy obraz na canvasie; nie przelicza bitmapy na każdy ruch myszy.
- Podgląd zoomu jest obliczany w osobnym wątku; Tk obsługuje wyłącznie prezentację obrazu.
- Jednocześnie działa najwyżej jeden pełny render i jeden lekki podgląd animacji.
- Gotowa warstwa H3/BDOT jest ponownie używana przy doczytywaniu kafelków dla tego samego widoku.
- Wiadomości o nowych kafelkach są łączone; nie anulują renderu, który jest właśnie kończony.
- Nieaktualne zadania pobierania są anulowane. Nowe kafelki ładowane są od środka widoku.
- Przy braku szczegółowego kafelka używany jest fragment już zapisanej mapy o niższej rozdzielczości,
  jeśli jest dostępny. Nie powoduje to dodatkowego pobierania obszarów na zapas.
- Pełna jakość wraca po zakończeniu ruchu. Nowe obszary nadal wymagają połączenia z internetem.

Pomiar lokalny: R9, 12 460 komórek, obraz 1600×900. Odświeżenie przy zachowanym
widoku: mediana 14,94 ms z cache warstwy zamiast 65,98 ms pełnego przerysowania
(4,41×). Obrazy porównano piksel po pikselu: identyczne. Pomiar nie obejmuje
sieci ani całego czasu wyświetlania w Tk; nie oznacza gwarantowanych FPS.

Kontrola przeciągania i kolejki: 100 ruchów, 30 szybkich żądań zoomu,
100 powiadomień o kafelkach i 4 zmiany podkładu. Końcowy obraz odpowiada bieżącemu
widokowi, bez błędów callbacków. Siedem testów automatycznych przechodzi.
