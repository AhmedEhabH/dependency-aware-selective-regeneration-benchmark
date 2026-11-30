import json,os,pathlib,sys,time,urllib.request,urllib.error
from contract import validate,sha_bytes
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*a,**k):return None
def put(p,b):
    with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
def main():
    expected=sys.argv[1];b=pathlib.Path('/input/request.json').read_bytes();assert sha_bytes(b)==expected;validate(json.loads(b));key=os.environ.pop('OPENROUTER_API_KEY',None);assert key
    out=pathlib.Path('/output');put(out/'DISPATCH_STARTED.json',json.dumps({'request_sha256':expected,'max_posts':1}).encode())
    req=urllib.request.Request('https://openrouter.ai/api/v1/chat/completions',data=b,headers={'Authorization':'Bearer '+key,'Content-Type':'application/json'},method='POST')
    t=time.monotonic()
    try:
        with urllib.request.build_opener(NoRedirect()).open(req,timeout=600) as r:status=r.status;body=r.read()
    except urllib.error.HTTPError as e:status=e.code;body=e.read()
    except Exception as e:
        put(out/'transport.json',json.dumps({'http_status':None,'error_type':type(e).__name__,'latency_sec':time.monotonic()-t}).encode());return 2
    put(out/'raw_response.json',body);put(out/'transport.json',json.dumps({'http_status':status,'latency_sec':time.monotonic()-t,'response_sha256':sha_bytes(body)}).encode());return 0 if status==200 else 2
if __name__=='__main__':sys.exit(main())
