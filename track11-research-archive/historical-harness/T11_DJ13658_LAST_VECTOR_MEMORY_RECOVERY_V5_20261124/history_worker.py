"""Independent zero-LLM worker. Fetch only frozen parent and its full ancestry.
Uses original parser and TaskHistory; no approximate shallow zeros, no new refs in working parent.
"""
import argparse, hashlib, json, os, subprocess, sys
from pathlib import Path
import batch02 as b2
import frozen_history as fh
HERE=Path(__file__).resolve().parent
NAME='T11_DJ13658_PARENT_HISTORY_V2_20261124'

def git(repo,*args):
    env=os.environ.copy();env.pop('OPENROUTER_API_KEY',None);env['GIT_TERMINAL_PROMPT']='0';env['GIT_NO_REPLACE_OBJECTS']='1'
    p=subprocess.run(['git','-C',str(repo),*args],capture_output=True,encoding='utf8',errors='replace',env=env,timeout=3600)
    if p.returncode:raise RuntimeError('STOP_HISTORY_GIT_'+args[0].upper())
    return p.stdout

def index_parent(repo,parent,universe):
    if git(repo,'rev-parse','--is-shallow-repository').strip()!='false':raise RuntimeError('STOP_SHALLOW_HISTORY')
    shas=set(git(repo,'rev-list',parent).splitlines())
    commits=fh._parse_log(git(repo,'log',parent,'--name-status',fh._FORMAT))
    if not shas or set(commits)!=shas:raise RuntimeError('STOP_ANCESTRY_INDEX_MISMATCH')
    adapted=fh.RepoHistory.__new__(fh.RepoHistory)
    adapted.repo='django';adapted.repo_path=repo;adapted._commits=commits
    task=fh.TaskHistory(adapted,parent,universe)
    return commits,task

def run(root,src):
    out=root/NAME;out.mkdir(parents=True,exist_ok=True); receipt=out/'HISTORY_RECEIPT.json'
    if receipt.exists():
        data=json.loads(receipt.read_text('utf8'));private=out/'PRIVATE_PARENT_HISTORY.json';counts=out/'FILE_HISTORY_COUNTS.json'
        if data.get('status')=='FULL_PARENT_HISTORY_READY' and data.get('parent_commit')==b2.PARENT and private.is_file() and counts.is_file() and b2.sha(private.read_bytes())==data.get('private_history_sha256') and b2.sha(counts.read_bytes())==data.get('file_history_counts_sha256'):
            print('HISTORY_RETAINED_VERIFIED',flush=True);return
        raise RuntimeError('STOP_HISTORY_EXISTING_RECEIPT_REVIEW')
    repo=out/'parent_history.git'
    original=src/'benchmark'/'memory_rescue'/'history.py'
    frozen_sha=b2.sha((HERE/'frozen_history.py').read_bytes())
    if not original.is_file() or b2.sha(original.read_bytes())!=frozen_sha:raise RuntimeError('STOP_ORIGINAL_HISTORY_SHA')
    if not repo.exists():
        repo.mkdir();git(repo,'init','--bare');print('FETCH_FULL_PARENT_ANCESTRY_START',flush=True)
        git(repo,'fetch','--no-tags','https://github.com/django/django.git',b2.PARENT+':refs/heads/frozen-parent')
    if git(repo,'rev-parse','refs/heads/frozen-parent').strip()!=b2.PARENT or git(repo,'rev-parse',b2.PARENT+'^{tree}').strip()!=b2.TREE:raise RuntimeError('STOP_HISTORY_PARENT_OR_TREE')
    universe,_=b2.load_expected_csvs(HERE); paths={r['path'] for r in universe}
    commits,task=index_parent(repo,b2.PARENT,paths)
    private=out/'PRIVATE_PARENT_HISTORY.json';counts=out/'FILE_HISTORY_COUNTS.json'
    if private.exists() or counts.exists():raise RuntimeError('STOP_PARTIAL_HISTORY_FILES_REVIEW')
    b2.atom_write(private,[{'sha':r.sha,'subject':r.subject,'body':r.body,'paths':list(r.paths)} for _,r in sorted(task.commits.items())])
    b2.atom_write(counts,{p:task.history_change_count.get(p,0) for p in sorted(paths)})
    b2.atom_write(receipt,{'status':'FULL_PARENT_HISTORY_READY','parent_commit':b2.PARENT,'parent_tree':b2.TREE,'repository_shallow':False,'ancestor_count':len(commits),'production_changing_commits':task.n_production_changing_commits(),'universe_files':len(paths),'original_history_source_sha256':frozen_sha,'private_history_sha256':b2.sha(private.read_bytes()),'file_history_counts_sha256':b2.sha(counts.read_bytes()),'adapter':'Original parser and TaskHistory; local Django repo path supplied; git log pinned parent only','cochange_sparse_and_top1':'PENDING_SIP_AND_DENSE_SEEDS','episodic_signal':'PENDING_ORIGINAL_BM25_DEPENDENCIES_AND_QUERY_CONTRACT','model_posts':0,'gold_read':False})
    print('HISTORY_READY',flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--original-src',type=Path,required=True);a=p.parse_args()
    try:run(a.root,a.original_src)
    except Exception as e:
        msg=str(e);print(msg if msg.startswith('STOP_') and len(msg)<100 else 'STOP_HISTORY_REDACTED_FAILURE',flush=True);sys.exit(29)
