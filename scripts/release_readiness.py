"""Offline evidence admission checker. Does not sign or publish OS images."""
from pathlib import Path
import argparse, hashlib, json
TRACKS={'qemu-alpha':{'arm64','amd64'},'x86-beta':{'amd64'},'dual-beta':{'arm64','amd64'}}
CORE={'baseline','accounts-session','trust-updates','install-recovery','desktop-accessibility','resources-reliability','compatibility-scope','supply-chain','operator-guidance'}
def required(track):
 return CORE | ({'physical-amd64','alpha-feedback'} if track=='x86-beta' else {'physical-amd64','physical-arm64','alpha-feedback'} if track=='dual-beta' else set())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def verify_beta_app_runs(proof, architectures, base):
    """Require candidate evidence for each advertised architecture and app family."""
    runs = proof.get('app_runs')
    if not isinstance(runs, list):
        raise ValueError('Beta requires Windows and Android app run evidence')
    required_pairs = {(arch, family) for arch in architectures for family in ('windows', 'android')}
    covered = set()
    for run in runs:
        if not isinstance(run, dict):
            raise ValueError('invalid app run')
        pair = (run['architecture'], run['family'])
        if not all(isinstance(run.get(k), str) and run[k].strip() for k in ('app', 'version', 'abi')):
            raise ValueError('app identity or ABI missing')
        if not isinstance(run.get('checks'), dict) or not all(run['checks'].get(step) is True for step in
                   ('install', 'launch', 'persist', 'reopen', 'remove')):
            raise ValueError('app workflow evidence incomplete')
        ref = run['evidence']
        rel = Path(ref['path'])
        path = (base / rel).resolve()
        if rel.is_absolute() or '..' in rel.parts or not path.is_relative_to(base.resolve()):
            raise ValueError('app evidence path escapes evidence root')
        if not path.is_file() or path.stat().st_size == 0 or sha(path) != ref['sha256']:
            raise ValueError('app run evidence missing or changed')
        covered.add(pair)
    if not required_pairs <= covered:
        raise ValueError('Windows or Android app evidence missing for a Beta architecture')

def evaluate(data, base, track, candidate):
 """Fail closed: every required gate needs candidate-bound, hash-pinned proof."""
 if track not in TRACKS:raise ValueError('unknown release track')
 if not isinstance(data,dict):raise ValueError('checklist must be an object')
 if data.get('schema')!=1 or data.get('candidate_id')!=candidate or data.get('track')!=track:raise ValueError('schema or candidate mismatch')
 arch=data.get('architectures')
 if not isinstance(arch,list) or any(not isinstance(a,str) for a in arch) or len(arch)!=len(set(arch)) or set(arch)!=TRACKS[track]:raise ValueError('unsupported architecture set')
 rows=data.get('gates');allids=CORE|{'physical-amd64','physical-arm64','alpha-feedback'}
 if not isinstance(rows,list) or any(not isinstance(g,dict) for g in rows):raise ValueError('missing or invalid gate list')
 ids=[g.get('id') for g in rows]
 if any(not isinstance(i,str) for i in ids) or len(ids)!=len(set(ids)) or set(ids)!=allids:raise ValueError('missing, duplicate or unknown gate')
 blockers=[]
 for g in rows:
  if g.get('status') not in {'passed','bounded','pending','failed'}:raise ValueError('invalid gate status')
  if g['id'] not in required(track):continue
  if g['status']!='passed':blockers.append({'gate':g['id'],'reason':g['status']});continue
  try:
   ref=g['proof'];rel=Path(ref['path'])
   if rel.is_absolute() or '..' in rel.parts:raise ValueError('proof path escapes evidence root')
   p=(base/rel).resolve()
   if not p.is_relative_to(base.resolve()):raise ValueError('proof symlink escapes evidence root')
   if not isinstance(ref['sha256'],str):raise ValueError('invalid proof hash')
   if sha(p)!=ref['sha256']:raise ValueError('proof hash mismatch')
   proof=json.loads(p.read_text())
   if not isinstance(proof,dict):raise ValueError('invalid proof object')
   if proof.get('candidate_id')!=candidate or proof.get('gate')!=g['id'] or proof.get('result')!='verified':raise ValueError('proof candidate/gate/result mismatch')
   coverage=proof.get('architectures')
   if not isinstance(coverage,list) or any(not isinstance(a,str) for a in coverage) or not set(arch)<=set(coverage):raise ValueError('proof architecture coverage missing')
   if proof.get('synthetic') is not False:raise ValueError('synthetic/unspecified proof is not release evidence')
   if track in ('x86-beta','dual-beta') and g['id']=='compatibility-scope':
    verify_beta_app_runs(proof, arch, base)
  except (KeyError,TypeError,OSError,ValueError) as exc:
   blockers.append({'gate':g['id'],'reason':str(exc)})
 return {'candidate_id':candidate,'track':track,'admission':'eligible-for-review' if not blockers else 'blocked','blockers':blockers,'production_approval':False,'note':'Evidence consistency only; independent review and hardware qualification remain necessary.'}
def main():
 p=argparse.ArgumentParser();p.add_argument('checklist',type=Path);p.add_argument('--track',required=True,choices=TRACKS);p.add_argument('--candidate',required=True);a=p.parse_args()
 try:r=evaluate(json.loads(a.checklist.read_text()),a.checklist.parent,a.track,a.candidate)
 except (OSError,ValueError,TypeError) as e:r={'admission':'blocked','validation_error':str(e),'production_approval':False}
 print(json.dumps(r,indent=2));return 0 if r['admission']=='eligible-for-review' else 2
if __name__=='__main__':raise SystemExit(main())
