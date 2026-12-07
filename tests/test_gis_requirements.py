import sys,pathlib,unittest,tempfile
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'app/tkinter'))
from gis_tools import *
from pyproj import Transformer
class GISRequirementsTests(unittest.TestCase):
 def test_geodesic_distance_is_not_web_mercator_length(self):
  tx=Transformer.from_crs(4326,3857,always_xy=True)
  a=tx.transform(21.5,52.2);b=tx.transform(21.51,52.2)
  self.assertTrue(680<distance_m(a,b)<690)
  self.assertGreater(abs(b[0]-a[0]),1100)
 def test_signed_weights_and_zero_case(self):
  ids=['a','b'];cols={'roads':[0,10],'water':[5,0]}
  self.assertEqual(analysis_values(ids,cols,{'roads':1,'water':-1}),{'a':-.5,'b':.5})
  self.assertEqual(analysis_values(ids,cols,{}),{'a':0,'b':0})
 def test_point_shapefile_roundtrip_with_projection_and_polish_text(self):
  tx=Transformer.from_crs(4326,3857,always_xy=True);point=tx.transform(21.57,52.18)
  feature=LocalFeature({'type':'Point','coordinates':point},{'name':'Mińsk — punkt'},(*point,*point))
  with tempfile.TemporaryDirectory() as folder:
   path=Path(folder)/'points.shp';write_points(path,[feature]);layer=read_shp(path)
   self.assertEqual(layer.features[0].attributes['name'],'Mińsk — punkt')
   for actual,expected in zip(layer.features[0].geometry['coordinates'],point):self.assertAlmostEqual(actual,expected,places=5)
   for ext in ('.shp','.shx','.dbf','.prj','.cpg'):self.assertTrue(path.with_suffix(ext).is_file())
 def test_polygon_hole_is_not_selectable(self):
  geom={'type':'Polygon','coordinates':[[[0,0],[10,0],[10,10],[0,10],[0,0]],[[4,4],[6,4],[6,6],[4,6],[4,4]]]}
  feature=LocalFeature(geom,{},(0,0,10,10))
  self.assertTrue(hit_feature(feature,(2,2),.1));self.assertFalse(hit_feature(feature,(5,5),.1))
 def test_style_changes_display_only(self):
  style=dict(min=-1,mid=0,max=1,colors=['#ff0000','#ffffff','#00ff00'])
  self.assertEqual(ramp(-1,style),(255,0,0));self.assertEqual(ramp(0,style),(255,255,255));self.assertEqual(ramp(1,style),(0,255,0))
if __name__=='__main__':unittest.main()
