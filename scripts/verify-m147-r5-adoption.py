from pathlib import Path
import hashlib,json
E=Path('evidence/m14.7-r5');assert json.loads((E/'pending-signature-followup.json').read_text())['result']=='verified';assert (E/'all-audits.exit').read_text().strip()=='0';rows={}
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
old=Path('build/m147-r3-arm64');new=Path('build/m147-r5-arm64')
for n in ['installed.img','root-v1.squashfs','observer-initrd.img','initrd.img','zuno-update','desktop-shell.so','payload-image-hashes.json']:
 h=sha(old/n);assert sha(new/n)==h;rows[n]={'sha256':h,'bytes':(new/n).stat().st_size,'source':str((old/n).resolve())};print('M147_ADOPTION_MATCH',n,flush=True)
for p in (new/'tools').iterdir():
 h=sha(p);assert h==sha(old/'tools'/p.name);rows['tools/'+p.name]={'sha256':h,'bytes':p.stat().st_size}
(E/'arm64-adopted-payload-provenance.json').write_text(json.dumps({'result':'verified','scope':'Unchanged completed R3 ARM payload copied through R4; all R5 cases freshly requalified. No prior failed runtime substitutes for accepted workflows.','files':rows},indent=2)+'\n');print('M147_ARM_ADOPTION_BYTES_VERIFIED',len(rows))
