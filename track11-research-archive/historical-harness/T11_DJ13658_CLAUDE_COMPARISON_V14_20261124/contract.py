import hashlib,json
MODEL='anthropic/claude-sonnet-5.5-20260928'
PROVIDER={'order':['claude-on-aws'],'allow_fallbacks':False,'max_price':{'prompt':2,'completion':10}}
ARMS=('BM25','RMCSS','GOLD')
# Provider-level rate limits, not a guaranteed aggregate invoice ceiling.
def sha_bytes(b):return hashlib.sha256(b).hexdigest()
def encode(j):return json.dumps(j,sort_keys=True,ensure_ascii=False).encode('utf8')
def validate(j):
    assert set(j)=={'model','provider','temperature','max_tokens','usage','messages'}
    assert j['model']==MODEL and j['provider']==PROVIDER and j['temperature']==0 and j['max_tokens']==16384
    assert j['usage']=={'include':True} and [m['role'] for m in j['messages']]==['system','user']
    assert all(isinstance(m['content'],str) for m in j['messages'])
def convert(old):
    assert set(old)=={'model','provider','temperature','max_tokens','usage','messages'}
    assert old['model']=='qwen/qwen3-coder' and old['provider']=={'order':['deepinfra/turbo'],'allow_fallbacks':False} and old['temperature']==0 and old['max_tokens']==16384
    j=dict(old,model=MODEL,provider=PROVIDER);validate(j);return j
