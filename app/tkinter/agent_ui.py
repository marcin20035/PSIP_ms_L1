"""Non-blocking chat panel and explicit GIS tool dispatcher."""
import json
import re
import threading
from dataclasses import replace
import tkinter as tk
from tkinter import ttk, filedialog
from tkinter.scrolledtext import ScrolledText
from pathlib import Path
from local_agent import chat, models, validate
from offline_assistant import NAME as OFFLINE_NAME, chat as offline_chat

# [NAUKA] Przekłada dozwolone polecenie agenta na konkretną funkcję mapy; nie wykonuje dowolnego kodu Python.
# Wejście: app, name, args.
# Ważne wywołania w tym bloku: validate, app.fit_map, bool, dict, app.level_var.set.
def dispatch(app,name,args):
    validate(name,args)
    if name=='context':
        return {'level':app.active_level,'metric':app.active_metric,'loaded':bool(app.current_ds),
                'metrics':dict(app.metric_labels),'layers':[{'id':k,'name':v.name,'points':len(v.features),'visible':v.visible}
                for k,v in app.local_layers.items()], 'built_in_layers':['h3','bdot'],
                'selected_point':app.local_selected,'offline':True}
    if name=='fit_map':app.fit_map()
    elif name=='set_level':
        if not app.connected:raise ValueError('Najpierw połącz lokalną bazę.')
        app.level_var.set(args['level']);app.change_dataset()
        return {'status':'Zlecono wczytanie siatki; ładowanie odbywa się w tle.'}
    elif name=='set_metric':
        labels=[k for k,v in app.metric_labels.items() if v==args['metric']]
        if not labels:raise ValueError('Metryka niedostępna w aktualnym trybie.')
        app.metric_var.set(labels[0]);app.change_metric()
        return {'status':'Zlecono zmianę metryki; dane mogą ładować się w tle.'}
    elif name=='set_visibility':
        key=args['layer'];visible=args['visible']
        if key=='h3':app.show_h3.set(visible)
        elif key=='bdot':app.bdot_var.set(visible);app._on_bdot_changed()
        elif key in app.local_layers:app.local_layers[key].visible=visible
        else:raise ValueError('Nie ma takiej warstwy.')
        app.changed()
    elif name=='set_theme':app.apply_theme(args['theme']=='light')
    elif name=='style_points':
        layer=app.local_layers.get(args['layer'])
        if not layer or not layer.editable:raise ValueError('Wybierz własną edytowalną warstwę punktową.')
        if not re.fullmatch(r'#[0-9a-fA-F]{6}',args['color']) or not 4<=args['size']<=48:
            raise ValueError('Kolor musi mieć format #RRGGBB, rozmiar 4–48.')
        layer.color=args['color'];layer.point_size=args['size'];layer.point_symbol=args['symbol']
        layer.features=[replace(f,attributes={**f.attributes,'ps_color':layer.color,'ps_size':layer.point_size,'ps_symbol':layer.point_symbol}) for f in layer.features]
        layer.dirty=True;layer.revision+=1;app.changed()
    elif name=='open_dialog':
        methods={'weights':'analysis_dialog','style':'style_dialog','attributes':'search_dialog','layers':'layers_dialog',
                 'import':'import_dialog','measure':'measure_dialog','points':'points_dialog','pdf':'export_report_pdf'}
        getattr(app,methods[args['dialog']])()
        return {'status':'Otwarto okno. Użytkownik musi ustawić i zatwierdzić działanie w oknie.'}
    return {'status':'Wykonano','action':name}

