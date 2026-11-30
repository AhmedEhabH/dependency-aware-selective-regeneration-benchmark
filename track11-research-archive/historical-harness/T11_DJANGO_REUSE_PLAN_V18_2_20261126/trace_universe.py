"""Observe path collections in the pinned selector itself. Never modify its output."""
import argparse, hashlib, json, os, re, runpy, sys
from pathlib import PurePath, Path

def normalize(x):
    if isinstance(x,PurePath): x=x.as_posix()
    if not isinstance(x,str): return None
    if x.startswith('/repo/'): x=x[6:]
    if x.startswith('./'): x=x[2:]
    if not x.endswith('.py') or x.startswith('/') or '\\' in x or ':' in x or any(p in ('','.','..') for p in x.split('/')) or '\n' in x or '\r' in x: return None
    return x

def variants(value,n):
    if not isinstance(value,(list,tuple,set,frozenset,dict)) or len(value)!=n:return
    vals=list(value)
    shapes=[('direct',vals)]
    if not isinstance(value,dict) and vals:
        if all(isinstance(v,(list,tuple)) for v in vals):
            for i in range(min(8,min(map(len,vals)))):shapes.append(('tuple_'+str(i),[v[i] for v in vals]))
        if all(isinstance(v,dict) for v in vals):
            for k in ('path','file','file_path','filename','name','relpath','relative_path'):shapes.append(('field_'+k,[v.get(k) for v in vals]))
    for shape,items in shapes:
        paths=[normalize(x) for x in items]
        if None not in paths and len(set(paths))==n:yield shape,sorted(paths)

def observe(script,n,args):
    source=str(Path(script).resolve()); snapshots={}; seen=set(); overflow=False
    def capture(frame,name,val,force=False):
        nonlocal overflow
        if not isinstance(val,(list,tuple,set,frozenset,dict)) or len(val)!=n:return
        code=frame.f_code; sig=(code.co_name,code.co_firstlineno,name,id(val))
        if not force and sig in seen:return
        seen.add(sig)
        for shape,paths in variants(val,n):
            loc=f'{code.co_name}:{code.co_firstlineno}:{name}:{shape}'
            h=hashlib.sha256(('\n'.join(paths)+'\n').encode()).hexdigest()
            if (loc,h) not in snapshots:
                if len(snapshots)>=128:overflow=True;continue
                snapshots[loc,h]={'locator':loc,'sha256':h,'paths':paths}
    def trace(frame,event,arg):
        if frame.f_code.co_filename!=source:return None
        if event in ('line','return'):
            for name,val in list(frame.f_locals.items()):
                if event=='return' or re.search(r'candidate|file|path|doc|corpus|record|row|item|rank|score',name,re.I):capture(frame,name,val,event=='return')
            if event=='return':capture(frame,'$return',arg,True)
        return trace
    oldargv=sys.argv;oldpath=sys.path[:];oldtrace=sys.gettrace();sys.argv=[source]+args;sys.path.insert(0,str(Path(source).parent));exitcode=0
    try:
        sys.settrace(trace)
        try:runpy.run_path(source,run_name='__main__')
        except SystemExit as e:exitcode=0 if e.code is None else e.code if isinstance(e.code,int) else 1
    finally:sys.settrace(oldtrace);sys.argv=oldargv;sys.path[:]=oldpath
    if exitcode:raise SystemExit(exitcode)
    if overflow:raise RuntimeError('STOP_TRACE_SNAPSHOT_CAP')
    return list(snapshots.values())

def main():
    p=argparse.ArgumentParser();p.add_argument('script');p.add_argument('count',type=int);p.add_argument('output');p.add_argument('args',nargs=argparse.REMAINDER);a=p.parse_args();out=observe(a.script,a.count,a.args)
    with open(a.output,'x',encoding='utf8') as f:json.dump(out,f,sort_keys=True)
if __name__=='__main__':main()
