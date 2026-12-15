"""Deterministic offline commands and Python examples; explicitly not an LLM."""
# Tekst dokumentacji.
import ast
# Udostępnia ast.
import json
# Udostępnia json.
import re
# Udostępnia re.
import unicodedata
# Udostępnia unicodedata.

NAME='Wbudowany offline • proste polecenia (bez LLM)'
# Ustawia NAME na podany tekst.
HELP='''Działam bez internetu, Ollamy i dodatkowego modelu. Jestem interpreterem poleceń, nie LLM.

Mapa — przykłady:
• pokaż R9 (także R7, R8)
• dopasuj mapę
• pokaż warstwy
• ukryj H3 / pokaż BDOT
• jasny motyw / ciemny motyw
• otwórz wagi / styl / atrybuty / warstwy / pomiar / punkty / PDF / SHP
• metryka iop_offroad

Python — gotowe przykłady do skopiowania:
• python pętla od 1 do 10
• python funkcja suma
• python sortowanie
• python csv
• python json
• python tkinter
• sprawdź python: [tutaj wklej kod]

Nie wykonuję wygenerowanego kodu. „Sprawdź python” sprawdza składnię, nie poprawność działania.
Nie obsługuję jeszcze dowolnych zadań programistycznych ani swobodnej rozmowy jak LLM.'''
# Wiersz 1 bloku — Ustawia HELP na podany tekst.
# Wiersz 2 bloku — Kolejna część danych lub definicji używanej w moduł.
# Wiersz 3 bloku — Dalsza część wyrażenia lub tekstu w moduł.
# Wiersz 4 bloku — Dalsza część wyrażenia lub tekstu w moduł.
# Wiersz 5 bloku — Dalsza część wyrażenia lub tekstu w moduł.
# Wiersz 6 bloku — Dalsza część wyrażenia lub tekstu w moduł.
# Wiersz 7 bloku — Dalsza część wyrażenia lub tekstu w moduł.
# Wiersz 8 bloku — Dalsza część wyrażenia lub tekstu w moduł.
# Wiersz 9 bloku — Dalsza część wyrażenia lub tekstu w moduł.
# Wiersz 10 bloku — Kolejna część danych lub definicji używanej w moduł.
# Wiersz 11 bloku — Dalsza część wyrażenia lub tekstu w moduł.
# Wiersz 12 bloku — Dalsza część wyrażenia lub tekstu w moduł.
# Wiersz 13 bloku — Dalsza część wyrażenia lub tekstu w moduł.
# Wiersz 14 bloku — Dalsza część wyrażenia lub tekstu w moduł.
# Wiersz 15 bloku — Dalsza część wyrażenia lub tekstu w moduł.
# Wiersz 16 bloku — Dalsza część wyrażenia lub tekstu w moduł.
# Wiersz 17 bloku — Kolejna część danych lub definicji używanej w moduł.
# Wiersz 18 bloku — Dalsza część wyrażenia lub tekstu w moduł.
# Wiersz 19 bloku — Dalsza część wyrażenia lub tekstu w moduł.

# [NAUKA] Funkcja normalize grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: text.
# Ważne wywołania w tym bloku: ''.join, unicodedata.normalize, text.lower().replace, unicodedata.combining, text.lower.
def normalize(text):
# Definiuje funkcję normalize. Ciało wykona się przy wywołaniu.
    return ''.join(c for c in unicodedata.normalize('NFKD',text.lower().replace('ł','l')) if not unicodedata.combining(c)).strip().rstrip('.!?')
    # Kończy funkcję i zwraca ''.join((c for c in unicodedata.normalize('NFKD', text.lower().replace('ł', 'l')) if not unicod. Wywołuje ''.join((c for c in unicodedata.normalize('NFKD', text.lower().replace('ł', 'l')) if not unicod z podanymi argumentami.

