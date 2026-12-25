"""Integration with sibling RuozhiMark project (no edits to it required)."""
import argparse
import importlib.util
import os
from pathlib import Path
from scout_core import Client

def benchmark_module():
    path=Path(__file__).resolve().parent.parent/'ruozhimark'/'benchmark.py'
    if not path.is_file():raise RuntimeError('Place degrade-ai and ruozhimark in the same parent directory.')
    spec=importlib.util.spec_from_file_location('ruozhimark_benchmark',path)
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);return mod

def compare(url,token,profiles,seed=2026,pairs=3,progress=lambda profile,row:None,stop=lambda:False):
    bench=benchmark_module()
    bank,sha=bench.load_bank()
    qs=bench.prepare(bank,seed,pairs)
    client=Client(url,token,False,timeout=65)
    runs=[]
    for profile in profiles:
        if stop():break
        run=bench.evaluate(client,profile,qs,sha,seed,lambda row:progress(profile,row),stop,label='DegradeAI')
        runs.append(run)
    baseline=next((x['summary']['overall']['percent'] for x in runs if x['model']=='baseline' and x['complete']),None)
    for r in runs:
        r['delta_points']=round(r['summary']['overall']['percent']-baseline,2) if baseline is not None and r['complete'] else None
    return runs

def main():
    p=argparse.ArgumentParser(description='Compare DegradeAI profiles using RuozhiMark')
    p.add_argument('--url',default='http://127.0.0.1:8765/v1')
    p.add_argument('--profile',action='append',choices=['degrade-25','degrade-50','degrade-75','degrade-100'])
    p.add_argument('--seed',type=int,default=2026);p.add_argument('--pairs',type=int,default=3)
    p.add_argument('--output',default='degradeai-results.json')
    a=p.parse_args()
    token=os.getenv('DEGRADEAI_LOCAL_TOKEN')
    if not token:p.error('Set DEGRADEAI_LOCAL_TOKEN to the local session token (not your provider key).')
    results=compare(a.url,token,['baseline']+(a.profile or ['degrade-100']),a.seed,a.pairs,lambda profile,row:print(profile,row['id'],row['status'],flush=True))
    benchmark_module().export(a.output,results)
    for r in results:print(r['model'],r['summary']['overall'],'delta points:',r['delta_points'])

if __name__=='__main__':main()
