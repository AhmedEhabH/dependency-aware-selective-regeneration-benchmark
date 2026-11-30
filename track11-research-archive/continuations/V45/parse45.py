"""Offline policy parser. Uses the frozen V41 parser and exact Git patch builder."""
import argparse,json,pathlib,tempfile
import generate as g
P=pathlib.Path

def parse(repo,reply,scope):
    a={'status':None,'needs':[],'denied':[],'edited':[],'stray':0,'patch_sha256':None}
    try:
        blocks,needs,stray=g.parse_response(reply);a.update(needs=needs,stray=stray)
        a['denied']=[b['path'] for b in blocks if b['path'] not in scope]
        if a['denied']:a['status']='SCOPE_DENIAL';return a,None
        if not blocks:a['status']='NO_EDITS';return a,None
        tracked=g.head_files(repo)
        if any(tracked.get(p) not in ('100644','100755') for p in scope):raise RuntimeError('STOP_INVALID_PARENT_SCOPE')
        changes,denied,_=g.apply_blocks(blocks,set(scope),tracked,repo,False)
        if denied:raise RuntimeError('STOP_UNEXPECTED_DENIAL')
        if not changes:a['status']='EMPTY_PATCH';return a,None
        with tempfile.TemporaryDirectory() as tmp: patch,tree=g.build_patch(repo,changes,tracked,tmp)
        if not patch:raise RuntimeError('STOP_EMPTY_GIT_DIFF')
        a.update(status='PATCH_READY',edited=sorted(changes),patch_sha256=g.sha256(patch),result_tree=tree);return a,patch
    except g.Stop as e:
        if e.status not in ('BAD_PATH','INVALID_FORMAT','EDIT_APPLY_FAILED'):raise
        a['status']='INVALID_FORMAT' if e.status=='BAD_PATH' else e.status;return a,None

def main():
    p=argparse.ArgumentParser();p.add_argument('--repo',required=True);p.add_argument('--reply',type=P,required=True);p.add_argument('--scope',type=P,required=True);p.add_argument('--out',type=P,required=True);p.add_argument('--parent',required=True);p.add_argument('--tree',required=True);a=p.parse_args()
    if g.git(a.repo,['rev-parse','HEAD']).stdout.decode().strip()!=a.parent or g.git(a.repo,['rev-parse','HEAD^{tree}']).stdout.decode().strip()!=a.tree:raise RuntimeError('STOP_PARENT_DRIFT')
    scope=json.loads(a.scope.read_bytes());assert isinstance(scope,list) and scope and len(scope)==len(set(scope))
    result,patch=parse(a.repo,a.reply.read_bytes().decode('utf8'),scope)
    if patch is not None:(a.out/'patch.diff').write_bytes(patch)
    (a.out/'attempt.json').write_text(json.dumps(result,sort_keys=True),encoding='utf8');print('PARSE_STATUS='+result['status'])
if __name__=='__main__':main()
