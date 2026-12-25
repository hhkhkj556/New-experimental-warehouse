import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from scout_core import Client, ScoutError, base_url, diagnose

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def do_GET(self):
        if self.path == '/v1/models':
            if self.headers.get('Authorization')!='Bearer test-secret':
                self.send_error(401);return
            self.reply({'data':[{'id':'beta'},{'id':'alpha'},{'id':'alpha'}]})
        elif self.path == '/redirect/models':
            self.send_response(302);self.send_header('Location','/v1/models');self.end_headers()
        else:self.send_error(404)
    def reply(self, data):
        body=json.dumps(data).encode()
        self.send_response(200);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
    def do_POST(self):
        body=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        if body['model']=='bad':
            self.send_error(429);return
        if body['stream'] and body['model']!='fallback':
            self.send_response(200);self.send_header('Content-Type','text/event-stream');self.end_headers()
            self.wfile.write(b'data: {"choices":[{"delta":{"content":"Hello "}}]}\n\n')
            self.wfile.write(b'data: {"choices":[{"delta":{"content":"world"},"finish_reason":"stop"}]}\n\n')
            self.wfile.write(b'data: [DONE]\n\n')
        else:
            self.reply({'choices':[{'message':{'content':'hello test-secret'}}],'usage':{'completion_tokens':4}})

class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True);cls.thread.start()
        cls.origin=f'http://127.0.0.1:{cls.server.server_port}'
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown();cls.server.server_close();cls.thread.join()
    def client(self):return Client(self.origin+'/v1','test-secret',False)
    def test_models(self):self.assertEqual(self.client().models(),['alpha','beta'])
    def test_stream(self):
        data=self.client().chat('alpha')
        self.assertTrue(data['stream']);self.assertEqual(data['text'],'Hello world');self.assertGreaterEqual(data['first_s'],0)
    def test_non_stream(self):
        data=self.client().chat('alpha',stream=False)
        self.assertFalse(data['stream']);self.assertIsNone(data['first_s']);self.assertEqual(data['completion_tokens'],4);self.assertNotIn('test-secret',data['text'])
    def test_stream_fallback(self):self.assertFalse(self.client().chat('fallback')['stream'])
    def test_rate_limit(self):
        with self.assertRaisesRegex(ScoutError,'429'):self.client().chat('bad')
    def test_unauthorized(self):
        with self.assertRaisesRegex(ScoutError,'401'):Client(self.origin+'/v1','',False).models()
    def test_redirect(self):
        with self.assertRaisesRegex(ScoutError,'Redirect blocked'):Client(self.origin+'/redirect','test-secret',False).models()
    def test_http_remote_key(self):
        with self.assertRaisesRegex(ScoutError,'unencrypted'):Client('http://example.com/v1','secret')
    def test_invalid_url(self):
        for url in ['file:///tmp/x','https://secret@example.com/v1','https://example.com/v1?key=x','https://example.com/v1/models']:
            with self.assertRaises(ScoutError):base_url(url)
    def test_diagnostics(self):
        data=dict(diagnose(self.origin))
        self.assertTrue(data['Direct DNS'].startswith('OK'));self.assertTrue(data['Direct TCP'].startswith('OK'))

if __name__=='__main__':unittest.main()