class AgentWindow:
    # [NAUKA] Inicjalizuje obiekt: zapisuje stan, tworzy potrzebne elementy i rejestruje obsługę zdarzeń.
    # Wejście: self, app. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: threading.Event, app.modal, self.win.grab_release, app.text, ttk.Frame.
    def __init__(self,app):
        self.app=app;self.cancel=threading.Event();self.busy=False;self.generation=0
        self.history=[];self.transcript=[]
        self.win=app.modal('Lokalny asystent • polecenia i Python','790x700');self.win.grab_release()
        app.text(self.win,'TYLKO LOKALNIE • Wbudowane polecenia działają bez Ollamy.\nRozmowa jest w pamięci do zamknięcia czatu. Zapis tylko po kliknięciu „Zapisz”.')
        row=ttk.Frame(self.win);row.pack(fill='x',padx=14,pady=6)
        self.model=tk.StringVar(value=OFFLINE_NAME);self.combo=ttk.Combobox(row,textvariable=self.model,values=[OFFLINE_NAME],state='readonly',width=36);self.combo.pack(side='left',fill='x',expand=True)
        ttk.Button(row,text='Odśwież modele',command=self.refresh).pack(side='right')
        self.output=ScrolledText(self.win,wrap='word',state='disabled',font=('Segoe UI',11));self.output.pack(fill='both',expand=True,padx=14,pady=6)
        self.status=app.text(self.win,'Gotowy bez internetu • wpisz „pomoc” lub „python pętla od 1 do 10”.')
        self.input=tk.Text(self.win,height=4,wrap='word',font=('Segoe UI',11));self.input.pack(fill='x',padx=14)
        self.input.bind('<Control-Return>',lambda e:self.send())
        row=ttk.Frame(self.win);row.pack(fill='x',padx=14,pady=10)
        self.send_btn=ttk.Button(row,text='Wyślij (Ctrl+Enter)',command=self.send);self.send_btn.pack(side='left')
        ttk.Button(row,text='Zatrzymaj',command=self.stop).pack(side='left',padx=5)
        ttk.Button(row,text='Nowa rozmowa',command=self.clear).pack(side='left')
        ttk.Button(row,text='Zapisz rozmowę…',command=self.save).pack(side='right')
        self.win.protocol('WM_DELETE_WINDOW',self.close)
        self.append('Asystent','Tryb wbudowany: proste polecenia mapy i szablony Python. To interpreter poleceń, nie LLM. Wpisz „pomoc”. Opcjonalne modele Ollamy znajdziesz przyciskiem „Odśwież modele”.')

    # [NAUKA] Funkcja post grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, fn. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.app.extra_queue.put, fn.
    def post(self,fn):
        self.app.extra_queue.put((lambda _:fn(),None,None,self.win))

    # [NAUKA] Funkcja append grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, who, text. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.transcript.append, self.output.configure, self.output.insert, self.output.see.
    def append(self,who,text):
        self.transcript.append({'role':who,'text':text})
        self.output.configure(state='normal');self.output.insert('end',who+':\n'+text+'\n\n');self.output.see('end');self.output.configure(state='disabled')

    # [NAUKA] Funkcja refresh grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: threading.Thread(target=work, daemon=True).start, self.post, threading.Thread, models, self.status.configure.
    def refresh(self):
        if self.busy:return
        # [NAUKA] Funkcja work grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Ważne wywołania w tym bloku: self.post, models, self.status.configure, self.model.set, self.model.get.
        def work():
            try:
                available=[OFFLINE_NAME]+models()
                # [NAUKA] Funkcja done grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
                # Ważne wywołania w tym bloku: self.status.configure, self.model.set, self.model.get.
                def done():
                    self.combo['values']=available
                    if available and self.model.get() not in available:self.model.set(available[0])
                    self.status.configure(text='Lista odświeżona. Tryb wbudowany działa bez modelu; Ollama jest opcjonalna.')
                self.post(done)
            except Exception:
                # [NAUKA] Funkcja unavailable grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
                # Ważne wywołania w tym bloku: self.model.set, self.status.configure.
                def unavailable():
                    self.combo['values']=[OFFLINE_NAME];self.model.set(OFFLINE_NAME)
                    self.status.configure(text='Ollama niedostępna. Wbudowane polecenia są gotowe do pracy offline.')
                self.post(unavailable)
        threading.Thread(target=work,daemon=True).start()

    # [NAUKA] Funkcja send grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.input.get('1.0', 'end').strip, self.input.delete, self.append, self.history.append, threading.Event.
    def send(self):
        if self.busy:return
        prompt=self.input.get('1.0','end').strip()
        if not prompt:return
        if not self.model.get():self.status.configure(text='Najpierw uruchom Ollamę i wybierz lokalny model.');return
        if len(prompt)>12000:self.status.configure(text='Wiadomość może mieć maksymalnie 12 000 znaków.');return
        self.input.delete('1.0','end');self.append('Ty',prompt)
        self.history.append({'role':'user','content':prompt})
        self.busy=True;self.cancel=threading.Event();token=self.cancel;self.generation+=1;generation=self.generation
        self.send_btn.configure(state='disabled');self.status.configure(text='Przetwarzanie lokalne… Mapa pozostaje aktywna.')
        model=self.model.get();history=list(self.history)
        # [NAUKA] Funkcja emit grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Wejście: text.
        # Ważne wywołania w tym bloku: self.post, self.append, token.is_set.
        def emit(text):
            self.post(lambda:self.append('Asystent',text) if generation==self.generation and not token.is_set() else None)
        # [NAUKA] Funkcja execute grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Wejście: name, args.
        # Ważne wywołania w tym bloku: threading.Event, self.post, done.wait, box.append, self.append.
        def execute(name,args):
            done=threading.Event();box=[]
            # [NAUKA] Funkcja action grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
            # Ważne wywołania w tym bloku: box.append, self.append, done.set, token.is_set, ValueError.
            def action():
                try:
                    if token.is_set() or not self.app.alive:raise ValueError('Anulowano.')
                    box.append(dispatch(self.app,name,args))
                    self.append('Narzędzie',name+' → '+json.dumps(box[0],ensure_ascii=False,default=str))
                except Exception as exc:box.append({'error':str(exc)})
                finally:done.set()
            self.post(action)
            while not done.wait(.1):
                if token.is_set() or not self.app.alive:raise ValueError('Anulowano.')
            return box[0]
        # [NAUKA] Wykonuje etap pracy poza głównym przepływem GUI; wynik jest przekazywany przez mechanizm komunikacji użyty poniżej.
        # Ważne wywołania w tym bloku: self.post, offline_chat if model == OFFLINE_NAME else chat, self.send_btn.configure, self.status.configure, str.
        def worker():
            result=[];error=None
            try:result=(offline_chat if model==OFFLINE_NAME else chat)(model,history,execute,token,emit)
            except Exception as exc:error=str(exc)
            # [NAUKA] Funkcja finish grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
            # Ważne wywołania w tym bloku: self.send_btn.configure, self.status.configure, token.is_set, self.history.extend, self.append.
            def finish():
                if generation!=self.generation:return
                self.busy=False;self.send_btn.configure(state='normal')
                if not token.is_set():self.history.extend(result)
                if error:self.append('Informacja','Nie udało się uzyskać odpowiedzi: '+error+'\nModel musi obsługiwać wywoływanie narzędzi.')
                self.status.configure(text='Anulowano. Wykonane już działania pozostają.' if token.is_set() else 'Gotowy • tylko lokalnie')
            self.post(finish)
        threading.Thread(target=worker,daemon=True).start()

    # [NAUKA] Funkcja stop grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.cancel.set, self.status.configure.
    def stop(self):
        self.cancel.set();self.status.configure(text='Zatrzymano kolejne działania. Trwające obliczenie Ollamy może kończyć się w tle.')

    # [NAUKA] Funkcja clear grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.history.clear, self.transcript.clear, self.output.configure, self.output.delete, self.status.configure.
    def clear(self):
        if self.busy:self.status.configure(text='Najpierw zatrzymaj i poczekaj na zakończenie odpowiedzi.');return
        self.history.clear();self.transcript.clear();self.output.configure(state='normal');self.output.delete('1.0','end');self.output.configure(state='disabled')

    # [NAUKA] Funkcja save grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: filedialog.asksaveasfilename, Path(path).write_text, '\n\n'.join, self.append, Path.
    def save(self):
        path=filedialog.asksaveasfilename(parent=self.win,defaultextension='.txt',filetypes=[('Rozmowa','*.txt')])
        if path:
            try:Path(path).write_text('\n\n'.join(m['role']+':\n'+m['text'] for m in self.transcript),encoding='utf-8')
            except OSError as exc:self.append('Informacja','Błąd zapisu: '+str(exc))

    # [NAUKA] Funkcja close grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.cancel.set, self.win.destroy.
    def close(self):
        self.cancel.set();self.win.destroy()

# [NAUKA] Funkcja open_agent grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
# Wejście: app.
# Ważne wywołania w tym bloku: getattr, AgentWindow, panel.win.winfo_exists, panel.win.deiconify, panel.win.lift.
def open_agent(app):
    panel=getattr(app,'agent_panel',None)
    if panel and panel.win.winfo_exists():panel.win.deiconify();panel.win.lift();return
    app.agent_panel=AgentWindow(app)
