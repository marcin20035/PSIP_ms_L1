"""Download the official BDOT10k GeoPackage county archive from GUGiK.

County Miński (TERYT 1412). URL pattern comes from the published source
of QGIS plugin marylaGIS/bdot10k, task_dwnl_bdot.py (2026).
"""
# Wiersz 1 bloku — Tekst dokumentacji.
# Wiersz 2 bloku — Dalsza część wyrażenia lub tekstu w moduł.
# Wiersz 3 bloku — Dalsza część wyrażenia lub tekstu w moduł.
# Wiersz 4 bloku — Dalsza część wyrażenia lub tekstu w moduł.
import argparse
# Udostępnia argparse.
import shutil
# Udostępnia shutil.
import sys
# Udostępnia sys.
import zipfile
# Udostępnia zipfile.
from pathlib import Path
# Udostępnia Path z modułu pathlib.
from urllib.parse import urlparse
# Udostępnia urlparse z modułu urllib.parse.
from urllib.request import Request, urlopen
# Udostępnia Request, urlopen z modułu urllib.request.

COUNTY_TERYT = '1412'
# Ustawia COUNTY_TERYT na podany tekst.
BDOT_URL = (
# Ustawia BDOT_URL na podany tekst.
    'https://opendata.geoportal.gov.pl/bdot10k/schemat2021/'
    'GPKG/14/1412_GPKG.zip'
    # Wiersz 1 bloku — Kolejna część danych lub definicji używanej w moduł.
    # Wiersz 2 bloku — Dalsza część wyrażenia lub tekstu w moduł.
)
# Domyka nawias wcześniejszego wyrażenia lub wywołania.
UA = 'Mozilla/5.0 (compatible; PSIP-education/1.0)'
# Ustawia UA na podany tekst.


# [NAUKA] Sprawdza ścieżki i rozmiary elementów ZIP przed wypakowaniem; zapobiega zapisowi poza katalogiem docelowym.
# Wejście: path, target.
# Ważne wywołania w tym bloku: target.resolve, zipfile.ZipFile, archive.infolist, archive.extractall, (target / member.filename).resolve.
def safely_extract_zip(path, target):
# Sprawdza ścieżki i rozmiary elementów ZIP przed wypakowaniem; zapobiega zapisowi poza katalogiem docelowym.
    target = target.resolve()
    # Zapisuje wynik w target. Wywołuje target.resolve z podanymi argumentami.
    with zipfile.ZipFile(path) as archive:
    # Otwiera kontekst i zapewnia jego zakończenie także przy błędzie.
        for member in archive.infolist():
        # Pobiera kolejno elementy z archive.infolist() i podstawia pod member.
            item_path = (target / member.filename).resolve()
            # Zapisuje wynik w item_path. Wywołuje (target / member.filename).resolve z podanymi argumentami.
            if not item_path.is_relative_to(target):
            # Wchodzi do bloku, jeśli item_path.is_relative_to(target) jest fałszywe lub puste.
                raise ValueError('Niebezpieczna sciezka w ZIP: ' + member.filename)
                # Zgłasza wyjątek i przerywa normalny przebieg.
            if member.file_size > 2_000_000_000:
            # Wykonuje blok, gdy member.file_size > 2000000000.
                raise ValueError('Archiwum zawiera zbyt duzy pojedynczy plik.')
                # Zgłasza wyjątek i przerywa normalny przebieg.
        archive.extractall(target)
        # Wywołuje archive.extractall z podanymi argumentami.


# [NAUKA] Pobiera ZIP z dozwolonego hosta GUGiK do pliku tymczasowego, sprawdza format i dopiero potem nadaje nazwę docelową.
# Wejście: url, filepath.
# Ważne wywołania w tym bloku: (urlparse(url).hostname or '').lower, print, Request, filepath.with_suffix, ValueError.
def download(url, filepath):
# Pobiera ZIP z dozwolonego hosta GUGiK do pliku tymczasowego, sprawdza format i dopiero potem nadaje nazwę docelową.
    # This script downloads only from the official GUGiK open data host.
    hostname = (urlparse(url).hostname or '').lower()
    # Zapisuje wynik w hostname. Zamienia litery na małe.
    if hostname != 'opendata.geoportal.gov.pl':
    # Wykonuje blok, gdy hostname != 'opendata.geoportal.gov.pl'.
        raise ValueError('Dopuszczalna tylko domena opendata.geoportal.gov.pl')
        # Zgłasza wyjątek i przerywa normalny przebieg.
    print('Pobieram oficjalny BDOT10k GPKG dla powiatu mińskiego (1412):', url, flush=True)
    # Wyświetla komunikat lub wynik.
    req = Request(url, headers={'User-Agent': UA})
    # Zapisuje wynik w req. Wywołuje Request z podanymi argumentami.
    partial = filepath.with_suffix(filepath.suffix + '.part')
    # Zapisuje wynik w partial. Wywołuje filepath.with_suffix z podanymi argumentami.
    try:
    # Rozpoczyna operacje, których błędy przechwyci except.
        with urlopen(req, timeout=180) as response, partial.open('wb') as out:
        # Otwiera kontekst i zapewnia jego zakończenie także przy błędzie.
            shutil.copyfileobj(response, out, length=1024 * 1024)
            # Wywołuje shutil.copyfileobj z podanymi argumentami.
        if not zipfile.is_zipfile(partial):
        # Wchodzi do bloku, jeśli zipfile.is_zipfile(partial) jest fałszywe lub puste.
            raise ValueError('Serwer nie zwrocil poprawnego ZIP (np. blad HTTP).')
            # Zgłasza wyjątek i przerywa normalny przebieg.
        partial.replace(filepath)
        # Wywołuje partial.replace z podanymi argumentami.
    finally:
    # Blok wykonywany również po wystąpieniu wyjątku.
        partial.unlink(missing_ok=True)
        # Wywołuje partial.unlink z podanymi argumentami.
    print('Pobrano:', filepath, 'bajtow:', filepath.stat().st_size, flush=True)
    # Wyświetla komunikat lub wynik.


