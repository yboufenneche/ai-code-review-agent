import unittest, tempfile, os
from agent.main import added_lines, validate, run
from unittest.mock import patch
DIFF='@@ -1,2 +1,3 @@\n a\n-b\n+c\n+d'
class Fake:
    def __init__(self): self.posts=[]
    def get(self): return {'state':'opened','diff_refs':{'base_sha':'a','start_sha':'b','head_sha':'c'}}
    def pages(self,s):
        return iter([{'new_path':'A.java','old_path':'A.java','diff':DIFF}]) if s=='/diffs' else iter([])
    def post(self,s,d): self.posts.append(d)
def finding(line=2): return {'line':line,'severity':'HIGH','title':'Issue','description':'Evidence','suggestion':'Fix'}
class Tests(unittest.TestCase):
    def test_lines(self): self.assertEqual(added_lines(DIFF),{2:'c',3:'d'})
    def test_invalid(self): self.assertEqual(list(validate([finding(9),finding(True)],{2:'c'})),[])
    def test_review(self):
        g=Fake()
        with tempfile.TemporaryDirectory() as d:
            old=os.getcwd(); os.chdir(d)
            try:
                self.assertEqual(len(run(g,True,lambda *a:[finding()])['findings']),1)
                self.assertEqual(g.posts,[])
                run(g,False,lambda *a:[finding(),finding()]); self.assertEqual(len(g.posts),1)
                self.assertEqual(g.posts[0]['position']['new_line'],2)
            finally: os.chdir(old)
    def test_stale(self):
        g=Fake(); first=g.get(); second=g.get(); second['diff_refs']['head_sha']='new'
        with patch.object(g,'get',side_effect=[first,second]):
            with self.assertRaises(RuntimeError): run(g,False,lambda *a:[finding()])
        self.assertEqual(g.posts,[])
