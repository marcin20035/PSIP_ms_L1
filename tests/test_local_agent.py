import pathlib
import sys
import threading
import unittest
from unittest.mock import patch
from types import SimpleNamespace
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'app/tkinter'))
import local_agent as agent
from local_policy import local_db_host
from osm_tiles import OSMTiles
from miejsce_search import find_place
from agent_ui import dispatch

class LocalAgentTests(unittest.TestCase):
    def test_external_database_rejected(self):
        self.assertEqual(local_db_host('localhost'),'127.0.0.1')
        for host in ('example.org','localhost.evil','127.0.0.1,example.org','192.168.1.10'):
            with self.assertRaises(ValueError):local_db_host(host)

    def test_tiles_and_geocoder_never_download(self):
        with patch('osm_tiles.urlopen',side_effect=AssertionError('network')) as network:
            provider=OSMTiles(lambda:None)
            try:
                provider._schedule((1,1,1));provider._fetch((1,1,1))
                self.assertEqual(provider.pending,set());network.assert_not_called()
            finally:provider.shutdown()
        with patch('miejsce_search.urlopen',side_effect=AssertionError('network')) as network:
            with self.assertRaises(ValueError):find_place('Warszawa')
            network.assert_not_called()

    def test_reject_code_unknown_arguments_and_redirects(self):
        for name,args in [('shell',{'cmd':'dir'}),('set_level',{'level':'R9','code':'x'}),('set_visibility',{'layer':'h3','visible':'false'})]:
            with self.assertRaises(ValueError):agent.validate(name,args)
        with self.assertRaises(ValueError):agent.NoRedirect().redirect_request(None,None,302,'',{},'https://example.org')
        with self.assertRaises(ValueError):agent.request('/api/pull')

    def test_tool_loop_receives_real_result(self):
        responses=[{'message':{'role':'assistant','content':'','tool_calls':[{'function':{'name':'fit_map','arguments':{}}}]}},
                   {'message':{'role':'assistant','content':'Gotowe'}}]
        calls=[];emitted=[]
        def request(path,payload):
            if len(calls)==1:self.assertIn('wykonano',payload['messages'][-1]['content'])
            return responses.pop(0)
        with patch.object(agent,'models',return_value=['test']),patch.object(agent,'request',side_effect=request):
            result=agent.chat('test',[{'role':'user','content':'dopasuj mapę'}],lambda n,a:(calls.append(n) or 'wykonano'),threading.Event(),emitted.append)
        self.assertEqual(calls,['fit_map']);self.assertEqual(emitted,['Gotowe']);self.assertEqual(len(result),3)

    def test_cloud_models_excluded(self):
        with patch.object(agent,'request',return_value={'models':[{'name':'local'},{'name':'test:cloud'},{'name':'alias','remote_model':'remote'}]}):
            self.assertEqual(agent.models(),['local'])

    def test_cancel_prevents_actions(self):
        cancel=threading.Event();cancel.set()
        with patch.object(agent,'models',return_value=['test']),patch.object(agent,'request') as req:
            self.assertEqual(agent.chat('test',[],lambda *x:self.fail(),cancel,self.fail),[])
            req.assert_not_called()

    def test_invalid_style_leaves_layer_unchanged(self):
        layer=SimpleNamespace(editable=True,color='#123456')
        app=SimpleNamespace(local_layers={'point':layer})
        with self.assertRaises(ValueError):dispatch(app,'style_points',dict(layer='point',color='red',size=20,symbol='circle'))
        self.assertEqual(layer.color,'#123456')

if __name__=='__main__':unittest.main()
