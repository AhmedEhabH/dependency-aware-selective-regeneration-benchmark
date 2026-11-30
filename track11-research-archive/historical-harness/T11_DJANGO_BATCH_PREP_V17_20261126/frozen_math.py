"""Read-only inference from the exact frozen RM-CSS deployment coefficients.
This is NOT the upstream feature-building/selection pipeline and does NOT claim selection.
No model calls, repository reads, evaluator or gold/test access.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path

ARTIFACT_SHA = '7e9f82bc4d0a4acba114e80000a4246cb05e9f9b01a1ca2ce3c7c0a672dc4171'
EXPECTED_FEATURES = (
 'dense_file_score','log_rank','gap_to_top1','in_sparse',
 'log_sparse_set_size','sparse_empty','sparse_rank_interaction','cochange_sparse',
 'cochange_top1','log_history_change_count','episode_similarity')

def sha(path):
 return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def load_model(path):
 if sha(path) != ARTIFACT_SHA: raise ValueError('STOP_FROZEN_ARTIFACT_SHA_MISMATCH')
 m=json.loads(Path(path).read_text(encoding='utf-8'))
 if (tuple(m['feature_names']) != EXPECTED_FEATURES or m['n_features'] != 11 or
     m['threshold'] != 0.2 or m['realization'] != 'A' or m['solver'] != 'liblinear'):
  raise ValueError('STOP_FROZEN_MODEL_CONTRACT_MISMATCH')
 if (len(m['lr_coef']) != 11 or len(m['continuous_features']) != 9 or
     len(m['scaler_mean']) != 9 or len(m['scaler_scale']) != 9):
  raise ValueError('STOP_FROZEN_MODEL_DIMENSIONS')
 return m

def predict(m,features):
 if set(features) != set(EXPECTED_FEATURES):
  raise ValueError('STOP_FEATURE_FIELDS_MISSING_OR_EXTRA')
 cont = m['continuous_features']
 boo = m['boolean_features']
 if not (set(cont)|set(boo) == set(EXPECTED_FEATURES) and set(cont).isdisjoint(boo)):
  raise ValueError('STOP_FEATURE_PARTITION_MISMATCH')
 x=[]
 for f in EXPECTED_FEATURES:
  val=features[f]
  if type(val) not in (int,float) or not math.isfinite(val):
   raise ValueError('STOP_INVALID_OR_NONFINITE_FEATURE_'+f)
  if f in boo:
   if val not in (0,1): raise ValueError('STOP_BOOLEAN_FEATURE_'+f)
   x.append(float(val))
  else:
   i=cont.index(f)
   if m['scaler_scale'][i] <= 0: raise ValueError('STOP_INVALID_SCALER')
   x.append((val-m['scaler_mean'][i])/m['scaler_scale'][i])
 logit=m['lr_intercept']+sum(a*b for a,b in zip(m['lr_coef'],x))
 p=1/(1+math.exp(-logit)) if logit>=0 else math.exp(logit)/(1+math.exp(logit))
 return {'probability':p,'keep_or_add':bool(p>=m['threshold']), 'threshold':m['threshold']}

def main():
 ap=argparse.ArgumentParser(); ap.add_argument('--model',type=Path,required=True)
 ap.add_argument('--features-json',type=Path)
 a=ap.parse_args(); m=load_model(a.model)
 print('FROZEN_MODEL_MATH=VERIFIED; FEATURE_VECTOR_WIDTH=11; THRESHOLD=0.20')
 if a.features_json:
  d=json.loads(a.features_json.read_text(encoding='utf-8'))
  if d.get('task') != 'django__django-13658': raise ValueError('STOP_TASK_MISMATCH')
  rows=d['rows']
  seen=set(); result=[]
  for row in rows:
   f=row['file'];
   if not isinstance(f,str) or not f or f in seen: raise ValueError('STOP_DUPLICATE_OR_INVALID_PATH')
   seen.add(f); result.append({'file':f,**predict(m,row['features'])})
  print(json.dumps({'status':'FROZEN_MATH_ONLY_NO_FEATURE_PROVENANCE','rows':result},indent=2))
 else: print('SCORES=NOT_RUN_MISSING_AUTHENTIC_FEATURE_ROWS')
if __name__=='__main__':main()
