"""
PSIP_ms_L1 — przewodnik do otwarcia w PyCharmie.
Ten plik zawiera tylko objaśnienia. Uruchomienie nie zmienia bazy.
W plikach źródłowych wyszukaj [NAUKA], aby znaleźć komentarze przy funkcjach.

1. CO ROBI PROJEKT?
Wczytuje granicę powiatu mińskiego, tworzy trzy siatki heksagonalne H3,
importuje klasy BDOT10k, przypisuje ich miary komórkom i oblicza wskaźnik IOP.
Wyniki można prezentować na mapie. Wskaźnik nie jest gwarancją przejazdu pojazdu.

2. KOLEJNOŚĆ CZYTANIA KODU
app/python/h3_generator.py -> load.py -> bdot_download.py -> bdot_import.py
-> bdot_aggregate.py -> iop_passability.py (v1) -> iop_v2.py (v2).
Aplikacja mapowa: app/tkinter/mapa_h3_tk.py -> gis_app.py -> gis_tools.py.
Nie uruchamiaj skryptów importu i obliczeń tylko po to, aby je przeczytać:
część zastępuje tabele. iop_v2.py wykonuje pracę już na poziomie modułu,
więc nawet jego import może uruchomić operacje na bazie!

3. GRANICA I H3
SOURCE wskazuje SHP granicy powiatu. Plik .shp zawiera geometrię, .dbf atrybuty,
.shx indeks rekordów, .prj układ współrzędnych, .cpg kodowanie tekstu.
read_boundary pobiera geometrię przez OGR i przelicza ją do EPSG:4326.
unary_union scala części granicy w jedną geometrię Polygon/MultiPolygon.
generate_grid wybiera komórki H3 przecinające granicę (contain='overlap').
Komórki nie są tu jeszcze przycięte: przycinanie następuje w agregacji.
H3 zwraca pary latitude, longitude, a GeoJSON potrzebuje longitude, latitude.
Dlatego w kodzie następuje zamiana kolejności współrzędnych.
R7, R8, R9 oznaczają kolejne poziomy szczegółowości, nie numery układów CRS.
Wyższa rozdzielczość to mniejsze komórki, więcej danych i większy koszt obliczeń.

4. TRZY UKŁADY WSPÓŁRZĘDNYCH
EPSG:4326: długość i szerokość geograficzna w stopniach, potrzebne H3/GeoJSON.
EPSG:3857: zapis geometrii i wyświetlanie na typowej mapie internetowej.
EPSG:2180: pomiary powierzchni i długości w analizie powiatu.
3857 ma jednostkę metr, ale zniekształca odległości i powierzchnie.
ST_Transform rzeczywiście przelicza współrzędne; samo nadanie SRID tego nie robi.

5. POSTGRESQL I POSTGIS
PostgreSQL przechowuje tabele; PostGIS dodaje geometrię i operacje przestrzenne.
Schemat to przestrzeń nazw, np. grid.h3_r7 oznacza tabelę h3_r7 w schemacie grid.
load.py uruchamia zewnętrzne ogr2ogr przez subprocess.run i importuje dane.
check=True powoduje wyjątek, gdy ogr2ogr zakończy się kodem błędu.
-overwrite zastępuje tabelę docelową: nie jest to operacja tylko do odczytu.
Klucz główny h3_id identyfikuje komórkę. Indeks GiST przyspiesza wyszukiwanie
przestrzenne, a ANALYZE dostarcza statystyki planerowi zapytań.

6. IMPORT I AGREGACJA BDOT
bdot_download.py pobiera ZIP i sprawdza jego zawartość przed wypakowaniem.
bdot_import.py rozpoznaje poligony, linie i punkty; tworzy tabele schematu bdot.
bdot._import_manifest jest spisem zaimportowanych warstw i ich typów.
bdot_aggregate.py tworzy grid.agg_h3_r7/r8/r9:
  poligony -> sumy powierzchni przecięć w m2;
  linie -> sumy długości przecięć w metrach;
  punkty -> liczności fragmentów geometrii w przecięciach.
ST_Intersects sprawdza wspólną część. ST_Intersection zwraca tę część.
Operator && sprawdza prostokąty ograniczające, zawężając kandydatów przed
dokładnym testem. Nie zastępuje ST_Intersects.
Punkt na wspólnej granicy komórek może należeć do obu przecięć; kod nie
rozstrzyga wyłącznego przypisania takich punktów do jednej komórki.

7. IOP V1
iop_weights.json opisuje 64 klasy, kierunek wpływu IVRF i priorytet.
read_config kontroluje wartości; liczba klas nie oznacza liczby aktywnych wag.
x_j = wartość cechy / maksimum tej cechy w rozpatrywanej siatce.
w_j = priorytet_j * n / suma_priorytetów; n oznacza liczbę aktywnych kryteriów.
iop_raw = suma(x_j * IVRF_j * w_j) / n.
Końcowe iop w v1 rozciąga minimum i maksimum wyników do [-1, 1].
Jest to skala względna. Taki sam kolor w różnych siatkach nie musi oznaczać
identycznych warunków terenowych. Nakładające się klasy mogą dublować wpływ.
--dry-run kontroluje dane bez zapisu; --apply zapisuje wyniki.
Zmienna PSIP_IOP_CONFIRM jest potwierdzeniem zamiaru, nie samodzielnym dowodem,
że fizyczne połączenie prowadzi do środowiska testowego.

8. IOP V2 — NAJWAŻNIEJSZA RÓŻNICA
iop_v2.py kontroluje nazwę kontenera, wolumen, port 5444 i TERYT 1412.
Kontrole wykorzystują assert, które Python może wyłączyć przez opcję -O.
Nie należy przedstawiać ich jako nieusuwalnej bariery bezpieczeństwa.
groups ustala kolejność kategorii i współczynniki scenariuszowe.
ST_UnaryUnion łączy nakładające się obiekty w obrębie grupy.
ST_Difference odejmuje powierzchnię już zaliczoną do wcześniejszych grup.
used pamięta powierzchnię zajętą przez wcześniej przetworzone kategorie.
fraction = wyłączna powierzchnia kategorii / powierzchnia komórki.
score jest sumą fraction * współczynnik. Jeden fragment powierzchni wnosi
wkład tylko raz. Zabudowa obszarowa nie dolicza ponownie obrysów budynków.
unknown_fraction oznacza pozostałą część bez przypisanej kategorii.
Drogi mają osobną gęstość road_km_km2; nie podnoszą wyniku pozadrogowego.
barrier_present sygnalizuje potencjalne bariery, a nie dowód całkowitego braku
przejścia. Nie analizujemy pełnej sieci przejazdów, wysokości czy szerokości.
Współczynniki nie są prawdopodobieństwami ani pomiarem możliwości pojazdu.
V2 nie rozciąga ponownie wyników min-max. Zapisuje osobne tabele iop_v2_r*.
fingerprints sprawdza niezmienność wybranych wartości v1, nie każdego bajtu bazy.
Kontrola zasięgu używa różnicy symetrycznej geometrii powiatu i sumy komórek.

9. ZAPYTANIA SQL I TRANSAKCJE
cursor.execute wysyła zapytanie do bazy; fetchone pobiera jeden rekord,
fetchall pozostałe rekordy wyniku. Nie zwracają samej geometrii automatycznie.
%s służy do parametrów wartości; sql.Identifier do nazw tabel i kolumn.
COALESCE zastępuje NULL, NULLIF pozwala uniknąć dzielenia przez zero.
WITH definiuje nazwane etapy jednego zapytania (CTE), nie trwałe tabele.
GROUP BY grupuje rekordy, JOIN łączy je według warunku.
COMMIT utrwala transakcję; ROLLBACK ją cofa. autocommit=True oznacza inny tryb:
każda instrukcja jest zatwierdzana osobno, więc nie wycofa całego importu naraz.

10. MAPA TKINTER
main w mapa_h3_tk.py tworzy Tk, LoginView i uruchamia mainloop.
GISApp dziedziczy po H3App: korzysta z istniejącej mapy i rozszerza narzędzia.
self oznacza konkretną instancję aplikacji, super() wywołuje klasę bazową.
Canvas wyświetla mapę. Pillow rysuje obraz, ImageTk przekazuje go do Tkintera.
Zmiana skali i środka przelicza współrzędne mapy na pozycje pikseli.
Obsługa zdarzeń: bind łączy np. kliknięcie lub ruch myszy z funkcją.
command= przekazuje funkcję przyciskowi; command=f() wykonałoby ją od razu.
root.after planuje callback bez zatrzymywania pętli GUI.
Ciężkie zadania wykonują wątki robocze. Kolejka przenosi wyniki do wątku GUI.
Wątek roboczy nie powinien bezpośrednio modyfikować widżetów Tkinter.
Cache przechowuje już przygotowane obrazy, a odroczenie renderowania ogranicza
powtarzanie obliczeń przy szybkim przybliżaniu i przesuwaniu.
W aktualnej lokalnej wersji kafle podkładu są odczytywane z pamięci dyskowej;
pobieranie nowych kafli i wyszukiwanie adresów w internecie są zablokowane.

11. NARZĘDZIA GIS
gis_tools.py: odczyt SHP, transformacje, trafienie kursora w obiekt, rysowanie,
zapis punktów, interpolacja kolorów i obliczenia scenariusza wag.
gis_app.py: okna importu, stylu, warstw, pomiaru, punktów, analizy i eksportu.
Kolejność warstw określa, który obraz przykrywa poprzedni.
Suwaki tworzą scenariusz użytkownika; nie przeliczają automatycznie zapisanej
metody powierzchniowej IOP v2. Należy odróżniać te dwa wyniki na prezentacji.
Logowanie psip/psip to demonstracyjna bramka GUI, nie rozbudowany system kont.
Eksport PDF/PNG tworzy plik z widoku, a nie nową tabelę PostGIS.
Moduły local_agent/agent_ui to dodatkowy asystent narzędziowy mapy.
Nie są osobną aplikacją Moj_LLM rozwijaną w innym folderze.

12. DOCKER I GITHUB
Dockerfile określa obraz: bazę, biblioteki i pliki potrzebne procesowi.
Compose łączy usługi, porty, zmienne i wolumeny. Wolumen przechowuje dane bazy
niezależnie od życia kontenera. Port hosta i port wewnątrz kontenera to różne rzeczy.
start_services.yml uruchamia się po pushu na env-test, env-qa i main.
Self-hosted runner wykonuje zadania na skonfigurowanej maszynie, nie magicznie
w samej stronie GitHuba. Sekrety pochodzą ze środowiska przypisanego do gałęzi.
Workflow uruchamia PostGIS, ładuje H3 tylko jeśli nie ma żadnej z trzech siatek,
a następnie sprawdza ich liczby. Nie uruchamia automatycznie całego modelu IOP v2.
Commit zapisuje wersję lokalnie, push wysyła ją do zdalnego repozytorium.

13. PYTANIA NA OBRONĘ
Dlaczego H3? -> Porównywanie cech w regularnych komórkach na kilku poziomach.
Dlaczego trzy rozdzielczości? -> Porównanie szczegółowości, wyników i kosztu obliczeń.
Dlaczego 64 klasy nie oznaczają 64 niezerowych wag? -> Nie każda klasa opisuje
niezależną fizyczną przeszkodę; część ma inną rolę lub dubluje pokrycie terenu.
Dlaczego 2180 do pomiarów? -> Żeby nie mierzyć powierzchni w stopniach lub
zniekształconej skali Web Mercatora.
Czy zielony oznacza gwarantowany przejazd? -> Nie; to wynik modelu przesiewowego.
Czy kod był zmieniany podczas dodawania komentarzy? -> Dodano komentarze;
porównanie AST sprawdza niezmienność instrukcji Python, nie poprawność modelu.
Czy wszystkie pliki są na GitHubie? -> Nie: sprawdź git status. Lokalny katalog
może zawierać nowsze, nieśledzone pliki Tkinter. Otwarcie w PyCharmie ich nie publikuje.
"""
