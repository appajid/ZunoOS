from pathlib import Path
import subprocess,hashlib,json,uuid,struct,stat
E=Path('evidence/a3.1-r1');rows={}
def digest_range(p,offset,size):
 h=hashlib.sha256()
 with p.open('rb') as f:
  f.seek(offset)
  while size:b=f.read(min(size,1048576));assert b;h.update(b);size-=len(b)
 return h.hexdigest()
for a in ['arm64','amd64']:
 src=Path('build/a24-r3-'+a+'/normal.img').resolve();backup=src.with_name('installed.luks-header');assert stat.S_IMODE(src.stat().st_mode)==0o444 and stat.S_IMODE(backup.stat().st_mode)==0o600
 d=Path('build/a31-r1-'+a);d.mkdir()
 with src.open('rb') as f:f.seek(512);h=f.read(512);f.seek(1024);table=f.read(16384)
 assert h[:8]==b'EFI PART';parts=[table[i:i+128] for i in range(0,16384,128) if table[i:i+16]!=bytes(16)];assert len(parts)==6
 start,end=struct.unpack_from('<QQ',parts[5],32);offset=start*512;size=(end-start+1)*512;header_bytes=backup.stat().st_size;assert 0<header_bytes<size
 old=json.loads(Path('evidence/a2.4-r3',a+'-normal-state.json').read_text())
 row={'arch':a,'source':str(src),'source_bytes':src.stat().st_size,'disk_guid':str(uuid.UUID(bytes_le=h[56:72])),'state_offset':offset,'state_bytes':size,'backup':str(backup),'backup_bytes':header_bytes,'backup_sha256':digest_range(backup,0,header_bytes),'LUKS_uuid':old['LUKS_uuid'],'machine_id':old['machine_id'],'payload_offset':offset+header_bytes,'payload_bytes':size-header_bytes,'source_payload_sha256':digest_range(src,offset+header_bytes,size-header_bytes),'source_header_sha256':digest_range(src,offset,header_bytes),'trusted_record_scope':'local engineering binding; not a signed production recovery authority'}
 for name in ['wrong-keys.img','damaged.img']:
  dst=d/name;subprocess.run(['cp','-c',str(src),str(dst)],check=True);assert dst.stat().st_ino!=src.stat().st_ino;dst.chmod(0o600)
 (E/(a+'-recovery-manifest.json')).write_text(json.dumps(row,indent=2)+'\n');rows[a]=row;print('A31_INPUTS_PINNED',a,flush=True)
(E/'input-identities.json').write_text(json.dumps(rows,indent=2)+'\n')