EXAMPLES={
# Tworzy słownik dla EXAMPLES.
 'funkcja suma':('Funkcja zwraca sumę dwóch argumentów.','def suma(a, b):\n    return a + b\n\nprint(suma(2, 3))'),
 # Kolejna część danych lub definicji używanej w moduł.
 'sortowanie':('sorted tworzy nową, posortowaną listę.','liczby = [5, 1, 8, 2]\nposortowane = sorted(liczby)\nprint(posortowane)'),
 # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. 'sortowanie':('sorted tworzy nową, posor.
 'csv':('Odczyt lokalnego CSV z nagłówkiem i separatorem przecinkowym. Zmień nazwę pliku na swoją.','import csv\n\nwith open("dane.csv", encoding="utf-8-sig", newline="") as plik:\n    for wiersz in csv.DictReader(plik):\n        print(wiersz)'),
 # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. 'csv':('Odczyt lokalnego CSV z nagłówkie.
 'json':('Odczyt lokalnego pliku JSON. Zmień nazwę na swoją.','import json\n\nwith open("dane.json", encoding="utf-8") as plik:\n    dane = json.load(plik)\nprint(dane)'),
 # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. 'json':('Odczyt lokalnego pliku JSON. Zm.
 'tkinter':('Minimalne okno z przyciskiem.','import tkinter as tk\n\nroot = tk.Tk()\nroot.title("Moja aplikacja")\ntk.Button(root, text="Witaj", command=lambda: print("Witaj!")).pack(padx=30, pady=30)\nroot.mainloop()'),
 # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. 'tkinter':('Minimalne okno z przyciskiem.
}
# Domyka słownik lub zbiór.

