#!/usr/bin/env python3
"""Verify all twelve guest outcomes, independent audits and retained artifacts."""
import json,hashlib,statistics
from pathlib import Path
repo=Path(__file__).resolve().parents[1];ev=repo/'evidence/m9'
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
cases=['baseline','bad-signature','wrong-arch','valid','failed-boot','interrupted'];accepted=[];artifacts={}
for arch in ['amd64','arm64']:
 for case in cases:
  label=f'{arch}-{case}';r=json.loads((ev/f'{label}.json').read_text());audit=json.loads((ev/f'{label}-audit.json').read_text())
  assert r['arch']==audit['arch']==arch and r['case']==audit['case']==case
  assert r['result']=='guest_passed_pending_independent_disk_audit' and audit['result']=='verified' and audit['data_preserved']
  assert r['power_cut_injected']==(case=='interrupted')
  for name,expected in r['serial_sha256'].items():assert sha(ev/name)==expected,name
  accepted.append({'arch':arch,'case':case,'result':'verified','guest_result':label+'.json','independent_audit':label+'-audit.json'})
 out=repo/f'build/m9-{arch}';expected=(out/'base-image.sha256').read_text().split()[0];assert sha(out/'zunoos-m9-ab.img')==expected,'factory disk mutated'
 meta=json.loads((out/'system-image-hashes.json').read_text());images={}
 for name in ['zunoos-m9-ab.img','zuno-update','bundles/v2.raucb','bundles/badboot.raucb','bundles/bad-signature.raucb','bundles/wrong-arch.raucb']:
  p=out/name;images[name]={'sha256':sha(p),'bytes':p.stat().st_size}
 artifacts[arch]={'files':images,'system_images':meta}
idle=json.loads((ev/'idle-measurements.json').read_text())
for a,s in idle.items():
 assert len(s['samples'])==3 and s['updater_not_resident'];s['median_used_mib']=statistics.median(x['used_mib'] for x in s['samples'])
index={'status':'M9 accepted for disposable QEMU prototype only','date':'2026-11-14','physical_arm64':'pending; no device available','physical_usb':'unchanged by M9','accepted_cases':accepted,'measurements':idle,'artifacts':artifacts,'provenance_note':'Per-case runner fingerprints were sampled at run end during harness iteration; guest artifacts, commands, raw serial hashes and independent disk audits define the verified scope. Rejected pilot, fixture and host-space runs are not accepted evidence.'}
(ev/'verified-results.json').write_text(json.dumps(index,indent=2)+'\n')
print('M9_VERIFIED_RESULTS_PASS cases=12 architectures=2 physical_arm64=pending')
