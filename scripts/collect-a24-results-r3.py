from pathlib import Path
import json,hashlib
E=Path('evidence/a2.4-r3');cases={}
for a in ['arm64','amd64']:
 for suffix in ['installation','normal-runtime','cold-runtime']:
  p=E/(a+'-'+suffix+'.json');v=json.loads(p.read_text());assert v['result']=='verified';cases[a+'-'+suffix]={'evidence':str(p),'evidence_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'result':'verified'}
(E/'runtime-matrix.json').write_text(json.dumps({'result':'verified','cases':cases,'scope':'two real-TTY installations plus four ordinary/cold desktop workflows; failure-recovery payload unchanged from A2.3, not newly requalified here'},indent=2)+'\n')
tools=json.loads(Path('evidence/a2.4-r2/tool-audit.json').read_text());roots=json.loads(Path('evidence/a2.4-r2/product-root-audit.json').read_text())
(E/'footprint.json').write_text(json.dumps({'result':'verified artifact sizes; no new runtime benchmark','architectures':{a:{'compressed_desktop_root_bytes':roots[a]['root_bytes'],'desktop_root_growth_bytes':0,'offline_tools':{n:{'bytes':tools['tools'][a+'-'+n]['bytes'],'sha256':tools['tools'][a+'-'+n]['sha256']} for n in ['zuno-provision','zuno-install']}} for a in ['arm64','amd64']},'new_desktop_packages':0,'new_background_services':0},indent=2)+'\n')
print('A24_RUNTIME_AND_FOOTPRINT_COLLECTED')