# [NAUKA] Obsługuje argumenty uruchomienia, pobranie lub użycie istniejącego ZIP i wyszukanie wypakowanych GPKG.
# Ważne wywołania w tym bloku: argparse.ArgumentParser, parser.add_argument, parser.parse_args, Path, output.mkdir.
def main():
# Obsługuje argumenty uruchomienia, pobranie lub użycie istniejącego ZIP i wyszukanie wypakowanych GPKG.
    parser = argparse.ArgumentParser()
    # Zapisuje wynik w parser. Wywołuje argparse.ArgumentParser z podanymi argumentami.
    parser.add_argument('--out', default='/data/bdot10k', help='Katalog wyjsciowy')
    # Wywołuje parser.add_argument z podanymi argumentami.
    parser.add_argument('--zip', dest='existing_zip', help='Gotowy pobrany ZIP')
    # Wywołuje parser.add_argument z podanymi argumentami.
    args = parser.parse_args()
    # Zapisuje wynik w args. Wywołuje parser.parse_args z podanymi argumentami.
    output = Path(args.out)
    # Zapisuje wynik w output. Wywołuje Path z podanymi argumentami.
    output.mkdir(parents=True, exist_ok=True)
    # Tworzy katalog.
    zip_path = Path(args.existing_zip) if args.existing_zip else output / '1412_GPKG.zip'
    # Zapisuje wynik w zip_path. Wybiera pierwszą wartość, gdy zachodzi args.existing_zip, w przeciwnym razie drugą.
    if not zip_path.is_file():
    # Wchodzi do bloku, jeśli zip_path.is_file() jest fałszywe lub puste.
        download(BDOT_URL, zip_path)
        # Wywołuje download z podanymi argumentami.
    elif not zipfile.is_zipfile(zip_path):
    # Wchodzi do bloku, jeśli zipfile.is_zipfile(zip_path) jest fałszywe lub puste.
        raise ValueError('Istniejacy plik nie jest poprawnym ZIP: ' + str(zip_path))
        # Zgłasza wyjątek i przerywa normalny przebieg.
    dest = output / 'extracted'
    # Zapisuje wynik w dest. Oblicza output / 'extracted'.
    dest.mkdir(parents=True, exist_ok=True)
    # Tworzy katalog.
    safely_extract_zip(zip_path, dest)
    # Wywołuje safely_extract_zip z podanymi argumentami.
    gpkg_files = sorted(dest.rglob('*.gpkg'))
    # Zapisuje wynik w gpkg_files. Tworzy nową uporządkowaną listę.
    if not gpkg_files:
    # Wchodzi do bloku, jeśli gpkg_files jest fałszywe lub puste.
        raise RuntimeError('W archiwum brakuje plikow GPKG. Sprawdz pobrana paczke.')
        # Zgłasza wyjątek i przerywa normalny przebieg.
    print('WYPakowano GeoPackage:')
    # Wyświetla komunikat lub wynik.
    for path in gpkg_files:
    # Pobiera kolejno elementy z gpkg_files i podstawia pod path.
        print('-', path, flush=True)
        # Wyświetla komunikat lub wynik.
    print('Przygotowano dane BDOT10K do importu.', flush=True)
    # Wyświetla komunikat lub wynik.


# [NAUKA] Kod uruchomi się tutaj tylko przy bezpośrednim wykonaniu pliku, nie przy jego zwykłym imporcie.
if __name__ == '__main__':
# Wykonuje blok, gdy __name__ == '__main__'.
    try:
    # Rozpoczyna operacje, których błędy przechwyci except.
        main()
        # Rozpoczyna tworzenie okna aplikacji.
    except Exception as exc:
    # Obsługuje wyjątek Exception.
        print('BLAD POBIERANIA:', exc, file=sys.stderr)
        # Wyświetla komunikat lub wynik.
        raise SystemExit(1)
        # Zgłasza wyjątek i przerywa normalny przebieg.
