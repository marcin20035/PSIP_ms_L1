import ast
import pathlib
import sys
import threading
import unittest
from unittest.mock import Mock,patch
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'app/tkinter'))
from offline_assistant import reply,chat,EXAMPLES

class OfflineAssistantTests(unittest.TestCase):
    def test_map_commands(self):
        for prompt,name,args in [('pokaż R9','set_level',{'level':'R9'}),('ukryj H3','set_visibility',{'layer':'h3','visible':False}),('otwórz wagi','open_dialog',{'dialog':'weights'}),('jasny motyw','set_theme',{'theme':'light'})]:
            action=Mock(return_value={'status':'OK'})
            self.assertEqual(reply(prompt,action,threading.Event()),'OK')
            action.assert_called_once_with(name,args)

    def test_negation_and_ambiguous_request_do_not_act(self):
        action=Mock()
        for prompt in ('nie pokazuj R9','pokaż R9 i usuń wszystko','uruchom python os.remove("x")','nie ustawiaj jasnego motywu'):
            reply(prompt,action,threading.Event())
        action.assert_not_called()

    def test_syntax_check_does_not_execute(self):
        with patch('builtins.exec',side_effect=AssertionError('execution')):
            result=reply('sprawdź python: import os\nos.remove("ważny_plik")',Mock(),threading.Event())
        self.assertIn('nie został wykonany',result)
        self.assertIn('Błąd składni',reply('sprawdź python: for x in',Mock(),threading.Event()))

    def test_templates_and_loop_are_valid_python(self):
        for description,code in EXAMPLES.values():ast.parse(code)
        for prompt in ('python pętla od 1 do 10','python pętla od 10 do 1'):
            answer=reply(prompt,Mock(),threading.Event());ast.parse(answer.split('\n\n',1)[1])

    def test_offline_chat_never_uses_ollama(self):
        with patch('local_agent.request',side_effect=AssertionError('network')):
            result=chat('',[{'role':'user','content':'python csv'}],Mock(),threading.Event(),Mock())
            self.assertIn('DictReader',result[0]['content'])

    def test_dispatch_failure_is_not_reported_as_success(self):
        result=reply('pokaż R9',Mock(return_value={'error':'Brak bazy'}),threading.Event())
        self.assertIn('Nie udało',result)

if __name__=='__main__':unittest.main()
