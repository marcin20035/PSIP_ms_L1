"""Run: py -m unittest discover -s tests -p test_tkinter_v5.py"""
# Tekst dokumentacji.
import sys, unittest, pathlib, xml.etree.ElementTree as ET
# Udostępnia sys, unittest, pathlib, xml.etree.ElementTree jako ET.
ROOT=pathlib.Path(__file__).resolve().parents[1]
# Zapisuje wynik w ROOT. Pobiera element lub fragment z pathlib.Path(__file__).resolve().parents według indeksu lub klucza.
sys.path.insert(0,str(ROOT/'app/tkinter'))
# Wywołuje sys.path.insert z podanymi argumentami.
from iop_ui import valid_login, iop_color, display_value
# Udostępnia valid_login, iop_color, display_value z modułu iop_ui.
from mapa_h3_tk import Feature, Dataset, draw_map, fmt
# Udostępnia Feature, Dataset, draw_map, fmt z modułu mapa_h3_tk.
class InterfaceTests(unittest.TestCase):
# Definiuje klasę InterfaceTests dziedziczącą po unittest.TestCase.
    def test_credentials(self):
    # Definiuje funkcję test_credentials. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        self.assertTrue(valid_login('psip','psip'))
        # Sprawdza, czy testowane wyrażenie jest prawdziwe.
        for user,pw in [('psip',''),('','psip'),('PSIP','psip'),('psip','bad'),('ą','ą')]:
        # Pobiera kolejno elementy z [('psip', ''), ('', 'psip'), ('PSIP', 'psip'), ('psip', 'bad'), ('ą', 'ą')] i podstawia pod (user, pw).
            self.assertFalse(valid_login(user,pw))
            # Sprawdza, czy wynik jest fałszywy.
    def test_qgis_palette_agrees(self):
    # Definiuje funkcję test_qgis_palette_agrees. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        root=ET.parse(ROOT/'styles/IOP_V2_R7_R8_R9.qml')
        # Zapisuje wynik w root. Wywołuje ET.parse z podanymi argumentami.
        symbols={s.get('name'): s for s in root.findall('.//symbol')}
        # Zapisuje wynik w symbols. Przetwarza elementy w pętli zapisanej wewnątrz wyrażenia. Warunek if ogranicza wybór, jeśli występuje.
        for band in root.findall('.//range'):
        # Pobiera kolejno elementy z root.findall('.//range') i podstawia pod band.
            middle=(float(band.get('lower'))+float(band.get('upper')))/2
            # Zapisuje wynik w middle. Oblicza (float(band.get('lower')) + float(band.get('upper'))) / 2.
            color=symbols[band.get('symbol')].find("./layer/Option/Option[@name='color']").get('value')
            # Zapisuje wynik w color. Odczytuje wartość z obiektu. W słowniku drugi argument jest wartością zastępczą.
            self.assertEqual(iop_color(middle),tuple(map(int,color.split(',')[:3])))
            # Porównuje wynik z oczekiwaną wartością. Różnica powoduje niepowodzenie testu.
    def test_negative_not_gray(self):
    # Definiuje funkcję test_negative_not_gray. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        f=Feature('one',[[[(0,0),(10,0),(10,10),(0,10),(0,0)]]],(0,0,10,10))
        # Zapisuje wynik w f. Wywołuje Feature z podanymi argumentami.
        ds=Dataset('test',[f],(0,0,10,10),{'iop_offroad':{'one':-1}},spatial={(0,0):[0]})
        # Zapisuje wynik w ds. Wywołuje Dataset z podanymi argumentami.
        img,_,_=draw_map(ds,'iop_offroad',(5,5),10,(100,100))
        # Zapisuje wynik w (img, _, _). Wywołuje draw_map z podanymi argumentami.
        self.assertEqual(img.getpixel((50,50)),(165,0,38))
        # Porównuje wynik z oczekiwaną wartością. Różnica powoduje niepowodzenie testu.
    def test_fraction_display(self):
    # Definiuje funkcję test_fraction_display. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
        self.assertEqual(display_value('fraction_hard',.25,fmt),'25 %')
        # Porównuje wynik z oczekiwaną wartością. Różnica powoduje niepowodzenie testu.
        self.assertEqual(display_value('iop_offroad',.25,fmt),'0,25')
        # Porównuje wynik z oczekiwaną wartością. Różnica powoduje niepowodzenie testu.
if __name__=='__main__': unittest.main()
# Wykonuje blok, gdy __name__ == '__main__'. Rozpoczyna tworzenie okna aplikacji.
