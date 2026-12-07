# PSIP Tkinter v6 — narzędzia GIS zgodne z wytycznymi

## Start

Uruchom `URUCHOM_MAPE_H3.bat` w `C:\Users\hello\PSIP_ms_L1`.
Login **psip**, hasło **psip**. Zamknij wcześniejszą wersję aplikacji przed startem.
Skrypt zainstaluje brakujące biblioteki z requirements_tkinter.txt.
Potrzebny jest działający PostGIS z tabelami IOP v2. Domyślnie test na porcie 5444.
Aplikacja odczytuje bazę. Analizy, style i pliki użytkownika są lokalne.

## Gdzie znajduje się każda funkcja

| Wytyczna | Przycisk / obsługa |
|---|---|
| Interaktywna mapa | Przeciąganie, kółko myszy, zwykła mapa lub ortofotomapa |
| Interaktywna analiza, edytowalne wagi | **Analiza / wagi** — okno z 64 suwakami; przeliczanie po 300 ms przerwy |
| Logowanie i wylogowanie | Ekran logowania; **Wyloguj** — okno potwierdzenia i powrót do logowania |
| Zakres wartości i kolory stylu | **Styl** — warstwa, pole, minimum, środek, maksimum i trzy wybierane kolory |
| Wyszukiwanie atrybutów | **Szukaj atrybutów** — warstwa, pole i tekst; pierwszych 500 wyników oraz liczba wszystkich trafień |
| Hierarchia warstw | **Warstwy / legenda** — kolejność ↑/↓, widoczność; również klasy BDOT wewnątrz grupy |
| Współrzędne kursora | Pasek nad narzędziami, wybór EPSG:4326 lub EPSG:3857 |
| Wczytywanie SHP | **Wczytaj SHP → Przeglądaj pliki i foldery** |
| Pomiar między dwoma punktami | **Pomiar → Wskaż dwa punkty** — wynik geodezyjny w metrach |
| Warstwa punktowa i zapis SHP | **Punkty → SHP** — nowa warstwa, klikanie punktów, cofnięcie ostatniego, zapis |
| Legenda pod warstwą | **Warstwy / legenda** — rozwiń daną warstwę, aby zobaczyć opis i próbkę koloru |
| Zoom do obiektu | **Zoom do obiektu** — wyszukaj, zaznacz i przybliż |
| Jasny/ciemny tryb | **Jasny / ciemny** — okno wyboru |
| Eksport PDF | **Mapa PDF** — aktualny widok, warstwy i dodatkowa strona legend |
| Aktualna skala | Pasek nad narzędziami: przybliżona skala 1:n, z korektą szerokości geograficznej |

Nowe przyciski otwierają okienka. Podczas wskazywania punktów okno tymczasowo
chowa się, aby mapa przyjmowała kliknięcia. Przy pomiarze wraca po drugim punkcie;
przy dodawaniu punktów wraca po **Esc**. Zapis plików korzysta z systemowego okna.

## Zachowane funkcje

- Podkład OpenStreetMap i ortofotomapa GUGiK / Geoportal, osobne cache.
- IOP v2, siatki R7/R8/R9 i oryginalne obiekty BDOT10K.
- Tryb Prosty i Profesjonalny, wybór test / qa / main — połączenia tylko do odczytu.
- Porównanie dwóch komórek, szczegóły komórki, Shift+klik dla obiektów BDOT.
- Wyszukiwarka miejscowości i adresów, zapamiętywanie widoku, pomoc.
- Pełna tabela, CSV i eksport PNG.
- Dotychczasowy pełny raport analityczny: **Mapa PDF → Pełny raport analityczny (dotychczasowy)**.

## Analiza wag — interpretacja

Analiza użytkownika jest osobnym scenariuszem. Nie nadpisuje obliczonego IOP v2.
W oknie znajduje się po jednym suwaku [-1,+1] dla każdej z 64 klas BDOT10K.
Startowe współczynniki pochodzą z konfiguracji v1 (w tym zera), a nie z modelu
rozłącznych powierzchni v2. To narzędzie eksperymentalne do porównywania wpływu
kryteriów. Klasy powierzchniowe mogą się pokrywać; wynik nie jest zwalidowaną
oceną przejazdu. Włączenie wszystkich klas nie jest zaleceniem metodycznym.

