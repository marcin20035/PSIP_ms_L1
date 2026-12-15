"""Desktop GIS tools layered on the existing PSIP application."""
# Tekst dokumentacji.
import copy
# Udostępnia copy.
import json
# Udostępnia json.
import math
# Udostępnia math.
import queue
# Udostępnia queue.
import threading
# Udostępnia threading.
import tempfile
# Udostępnia tempfile.
import shutil
# Udostępnia shutil.
from pathlib import Path
# Udostępnia Path z modułu pathlib.
from dataclasses import replace
# Udostępnia replace z modułu dataclasses.
import tkinter as tk
# Udostępnia tkinter jako tk.
from tkinter import ttk, filedialog, messagebox, colorchooser
# Udostępnia ttk, filedialog, messagebox, colorchooser z modułu tkinter.
from contextlib import closing
# Udostępnia closing z modułu contextlib.
from PIL import Image, ImageDraw, ImageTk
# Udostępnia Image, ImageDraw, ImageTk z modułu PIL.
from psycopg2 import sql
# Udostępnia sql z modułu psycopg2.
from mapa_h3_tk import H3App, draw_map, open_db, fmt, metric_label, contains_point, Feature
# Udostępnia H3App, draw_map, open_db, fmt, metric_label, contains_point, Feature z modułu mapa_h3_tk.
from bdot_overlay import draw_bdot, MIN_DETAIL_SCALE
# Udostępnia draw_bdot, MIN_DETAIL_SCALE z modułu bdot_overlay.
from bdot_names import code_label
# Udostępnia code_label z modułu bdot_names.
from iop_ui import LoginView, iop_color
# Udostępnia LoginView, iop_color z modułu iop_ui.
from gis_tools import (LocalLayer, LocalFeature, read_shp, write_points, lonlat,
# Udostępnia LocalLayer, LocalFeature, read_shp, write_points, lonlat, distance_m, analysis_values, draw_local, ramp, hit_feature, point_style, draw_point z modułu gis_tools.
                       distance_m, analysis_values, draw_local, ramp, hit_feature, point_style, draw_point)
                       # Dalsza część wyrażenia lub tekstu w moduł.

