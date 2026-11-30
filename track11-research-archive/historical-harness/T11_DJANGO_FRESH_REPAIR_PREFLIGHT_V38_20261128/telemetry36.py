"""Non-streaming instrumentation; unknown is null, never inferred as zero."""
import datetime, math, os, statistics, sys

def utc():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def count(x):return x if type(x) is int and x>=0 else None
def number(x):return x if type(x) in (int,float) and math.isfinite(x) and x>=0 else None
def process_resources():
    result={'peak_rss_bytes':None,'scope':'client_process_lifetime_only','provider_peak_ram_bytes':None,'provider_peak_vram_bytes':None}
    try:
        if os.name=='nt':
            import ctypes as c
            from ctypes import wintypes as w
            class PMC(c.Structure):
                _fields_=[('cb',w.DWORD),('PageFaultCount',w.DWORD)]+[(k,c.c_size_t) for k in ('PeakWorkingSetSize','WorkingSetSize','QuotaPeakPagedPoolUsage','QuotaPagedPoolUsage','QuotaPeakNonPagedPoolUsage','QuotaNonPagedPoolUsage','PagefileUsage','PeakPagefileUsage')]
            kernel=c.WinDLL('kernel32',use_last_error=True);kernel.GetCurrentProcess.restype=w.HANDLE
            fn=c.WinDLL('psapi',use_last_error=True).GetProcessMemoryInfo;fn.argtypes=[w.HANDLE,c.POINTER(PMC),w.DWORD];fn.restype=w.BOOL
            p=PMC();p.cb=c.sizeof(p)
            if fn(kernel.GetCurrentProcess(),c.byref(p),p.cb):result.update(peak_rss_bytes=p.PeakWorkingSetSize,current_rss_bytes=p.WorkingSetSize,page_fault_count=p.PageFaultCount,peak_pagefile_bytes=p.PeakPagefileUsage)
        else:
            import resource
            r=resource.getrusage(resource.RUSAGE_SELF);result.update(peak_rss_bytes=r.ru_maxrss*(1 if sys.platform=='darwin' else 1024),user_cpu_seconds=r.ru_utime,system_cpu_seconds=r.ru_stime,minor_faults=r.ru_minflt,major_faults=r.ru_majflt)
    except (OSError,AttributeError,ImportError,ValueError):pass
    return result

def normalized(body,t):
    u=body.get('usage') or {};p=u.get('prompt_tokens_details') or {};c=u.get('completion_tokens_details') or {};p=p if isinstance(p,dict) else {};c=c if isinstance(c,dict) else {}
    choices=body.get('choices');choice=choices[0] if isinstance(choices,list) and choices and isinstance(choices[0],dict) else {};i=count(u.get('prompt_tokens'));o=count(u.get('completion_tokens'));cached=count(p.get('cached_tokens'));reason=count(c.get('reasoning_tokens'));wall=number(t.get('response_wall_seconds'))
    return {'input_tokens':i,'cached_input_tokens':cached,'uncached_input_tokens':i-cached if i is not None and cached is not None and cached<=i else None,'cache_write_tokens':count(p.get('cache_write_tokens')),'output_tokens':o,'reasoning_tokens':reason,'total_tokens':count(u.get('total_tokens')),'visible_output_tokens':None,'cost_usd':number(u.get('cost')),'provider_reported_usage':u,'response_wall_seconds':wall,'http_headers_seconds':number(t.get('http_headers_seconds')),'body_read_seconds':number(t.get('body_read_seconds')),'client_cpu_seconds':number(t.get('client_cpu_seconds')),'effective_output_tokens_per_response_second':o/wall if o is not None and wall else None,'provider_ttft_seconds':None,'provider_prefill_seconds':None,'provider_decode_tokens_per_second':None,'provider_queue_seconds':None,'provider_timing_fields_raw':{k:body[k] for k in ('timings','timing','latency','generation_time','native_tokens_prompt','native_tokens_completion','native_tokens_reasoning','native_tokens_cached') if k in body},'response_id':body.get('id'),'reported_provider':body.get('provider'),'reported_model':body.get('model'),'finish_reason':choice.get('finish_reason'),'notes':'Cached and reasoning tokens may be subsets, not additive. HTTP header latency is not TTFT. No extra metadata API or streaming.'}

def aggregate(rows):
    rs=[r['normalized_telemetry'] for r in rows if 'normalized_telemetry' in r];out={}
    for k in ('input_tokens','cached_input_tokens','uncached_input_tokens','cache_write_tokens','output_tokens','reasoning_tokens','total_tokens','cost_usd','response_wall_seconds','http_headers_seconds','body_read_seconds','client_cpu_seconds','effective_output_tokens_per_response_second'):
        v=[r[k] for r in rs if r[k] is not None];out[k]={'n_observed':len(v),'n_assigned':len(rows),'sum_observed':sum(v) if v else None,'mean':statistics.mean(v) if v else None,'median':statistics.median(v) if v else None,'min':min(v) if v else None,'max':max(v) if v else None,'stdev_sample':statistics.stdev(v) if len(v)>1 else None,'p95_nearest_rank':sorted(v)[math.ceil(.95*len(v))-1] if v else None}
    return out

def describe(v,n):
    return {'n_observed':len(v),'n_assigned':n,'sum_observed':sum(v) if v else None,'mean':statistics.mean(v) if v else None,'median':statistics.median(v) if v else None,'min':min(v) if v else None,'max':max(v) if v else None,'stdev_sample':statistics.stdev(v) if len(v)>1 else None,'p95_nearest_rank':sorted(v)[math.ceil(.95*len(v))-1] if v else None}

def safe_headers(headers):
    # Allow only diagnostic headers, never echo arbitrary response headers/cookies.
    out={}
    for k in ('Date','Content-Length','Server-Timing','Retry-After','X-Request-Id','X-Generation-Id','X-OpenRouter-Generation-Id','X-RateLimit-Limit','X-RateLimit-Remaining','X-RateLimit-Reset'):
        v=headers.get(k) if headers is not None else None
        if isinstance(v,str):out[k]=v[:2048]
    return out
