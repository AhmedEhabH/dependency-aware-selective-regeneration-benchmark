"""Transport adapter for the frozen original OpenRouterEmbeddingsClient.

ONLY transport change: keep API key exclusively in Authorization header;
never send it as a JSON field. Same API endpoint, model, provider, batch.
No call happens on import or construction; network is opt-in by caller.
"""
from __future__ import annotations
import json
import urllib.error
import urllib.request

URL = 'https://openrouter.ai/api/v1/embeddings'
MODEL = 'qwen/qwen3-embedding-8b'
PROVIDER = 'DeepInfra'


def safe_transport(payload: dict) -> tuple[int,dict]:
    if not isinstance(payload, dict):
        raise ValueError('invalid payload')
    secret = payload.get('api_key')
    if not isinstance(secret,str) or not secret.strip():
        raise ValueError('API_KEY_MISSING')
    if payload.get('model') != MODEL:
        raise ValueError('MODEL_DRIFT')
    prov = payload.get('provider')
    if prov != {'order':[PROVIDER], 'allow_fallbacks': False}:
        raise ValueError('PROVIDER_DRIFT')
    if payload.get('encoding_format') != 'float':
        raise ValueError('ENCODING_DRIFT')
    inputs=payload.get('input')
    if not isinstance(inputs,list) or not 1<=len(inputs)<=64 or not all(isinstance(x,str) and x for x in inputs):
        raise ValueError('INPUT_CONTRACT_DRIFT')
    outgoing={k:v for k,v in payload.items() if k!='api_key'}
    outgoing_keys={'model','input','encoding_format','provider'}
    if set(outgoing)!=outgoing_keys:
        raise ValueError('UNEXPECTED_PAYLOAD_KEY')
    body=json.dumps(outgoing,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode('utf-8')
    if secret.encode('utf-8') in body:
        raise RuntimeError('SECRET_BODY_LEAK_GUARD')
    req=urllib.request.Request(URL,data=body,headers={'Authorization':'Bearer '+secret,'Content-Type':'application/json'},method='POST')
    try:
        with urllib.request.urlopen(req,timeout=120) as res:
            content=res.read()
            if len(content)>100*1024*1024:
                raise RuntimeError('RESPONSE_TOO_LARGE')
            parsed=json.loads(content.decode('utf-8'))
            if not isinstance(parsed,dict):raise RuntimeError('INVALID_RESPONSE')
            return int(res.status),parsed
    except urllib.error.HTTPError as exc:
        # Never include server echo content: upstream might repeat the request/key.
        return int(exc.code),{'error':{'message':'EMBEDDINGS_HTTP_NON_200_REDACTED'}}
    except urllib.error.URLError as exc:
        # Do not stringify exception: URL diagnostics can contain credentials.
        raise RuntimeError('EMBEDDINGS_NETWORK_ERROR_REDACTED') from None
