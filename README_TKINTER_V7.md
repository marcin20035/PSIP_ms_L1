# PSIP v7 — lokalny czat i agent

## Aktualizacja: wbudowane polecenia bez Ollamy

Domyślnie czat wybiera „Wbudowany offline • proste polecenia (bez LLM)”.
Ten tryb działa od razu bez internetu, serwera i pobierania modeli. Jest interpreterem
poleceń z szablonami kodu, nie wytrenowanym modelem językowym. Nie rozumie dowolnych
zadań ani odwołań do poprzedniej wiadomości. Historia pozostaje widoczna w oknie.

Wpisz `pomoc`, `pokaż R9`, `jasny motyw`, `otwórz wagi`, `python pętla od 1 do 10`,
`python funkcja suma`, `python csv`, `python json`, `python sortowanie` lub `python tkinter`.
Polecenie `sprawdź python:` z kodem po dwukropku sprawdza składnię bez uruchamiania kodu.
Otwarcie czatu nie kontaktuje się nawet z Ollamą; jej wykrywanie następuje tylko
po kliknięciu „Odśwież modele”. Poniższe wymagania Ollamy dotyczą opcjonalnego trybu LLM.
Sprawdzone: 26 testów oraz działanie wbudowanego czatu i narzędzi mapy w interfejsie bez Ollamy.

Uruchom ponownie aplikację plikiem URUCHOM_MAPE_H3.bat. Login i hasło: psip / psip.
Przycisk **Asystent lokalny** otwiera czat. Ollama musi działać na 127.0.0.1:11434
i mieć już pobrany lokalny model obsługujący narzędzia. Kliknij Odśwież modele.
Open WebUI na porcie 4000 nie jest potrzebne. Program nie instaluje Ollamy ani nie pobiera modeli.

Wiadomości wysyła się przyciskiem lub Ctrl+Enter. Model pracuje w tle.
Odpowiedź pojawia się po wygenerowaniu, nie znak po znaku. Zatrzymaj blokuje kolejne
działania; trwające wywołanie Ollamy może kończyć się w tle (limit 120 sekund).
Rozmowa ma kontekst w ramach otwartego okna (ostatnie 30 wiadomości protokołu).
Nowa rozmowa czyści pamięć. Zamknięcie okna usuwa jego historię.
Zapisz rozmowę pozwala świadomie zapisać tekst na dysku. Nie ma automatycznego archiwum rozmów.

Przykłady: „Jakie warstwy są dostępne?”, „Pokaż R9”, „Dopasuj mapę do powiatu”,
„Ukryj H3”, „Zmień motyw na jasny”, „Ustaw moje punkty jako niebieskie kwadraty 20 px”.
Agent może zmieniać metrykę, widoczność warstw i styl całej edytowalnej warstwy punktowej.
Analiza wag, wyszukiwanie atrybutów, import, pomiar, dodawanie punktów i PDF są
otwierane jako dotychczasowe okna do ręcznej obsługi. Agent nie wykonuje jeszcze
samodzielnego przeliczania wag ani eksportu. Wywołania narzędzi są widoczne w czacie.
Nie ma dostępu do powłoki, dowolnego kodu, SQL ani automatycznego zapisu plików.
Zmiany dotyczą bieżącej sesji, a połączenia z bazą pozostają tylko do odczytu.

## Tryb lokalny

- Jedyny adres AI: http://127.0.0.1:11434; proxy i przekierowania HTTP zablokowane.
- Lista wyklucza modele oznaczone jako cloud lub posiadające pola remote_model/remote_host.
- Bazy mogą być wyłącznie na localhost / 127.0.0.1 / ::1.
- Mapa zwykła i ortofotomapa korzystają wyłącznie z wcześniej zapisanych kafli.
  Brak kafli oznacza pusty podkład w tym miejscu. Program nie pobiera brakujących.
- Internetowe wyszukiwanie adresów wyłączone; wyszukiwanie atrybutów pozostaje.
- Historia nie trafia do GitHub ani Open WebUI. Logi samej Ollamy i dostęp do systemu
  zależą od konfiguracji komputera; zmiana aplikacji nie zabezpiecza innych usług.
- Stare uruchomione okno aplikacji należy zamknąć, żeby obowiązywała nowa blokada.

## Sprawdzenie

`py -m unittest discover -s tests`

20 testów: istniejące GIS/renderowanie oraz blokady sieci, argumenty narzędzi,
obsługa wyników, anulowanie i wykluczanie modeli chmurowych.
Test interfejsu z atrapą modelu sprawdza wątek roboczy, działania mapy i historię.
Na tym komputerze podczas wdrażania Ollama nie odpowiadała na 11434,
więc rozmowy z rzeczywistym modelem nie zweryfikowano.

Zmiany są lokalne; nie wykonano commit/push ani zmian danych test/qa/main.
