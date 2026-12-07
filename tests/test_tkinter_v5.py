"""Run: py -m unittest discover -s tests -p test_tkinter_v5.py"""
import sys, unittest, pathlib, xml.etree.ElementTree as ET
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'app/tkinter'))
from iop_ui import valid_login, iop_color, display_value
from mapa_h3_tk import Feature, Dataset, draw_map, fmt
class InterfaceTests(unittest.TestCase):
    def test_credentials(self):
        self.assertTrue(valid_login('psip','psip'))
        for user,pw in [('psip',''),('','psip'),('PSIP','psip'),('psip','bad'),('ą','ą')]:
            self.assertFalse(valid_login(user,pw))
    def test_qgis_palette_agrees(self):
        root=ET.parse(ROOT/'styles/IOP_V2_R7_R8_R9.qml')
        symbols={s.get('name'): s for s in root.findall('.//symbol')}
        for band in root.findall('.//range'):
            middle=(float(band.get('lower'))+float(band.get('upper')))/2
            color=symbols[band.get('symbol')].find("./layer/Option/Option[@name='color']").get('value')
            self.assertEqual(iop_color(middle),tuple(map(int,color.split(',')[:3])))
    def test_negative_not_gray(self):
        f=Feature('one',[[[(0,0),(10,0),(10,10),(0,10),(0,0)]]],(0,0,10,10))
        ds=Dataset('test',[f],(0,0,10,10),{'iop_offroad':{'one':-1}},spatial={(0,0):[0]})
        img,_,_=draw_map(ds,'iop_offroad',(5,5),10,(100,100))
        self.assertEqual(img.getpixel((50,50)),(165,0,38))
    def test_fraction_display(self):
        self.assertEqual(display_value('fraction_hard',.25,fmt),'25 %')
        self.assertEqual(display_value('iop_offroad',.25,fmt),'0,25')
if __name__=='__main__': unittest.main()
