import sys,pathlib,queue,tempfile,unittest
from concurrent.futures import Future
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'app/tkinter'))
from mapa_h3_tk import H3App,Dataset,Feature,draw_map
from osm_tiles import OSMTiles
from PIL import Image,ImageDraw
class PerformanceRegressionTests(unittest.TestCase):
    def test_parent_fallback_does_not_download(self):
        with tempfile.TemporaryDirectory() as folder:
            p=OSMTiles(lambda:None,cache_dir=folder)
            try:
                tile=Image.new('RGB',(256,256),'red')
                ImageDraw.Draw(tile).rectangle((128,128,255,255),fill='blue')
                p._remember((3,4,2),tile)
                child=p._cached_parent((4,9,5))
                self.assertEqual(child.getpixel((128,128)),(0,0,255))
                self.assertEqual(p.pending,set())
            finally:p.shutdown()
    def test_obsolete_queued_fetch_cancelled(self):
        p=OSMTiles(lambda:None)
        try:
            old=(7,1,1);keep=(7,2,2)
            a,b=Future(),Future();p.futures={old:a,keep:b};p.pending={old,keep}
            p.cancel_obsolete({keep})
            self.assertTrue(a.cancelled());self.assertFalse(b.cancelled());self.assertEqual(p.pending,{keep})
        finally:p.shutdown()
    def test_cached_overlay_exactly_matches_uncached_pixels(self):
        class Background:
            def compose(self,center,scale,size,**kw):return Image.new('RGB',size,'#789abc')
        f=Feature('a',[[[(0,0),(10,0),(10,10),(0,10),(0,0)]]],(0,0,10,10))
        ds=Dataset('test',[f],(0,0,10,10),{'iop_offroad':{'a':-.7}},spatial={(0,0):[0]})
        app=H3App.__new__(H3App);app.vector_cache=None;app.messages=queue.Queue();bg=Background()
        expected,_,_=draw_map(ds,'iop_offroad',(5,5),8,(100,100),osm=bg,show_osm=True,overlay_alpha=178)
        for _ in range(2):
            app._render_worker(1,ds,'iop_offroad',(5,5),8,(100,100),True,178,(),True,bg)
            self.assertEqual(app.messages.get()[2].tobytes(),expected.tobytes())
        cached=app.vector_cache[1]
        app._render_worker(2,ds,'iop_offroad',(6,5),8,(100,100),True,178,(),True,bg)
        self.assertIsNot(app.vector_cache[1],cached)
    def test_cursor_world_position_is_fixed_during_zoom_animation(self):
        from types import SimpleNamespace
        app=H3App.__new__(H3App)
        app.root=SimpleNamespace(after=lambda *args:None)
        app.scale=1.;app.center=(100.,200.);app.zoom_goal=(2.,(200.,225.))
        app.preview=lambda:None;app.schedule_render=lambda *args:None;app._schedule_bdot=lambda *args:None
        for _ in range(18):
            if app.zoom_goal is None:break
            app._animate_zoom()
            self.assertAlmostEqual(app.center[0]+200/app.scale,300.,places=8)
            self.assertAlmostEqual(app.center[1]+50/app.scale,250.,places=8)
if __name__=='__main__':unittest.main()
