import json
import tempfile
import threading
import unittest
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from benchmark import load_bank,prepare,parse,score,evaluate,export,prompt
from scout_core import Client,ScoutError

class Mock(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_POST(self):
        assert self.path=='/v1/chat/completions'
        req=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        if req['model']=='error':self.send_error(429);return
        if req['model']=='always-A':answer='A'
        elif req['model']=='verbose':answer='A 或 B 都可以。'
        else:answer=self.server.answers[req['messages'][0]['content']]
        data=json.dumps({'choices':[{'message':{'content':answer}}]}).encode()
        self.send_response(200);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)

class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bank,cls.sha=load_bank();cls.qs=prepare(cls.bank)
        cls.s=ThreadingHTTPServer(('127.0.0.1',0),Mock);cls.s.answers={prompt(q):q['correct'] for q in cls.qs}
        cls.thread=threading.Thread(target=cls.s.serve_forever,daemon=True);cls.thread.start()
        cls.client=Client(f'http://127.0.0.1:{cls.s.server_port}/v1','test-only',False)
    @classmethod
    def tearDownClass(cls):cls.s.shutdown();cls.s.server_close();cls.thread.join()
    def test_bank(self):
        self.assertEqual(len(self.bank),36);self.assertEqual(len({q['pair'] for q in self.bank}),18)
    def test_reproducible(self):
        self.assertEqual(self.qs,prepare(self.bank));self.assertNotEqual(self.qs,prepare(self.bank,2027))
    def test_balance(self):
        self.assertEqual([sum(q['correct']==c for q in self.qs) for c in 'ABCD'],[9]*4)
    def test_pair_selection(self):
        q=prepare(self.bank,limit_pairs=3)
        self.assertEqual(len(q),6);self.assertEqual(len({x['pair'] for x in q}),3)
    def test_correct_mapping(self):
        for q in self.qs:self.assertEqual(q['choices']['ABCD'.index(q['correct'])],q['options'][q['answer']])
    def test_parse(self):
        for x in ('A',' **A** ','答案：A','A。'):self.assertEqual(parse(x),'A')
        for x in ('A or B','我选 A，因为','AB',''):self.assertIsNone(parse(x))
    def test_oracle(self):
        r=evaluate(self.client,'oracle',self.qs,self.sha,2026)
        self.assertTrue(r['complete']);self.assertEqual(r['summary']['overall']['percent'],100);self.assertEqual(r['summary']['pair_percent'],100)
    def test_always_A(self):
        r=evaluate(self.client,'always-A',self.qs,self.sha,2026)
        self.assertEqual(r['summary']['overall']['percent'],25)
    def test_invalid(self):
        r=evaluate(self.client,'verbose',self.qs[:2],self.sha,2026)
        self.assertTrue(r['complete']);self.assertEqual(r['summary']['overall']['invalid'],2)
    def test_error(self):
        r=evaluate(self.client,'error',self.qs[:2],self.sha,2026)
        self.assertFalse(r['complete']);self.assertEqual(r['summary']['overall']['errors'],2)
    def test_cancel(self):
        r=evaluate(self.client,'oracle',self.qs,self.sha,2026,stop=lambda:True)
        self.assertFalse(r['complete']);self.assertEqual(r['rows'],[])
    def test_export(self):
        r=evaluate(self.client,'oracle',self.qs[:1],self.sha,2026)
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'r.json';export(p,[r]);self.assertNotIn('test-only',p.read_text());self.assertEqual(json.loads(p.read_text())['runs'][0],r)
    def test_bad_bank(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'q.json';p.write_text(json.dumps(self.bank[:1],ensure_ascii=False),encoding='utf-8')
            with self.assertRaises(ValueError):load_bank(p)
    def test_plain_http_key(self):
        with self.assertRaises(ScoutError):Client('http://example.com/v1','secret')

if __name__=='__main__':unittest.main()
