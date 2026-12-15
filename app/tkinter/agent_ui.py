"""Non-blocking chat panel and explicit GIS tool dispatcher."""
# Tekst dokumentacji.
import json
# Udostępnia json.
import re
# Udostępnia re.
import threading
# Udostępnia threading.
from dataclasses import replace
# Udostępnia replace z modułu dataclasses.
import tkinter as tk
# Udostępnia tkinter jako tk.
from tkinter import ttk, filedialog
# Udostępnia ttk, filedialog z modułu tkinter.
from tkinter.scrolledtext import ScrolledText
# Udostępnia ScrolledText z modułu tkinter.scrolledtext.
from pathlib import Path
# Udostępnia Path z modułu pathlib.
from local_agent import chat, models, validate
# Udostępnia chat, models, validate z modułu local_agent.
from offline_assistant import NAME as OFFLINE_NAME, chat as offline_chat
# Udostępnia NAME jako OFFLINE_NAME, chat jako offline_chat z modułu offline_assistant.

# [NAUKA] Przekłada dozwolone polecenie agenta na konkretną funkcję mapy; nie wykonuje dowolnego kodu Python.
# Wejście: app, name, args.
# Ważne wywołania w tym bloku: validate, app.fit_map, bool, dict, app.level_var.set.
def dispatch(app,name,args):
# Przekłada dozwolone polecenie agenta na konkretną funkcję mapy; nie wykonuje dowolnego kodu Python.
    validate(name,args)
    # Wywołuje validate z podanymi argumentami.
    if name=='context':
    # Wykonuje blok, gdy name == 'context'.
        return {'level':app.active_level,'metric':app.active_metric,'loaded':bool(app.current_ds),
        # Kończy funkcję i zwraca {'level': app.active_level, 'metric': app.active_metric, 'loaded': bool(app.current_ds), 'metri.
                'metrics':dict(app.metric_labels),'layers':[{'id':k,'name':v.name,'points':len(v.features),'visible':v.visible}
                # Kolejna część danych lub definicji używanej w dispatch.
                for k,v in app.local_layers.items()], 'built_in_layers':['h3','bdot'],
                # Kolejna część danych lub definicji używanej w dispatch.
                'selected_point':app.local_selected,'offline':True}
                # Kolejna część danych lub definicji używanej w dispatch.
    if name=='fit_map':app.fit_map()
    # Wykonuje blok, gdy name == 'fit_map'. Wywołuje app.fit_map z podanymi argumentami.
    elif name=='set_level':
    # Wykonuje blok, gdy name == 'set_level'.
        if not app.connected:raise ValueError('Najpierw połącz lokalną bazę.')
        # Wchodzi do bloku, jeśli app.connected jest fałszywe lub puste. Zgłasza wyjątek i przerywa normalny przebieg.
        app.level_var.set(args['level']);app.change_dataset()
        # Ustawia wartość lub stan wskazanego obiektu. Wywołuje app.change_dataset z podanymi argumentami.
        return {'status':'Zlecono wczytanie siatki; ładowanie odbywa się w tle.'}
        # Kończy funkcję i zwraca {'status': 'Zlecono wczytanie siatki; ładowanie odbywa się w tle.'}.
    elif name=='set_metric':
    # Wykonuje blok, gdy name == 'set_metric'.
        labels=[k for k,v in app.metric_labels.items() if v==args['metric']]
        # Zapisuje wynik w labels. Przetwarza elementy w pętli zapisanej wewnątrz wyrażenia. Warunek if ogranicza wybór, jeśli występuje.
        if not labels:raise ValueError('Metryka niedostępna w aktualnym trybie.')
        # Wchodzi do bloku, jeśli labels jest fałszywe lub puste. Zgłasza wyjątek i przerywa normalny przebieg.
        app.metric_var.set(labels[0]);app.change_metric()
        # Ustawia wartość lub stan wskazanego obiektu. Wywołuje app.change_metric z podanymi argumentami.
        return {'status':'Zlecono zmianę metryki; dane mogą ładować się w tle.'}
        # Kończy funkcję i zwraca {'status': 'Zlecono zmianę metryki; dane mogą ładować się w tle.'}.
    elif name=='set_visibility':
    # Wykonuje blok, gdy name == 'set_visibility'.
        key=args['layer'];visible=args['visible']
        # Zapisuje wynik w key. Pobiera element lub fragment z args według indeksu lub klucza. Zapisuje wynik w visible. Pobiera element lub fragment z args według indeksu lub klucza.
        if key=='h3':app.show_h3.set(visible)
        # Wykonuje blok, gdy key == 'h3'. Ustawia wartość lub stan wskazanego obiektu.
        elif key=='bdot':app.bdot_var.set(visible);app._on_bdot_changed()
        # Wykonuje blok, gdy key == 'bdot'. Ustawia wartość lub stan wskazanego obiektu. Wywołuje app._on_bdot_changed z podanymi argumentami.
        elif key in app.local_layers:app.local_layers[key].visible=visible
        # Wykonuje blok, gdy key in app.local_layers. Zapisuje wynik w app.local_layers[key].visible.
        else:raise ValueError('Nie ma takiej warstwy.')
        # Wariant alternatywny. Zgłasza wyjątek i przerywa normalny przebieg.
        app.changed()
        # Wywołuje app.changed z podanymi argumentami.
    elif name=='set_theme':app.apply_theme(args['theme']=='light')
    # Wykonuje blok, gdy name == 'set_theme'. Wywołuje app.apply_theme z podanymi argumentami.
    elif name=='style_points':
    # Wykonuje blok, gdy name == 'style_points'.
        layer=app.local_layers.get(args['layer'])
        # Zapisuje wynik w layer. Odczytuje wartość z obiektu. W słowniku drugi argument jest wartością zastępczą.
        if not layer or not layer.editable:raise ValueError('Wybierz własną edytowalną warstwę punktową.')
        # Wykonuje blok, gdy not layer or not layer.editable. Zgłasza wyjątek i przerywa normalny przebieg.
        if not re.fullmatch(r'#[0-9a-fA-F]{6}',args['color']) or not 4<=args['size']<=48:
        # Wykonuje blok, gdy not re.fullmatch('#[0-9a-fA-F]{6}', args['color']) or not 4 <= args['size'] <= 48.
            raise ValueError('Kolor musi mieć format #RRGGBB, rozmiar 4–48.')
            # Zgłasza wyjątek i przerywa normalny przebieg.
        layer.color=args['color'];layer.point_size=args['size'];layer.point_symbol=args['symbol']
        # Zapisuje wynik w layer.color. Pobiera element lub fragment z args według indeksu lub klucza. Zapisuje wynik w layer.point_size. Pobiera element lub fragment z args według indeksu lub klucza. Zapisuje wynik w layer.point_symbol. Pobiera element lub fragment z args według indeksu lub klucza.
        layer.features=[replace(f,attributes={**f.attributes,'ps_color':layer.color,'ps_size':layer.point_size,'ps_symbol':layer.point_symbol}) for f in layer.features]
        # Zapisuje wynik w layer.features. Przetwarza elementy w pętli zapisanej wewnątrz wyrażenia. Warunek if ogranicza wybór, jeśli występuje.
        layer.dirty=True;layer.revision+=1;app.changed()
        # Ustawia layer.dirty na wartość logiczną True. Aktualizuje layer.revision z użyciem poprzedniej wartości i 1. Wywołuje app.changed z podanymi argumentami.
    elif name=='open_dialog':
    # Wykonuje blok, gdy name == 'open_dialog'.
        methods={'weights':'analysis_dialog','style':'style_dialog','attributes':'search_dialog','layers':'layers_dialog',
        # Tworzy słownik dla methods.
                 'import':'import_dialog','measure':'measure_dialog','points':'points_dialog','pdf':'export_report_pdf'}
                 # Kolejna część danych lub definicji używanej w dispatch.
        getattr(app,methods[args['dialog']])()
        # Wywołuje getattr(app, methods[args['dialog']]) z podanymi argumentami.
        return {'status':'Otwarto okno. Użytkownik musi ustawić i zatwierdzić działanie w oknie.'}
        # Kończy funkcję i zwraca {'status': 'Otwarto okno. Użytkownik musi ustawić i zatwierdzić działanie w oknie.'}.
    return {'status':'Wykonano','action':name}
    # Kończy funkcję i zwraca {'status': 'Wykonano', 'action': name}.

