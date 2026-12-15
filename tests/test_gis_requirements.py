import sys,pathlib,unittest,tempfile
# Udostępnia sys, pathlib, unittest, tempfile.
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'app/tkinter'))
# Wywołuje sys.path.insert z podanymi argumentami.
from gis_tools import *
# Udostępnia * z modułu gis_tools.
from pyproj import Transformer
# Udostępnia Transformer z modułu pyproj.
class GISRequirementsTests(unittest.TestCase):
# Definiuje klasę GISRequirementsTests dziedziczącą po unittest.TestCase.
 def test_geodesic_distance_is_not_web_mercator_length(self):
 # Definiuje funkcję test_geodesic_distance_is_not_web_mercator_length. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
  tx=Transformer.from_crs(4326,3857,always_xy=True)
  # Zapisuje wynik w tx. Wywołuje Transformer.from_crs z podanymi argumentami.
  a=tx.transform(21.5,52.2);b=tx.transform(21.51,52.2)
  # Zapisuje wynik w a. Przelicza współrzędne między układami. Zapisuje wynik w b. Przelicza współrzędne między układami.
  self.assertTrue(680<distance_m(a,b)<690)
  # Sprawdza, czy testowane wyrażenie jest prawdziwe.
  self.assertGreater(abs(b[0]-a[0]),1100)
  # Wywołuje self.assertGreater z podanymi argumentami.
 def test_signed_weights_and_zero_case(self):
 # Definiuje funkcję test_signed_weights_and_zero_case. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
  ids=['a','b'];cols={'roads':[0,10],'water':[5,0]}
  # Tworzy listę dla ids. Tworzy słownik dla cols.
  self.assertEqual(analysis_values(ids,cols,{'roads':1,'water':-1}),{'a':-.5,'b':.5})
  # Porównuje wynik z oczekiwaną wartością. Różnica powoduje niepowodzenie testu.
  self.assertEqual(analysis_values(ids,cols,{}),{'a':0,'b':0})
  # Porównuje wynik z oczekiwaną wartością. Różnica powoduje niepowodzenie testu.
 def test_point_shapefile_roundtrip_with_projection_and_polish_text(self):
 # Definiuje funkcję test_point_shapefile_roundtrip_with_projection_and_polish_text. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
  tx=Transformer.from_crs(4326,3857,always_xy=True);point=tx.transform(21.57,52.18)
  # Zapisuje wynik w tx. Wywołuje Transformer.from_crs z podanymi argumentami. Zapisuje wynik w point. Przelicza współrzędne między układami.
  feature=LocalFeature({'type':'Point','coordinates':point},{'name':'Mińsk — punkt'},(*point,*point))
  # Zapisuje wynik w feature. Wywołuje LocalFeature z podanymi argumentami.
  with tempfile.TemporaryDirectory() as folder:
  # Otwiera kontekst i zapewnia jego zakończenie także przy błędzie.
   path=Path(folder)/'points.shp';write_points(path,[feature]);layer=read_shp(path)
   # Zapisuje wynik w path. Oblicza Path(folder) / 'points.shp'. Zapisuje punkty do plików warstwy Shapefile. Zapisuje wynik w layer. Czyta obiekty i atrybuty warstwy Shapefile.
   self.assertEqual(layer.features[0].attributes['name'],'Mińsk — punkt')
   # Porównuje wynik z oczekiwaną wartością. Różnica powoduje niepowodzenie testu.
   for actual,expected in zip(layer.features[0].geometry['coordinates'],point):self.assertAlmostEqual(actual,expected,places=5)
   # Pobiera kolejno elementy z zip(layer.features[0].geometry['coordinates'], point) i podstawia pod (actual, expected). Wywołuje self.assertAlmostEqual z podanymi argumentami.
   for ext in ('.shp','.shx','.dbf','.prj','.cpg'):self.assertTrue(path.with_suffix(ext).is_file())
   # Pobiera kolejno elementy z ('.shp', '.shx', '.dbf', '.prj', '.cpg') i podstawia pod ext. Sprawdza, czy testowane wyrażenie jest prawdziwe.
 def test_polygon_hole_is_not_selectable(self):
 # Definiuje funkcję test_polygon_hole_is_not_selectable. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
  geom={'type':'Polygon','coordinates':[[[0,0],[10,0],[10,10],[0,10],[0,0]],[[4,4],[6,4],[6,6],[4,6],[4,4]]]}
  # Tworzy słownik dla geom.
  feature=LocalFeature(geom,{},(0,0,10,10))
  # Zapisuje wynik w feature. Wywołuje LocalFeature z podanymi argumentami.
  self.assertTrue(hit_feature(feature,(2,2),.1));self.assertFalse(hit_feature(feature,(5,5),.1))
  # Sprawdza, czy testowane wyrażenie jest prawdziwe. Sprawdza, czy wynik jest fałszywy.
 def test_style_changes_display_only(self):
 # Definiuje funkcję test_style_changes_display_only. self wskazuje bieżący obiekt. Ciało wykona się przy wywołaniu.
  style=dict(min=-1,mid=0,max=1,colors=['#ff0000','#ffffff','#00ff00'])
  # Zapisuje wynik w style. Wywołuje dict z podanymi argumentami.
  self.assertEqual(ramp(-1,style),(255,0,0));self.assertEqual(ramp(0,style),(255,255,255));self.assertEqual(ramp(1,style),(0,255,0))
  # Porównuje wynik z oczekiwaną wartością. Różnica powoduje niepowodzenie testu. Porównuje wynik z oczekiwaną wartością. Różnica powoduje niepowodzenie testu. Porównuje wynik z oczekiwaną wartością. Różnica powoduje niepowodzenie testu.
if __name__=='__main__':unittest.main()
# Wykonuje blok, gdy __name__ == '__main__'. Rozpoczyna tworzenie okna aplikacji.
