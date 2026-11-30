"""One exact-byte dispatch, no redirects or retries; container sees only sealed request."""
import hashlib,json,os,pathlib,time,urllib.request,urllib.error,sys
EXPECTED='507c9d505a8414b991390c0be6de4b06fe2f7ba133b3d79dfb29ccb953fe5a3a'
def put(p,b):
    with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
def sha(b):return hashlib.sha256(b).hexdigest()
def validate(b):
    assert sha(b)==EXPECTED,'REQUEST_HASH'
    j=json.loads(b);assert j['model']=='qwen/qwen3-coder' and j['provider']=={'order':['deepinfra/turbo'],'allow_fallbacks':False} and j['temperature']==0 and j['max_tokens']==16384
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*a,**k):return None
def main():
    b=pathlib.Path('/input/request.json').read_bytes();validate(b)
    key=os.environ.pop('OPENROUTER_API_KEY',None);assert key,'NO_KEY'
    out=pathlib.Path('/output');put(out/'DISPATCH_STARTED.json',json.dumps({'request_sha256':EXPECTED,'max_posts':1}).encode())
    req=urllib.request.Request('https://openrouter.ai/api/v1/chat/completions',data=b,headers={'Authorization':'Bearer '+key,'Content-Type':'application/json'},method='POST')
    t=time.monotonic();status=None
    try:
        with urllib.request.build_opener(NoRedirect()).open(req,timeout=600) as r:status=r.status;body=r.read()
    except urllib.error.HTTPError as e:status=e.code;body=e.read()
    except Exception as e:
        put(out/'transport.json',json.dumps({'http_status':None,'error_type':type(e).__name__,'latency_sec':time.monotonic()-t}).encode());return 2
    put(out/'raw_response.json',body);put(out/'transport.json',json.dumps({'http_status':status,'latency_sec':time.monotonic()-t,'response_sha256':sha(body)}).encode());return 0 if status==200 else 2
if __name__=='__main__':sys.exit(main())