class AgentWindow:
# Definiuje klasę AgentWindow.
    # [NAUKA] Inicjalizuje obiekt: zapisuje stan, tworzy potrzebne elementy i rejestruje obsługę zdarzeń.
    # Wejście: self, app. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: threading.Event, app.modal, self.win.grab_release, app.text, ttk.Frame.
    def __init__(self,app):
    # Inicjalizuje obiekt: zapisuje stan, tworzy potrzebne elementy i rejestruje obsługę zdarzeń.
        self.app=app;self.cancel=threading.Event();self.busy=False;self.generation=0
        # Zapisuje wynik w self.app.  Zapisuje wynik w self.cancel. Wywołuje threading.Event z podanymi argumentami. Ustawia self.busy na wartość logiczną False. Ustawia self.generation na 0.
        self.history=[];self.transcript=[]
        # Tworzy listę dla self.history. Tworzy listę dla self.transcript.
        self.win=app.modal('Lokalny asystent • polecenia i Python','790x700');self.win.grab_release()
        # Zapisuje wynik w self.win. Wywołuje app.modal z podanymi argumentami. Wywołuje self.win.grab_release z podanymi argumentami.
        app.text(self.win,'TYLKO LOKALNIE • Wbudowane polecenia działają bez Ollamy.\nRozmowa jest w pamięci do zamknięcia czatu. Zapis tylko po kliknięciu „Zapisz”.')
        # Wywołuje app.text z podanymi argumentami.
        row=ttk.Frame(self.win);row.pack(fill='x',padx=14,pady=6)
        # Zapisuje wynik w row. Grupuje elementy interfejsu w jednym kontenerze. Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        self.model=tk.StringVar(value=OFFLINE_NAME);self.combo=ttk.Combobox(row,textvariable=self.model,values=[OFFLINE_NAME],state='readonly',width=36);self.combo.pack(side='left',fill='x',expand=True)
        # Zapisuje wynik w self.model. Tworzy zmienną tekstową synchronizowaną z kontrolką Tk. Zapisuje wynik w self.combo. Wywołuje ttk.Combobox z podanymi argumentami. Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        ttk.Button(row,text='Odśwież modele',command=self.refresh).pack(side='right')
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        self.output=ScrolledText(self.win,wrap='word',state='disabled',font=('Segoe UI',11));self.output.pack(fill='both',expand=True,padx=14,pady=6)
        # Zapisuje wynik w self.output. Wywołuje ScrolledText z podanymi argumentami. Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        self.status=app.text(self.win,'Gotowy bez internetu • wpisz „pomoc” lub „python pętla od 1 do 10”.')
        # Zapisuje wynik w self.status. Wywołuje app.text z podanymi argumentami.
        self.input=tk.Text(self.win,height=4,wrap='word',font=('Segoe UI',11));self.input.pack(fill='x',padx=14)
        # Zapisuje wynik w self.input. Wywołuje tk.Text z podanymi argumentami. Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        self.input.bind('<Control-Return>',lambda e:self.send())
        # Łączy zdarzenie z funkcją obsługi. Tk poda jej obiekt zdarzenia.
        row=ttk.Frame(self.win);row.pack(fill='x',padx=14,pady=10)
        # Zapisuje wynik w row. Grupuje elementy interfejsu w jednym kontenerze. Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        self.send_btn=ttk.Button(row,text='Wyślij (Ctrl+Enter)',command=self.send);self.send_btn.pack(side='left')
        # Zapisuje wynik w self.send_btn. Tworzy przycisk. command wskazuje działanie po kliknięciu. Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        ttk.Button(row,text='Zatrzymaj',command=self.stop).pack(side='left',padx=5)
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        ttk.Button(row,text='Nowa rozmowa',command=self.clear).pack(side='left')
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        ttk.Button(row,text='Zapisz rozmowę…',command=self.save).pack(side='right')
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        self.win.protocol('WM_DELETE_WINDOW',self.close)
        # Wywołuje self.win.protocol z podanymi argumentami.
        self.append('Asystent','Tryb wbudowany: proste polecenia mapy i szablony Python. To interpreter poleceń, nie LLM. Wpisz „pomoc”. Opcjonalne modele Ollamy znajdziesz przyciskiem „Odśwież modele”.')
        # Dopisuje element na końcu listy.

    # [NAUKA] Funkcja post grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, fn. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.app.extra_queue.put, fn.
    def post(self,fn):
    # Definiuje funkcję post. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        self.app.extra_queue.put((lambda _:fn(),None,None,self.win))
        # Dodaje wiadomość do kolejki do późniejszego odebrania.

    # [NAUKA] Funkcja append grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, who, text. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.transcript.append, self.output.configure, self.output.insert, self.output.see.
    def append(self,who,text):
    # Definiuje funkcję append. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        self.transcript.append({'role':who,'text':text})
        # Dopisuje element na końcu listy.
        self.output.configure(state='normal');self.output.insert('end',who+':\n'+text+'\n\n');self.output.see('end');self.output.configure(state='disabled')
        # Zmienia właściwości istniejącego elementu. Wywołuje self.output.insert z podanymi argumentami. Wywołuje self.output.see z podanymi argumentami. Zmienia właściwości istniejącego elementu.

    # [NAUKA] Funkcja refresh grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: threading.Thread(target=work, daemon=True).start, self.post, threading.Thread, models, self.status.configure.
    def refresh(self):
    # Definiuje funkcję refresh. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        if self.busy:return
        # Wykonuje blok, gdy self.busy. Kończy funkcję bez wartości wyniku (None).
        # [NAUKA] Funkcja work grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Ważne wywołania w tym bloku: self.post, models, self.status.configure, self.model.set, self.model.get.
        def work():
        # Definiuje funkcję work. Ciało wykona się przy wywołaniu.
            try:
            # Rozpoczyna operacje, których błędy przechwyci except.
                available=[OFFLINE_NAME]+models()
                # Zapisuje wynik w available. Oblicza [OFFLINE_NAME] + models().
                # [NAUKA] Funkcja done grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
                # Ważne wywołania w tym bloku: self.status.configure, self.model.set, self.model.get.
                def done():
                # Definiuje funkcję done. Ciało wykona się przy wywołaniu.
                    self.combo['values']=available
                    # Zapisuje wynik w self.combo['values'].
                    if available and self.model.get() not in available:self.model.set(available[0])
                    # Wykonuje blok, gdy available and self.model.get() not in available. Ustawia wartość lub stan wskazanego obiektu.
                    self.status.configure(text='Lista odświeżona. Tryb wbudowany działa bez modelu; Ollama jest opcjonalna.')
                    # Zmienia właściwości istniejącego elementu.
                self.post(done)
                # Wywołuje self.post z podanymi argumentami.
            except Exception:
            # Obsługuje wyjątek Exception.
                # [NAUKA] Funkcja unavailable grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
                # Ważne wywołania w tym bloku: self.model.set, self.status.configure.
                def unavailable():
                # Definiuje funkcję unavailable. Ciało wykona się przy wywołaniu.
                    self.combo['values']=[OFFLINE_NAME];self.model.set(OFFLINE_NAME)
                    # Tworzy listę dla self.combo['values']. Ustawia wartość lub stan wskazanego obiektu.
                    self.status.configure(text='Ollama niedostępna. Wbudowane polecenia są gotowe do pracy offline.')
                    # Zmienia właściwości istniejącego elementu.
                self.post(unavailable)
                # Wywołuje self.post z podanymi argumentami.
        threading.Thread(target=work,daemon=True).start()
        # Uruchamia przygotowane zadanie.

    # [NAUKA] Funkcja send grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.input.get('1.0', 'end').strip, self.input.delete, self.append, self.history.append, threading.Event.
    def send(self):
    # Definiuje funkcję send. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        if self.busy:return
        # Wykonuje blok, gdy self.busy. Kończy funkcję bez wartości wyniku (None).
        prompt=self.input.get('1.0','end').strip()
        # Zapisuje wynik w prompt. Usuwa wskazane znaki z obu końców tekstu, domyślnie białe znaki.
        if not prompt:return
        # Wchodzi do bloku, jeśli prompt jest fałszywe lub puste. Kończy funkcję bez wartości wyniku (None).
        if not self.model.get():self.status.configure(text='Najpierw uruchom Ollamę i wybierz lokalny model.');return
        # Wchodzi do bloku, jeśli self.model.get() jest fałszywe lub puste. Zmienia właściwości istniejącego elementu. Kończy funkcję bez wartości wyniku (None).
        if len(prompt)>12000:self.status.configure(text='Wiadomość może mieć maksymalnie 12 000 znaków.');return
        # Wykonuje blok, gdy len(prompt) > 12000. Zmienia właściwości istniejącego elementu. Kończy funkcję bez wartości wyniku (None).
        self.input.delete('1.0','end');self.append('Ty',prompt)
        # Wywołuje self.input.delete z podanymi argumentami. Dopisuje element na końcu listy.
        self.history.append({'role':'user','content':prompt})
        # Dopisuje element na końcu listy.
        self.busy=True;self.cancel=threading.Event();token=self.cancel;self.generation+=1;generation=self.generation
        # Ustawia self.busy na wartość logiczną True. Zapisuje wynik w self.cancel. Wywołuje threading.Event z podanymi argumentami. Zapisuje wynik w token.  Aktualizuje self.generation z użyciem poprzedniej wartości i 1. Zapisuje wynik w generation.
        self.send_btn.configure(state='disabled');self.status.configure(text='Przetwarzanie lokalne… Mapa pozostaje aktywna.')
        # Zmienia właściwości istniejącego elementu. Zmienia właściwości istniejącego elementu.
        model=self.model.get();history=list(self.history)
        # Zapisuje wynik w model. Odczytuje wartość z obiektu. W słowniku drugi argument jest wartością zastępczą. Zapisuje wynik w history. Wywołuje list z podanymi argumentami.
        # [NAUKA] Funkcja emit grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Wejście: text.
        # Ważne wywołania w tym bloku: self.post, self.append, token.is_set.
        def emit(text):
        # Definiuje funkcję emit. Ciało wykona się przy wywołaniu.
            self.post(lambda:self.append('Asystent',text) if generation==self.generation and not token.is_set() else None)
            # Wywołuje self.post z podanymi argumentami.
        # [NAUKA] Funkcja execute grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Wejście: name, args.
        # Ważne wywołania w tym bloku: threading.Event, self.post, done.wait, box.append, self.append.
        def execute(name,args):
        # Definiuje funkcję execute. Ciało wykona się przy wywołaniu.
            done=threading.Event();box=[]
            # Zapisuje wynik w done. Wywołuje threading.Event z podanymi argumentami. Tworzy listę dla box.
            # [NAUKA] Funkcja action grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
            # Ważne wywołania w tym bloku: box.append, self.append, done.set, token.is_set, ValueError.
            def action():
            # Definiuje funkcję action. Ciało wykona się przy wywołaniu.
                try:
                # Rozpoczyna operacje, których błędy przechwyci except.
                    if token.is_set() or not self.app.alive:raise ValueError('Anulowano.')
                    # Wykonuje blok, gdy token.is_set() or not self.app.alive. Zgłasza wyjątek i przerywa normalny przebieg.
                    box.append(dispatch(self.app,name,args))
                    # Dopisuje element na końcu listy.
                    self.append('Narzędzie',name+' → '+json.dumps(box[0],ensure_ascii=False,default=str))
                    # Dopisuje element na końcu listy.
                except Exception as exc:box.append({'error':str(exc)})
                # Obsługuje wyjątek Exception. Dopisuje element na końcu listy.
                finally:done.set()
                # Blok wykonywany również po wystąpieniu wyjątku. Ustawia wartość lub stan wskazanego obiektu.
            self.post(action)
            # Wywołuje self.post z podanymi argumentami.
            while not done.wait(.1):
            # Powtarza blok, dopóki not done.wait(0.1).
                if token.is_set() or not self.app.alive:raise ValueError('Anulowano.')
                # Wykonuje blok, gdy token.is_set() or not self.app.alive. Zgłasza wyjątek i przerywa normalny przebieg.
            return box[0]
            # Kończy funkcję i zwraca box[0]. Pobiera element lub fragment z box według indeksu lub klucza.
        # [NAUKA] Wykonuje etap pracy poza głównym przepływem GUI; wynik jest przekazywany przez mechanizm komunikacji użyty poniżej.
        # Ważne wywołania w tym bloku: self.post, offline_chat if model == OFFLINE_NAME else chat, self.send_btn.configure, self.status.configure, str.
        def worker():
        # Wykonuje etap pracy poza głównym przepływem GUI; wynik jest przekazywany przez mechanizm komunikacji użyty poniżej.
            result=[];error=None
            # Tworzy listę dla result. Ustawia error na brak wartości (None).
            try:result=(offline_chat if model==OFFLINE_NAME else chat)(model,history,execute,token,emit)
            # Rozpoczyna operacje, których błędy przechwyci except. Zapisuje wynik w result. Wywołuje offline_chat if model == OFFLINE_NAME else chat z podanymi argumentami.
            except Exception as exc:error=str(exc)
            # Obsługuje wyjątek Exception. Zapisuje wynik w error. Wywołuje str z podanymi argumentami.
            # [NAUKA] Funkcja finish grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
            # Ważne wywołania w tym bloku: self.send_btn.configure, self.status.configure, token.is_set, self.history.extend, self.append.
            def finish():
            # Definiuje funkcję finish. Ciało wykona się przy wywołaniu.
                if generation!=self.generation:return
                # Wykonuje blok, gdy generation != self.generation. Kończy funkcję bez wartości wyniku (None).
                self.busy=False;self.send_btn.configure(state='normal')
                # Ustawia self.busy na wartość logiczną False. Zmienia właściwości istniejącego elementu.
                if not token.is_set():self.history.extend(result)
                # Wchodzi do bloku, jeśli token.is_set() jest fałszywe lub puste. Dopisuje kolejne elementy do listy.
                if error:self.append('Informacja','Nie udało się uzyskać odpowiedzi: '+error+'\nModel musi obsługiwać wywoływanie narzędzi.')
                # Wykonuje blok, gdy error. Dopisuje element na końcu listy.
                self.status.configure(text='Anulowano. Wykonane już działania pozostają.' if token.is_set() else 'Gotowy • tylko lokalnie')
                # Zmienia właściwości istniejącego elementu.
            self.post(finish)
            # Wywołuje self.post z podanymi argumentami.
        threading.Thread(target=worker,daemon=True).start()
        # Uruchamia przygotowane zadanie.

    # [NAUKA] Funkcja stop grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.cancel.set, self.status.configure.
    def stop(self):
    # Definiuje funkcję stop. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        self.cancel.set();self.status.configure(text='Zatrzymano kolejne działania. Trwające obliczenie Ollamy może kończyć się w tle.')
        # Ustawia wartość lub stan wskazanego obiektu. Zmienia właściwości istniejącego elementu.

    # [NAUKA] Funkcja clear grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.history.clear, self.transcript.clear, self.output.configure, self.output.delete, self.status.configure.
    def clear(self):
    # Definiuje funkcję clear. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        if self.busy:self.status.configure(text='Najpierw zatrzymaj i poczekaj na zakończenie odpowiedzi.');return
        # Wykonuje blok, gdy self.busy. Zmienia właściwości istniejącego elementu. Kończy funkcję bez wartości wyniku (None).
        self.history.clear();self.transcript.clear();self.output.configure(state='normal');self.output.delete('1.0','end');self.output.configure(state='disabled')
        # Usuwa zawartość kolekcji. Usuwa zawartość kolekcji. Zmienia właściwości istniejącego elementu. Wywołuje self.output.delete z podanymi argumentami. Zmienia właściwości istniejącego elementu.

    # [NAUKA] Funkcja save grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: filedialog.asksaveasfilename, Path(path).write_text, '\n\n'.join, self.append, Path.
    def save(self):
    # Definiuje funkcję save. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        path=filedialog.asksaveasfilename(parent=self.win,defaultextension='.txt',filetypes=[('Rozmowa','*.txt')])
        # Zapisuje wynik w path. Wywołuje filedialog.asksaveasfilename z podanymi argumentami.
        if path:
        # Wykonuje blok, gdy path.
            try:Path(path).write_text('\n\n'.join(m['role']+':\n'+m['text'] for m in self.transcript),encoding='utf-8')
            # Rozpoczyna operacje, których błędy przechwyci except. Zapisuje tekst do pliku.
            except OSError as exc:self.append('Informacja','Błąd zapisu: '+str(exc))
            # Obsługuje wyjątek OSError. Dopisuje element na końcu listy.

    # [NAUKA] Funkcja close grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.cancel.set, self.win.destroy.
    def close(self):
    # Definiuje funkcję close. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        self.cancel.set();self.win.destroy()
        # Ustawia wartość lub stan wskazanego obiektu. Usuwa element razem z jego dziećmi.

# [NAUKA] Funkcja open_agent grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: app.
# Ważne wywołania w tym bloku: getattr, AgentWindow, panel.win.winfo_exists, panel.win.deiconify, panel.win.lift.
def open_agent(app):
# Definiuje funkcję open_agent. Ciało wykona się przy wywołaniu.
    panel=getattr(app,'agent_panel',None)
    # Zapisuje wynik w panel. Wywołuje getattr z podanymi argumentami.
    if panel and panel.win.winfo_exists():panel.win.deiconify();panel.win.lift();return
    # Wykonuje blok, gdy panel and panel.win.winfo_exists(). Wywołuje panel.win.deiconify z podanymi argumentami. Wywołuje panel.win.lift z podanymi argumentami. Kończy funkcję bez wartości wyniku (None).
    app.agent_panel=AgentWindow(app)
    # Zapisuje wynik w app.agent_panel. Wywołuje AgentWindow z podanymi argumentami.
