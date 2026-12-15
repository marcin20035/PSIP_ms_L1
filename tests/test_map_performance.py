import sys,pathlib,queue,tempfile,unittest
# Udostępnia sys, pathlib, queue, tempfile, unittest.
from concurrent.futures import Future
# Udostępnia Future z modułu concurrent.futures.
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'app/tkinter'))
# Wywołuje sys.path.insert z podanymi argumentami.
from mapa_h3_tk import H3App,Dataset,Feature,draw_map
# Udostępnia H3App, Dataset, Feature, draw_map z modułu mapa_h3_tk.
from osm_tiles import OSMTiles
# Udostępnia OSMTiles z modułu osm_tiles.
from PIL import Image,ImageDraw
# Udostępnia Image, ImageDraw z modułu PIL.
class PerformanceRegressionTests(unittest.TestCase):
# Definiuje klasę PerformanceRegressionTests dziedziczącą po unittest.TestCase.
    def test_parent_fallback_does_not_download(self):
    # Definiuje funkcję test_parent_fallback_does_not_download. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        with tempfile.TemporaryDirectory() as folder:
        # Otwiera kontekst i zapewnia jego zakończenie także przy błędzie.
            p=OSMTiles(lambda:None,cache_dir=folder)
            # Zapisuje wynik w p. Wywołuje OSMTiles z podanymi argumentami.
            try:
            # Rozpoczyna operacje, których błędy przechwyci except.
                tile=Image.new('RGB',(256,256),'red')
                # Zapisuje wynik w tile. Wywołuje Image.new z podanymi argumentami.
                ImageDraw.Draw(tile).rectangle((128,128,255,255),fill='blue')
                # Wywołuje ImageDraw.Draw(tile).rectangle z podanymi argumentami.
                p._remember((3,4,2),tile)
                # Wywołuje p._remember z podanymi argumentami.
                child=p._cached_parent((4,9,5))
                # Zapisuje wynik w child. Wywołuje p._cached_parent z podanymi argumentami.
                self.assertEqual(child.getpixel((128,128)),(0,0,255))
                # Porównuje wynik z oczekiwaną wartością. Różnica powoduje niepowodzenie testu.
                self.assertEqual(p.pending,set())
                # Porównuje wynik z oczekiwaną wartością. Różnica powoduje niepowodzenie testu.
            finally:p.shutdown()
            # Blok wykonywany również po wystąpieniu wyjątku. Wywołuje p.shutdown z podanymi argumentami.
    def test_obsolete_queued_fetch_cancelled(self):
    # Definiuje funkcję test_obsolete_queued_fetch_cancelled. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        p=OSMTiles(lambda:None)
        # Zapisuje wynik w p. Wywołuje OSMTiles z podanymi argumentami.
        try:
        # Rozpoczyna operacje, których błędy przechwyci except.
            old=(7,1,1);keep=(7,2,2)
            # Tworzy krotkę dla old. Tworzy krotkę dla keep.
            a,b=Future(),Future();p.futures={old:a,keep:b};p.pending={old,keep}
            # Tworzy krotkę dla (a, b). Tworzy słownik dla p.futures. Zapisuje wynik w p.pending.
            p.cancel_obsolete({keep})
            # Wywołuje p.cancel_obsolete z podanymi argumentami.
            self.assertTrue(a.cancelled());self.assertFalse(b.cancelled());self.assertEqual(p.pending,{keep})
            # Sprawdza, czy testowane wyrażenie jest prawdziwe. Sprawdza, czy wynik jest fałszywy. Porównuje wynik z oczekiwaną wartością. Różnica powoduje niepowodzenie testu.
        finally:p.shutdown()
        # Blok wykonywany również po wystąpieniu wyjątku. Wywołuje p.shutdown z podanymi argumentami.
    def test_cached_overlay_exactly_matches_uncached_pixels(self):
    # Definiuje funkcję test_cached_overlay_exactly_matches_uncached_pixels. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        class Background:
        # Definiuje klasę Background.
            def compose(self,center,scale,size,**kw):return Image.new('RGB',size,'#789abc')
            # Definiuje funkcję compose. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu. Kończy funkcję i zwraca Image.new('RGB', size, '#789abc'). Wywołuje Image.new z podanymi argumentami.
        f=Feature('a',[[[(0,0),(10,0),(10,10),(0,10),(0,0)]]],(0,0,10,10))
        # Zapisuje wynik w f. Wywołuje Feature z podanymi argumentami.
        ds=Dataset('test',[f],(0,0,10,10),{'iop_offroad':{'a':-.7}},spatial={(0,0):[0]})
        # Zapisuje wynik w ds. Wywołuje Dataset z podanymi argumentami.
        app=H3App.__new__(H3App);app.vector_cache=None;app.messages=queue.Queue();bg=Background()
        # Zapisuje wynik w app. Wywołuje H3App.__new__ z podanymi argumentami. Ustawia app.vector_cache na brak wartości (None). Zapisuje wynik w app.messages. Tworzy kolejkę do wymiany danych między wątkami. Zapisuje wynik w bg. Wywołuje Background z podanymi argumentami.
        expected,_,_=draw_map(ds,'iop_offroad',(5,5),8,(100,100),osm=bg,show_osm=True,overlay_alpha=178)
        # Zapisuje wynik w (expected, _, _). Wywołuje draw_map z podanymi argumentami.
        for _ in range(2):
        # Pobiera kolejno elementy z range(2) i podstawia pod _.
            app._render_worker(1,ds,'iop_offroad',(5,5),8,(100,100),True,178,(),True,bg)
            # Wywołuje app._render_worker z podanymi argumentami.
            self.assertEqual(app.messages.get()[2].tobytes(),expected.tobytes())
            # Porównuje wynik z oczekiwaną wartością. Różnica powoduje niepowodzenie testu.
        cached=app.vector_cache[1]
        # Zapisuje wynik w cached. Pobiera element lub fragment z app.vector_cache według indeksu lub klucza.
        app._render_worker(2,ds,'iop_offroad',(6,5),8,(100,100),True,178,(),True,bg)
        # Wywołuje app._render_worker z podanymi argumentami.
        self.assertIsNot(app.vector_cache[1],cached)
        # Wywołuje self.assertIsNot z podanymi argumentami.
    def test_cursor_world_position_is_fixed_during_zoom_animation(self):
    # Definiuje funkcję test_cursor_world_position_is_fixed_during_zoom_animation. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        from types import SimpleNamespace
        # Udostępnia SimpleNamespace z modułu types.
        app=H3App.__new__(H3App)
        # Zapisuje wynik w app. Wywołuje H3App.__new__ z podanymi argumentami.
        app.root=SimpleNamespace(after=lambda *args:None)
        # Zapisuje wynik w app.root. Wywołuje SimpleNamespace z podanymi argumentami.
        app.scale=1.;app.center=(100.,200.);app.zoom_goal=(2.,(200.,225.))
        # Ustawia app.scale na 1.0. Tworzy krotkę dla app.center. Tworzy krotkę dla app.zoom_goal.
        app.preview=lambda:None;app.schedule_render=lambda *args:None;app._schedule_bdot=lambda *args:None
        # Zapisuje wynik w app.preview.  Zapisuje wynik w app.schedule_render.  Zapisuje wynik w app._schedule_bdot.
        for _ in range(18):
        # Pobiera kolejno elementy z range(18) i podstawia pod _.
            if app.zoom_goal is None:break
            # Wykonuje blok, gdy app.zoom_goal is None. Wychodzi z najbliższej pętli.
            app._animate_zoom()
            # Wywołuje app._animate_zoom z podanymi argumentami.
            self.assertAlmostEqual(app.center[0]+200/app.scale,300.,places=8)
            # Wywołuje self.assertAlmostEqual z podanymi argumentami.
            self.assertAlmostEqual(app.center[1]+50/app.scale,250.,places=8)
            # Wywołuje self.assertAlmostEqual z podanymi argumentami.
if __name__=='__main__':unittest.main()
# Wykonuje blok, gdy __name__ == '__main__'. Rozpoczyna tworzenie okna aplikacji.
