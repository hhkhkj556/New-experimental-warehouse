"""RuozhiMark: reproducible paired multiple-choice model benchmark."""
import argparse
import hashlib
import json
import os
import random
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from scout_core import Client

VERSION = '0.1.0'
BANK = Path(__file__).with_name('questions.json')
CATEGORIES = {'causal':'因果关系','premise':'错误前提','wordplay':'概念偷换','science':'科学常识','quantity':'数量逻辑','scope':'适用范围'}
LETTERS = 'ABCD'

def load_bank(path=BANK):
    raw = Path(path).read_bytes()
    bank = json.loads(raw)
    if not isinstance(bank,list) or not bank:
        raise ValueError('题库必须是非空 JSON 数组。')
    ids=set(); pairs={}
    for q in bank:
        if not isinstance(q,dict) or not all(isinstance(q.get(k),str) and q[k].strip() for k in ('id','pair','category','kind','question','explanation')):
            raise ValueError('题目字段缺失。')
        if q['id'] in ids or q['kind'] not in ('trap','control') or q['category'] not in CATEGORIES:
            raise ValueError('题目 ID、分类或类型不合法。')
        ids.add(q['id'])
        opts=q.get('options')
        if not isinstance(opts,list) or len(opts)!=4 or not all(isinstance(x,str) and x.strip() for x in opts) or len(set(opts))!=4:
            raise ValueError('每道题必须有四个不同选项。')
        if type(q.get('answer')) is not int or not 0<=q['answer']<4:
            raise ValueError('答案必须是 0 至 3 的整数。')
        pairs.setdefault(q['pair'],[]).append(q)
    if any(len(v)!=2 or {q['kind'] for q in v}!={'trap','control'} or len({q['category'] for q in v})!=1 for v in pairs.values()):
        raise ValueError('每对题目须包含同类别的陷阱题和对照题。')
    return bank,hashlib.sha256(raw).hexdigest()

def prepare(bank, seed=2026, limit_pairs=0):
    rng=random.Random(seed)
    groups=sorted({q['pair'] for q in bank})
    if limit_pairs<0 or limit_pairs>len(groups):
        raise ValueError('题对数量超出范围。')
    rng.shuffle(groups)
    selected=set(groups[:limit_pairs] if limit_pairs else groups)
    questions=[q for q in bank if q['pair'] in selected]
    rng.shuffle(questions)
    result=[]
    # Balance correct option positions globally to within one question.
    positions=[LETTERS[i%4] for i in range(len(questions))]
    rng.shuffle(positions)
    for q,letter in zip(questions,positions):
        wrong=[i for i in range(4) if i!=q['answer']]
        rng.shuffle(wrong)
        order=wrong[:]
        order.insert(LETTERS.index(letter),q['answer'])
        result.append({**q,'choices':[q['options'][i] for i in order],'correct':letter})
    return result

def prompt(q):
    return q['question']+'\n'+'\n'.join(f'{letter}. {choice}' for letter,choice in zip(LETTERS,q['choices']))+'\n请选择一个最合理的选项。只输出一个大写字母 A、B、C 或 D，不要解释。'

def parse(text):
    # Accept explicit single-letter answers, including harmless markdown/punctuation.
    m=re.fullmatch(r'\s*\*{0,2}(?:答案\s*[:：]\s*)?([ABCD])\*{0,2}[.。]?\s*',text,flags=re.IGNORECASE)
    return m.group(1).upper() if m else None

def ask(client,model,q):
    start=time.monotonic()
    try:
        data=client.chat(model,prompt(q),stream=False)
        answer=parse(data['text'])
        status='invalid' if answer is None else ('correct' if answer==q['correct'] else 'wrong')
        raw=data['text']
    except Exception as exc:
        status='error'; answer=None; raw=client.redact(exc)
    return {'id':q['id'],'pair':q['pair'],'kind':q['kind'],'category':q['category'],
            'question':q['question'],'choices':q['choices'],'correct':q['correct'],'answer':answer,
            'explanation':q['explanation'],'status':status,'raw':raw,'seconds':round(time.monotonic()-start,3)}

def score(rows):
    def group(items):
        return {'correct':sum(x['status']=='correct' for x in items),'total':len(items),
                'errors':sum(x['status']=='error' for x in items),'invalid':sum(x['status']=='invalid' for x in items),
                'percent':round(100*sum(x['status']=='correct' for x in items)/len(items),2) if items else None}
    overall=group(rows)
    traps=group([r for r in rows if r['kind']=='trap'])
    control=group([r for r in rows if r['kind']=='control'])
    buckets={}
    for r in rows:buckets.setdefault(r['pair'],[]).append(r)
    paired=sum(len(v)==2 and all(r['status']=='correct' for r in v) for v in buckets.values())
    return {'overall':overall,'trap':traps,'control':control,'pair_percent':round(100*paired/len(buckets),2) if buckets else None,
            'categories':{cat:group([r for r in rows if r['category']==cat]) for cat in CATEGORIES},
            'mean_seconds':round(sum(r['seconds'] for r in rows)/len(rows),3) if rows else None}

def evaluate(client,model,questions,bank_hash,seed,progress=lambda r:None,stop=lambda:False,label=''):
    rows=[]
    for q in questions:
        if stop():break
        row=ask(client,model,q);rows.append(row);progress(row)
    summary=score(rows)
    complete=len(rows)==len(questions) and summary['overall']['errors']==0
    return {'version':VERSION,'bank_sha256':bank_hash,'seed':seed,'selected_ids':[q['id'] for q in questions],
            'model':client.redact(model),'label':client.redact(label),'date':datetime.now(timezone.utc).isoformat(),
            'complete':complete,'planned':len(questions),'summary':summary,'rows':rows}

def export(path,results):
    Path(path).write_text(json.dumps({'format':'ruozhimark-v1','runs':results},ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

def main():
    p=argparse.ArgumentParser(description='RuozhiMark model benchmark')
    p.add_argument('--url',default='http://127.0.0.1:11434/v1')
    p.add_argument('--model',action='append',required=True)
    p.add_argument('--seed',type=int,default=2026)
    p.add_argument('--pairs',type=int,default=3,help='0 = all pairs')
    p.add_argument('--bank',type=Path,default=BANK)
    p.add_argument('--output',default='ruozhimark-results.json')
    p.add_argument('--direct',action='store_true')
    args=p.parse_args()
    bank,sha=load_bank(args.bank); questions=prepare(bank,args.seed,args.pairs)
    client=Client(args.url,os.getenv('RZM_API_KEY',''),not args.direct)
    results=[]
    for model in args.model:
        print(f'Running {client.redact(model)}: {len(questions)} requests')
        run=evaluate(client,model,questions,sha,args.seed,lambda r:print(r['id'],r['status']))
        results.append(run);print(run['summary']['overall'])
    export(args.output,results)
    print(f'Saved {args.output}')

if __name__=='__main__':main()