Dla wybranej siatki każda cecha x jest dzielona przez swoje maksimum w całym
powiecie, a wynik to suma(waga × x/max) / suma bezwzględnych wag.
Wszystkie wagi zerowe dają wynik 0. Wynik pozostaje w [-1,+1], bez ponownego
rozciągania do lokalnego minimum/maksimum. Zmiana siatki wraca do IOP v2;
scenariusz dla nowej siatki przelicza się w oknie analizy.

Wagi i style są ustawieniami bieżącej sesji. Po wylogowaniu wracają ustawienia
początkowe. Punkty trzeba zapisać do SHP przed wylogowaniem.

## SHP i pomiary

SHP jest wczytywany wraz z DBF, SHX i PRJ. Układ jest odczytywany z PRJ,
a geometrie przeliczane do EPSG:3857. Bez PRJ użytkownik musi podać znany
układ źródłowy; program nie zgaduje CRS. Kodowanie pochodzi z CPG, a jeśli
CPG nie ma — z wyboru w oknie importu. Obsługiwane są punkty, linie i poligony.

Warstwa punktowa zapisuje pliki .shp, .shx, .dbf, .prj, .cpg w EPSG:4326,
z polami id i name oraz kodowaniem UTF-8. Przy istniejących plikach program
pyta o zastąpienie całego zestawu. Program ostrzega przy zamykaniu lub
wylogowaniu z niezapisanymi punktami.

Pomiar jest geodezyjny na elipsoidzie WGS84. Nie używa długości płaskiej
w EPSG:3857, która jest zawyżona na szerokości geograficznej Polski.
Skala ekranowa i linijka eksportu są przybliżone; zależą od szerokości
geograficznej i ustawień monitora.

## Płynność

Przeciąganie przesuwa gotowy obraz. Podgląd zoomu działa w osobnym wątku,
a punkt pod kursorem pozostaje na miejscu także w trakcie animacji.
Gotowe obrazy warstw są przechowywane w pamięci i ponownie używane przy
pobieraniu kolejnych kafelków. Pełne rysowanie i pobieranie BDOT odbywa się
po zakończeniu ruchu. Przetwarzanie SHP, wyszukiwanie atrybutów, analiza wag
oraz eksport działają w tle. Zachowano ograniczenie pobierania kafelków
i anulowanie nieaktualnych zadań.

Test R9, 12460 komórek, 1600×900: render wektorowy z cache ok. 7,71 ms,
bez cache ok. 58,63 ms. Pomiar nie obejmuje internetu ani całej prezentacji
w Tk i nie jest obietnicą FPS. Nowe kafelki nadal zależą od dostawcy i łącza.

## Kontrole

`py -m unittest discover -s tests`

13 testów: logowanie, zgodność stylu QGIS, kolory, jednostki, cache,
anulowanie zadań, zachowanie punktu pod kursorem podczas animacji,
odległość geodezyjna, analiza wag, zapis/odczyt SHP z polskimi znakami,
wybieranie poligonów z otworami i interpolacja stylu.

Dodatkowo sprawdzono działanie okien, zmianę motywu, wylogowanie, tworzenie
punktów, wyszukiwanie, analizę na danych PostGIS, hierarchię i eksport PDF.
Test szybkich interakcji: 100 ruchów, 30 żądań zoomu, 100 powiadomień o
kafelkach i 4 przełączenia podkładu — bez błędów callbacków i starego obrazu
na końcu.

Login psip/psip jest lokalnym wspólnym kontem aplikacji, nie systemem
indywidualnych kont ani zabezpieczeniem serwera PostGIS.
Nowa wersja została zapisana lokalnie; nie wykonano jej commit/push.

## Styl własnych punktów

W oknie **Punkty → SHP** wybierz **Styl punktów: kolor / wielkość / symbol…**.
To samo narzędzie jest w oknie **Styl → Kolor, wielkość i symbol punktów…**.
Można wybrać całą warstwę lub wcześniej zaznaczony na mapie punkt.
Dostępne są kolor, rozmiar 4–48 px i symbole: koło, kwadrat, trójkąt, romb, krzyż.
Okno pokazuje podgląd. Zmiana całej warstwy obejmuje istniejące i nowe punkty.
Zmiana pojedynczego punktu pozostawia pozostałe punkty bez zmian.

Zapis własnych punktów do SHP zapisuje też pola ps_color, ps_size i ps_symbol.
Po ponownym wczytaniu do tej aplikacji wygląd jest odtwarzany. Inne programy GIS
mogą wymagać samodzielnego ustawienia symbolizacji na podstawie tych pól.
