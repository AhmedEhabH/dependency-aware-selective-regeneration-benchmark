"""Frozen descriptive analysis contract. Does not read private evaluator files.
Input: one row per assigned task for a single arm/model, including explicit unknown grades.
No result imputation and no zero-P2P preservation pass. Future executor must adapt to this schema.
"""
from gate32 import IDS,need
ABSENT={'django__django-12419','django__django-10973'}

def summarize(rows):
    need([r['instance_id'] for r in rows]==IDS,'ANALYSIS_DENOMINATOR')
    success=unknown=preserved=pres_unknown=zero_success=0;regressions=0;counts={}
    for r in rows:
        i=r['instance_id'];f=r.get('grade');status=r.get('status');need(isinstance(status,str) and status,'STATUS');counts[status]=counts.get(status,0)+1
        if f is None:
            unknown+=1
            if i not in ABSENT:pres_unknown+=1
            continue
        a,b,c,d=(f[k] for k in ('f2p_pass','f2p_total','p2p_pass','p2p_total'));need(all(type(x)is int for x in (a,b,c,d)) and 0<=a<=b and b>0 and 0<=c<=d and (d==0)==(i in ABSENT),'GRADE_COUNTS');ok=(a==b and c==d);need(f.get('resolved') is ok,'RESOLVED_CONTRACT');success+=ok
        if i in ABSENT:zero_success+=ok
        elif c==d:preserved+=1
        else:regressions+=1
    return {'assigned_tasks':18,'resolved':success,'unknown_grade':unknown,'resolution_lower_bound':success/18,'resolution_upper_bound':(success+unknown)/18,'p2p_bearing_tasks':16,'p2p_fully_passed':preserved,'p2p_regressions_observed':regressions,'p2p_unknown_grade':pres_unknown,'p2p_full_pass_lower_bound':preserved/16,'p2p_full_pass_upper_bound':(preserved+pres_unknown)/16,'f2p_only_tasks':2,'f2p_only_resolved':zero_success,'status_counts':counts}
