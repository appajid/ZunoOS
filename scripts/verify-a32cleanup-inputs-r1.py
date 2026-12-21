from pathlib import Path
import hashlib,json
E=Path('evidence/a3.2-cleanup-r1');rows={}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
for a in ['arm64','amd64']:
 d=Path('build/a32cleanup-r1-'+a);old=Path('build/a32space-r1-'+a);members={}
 for p in sorted((d/'package').iterdir()):
  assert p.is_file() and not p.is_symlink();assert sha(p)==sha(old/'package'/p.name);members[p.name]=sha(p)
 for n in ['zuno-install','zuno-provision']:assert sha(d/n)==sha(old/n)==sha(d/'package'/n)
 frozen=Path('evidence/a3.2-space-r1/frozen-sdk-'+a)
 for n in ['installer/src/main.rs','installer/Cargo.toml','installer/Cargo.lock','provisioning/main.cpp']:assert sha(Path(n))==sha(frozen/n)
 rows[a]={'result':'verified exact inherited package and product source','members':members,'new_native_or_package_negative_runs':False}
(E/'package-identity.json').write_text(json.dumps(rows,indent=2)+'\n');print('CLEANUP_INPUTS_EXACT')
