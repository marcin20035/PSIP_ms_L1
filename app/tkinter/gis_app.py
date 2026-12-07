"""Desktop GIS tools layered on the existing PSIP application."""
import copy
import json
import math
import queue
import threading
import tempfile
import shutil
from pathlib import Path
from dataclasses import replace
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, colorchooser
from contextlib import closing
from PIL import Image, ImageDraw, ImageTk
from psycopg2 import sql
from mapa_h3_tk import H3App, draw_map, open_db, fmt, metric_label, contains_point, Feature
from bdot_overlay import draw_bdot, MIN_DETAIL_SCALE
from bdot_names import code_label
from iop_ui import LoginView, iop_color
from gis_tools import (LocalLayer, LocalFeature, read_shp, write_points, lonlat,
                       distance_m, analysis_values, draw_local, ramp, hit_feature, point_style, draw_point)

class GISApp(H3App):
    # [NAUKA] Inicjalizuje obiekt: zapisuje stan, tworzy potrzebne elementy i rejestruje obsługę zdarzeń.
    # Wejście: self, root, mode. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: queue.Queue, super().__init__, root.title, self.canvas.bind, self.root.after.
    def __init__(self, root, mode='Prosty'):
        self.local_layers={};self.layer_order=['h3','bdot'];self.styles={}
        self.scene_cache={};self.extra_queue=queue.Queue();self.alive=True
        self.tool=None;self.tool_window=None;self.measure_points=[];self.point_target=None
        self.local_selected=None;self.light_mode=False;self.analysis_revision=0
        self.analysis_cache={};self.weight_values={};self.dialogs=[];self.legend_window=None
        self.scene_revision=0;self.coord_last=None;self.bdot_order=[]
        super().__init__(root,mode)
        root.title('PSIP • Atlas terenu i analiza GIS • v7 • TYLKO LOKALNIE')
        self.canvas.bind('<Motion>',self.cursor_motion,add='+')
        self.root.after(35,self._extra_poll)

    # [NAUKA] Funkcja _build_ui grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: super()._build_ui, tk.Frame, bar.pack, enumerate, status.pack.
    def _build_ui(self):
        super()._build_ui()
        outer=self.root.winfo_children()[1]
        bar=tk.Frame(self.root,bg='#142231',padx=15,pady=5)
        bar.pack(fill='x',before=outer)
        actions=[('Analiza / wagi',self.analysis_dialog),('Styl',self.style_dialog),
                 ('Szukaj atrybutów',self.search_dialog),('Warstwy / legenda',self.layers_dialog),
                 ('Wczytaj SHP',self.import_dialog),('Pomiar',self.measure_dialog),
                 ('Punkty → SHP',self.points_dialog),('Zoom do obiektu',lambda:self.search_dialog(True)),
                 ('Jasny / ciemny',self.theme_dialog),('Mapa PDF',self.export_report_pdf),
                 ('Asystent lokalny',self.agent_dialog),('Wyloguj',self.logout_dialog)]
        for i,(text,command) in enumerate(actions):
            tk.Button(bar,text=text,command=command,bg='#294154',fg='#eff7fa',
                      relief='flat',padx=9,pady=6,font=('Segoe UI',9)).grid(row=i//6,column=i%6,sticky='ew',padx=3,pady=2)
            bar.columnconfigure(i%6,weight=1)
        status=tk.Frame(self.root,bg='#142231');status.pack(fill='x',before=self.root.winfo_children()[-2])
        self.crs_var=tk.StringVar(value='EPSG:4326')
        ttk.Combobox(status,textvariable=self.crs_var,values=['EPSG:4326','EPSG:3857'],width=13,state='readonly').pack(side='left',padx=10)
        self.cursor_label=tk.Label(status,text='Kursor: —',bg='#142231',fg='#eff7fa');self.cursor_label.pack(side='left',padx=10)
        self.scale_label=tk.Label(status,text='Skala: —',bg='#142231',fg='#eff7fa');self.scale_label.pack(side='right',padx=15)

    # [NAUKA] Buduje okno narzędzia agent_dialog i wiąże jego kontrolki z funkcjami obsługi.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: open_agent.
    def agent_dialog(self):
        from agent_ui import open_agent
        open_agent(self)

    # [NAUKA] Tworzy dodatkowe okno narzędzia i ustawia jego położenie oraz obsługę wejścia.
    # Wejście: self, title, size. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: tk.Toplevel, win.title, win.transient, map, min.
    def modal(self,title,size='650x480'):
        win=tk.Toplevel(self.root);win.title(title);win.transient(self.root)
        width,height=map(int,size.split('x'))
        width=min(width,self.root.winfo_screenwidth()-40);height=min(height,self.root.winfo_screenheight()-80)
        x=max(0,min(self.root.winfo_screenwidth()-width,self.root.winfo_rootx()+(self.root.winfo_width()-width)//2))
        y=max(0,min(self.root.winfo_screenheight()-height-40,self.root.winfo_rooty()+(self.root.winfo_height()-height)//2))
        win.geometry(f'{width}x{height}+{x}+{y}')
        win.configure(bg='#eef2f6' if self.light_mode else '#142231')
        win.grab_set();self.dialogs.append(win)
        return win

    # [NAUKA] Funkcja text grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, parent, text. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: tk.Label, widget.pack, parent.cget.
    def text(self,parent,text):
        widget=tk.Label(parent,text=text,wraplength=760,justify='left',anchor='w',
                        bg=parent.cget('bg'),fg='#172b3a' if self.light_mode else '#eff7fa',font=('Segoe UI',10))
        widget.pack(fill='x',padx=14,pady=7);return widget

    # [NAUKA] Funkcja button grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, parent, text, command. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: ttk.Button, b.pack.
    def button(self,parent,text,command):
        b=ttk.Button(parent,text=text,command=command);b.pack(fill='x',padx=14,pady=5);return b

    # [NAUKA] Uruchamia pracę w osobnym wątku; wynik lub błąd przekazuje przez kolejkę do głównego wątku GUI.
    # Wejście: self, work, success, owner. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: threading.Thread(target=worker, daemon=True).start, self.extra_queue.put, threading.Thread, work, str.
    def run_job(self,work,success,owner=None):
        # [NAUKA] Wykonuje etap pracy poza głównym przepływem GUI; wynik jest przekazywany przez mechanizm komunikacji użyty poniżej.
        # Ważne wywołania w tym bloku: self.extra_queue.put, work, str.
        def worker():
            try:self.extra_queue.put((success,work(),None,owner))
            except Exception as exc:self.extra_queue.put((success,None,str(exc),owner))
        threading.Thread(target=worker,daemon=True).start()

    # [NAUKA] Odbiera wyniki prac w tle i wykonuje aktualizację GUI; ponawia odczyt kolejki przez root.after.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: range, self.root.after, self.extra_queue.get_nowait, messagebox.showerror, fn.
    def _extra_poll(self):
        if not self.alive:return
        for _ in range(8):
            try:fn,result,error,owner=self.extra_queue.get_nowait()
            except queue.Empty:break
            if owner is not None and not owner.winfo_exists():continue
            if error:messagebox.showerror('Narzędzie GIS',error,parent=owner or self.root)
            else:fn(result)
        if self.scale>0 and self.current_ds:
            latitude=lonlat(*self.center)[1]
            denom=abs(math.cos(math.radians(latitude)))/self.scale*self.root.winfo_fpixels('1i')/.0254
            label='Skala ≈ 1:'+fmt(round(denom))
            if self.scale_label.cget('text')!=label:self.scale_label.configure(text=label)
        self.root.after(35,self._extra_poll)

    # [NAUKA] Obsługuje ruch kursora i aktualizuje jego współrzędne w wybranym układzie.
    # Wejście: self, event. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.world_point, self.cursor_label.configure, self.crs_var.get, lonlat.
    def cursor_motion(self,event):
        if not self.current_ds:return
        point=self.world_point(event.x,event.y)
        if self.crs_var.get()=='EPSG:4326':
            x,y=lonlat(*point);text=f'Długość: {x:.6f}°   Szerokość: {y:.6f}°'
        else:text=f'X: {point[0]:.2f} m   Y: {point[1]:.2f} m'
        self.cursor_label.configure(text=text)

    # [NAUKA] Przelicza piksele kursora na współrzędne mapy na podstawie środka i skali widoku.
    # Wejście: self, x, y. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self._canvas_size.
    def world_point(self,x,y):
        w,h=self._canvas_size();return self.center[0]+(x-w/2)/self.scale,self.center[1]-(y-h/2)/self.scale

    # [NAUKA] Robi kopię ustawień warstw potrzebnych do renderowania w tle, aby worker nie czytał bezpośrednio widżetów Tkinter.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: sorted, dict, self.bdot_order.append, tuple, copy.deepcopy.
    def snapshot_scene(self):
        for name in sorted(self.bdot_kinds):
            if name not in self.bdot_order:self.bdot_order.append(name)
        return dict(order=tuple(self.layer_order),locals={k:replace(v,features=list(v.features),style=copy.deepcopy(v.style)) for k,v in self.local_layers.items()},
                    styles=copy.deepcopy(self.styles),revision=self.scene_revision,light=self.light_mode,bdot_order=tuple(self.bdot_order))

    # [NAUKA] Funkcja _start_render grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, version. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self._async, self._canvas_size, self.osm_var.get, self.opacity_var.get, self.show_h3.get.
    def _start_render(self,version):
        self.render_after_id=None
        if not self.current_ds or version!=self.render_version or self.render_busy or self.zoom_goal or self.drag_start:return
        self.render_busy=True
        overlay=self.bdot_features if self.bdot_var.get() and self.scale>=MIN_DETAIL_SCALE else ()
        self._async(self._scene_worker,version,self.current_ds,self.active_metric,self.center,self.scale,
                    self._canvas_size(),self.osm_var.get(),self.opacity_var.get(),overlay,self.show_h3.get(),self.osm_tiles,self.snapshot_scene())

    # [NAUKA] Łączy podkład i widoczne warstwy w ustalonej kolejności; korzysta z pamięci podręcznej obrazów warstw.
    # Wejście: self, ds, metric, center, scale, size, show_base, opacity, bdot, show_h3, provider, scene, network, cache. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: Image.new, scene['locals'].get, Image.alpha_composite, image.convert, id.
    def render_scene(self,ds,metric,center,scale,size,show_base,opacity,bdot,show_h3,provider,scene,network=True,cache=True):
        image=provider.compose(center,scale,size,allow_network=network).convert('RGBA') if show_base else Image.new('RGBA',size,'#e6edf2' if scene['light'] else '#091824')
        count=0;maximum=0
        # Only geometry/style changes invalidate vector rasterization, not incoming tiles.
        for key in scene['order']:
            local=scene['locals'].get(key)
            if key=='h3' and not show_h3 or key=='bdot' and not bdot or local and not local.visible:continue
            signature=(id(ds),metric,center,scale,size,opacity,key,scene['revision'],id(bdot))
            entry=self.scene_cache.get(key) if cache else None
            if entry is not None and entry[0]==signature:layer,n,mx=entry[1:4]
            else:
                n=0;mx=0
                if key=='h3':
                    style=scene['styles'].get(metric)
                    layer,n,mx=draw_map(ds,metric,center,scale,size,overlay_alpha=opacity,transparent=True,
                                       color_fn=(lambda value: ramp(value,style)) if style else None)
                elif key=='bdot':
                    rank={name:i for i,name in enumerate(scene.get('bdot_order',()))}
                    ordered=sorted(bdot,key=lambda f:rank.get(f.layer,-1))
                    layer=draw_bdot(Image.new('RGBA',size),ordered,center,scale,size)
                elif local:layer=draw_local(local,center,scale,size)
                else:continue
                if cache:self.scene_cache[key]=(signature,layer,n,mx,ds,bdot)
            if key=='h3':count,maximum=n,mx
            image=Image.alpha_composite(image,layer)
        return image.convert('RGB'),count,maximum

    # [NAUKA] Wykonuje etap pracy poza głównym przepływem GUI; wynik jest przekazywany przez mechanizm komunikacji użyty poniżej.
    # Wejście: self, version, ds, metric, center, scale, size, show_base, opacity, bdot, show_h3, provider, scene. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.render_scene, image.resize, self.messages.put, max, str.
    def _scene_worker(self,version,ds,metric,center,scale,size,show_base,opacity,bdot,show_h3,provider,scene):
        try:
            image,n,mx=self.render_scene(ds,metric,center,scale,size,show_base,opacity,bdot,show_h3,provider,scene)
            small=image.resize((max(8,size[0]//2),max(8,size[1]//2)),Image.Resampling.BILINEAR)
            self.messages.put(('render',version,image,small,center,scale,size,n,mx))
        except Exception as exc:self.messages.put(('render_error',str(exc)))

    # [NAUKA] Unieważnia zapamiętany obraz warstw i planuje ponowne rysowanie po zmianie danych lub stylu.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.scene_cache.clear, self.schedule_render, self.legend_window.winfo_exists, self.refresh_layers.
    def changed(self):
        self.scene_revision+=1;self.scene_cache.clear();self.schedule_render(40)
        if self.legend_window and self.legend_window.winfo_exists():self.refresh_layers()

    # [NAUKA] Odbiera komunikaty wątku roboczego i aktualizuje widok aplikacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: super()._poll, self.map_key.place_forget, super, self.legend_label.cget, self.legend_label.configure.
    def _poll(self):
        if not self.alive:return
        super()._poll()
        if self.active_metric in self.styles:
            st=self.styles[self.active_metric]
            label=f"Zakres stylu: {fmt(st['min'])} → {fmt(st['mid'])} → {fmt(st['max'])}"
            if self.legend_label.cget('text')!=label:
                self.legend_label.configure(text=label);self._legend_draw()
            self.map_key.place_forget()

    # [NAUKA] Funkcja _legend_draw grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: c.delete, max, range, super()._legend_draw, c.winfo_width.
    def _legend_draw(self):
        if self.active_metric not in self.styles:return super()._legend_draw()
        c=self.legend_canvas;c.delete('all');w=max(1,c.winfo_width());st=self.styles[self.active_metric]
        for x in range(w):
            color=ramp(st['min']+(st['max']-st['min'])*x/max(1,w-1),st)
            c.create_line(x,0,x,15,fill='#%02x%02x%02x'%color)

    # [NAUKA] Funkcja layer_choices grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: metric_label, self.local_layers.items.
    def layer_choices(self):
        return {'H3 — '+(metric_label(self.active_metric) if self.active_metric else 'IOP v2'):'h3',
                **{v.name+' ['+k[-5:]+']':k for k,v in self.local_layers.items()}}

    # [NAUKA] Buduje okno narzędzia layers_dialog i wiąże jego kontrolki z funkcjami obsługi.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.modal, self.text, ttk.Treeview, self.layer_tree.pack, self.button.
    def layers_dialog(self):
        if self.legend_window and self.legend_window.winfo_exists():self.legend_window.lift();return
        win=self.modal('Hierarchia warstw i legendy','650x590');self.legend_window=win
        self.text(win,'Najwyższa pozycja jest rysowana na wierzchu. Podkład mapowy pozostaje na dole. Rozwiń warstwę, aby zobaczyć legendę.')
        self.layer_tree=ttk.Treeview(win,show='tree',selectmode='browse');self.layer_tree.pack(fill='both',expand=True,padx=14,pady=8)
        for label,delta in [('↑ Przenieś wyżej',1),('↓ Przenieś niżej',-1)]:
            self.button(win,label,lambda d=delta:self.move_layer(d))
        self.button(win,'Pokaż / ukryj zaznaczoną warstwę',self.toggle_layer)
        self.refresh_layers()

    # [NAUKA] Funkcja refresh_layers grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: tree.delete, sorted, reversed, tree.insert, self.local_layers.get.
    def refresh_layers(self):
        tree=self.layer_tree;tree.delete(*tree.get_children())
        self.legend_icons=[]
        for name in sorted(self.bdot_kinds):
            if name not in self.bdot_order:self.bdot_order.append(name)
        for key in reversed(self.layer_order):
            local=self.local_layers.get(key)
            point_legend=None
            name=('H3 • '+self.active_level) if key=='h3' else 'Obiekty BDOT10K' if key=='bdot' else local.name
            visible=self.show_h3.get() if key=='h3' else self.bdot_var.get() if key=='bdot' else local.visible
            tree.insert('','end',iid=key,text=('☑ ' if visible else '☐ ')+name,open=True)
            if key=='h3':
                style=self.styles.get(self.active_metric)
                if style:labels=[f"{v:g} — {c}" for v,c in zip((style['min'],style['mid'],style['max']),style['colors'])]
                elif self.active_metric=='iop_offroad':labels=['Czerwony: −1 … −0,05','Biały: −0,05 … +0,05','Zielony: +0,05 … +1']
                else:labels=['Rosnące wartości: ciemny → jasny','Atrybut: '+metric_label(self.active_metric or '')]
            elif key=='bdot':labels=['Powierzchnie: żółte','Linie: pomarańczowe','Punkty: fioletowe']
            elif local.style:labels=[local.style['field']]+[f'{v:g} — {c}' for v,c in zip((local.style['min'],local.style['mid'],local.style['max']),local.style['colors'])]
            elif local.editable or local.features and all(f.geometry['type'] in ('Point','MultiPoint') for f in local.features):
                point_legend=list(dict.fromkeys(point_style(f,local.color,local.point_size,local.point_symbol) for f in local.features))[:20]
                if not point_legend:point_legend=[(local.color,local.point_size,local.point_symbol)]
                names={'circle':'koło','square':'kwadrat','triangle':'trójkąt','diamond':'romb','cross':'krzyż'}
                labels=[f'{names[symbol]} • {size} px • {color}' for color,size,symbol in point_legend]
            else:labels=['Kolor: '+local.color,f'Obiektów: {len(local.features)}']
            if key=='h3':swatches=style['colors'] if style else ['#d73027','#ffffff','#1a9850'] if self.active_metric=='iop_offroad' else ['#1c3040','#d2f76a']
            elif key=='bdot':swatches=['#f8c656','#ee7151','#a66fed']
            else:swatches=[p[0] for p in point_legend] if point_legend else ['#9eb2c4']+local.style['colors'] if local.style else [local.color]
            for i,label in enumerate(labels):
                icon=ImageTk.PhotoImage(Image.new('RGB',(14,14),swatches[min(i,len(swatches)-1)]))
                self.legend_icons.append(icon);tree.insert(key,'end',text=label,image=icon)
            if key=='bdot':
                for name in reversed(self.bdot_order):
                    node='bdot:'+name
                    tree.insert(key,'end',iid=node,text=('☑ ' if name in self.bdot_selected else '☐ ')+code_label(name,not self.simple_mode),open=False)
                    kind=self.bdot_kinds.get(name,'polygon');color={'polygon':'#f8c656','line':'#ee7151','point':'#a66fed'}.get(kind,'#ffffff')
                    icon=ImageTk.PhotoImage(Image.new('RGB',(14,14),color));self.legend_icons.append(icon)
                    tree.insert(node,'end',text={'polygon':'Powierzchnia','line':'Linia','point':'Punkt'}.get(kind,kind),image=icon)
        tree.insert('','end',iid='background',text='Podkład: '+self.background_var.get(),open=True)
        tree.insert('background','end',text=self.osm_tiles.attribution)

    # [NAUKA] Funkcja chosen_layer grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.layer_tree.selection, key.startswith, self.layer_tree.parent.
    def chosen_layer(self):
        selected=self.layer_tree.selection()
        if not selected:return None
        key=selected[0]
        if key.startswith('bdot:'):return key
        return self.layer_tree.parent(key) or key

    # [NAUKA] Funkcja move_layer grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, delta. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.chosen_layer, self.layer_order.index, max, self.changed, self.layer_tree.selection_set.
    def move_layer(self,delta):
        key=self.chosen_layer()
        if key and key.startswith('bdot:'):
            name=key.split(':',1)[1];selected=list(self.bdot_order)
            i=selected.index(name);j=max(0,min(len(selected)-1,i+delta));other=selected[j]
            a,b=self.bdot_order.index(name),self.bdot_order.index(other)
            self.bdot_order[a],self.bdot_order[b]=self.bdot_order[b],self.bdot_order[a]
            self.changed();self.layer_tree.selection_set(key);return
        if key not in self.layer_order:return
        i=self.layer_order.index(key);j=max(0,min(len(self.layer_order)-1,i+delta))
        self.layer_order[i],self.layer_order[j]=self.layer_order[j],self.layer_order[i]
        self.changed();self.layer_tree.selection_set(key)

    # [NAUKA] Funkcja toggle_layer grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.chosen_layer, self.changed, key.startswith, self.sync_quick_layers, self._invalidate_bdot.
    def toggle_layer(self):
        key=self.chosen_layer()
        if key and key.startswith('bdot:'):
            name=key.split(':',1)[1]
            if name in self.bdot_selected:self.bdot_selected.discard(name)
            else:self.bdot_selected.add(name)
            self.sync_quick_layers();self._invalidate_bdot()
        elif key=='h3':self.show_h3.set(not self.show_h3.get())
        elif key=='bdot':self.bdot_var.set(not self.bdot_var.get());self._on_bdot_changed()
        elif key=='background':self.osm_var.set(not self.osm_var.get());self._on_osm_changed()
        elif key in self.local_layers:self.local_layers[key].visible=not self.local_layers[key].visible
        self.changed()

    # [NAUKA] Buduje okno narzędzia style_dialog i wiąże jego kontrolki z funkcjami obsługi.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.modal, self.layer_choices, self.text, tk.StringVar, ttk.Combobox.
    def style_dialog(self):
        win=self.modal('Styl — zakres wartości i kolory','650x650');choices=self.layer_choices()
        self.text(win,'Wybierz warstwę. Zakres wpływa tylko na prezentację, nie zmienia wartości analizy.')
        target=tk.StringVar(value=next(iter(choices)));ttk.Combobox(win,textvariable=target,values=list(choices),state='readonly').pack(fill='x',padx=14)
        field=tk.StringVar();fieldbox=ttk.Combobox(win,textvariable=field,state='readonly');fieldbox.pack(fill='x',padx=14,pady=8)
        values=[tk.StringVar(value=x) for x in ('-1','0','1')]
        for title,var in zip(('Minimum','Wartość środkowa','Maksimum'),values):
            self.text(win,title);ttk.Entry(win,textvariable=var).pack(fill='x',padx=14)
        colors=['#d73027','#ffffff','#1a9850'];buttons=[]
        # [NAUKA] Funkcja pick grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Wejście: i.
        # Ważne wywołania w tym bloku: colorchooser.askcolor, buttons[i].configure.
        def pick(i):
            color=colorchooser.askcolor(colors[i],parent=win)[1]
            if color:colors[i]=color;buttons[i].configure(text=color)
        row=tk.Frame(win,bg=win.cget('bg'));row.pack(fill='x',padx=14,pady=12)
        for i in range(3):
            b=ttk.Button(row,text=colors[i],command=lambda j=i:pick(j));b.pack(side='left',expand=True,fill='x');buttons.append(b)
        # [NAUKA] Funkcja load grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Ważne wywołania w tym bloku: zip, target.get, field.set, self.styles.get, b.configure.
        def load(*_):
            key=choices[target.get()]
            if key=='h3':
                fieldbox['values']=[self.active_metric or 'iop_offroad'];field.set(self.active_metric or 'iop_offroad');st=self.styles.get(field.get())
            else:
                local=self.local_layers[key];fieldbox['values']=['Jednolity kolor']+local.fields;field.set('Jednolity kolor');st=local.style
            if st:
                field.set(st.get('field',field.get()))
                for var,val in zip(values,(st['min'],st['mid'],st['max'])):var.set(str(val))
                colors[:]=st['colors']
            for b,c in zip(buttons,colors):b.configure(text=c)
        target.trace_add('write',load);load()
        # [NAUKA] Zapisuje wagi i wyniki IOP v1 dla trzech siatek. Zatwierdza transakcję dopiero po kontrolach wyników.
        # Ważne wywołania w tym bloku: self.changed, win.destroy, target.get, dict, messagebox.showerror.
        def apply():
            try:
                key=choices[target.get()]
                if key!='h3' and field.get()=='Jednolity kolor':
                    self.local_layers[key].color=colors[0];self.local_layers[key].style=None
                else:
                    lo,mid,hi=[float(v.get().replace(',','.')) for v in values]
                    if not all(map(math.isfinite,(lo,mid,hi))) or not lo<mid<hi:raise ValueError('Wymagane: minimum < środek < maksimum.')
                    st=dict(min=lo,mid=mid,max=hi,colors=list(colors),field=field.get())
                    if key=='h3':self.styles[self.active_metric]=st
                    else:
                        numeric=False
                        for feature in self.local_layers[key].features:
                            try:numeric=math.isfinite(float(feature.attributes.get(field.get())))
                            except (ValueError,TypeError):continue
                            if numeric:break
                        if not numeric:raise ValueError('Wybrane pole nie zawiera wartości liczbowych. Wybierz inne pole lub jednolity kolor.')
                        self.local_layers[key].style=st
                self.changed();win.destroy()
            except ValueError as exc:messagebox.showerror('Styl',str(exc),parent=win)
        self.button(win,'Zastosuj styl',apply)
        # [NAUKA] Funkcja reset grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Ważne wywołania w tym bloku: self.changed, win.destroy, target.get, self.styles.pop.
        def reset():
            key=choices[target.get()]
            if key=='h3':self.styles.pop(self.active_metric,None)
            else:self.local_layers[key].style=None
            self.changed();win.destroy()
        self.button(win,'Przywróć styl domyślny',reset)
        self.button(win,'Kolor, wielkość i symbol punktów…',lambda:(win.destroy(),self.point_style_dialog()))

    # [NAUKA] Pozwala wybrać kolor, rozmiar i symbol punktów całej warstwy albo wskazanego punktu.
    # Wejście: self, layer_key. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.root.grab_current, self.modal, win.bind, self.text, tk.StringVar.
    def point_style_dialog(self,layer_key=None):
        layers={layer.name+' ['+key[-5:]+']':key for key,layer in self.local_layers.items()
                if layer.editable or layer.features and all(f.geometry['type'] in ('Point','MultiPoint') for f in layer.features)}
        if not layers:
            messagebox.showinfo('Styl punktów','Najpierw utwórz lub wczytaj warstwę punktową.');return
        parent_modal=self.root.grab_current()
        win=self.modal('Styl punktów — kolor, wielkość i symbol','600x550')
        # [NAUKA] Funkcja restore_grab grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Wejście: event.
        # Ważne wywołania w tym bloku: parent_modal.winfo_exists, parent_modal.grab_set, parent_modal.state.
        def restore_grab(event):
            if event.widget is win and parent_modal and parent_modal.winfo_exists() and parent_modal.state()!='withdrawn':parent_modal.grab_set()
        win.bind('<Destroy>',restore_grab)
        self.text(win,'Zmień całą warstwę albo pojedynczy punkt zaznaczony wcześniej na mapie. Rozmiar podany jest w pikselach.')
        selected_key=layer_key or (self.local_selected[0] if self.local_selected else next(iter(layers.values())))
        choice=tk.StringVar(value=next((name for name,key in layers.items() if key==selected_key),next(iter(layers))))
        ttk.Combobox(win,textvariable=choice,values=list(layers),state='readonly').pack(fill='x',padx=14,pady=5)
        scope=tk.StringVar(value='Cała warstwa')
        scope_box=ttk.Combobox(win,textvariable=scope,state='readonly');scope_box.pack(fill='x',padx=14,pady=5)
        symbols={'Koło':'circle','Kwadrat':'square','Trójkąt':'triangle','Romb':'diamond','Krzyż':'cross'}
        symbol=tk.StringVar(value='Koło');ttk.Combobox(win,textvariable=symbol,values=list(symbols),state='readonly').pack(fill='x',padx=14,pady=6)
        color=tk.StringVar(value='#e83e8c');diameter=tk.DoubleVar(value=10)
        size_label=self.text(win,'Wielkość: 10 px')
        ttk.Scale(win,from_=4,to=48,variable=diameter).pack(fill='x',padx=18,pady=8)
        preview=tk.Canvas(win,height=100,bg='#263847',highlightthickness=0);preview.pack(fill='x',padx=14,pady=8)
        # [NAUKA] Funkcja repaint grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Ważne wywołania w tym bloku: int, size_label.configure, Image.new, draw_point, ImageTk.PhotoImage.
        def repaint(*_):
            size=int(round(diameter.get()));size_label.configure(text=f'Wielkość: {size} px')
            image=Image.new('RGBA',(130,90),'#263847');draw_point(ImageDraw.Draw(image),65,45,color.get(),size,symbols[symbol.get()])
            preview.image=ImageTk.PhotoImage(image);preview.delete('all');preview.create_image(280,50,image=preview.image)
        # [NAUKA] Funkcja choose_color grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Ważne wywołania w tym bloku: colorchooser.askcolor, color.set, color.get.
        def choose_color():
            result=colorchooser.askcolor(color.get(),parent=win)[1]
            if result:color.set(result)
        self.button(win,'Wybierz kolor…',choose_color)
        # [NAUKA] Funkcja load grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Ważne wywołania w tym bloku: point_style, color.set, diameter.set, symbol.set, repaint.
        def load(*_):
            key=layers[choice.get()];layer=self.local_layers[key]
            options=['Cała warstwa']
            if self.local_selected and self.local_selected[0]==key and self.local_selected[1]<len(layer.features):options.append('Zaznaczony punkt')
            scope_box['values']=options
            if scope.get() not in options:scope.set('Cała warstwa')
            feature=layer.features[self.local_selected[1]] if scope.get()=='Zaznaczony punkt' else LocalFeature({}, {}, ())
            c,size,shape=point_style(feature,layer.color,layer.point_size,layer.point_symbol)
            color.set(c);diameter.set(size);symbol.set(next(name for name,value in symbols.items() if value==shape));repaint()
        choice.trace_add('write',load);scope.trace_add('write',load)
        for var in (diameter,color,symbol):var.trace_add('write',repaint)
        if self.local_selected and self.local_selected[0]==selected_key:scope.set('Zaznaczony punkt')
        load()
        # [NAUKA] Zapisuje wagi i wyniki IOP v1 dla trzech siatek. Zatwierdza transakcję dopiero po kontrolach wyników.
        # Ważne wywołania w tym bloku: int, self.changed, win.destroy, choice.get, round.
        def apply():
            key=layers[choice.get()];layer=self.local_layers[key];size=int(round(diameter.get()));shape=symbols[symbol.get()]
            if scope.get()=='Zaznaczony punkt':
                if not self.local_selected or self.local_selected[0]!=key or self.local_selected[1]>=len(layer.features):return
                indices=[self.local_selected[1]]
            else:
                indices=range(len(layer.features));layer.color=color.get();layer.point_size=size;layer.point_symbol=shape;layer.style=None
            for i in indices:
                f=layer.features[i];attrs=dict(f.attributes,ps_color=color.get(),ps_size=size,ps_symbol=shape)
                layer.features[i]=replace(f,attributes=attrs)
            for field in ('ps_color','ps_size','ps_symbol'):
                if field not in layer.fields:layer.fields.append(field)
            layer.revision+=1
            if layer.editable:layer.dirty=True
            self.changed();win.destroy()
        self.button(win,'Zastosuj styl punktów',apply)

    # [NAUKA] Buduje okno narzędzia import_dialog i wiąże jego kontrolki z funkcjami obsługi.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.modal, self.text, tk.StringVar, ttk.Entry(win, textvariable=path).pack, self.button.
    def import_dialog(self):
        win=self.modal('Wczytaj warstwę SHP','650x390')
        self.text(win,'Wybierz SHP. Pliki .dbf, .shx oraz .prj powinny znajdować się w tym samym folderze.')
        path=tk.StringVar();ttk.Entry(win,textvariable=path).pack(fill='x',padx=14)
        # [NAUKA] Funkcja browse grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Ważne wywołania w tym bloku: filedialog.askopenfilename, path.set.
        def browse():
            value=filedialog.askopenfilename(parent=win,filetypes=[('Shapefile','*.shp')])
            if value:path.set(value)
        self.button(win,'Przeglądaj pliki i foldery…',browse)
        self.text(win,'Układ źródłowy tylko gdy brak .prj (np. EPSG:2180):')
        crs=tk.StringVar();ttk.Entry(win,textvariable=crs).pack(fill='x',padx=14)
        self.text(win,'Kodowanie DBF, gdy brak pliku .cpg:')
        encoding=tk.StringVar(value='utf-8');ttk.Combobox(win,textvariable=encoding,values=['utf-8','cp1250','cp1252'],state='readonly').pack(fill='x',padx=14)
        # [NAUKA] Funkcja load grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Ważne wywołania w tym bloku: btn.configure, self._set_status, self.run_job, path.get, crs.get.
        def load():
            file,epsg,enc=path.get(),crs.get(),encoding.get()
            if not file:return
            btn.configure(state='disabled');self._set_status('Wczytywanie SHP w tle…')
            # [NAUKA] Funkcja done grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
            # Wejście: layer.
            # Ważne wywołania w tym bloku: self.layer_order.append, self.changed, self.zoom_bounds, win.destroy.
            def done(layer):
                self.local_layers[layer.key]=layer;self.layer_order.append(layer.key);self.changed();self.zoom_bounds(layer.bounds);win.destroy()
            # [NAUKA] Funkcja work grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
            # Ważne wywołania w tym bloku: read_shp, self.extra_queue.put, btn.configure.
            def work():
                try:return read_shp(file,epsg,enc)
                except Exception:
                    self.extra_queue.put((lambda _:btn.configure(state='normal'),None,None,win));raise
            self.run_job(work,done,win)
        btn=self.button(win,'Wczytaj warstwę',load)

    # [NAUKA] Funkcja zoom_bounds grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, bounds. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self._canvas_size, min, self.preview, self.schedule_render, self._schedule_bdot.
    def zoom_bounds(self,bounds):
        if not bounds:return
        a,b,c,d=bounds;w,h=self._canvas_size();self.center=((a+c)/2,(b+d)/2)
        self.scale=min(25,w/max(100,(c-a)*1.3),h/max(100,(d-b)*1.3));self.zoom_goal=None
        self.preview();self.schedule_render(0);self._schedule_bdot(200)

    # [NAUKA] Buduje okno narzędzia search_dialog i wiąże jego kontrolki z funkcjami obsługi.
    # Wejście: self, zoom. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.modal, self.layer_choices, tk.StringVar, self.text, ttk.Combobox.
    def search_dialog(self,zoom=False):
        win=self.modal('Zoom do obiektu' if zoom else 'Wyszukiwanie w atrybutach','850x580')
        choices=self.layer_choices();target=tk.StringVar(value=next(iter(choices)))
        self.text(win,'Wybierz warstwę i pole. Wyszukiwanie obejmuje również warstwy SHP. Wyniki można wskazać i przybliżyć.')
        ttk.Combobox(win,textvariable=target,values=list(choices),state='readonly').pack(fill='x',padx=14)
        field=tk.StringVar();box=ttk.Combobox(win,textvariable=field,state='readonly');box.pack(fill='x',padx=14,pady=6)
        query=tk.StringVar();ttk.Entry(win,textvariable=query).pack(fill='x',padx=14,pady=6)
        results=ttk.Treeview(win,columns=('id','value'),show='headings',height=12)
        results.heading('id',text='Obiekt');results.heading('value',text='Wartość');results.pack(fill='both',expand=True,padx=14)
        matches=[];request=[0]
        # [NAUKA] Funkcja fields grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Ważne wywołania w tym bloku: results.delete, matches.clear, field.set, target.get, results.get_children.
        def fields(*_):
            request[0]+=1;results.delete(*results.get_children());matches.clear();key=choices[target.get()]
            names=['h3_id']+list(self.available_metrics) if key=='h3' else self.local_layers[key].fields
            box['values']=names;field.set(names[0] if names else '')
        target.trace_add('write',fields);fields()
        # [NAUKA] Funkcja search grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Ważne wywołania w tym bloku: field.get, query.get().casefold, dict, self.local_layers.get, self.run_job.
        def search():
            request[0]+=1;version=request[0];key=choices[target.get()];column=field.get();term=query.get().casefold()
            ds=self.current_ds;cfg=dict(self.cfg or {})
            if key=='h3' and not ds:return
            local=self.local_layers.get(key);local_features=list(local.features) if local else []
            # [NAUKA] Funkcja work grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
            # Ważne wywołania w tym bloku: closing, str(value).casefold, open_db, conn.cursor, cur.execute.
            def work():
                found=[];total=0
                if key=='h3':
                    with closing(open_db(cfg)) as conn:
                        with conn.cursor() as cur:
                            cur.execute(sql.SQL('SELECT h3_id,{} FROM grid.{}').format(sql.Identifier(column),sql.Identifier(ds.table)))
                            records=cur.fetchall()
                    rows=((str(hid),value,ds.lookup[str(hid)].bbox) for hid,value in records if str(hid) in ds.lookup)
                else:rows=((str(i),f.attributes.get(column,''),f.bbox) for i,f in enumerate(local_features))
                for hid,value,bounds in rows:
                    if term in str(value).casefold():
                        total+=1
                        if len(found)<500:found.append((hid,str(value),bounds))
                return found,total
            # [NAUKA] Funkcja done grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
            # Wejście: data.
            # Ważne wywołania w tym bloku: results.delete, enumerate, note.configure, results.insert, results.get_children.
            def done(data):
                if version!=request[0]:return
                matches[:]=data[0];results.delete(*results.get_children())
                for i,(hid,value,_) in enumerate(matches):results.insert('','end',iid=str(i),values=(hid,value))
                note.configure(text=f'Wyników: {data[1]} • wyświetlono {len(matches)}')
            self.run_job(work,done,win)
        self.button(win,'Szukaj',search);note=self.text(win,'')
        # [NAUKA] Funkcja focus grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Ważne wywołania w tym bloku: results.selection, self.zoom_bounds, self._selection_outline, win.destroy, int.
        def focus():
            selected=results.selection()
            if not selected:return
            hid,value,bounds=matches[int(selected[0])];self.zoom_bounds(bounds)
            key=choices[target.get()]
            if key=='h3':self.selected_id=hid
            else:self.local_selected=(key,int(hid))
            self._selection_outline();win.destroy()
        self.button(win,'Zoom do zaznaczonego obiektu',focus)
        results.bind('<Double-1>',lambda e:focus())
        if zoom:search()

    # [NAUKA] Funkcja start_map_tool grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, win, mode. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: win.grab_release, win.withdraw, self.canvas.configure, self._set_status, self.root.bind.
    def start_map_tool(self,win,mode):
        self.tool=mode;self.tool_window=win;win.grab_release();win.withdraw()
        self.canvas.configure(cursor='crosshair');self._set_status('Wskaż punkty na mapie. Esc — zakończ wybieranie.')
        self.root.bind('<Escape>',lambda e:self.finish_map_tool())

    # [NAUKA] Funkcja finish_map_tool grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.canvas.configure, self.root.unbind, self.tool_window.winfo_exists, self.tool_window.deiconify, self.tool_window.grab_set.
    def finish_map_tool(self):
        self.tool=None;self.canvas.configure(cursor='fleur');self.root.unbind('<Escape>')
        if self.tool_window and self.tool_window.winfo_exists():self.tool_window.deiconify();self.tool_window.grab_set()

    # [NAUKA] Buduje okno narzędzia measure_dialog i wiąże jego kontrolki z funkcjami obsługi.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.modal, self.text, self.button, self.canvas.delete, self.start_map_tool.
    def measure_dialog(self):
        win=self.modal('Pomiar odległości między dwoma punktami','580x300')
        self.text(win,'Wskaż dwa punkty na mapie. Wynik to odległość geodezyjna w metrach (WGS84).')
        self.measure_label=self.text(win,'Odległość: —')
        # [NAUKA] Funkcja begin grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Ważne wywołania w tym bloku: self.canvas.delete, self.start_map_tool.
        def begin():self.measure_points=[];self.canvas.delete('measure');self.start_map_tool(win,'measure')
        self.button(win,'Wskaż dwa punkty',begin)
        self.button(win,'Wyczyść pomiar',lambda:(self.measure_points.clear(),self.canvas.delete('measure'),self.measure_label.configure(text='Odległość: —')))

    # [NAUKA] Buduje okno narzędzia points_dialog i wiąże jego kontrolki z funkcjami obsługi.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.modal, self.text, tk.StringVar, ttk.Entry(win, textvariable=name).pack, ttk.Combobox.
    def points_dialog(self):
        win=self.modal('Warstwa punktowa — tworzenie i zapis SHP','650x520')
        self.text(win,'Utwórz warstwę, dodaj punkty kliknięciem i zapisz komplet SHP w EPSG:4326.')
        name=tk.StringVar(value='Moje punkty');ttk.Entry(win,textvariable=name).pack(fill='x',padx=14)
        choice=tk.StringVar();box=ttk.Combobox(win,textvariable=choice,state='readonly');box.pack(fill='x',padx=14,pady=8)
        keys={}
        # [NAUKA] Funkcja refresh grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Ważne wywołania w tym bloku: keys.clear, keys.update, list, choice.get, choice.set.
        def refresh():
            keys.clear();keys.update({l.name+' ['+k[-5:]+']':k for k,l in self.local_layers.items() if l.editable})
            box['values']=list(keys)
            if choice.get() not in keys:choice.set(next(iter(keys),''))
        refresh()
        # [NAUKA] Funkcja create grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Ważne wywołania w tym bloku: LocalLayer, self.layer_order.append, refresh, choice.set, self.changed.
        def create():
            layer=LocalLayer(name.get().strip() or 'Moje punkty',fields=['id','name'],editable=True,color='#e83e8c')
            self.local_layers[layer.key]=layer;self.layer_order.append(layer.key);refresh();choice.set(next(n for n,k in keys.items() if k==layer.key));self.changed()
        self.button(win,'Utwórz nową warstwę punktową',create)
        # [NAUKA] Funkcja add grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Ważne wywołania w tym bloku: self.start_map_tool, choice.get, create.
        def add():
            if choice.get() not in keys:create()
            self.point_target=keys[choice.get()];self.start_map_tool(win,'points')
        self.button(win,'Dodawaj punkty na mapie (Esc kończy)',add)
        # [NAUKA] Funkcja undo grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Ważne wywołania w tym bloku: choice.get, layer.features.pop, self.changed.
        def undo():
            if choice.get() in keys:
                layer=self.local_layers[keys[choice.get()]]
                if layer.features:layer.features.pop();layer.dirty=True;layer.revision+=1;self.changed()
        self.button(win,'Cofnij ostatni punkt',undo)
        self.button(win,'Styl punktów: kolor / wielkość / symbol…',lambda:self.point_style_dialog(keys.get(choice.get())))
        # [NAUKA] Funkcja save grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Ważne wywołania w tym bloku: filedialog.asksaveasfilename, list, dict, self.run_job, choice.get.
        def save():
            if choice.get() not in keys:return
            layer=self.local_layers[keys[choice.get()]]
            if not layer.features:messagebox.showinfo('Punkty','Dodaj przynajmniej jeden punkt.',parent=win);return
            dest=filedialog.asksaveasfilename(parent=win,defaultextension='.shp',filetypes=[('Shapefile','*.shp')],initialfile=layer.name+'.shp')
            if not dest:return
            paths=[Path(dest).with_suffix(ext) for ext in ('.shp','.shx','.dbf','.prj','.cpg')]
            if any(p.exists() for p in paths) and not messagebox.askyesno('Nadpisanie','Zastąpić istniejący komplet SHP o tej nazwie?',parent=win):return
            features=list(layer.features);revision=layer.revision
            defaults=dict(color=layer.color,size=layer.point_size,symbol=layer.point_symbol)
            # [NAUKA] Funkcja work grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
            # Ważne wywołania w tym bloku: tempfile.TemporaryDirectory, write_points, Path, shutil.copy2, temp.with_suffix.
            def work():
                with tempfile.TemporaryDirectory(dir=Path(dest).parent) as folder:
                    temp=Path(folder)/Path(dest).name;write_points(temp,features,defaults)
                    for path in paths:shutil.copy2(temp.with_suffix(path.suffix),path)
                return dest
            # [NAUKA] Funkcja done grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
            # Wejście: path.
            # Ważne wywołania w tym bloku: messagebox.showinfo.
            def done(path):
                if layer.revision==revision:layer.dirty=False
                messagebox.showinfo('Zapisano SHP',path+'\nDołączono .shx, .dbf, .prj i .cpg.',parent=win)
            self.run_job(work,done,win)
        self.button(win,'Zapisz warstwę jako SHP…',save)

    # [NAUKA] Funkcja select_at grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, x, y. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.world_point, reversed, super().select_at, self.local_layers.get, enumerate.
    def select_at(self,x,y):
        if self.tool:
            point=self.world_point(x,y)
            if self.tool=='measure':
                self.measure_points.append(point);self._selection_outline()
                if len(self.measure_points)==2:
                    self.measure_label.configure(text='Odległość: '+fmt(distance_m(*self.measure_points))+' m');self.finish_map_tool()
            elif self.tool=='points' and self.point_target in self.local_layers:
                layer=self.local_layers[self.point_target];n=len(layer.features)+1
                layer.features.append(LocalFeature({'type':'Point','coordinates':point},{'id':n,'name':f'Punkt {n}'},(*point,*point)))
                layer.dirty=True;layer.revision+=1;self.changed();self._set_status(f'{layer.name}: {n} punktów • Esc kończy dodawanie')
            return
        point=self.world_point(x,y);tolerance=7/self.scale
        for key in reversed(self.layer_order):
            layer=self.local_layers.get(key)
            if not layer or not layer.visible:continue
            for i,feature in enumerate(layer.features):
                a,b,c,d=feature.bbox
                tol=max(tolerance,point_style(feature,layer.color,layer.point_size,layer.point_symbol)[1]/2/self.scale) if feature.geometry['type'] in ('Point','MultiPoint') else tolerance
                if hit_feature(feature,point,tol):
                    self.local_selected=(key,i);self.selected_id=None
                    self.selected_label.configure(text=f'{layer.name} • obiekt {i+1}')
                    self.details.delete(*self.details.get_children())
                    for field,value in feature.attributes.items():self.details.insert('','end',values=(field,str(value)))
                    self._selection_outline();return
        self.local_selected=None;super().select_at(x,y)

    # [NAUKA] Funkcja _selection_outline grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: super()._selection_outline, self.canvas.delete, self._canvas_size, self.local_layers.get, super.
    def _selection_outline(self):
        super()._selection_outline();self.canvas.delete('measure');self.canvas.delete('local_selection')
        w,h=self._canvas_size()
        # [NAUKA] Funkcja px grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Wejście: p.
        def px(p):return ((p[0]-self.center[0])*self.scale+w/2,(self.center[1]-p[1])*self.scale+h/2)
        if self.measure_points:
            points=[px(p) for p in self.measure_points]
            for x,y in points:self.canvas.create_oval(x-4,y-4,x+4,y+4,fill='#00bfff',outline='white',tags='measure')
            if len(points)==2:self.canvas.create_line(*points[0],*points[1],fill='#00bfff',width=3,tags='measure')
        if self.local_selected:
            key,index=self.local_selected;layer=self.local_layers.get(key)
            if layer and index<len(layer.features):
                a,b,c,d=layer.features[index].bbox;x1,y1=px((a,d));x2,y2=px((c,b))
                self.canvas.create_rectangle(x1-6,y1-6,x2+6,y2+6,outline='#00bfff',width=3,tags='local_selection')

    # [NAUKA] Reaguje na przeciąganie myszą i przesuwa podgląd mapy.
    # Wejście: self, event. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: super().on_drag, super, self.canvas.move.
    def on_drag(self,event):
        previous=self.drag_start
        super().on_drag(event)
        if previous:
            for tag in ('measure','local_selection'):self.canvas.move(tag,event.x-previous[0],event.y-previous[1])

    # [NAUKA] Buduje okno 64 suwaków i obsługuje przeliczanie scenariusza użytkownika w tle.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.modal, dict, self.text, tk.Frame, container.pack.
    def analysis_dialog(self):
        if not self.current_ds:messagebox.showinfo('Analiza','Najpierw połącz się z bazą.');return
        win=self.modal('Interaktywna analiza — 64 wagi','850x730');ds=self.current_ds;cfg=dict(self.cfg)
        self.text(win,'Osobny scenariusz użytkownika, nie zapisany IOP v2. Dodatnia waga zwiększa wynik, ujemna zmniejsza. Każda cecha jest dzielona przez swoje maksimum w całym powiecie; wynik = suma(waga × cecha) / suma |wag|. Nakładające się klasy mogą dublować wpływ.')
        status=self.text(win,'Wczytywanie 64 kryteriów w tle…')
        container=tk.Frame(win);container.pack(fill='both',expand=True,padx=14)
        canvas=tk.Canvas(container,highlightthickness=0);scroll=ttk.Scrollbar(container,command=canvas.yview);canvas.configure(yscrollcommand=scroll.set)
        scroll.pack(side='right',fill='y');canvas.pack(fill='both',expand=True);inner=ttk.Frame(canvas);item=canvas.create_window((0,0),window=inner,anchor='nw')
        inner.bind('<Configure>',lambda e:canvas.configure(scrollregion=canvas.bbox('all')));canvas.bind('<Configure>',lambda e:canvas.itemconfigure(item,width=e.width))
        scales={};timer=[None];data=[None]
        config=json.loads((Path(__file__).resolve().parents[2]/'app/python/iop_weights.json').read_text(encoding='utf-8'))['rows']
        defaults={r['metric_column']:r['ivrf'] for r in config};columns=list(defaults)
        # [NAUKA] Funkcja recalc grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Ważne wywołania w tym bloku: status.configure, self.run_job, v.get, list, self.metric_var.set.
        def recalc():
            if not win.winfo_exists() or data[0] is None:return
            weights={k:v.get() for k,v in scales.items()};self.weight_values=weights
            self.analysis_revision+=1;version=self.analysis_revision;ids,values=data[0]
            status.configure(text='Przeliczanie scenariusza…')
            # [NAUKA] Funkcja done grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
            # Wejście: result.
            # Ważne wywołania w tym bloku: list, self.metric_var.set, dict, self.changed, status.configure.
            def done(result):
                if version!=self.analysis_revision or self.current_ds is not ds:return
                ds.metrics['analysis_custom']=result;self.active_metric='analysis_custom'
                self.metric_labels['Analiza użytkownika']='analysis_custom';self.metric_box['values']=list(self.metric_labels);self.metric_var.set('Analiza użytkownika')
                self.styles['analysis_custom']=dict(min=-1.,mid=0.,max=1.,colors=['#d73027','#ffffff','#1a9850'])
                self.changed();status.configure(text=f'Scenariusz dla {len(result)} komórek • wynik {min(result.values()):.3f} … {max(result.values()):.3f}')
            self.run_job(lambda:analysis_values(ids,values,weights),done,win)
        # [NAUKA] Funkcja schedule grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Ważne wywołania w tym bloku: win.after, win.after_cancel.
        def schedule(*_):
            if timer[0]:win.after_cancel(timer[0])
            timer[0]=win.after(300,recalc)
        for i,column in enumerate(columns):
            var=tk.DoubleVar(value=self.weight_values.get(column,defaults[column]));scales[column]=var
            ttk.Label(inner,text=metric_label(column),wraplength=440).grid(row=i,column=0,sticky='w',padx=5,pady=7)
            ttk.Scale(inner,from_=-1,to=1,variable=var,command=schedule,length=190).grid(row=i,column=1,padx=5)
            label=ttk.Label(inner,width=7);label.grid(row=i,column=2)
            # [NAUKA] Funkcja update_label grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
            # Wejście: v, l.
            # Ważne wywołania w tym bloku: l.configure, v.get.
            def update_label(*_,v=var,l=label):l.configure(text=f'{v.get():+.2f}')
            var.trace_add('write',update_label);update_label()
        # [NAUKA] Funkcja fetch grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Ważne wywołania w tym bloku: closing, open_db, conn.cursor, cur.execute, cur.fetchall.
        def fetch():
            with closing(open_db(cfg)) as conn:
                with conn.cursor() as cur:
                    cur.execute(sql.SQL('SELECT h3_id,{} FROM grid.{} ORDER BY h3_id').format(sql.SQL(',').join(map(sql.Identifier,columns)),sql.Identifier(ds.table)))
                    rows=cur.fetchall()
            return [str(r[0]) for r in rows],{col:[row[i+1] for row in rows] for i,col in enumerate(columns)}
        # [NAUKA] Funkcja loaded grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Wejście: value.
        # Ważne wywołania w tym bloku: status.configure.
        def loaded(value):data[0]=value;status.configure(text='Gotowe. Przesuń suwak lub wybierz „Przelicz”.')
        self.run_job(fetch,loaded,win)
        self.button(win,'Przelicz scenariusz',recalc)
        # [NAUKA] Funkcja zero grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Ważne wywołania w tym bloku: scales.values, schedule, v.set.
        def zero():
            for v in scales.values():v.set(0)
            schedule()
        self.button(win,'Wyzeruj wszystkie wagi',zero)
        # [NAUKA] Funkcja original grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Ważne wywołania w tym bloku: self.metric_var.set, self.change_metric, win.destroy, metric_label.
        def original():
            self.analysis_revision+=1;self.active_metric='iop_offroad';self.metric_var.set(metric_label('iop_offroad',not self.simple_mode));self.change_metric();win.destroy()
        self.button(win,'Wróć do zapisanego IOP v2',original)

    # [NAUKA] Funkcja change_dataset grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: super().change_dataset, self.metric_var.set, self.metric_labels.get, self.level_var.get, metric_label.
    def change_dataset(self):
        if self.metric_labels.get(self.metric_var.get())=='analysis_custom' and self.current_ds and self.level_var.get()!=self.active_level:
            self.metric_var.set(metric_label('iop_offroad',not self.simple_mode));self.active_metric='iop_offroad'
        super().change_dataset()

    # [NAUKA] Buduje okno narzędzia theme_dialog i wiąże jego kontrolki z funkcjami obsługi.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.modal, self.text, self.button, self.apply_theme, win.destroy.
    def theme_dialog(self):
        win=self.modal('Wygląd aplikacji','420x220');self.text(win,'Wybierz jasny lub ciemny motyw interfejsu.')
        self.button(win,'Jasny',lambda:(self.apply_theme(True),win.destroy()))
        self.button(win,'Ciemny',lambda:(self.apply_theme(False),win.destroy()))

    # [NAUKA] Funkcja apply_theme grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, light. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: walk, ttk.Style, style.configure, style.map, self.root.option_add.
    def apply_theme(self,light):
        self.light_mode=light
        colors={'#0c1621':'#f4f7fa','#142231':'#e4ebf2','#091824':'#dce5ee','#101f2b':'#e4ebf2','#0c1b28':'#ffffff','#264152':'#d5e2ec','#294154':'#d5e2ec','#112536':'#ffffff','#eff7fa':'#172b3a','#9eb2c4':'#40596e','#102333':'#ffffff'}
        if not light:colors={v:k for k,v in colors.items()}
        # [NAUKA] Funkcja walk grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Wejście: widget.
        # Ważne wywołania w tym bloku: widget.winfo_children, walk, widget.cget, widget.configure.
        def walk(widget):
            for option in ('background','foreground','insertbackground','activeforeground','activebackground'):
                try:
                    value=widget.cget(option)
                    if value in colors:widget.configure(**{option:colors[value]})
                except tk.TclError:pass
            for child in widget.winfo_children():walk(child)
        walk(self.root);style=ttk.Style(self.root)
        bg,fg=('#ffffff','#172b3a') if light else ('#112536','#eff7fa')
        style.configure('Treeview',background=bg,fieldbackground=bg,foreground=fg)
        style.configure('TLabel',background=bg,foreground=fg);style.configure('TFrame',background=bg)
        style.map('TCombobox',fieldbackground=[('readonly',bg)],foreground=[('readonly',fg)],selectforeground=[('readonly',fg)],selectbackground=[('readonly',bg)])
        self.root.option_add('*TCombobox*Listbox.background',bg);self.root.option_add('*TCombobox*Listbox.foreground',fg)
        self.changed()

    # [NAUKA] Buduje okno narzędzia logout_dialog i wiąże jego kontrolki z funkcjami obsługi.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.modal, any, self.text, self.button, self.local_layers.values.
    def logout_dialog(self):
        win=self.modal('Wylogowanie','470x230')
        unsaved=any(l.dirty for l in self.local_layers.values())
        self.text(win,'Wylogować z aplikacji?'+('\nNiezapisane warstwy punktowe zostaną utracone. Najpierw zapisz SHP, jeśli chcesz je zachować.' if unsaved else ''))
        self.button(win,'Wyloguj',self.logout);self.button(win,'Zostań w aplikacji',win.destroy)

    # [NAUKA] Zamyka bieżącą sesję GUI i wraca do widoku logowania.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.backgrounds.values, self.root.tk.splitlist, self.root.winfo_children, self.root.title, LoginView.
    def logout(self):
        self.alive=False;self.analysis_revision+=1
        for provider in self.backgrounds.values():provider.shutdown()
        for callback in self.root.tk.splitlist(self.root.tk.call('after','info')):
            try:self.root.after_cancel(callback)
            except tk.TclError:pass
        for sequence in ('<Escape>','<Control-Home>'):self.root.unbind(sequence)
        for widget in self.root.winfo_children():widget.destroy()
        self.root.title('PSIP • Logowanie');LoginView(self.root,lambda mode:GISApp(self.root,mode))

    # [NAUKA] Funkcja _close grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: super()._close, any, messagebox.askyesno, super, self.local_layers.values.
    def _close(self):
        if any(l.dirty for l in self.local_layers.values()) and not messagebox.askyesno('Niezapisane punkty','Zamknąć bez zapisania punktów do SHP?'):return
        self.alive=False;super()._close()

    # [NAUKA] Funkcja _export_snapshot grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: super()._export_snapshot, self.snapshot_scene, super.
    def _export_snapshot(self):return super()._export_snapshot()+(self.snapshot_scene(),)

    # [NAUKA] Funkcja _create_map_image grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self, snapshot. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: prepare_export_image, self.render_scene, metric_label.
    def _create_map_image(self,snapshot):
        from eksport_h3 import prepare_export_image
        ds,metric,level,center,scale,size,use_base,opacity,selected,bdot,show_h3,provider,scene=snapshot
        # [NAUKA] Funkcja render grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Wejście: ds, metric, center, scale, size.
        # Ważne wywołania w tym bloku: self.render_scene.
        def render(ds,metric,center,scale,size,**kwargs):
            return self.render_scene(ds,metric,center,scale,size,use_base,opacity,bdot,show_h3,provider,scene,network=False,cache=False)
        return prepare_export_image(render,ds,metric,level,center,scale,size,provider,use_base,opacity,metric_label(metric),'',selected)

    # [NAUKA] Funkcja export_report_pdf grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
    # Wejście: self. self to bieżący obiekt klasy.
    # Ważne wywołania w tym bloku: self.modal, self.text, tk.StringVar, ttk.Entry(win, textvariable=title).pack, self.button.
    def export_report_pdf(self):
        if not self.current_ds:messagebox.showinfo('PDF','Najpierw wczytaj mapę.');return
        win=self.modal('Eksport mapy do PDF','580x290');self.text(win,'Zapisuje aktualny widok, widoczne warstwy w ustalonej kolejności oraz legendy. Eksport działa w tle.')
        title=tk.StringVar(value='Mapa powiatu mińskiego');ttk.Entry(win,textvariable=title).pack(fill='x',padx=14)
        # [NAUKA] Funkcja save grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
        # Ważne wywołania w tym bloku: filedialog.asksaveasfilename, self._export_snapshot, title.get, btn.configure, self.run_job.
        def save():
            path=filedialog.asksaveasfilename(parent=win,defaultextension='.pdf',filetypes=[('PDF','*.pdf')],initialfile='Mapa_PSIP.pdf')
            if not path:return
            snapshot=self._export_snapshot();heading=title.get();btn.configure(state='disabled')
            # [NAUKA] Funkcja work grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
            # Ważne wywołania w tym bloku: _register_fonts, self._create_map_image, canvas.Canvas, landscape, doc.setFont.
            def work():
                from reportlab.pdfgen import canvas
                from reportlab.lib.utils import ImageReader
                from reportlab.lib.pagesizes import A4,landscape
                from eksport_h3 import _register_fonts
                regular,bold=_register_fonts();image=self._create_map_image(snapshot)
                doc=canvas.Canvas(path,pagesize=landscape(A4));w,h=landscape(A4)
                doc.setFont(bold,15);doc.drawString(24,h-30,heading[:100])
                doc.drawImage(ImageReader(image),24,70,width=w-48,height=h-115,preserveAspectRatio=True,anchor='c')
                doc.setFont(regular,9);doc.drawString(24,48,'IOP: czerwony — ograniczenia; biały — neutralny; zielony — korzystniejsze warunki.')
                doc.drawString(24,32,'Skala i wynik IOP są orientacyjne; wskaźnik nie jest gwarancją przejazdu.')
                doc.showPage();doc.setFont(bold,15);doc.drawString(24,h-30,'Warstwy i legenda');y=h-60
                for key in reversed(snapshot[12]['order']):
                    layer=snapshot[12]['locals'].get(key)
                    if key=='h3' and not snapshot[10] or key=='bdot' and not snapshot[9] or layer and not layer.visible:continue
                    name='H3 • '+metric_label(snapshot[1]) if key=='h3' else 'Obiekty BDOT10K' if key=='bdot' else layer.name
                    doc.setFont(bold,11);doc.drawString(24,y,name[:100]);y-=19
                    st=snapshot[12]['styles'].get(snapshot[1]) if key=='h3' else layer.style if layer else None
                    if st:labels=[f"{v:g} — {c}" for v,c in zip((st['min'],st['mid'],st['max']),st['colors'])]
                    elif key=='h3':labels=['IOP: −1 … −0,05 czerwony; −0,05 … +0,05 biały; +0,05 … +1 zielony'] if snapshot[1]=='iop_offroad' else ['Rosnąca wartość atrybutu: ciemny → jasny']
                    else:labels=['Kolor: '+layer.color] if layer else ['Poligony żółte; linie pomarańczowe; punkty fioletowe']
                    doc.setFont(regular,10)
                    for label in labels:doc.drawString(40,y,label);y-=16
                    y-=15
                    if y<90:doc.showPage();y=h-35
                doc.save();return path
            # [NAUKA] Funkcja done grupuje poniższy etap programu; jej parametry dostarczają dane i ustawienia tej operacji.
            # Wejście: path.
            # Ważne wywołania w tym bloku: win.destroy, messagebox.showinfo.
            def done(path):win.destroy();messagebox.showinfo('PDF','Zapisano:\n'+path)
            self.run_job(work,done,win)
        btn=self.button(win,'Eksportuj PDF…',save)
        self.button(win,'Pełny raport analityczny (dotychczasowy)',lambda:(win.destroy(),super(GISApp,self).export_report_pdf()))