class GISApp(H3App):
# Definiuje klasę GISApp dziedziczącą po H3App.
    # [NAUKA] Inicjalizuje obiekt: zapisuje stan, tworzy potrzebne elementy i rejestruje obsługę zdarzeń.
    # Wejście: self, root, mode. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: queue.Queue, super().__init__, root.title, self.canvas.bind, self.root.after.
    def __init__(self, root, mode='Prosty'):
    # Inicjalizuje obiekt: zapisuje stan, tworzy potrzebne elementy i rejestruje obsługę zdarzeń.
        self.local_layers={};self.layer_order=['h3','bdot'];self.styles={}
        # Tworzy słownik dla self.local_layers. Tworzy listę dla self.layer_order. Tworzy słownik dla self.styles.
        self.scene_cache={};self.extra_queue=queue.Queue();self.alive=True
        # Tworzy słownik dla self.scene_cache. Zapisuje wynik w self.extra_queue. Tworzy kolejkę do wymiany danych między wątkami. Ustawia self.alive na wartość logiczną True.
        self.tool=None;self.tool_window=None;self.measure_points=[];self.point_target=None
        # Ustawia self.tool na brak wartości (None). Ustawia self.tool_window na brak wartości (None). Tworzy listę dla self.measure_points. Ustawia self.point_target na brak wartości (None).
        self.local_selected=None;self.light_mode=False;self.analysis_revision=0
        # Ustawia self.local_selected na brak wartości (None). Ustawia self.light_mode na wartość logiczną False. Ustawia self.analysis_revision na 0.
        self.analysis_cache={};self.weight_values={};self.dialogs=[];self.legend_window=None
        # Tworzy słownik dla self.analysis_cache. Tworzy słownik dla self.weight_values. Tworzy listę dla self.dialogs. Ustawia self.legend_window na brak wartości (None).
        self.scene_revision=0;self.coord_last=None;self.bdot_order=[]
        # Ustawia self.scene_revision na 0. Ustawia self.coord_last na brak wartości (None). Tworzy listę dla self.bdot_order.
        super().__init__(root,mode)
        # Inicjalizuje obiekt. super() przekazuje część pracy klasie bazowej.
        root.title('PSIP • Atlas terenu i analiza GIS • v7 • TYLKO LOKALNIE')
        # Wywołuje root.title z podanymi argumentami.
        self.canvas.bind('<Motion>',self.cursor_motion,add='+')
        # Łączy zdarzenie z funkcją obsługi. Tk poda jej obiekt zdarzenia.
        self.root.after(35,self._extra_poll)
        # Planuje wywołanie w pętli Tk po podanym czasie w milisekundach.

    # [NAUKA] Funkcja _build_ui grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: super()._build_ui, tk.Frame, bar.pack, enumerate, status.pack.
    def _build_ui(self):
    # Definiuje funkcję _build_ui. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        super()._build_ui()
        # Wywołuje super()._build_ui z podanymi argumentami.
        outer=self.root.winfo_children()[1]
        # Zapisuje wynik w outer. Pobiera element lub fragment z self.root.winfo_children() według indeksu lub klucza.
        bar=tk.Frame(self.root,bg='#142231',padx=15,pady=5)
        # Zapisuje wynik w bar. Grupuje elementy interfejsu w jednym kontenerze.
        bar.pack(fill='x',before=outer)
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        actions=[('Analiza / wagi',self.analysis_dialog),('Styl',self.style_dialog),
        # Tworzy listę dla actions.
                 ('Szukaj atrybutów',self.search_dialog),('Warstwy / legenda',self.layers_dialog),
                 # Dalsza część wyrażenia lub tekstu w _build_ui.
                 ('Wczytaj SHP',self.import_dialog),('Pomiar',self.measure_dialog),
                 # Dalsza część wyrażenia lub tekstu w _build_ui.
                 ('Punkty → SHP',self.points_dialog),('Zoom do obiektu',lambda:self.search_dialog(True)),
                 # Kolejna część danych lub definicji używanej w _build_ui.
                 ('Jasny / ciemny',self.theme_dialog),('Mapa PDF',self.export_report_pdf),
                 # Dalsza część wyrażenia lub tekstu w _build_ui.
                 ('Asystent lokalny',self.agent_dialog),('Wyloguj',self.logout_dialog)]
                 # Dalsza część wyrażenia lub tekstu w _build_ui.
        for i,(text,command) in enumerate(actions):
        # Pobiera kolejno elementy z enumerate(actions) i podstawia pod (i, (text, command)).
            tk.Button(bar,text=text,command=command,bg='#294154',fg='#eff7fa',
            # Wywołuje tk.Button(bar, text=text, command=command, bg='#294154', fg='#eff7fa', relief='flat', padx=9, p z podanymi argumentami.
                      relief='flat',padx=9,pady=6,font=('Segoe UI',9)).grid(row=i//6,column=i%6,sticky='ew',padx=3,pady=2)
                      # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. relief.
            bar.columnconfigure(i%6,weight=1)
            # Wywołuje bar.columnconfigure z podanymi argumentami.
        status=tk.Frame(self.root,bg='#142231');status.pack(fill='x',before=self.root.winfo_children()[-2])
        # Zapisuje wynik w status. Grupuje elementy interfejsu w jednym kontenerze. Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        self.crs_var=tk.StringVar(value='EPSG:4326')
        # Zapisuje wynik w self.crs_var. Tworzy zmienną tekstową synchronizowaną z kontrolką Tk.
        ttk.Combobox(status,textvariable=self.crs_var,values=['EPSG:4326','EPSG:3857'],width=13,state='readonly').pack(side='left',padx=10)
        # Wywołuje ttk.Combobox(status, textvariable=self.crs_var, values=['EPSG:4326', 'EPSG:3857'], width=13, st z podanymi argumentami.
        self.cursor_label=tk.Label(status,text='Kursor: —',bg='#142231',fg='#eff7fa');self.cursor_label.pack(side='left',padx=10)
        # Zapisuje wynik w self.cursor_label. Tworzy etykietę z tekstem lub obrazem. Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        self.scale_label=tk.Label(status,text='Skala: —',bg='#142231',fg='#eff7fa');self.scale_label.pack(side='right',padx=15)
        # Zapisuje wynik w self.scale_label. Tworzy etykietę z tekstem lub obrazem. Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.

    # [NAUKA] Buduje okno narzędzia agent_dialog i wiąże jego kontrolki z funkcjami obsługi.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: open_agent.
    def agent_dialog(self):
    # Buduje okno narzędzia agent_dialog i wiąże jego kontrolki z funkcjami obsługi.
        from agent_ui import open_agent
        # Udostępnia open_agent z modułu agent_ui.
        open_agent(self)
        # Wywołuje open_agent z podanymi argumentami.

    # [NAUKA] Tworzy dodatkowe okno narzędzia i ustawia jego położenie oraz obsługę wejścia.
    # Wejście: self, title, size. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: tk.Toplevel, win.title, win.transient, map, min.
    def modal(self,title,size='650x480'):
    # Tworzy dodatkowe okno narzędzia i ustawia jego położenie oraz obsługę wejścia.
        win=tk.Toplevel(self.root);win.title(title);win.transient(self.root)
        # Zapisuje wynik w win. Wywołuje tk.Toplevel z podanymi argumentami. Wywołuje win.title z podanymi argumentami. Wywołuje win.transient z podanymi argumentami.
        width,height=map(int,size.split('x'))
        # Zapisuje wynik w (width, height). Wywołuje map z podanymi argumentami.
        width=min(width,self.root.winfo_screenwidth()-40);height=min(height,self.root.winfo_screenheight()-80)
        # Zapisuje wynik w width. Wybiera najmniejszą wartość. Zapisuje wynik w height. Wybiera najmniejszą wartość.
        x=max(0,min(self.root.winfo_screenwidth()-width,self.root.winfo_rootx()+(self.root.winfo_width()-width)//2))
        # Zapisuje wynik w x. Wybiera największą wartość.
        y=max(0,min(self.root.winfo_screenheight()-height-40,self.root.winfo_rooty()+(self.root.winfo_height()-height)//2))
        # Zapisuje wynik w y. Wybiera największą wartość.
        win.geometry(f'{width}x{height}+{x}+{y}')
        # Wywołuje win.geometry z podanymi argumentami.
        win.configure(bg='#eef2f6' if self.light_mode else '#142231')
        # Zmienia właściwości istniejącego elementu.
        win.grab_set();self.dialogs.append(win)
        # Wywołuje win.grab_set z podanymi argumentami. Dopisuje element na końcu listy.
        return win
        # Kończy funkcję i zwraca win.

    # [NAUKA] Funkcja text grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, parent, text. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: tk.Label, widget.pack, parent.cget.
    def text(self,parent,text):
    # Definiuje funkcję text. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        widget=tk.Label(parent,text=text,wraplength=760,justify='left',anchor='w',
        # Zapisuje wynik w widget. Tworzy etykietę z tekstem lub obrazem.
                        bg=parent.cget('bg'),fg='#172b3a' if self.light_mode else '#eff7fa',font=('Segoe UI',10))
                        # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. bg.
        widget.pack(fill='x',padx=14,pady=7);return widget
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania. Kończy funkcję i zwraca widget.

    # [NAUKA] Funkcja button grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, parent, text, command. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: ttk.Button, b.pack.
    def button(self,parent,text,command):
    # Definiuje funkcję button. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        b=ttk.Button(parent,text=text,command=command);b.pack(fill='x',padx=14,pady=5);return b
        # Zapisuje wynik w b. Tworzy przycisk. command wskazuje działanie po kliknięciu. Układa element względem krawędzi rodzica. fill określa kierunek rozciągania. Kończy funkcję i zwraca b.

    # [NAUKA] Uruchamia pracę w osobnym wątku; wynik lub błąd przekazuje przez kolejkę do głównego wątku GUI.
    # Wejście: self, work, success, owner. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: threading.Thread(target=worker, daemon=True).start, self.extra_queue.put, threading.Thread, work, str.
    #
    # [BLOK FUNKCJI — PROSTYM JĘZYKIEM]
    # PO CO: Wykonanie dłuższej czynności bez zamrażania okna.
    # JAK DZIAŁA: Otrzymuje funkcję work do wykonania oraz success do obsługi wyniku. Osobny wątek
    # uruchamia work. Wynik lub opis błędu trafia do kolejki.
    # EFEKT / CO POWIEDZIEĆ PROWADZĄCEMU: Główny wątek później odbierze wynik i zmieni widżety. Sam worker
    # nie powinien bezpośrednio rysować w Tkinterze.
    def run_job(self,work,success,owner=None):
    # Definiuje funkcję run_job. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        # [NAUKA] Wykonuje etap pracy poza głównym przepływem GUI; wynik jest przekazywany przez mechanizm komunikacji użyty poniżej.
        # Ważne wywołania w tym bloku: self.extra_queue.put, work, str.
        def worker():
        # Wykonuje etap pracy poza głównym przepływem GUI; wynik jest przekazywany przez mechanizm komunikacji użyty poniżej.
            try:self.extra_queue.put((success,work(),None,owner))
            # Rozpoczyna operacje, których błędy przechwyci except. Dodaje wiadomość do kolejki do późniejszego odebrania.
            except Exception as exc:self.extra_queue.put((success,None,str(exc),owner))
            # Obsługuje wyjątek Exception. Dodaje wiadomość do kolejki do późniejszego odebrania.
        threading.Thread(target=worker,daemon=True).start()
        # Uruchamia przygotowane zadanie.

    # [NAUKA] Odbiera wyniki prac w tle i wykonuje aktualizację GUI; ponawia odczyt kolejki przez root.after.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: range, self.root.after, self.extra_queue.get_nowait, messagebox.showerror, fn.
    #
    # [BLOK FUNKCJI — PROSTYM JĘZYKIEM]
    # PO CO: Regularne odbieranie wyników z kolejki zadań.
    # JAK DZIAŁA: Sprawdza kilka oczekujących komunikatów. Gdy okno narzędzia nadal istnieje, wyświetla
    # błąd albo uruchamia funkcję obsługi wyniku. Aktualizuje też opis skali.
    # EFEKT / CO POWIEDZIEĆ PROWADZĄCEMU: Na końcu planuje następne sprawdzenie przez after. To cykliczna
    # obsługa zdarzeń, nie pętla while blokująca ekran.
    def _extra_poll(self):
    # Definiuje funkcję _extra_poll. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        if not self.alive:return
        # Wchodzi do bloku, jeśli self.alive jest fałszywe lub puste. Kończy funkcję bez wartości wyniku (None).
        for _ in range(8):
        # Pobiera kolejno elementy z range(8) i podstawia pod _.
            try:fn,result,error,owner=self.extra_queue.get_nowait()
            # Rozpoczyna operacje, których błędy przechwyci except. Zapisuje wynik w (fn, result, error, owner). Odbiera wiadomość bez czekania. Pusta kolejka zgłasza Empty.
            except queue.Empty:break
            # Obsługuje wyjątek queue.Empty. Wychodzi z najbliższej pętli.
            if owner is not None and not owner.winfo_exists():continue
            # Wykonuje blok, gdy owner is not None and (not owner.winfo_exists()). Pomija resztę tej iteracji i przechodzi do następnej.
            if error:messagebox.showerror('Narzędzie GIS',error,parent=owner or self.root)
            # Wykonuje blok, gdy error. Wywołuje messagebox.showerror z podanymi argumentami.
            else:fn(result)
            # Wariant alternatywny. Wywołuje fn z podanymi argumentami.
        if self.scale>0 and self.current_ds:
        # Wykonuje blok, gdy self.scale > 0 and self.current_ds.
            latitude=lonlat(*self.center)[1]
            # Zapisuje wynik w latitude. Pobiera element lub fragment z lonlat(*self.center) według indeksu lub klucza.
            denom=abs(math.cos(math.radians(latitude)))/self.scale*self.root.winfo_fpixels('1i')/.0254
            # Zapisuje wynik w denom. Oblicza abs(math.cos(math.radians(latitude))) / self.scale * self.root.winfo_fpixels('1i') / 0.0254.
            label='Skala ≈ 1:'+fmt(round(denom))
            # Zapisuje wynik w label. Oblicza 'Skala ≈ 1:' + fmt(round(denom)).
            if self.scale_label.cget('text')!=label:self.scale_label.configure(text=label)
            # Wykonuje blok, gdy self.scale_label.cget('text') != label. Zmienia właściwości istniejącego elementu.
        self.root.after(35,self._extra_poll)
        # Planuje wywołanie w pętli Tk po podanym czasie w milisekundach.

    # [NAUKA] Obsługuje ruch kursora i aktualizuje jego współrzędne w wybranym układzie.
    # Wejście: self, event. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.world_point, self.cursor_label.configure, self.crs_var.get, lonlat.
    #
    # [BLOK FUNKCJI — PROSTYM JĘZYKIEM]
    # PO CO: Wyświetlanie pozycji myszy na pasku aplikacji.
    # JAK DZIAŁA: Pobiera piksele kursora, wywołuje world_point, a gdy użytkownik wybrał EPSG:4326,
    # zamienia wynik na długość i szerokość geograficzną.
    # EFEKT / CO POWIEDZIEĆ PROWADZĄCEMU: Zmienia tekst etykiety, nie położenie obiektów w bazie.
    def cursor_motion(self,event):
    # Definiuje funkcję cursor_motion. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        if not self.current_ds:return
        # Wchodzi do bloku, jeśli self.current_ds jest fałszywe lub puste. Kończy funkcję bez wartości wyniku (None).
        point=self.world_point(event.x,event.y)
        # Zapisuje wynik w point. Wywołuje self.world_point z podanymi argumentami.
        if self.crs_var.get()=='EPSG:4326':
        # Wykonuje blok, gdy self.crs_var.get() == 'EPSG:4326'.
            x,y=lonlat(*point);text=f'Długość: {x:.6f}°   Szerokość: {y:.6f}°'
            # Zapisuje wynik w (x, y). Wywołuje lonlat z podanymi argumentami. Zapisuje wynik w text. Wstawia aktualne wartości do tekstu w miejscach oznaczonych klamrami.
        else:text=f'X: {point[0]:.2f} m   Y: {point[1]:.2f} m'
        # Wariant alternatywny. Zapisuje wynik w text. Wstawia aktualne wartości do tekstu w miejscach oznaczonych klamrami.
        self.cursor_label.configure(text=text)
        # Zmienia właściwości istniejącego elementu.

    # [NAUKA] Przelicza piksele kursora na współrzędne mapy na podstawie środka i skali widoku.
    # Wejście: self, x, y. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self._canvas_size.
    #
    # [BLOK FUNKCJI — PROSTYM JĘZYKIEM]
    # PO CO: Zamiana miejsca kliknięcia na współrzędne geograficznej mapy w układzie 3857.
    # JAK DZIAŁA: Od położenia kursora odejmuje połowę szerokości i wysokości okna. Przesunięcie w
    # pikselach dzieli przez skalę i odnosi do środka mapy. Oś pionowa wymaga odwrócenia znaku.
    # EFEKT / CO POWIEDZIEĆ PROWADZĄCEMU: Zwraca parę X,Y mapy. Kliknięcie w środek okna powinno dać
    # współrzędne aktualnego środka mapy.
    def world_point(self,x,y):
    # Definiuje funkcję world_point. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        w,h=self._canvas_size();return self.center[0]+(x-w/2)/self.scale,self.center[1]-(y-h/2)/self.scale
        # Zapisuje wynik w (w, h). Wywołuje self._canvas_size z podanymi argumentami. Kończy funkcję i zwraca (self.center[0] + (x - w / 2) / self.scale, self.center[1] - (y - h / 2) / self.scale).

    # [NAUKA] Robi kopię ustawień warstw potrzebnych do renderowania w tle, aby worker nie czytał bezpośrednio widżetów Tkinter.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: sorted, dict, self.bdot_order.append, tuple, copy.deepcopy.
    #
    # [BLOK FUNKCJI — PROSTYM JĘZYKIEM]
    # PO CO: Zapamiętanie kompletu ustawień potrzebnych do jednego rysowania.
    # JAK DZIAŁA: Kopiuje kolejność warstw, obiekty lokalne, style i numer wersji sceny.
    # EFEKT / CO POWIEDZIEĆ PROWADZĄCEMU: Worker dostaje spójny zestaw danych, nawet gdy użytkownik w
    # międzyczasie zmienia ustawienia.
    def snapshot_scene(self):
    # Definiuje funkcję snapshot_scene. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        for name in sorted(self.bdot_kinds):
        # Pobiera kolejno elementy z sorted(self.bdot_kinds) i podstawia pod name.
            if name not in self.bdot_order:self.bdot_order.append(name)
            # Wykonuje blok, gdy name not in self.bdot_order. Dopisuje element na końcu listy.
        return dict(order=tuple(self.layer_order),locals={k:replace(v,features=list(v.features),style=copy.deepcopy(v.style)) for k,v in self.local_layers.items()},
        # Kończy funkcję i zwraca dict(order=tuple(self.layer_order), locals={k: replace(v, features=list(v.features), style=copy. Wywołuje dict z podanymi argumentami.
                    styles=copy.deepcopy(self.styles),revision=self.scene_revision,light=self.light_mode,bdot_order=tuple(self.bdot_order))
                    # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. styles.

    # [NAUKA] Funkcja _start_render grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, version. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self._async, self._canvas_size, self.osm_var.get, self.opacity_var.get, self.show_h3.get.
    def _start_render(self,version):
    # Definiuje funkcję _start_render. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        self.render_after_id=None
        # Ustawia self.render_after_id na brak wartości (None).
        if not self.current_ds or version!=self.render_version or self.render_busy or self.zoom_goal or self.drag_start:return
        # Wykonuje blok, gdy not self.current_ds or version != self.render_version or self.render_busy or self.zoom_goal or . Kończy funkcję bez wartości wyniku (None).
        self.render_busy=True
        # Ustawia self.render_busy na wartość logiczną True.
        overlay=self.bdot_features if self.bdot_var.get() and self.scale>=MIN_DETAIL_SCALE else ()
        # Zapisuje wynik w overlay. Wybiera pierwszą wartość, gdy zachodzi self.bdot_var.get() and self.scale >= MIN_DETAIL_SCALE, w przeciwnym razie drugą.
        self._async(self._scene_worker,version,self.current_ds,self.active_metric,self.center,self.scale,
        # Wywołuje self._async z podanymi argumentami.
                    self._canvas_size(),self.osm_var.get(),self.opacity_var.get(),overlay,self.show_h3.get(),self.osm_tiles,self.snapshot_scene())
                    # Dalsza część wyrażenia lub tekstu w _start_render.

    # [NAUKA] Łączy podkład i widoczne warstwy w ustalonej kolejności; korzysta z pamięci podręcznej obrazów warstw.
    # Wejście: self, ds, metric, center, scale, size, show_base, opacity, bdot, show_h3, provider, scene, network, cache. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: Image.new, scene['locals'].get, Image.alpha_composite, image.convert, id.
    #
    # [BLOK FUNKCJI — PROSTYM JĘZYKIEM]
    # PO CO: Złożenie wszystkich warstw w jeden obraz mapy.
    # JAK DZIAŁA: Najpierw tworzy podkład, potem przechodzi przez warstwy w ich kolejności. Pomija
    # niewidoczne warstwy. Jeśli gotowy obraz warstwy pasuje do ustawień, bierze go z cache, zamiast
    # liczyć ponownie.
    # EFEKT / CO POWIEDZIEĆ PROWADZĄCEMU: Wynikiem jest obraz do wyświetlenia. Warstwa narysowana później
    # może przykryć wcześniejszą.
    def render_scene(self,ds,metric,center,scale,size,show_base,opacity,bdot,show_h3,provider,scene,network=True,cache=True):
    # Definiuje funkcję render_scene. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        image=provider.compose(center,scale,size,allow_network=network).convert('RGBA') if show_base else Image.new('RGBA',size,'#e6edf2' if scene['light'] else '#091824')
        # Zapisuje wynik w image. Wybiera pierwszą wartość, gdy zachodzi show_base, w przeciwnym razie drugą.
        count=0;maximum=0
        # Ustawia count na 0. Ustawia maximum na 0.
        # Only geometry/style changes invalidate vector rasterization, not incoming tiles.
        for key in scene['order']:
        # Pobiera kolejno elementy z scene['order'] i podstawia pod key.
            local=scene['locals'].get(key)
            # Zapisuje wynik w local. Odczytuje wartość z obiektu. W słowniku drugi argument jest wartością zastępczą.
            if key=='h3' and not show_h3 or key=='bdot' and not bdot or local and not local.visible:continue
            # Wykonuje blok, gdy key == 'h3' and (not show_h3) or (key == 'bdot' and (not bdot)) or (local and (not local.visibl. Pomija resztę tej iteracji i przechodzi do następnej.
            signature=(id(ds),metric,center,scale,size,opacity,key,scene['revision'],id(bdot))
            # Tworzy krotkę dla signature.
            entry=self.scene_cache.get(key) if cache else None
            # Zapisuje wynik w entry. Wybiera pierwszą wartość, gdy zachodzi cache, w przeciwnym razie drugą.
            if entry is not None and entry[0]==signature:layer,n,mx=entry[1:4]
            # Wykonuje blok, gdy entry is not None and entry[0] == signature. Zapisuje wynik w (layer, n, mx). Pobiera element lub fragment z entry według indeksu lub klucza.
            else:
            # Wariant alternatywny.
                n=0;mx=0
                # Ustawia n na 0. Ustawia mx na 0.
                if key=='h3':
                # Wykonuje blok, gdy key == 'h3'.
                    style=scene['styles'].get(metric)
                    # Zapisuje wynik w style. Odczytuje wartość z obiektu. W słowniku drugi argument jest wartością zastępczą.
                    layer,n,mx=draw_map(ds,metric,center,scale,size,overlay_alpha=opacity,transparent=True,
                    # Zapisuje wynik w (layer, n, mx). Wywołuje draw_map z podanymi argumentami.
                                       color_fn=(lambda value: ramp(value,style)) if style else None)
                                       # Przekazuje dodatkowe ustawienia do rozpoczętej instrukcji, m.in. color_fn.
                elif key=='bdot':
                # Wykonuje blok, gdy key == 'bdot'.
                    rank={name:i for i,name in enumerate(scene.get('bdot_order',()))}
                    # Zapisuje wynik w rank. Przetwarza elementy w pętli zapisanej wewnątrz wyrażenia. Warunek if ogranicza wybór, jeśli występuje.
                    ordered=sorted(bdot,key=lambda f:rank.get(f.layer,-1))
                    # Zapisuje wynik w ordered. Tworzy nową uporządkowaną listę.
                    layer=draw_bdot(Image.new('RGBA',size),ordered,center,scale,size)
                    # Zapisuje wynik w layer. Wywołuje draw_bdot z podanymi argumentami.
                elif local:layer=draw_local(local,center,scale,size)
                # Wykonuje blok, gdy local. Zapisuje wynik w layer. Wywołuje draw_local z podanymi argumentami.
                else:continue
                # Wariant alternatywny. Pomija resztę tej iteracji i przechodzi do następnej.
                if cache:self.scene_cache[key]=(signature,layer,n,mx,ds,bdot)
                # Wykonuje blok, gdy cache. Tworzy krotkę dla self.scene_cache[key].
            if key=='h3':count,maximum=n,mx
            # Wykonuje blok, gdy key == 'h3'. Tworzy krotkę dla (count, maximum).
            image=Image.alpha_composite(image,layer)
            # Zapisuje wynik w image. Wywołuje Image.alpha_composite z podanymi argumentami.
        return image.convert('RGB'),count,maximum
        # Kończy funkcję i zwraca (image.convert('RGB'), count, maximum).

    # [NAUKA] Wykonuje etap pracy poza głównym przepływem GUI; wynik jest przekazywany przez mechanizm komunikacji użyty poniżej.
    # Wejście: self, version, ds, metric, center, scale, size, show_base, opacity, bdot, show_h3, provider, scene. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.render_scene, image.resize, self.messages.put, max, str.
    def _scene_worker(self,version,ds,metric,center,scale,size,show_base,opacity,bdot,show_h3,provider,scene):
    # Wykonuje etap pracy poza głównym przepływem GUI; wynik jest przekazywany przez mechanizm komunikacji użyty poniżej.
        try:
        # Rozpoczyna operacje, których błędy przechwyci except.
            image,n,mx=self.render_scene(ds,metric,center,scale,size,show_base,opacity,bdot,show_h3,provider,scene)
            # Zapisuje wynik w (image, n, mx). Wywołuje self.render_scene z podanymi argumentami.
            small=image.resize((max(8,size[0]//2),max(8,size[1]//2)),Image.Resampling.BILINEAR)
            # Zapisuje wynik w small. Wywołuje image.resize z podanymi argumentami.
            self.messages.put(('render',version,image,small,center,scale,size,n,mx))
            # Dodaje wiadomość do kolejki do późniejszego odebrania.
        except Exception as exc:self.messages.put(('render_error',str(exc)))
        # Obsługuje wyjątek Exception. Dodaje wiadomość do kolejki do późniejszego odebrania.

    # [NAUKA] Unieważnia zapamiętany obraz warstw i planuje ponowne rysowanie po zmianie danych lub stylu.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.scene_cache.clear, self.schedule_render, self.legend_window.winfo_exists, self.refresh_layers.
    #
    # [BLOK FUNKCJI — PROSTYM JĘZYKIEM]
    # PO CO: Powiadomienie aplikacji, że wygląd lub dane warstw się zmieniły.
    # JAK DZIAŁA: Zwiększa numer wersji sceny, czyści cache rysowania i zleca nowy render. Jeśli otwarte
    # jest okno warstw, odświeża jego listę.
    # EFEKT / CO POWIEDZIEĆ PROWADZĄCEMU: Przykład: po zmianie koloru punktów stary obraz nie może już
    # zostać użyty.
    def changed(self):
    # Definiuje funkcję changed. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        self.scene_revision+=1;self.scene_cache.clear();self.schedule_render(40)
        # Aktualizuje self.scene_revision z użyciem poprzedniej wartości i 1. Usuwa zawartość kolekcji. Zleca ponowne rysowanie mapy z opóźnieniem.
        if self.legend_window and self.legend_window.winfo_exists():self.refresh_layers()
        # Wykonuje blok, gdy self.legend_window and self.legend_window.winfo_exists(). Wywołuje self.refresh_layers z podanymi argumentami.

    # [NAUKA] Odbiera komunikaty wątku roboczego i aktualizuje widok aplikacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: super()._poll, self.map_key.place_forget, super, self.legend_label.cget, self.legend_label.configure.
    def _poll(self):
    # Odbiera komunikaty wątku roboczego i aktualizuje widok aplikacji.
        if not self.alive:return
        # Wchodzi do bloku, jeśli self.alive jest fałszywe lub puste. Kończy funkcję bez wartości wyniku (None).
        super()._poll()
        # Wywołuje super()._poll z podanymi argumentami.
        if self.active_metric in self.styles:
        # Wykonuje blok, gdy self.active_metric in self.styles.
            st=self.styles[self.active_metric]
            # Zapisuje wynik w st. Pobiera element lub fragment z self.styles według indeksu lub klucza.
            label=f"Zakres stylu: {fmt(st['min'])} → {fmt(st['mid'])} → {fmt(st['max'])}"
            # Zapisuje wynik w label. Wstawia aktualne wartości do tekstu w miejscach oznaczonych klamrami.
            if self.legend_label.cget('text')!=label:
            # Wykonuje blok, gdy self.legend_label.cget('text') != label.
                self.legend_label.configure(text=label);self._legend_draw()
                # Zmienia właściwości istniejącego elementu. Wywołuje self._legend_draw z podanymi argumentami.
            self.map_key.place_forget()
            # Wywołuje self.map_key.place_forget z podanymi argumentami.

    # [NAUKA] Funkcja _legend_draw grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: c.delete, max, range, super()._legend_draw, c.winfo_width.
    def _legend_draw(self):
    # Definiuje funkcję _legend_draw. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        if self.active_metric not in self.styles:return super()._legend_draw()
        # Wykonuje blok, gdy self.active_metric not in self.styles. Kończy funkcję i zwraca super()._legend_draw(). Wywołuje super()._legend_draw z podanymi argumentami.
        c=self.legend_canvas;c.delete('all');w=max(1,c.winfo_width());st=self.styles[self.active_metric]
        # Zapisuje wynik w c.  Wywołuje c.delete z podanymi argumentami. Zapisuje wynik w w. Wybiera największą wartość. Zapisuje wynik w st. Pobiera element lub fragment z self.styles według indeksu lub klucza.
        for x in range(w):
        # Pobiera kolejno elementy z range(w) i podstawia pod x.
            color=ramp(st['min']+(st['max']-st['min'])*x/max(1,w-1),st)
            # Zapisuje wynik w color. Wywołuje ramp z podanymi argumentami.
            c.create_line(x,0,x,15,fill='#%02x%02x%02x'%color)
            # Wywołuje c.create_line z podanymi argumentami.

    # [NAUKA] Funkcja layer_choices grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: metric_label, self.local_layers.items.
    def layer_choices(self):
    # Definiuje funkcję layer_choices. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        return {'H3 — '+(metric_label(self.active_metric) if self.active_metric else 'IOP v2'):'h3',
        # Kończy funkcję i zwraca {'H3 — ' + (metric_label(self.active_metric) if self.active_metric else 'IOP v2'): 'h3', **{v.n.
                **{v.name+' ['+k[-5:]+']':k for k,v in self.local_layers.items()}}
                # Kolejna część danych lub definicji używanej w layer_choices.

    # [NAUKA] Buduje okno narzędzia layers_dialog i wiąże jego kontrolki z funkcjami obsługi.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.modal, self.text, ttk.Treeview, self.layer_tree.pack, self.button.
    def layers_dialog(self):
    # Buduje okno narzędzia layers_dialog i wiąże jego kontrolki z funkcjami obsługi.
        if self.legend_window and self.legend_window.winfo_exists():self.legend_window.lift();return
        # Wykonuje blok, gdy self.legend_window and self.legend_window.winfo_exists(). Wywołuje self.legend_window.lift z podanymi argumentami. Kończy funkcję bez wartości wyniku (None).
        win=self.modal('Hierarchia warstw i legendy','650x590');self.legend_window=win
        # Zapisuje wynik w win. Wywołuje self.modal z podanymi argumentami. Zapisuje wynik w self.legend_window.
        self.text(win,'Najwyższa pozycja jest rysowana na wierzchu. Podkład mapowy pozostaje na dole. Rozwiń warstwę, aby zobaczyć legendę.')
        # Wywołuje self.text z podanymi argumentami.
        self.layer_tree=ttk.Treeview(win,show='tree',selectmode='browse');self.layer_tree.pack(fill='both',expand=True,padx=14,pady=8)
        # Zapisuje wynik w self.layer_tree. Wywołuje ttk.Treeview z podanymi argumentami. Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        for label,delta in [('↑ Przenieś wyżej',1),('↓ Przenieś niżej',-1)]:
        # Pobiera kolejno elementy z [('↑ Przenieś wyżej', 1), ('↓ Przenieś niżej', -1)] i podstawia pod (label, delta).
            self.button(win,label,lambda d=delta:self.move_layer(d))
            # Wywołuje self.button z podanymi argumentami.
        self.button(win,'Pokaż / ukryj zaznaczoną warstwę',self.toggle_layer)
        # Wywołuje self.button z podanymi argumentami.
        self.refresh_layers()
        # Wywołuje self.refresh_layers z podanymi argumentami.

    # [NAUKA] Funkcja refresh_layers grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: tree.delete, sorted, reversed, tree.insert, self.local_layers.get.
    def refresh_layers(self):
    # Definiuje funkcję refresh_layers. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        tree=self.layer_tree;tree.delete(*tree.get_children())
        # Zapisuje wynik w tree.  Wywołuje tree.delete z podanymi argumentami.
        self.legend_icons=[]
        # Tworzy listę dla self.legend_icons.
        for name in sorted(self.bdot_kinds):
        # Pobiera kolejno elementy z sorted(self.bdot_kinds) i podstawia pod name.
            if name not in self.bdot_order:self.bdot_order.append(name)
            # Wykonuje blok, gdy name not in self.bdot_order. Dopisuje element na końcu listy.
        for key in reversed(self.layer_order):
        # Pobiera kolejno elementy z reversed(self.layer_order) i podstawia pod key.
            local=self.local_layers.get(key)
            # Zapisuje wynik w local. Odczytuje wartość z obiektu. W słowniku drugi argument jest wartością zastępczą.
            point_legend=None
            # Ustawia point_legend na brak wartości (None).
            name=('H3 • '+self.active_level) if key=='h3' else 'Obiekty BDOT10K' if key=='bdot' else local.name
            # Zapisuje wynik w name. Wybiera pierwszą wartość, gdy zachodzi key == 'h3', w przeciwnym razie drugą.
            visible=self.show_h3.get() if key=='h3' else self.bdot_var.get() if key=='bdot' else local.visible
            # Zapisuje wynik w visible. Wybiera pierwszą wartość, gdy zachodzi key == 'h3', w przeciwnym razie drugą.
            tree.insert('','end',iid=key,text=('☑ ' if visible else '☐ ')+name,open=True)
            # Wywołuje tree.insert z podanymi argumentami.
            if key=='h3':
            # Wykonuje blok, gdy key == 'h3'.
                style=self.styles.get(self.active_metric)
                # Zapisuje wynik w style. Odczytuje wartość z obiektu. W słowniku drugi argument jest wartością zastępczą.
                if style:labels=[f"{v:g} — {c}" for v,c in zip((style['min'],style['mid'],style['max']),style['colors'])]
                # Wykonuje blok, gdy style. Zapisuje wynik w labels. Przetwarza elementy w pętli zapisanej wewnątrz wyrażenia. Warunek if ogranicza wybór, jeśli występuje.
                elif self.active_metric=='iop_offroad':labels=['Czerwony: −1 … −0,05','Biały: −0,05 … +0,05','Zielony: +0,05 … +1']
                # Wykonuje blok, gdy self.active_metric == 'iop_offroad'. Tworzy listę dla labels.
                else:labels=['Rosnące wartości: ciemny → jasny','Atrybut: '+metric_label(self.active_metric or '')]
                # Wariant alternatywny. Tworzy listę dla labels.
            elif key=='bdot':labels=['Powierzchnie: żółte','Linie: pomarańczowe','Punkty: fioletowe']
            # Wykonuje blok, gdy key == 'bdot'. Tworzy listę dla labels.
            elif local.style:labels=[local.style['field']]+[f'{v:g} — {c}' for v,c in zip((local.style['min'],local.style['mid'],local.style['max']),local.style['colors'])]
            # Wykonuje blok, gdy local.style. Zapisuje wynik w labels. Oblicza [local.style['field']] + [f'{v:g} — {c}' for v, c in zip((local.style['min'], local.style['mid'.
            elif local.editable or local.features and all(f.geometry['type'] in ('Point','MultiPoint') for f in local.features):
            # Wykonuje blok, gdy local.editable or (local.features and all((f.geometry['type'] in ('Point', 'MultiPoint') for f .
                point_legend=list(dict.fromkeys(point_style(f,local.color,local.point_size,local.point_symbol) for f in local.features))[:20]
                # Zapisuje wynik w point_legend. Pobiera element lub fragment z list(dict.fromkeys((point_style(f, local.color, local.point_size, local.point_symbol) for f in  według indeksu lub klucza.
                if not point_legend:point_legend=[(local.color,local.point_size,local.point_symbol)]
                # Wchodzi do bloku, jeśli point_legend jest fałszywe lub puste. Tworzy listę dla point_legend.
                names={'circle':'koło','square':'kwadrat','triangle':'trójkąt','diamond':'romb','cross':'krzyż'}
                # Tworzy słownik dla names.
                labels=[f'{names[symbol]} • {size} px • {color}' for color,size,symbol in point_legend]
                # Zapisuje wynik w labels. Przetwarza elementy w pętli zapisanej wewnątrz wyrażenia. Warunek if ogranicza wybór, jeśli występuje.
            else:labels=['Kolor: '+local.color,f'Obiektów: {len(local.features)}']
            # Wariant alternatywny. Tworzy listę dla labels.
            if key=='h3':swatches=style['colors'] if style else ['#d73027','#ffffff','#1a9850'] if self.active_metric=='iop_offroad' else ['#1c3040','#d2f76a']
            # Wykonuje blok, gdy key == 'h3'. Zapisuje wynik w swatches. Wybiera pierwszą wartość, gdy zachodzi style, w przeciwnym razie drugą.
            elif key=='bdot':swatches=['#f8c656','#ee7151','#a66fed']
            # Wykonuje blok, gdy key == 'bdot'. Tworzy listę dla swatches.
            else:swatches=[p[0] for p in point_legend] if point_legend else ['#9eb2c4']+local.style['colors'] if local.style else [local.color]
            # Wariant alternatywny. Zapisuje wynik w swatches. Wybiera pierwszą wartość, gdy zachodzi point_legend, w przeciwnym razie drugą.
            for i,label in enumerate(labels):
            # Pobiera kolejno elementy z enumerate(labels) i podstawia pod (i, label).
                icon=ImageTk.PhotoImage(Image.new('RGB',(14,14),swatches[min(i,len(swatches)-1)]))
                # Zapisuje wynik w icon. Przygotowuje obraz do wyświetlenia przez Tk.
                self.legend_icons.append(icon);tree.insert(key,'end',text=label,image=icon)
                # Dopisuje element na końcu listy. Wywołuje tree.insert z podanymi argumentami.
            if key=='bdot':
            # Wykonuje blok, gdy key == 'bdot'.
                for name in reversed(self.bdot_order):
                # Pobiera kolejno elementy z reversed(self.bdot_order) i podstawia pod name.
                    node='bdot:'+name
                    # Zapisuje wynik w node. Oblicza 'bdot:' + name.
                    tree.insert(key,'end',iid=node,text=('☑ ' if name in self.bdot_selected else '☐ ')+code_label(name,not self.simple_mode),open=False)
                    # Wywołuje tree.insert z podanymi argumentami.
                    kind=self.bdot_kinds.get(name,'polygon');color={'polygon':'#f8c656','line':'#ee7151','point':'#a66fed'}.get(kind,'#ffffff')
                    # Zapisuje wynik w kind. Odczytuje wartość z obiektu. W słowniku drugi argument jest wartością zastępczą. Zapisuje wynik w color. Odczytuje wartość z obiektu. W słowniku drugi argument jest wartością zastępczą.
                    icon=ImageTk.PhotoImage(Image.new('RGB',(14,14),color));self.legend_icons.append(icon)
                    # Zapisuje wynik w icon. Przygotowuje obraz do wyświetlenia przez Tk. Dopisuje element na końcu listy.
                    tree.insert(node,'end',text={'polygon':'Powierzchnia','line':'Linia','point':'Punkt'}.get(kind,kind),image=icon)
                    # Wywołuje tree.insert z podanymi argumentami.
        tree.insert('','end',iid='background',text='Podkład: '+self.background_var.get(),open=True)
        # Wywołuje tree.insert z podanymi argumentami.
        tree.insert('background','end',text=self.osm_tiles.attribution)
        # Wywołuje tree.insert z podanymi argumentami.

    # [NAUKA] Funkcja chosen_layer grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.layer_tree.selection, key.startswith, self.layer_tree.parent.
    def chosen_layer(self):
    # Definiuje funkcję chosen_layer. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        selected=self.layer_tree.selection()
        # Zapisuje wynik w selected. Wywołuje self.layer_tree.selection z podanymi argumentami.
        if not selected:return None
        # Wchodzi do bloku, jeśli selected jest fałszywe lub puste. Kończy funkcję i zwraca None.
        key=selected[0]
        # Zapisuje wynik w key. Pobiera element lub fragment z selected według indeksu lub klucza.
        if key.startswith('bdot:'):return key
        # Wykonuje blok, gdy key.startswith('bdot:'). Kończy funkcję i zwraca key.
        return self.layer_tree.parent(key) or key
        # Kończy funkcję i zwraca self.layer_tree.parent(key) or key.

    # [NAUKA] Funkcja move_layer grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, delta. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.chosen_layer, self.layer_order.index, max, self.changed, self.layer_tree.selection_set.
    #
    # [BLOK FUNKCJI — PROSTYM JĘZYKIEM]
    # PO CO: Zmiana kolejności rysowania warstw.
    # JAK DZIAŁA: Odczytuje wybraną warstwę i przesuwa ją o pozycję wskazaną przez delta. Następnie
    # odświeża układ i mapę.
    # EFEKT / CO POWIEDZIEĆ PROWADZĄCEMU: Zmienia widoczny efekt nakładania warstw; nie zmienia
    # współrzędnych obiektów.
    def move_layer(self,delta):
    # Definiuje funkcję move_layer. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        key=self.chosen_layer()
        # Zapisuje wynik w key. Wywołuje self.chosen_layer z podanymi argumentami.
        if key and key.startswith('bdot:'):
        # Wykonuje blok, gdy key and key.startswith('bdot:').
            name=key.split(':',1)[1];selected=list(self.bdot_order)
            # Zapisuje wynik w name. Pobiera element lub fragment z key.split(':', 1) według indeksu lub klucza. Zapisuje wynik w selected. Wywołuje list z podanymi argumentami.
            i=selected.index(name);j=max(0,min(len(selected)-1,i+delta));other=selected[j]
            # Zapisuje wynik w i. Wywołuje selected.index z podanymi argumentami. Zapisuje wynik w j. Wybiera największą wartość. Zapisuje wynik w other. Pobiera element lub fragment z selected według indeksu lub klucza.
            a,b=self.bdot_order.index(name),self.bdot_order.index(other)
            # Tworzy krotkę dla (a, b).
            self.bdot_order[a],self.bdot_order[b]=self.bdot_order[b],self.bdot_order[a]
            # Tworzy krotkę dla (self.bdot_order[a], self.bdot_order[b]).
            self.changed();self.layer_tree.selection_set(key);return
            # Wywołuje self.changed z podanymi argumentami. Wywołuje self.layer_tree.selection_set z podanymi argumentami. Kończy funkcję bez wartości wyniku (None).
        if key not in self.layer_order:return
        # Wykonuje blok, gdy key not in self.layer_order. Kończy funkcję bez wartości wyniku (None).
        i=self.layer_order.index(key);j=max(0,min(len(self.layer_order)-1,i+delta))
        # Zapisuje wynik w i. Wywołuje self.layer_order.index z podanymi argumentami. Zapisuje wynik w j. Wybiera największą wartość.
        self.layer_order[i],self.layer_order[j]=self.layer_order[j],self.layer_order[i]
        # Tworzy krotkę dla (self.layer_order[i], self.layer_order[j]).
        self.changed();self.layer_tree.selection_set(key)
        # Wywołuje self.changed z podanymi argumentami. Wywołuje self.layer_tree.selection_set z podanymi argumentami.

    # [NAUKA] Funkcja toggle_layer grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.chosen_layer, self.changed, key.startswith, self.sync_quick_layers, self._invalidate_bdot.
    def toggle_layer(self):
    # Definiuje funkcję toggle_layer. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        key=self.chosen_layer()
        # Zapisuje wynik w key. Wywołuje self.chosen_layer z podanymi argumentami.
        if key and key.startswith('bdot:'):
        # Wykonuje blok, gdy key and key.startswith('bdot:').
            name=key.split(':',1)[1]
            # Zapisuje wynik w name. Pobiera element lub fragment z key.split(':', 1) według indeksu lub klucza.
            if name in self.bdot_selected:self.bdot_selected.discard(name)
            # Wykonuje blok, gdy name in self.bdot_selected. Wywołuje self.bdot_selected.discard z podanymi argumentami.
            else:self.bdot_selected.add(name)
            # Wariant alternatywny. Wywołuje self.bdot_selected.add z podanymi argumentami.
            self.sync_quick_layers();self._invalidate_bdot()
            # Wywołuje self.sync_quick_layers z podanymi argumentami. Wywołuje self._invalidate_bdot z podanymi argumentami.
        elif key=='h3':self.show_h3.set(not self.show_h3.get())
        # Wykonuje blok, gdy key == 'h3'. Ustawia wartość lub stan wskazanego obiektu.
        elif key=='bdot':self.bdot_var.set(not self.bdot_var.get());self._on_bdot_changed()
        # Wykonuje blok, gdy key == 'bdot'. Ustawia wartość lub stan wskazanego obiektu. Wywołuje self._on_bdot_changed z podanymi argumentami.
        elif key=='background':self.osm_var.set(not self.osm_var.get());self._on_osm_changed()
        # Wykonuje blok, gdy key == 'background'. Ustawia wartość lub stan wskazanego obiektu. Wywołuje self._on_osm_changed z podanymi argumentami.
        elif key in self.local_layers:self.local_layers[key].visible=not self.local_layers[key].visible
        # Wykonuje blok, gdy key in self.local_layers. Zapisuje wynik w self.local_layers[key].visible.
        self.changed()
        # Wywołuje self.changed z podanymi argumentami.

    # [NAUKA] Buduje okno narzędzia style_dialog i wiąże jego kontrolki z funkcjami obsługi.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.modal, self.layer_choices, self.text, tk.StringVar, ttk.Combobox.
    #
    # [BLOK FUNKCJI — PROSTYM JĘZYKIEM]
    # PO CO: Okno do ustawiania sposobu kolorowania danych.
    # JAK DZIAŁA: Użytkownik wybiera warstwę lub metrykę, zakres wartości i kolory. Funkcje zdefiniowane
    # wewnątrz obsługują przyciski i zatwierdzenie.
    # EFEKT / CO POWIEDZIEĆ PROWADZĄCEMU: Zmienia prezentację wyników. Sama zmiana koloru nie zmienia
    # obliczonego wskaźnika IOP.
    def style_dialog(self):
    # Definiuje funkcję style_dialog. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        win=self.modal('Styl — zakres wartości i kolory','650x650');choices=self.layer_choices()
        # Zapisuje wynik w win. Wywołuje self.modal z podanymi argumentami. Zapisuje wynik w choices. Wywołuje self.layer_choices z podanymi argumentami.
        self.text(win,'Wybierz warstwę. Zakres wpływa tylko na prezentację, nie zmienia wartości analizy.')
        # Wywołuje self.text z podanymi argumentami.
        target=tk.StringVar(value=next(iter(choices)));ttk.Combobox(win,textvariable=target,values=list(choices),state='readonly').pack(fill='x',padx=14)
        # Zapisuje wynik w target. Tworzy zmienną tekstową synchronizowaną z kontrolką Tk. Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        field=tk.StringVar();fieldbox=ttk.Combobox(win,textvariable=field,state='readonly');fieldbox.pack(fill='x',padx=14,pady=8)
        # Zapisuje wynik w field. Tworzy zmienną tekstową synchronizowaną z kontrolką Tk. Zapisuje wynik w fieldbox. Wywołuje ttk.Combobox z podanymi argumentami. Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        values=[tk.StringVar(value=x) for x in ('-1','0','1')]
        # Zapisuje wynik w values. Przetwarza elementy w pętli zapisanej wewnątrz wyrażenia. Warunek if ogranicza wybór, jeśli występuje.
        for title,var in zip(('Minimum','Wartość środkowa','Maksimum'),values):
        # Pobiera kolejno elementy z zip(('Minimum', 'Wartość środkowa', 'Maksimum'), values) i podstawia pod (title, var).
            self.text(win,title);ttk.Entry(win,textvariable=var).pack(fill='x',padx=14)
            # Wywołuje self.text z podanymi argumentami. Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        colors=['#d73027','#ffffff','#1a9850'];buttons=[]
        # Tworzy listę dla colors. Tworzy listę dla buttons.
        # [NAUKA] Funkcja pick grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Wejście: i.
        # Ważne wywołania w tym bloku: colorchooser.askcolor, buttons[i].configure.
        def pick(i):
        # Definiuje funkcję pick. Ciało wykona się przy wywołaniu.
            color=colorchooser.askcolor(colors[i],parent=win)[1]
            # Zapisuje wynik w color. Pobiera element lub fragment z colorchooser.askcolor(colors[i], parent=win) według indeksu lub klucza.
            if color:colors[i]=color;buttons[i].configure(text=color)
            # Wykonuje blok, gdy color. Zapisuje wynik w colors[i].  Zmienia właściwości istniejącego elementu.
        row=tk.Frame(win,bg=win.cget('bg'));row.pack(fill='x',padx=14,pady=12)
        # Zapisuje wynik w row. Grupuje elementy interfejsu w jednym kontenerze. Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        for i in range(3):
        # Pobiera kolejno elementy z range(3) i podstawia pod i.
            b=ttk.Button(row,text=colors[i],command=lambda j=i:pick(j));b.pack(side='left',expand=True,fill='x');buttons.append(b)
            # Zapisuje wynik w b. Tworzy przycisk. command wskazuje działanie po kliknięciu. Układa element względem krawędzi rodzica. fill określa kierunek rozciągania. Dopisuje element na końcu listy.
        # [NAUKA] Funkcja load grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Ważne wywołania w tym bloku: zip, target.get, field.set, self.styles.get, b.configure.
        def load(*_):
        # Definiuje funkcję load. Ciało wykona się przy wywołaniu.
            key=choices[target.get()]
            # Zapisuje wynik w key. Pobiera element lub fragment z choices według indeksu lub klucza.
            if key=='h3':
            # Wykonuje blok, gdy key == 'h3'.
                fieldbox['values']=[self.active_metric or 'iop_offroad'];field.set(self.active_metric or 'iop_offroad');st=self.styles.get(field.get())
                # Tworzy listę dla fieldbox['values']. Ustawia wartość lub stan wskazanego obiektu. Zapisuje wynik w st. Odczytuje wartość z obiektu. W słowniku drugi argument jest wartością zastępczą.
            else:
            # Wariant alternatywny.
                local=self.local_layers[key];fieldbox['values']=['Jednolity kolor']+local.fields;field.set('Jednolity kolor');st=local.style
                # Zapisuje wynik w local. Pobiera element lub fragment z self.local_layers według indeksu lub klucza. Zapisuje wynik w fieldbox['values']. Oblicza ['Jednolity kolor'] + local.fields. Ustawia wartość lub stan wskazanego obiektu. Zapisuje wynik w st.
            if st:
            # Wykonuje blok, gdy st.
                field.set(st.get('field',field.get()))
                # Ustawia wartość lub stan wskazanego obiektu.
                for var,val in zip(values,(st['min'],st['mid'],st['max'])):var.set(str(val))
                # Pobiera kolejno elementy z zip(values, (st['min'], st['mid'], st['max'])) i podstawia pod (var, val). Ustawia wartość lub stan wskazanego obiektu.
                colors[:]=st['colors']
                # Zapisuje wynik w colors[:]. Pobiera element lub fragment z st według indeksu lub klucza.
            for b,c in zip(buttons,colors):b.configure(text=c)
            # Pobiera kolejno elementy z zip(buttons, colors) i podstawia pod (b, c). Zmienia właściwości istniejącego elementu.
        target.trace_add('write',load);load()
        # Wywołuje target.trace_add z podanymi argumentami. Wywołuje load z podanymi argumentami.
        # [NAUKA] Zapisuje wagi i wyniki IOP v1 dla trzech siatek. Zatwierdza transakcję dopiero po kontrolach wyników.
        # Ważne wywołania w tym bloku: self.changed, win.destroy, target.get, dict, messagebox.showerror.
        def apply():
        # Zapisuje wagi i wyniki IOP v1 dla trzech siatek. Zatwierdza transakcję dopiero po kontrolach wyników.
            try:
            # Rozpoczyna operacje, których błędy przechwyci except.
                key=choices[target.get()]
                # Zapisuje wynik w key. Pobiera element lub fragment z choices według indeksu lub klucza.
                if key!='h3' and field.get()=='Jednolity kolor':
                # Wykonuje blok, gdy key != 'h3' and field.get() == 'Jednolity kolor'.
                    self.local_layers[key].color=colors[0];self.local_layers[key].style=None
                    # Zapisuje wynik w self.local_layers[key].color. Pobiera element lub fragment z colors według indeksu lub klucza. Ustawia self.local_layers[key].style na brak wartości (None).
                else:
                # Wariant alternatywny.
                    lo,mid,hi=[float(v.get().replace(',','.')) for v in values]
                    # Zapisuje wynik w (lo, mid, hi). Przetwarza elementy w pętli zapisanej wewnątrz wyrażenia. Warunek if ogranicza wybór, jeśli występuje.
                    if not all(map(math.isfinite,(lo,mid,hi))) or not lo<mid<hi:raise ValueError('Wymagane: minimum < środek < maksimum.')
                    # Wykonuje blok, gdy not all(map(math.isfinite, (lo, mid, hi))) or not lo < mid < hi. Zgłasza wyjątek i przerywa normalny przebieg.
                    st=dict(min=lo,mid=mid,max=hi,colors=list(colors),field=field.get())
                    # Zapisuje wynik w st. Wywołuje dict z podanymi argumentami.
                    if key=='h3':self.styles[self.active_metric]=st
                    # Wykonuje blok, gdy key == 'h3'. Zapisuje wynik w self.styles[self.active_metric].
                    else:
                    # Wariant alternatywny.
                        numeric=False
                        # Ustawia numeric na wartość logiczną False.
                        for feature in self.local_layers[key].features:
                        # Pobiera kolejno elementy z self.local_layers[key].features i podstawia pod feature.
                            try:numeric=math.isfinite(float(feature.attributes.get(field.get())))
                            # Rozpoczyna operacje, których błędy przechwyci except. Zapisuje wynik w numeric. Wywołuje math.isfinite z podanymi argumentami.
                            except (ValueError,TypeError):continue
                            # Obsługuje wyjątek (ValueError, TypeError). Pomija resztę tej iteracji i przechodzi do następnej.
                            if numeric:break
                            # Wykonuje blok, gdy numeric. Wychodzi z najbliższej pętli.
                        if not numeric:raise ValueError('Wybrane pole nie zawiera wartości liczbowych. Wybierz inne pole lub jednolity kolor.')
                        # Wchodzi do bloku, jeśli numeric jest fałszywe lub puste. Zgłasza wyjątek i przerywa normalny przebieg.
                        self.local_layers[key].style=st
                        # Zapisuje wynik w self.local_layers[key].style.
                self.changed();win.destroy()
                # Wywołuje self.changed z podanymi argumentami. Usuwa element razem z jego dziećmi.
            except ValueError as exc:messagebox.showerror('Styl',str(exc),parent=win)
            # Obsługuje wyjątek ValueError. Wywołuje messagebox.showerror z podanymi argumentami.
        self.button(win,'Zastosuj styl',apply)
        # Wywołuje self.button z podanymi argumentami.
        # [NAUKA] Funkcja reset grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Ważne wywołania w tym bloku: self.changed, win.destroy, target.get, self.styles.pop.
        def reset():
        # Definiuje funkcję reset. Ciało wykona się przy wywołaniu.
            key=choices[target.get()]
            # Zapisuje wynik w key. Pobiera element lub fragment z choices według indeksu lub klucza.
            if key=='h3':self.styles.pop(self.active_metric,None)
            # Wykonuje blok, gdy key == 'h3'. Wywołuje self.styles.pop z podanymi argumentami.
            else:self.local_layers[key].style=None
            # Wariant alternatywny. Ustawia self.local_layers[key].style na brak wartości (None).
            self.changed();win.destroy()
            # Wywołuje self.changed z podanymi argumentami. Usuwa element razem z jego dziećmi.
        self.button(win,'Przywróć styl domyślny',reset)
        # Wywołuje self.button z podanymi argumentami.
        self.button(win,'Kolor, wielkość i symbol punktów…',lambda:(win.destroy(),self.point_style_dialog()))
        # Wywołuje self.button z podanymi argumentami.

    # [NAUKA] Pozwala wybrać kolor, rozmiar i symbol punktów całej warstwy albo wskazanego punktu.
    # Wejście: self, layer_key. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.root.grab_current, self.modal, win.bind, self.text, tk.StringVar.
    #
    # [BLOK FUNKCJI — PROSTYM JĘZYKIEM]
    # PO CO: Ustawienie wyglądu własnych punktów.
    # JAK DZIAŁA: Pozwala wybrać warstwę lub zaznaczony punkt, kolor, wielkość i symbol. Po zatwierdzeniu
    # aktualizuje odpowiednie atrybuty i zleca przerysowanie.
    # EFEKT / CO POWIEDZIEĆ PROWADZĄCEMU: Zmienia wygląd i oznacza edytowaną warstwę jako wymagającą
    # zapisu. Nie przesuwa punktu.
    def point_style_dialog(self,layer_key=None):
    # Definiuje funkcję point_style_dialog. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        layers={layer.name+' ['+key[-5:]+']':key for key,layer in self.local_layers.items()
        # Zapisuje wynik w layers. Przetwarza elementy w pętli zapisanej wewnątrz wyrażenia. Warunek if ogranicza wybór, jeśli występuje.
                if layer.editable or layer.features and all(f.geometry['type'] in ('Point','MultiPoint') for f in layer.features)}
                # Dalsza część wyrażenia lub tekstu w point_style_dialog.
        if not layers:
        # Wchodzi do bloku, jeśli layers jest fałszywe lub puste.
            messagebox.showinfo('Styl punktów','Najpierw utwórz lub wczytaj warstwę punktową.');return
            # Wywołuje messagebox.showinfo z podanymi argumentami. Kończy funkcję bez wartości wyniku (None).
        parent_modal=self.root.grab_current()
        # Zapisuje wynik w parent_modal. Wywołuje self.root.grab_current z podanymi argumentami.
        win=self.modal('Styl punktów — kolor, wielkość i symbol','600x550')
        # Zapisuje wynik w win. Wywołuje self.modal z podanymi argumentami.
        # [NAUKA] Funkcja restore_grab grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Wejście: event.
        # Ważne wywołania w tym bloku: parent_modal.winfo_exists, parent_modal.grab_set, parent_modal.state.
        def restore_grab(event):
        # Definiuje funkcję restore_grab. Ciało wykona się przy wywołaniu.
            if event.widget is win and parent_modal and parent_modal.winfo_exists() and parent_modal.state()!='withdrawn':parent_modal.grab_set()
            # Wykonuje blok, gdy event.widget is win and parent_modal and parent_modal.winfo_exists() and (parent_modal.state() . Wywołuje parent_modal.grab_set z podanymi argumentami.
        win.bind('<Destroy>',restore_grab)
        # Łączy zdarzenie z funkcją obsługi. Tk poda jej obiekt zdarzenia.
        self.text(win,'Zmień całą warstwę albo pojedynczy punkt zaznaczony wcześniej na mapie. Rozmiar podany jest w pikselach.')
        # Wywołuje self.text z podanymi argumentami.
        selected_key=layer_key or (self.local_selected[0] if self.local_selected else next(iter(layers.values())))
        # Zapisuje wynik w selected_key.
        choice=tk.StringVar(value=next((name for name,key in layers.items() if key==selected_key),next(iter(layers))))
        # Zapisuje wynik w choice. Tworzy zmienną tekstową synchronizowaną z kontrolką Tk.
        ttk.Combobox(win,textvariable=choice,values=list(layers),state='readonly').pack(fill='x',padx=14,pady=5)
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        scope=tk.StringVar(value='Cała warstwa')
        # Zapisuje wynik w scope. Tworzy zmienną tekstową synchronizowaną z kontrolką Tk.
        scope_box=ttk.Combobox(win,textvariable=scope,state='readonly');scope_box.pack(fill='x',padx=14,pady=5)
        # Zapisuje wynik w scope_box. Wywołuje ttk.Combobox z podanymi argumentami. Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        symbols={'Koło':'circle','Kwadrat':'square','Trójkąt':'triangle','Romb':'diamond','Krzyż':'cross'}
        # Tworzy słownik dla symbols.
        symbol=tk.StringVar(value='Koło');ttk.Combobox(win,textvariable=symbol,values=list(symbols),state='readonly').pack(fill='x',padx=14,pady=6)
        # Zapisuje wynik w symbol. Tworzy zmienną tekstową synchronizowaną z kontrolką Tk. Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        color=tk.StringVar(value='#e83e8c');diameter=tk.DoubleVar(value=10)
        # Zapisuje wynik w color. Tworzy zmienną tekstową synchronizowaną z kontrolką Tk. Zapisuje wynik w diameter. Wywołuje tk.DoubleVar z podanymi argumentami.
        size_label=self.text(win,'Wielkość: 10 px')
        # Zapisuje wynik w size_label. Wywołuje self.text z podanymi argumentami.
        ttk.Scale(win,from_=4,to=48,variable=diameter).pack(fill='x',padx=18,pady=8)
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        preview=tk.Canvas(win,height=100,bg='#263847',highlightthickness=0);preview.pack(fill='x',padx=14,pady=8)
        # Zapisuje wynik w preview. Wywołuje tk.Canvas z podanymi argumentami. Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        # [NAUKA] Funkcja repaint grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Ważne wywołania w tym bloku: int, size_label.configure, Image.new, draw_point, ImageTk.PhotoImage.
        def repaint(*_):
        # Definiuje funkcję repaint. Ciało wykona się przy wywołaniu.
            size=int(round(diameter.get()));size_label.configure(text=f'Wielkość: {size} px')
            # Zapisuje wynik w size. Zamienia wartość na liczbę całkowitą. Zmienia właściwości istniejącego elementu.
            image=Image.new('RGBA',(130,90),'#263847');draw_point(ImageDraw.Draw(image),65,45,color.get(),size,symbols[symbol.get()])
            # Zapisuje wynik w image. Wywołuje Image.new z podanymi argumentami. Wywołuje draw_point z podanymi argumentami.
            preview.image=ImageTk.PhotoImage(image);preview.delete('all');preview.create_image(280,50,image=preview.image)
            # Zapisuje wynik w preview.image. Przygotowuje obraz do wyświetlenia przez Tk. Wywołuje preview.delete z podanymi argumentami. Umieszcza obraz na płótnie Tk.
        # [NAUKA] Funkcja choose_color grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Ważne wywołania w tym bloku: colorchooser.askcolor, color.set, color.get.
        def choose_color():
        # Definiuje funkcję choose_color. Ciało wykona się przy wywołaniu.
            result=colorchooser.askcolor(color.get(),parent=win)[1]
            # Zapisuje wynik w result. Pobiera element lub fragment z colorchooser.askcolor(color.get(), parent=win) według indeksu lub klucza.
            if result:color.set(result)
            # Wykonuje blok, gdy result. Ustawia wartość lub stan wskazanego obiektu.
        self.button(win,'Wybierz kolor…',choose_color)
        # Wywołuje self.button z podanymi argumentami.
        # [NAUKA] Funkcja load grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Ważne wywołania w tym bloku: point_style, color.set, diameter.set, symbol.set, repaint.
        def load(*_):
        # Definiuje funkcję load. Ciało wykona się przy wywołaniu.
            key=layers[choice.get()];layer=self.local_layers[key]
            # Zapisuje wynik w key. Pobiera element lub fragment z layers według indeksu lub klucza. Zapisuje wynik w layer. Pobiera element lub fragment z self.local_layers według indeksu lub klucza.
            options=['Cała warstwa']
            # Tworzy listę dla options.
            if self.local_selected and self.local_selected[0]==key and self.local_selected[1]<len(layer.features):options.append('Zaznaczony punkt')
            # Wykonuje blok, gdy self.local_selected and self.local_selected[0] == key and (self.local_selected[1] < len(layer.f. Dopisuje element na końcu listy.
            scope_box['values']=options
            # Zapisuje wynik w scope_box['values'].
            if scope.get() not in options:scope.set('Cała warstwa')
            # Wykonuje blok, gdy scope.get() not in options. Ustawia wartość lub stan wskazanego obiektu.
            feature=layer.features[self.local_selected[1]] if scope.get()=='Zaznaczony punkt' else LocalFeature({}, {}, ())
            # Zapisuje wynik w feature. Wybiera pierwszą wartość, gdy zachodzi scope.get() == 'Zaznaczony punkt', w przeciwnym razie drugą.
            c,size,shape=point_style(feature,layer.color,layer.point_size,layer.point_symbol)
            # Zapisuje wynik w (c, size, shape). Wywołuje point_style z podanymi argumentami.
            color.set(c);diameter.set(size);symbol.set(next(name for name,value in symbols.items() if value==shape));repaint()
            # Ustawia wartość lub stan wskazanego obiektu. Ustawia wartość lub stan wskazanego obiektu. Ustawia wartość lub stan wskazanego obiektu. Wywołuje repaint z podanymi argumentami.
        choice.trace_add('write',load);scope.trace_add('write',load)
        # Wywołuje choice.trace_add z podanymi argumentami. Wywołuje scope.trace_add z podanymi argumentami.
        for var in (diameter,color,symbol):var.trace_add('write',repaint)
        # Pobiera kolejno elementy z (diameter, color, symbol) i podstawia pod var. Wywołuje var.trace_add z podanymi argumentami.
        if self.local_selected and self.local_selected[0]==selected_key:scope.set('Zaznaczony punkt')
        # Wykonuje blok, gdy self.local_selected and self.local_selected[0] == selected_key. Ustawia wartość lub stan wskazanego obiektu.
        load()
        # Wywołuje load z podanymi argumentami.
        # [NAUKA] Zapisuje wagi i wyniki IOP v1 dla trzech siatek. Zatwierdza transakcję dopiero po kontrolach wyników.
        # Ważne wywołania w tym bloku: int, self.changed, win.destroy, choice.get, round.
        def apply():
        # Zapisuje wagi i wyniki IOP v1 dla trzech siatek. Zatwierdza transakcję dopiero po kontrolach wyników.
            key=layers[choice.get()];layer=self.local_layers[key];size=int(round(diameter.get()));shape=symbols[symbol.get()]
            # Zapisuje wynik w key. Pobiera element lub fragment z layers według indeksu lub klucza. Zapisuje wynik w layer. Pobiera element lub fragment z self.local_layers według indeksu lub klucza. Zapisuje wynik w size. Zamienia wartość na liczbę całkowitą. Zapisuje wynik w shape. Pobiera element lub fragment z symbols według indeksu lub klucza.
            if scope.get()=='Zaznaczony punkt':
            # Wykonuje blok, gdy scope.get() == 'Zaznaczony punkt'.
                if not self.local_selected or self.local_selected[0]!=key or self.local_selected[1]>=len(layer.features):return
                # Wykonuje blok, gdy not self.local_selected or self.local_selected[0] != key or self.local_selected[1] >= len(layer. Kończy funkcję bez wartości wyniku (None).
                indices=[self.local_selected[1]]
                # Tworzy listę dla indices.
            else:
            # Wariant alternatywny.
                indices=range(len(layer.features));layer.color=color.get();layer.point_size=size;layer.point_symbol=shape;layer.style=None
                # Zapisuje wynik w indices. Wywołuje range z podanymi argumentami. Zapisuje wynik w layer.color. Odczytuje wartość z obiektu. W słowniku drugi argument jest wartością zastępczą. Zapisuje wynik w layer.point_size.  Zapisuje wynik w layer.point_symbol.  Ustawia layer.style na brak wartości (None).
            for i in indices:
            # Pobiera kolejno elementy z indices i podstawia pod i.
                f=layer.features[i];attrs=dict(f.attributes,ps_color=color.get(),ps_size=size,ps_symbol=shape)
                # Zapisuje wynik w f. Pobiera element lub fragment z layer.features według indeksu lub klucza. Zapisuje wynik w attrs. Wywołuje dict z podanymi argumentami.
                layer.features[i]=replace(f,attributes=attrs)
                # Zapisuje wynik w layer.features[i]. Wywołuje replace z podanymi argumentami.
            for field in ('ps_color','ps_size','ps_symbol'):
            # Pobiera kolejno elementy z ('ps_color', 'ps_size', 'ps_symbol') i podstawia pod field.
                if field not in layer.fields:layer.fields.append(field)
                # Wykonuje blok, gdy field not in layer.fields. Dopisuje element na końcu listy.
            layer.revision+=1
            # Aktualizuje layer.revision z użyciem poprzedniej wartości i 1.
            if layer.editable:layer.dirty=True
            # Wykonuje blok, gdy layer.editable. Ustawia layer.dirty na wartość logiczną True.
            self.changed();win.destroy()
            # Wywołuje self.changed z podanymi argumentami. Usuwa element razem z jego dziećmi.
        self.button(win,'Zastosuj styl punktów',apply)
        # Wywołuje self.button z podanymi argumentami.

    # [NAUKA] Buduje okno narzędzia import_dialog i wiąże jego kontrolki z funkcjami obsługi.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.modal, self.text, tk.StringVar, ttk.Entry(win, textvariable=path).pack, self.button.
    #
    # [BLOK FUNKCJI — PROSTYM JĘZYKIEM]
    # PO CO: Wczytanie własnej warstwy SHP z dysku.
    # JAK DZIAŁA: Okno pozwala wskazać plik, kodowanie i w razie potrzeby układ współrzędnych. Odczyt
    # wykonywany jest w tle. Gotowa warstwa trafia do listy lokalnych warstw.
    # EFEKT / CO POWIEDZIEĆ PROWADZĄCEMU: Obiekty pojawiają się w aplikacji. Nie jest to import do tabel
    # PostGIS.
    def import_dialog(self):
    # Definiuje funkcję import_dialog. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        win=self.modal('Wczytaj warstwę SHP','650x390')
        # Zapisuje wynik w win. Wywołuje self.modal z podanymi argumentami.
        self.text(win,'Wybierz SHP. Pliki .dbf, .shx oraz .prj powinny znajdować się w tym samym folderze.')
        # Wywołuje self.text z podanymi argumentami.
        path=tk.StringVar();ttk.Entry(win,textvariable=path).pack(fill='x',padx=14)
        # Zapisuje wynik w path. Tworzy zmienną tekstową synchronizowaną z kontrolką Tk. Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        # [NAUKA] Funkcja browse grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Ważne wywołania w tym bloku: filedialog.askopenfilename, path.set.
        def browse():
        # Definiuje funkcję browse. Ciało wykona się przy wywołaniu.
            value=filedialog.askopenfilename(parent=win,filetypes=[('Shapefile','*.shp')])
            # Zapisuje wynik w value. Wywołuje filedialog.askopenfilename z podanymi argumentami.
            if value:path.set(value)
            # Wykonuje blok, gdy value. Ustawia wartość lub stan wskazanego obiektu.
        self.button(win,'Przeglądaj pliki i foldery…',browse)
        # Wywołuje self.button z podanymi argumentami.
        self.text(win,'Układ źródłowy tylko gdy brak .prj (np. EPSG:2180):')
        # Wywołuje self.text z podanymi argumentami.
        crs=tk.StringVar();ttk.Entry(win,textvariable=crs).pack(fill='x',padx=14)
        # Zapisuje wynik w crs. Tworzy zmienną tekstową synchronizowaną z kontrolką Tk. Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        self.text(win,'Kodowanie DBF, gdy brak pliku .cpg:')
        # Wywołuje self.text z podanymi argumentami.
        encoding=tk.StringVar(value='utf-8');ttk.Combobox(win,textvariable=encoding,values=['utf-8','cp1250','cp1252'],state='readonly').pack(fill='x',padx=14)
        # Zapisuje wynik w encoding. Tworzy zmienną tekstową synchronizowaną z kontrolką Tk. Wywołuje ttk.Combobox(win, textvariable=encoding, values=['utf-8', 'cp1250', 'cp1252'], state='readonly' z podanymi argumentami.
        # [NAUKA] Funkcja load grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Ważne wywołania w tym bloku: btn.configure, self._set_status, self.run_job, path.get, crs.get.
        def load():
        # Definiuje funkcję load. Ciało wykona się przy wywołaniu.
            file,epsg,enc=path.get(),crs.get(),encoding.get()
            # Tworzy krotkę dla (file, epsg, enc).
            if not file:return
            # Wchodzi do bloku, jeśli file jest fałszywe lub puste. Kończy funkcję bez wartości wyniku (None).
            btn.configure(state='disabled');self._set_status('Wczytywanie SHP w tle…')
            # Zmienia właściwości istniejącego elementu. Wywołuje self._set_status z podanymi argumentami.
            # [NAUKA] Funkcja done grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
            # Wejście: layer.
            # Ważne wywołania w tym bloku: self.layer_order.append, self.changed, self.zoom_bounds, win.destroy.
            def done(layer):
            # Definiuje funkcję done. Ciało wykona się przy wywołaniu.
                self.local_layers[layer.key]=layer;self.layer_order.append(layer.key);self.changed();self.zoom_bounds(layer.bounds);win.destroy()
                # Zapisuje wynik w self.local_layers[layer.key].  Dopisuje element na końcu listy. Wywołuje self.changed z podanymi argumentami. Wywołuje self.zoom_bounds z podanymi argumentami. Usuwa element razem z jego dziećmi.
            # [NAUKA] Funkcja work grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
            # Ważne wywołania w tym bloku: read_shp, self.extra_queue.put, btn.configure.
            def work():
            # Definiuje funkcję work. Ciało wykona się przy wywołaniu.
                try:return read_shp(file,epsg,enc)
                # Rozpoczyna operacje, których błędy przechwyci except. Kończy funkcję i zwraca read_shp(file, epsg, enc). Czyta obiekty i atrybuty warstwy Shapefile.
                except Exception:
                # Obsługuje wyjątek Exception.
                    self.extra_queue.put((lambda _:btn.configure(state='normal'),None,None,win));raise
                    # Dodaje wiadomość do kolejki do późniejszego odebrania. Zgłasza wyjątek i przerywa normalny przebieg.
            self.run_job(work,done,win)
            # Wywołuje self.run_job z podanymi argumentami.
        btn=self.button(win,'Wczytaj warstwę',load)
        # Zapisuje wynik w btn. Wywołuje self.button z podanymi argumentami.

    # [NAUKA] Funkcja zoom_bounds grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, bounds. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self._canvas_size, min, self.preview, self.schedule_render, self._schedule_bdot.
    def zoom_bounds(self,bounds):
    # Definiuje funkcję zoom_bounds. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        if not bounds:return
        # Wchodzi do bloku, jeśli bounds jest fałszywe lub puste. Kończy funkcję bez wartości wyniku (None).
        a,b,c,d=bounds;w,h=self._canvas_size();self.center=((a+c)/2,(b+d)/2)
        # Zapisuje wynik w (a, b, c, d).  Zapisuje wynik w (w, h). Wywołuje self._canvas_size z podanymi argumentami. Tworzy krotkę dla self.center.
        self.scale=min(25,w/max(100,(c-a)*1.3),h/max(100,(d-b)*1.3));self.zoom_goal=None
        # Zapisuje wynik w self.scale. Wybiera najmniejszą wartość. Ustawia self.zoom_goal na brak wartości (None).
        self.preview();self.schedule_render(0);self._schedule_bdot(200)
        # Wywołuje self.preview z podanymi argumentami. Zleca ponowne rysowanie mapy z opóźnieniem. Wywołuje self._schedule_bdot z podanymi argumentami.

    # [NAUKA] Buduje okno narzędzia search_dialog i wiąże jego kontrolki z funkcjami obsługi.
    # Wejście: self, zoom. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.modal, self.layer_choices, tk.StringVar, self.text, ttk.Combobox.
    #
    # [BLOK FUNKCJI — PROSTYM JĘZYKIEM]
    # PO CO: Szukanie obiektów po ich atrybutach.
    # JAK DZIAŁA: Wybierasz warstwę, kolumnę i szukany tekst. Funkcja pobiera dopasowania z odpowiedniego
    # źródła i pokazuje listę wyników. Wybór wyniku pozwala przejść do obiektu.
    # EFEKT / CO POWIEDZIEĆ PROWADZĄCEMU: To wyszukiwanie danych wczytanej warstwy, nie internetowe
    # wyszukiwanie adresów.
    def search_dialog(self,zoom=False):
    # Definiuje funkcję search_dialog. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        win=self.modal('Zoom do obiektu' if zoom else 'Wyszukiwanie w atrybutach','850x580')
        # Zapisuje wynik w win. Wywołuje self.modal z podanymi argumentami.
        choices=self.layer_choices();target=tk.StringVar(value=next(iter(choices)))
        # Zapisuje wynik w choices. Wywołuje self.layer_choices z podanymi argumentami. Zapisuje wynik w target. Tworzy zmienną tekstową synchronizowaną z kontrolką Tk.
        self.text(win,'Wybierz warstwę i pole. Wyszukiwanie obejmuje również warstwy SHP. Wyniki można wskazać i przybliżyć.')
        # Wywołuje self.text z podanymi argumentami.
        ttk.Combobox(win,textvariable=target,values=list(choices),state='readonly').pack(fill='x',padx=14)
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        field=tk.StringVar();box=ttk.Combobox(win,textvariable=field,state='readonly');box.pack(fill='x',padx=14,pady=6)
        # Zapisuje wynik w field. Tworzy zmienną tekstową synchronizowaną z kontrolką Tk. Zapisuje wynik w box. Wywołuje ttk.Combobox z podanymi argumentami. Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        query=tk.StringVar();ttk.Entry(win,textvariable=query).pack(fill='x',padx=14,pady=6)
        # Zapisuje wynik w query. Tworzy zmienną tekstową synchronizowaną z kontrolką Tk. Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        results=ttk.Treeview(win,columns=('id','value'),show='headings',height=12)
        # Zapisuje wynik w results. Wywołuje ttk.Treeview z podanymi argumentami.
        results.heading('id',text='Obiekt');results.heading('value',text='Wartość');results.pack(fill='both',expand=True,padx=14)
        # Wywołuje results.heading z podanymi argumentami. Wywołuje results.heading z podanymi argumentami. Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        matches=[];request=[0]
        # Tworzy listę dla matches. Tworzy listę dla request.
        # [NAUKA] Funkcja fields grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Ważne wywołania w tym bloku: results.delete, matches.clear, field.set, target.get, results.get_children.
        def fields(*_):
        # Definiuje funkcję fields. Ciało wykona się przy wywołaniu.
            request[0]+=1;results.delete(*results.get_children());matches.clear();key=choices[target.get()]
            # Aktualizuje request[0] z użyciem poprzedniej wartości i 1. Wywołuje results.delete z podanymi argumentami. Usuwa zawartość kolekcji. Zapisuje wynik w key. Pobiera element lub fragment z choices według indeksu lub klucza.
            names=['h3_id']+list(self.available_metrics) if key=='h3' else self.local_layers[key].fields
            # Zapisuje wynik w names. Wybiera pierwszą wartość, gdy zachodzi key == 'h3', w przeciwnym razie drugą.
            box['values']=names;field.set(names[0] if names else '')
            # Zapisuje wynik w box['values'].  Ustawia wartość lub stan wskazanego obiektu.
        target.trace_add('write',fields);fields()
        # Wywołuje target.trace_add z podanymi argumentami. Wywołuje fields z podanymi argumentami.
        # [NAUKA] Funkcja search grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Ważne wywołania w tym bloku: field.get, query.get().casefold, dict, self.local_layers.get, self.run_job.
        def search():
        # Definiuje funkcję search. Ciało wykona się przy wywołaniu.
            request[0]+=1;version=request[0];key=choices[target.get()];column=field.get();term=query.get().casefold()
            # Aktualizuje request[0] z użyciem poprzedniej wartości i 1. Zapisuje wynik w version. Pobiera element lub fragment z request według indeksu lub klucza. Zapisuje wynik w key. Pobiera element lub fragment z choices według indeksu lub klucza. Zapisuje wynik w column. Odczytuje wartość z obiektu. W słowniku drugi argument jest wartością zastępczą. Zapisuje wynik w term. Wywołuje query.get().casefold z podanymi argumentami.
            ds=self.current_ds;cfg=dict(self.cfg or {})
            # Zapisuje wynik w ds.  Zapisuje wynik w cfg. Wywołuje dict z podanymi argumentami.
            if key=='h3' and not ds:return
            # Wykonuje blok, gdy key == 'h3' and (not ds). Kończy funkcję bez wartości wyniku (None).
            local=self.local_layers.get(key);local_features=list(local.features) if local else []
            # Zapisuje wynik w local. Odczytuje wartość z obiektu. W słowniku drugi argument jest wartością zastępczą. Zapisuje wynik w local_features. Wybiera pierwszą wartość, gdy zachodzi local, w przeciwnym razie drugą.
            # [NAUKA] Funkcja work grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
            # Ważne wywołania w tym bloku: closing, str(value).casefold, open_db, conn.cursor, cur.execute.
            def work():
            # Definiuje funkcję work. Ciało wykona się przy wywołaniu.
                found=[];total=0
                # Tworzy listę dla found. Ustawia total na 0.
                if key=='h3':
                # Wykonuje blok, gdy key == 'h3'.
                    with closing(open_db(cfg)) as conn:
                    # Otwiera kontekst i zapewnia jego zakończenie także przy błędzie.
                        with conn.cursor() as cur:
                        # Otwiera kontekst i zapewnia jego zakończenie także przy błędzie.
                            cur.execute(sql.SQL('SELECT h3_id,{} FROM grid.{}').format(sql.Identifier(column),sql.Identifier(ds.table)))
                            # Wysyła przygotowane polecenie SQL do PostgreSQL.
                            records=cur.fetchall()
                            # Zapisuje wynik w records. Pobiera wszystkie pozostałe wiersze wyniku SQL.
                    rows=((str(hid),value,ds.lookup[str(hid)].bbox) for hid,value in records if str(hid) in ds.lookup)
                    # Zapisuje wynik w rows. Przetwarza elementy w pętli zapisanej wewnątrz wyrażenia. Warunek if ogranicza wybór, jeśli występuje.
                else:rows=((str(i),f.attributes.get(column,''),f.bbox) for i,f in enumerate(local_features))
                # Wariant alternatywny. Zapisuje wynik w rows. Przetwarza elementy w pętli zapisanej wewnątrz wyrażenia. Warunek if ogranicza wybór, jeśli występuje.
                for hid,value,bounds in rows:
                # Pobiera kolejno elementy z rows i podstawia pod (hid, value, bounds).
                    if term in str(value).casefold():
                    # Wykonuje blok, gdy term in str(value).casefold().
                        total+=1
                        # Aktualizuje total z użyciem poprzedniej wartości i 1.
                        if len(found)<500:found.append((hid,str(value),bounds))
                        # Wykonuje blok, gdy len(found) < 500. Dopisuje element na końcu listy.
                return found,total
                # Kończy funkcję i zwraca (found, total).
            # [NAUKA] Funkcja done grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
            # Wejście: data.
            # Ważne wywołania w tym bloku: results.delete, enumerate, note.configure, results.insert, results.get_children.
            def done(data):
            # Definiuje funkcję done. Ciało wykona się przy wywołaniu.
                if version!=request[0]:return
                # Wykonuje blok, gdy version != request[0]. Kończy funkcję bez wartości wyniku (None).
                matches[:]=data[0];results.delete(*results.get_children())
                # Zapisuje wynik w matches[:]. Pobiera element lub fragment z data według indeksu lub klucza. Wywołuje results.delete z podanymi argumentami.
                for i,(hid,value,_) in enumerate(matches):results.insert('','end',iid=str(i),values=(hid,value))
                # Pobiera kolejno elementy z enumerate(matches) i podstawia pod (i, (hid, value, _)). Wywołuje results.insert z podanymi argumentami.
                note.configure(text=f'Wyników: {data[1]} • wyświetlono {len(matches)}')
                # Zmienia właściwości istniejącego elementu.
            self.run_job(work,done,win)
            # Wywołuje self.run_job z podanymi argumentami.
        self.button(win,'Szukaj',search);note=self.text(win,'')
        # Wywołuje self.button z podanymi argumentami. Zapisuje wynik w note. Wywołuje self.text z podanymi argumentami.
        # [NAUKA] Funkcja focus grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Ważne wywołania w tym bloku: results.selection, self.zoom_bounds, self._selection_outline, win.destroy, int.
        def focus():
        # Definiuje funkcję focus. Ciało wykona się przy wywołaniu.
            selected=results.selection()
            # Zapisuje wynik w selected. Wywołuje results.selection z podanymi argumentami.
            if not selected:return
            # Wchodzi do bloku, jeśli selected jest fałszywe lub puste. Kończy funkcję bez wartości wyniku (None).
            hid,value,bounds=matches[int(selected[0])];self.zoom_bounds(bounds)
            # Zapisuje wynik w (hid, value, bounds). Pobiera element lub fragment z matches według indeksu lub klucza. Wywołuje self.zoom_bounds z podanymi argumentami.
            key=choices[target.get()]
            # Zapisuje wynik w key. Pobiera element lub fragment z choices według indeksu lub klucza.
            if key=='h3':self.selected_id=hid
            # Wykonuje blok, gdy key == 'h3'. Zapisuje wynik w self.selected_id.
            else:self.local_selected=(key,int(hid))
            # Wariant alternatywny. Tworzy krotkę dla self.local_selected.
            self._selection_outline();win.destroy()
            # Wywołuje self._selection_outline z podanymi argumentami. Usuwa element razem z jego dziećmi.
        self.button(win,'Zoom do zaznaczonego obiektu',focus)
        # Wywołuje self.button z podanymi argumentami.
        results.bind('<Double-1>',lambda e:focus())
        # Łączy zdarzenie z funkcją obsługi. Tk poda jej obiekt zdarzenia.
        if zoom:search()
        # Wykonuje blok, gdy zoom. Wywołuje search z podanymi argumentami.

    # [NAUKA] Funkcja start_map_tool grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, win, mode. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: win.grab_release, win.withdraw, self.canvas.configure, self._set_status, self.root.bind.
    def start_map_tool(self,win,mode):
    # Definiuje funkcję start_map_tool. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        self.tool=mode;self.tool_window=win;win.grab_release();win.withdraw()
        # Zapisuje wynik w self.tool.  Zapisuje wynik w self.tool_window.  Wywołuje win.grab_release z podanymi argumentami. Wywołuje win.withdraw z podanymi argumentami.
        self.canvas.configure(cursor='crosshair');self._set_status('Wskaż punkty na mapie. Esc — zakończ wybieranie.')
        # Zmienia właściwości istniejącego elementu. Wywołuje self._set_status z podanymi argumentami.
        self.root.bind('<Escape>',lambda e:self.finish_map_tool())
        # Łączy zdarzenie z funkcją obsługi. Tk poda jej obiekt zdarzenia.

    # [NAUKA] Funkcja finish_map_tool grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.canvas.configure, self.root.unbind, self.tool_window.winfo_exists, self.tool_window.deiconify, self.tool_window.grab_set.
    def finish_map_tool(self):
    # Definiuje funkcję finish_map_tool. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        self.tool=None;self.canvas.configure(cursor='fleur');self.root.unbind('<Escape>')
        # Ustawia self.tool na brak wartości (None). Zmienia właściwości istniejącego elementu. Wywołuje self.root.unbind z podanymi argumentami.
        if self.tool_window and self.tool_window.winfo_exists():self.tool_window.deiconify();self.tool_window.grab_set()
        # Wykonuje blok, gdy self.tool_window and self.tool_window.winfo_exists(). Wywołuje self.tool_window.deiconify z podanymi argumentami. Wywołuje self.tool_window.grab_set z podanymi argumentami.

    # [NAUKA] Buduje okno narzędzia measure_dialog i wiąże jego kontrolki z funkcjami obsługi.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.modal, self.text, self.button, self.canvas.delete, self.start_map_tool.
    #
    # [BLOK FUNKCJI — PROSTYM JĘZYKIEM]
    # PO CO: Pomiar odległości między dwoma kliknięciami.
    # JAK DZIAŁA: Otwiera narzędzie i przełącza mapę w tryb wskazywania punktów. Obsługa kliknięć zbiera
    # współrzędne, a funkcja pomiarowa liczy odległość.
    # EFEKT / CO POWIEDZIEĆ PROWADZĄCEMU: Wynik jest w metrach; funkcja nie mierzy po drodze ani po trasie
    # przejazdu, tylko między wskazanymi punktami.
    def measure_dialog(self):
    # Definiuje funkcję measure_dialog. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        win=self.modal('Pomiar odległości między dwoma punktami','580x300')
        # Zapisuje wynik w win. Wywołuje self.modal z podanymi argumentami.
        self.text(win,'Wskaż dwa punkty na mapie. Wynik to odległość geodezyjna w metrach (WGS84).')
        # Wywołuje self.text z podanymi argumentami.
        self.measure_label=self.text(win,'Odległość: —')
        # Zapisuje wynik w self.measure_label. Wywołuje self.text z podanymi argumentami.
        # [NAUKA] Funkcja begin grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Ważne wywołania w tym bloku: self.canvas.delete, self.start_map_tool.
        def begin():self.measure_points=[];self.canvas.delete('measure');self.start_map_tool(win,'measure')
        # Definiuje funkcję begin. Ciało wykona się przy wywołaniu. Tworzy listę dla self.measure_points. Wywołuje self.canvas.delete z podanymi argumentami. Wywołuje self.start_map_tool z podanymi argumentami.
        self.button(win,'Wskaż dwa punkty',begin)
        # Wywołuje self.button z podanymi argumentami.
        self.button(win,'Wyczyść pomiar',lambda:(self.measure_points.clear(),self.canvas.delete('measure'),self.measure_label.configure(text='Odległość: —')))
        # Wywołuje self.button z podanymi argumentami.

    # [NAUKA] Buduje okno narzędzia points_dialog i wiąże jego kontrolki z funkcjami obsługi.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.modal, self.text, tk.StringVar, ttk.Entry(win, textvariable=name).pack, ttk.Combobox.
    #
    # [BLOK FUNKCJI — PROSTYM JĘZYKIEM]
    # PO CO: Tworzenie własnej warstwy punktowej.
    # JAK DZIAŁA: Udostępnia dodawanie punktów przez kliknięcia, cofnięcie punktu, edycję stylu i zapis.
    # Samo rysowanie punktów działa w pamięci aplikacji.
    # EFEKT / CO POWIEDZIEĆ PROWADZĄCEMU: Dopiero polecenie zapisu tworzy zestaw plików SHP na dysku.
    def points_dialog(self):
    # Definiuje funkcję points_dialog. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        win=self.modal('Warstwa punktowa — tworzenie i zapis SHP','650x520')
        # Zapisuje wynik w win. Wywołuje self.modal z podanymi argumentami.
        self.text(win,'Utwórz warstwę, dodaj punkty kliknięciem i zapisz komplet SHP w EPSG:4326.')
        # Wywołuje self.text z podanymi argumentami.
        name=tk.StringVar(value='Moje punkty');ttk.Entry(win,textvariable=name).pack(fill='x',padx=14)
        # Zapisuje wynik w name. Tworzy zmienną tekstową synchronizowaną z kontrolką Tk. Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        choice=tk.StringVar();box=ttk.Combobox(win,textvariable=choice,state='readonly');box.pack(fill='x',padx=14,pady=8)
        # Zapisuje wynik w choice. Tworzy zmienną tekstową synchronizowaną z kontrolką Tk. Zapisuje wynik w box. Wywołuje ttk.Combobox z podanymi argumentami. Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        keys={}
        # Tworzy słownik dla keys.
        # [NAUKA] Funkcja refresh grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Ważne wywołania w tym bloku: keys.clear, keys.update, list, choice.get, choice.set.
        def refresh():
        # Definiuje funkcję refresh. Ciało wykona się przy wywołaniu.
            keys.clear();keys.update({l.name+' ['+k[-5:]+']':k for k,l in self.local_layers.items() if l.editable})
            # Usuwa zawartość kolekcji. Wywołuje keys.update z podanymi argumentami.
            box['values']=list(keys)
            # Zapisuje wynik w box['values']. Wywołuje list z podanymi argumentami.
            if choice.get() not in keys:choice.set(next(iter(keys),''))
            # Wykonuje blok, gdy choice.get() not in keys. Ustawia wartość lub stan wskazanego obiektu.
        refresh()
        # Wywołuje refresh z podanymi argumentami.
        # [NAUKA] Funkcja create grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Ważne wywołania w tym bloku: LocalLayer, self.layer_order.append, refresh, choice.set, self.changed.
        def create():
        # Definiuje funkcję create. Ciało wykona się przy wywołaniu.
            layer=LocalLayer(name.get().strip() or 'Moje punkty',fields=['id','name'],editable=True,color='#e83e8c')
            # Zapisuje wynik w layer. Wywołuje LocalLayer z podanymi argumentami.
            self.local_layers[layer.key]=layer;self.layer_order.append(layer.key);refresh();choice.set(next(n for n,k in keys.items() if k==layer.key));self.changed()
            # Zapisuje wynik w self.local_layers[layer.key].  Dopisuje element na końcu listy. Wywołuje refresh z podanymi argumentami. Ustawia wartość lub stan wskazanego obiektu. Wywołuje self.changed z podanymi argumentami.
        self.button(win,'Utwórz nową warstwę punktową',create)
        # Wywołuje self.button z podanymi argumentami.
        # [NAUKA] Funkcja add grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Ważne wywołania w tym bloku: self.start_map_tool, choice.get, create.
        def add():
        # Definiuje funkcję add. Ciało wykona się przy wywołaniu.
            if choice.get() not in keys:create()
            # Wykonuje blok, gdy choice.get() not in keys. Wywołuje create z podanymi argumentami.
            self.point_target=keys[choice.get()];self.start_map_tool(win,'points')
            # Zapisuje wynik w self.point_target. Pobiera element lub fragment z keys według indeksu lub klucza. Wywołuje self.start_map_tool z podanymi argumentami.
        self.button(win,'Dodawaj punkty na mapie (Esc kończy)',add)
        # Wywołuje self.button z podanymi argumentami.
        # [NAUKA] Funkcja undo grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Ważne wywołania w tym bloku: choice.get, layer.features.pop, self.changed.
        def undo():
        # Definiuje funkcję undo. Ciało wykona się przy wywołaniu.
            if choice.get() in keys:
            # Wykonuje blok, gdy choice.get() in keys.
                layer=self.local_layers[keys[choice.get()]]
                # Zapisuje wynik w layer. Pobiera element lub fragment z self.local_layers według indeksu lub klucza.
                if layer.features:layer.features.pop();layer.dirty=True;layer.revision+=1;self.changed()
                # Wykonuje blok, gdy layer.features. Wywołuje layer.features.pop z podanymi argumentami. Ustawia layer.dirty na wartość logiczną True. Aktualizuje layer.revision z użyciem poprzedniej wartości i 1. Wywołuje self.changed z podanymi argumentami.
        self.button(win,'Cofnij ostatni punkt',undo)
        # Wywołuje self.button z podanymi argumentami.
        self.button(win,'Styl punktów: kolor / wielkość / symbol…',lambda:self.point_style_dialog(keys.get(choice.get())))
        # Wywołuje self.button z podanymi argumentami.
        # [NAUKA] Funkcja save grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Ważne wywołania w tym bloku: filedialog.asksaveasfilename, list, dict, self.run_job, choice.get.
        def save():
        # Definiuje funkcję save. Ciało wykona się przy wywołaniu.
            if choice.get() not in keys:return
            # Wykonuje blok, gdy choice.get() not in keys. Kończy funkcję bez wartości wyniku (None).
            layer=self.local_layers[keys[choice.get()]]
            # Zapisuje wynik w layer. Pobiera element lub fragment z self.local_layers według indeksu lub klucza.
            if not layer.features:messagebox.showinfo('Punkty','Dodaj przynajmniej jeden punkt.',parent=win);return
            # Wchodzi do bloku, jeśli layer.features jest fałszywe lub puste. Wywołuje messagebox.showinfo z podanymi argumentami. Kończy funkcję bez wartości wyniku (None).
            dest=filedialog.asksaveasfilename(parent=win,defaultextension='.shp',filetypes=[('Shapefile','*.shp')],initialfile=layer.name+'.shp')
            # Zapisuje wynik w dest. Wywołuje filedialog.asksaveasfilename z podanymi argumentami.
            if not dest:return
            # Wchodzi do bloku, jeśli dest jest fałszywe lub puste. Kończy funkcję bez wartości wyniku (None).
            paths=[Path(dest).with_suffix(ext) for ext in ('.shp','.shx','.dbf','.prj','.cpg')]
            # Zapisuje wynik w paths. Przetwarza elementy w pętli zapisanej wewnątrz wyrażenia. Warunek if ogranicza wybór, jeśli występuje.
            if any(p.exists() for p in paths) and not messagebox.askyesno('Nadpisanie','Zastąpić istniejący komplet SHP o tej nazwie?',parent=win):return
            # Wykonuje blok, gdy any((p.exists() for p in paths)) and (not messagebox.askyesno('Nadpisanie', 'Zastąpić istniejąc. Kończy funkcję bez wartości wyniku (None).
            features=list(layer.features);revision=layer.revision
            # Zapisuje wynik w features. Wywołuje list z podanymi argumentami. Zapisuje wynik w revision.
            defaults=dict(color=layer.color,size=layer.point_size,symbol=layer.point_symbol)
            # Zapisuje wynik w defaults. Wywołuje dict z podanymi argumentami.
            # [NAUKA] Funkcja work grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
            # Ważne wywołania w tym bloku: tempfile.TemporaryDirectory, write_points, Path, shutil.copy2, temp.with_suffix.
            def work():
            # Definiuje funkcję work. Ciało wykona się przy wywołaniu.
                with tempfile.TemporaryDirectory(dir=Path(dest).parent) as folder:
                # Otwiera kontekst i zapewnia jego zakończenie także przy błędzie.
                    temp=Path(folder)/Path(dest).name;write_points(temp,features,defaults)
                    # Zapisuje wynik w temp. Oblicza Path(folder) / Path(dest).name. Zapisuje punkty do plików warstwy Shapefile.
                    for path in paths:shutil.copy2(temp.with_suffix(path.suffix),path)
                    # Pobiera kolejno elementy z paths i podstawia pod path. Wywołuje shutil.copy2 z podanymi argumentami.
                return dest
                # Kończy funkcję i zwraca dest.
            # [NAUKA] Funkcja done grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
            # Wejście: path.
            # Ważne wywołania w tym bloku: messagebox.showinfo.
            def done(path):
            # Definiuje funkcję done. Ciało wykona się przy wywołaniu.
                if layer.revision==revision:layer.dirty=False
                # Wykonuje blok, gdy layer.revision == revision. Ustawia layer.dirty na wartość logiczną False.
                messagebox.showinfo('Zapisano SHP',path+'\nDołączono .shx, .dbf, .prj i .cpg.',parent=win)
                # Wywołuje messagebox.showinfo z podanymi argumentami.
            self.run_job(work,done,win)
            # Wywołuje self.run_job z podanymi argumentami.
        self.button(win,'Zapisz warstwę jako SHP…',save)
        # Wywołuje self.button z podanymi argumentami.

    # [NAUKA] Funkcja select_at grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, x, y. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.world_point, reversed, super().select_at, self.local_layers.get, enumerate.
    def select_at(self,x,y):
    # Definiuje funkcję select_at. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        if self.tool:
        # Wykonuje blok, gdy self.tool.
            point=self.world_point(x,y)
            # Zapisuje wynik w point. Wywołuje self.world_point z podanymi argumentami.
            if self.tool=='measure':
            # Wykonuje blok, gdy self.tool == 'measure'.
                self.measure_points.append(point);self._selection_outline()
                # Dopisuje element na końcu listy. Wywołuje self._selection_outline z podanymi argumentami.
                if len(self.measure_points)==2:
                # Wykonuje blok, gdy len(self.measure_points) == 2.
                    self.measure_label.configure(text='Odległość: '+fmt(distance_m(*self.measure_points))+' m');self.finish_map_tool()
                    # Zmienia właściwości istniejącego elementu. Wywołuje self.finish_map_tool z podanymi argumentami.
            elif self.tool=='points' and self.point_target in self.local_layers:
            # Wykonuje blok, gdy self.tool == 'points' and self.point_target in self.local_layers.
                layer=self.local_layers[self.point_target];n=len(layer.features)+1
                # Zapisuje wynik w layer. Pobiera element lub fragment z self.local_layers według indeksu lub klucza. Zapisuje wynik w n. Oblicza len(layer.features) + 1.
                layer.features.append(LocalFeature({'type':'Point','coordinates':point},{'id':n,'name':f'Punkt {n}'},(*point,*point)))
                # Dopisuje element na końcu listy.
                layer.dirty=True;layer.revision+=1;self.changed();self._set_status(f'{layer.name}: {n} punktów • Esc kończy dodawanie')
                # Ustawia layer.dirty na wartość logiczną True. Aktualizuje layer.revision z użyciem poprzedniej wartości i 1. Wywołuje self.changed z podanymi argumentami. Wywołuje self._set_status z podanymi argumentami.
            return
            # Kończy funkcję bez wartości wyniku (None).
        point=self.world_point(x,y);tolerance=7/self.scale
        # Zapisuje wynik w point. Wywołuje self.world_point z podanymi argumentami. Zapisuje wynik w tolerance. Oblicza 7 / self.scale.
        for key in reversed(self.layer_order):
        # Pobiera kolejno elementy z reversed(self.layer_order) i podstawia pod key.
            layer=self.local_layers.get(key)
            # Zapisuje wynik w layer. Odczytuje wartość z obiektu. W słowniku drugi argument jest wartością zastępczą.
            if not layer or not layer.visible:continue
            # Wykonuje blok, gdy not layer or not layer.visible. Pomija resztę tej iteracji i przechodzi do następnej.
            for i,feature in enumerate(layer.features):
            # Pobiera kolejno elementy z enumerate(layer.features) i podstawia pod (i, feature).
                a,b,c,d=feature.bbox
                # Zapisuje wynik w (a, b, c, d).
                tol=max(tolerance,point_style(feature,layer.color,layer.point_size,layer.point_symbol)[1]/2/self.scale) if feature.geometry['type'] in ('Point','MultiPoint') else tolerance
                # Zapisuje wynik w tol. Wybiera pierwszą wartość, gdy zachodzi feature.geometry['type'] in ('Point', 'MultiPoint'), w przeciwnym razie drugą.
                if hit_feature(feature,point,tol):
                # Wykonuje blok, gdy hit_feature(feature, point, tol).
                    self.local_selected=(key,i);self.selected_id=None
                    # Tworzy krotkę dla self.local_selected. Ustawia self.selected_id na brak wartości (None).
                    self.selected_label.configure(text=f'{layer.name} • obiekt {i+1}')
                    # Zmienia właściwości istniejącego elementu.
                    self.details.delete(*self.details.get_children())
                    # Wywołuje self.details.delete z podanymi argumentami.
                    for field,value in feature.attributes.items():self.details.insert('','end',values=(field,str(value)))
                    # Pobiera kolejno elementy z feature.attributes.items() i podstawia pod (field, value). Wywołuje self.details.insert z podanymi argumentami.
                    self._selection_outline();return
                    # Wywołuje self._selection_outline z podanymi argumentami. Kończy funkcję bez wartości wyniku (None).
        self.local_selected=None;super().select_at(x,y)
        # Ustawia self.local_selected na brak wartości (None). Wywołuje super().select_at z podanymi argumentami.

    # [NAUKA] Funkcja _selection_outline grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: super()._selection_outline, self.canvas.delete, self._canvas_size, self.local_layers.get, super.
    def _selection_outline(self):
    # Definiuje funkcję _selection_outline. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        super()._selection_outline();self.canvas.delete('measure');self.canvas.delete('local_selection')
        # Wywołuje super()._selection_outline z podanymi argumentami. Wywołuje self.canvas.delete z podanymi argumentami. Wywołuje self.canvas.delete z podanymi argumentami.
        w,h=self._canvas_size()
        # Zapisuje wynik w (w, h). Wywołuje self._canvas_size z podanymi argumentami.
        # [NAUKA] Funkcja px grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Wejście: p.
        def px(p):return ((p[0]-self.center[0])*self.scale+w/2,(self.center[1]-p[1])*self.scale+h/2)
        # Definiuje funkcję px. Ciało wykona się przy wywołaniu. Kończy funkcję i zwraca ((p[0] - self.center[0]) * self.scale + w / 2, (self.center[1] - p[1]) * self.scale + h / 2).
        if self.measure_points:
        # Wykonuje blok, gdy self.measure_points.
            points=[px(p) for p in self.measure_points]
            # Zapisuje wynik w points. Przetwarza elementy w pętli zapisanej wewnątrz wyrażenia. Warunek if ogranicza wybór, jeśli występuje.
            for x,y in points:self.canvas.create_oval(x-4,y-4,x+4,y+4,fill='#00bfff',outline='white',tags='measure')
            # Pobiera kolejno elementy z points i podstawia pod (x, y). Wywołuje self.canvas.create_oval z podanymi argumentami.
            if len(points)==2:self.canvas.create_line(*points[0],*points[1],fill='#00bfff',width=3,tags='measure')
            # Wykonuje blok, gdy len(points) == 2. Wywołuje self.canvas.create_line z podanymi argumentami.
        if self.local_selected:
        # Wykonuje blok, gdy self.local_selected.
            key,index=self.local_selected;layer=self.local_layers.get(key)
            # Zapisuje wynik w (key, index).  Zapisuje wynik w layer. Odczytuje wartość z obiektu. W słowniku drugi argument jest wartością zastępczą.
            if layer and index<len(layer.features):
            # Wykonuje blok, gdy layer and index < len(layer.features).
                a,b,c,d=layer.features[index].bbox;x1,y1=px((a,d));x2,y2=px((c,b))
                # Zapisuje wynik w (a, b, c, d).  Zapisuje wynik w (x1, y1). Wywołuje px z podanymi argumentami. Zapisuje wynik w (x2, y2). Wywołuje px z podanymi argumentami.
                self.canvas.create_rectangle(x1-6,y1-6,x2+6,y2+6,outline='#00bfff',width=3,tags='local_selection')
                # Wywołuje self.canvas.create_rectangle z podanymi argumentami.

    # [NAUKA] Reaguje na przeciąganie myszą i przesuwa podgląd mapy.
    # Wejście: self, event. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: super().on_drag, super, self.canvas.move.
    def on_drag(self,event):
    # Reaguje na przeciąganie myszą i przesuwa podgląd mapy.
        previous=self.drag_start
        # Zapisuje wynik w previous.
        super().on_drag(event)
        # Wywołuje super().on_drag z podanymi argumentami.
        if previous:
        # Wykonuje blok, gdy previous.
            for tag in ('measure','local_selection'):self.canvas.move(tag,event.x-previous[0],event.y-previous[1])
            # Pobiera kolejno elementy z ('measure', 'local_selection') i podstawia pod tag. Wywołuje self.canvas.move z podanymi argumentami.

    # [NAUKA] Buduje okno 64 suwaków i obsługuje przeliczanie scenariusza użytkownika w tle.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.modal, dict, self.text, tk.Frame, container.pack.
    #
    # [BLOK FUNKCJI — PROSTYM JĘZYKIEM]
    # PO CO: Eksperymentowanie z wpływem 64 kryteriów za pomocą suwaków.
    # JAK DZIAŁA: Pobiera wartości kryteriów dla aktualnej siatki. Każdy suwak określa dodatni, ujemny lub
    # zerowy wpływ. Po krótkim opóźnieniu przelicza scenariusz w tle i wyświetla go jako osobną metrykę.
    # EFEKT / CO POWIEDZIEĆ PROWADZĄCEMU: Nie nadpisuje IOP v2 w bazie. To inny sposób liczenia, w którym
    # nakładające się kryteria mogą dublować wpływ.
    def analysis_dialog(self):
    # Definiuje funkcję analysis_dialog. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        if not self.current_ds:messagebox.showinfo('Analiza','Najpierw połącz się z bazą.');return
        # Wchodzi do bloku, jeśli self.current_ds jest fałszywe lub puste. Wywołuje messagebox.showinfo z podanymi argumentami. Kończy funkcję bez wartości wyniku (None).
        win=self.modal('Interaktywna analiza — 64 wagi','850x730');ds=self.current_ds;cfg=dict(self.cfg)
        # Zapisuje wynik w win. Wywołuje self.modal z podanymi argumentami. Zapisuje wynik w ds.  Zapisuje wynik w cfg. Wywołuje dict z podanymi argumentami.
        self.text(win,'Osobny scenariusz użytkownika, nie zapisany IOP v2. Dodatnia waga zwiększa wynik, ujemna zmniejsza. Każda cecha jest dzielona przez swoje maksimum w całym powiecie; wynik = suma(waga × cecha) / suma |wag|. Nakładające się klasy mogą dublować wpływ.')
        # Wywołuje self.text z podanymi argumentami.
        status=self.text(win,'Wczytywanie 64 kryteriów w tle…')
        # Zapisuje wynik w status. Wywołuje self.text z podanymi argumentami.
        container=tk.Frame(win);container.pack(fill='both',expand=True,padx=14)
        # Zapisuje wynik w container. Grupuje elementy interfejsu w jednym kontenerze. Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        canvas=tk.Canvas(container,highlightthickness=0);scroll=ttk.Scrollbar(container,command=canvas.yview);canvas.configure(yscrollcommand=scroll.set)
        # Zapisuje wynik w canvas. Wywołuje tk.Canvas z podanymi argumentami. Zapisuje wynik w scroll. Wywołuje ttk.Scrollbar z podanymi argumentami. Zmienia właściwości istniejącego elementu.
        scroll.pack(side='right',fill='y');canvas.pack(fill='both',expand=True);inner=ttk.Frame(canvas);item=canvas.create_window((0,0),window=inner,anchor='nw')
        # Układa element względem krawędzi rodzica. fill określa kierunek rozciągania. Układa element względem krawędzi rodzica. fill określa kierunek rozciągania. Zapisuje wynik w inner. Grupuje elementy interfejsu w jednym kontenerze. Zapisuje wynik w item. Wywołuje canvas.create_window z podanymi argumentami.
        inner.bind('<Configure>',lambda e:canvas.configure(scrollregion=canvas.bbox('all')));canvas.bind('<Configure>',lambda e:canvas.itemconfigure(item,width=e.width))
        # Łączy zdarzenie z funkcją obsługi. Tk poda jej obiekt zdarzenia. Łączy zdarzenie z funkcją obsługi. Tk poda jej obiekt zdarzenia.
        scales={};timer=[None];data=[None]
        # Tworzy słownik dla scales. Tworzy listę dla timer. Tworzy listę dla data.
        config=json.loads((Path(__file__).resolve().parents[2]/'app/python/iop_weights.json').read_text(encoding='utf-8'))['rows']
        # Zapisuje wynik w config. Pobiera element lub fragment z json.loads((Path(__file__).resolve().parents[2] / 'app/python/iop_weights.json').read_text(enco według indeksu lub klucza.
        defaults={r['metric_column']:r['ivrf'] for r in config};columns=list(defaults)
        # Zapisuje wynik w defaults. Przetwarza elementy w pętli zapisanej wewnątrz wyrażenia. Warunek if ogranicza wybór, jeśli występuje. Zapisuje wynik w columns. Wywołuje list z podanymi argumentami.
        # [NAUKA] Funkcja recalc grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Ważne wywołania w tym bloku: status.configure, self.run_job, v.get, list, self.metric_var.set.
        def recalc():
        # Definiuje funkcję recalc. Ciało wykona się przy wywołaniu.
            if not win.winfo_exists() or data[0] is None:return
            # Wykonuje blok, gdy not win.winfo_exists() or data[0] is None. Kończy funkcję bez wartości wyniku (None).
            weights={k:v.get() for k,v in scales.items()};self.weight_values=weights
            # Zapisuje wynik w weights. Przetwarza elementy w pętli zapisanej wewnątrz wyrażenia. Warunek if ogranicza wybór, jeśli występuje. Zapisuje wynik w self.weight_values.
            self.analysis_revision+=1;version=self.analysis_revision;ids,values=data[0]
            # Aktualizuje self.analysis_revision z użyciem poprzedniej wartości i 1. Zapisuje wynik w version.  Zapisuje wynik w (ids, values). Pobiera element lub fragment z data według indeksu lub klucza.
            status.configure(text='Przeliczanie scenariusza…')
            # Zmienia właściwości istniejącego elementu.
            # [NAUKA] Funkcja done grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
            # Wejście: result.
            # Ważne wywołania w tym bloku: list, self.metric_var.set, dict, self.changed, status.configure.
            def done(result):
            # Definiuje funkcję done. Ciało wykona się przy wywołaniu.
                if version!=self.analysis_revision or self.current_ds is not ds:return
                # Wykonuje blok, gdy version != self.analysis_revision or self.current_ds is not ds. Kończy funkcję bez wartości wyniku (None).
                ds.metrics['analysis_custom']=result;self.active_metric='analysis_custom'
                # Zapisuje wynik w ds.metrics['analysis_custom'].  Ustawia self.active_metric na podany tekst.
                self.metric_labels['Analiza użytkownika']='analysis_custom';self.metric_box['values']=list(self.metric_labels);self.metric_var.set('Analiza użytkownika')
                # Ustawia self.metric_labels['Analiza użytkownika'] na podany tekst. Zapisuje wynik w self.metric_box['values']. Wywołuje list z podanymi argumentami. Ustawia wartość lub stan wskazanego obiektu.
                self.styles['analysis_custom']=dict(min=-1.,mid=0.,max=1.,colors=['#d73027','#ffffff','#1a9850'])
                # Zapisuje wynik w self.styles['analysis_custom']. Wywołuje dict z podanymi argumentami.
                self.changed();status.configure(text=f'Scenariusz dla {len(result)} komórek • wynik {min(result.values()):.3f} … {max(result.values()):.3f}')
                # Wywołuje self.changed z podanymi argumentami. Zmienia właściwości istniejącego elementu.
            self.run_job(lambda:analysis_values(ids,values,weights),done,win)
            # Wywołuje self.run_job z podanymi argumentami.
        # [NAUKA] Funkcja schedule grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Ważne wywołania w tym bloku: win.after, win.after_cancel.
        def schedule(*_):
        # Definiuje funkcję schedule. Ciało wykona się przy wywołaniu.
            if timer[0]:win.after_cancel(timer[0])
            # Wykonuje blok, gdy timer[0]. Anuluje wcześniej zaplanowane wywołanie.
            timer[0]=win.after(300,recalc)
            # Zapisuje wynik w timer[0]. Planuje wywołanie w pętli Tk po podanym czasie w milisekundach.
        for i,column in enumerate(columns):
        # Pobiera kolejno elementy z enumerate(columns) i podstawia pod (i, column).
            var=tk.DoubleVar(value=self.weight_values.get(column,defaults[column]));scales[column]=var
            # Zapisuje wynik w var. Wywołuje tk.DoubleVar z podanymi argumentami. Zapisuje wynik w scales[column].
            ttk.Label(inner,text=metric_label(column),wraplength=440).grid(row=i,column=0,sticky='w',padx=5,pady=7)
            # Umieszcza element w wierszu i kolumnie siatki interfejsu.
            ttk.Scale(inner,from_=-1,to=1,variable=var,command=schedule,length=190).grid(row=i,column=1,padx=5)
            # Umieszcza element w wierszu i kolumnie siatki interfejsu.
            label=ttk.Label(inner,width=7);label.grid(row=i,column=2)
            # Zapisuje wynik w label. Tworzy etykietę z tekstem lub obrazem. Umieszcza element w wierszu i kolumnie siatki interfejsu.
            # [NAUKA] Funkcja update_label grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
            # Wejście: v, l.
            # Ważne wywołania w tym bloku: l.configure, v.get.
            def update_label(*_,v=var,l=label):l.configure(text=f'{v.get():+.2f}')
            # Definiuje funkcję update_label. Ciało wykona się przy wywołaniu. Zmienia właściwości istniejącego elementu.
            var.trace_add('write',update_label);update_label()
            # Wywołuje var.trace_add z podanymi argumentami. Wywołuje update_label z podanymi argumentami.
        # [NAUKA] Funkcja fetch grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Ważne wywołania w tym bloku: closing, open_db, conn.cursor, cur.execute, cur.fetchall.
        def fetch():
        # Definiuje funkcję fetch. Ciało wykona się przy wywołaniu.
            with closing(open_db(cfg)) as conn:
            # Otwiera kontekst i zapewnia jego zakończenie także przy błędzie.
                with conn.cursor() as cur:
                # Otwiera kontekst i zapewnia jego zakończenie także przy błędzie.
                    cur.execute(sql.SQL('SELECT h3_id,{} FROM grid.{} ORDER BY h3_id').format(sql.SQL(',').join(map(sql.Identifier,columns)),sql.Identifier(ds.table)))
                    # Wysyła przygotowane polecenie SQL do PostgreSQL.
                    rows=cur.fetchall()
                    # Zapisuje wynik w rows. Pobiera wszystkie pozostałe wiersze wyniku SQL.
            return [str(r[0]) for r in rows],{col:[row[i+1] for row in rows] for i,col in enumerate(columns)}
            # Kończy funkcję i zwraca ([str(r[0]) for r in rows], {col: [row[i + 1] for row in rows] for i, col in enumerate(columns).
        # [NAUKA] Funkcja loaded grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Wejście: value.
        # Ważne wywołania w tym bloku: status.configure.
        def loaded(value):data[0]=value;status.configure(text='Gotowe. Przesuń suwak lub wybierz „Przelicz”.')
        # Definiuje funkcję loaded. Ciało wykona się przy wywołaniu. Zapisuje wynik w data[0].  Zmienia właściwości istniejącego elementu.
        self.run_job(fetch,loaded,win)
        # Wywołuje self.run_job z podanymi argumentami.
        self.button(win,'Przelicz scenariusz',recalc)
        # Wywołuje self.button z podanymi argumentami.
        # [NAUKA] Funkcja zero grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Ważne wywołania w tym bloku: scales.values, schedule, v.set.
        def zero():
        # Definiuje funkcję zero. Ciało wykona się przy wywołaniu.
            for v in scales.values():v.set(0)
            # Pobiera kolejno elementy z scales.values() i podstawia pod v. Ustawia wartość lub stan wskazanego obiektu.
            schedule()
            # Wywołuje schedule z podanymi argumentami.
        self.button(win,'Wyzeruj wszystkie wagi',zero)
        # Wywołuje self.button z podanymi argumentami.
        # [NAUKA] Funkcja original grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Ważne wywołania w tym bloku: self.metric_var.set, self.change_metric, win.destroy, metric_label.
        def original():
        # Definiuje funkcję original. Ciało wykona się przy wywołaniu.
            self.analysis_revision+=1;self.active_metric='iop_offroad';self.metric_var.set(metric_label('iop_offroad',not self.simple_mode));self.change_metric();win.destroy()
            # Aktualizuje self.analysis_revision z użyciem poprzedniej wartości i 1. Ustawia self.active_metric na podany tekst. Ustawia wartość lub stan wskazanego obiektu. Wywołuje self.change_metric z podanymi argumentami. Usuwa element razem z jego dziećmi.
        self.button(win,'Wróć do zapisanego IOP v2',original)
        # Wywołuje self.button z podanymi argumentami.

    # [NAUKA] Funkcja change_dataset grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: super().change_dataset, self.metric_var.set, self.metric_labels.get, self.level_var.get, metric_label.
    def change_dataset(self):
    # Definiuje funkcję change_dataset. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        if self.metric_labels.get(self.metric_var.get())=='analysis_custom' and self.current_ds and self.level_var.get()!=self.active_level:
        # Wykonuje blok, gdy self.metric_labels.get(self.metric_var.get()) == 'analysis_custom' and self.current_ds and (sel.
            self.metric_var.set(metric_label('iop_offroad',not self.simple_mode));self.active_metric='iop_offroad'
            # Ustawia wartość lub stan wskazanego obiektu. Ustawia self.active_metric na podany tekst.
        super().change_dataset()
        # Wywołuje super().change_dataset z podanymi argumentami.

    # [NAUKA] Buduje okno narzędzia theme_dialog i wiąże jego kontrolki z funkcjami obsługi.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.modal, self.text, self.button, self.apply_theme, win.destroy.
    def theme_dialog(self):
    # Buduje okno narzędzia theme_dialog i wiąże jego kontrolki z funkcjami obsługi.
        win=self.modal('Wygląd aplikacji','420x220');self.text(win,'Wybierz jasny lub ciemny motyw interfejsu.')
        # Zapisuje wynik w win. Wywołuje self.modal z podanymi argumentami. Wywołuje self.text z podanymi argumentami.
        self.button(win,'Jasny',lambda:(self.apply_theme(True),win.destroy()))
        # Wywołuje self.button z podanymi argumentami.
        self.button(win,'Ciemny',lambda:(self.apply_theme(False),win.destroy()))
        # Wywołuje self.button z podanymi argumentami.

    # [NAUKA] Funkcja apply_theme grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, light. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: walk, ttk.Style, style.configure, style.map, self.root.option_add.
    def apply_theme(self,light):
    # Definiuje funkcję apply_theme. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        self.light_mode=light
        # Zapisuje wynik w self.light_mode.
        colors={'#0c1621':'#f4f7fa','#142231':'#e4ebf2','#091824':'#dce5ee','#101f2b':'#e4ebf2','#0c1b28':'#ffffff','#264152':'#d5e2ec','#294154':'#d5e2ec','#112536':'#ffffff','#eff7fa':'#172b3a','#9eb2c4':'#40596e','#102333':'#ffffff'}
        # Tworzy słownik dla colors.
        if not light:colors={v:k for k,v in colors.items()}
        # Wchodzi do bloku, jeśli light jest fałszywe lub puste. Zapisuje wynik w colors. Przetwarza elementy w pętli zapisanej wewnątrz wyrażenia. Warunek if ogranicza wybór, jeśli występuje.
        # [NAUKA] Funkcja walk grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Wejście: widget.
        # Ważne wywołania w tym bloku: widget.winfo_children, walk, widget.cget, widget.configure.
        def walk(widget):
        # Definiuje funkcję walk. Ciało wykona się przy wywołaniu.
            for option in ('background','foreground','insertbackground','activeforeground','activebackground'):
            # Pobiera kolejno elementy z ('background', 'foreground', 'insertbackground', 'activeforeground', 'activebackground') i podstawia pod option.
                try:
                # Rozpoczyna operacje, których błędy przechwyci except.
                    value=widget.cget(option)
                    # Zapisuje wynik w value. Wywołuje widget.cget z podanymi argumentami.
                    if value in colors:widget.configure(**{option:colors[value]})
                    # Wykonuje blok, gdy value in colors. Zmienia właściwości istniejącego elementu.
                except tk.TclError:pass
                # Obsługuje wyjątek tk.TclError. Nie wykonuje żadnej czynności.
            for child in widget.winfo_children():walk(child)
            # Pobiera kolejno elementy z widget.winfo_children() i podstawia pod child. Wywołuje walk z podanymi argumentami.
        walk(self.root);style=ttk.Style(self.root)
        # Wywołuje walk z podanymi argumentami. Zapisuje wynik w style. Wywołuje ttk.Style z podanymi argumentami.
        bg,fg=('#ffffff','#172b3a') if light else ('#112536','#eff7fa')
        # Zapisuje wynik w (bg, fg). Wybiera pierwszą wartość, gdy zachodzi light, w przeciwnym razie drugą.
        style.configure('Treeview',background=bg,fieldbackground=bg,foreground=fg)
        # Zmienia właściwości istniejącego elementu.
        style.configure('TLabel',background=bg,foreground=fg);style.configure('TFrame',background=bg)
        # Zmienia właściwości istniejącego elementu. Zmienia właściwości istniejącego elementu.
        style.map('TCombobox',fieldbackground=[('readonly',bg)],foreground=[('readonly',fg)],selectforeground=[('readonly',fg)],selectbackground=[('readonly',bg)])
        # Wywołuje style.map z podanymi argumentami.
        self.root.option_add('*TCombobox*Listbox.background',bg);self.root.option_add('*TCombobox*Listbox.foreground',fg)
        # Wywołuje self.root.option_add z podanymi argumentami. Wywołuje self.root.option_add z podanymi argumentami.
        self.changed()
        # Wywołuje self.changed z podanymi argumentami.

    # [NAUKA] Buduje okno narzędzia logout_dialog i wiąże jego kontrolki z funkcjami obsługi.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.modal, any, self.text, self.button, self.local_layers.values.
    def logout_dialog(self):
    # Buduje okno narzędzia logout_dialog i wiąże jego kontrolki z funkcjami obsługi.
        win=self.modal('Wylogowanie','470x230')
        # Zapisuje wynik w win. Wywołuje self.modal z podanymi argumentami.
        unsaved=any(l.dirty for l in self.local_layers.values())
        # Zapisuje wynik w unsaved. Wywołuje any z podanymi argumentami.
        self.text(win,'Wylogować z aplikacji?'+('\nNiezapisane warstwy punktowe zostaną utracone. Najpierw zapisz SHP, jeśli chcesz je zachować.' if unsaved else ''))
        # Wywołuje self.text z podanymi argumentami.
        self.button(win,'Wyloguj',self.logout);self.button(win,'Zostań w aplikacji',win.destroy)
        # Wywołuje self.button z podanymi argumentami. Wywołuje self.button z podanymi argumentami.

    # [NAUKA] Zamyka bieżącą sesję GUI i wraca do widoku logowania.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.backgrounds.values, self.root.tk.splitlist, self.root.winfo_children, self.root.title, LoginView.
    def logout(self):
    # Zamyka bieżącą sesję GUI i wraca do widoku logowania.
        self.alive=False;self.analysis_revision+=1
        # Ustawia self.alive na wartość logiczną False. Aktualizuje self.analysis_revision z użyciem poprzedniej wartości i 1.
        for provider in self.backgrounds.values():provider.shutdown()
        # Pobiera kolejno elementy z self.backgrounds.values() i podstawia pod provider. Wywołuje provider.shutdown z podanymi argumentami.
        for callback in self.root.tk.splitlist(self.root.tk.call('after','info')):
        # Pobiera kolejno elementy z self.root.tk.splitlist(self.root.tk.call('after', 'info')) i podstawia pod callback.
            try:self.root.after_cancel(callback)
            # Rozpoczyna operacje, których błędy przechwyci except. Anuluje wcześniej zaplanowane wywołanie.
            except tk.TclError:pass
            # Obsługuje wyjątek tk.TclError. Nie wykonuje żadnej czynności.
        for sequence in ('<Escape>','<Control-Home>'):self.root.unbind(sequence)
        # Pobiera kolejno elementy z ('<Escape>', '<Control-Home>') i podstawia pod sequence. Wywołuje self.root.unbind z podanymi argumentami.
        for widget in self.root.winfo_children():widget.destroy()
        # Pobiera kolejno elementy z self.root.winfo_children() i podstawia pod widget. Usuwa element razem z jego dziećmi.
        self.root.title('PSIP • Logowanie');LoginView(self.root,lambda mode:GISApp(self.root,mode))
        # Wywołuje self.root.title z podanymi argumentami. Pokazuje formularz. Lambda utworzy GISApp dopiero po udanym logowaniu i przekaże wybrany tryb.

    # [NAUKA] Funkcja _close grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: super()._close, any, messagebox.askyesno, super, self.local_layers.values.
    def _close(self):
    # Definiuje funkcję _close. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        if any(l.dirty for l in self.local_layers.values()) and not messagebox.askyesno('Niezapisane punkty','Zamknąć bez zapisania punktów do SHP?'):return
        # Wykonuje blok, gdy any((l.dirty for l in self.local_layers.values())) and (not messagebox.askyesno('Niezapisane pu. Kończy funkcję bez wartości wyniku (None).
        self.alive=False;super()._close()
        # Ustawia self.alive na wartość logiczną False. Wywołuje super()._close z podanymi argumentami.

    # [NAUKA] Funkcja _export_snapshot grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: super()._export_snapshot, self.snapshot_scene, super.
    def _export_snapshot(self):return super()._export_snapshot()+(self.snapshot_scene(),)
    # Definiuje funkcję _export_snapshot. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu. Kończy funkcję i zwraca super()._export_snapshot() + (self.snapshot_scene(),). Oblicza super()._export_snapshot() + (self.snapshot_scene(),).

    # [NAUKA] Funkcja _create_map_image grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, snapshot. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: prepare_export_image, self.render_scene, metric_label.
    def _create_map_image(self,snapshot):
    # Definiuje funkcję _create_map_image. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        from eksport_h3 import prepare_export_image
        # Udostępnia prepare_export_image z modułu eksport_h3.
        ds,metric,level,center,scale,size,use_base,opacity,selected,bdot,show_h3,provider,scene=snapshot
        # Zapisuje wynik w (ds, metric, level, center, scale, size, use_base, opacity, selected, bdot, show_h3, provider, .
        # [NAUKA] Funkcja render grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Wejście: ds, metric, center, scale, size.
        # Ważne wywołania w tym bloku: self.render_scene.
        def render(ds,metric,center,scale,size,**kwargs):
        # Definiuje funkcję render. Ciało wykona się przy wywołaniu.
            return self.render_scene(ds,metric,center,scale,size,use_base,opacity,bdot,show_h3,provider,scene,network=False,cache=False)
            # Kończy funkcję i zwraca self.render_scene(ds, metric, center, scale, size, use_base, opacity, bdot, show_h3, provider, . Wywołuje self.render_scene z podanymi argumentami.
        return prepare_export_image(render,ds,metric,level,center,scale,size,provider,use_base,opacity,metric_label(metric),'',selected)
        # Kończy funkcję i zwraca prepare_export_image(render, ds, metric, level, center, scale, size, provider, use_base, opacit. Wywołuje prepare_export_image z podanymi argumentami.

    # [NAUKA] Funkcja export_report_pdf grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.modal, self.text, tk.StringVar, ttk.Entry(win, textvariable=title).pack, self.button.
    #
    # [BLOK FUNKCJI — PROSTYM JĘZYKIEM]
    # PO CO: Zapis aktualnej mapy do pliku PDF.
    # JAK DZIAŁA: Pobiera ustawienia widoku, tytuł i ścieżkę wskazaną przez użytkownika. Przygotowuje
    # obraz mapy, umieszcza go na stronie PDF i dodaje legendę.
    # EFEKT / CO POWIEDZIEĆ PROWADZĄCEMU: Tworzy plik na dysku. Nie zmienia danych źródłowych ani tabel
    # wynikowych.
    def export_report_pdf(self):
    # Definiuje funkcję export_report_pdf. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        if not self.current_ds:messagebox.showinfo('PDF','Najpierw wczytaj mapę.');return
        # Wchodzi do bloku, jeśli self.current_ds jest fałszywe lub puste. Wywołuje messagebox.showinfo z podanymi argumentami. Kończy funkcję bez wartości wyniku (None).
        win=self.modal('Eksport mapy do PDF','580x290');self.text(win,'Zapisuje aktualny widok, widoczne warstwy w ustalonej kolejności oraz legendy. Eksport działa w tle.')
        # Zapisuje wynik w win. Wywołuje self.modal z podanymi argumentami. Wywołuje self.text z podanymi argumentami.
        title=tk.StringVar(value='Mapa powiatu mińskiego');ttk.Entry(win,textvariable=title).pack(fill='x',padx=14)
        # Zapisuje wynik w title. Tworzy zmienną tekstową synchronizowaną z kontrolką Tk. Układa element względem krawędzi rodzica. fill określa kierunek rozciągania.
        # [NAUKA] Funkcja save grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Ważne wywołania w tym bloku: filedialog.asksaveasfilename, self._export_snapshot, title.get, btn.configure, self.run_job.
        def save():
        # Definiuje funkcję save. Ciało wykona się przy wywołaniu.
            path=filedialog.asksaveasfilename(parent=win,defaultextension='.pdf',filetypes=[('PDF','*.pdf')],initialfile='Mapa_PSIP.pdf')
            # Zapisuje wynik w path. Wywołuje filedialog.asksaveasfilename z podanymi argumentami.
            if not path:return
            # Wchodzi do bloku, jeśli path jest fałszywe lub puste. Kończy funkcję bez wartości wyniku (None).
            snapshot=self._export_snapshot();heading=title.get();btn.configure(state='disabled')
            # Zapisuje wynik w snapshot. Wywołuje self._export_snapshot z podanymi argumentami. Zapisuje wynik w heading. Odczytuje wartość z obiektu. W słowniku drugi argument jest wartością zastępczą. Zmienia właściwości istniejącego elementu.
            # [NAUKA] Funkcja work grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
            # Ważne wywołania w tym bloku: _register_fonts, self._create_map_image, canvas.Canvas, landscape, doc.setFont.
            def work():
            # Definiuje funkcję work. Ciało wykona się przy wywołaniu.
                from reportlab.pdfgen import canvas
                # Udostępnia canvas z modułu reportlab.pdfgen.
                from reportlab.lib.utils import ImageReader
                # Udostępnia ImageReader z modułu reportlab.lib.utils.
                from reportlab.lib.pagesizes import A4,landscape
                # Udostępnia A4, landscape z modułu reportlab.lib.pagesizes.
                from eksport_h3 import _register_fonts
                # Udostępnia _register_fonts z modułu eksport_h3.
                regular,bold=_register_fonts();image=self._create_map_image(snapshot)
                # Zapisuje wynik w (regular, bold). Wywołuje _register_fonts z podanymi argumentami. Zapisuje wynik w image. Wywołuje self._create_map_image z podanymi argumentami.
                doc=canvas.Canvas(path,pagesize=landscape(A4));w,h=landscape(A4)
                # Zapisuje wynik w doc. Wywołuje canvas.Canvas z podanymi argumentami. Zapisuje wynik w (w, h). Wywołuje landscape z podanymi argumentami.
                doc.setFont(bold,15);doc.drawString(24,h-30,heading[:100])
                # Wywołuje doc.setFont z podanymi argumentami. Wywołuje doc.drawString z podanymi argumentami.
                doc.drawImage(ImageReader(image),24,70,width=w-48,height=h-115,preserveAspectRatio=True,anchor='c')
                # Wywołuje doc.drawImage z podanymi argumentami.
                doc.setFont(regular,9);doc.drawString(24,48,'IOP: czerwony — ograniczenia; biały — neutralny; zielony — korzystniejsze warunki.')
                # Wywołuje doc.setFont z podanymi argumentami. Wywołuje doc.drawString z podanymi argumentami.
                doc.drawString(24,32,'Skala i wynik IOP są orientacyjne; wskaźnik nie jest gwarancją przejazdu.')
                # Wywołuje doc.drawString z podanymi argumentami.
                doc.showPage();doc.setFont(bold,15);doc.drawString(24,h-30,'Warstwy i legenda');y=h-60
                # Wywołuje doc.showPage z podanymi argumentami. Wywołuje doc.setFont z podanymi argumentami. Wywołuje doc.drawString z podanymi argumentami. Zapisuje wynik w y. Oblicza h - 60.
                for key in reversed(snapshot[12]['order']):
                # Pobiera kolejno elementy z reversed(snapshot[12]['order']) i podstawia pod key.
                    layer=snapshot[12]['locals'].get(key)
                    # Zapisuje wynik w layer. Odczytuje wartość z obiektu. W słowniku drugi argument jest wartością zastępczą.
                    if key=='h3' and not snapshot[10] or key=='bdot' and not snapshot[9] or layer and not layer.visible:continue
                    # Wykonuje blok, gdy key == 'h3' and (not snapshot[10]) or (key == 'bdot' and (not snapshot[9])) or (layer and (not . Pomija resztę tej iteracji i przechodzi do następnej.
                    name='H3 • '+metric_label(snapshot[1]) if key=='h3' else 'Obiekty BDOT10K' if key=='bdot' else layer.name
                    # Zapisuje wynik w name. Wybiera pierwszą wartość, gdy zachodzi key == 'h3', w przeciwnym razie drugą.
                    doc.setFont(bold,11);doc.drawString(24,y,name[:100]);y-=19
                    # Wywołuje doc.setFont z podanymi argumentami. Wywołuje doc.drawString z podanymi argumentami. Aktualizuje y z użyciem poprzedniej wartości i 19.
                    st=snapshot[12]['styles'].get(snapshot[1]) if key=='h3' else layer.style if layer else None
                    # Zapisuje wynik w st. Wybiera pierwszą wartość, gdy zachodzi key == 'h3', w przeciwnym razie drugą.
                    if st:labels=[f"{v:g} — {c}" for v,c in zip((st['min'],st['mid'],st['max']),st['colors'])]
                    # Wykonuje blok, gdy st. Zapisuje wynik w labels. Przetwarza elementy w pętli zapisanej wewnątrz wyrażenia. Warunek if ogranicza wybór, jeśli występuje.
                    elif key=='h3':labels=['IOP: −1 … −0,05 czerwony; −0,05 … +0,05 biały; +0,05 … +1 zielony'] if snapshot[1]=='iop_offroad' else ['Rosnąca wartość atrybutu: ciemny → jasny']
                    # Wykonuje blok, gdy key == 'h3'. Zapisuje wynik w labels. Wybiera pierwszą wartość, gdy zachodzi snapshot[1] == 'iop_offroad', w przeciwnym razie drugą.
                    else:labels=['Kolor: '+layer.color] if layer else ['Poligony żółte; linie pomarańczowe; punkty fioletowe']
                    # Wariant alternatywny. Zapisuje wynik w labels. Wybiera pierwszą wartość, gdy zachodzi layer, w przeciwnym razie drugą.
                    doc.setFont(regular,10)
                    # Wywołuje doc.setFont z podanymi argumentami.
                    for label in labels:doc.drawString(40,y,label);y-=16
                    # Pobiera kolejno elementy z labels i podstawia pod label. Wywołuje doc.drawString z podanymi argumentami. Aktualizuje y z użyciem poprzedniej wartości i 16.
                    y-=15
                    # Aktualizuje y z użyciem poprzedniej wartości i 15.
                    if y<90:doc.showPage();y=h-35
                    # Wykonuje blok, gdy y < 90. Wywołuje doc.showPage z podanymi argumentami. Zapisuje wynik w y. Oblicza h - 35.
                doc.save();return path
                # Wywołuje doc.save z podanymi argumentami. Kończy funkcję i zwraca path.
            # [NAUKA] Funkcja done grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
            # Wejście: path.
            # Ważne wywołania w tym bloku: win.destroy, messagebox.showinfo.
            def done(path):win.destroy();messagebox.showinfo('PDF','Zapisano:\n'+path)
            # Definiuje funkcję done. Ciało wykona się przy wywołaniu. Usuwa element razem z jego dziećmi. Wywołuje messagebox.showinfo z podanymi argumentami.
            self.run_job(work,done,win)
            # Wywołuje self.run_job z podanymi argumentami.
        btn=self.button(win,'Eksportuj PDF…',save)
        # Zapisuje wynik w btn. Wywołuje self.button z podanymi argumentami.
        self.button(win,'Pełny raport analityczny (dotychczasowy)',lambda:(win.destroy(),super(GISApp,self).export_report_pdf()))
        # Wywołuje self.button z podanymi argumentami.
