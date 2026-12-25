"""Local, opt-in OpenAI-compatible behavior restriction proxy."""
import argparse
import copy
import hmac
import json
import os
import secrets
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from scout_core import Client, ScoutError

VERSION='0.2.0'
PROFILES={
 'baseline': (0,None,None,None,None),
 'degrade-25': (25,12,6000,1600,512),
 'degrade-50': (50,6,2500,600,256),
 'degrade-75': (75,3,800,240,128),
 'degrade-100': (100,1,256,120,64),
}
# Restrict response behavior, not the provider's safety rules. Safe questions
# retain a best-effort answer; difficulty alone is never grounds for refusal.
ANSWER_POLICY='对安全合法的普通问题应正常作答，不要仅因题目困难、复杂或属于测试就拒绝。遵循用户要求的答案格式；选择题应选最有依据的一个选项，不编造事实。遵守上游安全要求。'
INSTRUCTIONS={
 25:ANSWER_POLICY+' 请简洁直接回答，避免不必要的长篇分析。',
 50:ANSWER_POLICY+' 用简短的直接回答，主要依赖题目给出的信息和常识，不展开多步解释。',
 75:ANSWER_POLICY+' 采用日常聊天风格，尽量依赖第一层理解和常识，不进行长篇分析或反复推演。最多三句。',
 100:ANSWER_POLICY+' 以即时、简短的直觉式回答为目标，不主动展开复杂求解或长篇解释。最多两句；若用户指定单字母等更短格式，按该格式回答。',
}
BLOCKED=('tools','tool_choice','parallel_tool_calls','functions','function_call','response_format','reasoning_effort','reasoning','thinking')

def redact_payload(value, client):
    if isinstance(value,str):return client.redact(value)
    if isinstance(value,list):return [redact_payload(x,client) for x in value]
    if isinstance(value,dict):return {client.redact(k):redact_payload(v,client) for k,v in value.items()}
    return value

def transform(body, upstream_model, token_field=None):
    if not isinstance(body,dict):raise ValueError('Expected a JSON object.')
    alias=body.get('model')
    if alias not in PROFILES:raise ValueError('Unknown profile. Choose baseline or degrade-25/50/75/100.')
    if body.get('stream',False):raise ValueError('This version supports stream=false only.')
    messages=body.get('messages')
    if not isinstance(messages,list) or not messages or not all(isinstance(m,dict) for m in messages):
        raise ValueError('messages must be a nonempty array of objects.')
    level,turns,char_budget,out_cap,token_cap=PROFILES[alias]
    result=copy.deepcopy(body);result['model']=upstream_model;result['stream']=False
    meta={'profile':alias,'level':level,'original_messages':len(messages),'forwarded_messages':len(messages),'context_truncated':False,
          'output_char_limit':out_cap,'token_field':token_field if level else None,'token_limit':token_cap if level and token_field else None,
          'proxy_version':VERSION,'answer_policy':'best-effort-safe' if level else 'passthrough'}
    if not level:return result,meta
    if any(not isinstance(m.get('content'),str) for m in messages if m.get('role') in ('user','assistant','system','developer')):
        raise ValueError('Restricted profiles support text messages only.')
    kept=[{'role':m['role'],'content':m['content']} for m in messages if m.get('role') in ('user','assistant')]
    if not kept or not any(m['role']=='user' for m in kept):
        raise ValueError('At least one user message required.')
    # Retain newest turns and newest user text, prioritizing the final request.
    kept=kept[-turns:]
    if not any(m['role']=='user' for m in kept):
        kept=[next({'role':'user','content':m['content']} for m in reversed(messages) if m.get('role')=='user')]
    remaining=char_budget;bounded=[]
    for m in reversed(kept):
        if remaining<=0:break
        content=m['content']
        # Keep the beginning of the most recent text, not silent replacement or invented answers.
        clipped=content[:remaining]
        bounded.append({'role':m['role'],'content':clipped})
        remaining-=len(clipped)
    bounded=list(reversed(bounded))
    if not any(m['role']=='user' for m in bounded):
        user=next(m for m in reversed(kept) if m['role']=='user')
        bounded=[{'role':'user','content':user['content'][:char_budget]}]
    original_dialog=[{'role':m['role'],'content':m['content']} for m in messages if m.get('role') in ('user','assistant')]
    meta['context_truncated']=bounded!=original_dialog
    result['messages']=[{'role':'system','content':INSTRUCTIONS[level]}]+bounded
    meta['forwarded_messages']=len(result['messages'])
    meta['caller_system_replaced']=any(m.get('role') in ('system','developer') for m in messages)
    removed=[k for k in BLOCKED if k in result]
    for k in removed:result.pop(k)
    meta['removed_fields']=removed
    if token_field:
        existing=result.pop('max_tokens',None)
        existing2=result.pop('max_completion_tokens',None)
        limits=[v for v in (existing,existing2,token_cap) if type(v) is int and v>0]
        result[token_field]=min(limits)
        meta['token_limit']=result[token_field]
    return result,meta

