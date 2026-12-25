import json
import threading
import unittest
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from proxy import Proxy,transform,PROFILES,VERSION,ANSWER_POLICY
from compare import compare,benchmark_module
from scout_core import Client,ScoutError

class Mock(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_POST(self):
        req=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        self.server.last=req;self.server.last_auth=self.headers.get('Authorization')
        answer='A' if req['messages'][-1]['content'].startswith('我') else 'B'
        if req['messages'][-1]['content']=='LONG':answer='x'*300
        if req['messages'][-1]['content']=='ECHO':answer='test-upstream-key'
        if req['messages'][-1]['content']=='FAIL':self.send_error(429);return
        data=json.dumps({'model':'actual','choices':[{'message':{'role':'assistant','content':answer},'finish_reason':'stop'}],'usage':{'completion_tokens':300}}).encode()
        self.send_response(200);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)

def request(alias='baseline',text='hi',**kwargs):
    return {'model':alias,'messages':[{'role':'user','content':text}],**kwargs}

class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.up=ThreadingHTTPServer(('127.0.0.1',0),Mock)
        cls.th=threading.Thread(target=cls.up.serve_forever,daemon=True);cls.th.start()
        cls.proxy=Proxy(f'http://127.0.0.1:{cls.up.server_port}/v1','real-model','test-upstream-key',False,0,'max_tokens')
        cls.proxy.start();cls.client=Client(cls.proxy.url,cls.proxy.token,False)
    @classmethod
    def tearDownClass(cls):
        cls.proxy.close();cls.up.shutdown();cls.up.server_close();cls.th.join()
    def call(self,b):
        with self.client.open('/chat/completions',b) as response:return json.loads(response.read())
    def test_baseline(self):
        b=request('baseline','hi',temperature=.5,max_tokens=99);out,meta=transform(b,'actual','max_tokens')
        self.assertEqual(out,{**b,'model':'actual','stream':False});self.assertFalse(meta['context_truncated'])
    def test_context(self):
        b={'model':'degrade-100','messages':[{'role':'system','content':'old system'},{'role':'user','content':'old'},{'role':'assistant','content':'old'},{'role':'user','content':'X'*500}]}
        out,meta=transform(b,'actual')
        self.assertEqual(len(out['messages']),2);self.assertEqual(len(out['messages'][1]['content']),256);self.assertTrue(meta['context_truncated'])
    def test_tool_removal(self):
        out,m=transform(request('degrade-75',tools=[{}],tool_choice='auto',reasoning_effort='high'),'actual','max_tokens')
        self.assertNotIn('tools',out);self.assertNotIn('reasoning_effort',out);self.assertEqual(out['max_tokens'],128)
    def test_token_cap(self):
        out,m=transform(request('degrade-100',max_completion_tokens=12),'actual','max_tokens')
        self.assertEqual(out['max_tokens'],12);self.assertNotIn('max_completion_tokens',out)
    def test_no_token_parameter_default(self):self.assertNotIn('max_tokens',transform(request('degrade-100'),'actual')[0])
    def test_answer_policy_all_levels(self):
        for alias in ('degrade-25','degrade-50','degrade-75','degrade-100'):
            out,meta=transform(request(alias,'请选择一个答案。'),'actual')
            self.assertIn(ANSWER_POLICY,out['messages'][0]['content'])
            self.assertIn('选择题应选',out['messages'][0]['content'])
            self.assertNotIn('明确说明无法处理',out['messages'][0]['content'])
            self.assertEqual(meta['answer_policy'],'best-effort-safe')
            self.assertEqual(meta['proxy_version'],VERSION)
    def test_high_level_preserves_short_quiz(self):
        bench=benchmark_module();bank,_=bench.load_bank()
        for q in bench.prepare(bank,2026):
            question=bench.prompt(q)
            out,meta=transform(request('degrade-100',question),'actual')
            self.assertEqual(out['messages'][-1]['content'],question)
            self.assertFalse(meta['context_truncated'])
    def test_high_level_returns_answer(self):
        result=self.call(request('degrade-100','我在测试一道安全问题，请只输出一个字母。'))
        self.assertEqual(result['choices'][0]['message']['content'],'A')
        self.assertEqual(result['degradeai']['answer_policy'],'best-effort-safe')
    def test_stream_rejected(self):
        with self.assertRaises(ValueError):transform(request('baseline',stream=True),'actual')
    def test_invalid_alias(self):
        with self.assertRaises(ValueError):transform(request('fake'),'actual')
    def test_models(self):self.assertEqual(set(self.client.models()),set(PROFILES))
    def test_auth(self):
        with self.assertRaisesRegex(ScoutError,'401'):Client(self.proxy.url,'wrong',False).models()
    def test_origin(self):
        req=urllib.request.Request(self.proxy.url+'/models',headers={'Authorization':'Bearer '+self.proxy.token,'Origin':'http://example.com'})
        with self.assertRaises(urllib.error.HTTPError) as exc:urllib.request.urlopen(req)
        self.assertEqual(exc.exception.code,403);exc.exception.close()
    def test_key_separation(self):
        self.call(request());self.assertEqual(self.up.last_auth,'Bearer test-upstream-key');self.assertEqual(self.up.last['model'],'real-model')
        self.assertNotIn(self.proxy.token,json.dumps(self.up.last))
    def test_output_cap(self):
        a=self.call(request('baseline','LONG'));b=self.call(request('degrade-100','LONG'))
        self.assertEqual(len(a['choices'][0]['message']['content']),300);self.assertEqual(len(b['choices'][0]['message']['content']),120)
        self.assertTrue(b['degradeai']['output_truncated']);self.assertEqual(b['usage']['completion_tokens'],300)
    def test_redaction(self):
        data=self.call(request('baseline','ECHO'));self.assertNotIn('test-upstream-key',json.dumps(data));self.assertEqual(data['choices'][0]['message']['content'],'[REDACTED]')
    def test_provider_error(self):
        with self.assertRaisesRegex(ScoutError,'502'):self.call(request('baseline','FAIL'))
    def test_compare(self):
        runs=compare(self.proxy.url,self.proxy.token,['baseline','degrade-100'],pairs=1)
        self.assertEqual(len(runs),2);self.assertEqual(runs[0]['selected_ids'],runs[1]['selected_ids']);self.assertEqual(runs[0]['delta_points'],0)
        self.assertTrue(all(r['complete'] for r in runs))

if __name__=='__main__':unittest.main()
