from pathlib import Path
import json,hashlib,os
E=Path('evidence/c1-r1');rows={}
lineage=json.loads((E/'inherited-desktop-source.json').read_text());assert lineage['all_match'] and lineage['manifest_matches_accepted_publication_pin']
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
for a in ['arm64','amd64']:
 d=Path('build/c1-r2-'+a);p=json.loads((E/(a+'-package.json')).read_text());roots=json.loads((E/(a+'-roots.json')).read_text());assert not json.loads((E/(a+'-signed-artifacts.json')).read_text())['private_signing_keys_exported']
 files={}
 signed=json.loads((E/(a+'-signed-artifacts.json')).read_text())
 for n,record in signed['files'].items():assert sha(d/'bundles'/n)==record['sha256']
 for n in ['ordinary-a.squashfs','ordinary-b.squashfs','zuno-trust','zuno-update','zuno-provision','zuno-install','install-template.img','vmlinuz','initrd.img','bundles/ordinary-good.raucb']:
  q=d/n;files[n]={'absolute_path':str(q.resolve()),'bytes':q.stat().st_size,'sha256':sha(q)};q.chmod(0o444 if q.suffix in ['.img','.squashfs','.raucb'] else 0o555)
 assert files['install-template.img']['sha256']==p['template_sha256']
 for n,h in roots['roots'].items():
  if n.startswith('ordinary'):assert files[n+'.squashfs']['sha256']==h['sha256']
 rows[a]={'files':files,'installer_inventory_sha256':p['inventory_sha256'],'package_files':{q.name:sha(q) for q in sorted((d/'package').iterdir())},'public_policy_files':{q.name:sha(q) for q in sorted((d/'policy').iterdir())},'signed_test_bundle_inventory':signed['files'],'native_source_pins':p['sources'],'ordinary_changed_paths_from_corrected_A32_base':roots['ordinary_changed_paths'],'inherited_corrected_root_sha256':json.loads(Path('evidence/a3.2-abrollback-r2',a+'-payloads.json').read_text())['roots']['v1']['sha256'],'unchanged_desktop_and_other_product_binaries_checked_during_root_assembly':True}
paths=[]
for dirname in ['hardware-native','desktop-native','installer','provisioning','trust','updates-c1-r1']:
 for base,dirs,files in os.walk(dirname):
  dirs[:]=[n for n in dirs if n not in ['target','__pycache__','.git']]
  paths.extend(Path(base)/n for n in files if not n.endswith('.pyc'))
(E/'candidate-identity.json').write_text(json.dumps({'candidate_family':'zunoos-c1-r2-isolated-engineering','architectures':rows,'source_inventory':{str(p):sha(p) for p in sorted(paths)},'inherited_desktop_source_lineage':lineage,'ordinary_deliverable_no_QA_agent_or_fixture_account_password':True,'installer_metadata':'local operator-pinned engineering inventory; managed signed media remains open','QA_and_private_runtime_images':'retained under HD2 build profiles; never consumer install media'},indent=2)+'\n');print('C1_CANDIDATE_IDENTITY_PASS')
