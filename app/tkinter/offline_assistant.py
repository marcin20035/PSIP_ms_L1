"""Deterministic offline commands and Python examples; explicitly not an LLM."""
import ast
import json
import re
import unicodedata

NAME='Wbudowany offline • proste polecenia (bez LLM)'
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

# [NAUKA] Funkcja normalize grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: text.
# Ważne wywołania w tym bloku: ''.join, unicodedata.normalize, text.lower().replace, unicodedata.combining, text.lower.
def normalize(text):
    return ''.join(c for c in unicodedata.normalize('NFKD',text.lower().replace('ł','l')) if not unicodedata.combining(c)).strip().rstrip('.!?')

EXAMPLES={
 'funkcja suma':('Funkcja zwraca sumę dwóch argumentów.','def suma(a, b):\n    return a + b\n\nprint(suma(2, 3))'),
 'sortowanie':('sorted tworzy nową, posortowaną listę.','liczby = [5, 1, 8, 2]\nposortowane = sorted(liczby)\nprint(posortowane)'),
 'csv':('Odczyt lokalnego CSV z nagłówkiem i separatorem przecinkowym. Zmień nazwę pliku na swoją.','import csv\n\nwith open("dane.csv", encoding="utf-8-sig", newline="") as plik:\n    for wiersz in csv.DictReader(plik):\n        print(wiersz)'),
 'json':('Odczyt lokalnego pliku JSON. Zmień nazwę na swoją.','import json\n\nwith open("dane.json", encoding="utf-8") as plik:\n    dane = json.load(plik)\nprint(dane)'),
 'tkinter':('Minimalne okno z przyciskiem.','import tkinter as tk\n\nroot = tk.Tk()\nroot.title("Moja aplikacja")\ntk.Button(root, text="Witaj", command=lambda: print("Witaj!")).pack(padx=30, pady=30)\nroot.mainloop()'),
}

# [NAUKA] Funkcja reply grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: prompt, dispatch, cancel.
# Ważne wywołania w tym bloku: cancel.is_set, normalize, text.startswith, re.fullmatch, len.
def reply(prompt,dispatch,cancel):
    if cancel.is_set():return 'Anulowano.'
    if len(prompt)>12000:return 'Polecenie jest za długie (limit 12 000 znaków).'
    text=normalize(prompt)
    if text in ('pomoc','help','co umiesz','czesc','hej','witaj'):return HELP
    if text.startswith('sprawdz python:'):
        code=prompt.split(':',1)[1].strip()
        if code.startswith('```'):
            lines=code.splitlines();code='\n'.join(lines[1:-1]) if lines[-1].strip()=='```' else code
        if not code:return 'Wklej kod po „sprawdź python:”.'
        try:ast.parse(code)
        except (SyntaxError,ValueError) as exc:
            return f'Błąd składni, wiersz {getattr(exc,"lineno", "?")}: {getattr(exc,"msg", str(exc))}.\nKod nie został wykonany.'
        return 'Składnia Python jest poprawna. To nie potwierdza poprawności działania ani dostępności bibliotek. Kod nie został wykonany.'
    code_match=re.fullmatch(r'(?:napisz |pokaz |daj )?(?:kod )?(?:w pythonie|python) (.+)',text)
    if code_match:
        subject=code_match[1]
        loop=re.fullmatch(r'petl[ae] od (-?\d{1,6}) do (-?\d{1,6})',subject)
        if loop:
            start,end=map(int,loop.groups());step=1 if end>=start else -1
            code=f'for liczba in range({start}, {end+step}, {step}):\n    print(liczba)'
            return 'Pętla obejmuje obie podane granice. Kod do skopiowania (nie uruchamiam go):\n\n'+code
        if subject in EXAMPLES:
            description,code=EXAMPLES[subject]
            return description+'\nKod do skopiowania (nie uruchamiam go):\n\n'+code
        return 'Nie mam takiego szablonu Python. Wpisz „pomoc”, aby zobaczyć dostępne przykłady.'
    action=None;args={}
    level=re.fullmatch(r'(?:pokaz|ustaw|wlacz|siatka|zmien siatke na) (?:siatke )?(r[789])',text)
    visibility=re.fullmatch(r'(pokaz|ukryj) (h3|bdot)',text)
    metric=re.fullmatch(r'(?:metryka|ustaw metryke) ([a-z0-9_]+)',text)
    if level:action='set_level';args={'level':level[1].upper()}
    elif text in ('dopasuj mape','pokaz caly powiat','zoom do powiatu'):action='fit_map'
    elif text in ('pokaz warstwy','lista warstw','stan mapy'):action='context'
    elif visibility:action='set_visibility';args={'layer':visibility[2],'visible':visibility[1]=='pokaz'}
    elif text in ('jasny motyw','ciemny motyw','ustaw jasny motyw','ustaw ciemny motyw'):
        action='set_theme';args={'theme':'light' if 'jasny' in text else 'dark'}
    elif metric:action='set_metric';args={'metric':metric[1]}
    elif text.startswith('otworz '):
        dialogs={'wagi':'weights','styl':'style','atrybuty':'attributes','warstwy':'layers','pomiar':'measure','punkty':'points','pdf':'pdf','shp':'import'}
        key=text[7:]
        if key in dialogs:action='open_dialog';args={'dialog':dialogs[key]}
    if action:
        if cancel.is_set():return 'Anulowano.'
        try:result=dispatch(action,args)
        except Exception as exc:return 'Nie udało się wykonać polecenia: '+str(exc)
        if isinstance(result,dict) and result.get('error'):return 'Nie udało się wykonać polecenia: '+str(result['error'])
        if action=='context':return 'Aktualny stan mapy:\n'+json.dumps(result,ensure_ascii=False,indent=2,default=str)
        return result.get('status','Wykonano.') if isinstance(result,dict) else str(result)
    return 'Nie rozpoznaję tego polecenia. Niczego nie zmieniłem. Wpisz „pomoc”, aby zobaczyć obsługiwane komendy. Do swobodnych zadań potrzebny jest lokalny model LLM.'

# [NAUKA] Funkcja chat grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: model, history, dispatch, cancel, emit.
# Ważne wywołania w tym bloku: next, reply, cancel.is_set, emit, reversed.
def chat(model,history,dispatch,cancel,emit):
    prompt=next((m['content'] for m in reversed(history) if m.get('role')=='user'),'pomoc')
    answer=reply(prompt,dispatch,cancel)
    if cancel.is_set():return []
    emit(answer)
    return [{'role':'assistant','content':answer}]