# [NAUKA] Funkcja reply grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: prompt, dispatch, cancel.
# Ważne wywołania w tym bloku: cancel.is_set, normalize, text.startswith, re.fullmatch, len.
def reply(prompt,dispatch,cancel):
# Definiuje funkcję reply. Ciało wykona się przy wywołaniu.
    if cancel.is_set():return 'Anulowano.'
    # Wykonuje blok, gdy cancel.is_set(). Kończy funkcję i zwraca 'Anulowano.'.
    if len(prompt)>12000:return 'Polecenie jest za długie (limit 12 000 znaków).'
    # Wykonuje blok, gdy len(prompt) > 12000. Kończy funkcję i zwraca 'Polecenie jest za długie (limit 12 000 znaków).'.
    text=normalize(prompt)
    # Zapisuje wynik w text. Wywołuje normalize z podanymi argumentami.
    if text in ('pomoc','help','co umiesz','czesc','hej','witaj'):return HELP
    # Wykonuje blok, gdy text in ('pomoc', 'help', 'co umiesz', 'czesc', 'hej', 'witaj'). Kończy funkcję i zwraca HELP.
    if text.startswith('sprawdz python:'):
    # Wykonuje blok, gdy text.startswith('sprawdz python:').
        code=prompt.split(':',1)[1].strip()
        # Zapisuje wynik w code. Usuwa wskazane znaki z obu końców tekstu, domyślnie białe znaki.
        if code.startswith('```'):
        # Wykonuje blok, gdy code.startswith('```').
            lines=code.splitlines();code='\n'.join(lines[1:-1]) if lines[-1].strip()=='```' else code
            # Zapisuje wynik w lines. Wywołuje code.splitlines z podanymi argumentami. Zapisuje wynik w code. Wybiera pierwszą wartość, gdy zachodzi lines[-1].strip() == '```', w przeciwnym razie drugą.
        if not code:return 'Wklej kod po „sprawdź python:”.'
        # Wchodzi do bloku, jeśli code jest fałszywe lub puste. Kończy funkcję i zwraca 'Wklej kod po „sprawdź python:”.'.
        try:ast.parse(code)
        # Rozpoczyna operacje, których błędy przechwyci except. Wywołuje ast.parse z podanymi argumentami.
        except (SyntaxError,ValueError) as exc:
        # Obsługuje wyjątek (SyntaxError, ValueError).
            return f'Błąd składni, wiersz {getattr(exc,"lineno", "?")}: {getattr(exc,"msg", str(exc))}.\nKod nie został wykonany.'
            # Kończy funkcję i zwraca f'Błąd składni, wiersz {getattr(exc, 'lineno', '?')}: {getattr(exc, 'msg', str(exc))}.\nKod nie. Wstawia aktualne wartości do tekstu w miejscach oznaczonych klamrami.
        return 'Składnia Python jest poprawna. To nie potwierdza poprawności działania ani dostępności bibliotek. Kod nie został wykonany.'
        # Kończy funkcję i zwraca 'Składnia Python jest poprawna. To nie potwierdza poprawności działania ani dostępności bibliot.
    code_match=re.fullmatch(r'(?:napisz |pokaz |daj )?(?:kod )?(?:w pythonie|python) (.+)',text)
    # Zapisuje wynik w code_match. Wywołuje re.fullmatch z podanymi argumentami.
    if code_match:
    # Wykonuje blok, gdy code_match.
        subject=code_match[1]
        # Zapisuje wynik w subject. Pobiera element lub fragment z code_match według indeksu lub klucza.
        loop=re.fullmatch(r'petl[ae] od (-?\d{1,6}) do (-?\d{1,6})',subject)
        # Zapisuje wynik w loop. Wywołuje re.fullmatch z podanymi argumentami.
        if loop:
        # Wykonuje blok, gdy loop.
            start,end=map(int,loop.groups());step=1 if end>=start else -1
            # Zapisuje wynik w (start, end). Wywołuje map z podanymi argumentami. Zapisuje wynik w step. Wybiera pierwszą wartość, gdy zachodzi end >= start, w przeciwnym razie drugą.
            code=f'for liczba in range({start}, {end+step}, {step}):\n    print(liczba)'
            # Zapisuje wynik w code. Wstawia aktualne wartości do tekstu w miejscach oznaczonych klamrami.
            return 'Pętla obejmuje obie podane granice. Kod do skopiowania (nie uruchamiam go):\n\n'+code
            # Kończy funkcję i zwraca 'Pętla obejmuje obie podane granice. Kod do skopiowania (nie uruchamiam go):\n\n' + code. Oblicza 'Pętla obejmuje obie podane granice. Kod do skopiowania (nie uruchamiam go):\n\n' + code.
        if subject in EXAMPLES:
        # Wykonuje blok, gdy subject in EXAMPLES.
            description,code=EXAMPLES[subject]
            # Zapisuje wynik w (description, code). Pobiera element lub fragment z EXAMPLES według indeksu lub klucza.
            return description+'\nKod do skopiowania (nie uruchamiam go):\n\n'+code
            # Kończy funkcję i zwraca description + '\nKod do skopiowania (nie uruchamiam go):\n\n' + code. Oblicza description + '\nKod do skopiowania (nie uruchamiam go):\n\n' + code.
        return 'Nie mam takiego szablonu Python. Wpisz „pomoc”, aby zobaczyć dostępne przykłady.'
        # Kończy funkcję i zwraca 'Nie mam takiego szablonu Python. Wpisz „pomoc”, aby zobaczyć dostępne przykłady.'.
    action=None;args={}
    # Ustawia action na brak wartości (None). Tworzy słownik dla args.
    level=re.fullmatch(r'(?:pokaz|ustaw|wlacz|siatka|zmien siatke na) (?:siatke )?(r[789])',text)
    # Zapisuje wynik w level. Wywołuje re.fullmatch z podanymi argumentami.
    visibility=re.fullmatch(r'(pokaz|ukryj) (h3|bdot)',text)
    # Zapisuje wynik w visibility. Wywołuje re.fullmatch z podanymi argumentami.
    metric=re.fullmatch(r'(?:metryka|ustaw metryke) ([a-z0-9_]+)',text)
    # Zapisuje wynik w metric. Wywołuje re.fullmatch z podanymi argumentami.
    if level:action='set_level';args={'level':level[1].upper()}
    # Wykonuje blok, gdy level. Ustawia action na podany tekst. Tworzy słownik dla args.
    elif text in ('dopasuj mape','pokaz caly powiat','zoom do powiatu'):action='fit_map'
    # Wykonuje blok, gdy text in ('dopasuj mape', 'pokaz caly powiat', 'zoom do powiatu'). Ustawia action na podany tekst.
    elif text in ('pokaz warstwy','lista warstw','stan mapy'):action='context'
    # Wykonuje blok, gdy text in ('pokaz warstwy', 'lista warstw', 'stan mapy'). Ustawia action na podany tekst.
    elif visibility:action='set_visibility';args={'layer':visibility[2],'visible':visibility[1]=='pokaz'}
    # Wykonuje blok, gdy visibility. Ustawia action na podany tekst. Tworzy słownik dla args.
    elif text in ('jasny motyw','ciemny motyw','ustaw jasny motyw','ustaw ciemny motyw'):
    # Wykonuje blok, gdy text in ('jasny motyw', 'ciemny motyw', 'ustaw jasny motyw', 'ustaw ciemny motyw').
        action='set_theme';args={'theme':'light' if 'jasny' in text else 'dark'}
        # Ustawia action na podany tekst. Tworzy słownik dla args.
    elif metric:action='set_metric';args={'metric':metric[1]}
    # Wykonuje blok, gdy metric. Ustawia action na podany tekst. Tworzy słownik dla args.
    elif text.startswith('otworz '):
    # Wykonuje blok, gdy text.startswith('otworz ').
        dialogs={'wagi':'weights','styl':'style','atrybuty':'attributes','warstwy':'layers','pomiar':'measure','punkty':'points','pdf':'pdf','shp':'import'}
        # Tworzy słownik dla dialogs.
        key=text[7:]
        # Zapisuje wynik w key. Pobiera element lub fragment z text według indeksu lub klucza.
        if key in dialogs:action='open_dialog';args={'dialog':dialogs[key]}
        # Wykonuje blok, gdy key in dialogs. Ustawia action na podany tekst. Tworzy słownik dla args.
    if action:
    # Wykonuje blok, gdy action.
        if cancel.is_set():return 'Anulowano.'
        # Wykonuje blok, gdy cancel.is_set(). Kończy funkcję i zwraca 'Anulowano.'.
        try:result=dispatch(action,args)
        # Rozpoczyna operacje, których błędy przechwyci except. Zapisuje wynik w result. Wywołuje dispatch z podanymi argumentami.
        except Exception as exc:return 'Nie udało się wykonać polecenia: '+str(exc)
        # Obsługuje wyjątek Exception. Kończy funkcję i zwraca 'Nie udało się wykonać polecenia: ' + str(exc). Oblicza 'Nie udało się wykonać polecenia: ' + str(exc).
        if isinstance(result,dict) and result.get('error'):return 'Nie udało się wykonać polecenia: '+str(result['error'])
        # Wykonuje blok, gdy isinstance(result, dict) and result.get('error'). Kończy funkcję i zwraca 'Nie udało się wykonać polecenia: ' + str(result['error']). Oblicza 'Nie udało się wykonać polecenia: ' + str(result['error']).
        if action=='context':return 'Aktualny stan mapy:\n'+json.dumps(result,ensure_ascii=False,indent=2,default=str)
        # Wykonuje blok, gdy action == 'context'. Kończy funkcję i zwraca 'Aktualny stan mapy:\n' + json.dumps(result, ensure_ascii=False, indent=2, default=str). Oblicza 'Aktualny stan mapy:\n' + json.dumps(result, ensure_ascii=False, indent=2, default=str).
        return result.get('status','Wykonano.') if isinstance(result,dict) else str(result)
        # Kończy funkcję i zwraca result.get('status', 'Wykonano.') if isinstance(result, dict) else str(result). Wybiera pierwszą wartość, gdy zachodzi isinstance(result, dict), w przeciwnym razie drugą.
    return 'Nie rozpoznaję tego polecenia. Niczego nie zmieniłem. Wpisz „pomoc”, aby zobaczyć obsługiwane komendy. Do swobodnych zadań potrzebny jest lokalny model LLM.'
    # Kończy funkcję i zwraca 'Nie rozpoznaję tego polecenia. Niczego nie zmieniłem. Wpisz „pomoc”, aby zobaczyć obsługiwane .

# [NAUKA] Funkcja chat grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: model, history, dispatch, cancel, emit.
# Ważne wywołania w tym bloku: next, reply, cancel.is_set, emit, reversed.
def chat(model,history,dispatch,cancel,emit):
# Definiuje funkcję chat. Ciało wykona się przy wywołaniu.
    prompt=next((m['content'] for m in reversed(history) if m.get('role')=='user'),'pomoc')
    # Zapisuje wynik w prompt. Wywołuje next z podanymi argumentami.
    answer=reply(prompt,dispatch,cancel)
    # Zapisuje wynik w answer. Wywołuje reply z podanymi argumentami.
    if cancel.is_set():return []
    # Wykonuje blok, gdy cancel.is_set(). Kończy funkcję i zwraca [].
    emit(answer)
    # Wywołuje emit z podanymi argumentami.
    return [{'role':'assistant','content':answer}]
    # Kończy funkcję i zwraca [{'role': 'assistant', 'content': answer}].