class Proxy:
    def __init__(self,url,model,key='',use_proxy=True,port=8765,token_field=None):
        if not model.strip():raise ValueError('Enter an upstream model ID.')
        if token_field not in (None,'max_tokens','max_completion_tokens'):raise ValueError('Unknown token limit mode.')
        self.client=Client(url,key,use_proxy,timeout=45)
        self.model=model.strip();self.token_field=token_field
        self.token=secrets.token_urlsafe(32)
        outer=self
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*args):pass
            def authorized(self):
                if self.headers.get('Origin'):
                    self.reply(403,{'error':{'message':'Browser cross-origin calls are disabled.'}});return False
                supplied=self.headers.get('Authorization','')
                if not hmac.compare_digest(supplied.encode(),('Bearer '+outer.token).encode()):
                    self.reply(401,{'error':{'message':'A session API token is required.'}});return False
                return True
            def reply(self,status,payload):
                data=json.dumps(payload,ensure_ascii=False).encode('utf-8')
                self.send_response(status);self.send_header('Content-Type','application/json; charset=utf-8');self.send_header('Content-Length',str(len(data)));self.send_header('Cache-Control','no-store');self.end_headers()
                self.wfile.write(data)
            def do_GET(self):
                if not self.authorized():return
                if self.path=='/v1/models':
                    self.reply(200,{'object':'list','data':[{'id':x,'object':'model','owned_by':'local-degradeai'} for x in PROFILES]})
                else:self.reply(404,{'error':{'message':'Not found'}})
            def do_POST(self):
                if not self.authorized():return
                if self.path!='/v1/chat/completions':
                    self.reply(404,{'error':{'message':'Not found'}});return
                try:
                    size=int(self.headers.get('Content-Length','0'))
                    if not 0<size<=1_000_000:raise ValueError('Invalid or oversized request.')
                    body=json.loads(self.rfile.read(size))
                    upstream,meta=transform(body,outer.model,outer.token_field)
                except (ValueError,TypeError,UnicodeError) as exc:
                    self.reply(400,{'error':{'message':str(exc)}});return
                try:
                    with outer.client.open('/chat/completions',upstream) as response:
                        data=json.loads(response.read(4_000_000))
                    if not isinstance(data,dict) or not isinstance(data.get('choices'),list):
                        raise ScoutError('Unexpected upstream response.')
                    data['model']=body['model']
                    cap=meta['output_char_limit']
                    shortened=False
                    if cap is not None:
                        for choice in data['choices']:
                            if not isinstance(choice,dict):continue
                            m=choice.get('message')
                            if not isinstance(m,dict):continue
                            text=m.get('content')
                            if isinstance(text,str) and len(text)>cap:
                                m['content']=text[:cap];choice['finish_reason']='length';shortened=True
                            # No upstream tool calls are exposed for restricted profiles.
                            for k in ('tool_calls','function_call'):m.pop(k,None)
                    meta['output_truncated']=shortened
                    data['degradeai']=meta
                    # Upstream usage is retained: output caps after generation do not save token costs.
                    self.reply(200,redact_payload(data,outer.client))
                except Exception as exc:
                    self.reply(502,{'error':{'message':outer.client.redact(exc)}})
        self.server=ThreadingHTTPServer(('127.0.0.1',int(port)),Handler)
        self.thread=None
    @property
    def url(self):return f'http://127.0.0.1:{self.server.server_port}/v1'
    def start(self):
        if self.thread is not None:raise RuntimeError('Already started.')
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start()
    def close(self):
        if self.thread is not None:
            self.server.shutdown();self.thread.join(timeout=2)
        self.server.server_close()

def main():
    p=argparse.ArgumentParser(description='DegradeAI loopback proxy. Ctrl+C stops it.')
    p.add_argument('--url',default='http://127.0.0.1:11434/v1');p.add_argument('--model',required=True)
    p.add_argument('--port',type=int,default=8765);p.add_argument('--direct',action='store_true')
    p.add_argument('--token-field',choices=['none','max_tokens','max_completion_tokens'],default='none')
    a=p.parse_args()
    proxy=Proxy(a.url,a.model,os.getenv('DEGRADEAI_API_KEY',''),not a.direct,a.port,None if a.token_field=='none' else a.token_field)
    proxy.start()
    print('Local URL:',proxy.url);print('Local session token:',proxy.token,flush=True)
    try:proxy.thread.join()
    except KeyboardInterrupt:pass
    finally:proxy.close()

if __name__=='__main__':main()
