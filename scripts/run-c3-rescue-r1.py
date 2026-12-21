from pathlib import Path
import subprocess,tempfile,time,json,sys,hashlib,re
from test_graphics import QMP
arch,revision=sys.argv[1:];assert arch in ['arm64','amd64'];assert revision.startswith('r') and revision[1:].isdigit();arm=arch=='arm64';E=Path('evidence/c3-r1');media_root=Path(__import__('os').environ.get('C3_MEDIA_ROOT','build'));D=(media_root/('c2-r1-'+arch)/('media-'+revision)).resolve();log=E/(arch+'-independent-rescue.serial.log');attempt=1
while log.exists():log=E/(arch+'-independent-'+revision+'-retry'+str(attempt)+'.serial.log');attempt+=1
keys=json.loads(Path('config/c2-credentials.local.json').read_text())[arch]
for private_disk in ['work.img','unsupported.img','export-installed.img','export-recovered.img']:
 (D/private_disk).chmod(0o600);assert (D/private_disk).stat().st_mode&0o077==0
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
with tempfile.TemporaryDirectory(prefix='c2-native-',dir='/private/tmp') as td:
 t=Path(td);cmd=['qemu-system-aarch64' if arm else 'qemu-system-x86_64','-machine','virt' if arm else 'q35','-accel','hvf' if arm else 'tcg','-cpu','host' if arm else 'max','-m','1024','-smp','2','-nographic','-monitor','none','-nic','none','-object','rng-random,id=rng,filename=/dev/urandom','-device','virtio-rng-pci,rng=rng']
 for name,ro in [('rescue.img',True),('work.img',False),('unsupported.img',False),('export-installed.img',False),('export-recovered.img',False)]:cmd+=['-drive',f'file={D/name},format=raw,if=virtio,cache=writeback'+(',readonly=on' if ro else ',discard=unmap,detect-zeroes=unmap')]
 if arm:
  v=t/'vars.fd';subprocess.run(['cp','-c','/opt/homebrew/share/qemu/edk2-arm-vars.fd',str(v)],check=True);cmd+=['-drive','if=pflash,unit=0,format=raw,readonly=on,file=/opt/homebrew/share/qemu/edk2-aarch64-code.fd','-drive',f'if=pflash,unit=1,format=raw,file={v}']
 assert not any(x in cmd for x in ['-kernel','-initrd','-fsdev','-virtfs','-qmp']);p=None
 def text():return log.read_text(errors='replace')
 def wait(marker,seconds=7200):
  end=time.monotonic()+seconds
  while marker not in text():
   s=text();assert p.poll() is None and time.monotonic()<end and not re.search(r'C2_MATRIX_EXIT=[1-9]',s),marker;time.sleep(.15)
 def send(s):p.stdin.write((s+'\n').encode());p.stdin.flush()
 started=time.monotonic()
 try:
  with log.open('xb') as out:
   p=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=out,stderr=out);wait('ZUNO_RESCUE# ',1200);ready_seconds=round(time.monotonic()-started,3)
   send('stty -echo');time.sleep(.5);send("cat > /run/c2-operator-checks.sh <<'C2_PAYLOAD_EOF'")
   for line in Path('tests/c3-r1/operator-checks.sh').read_text().splitlines():send(line);time.sleep(.035)
   send('C2_PAYLOAD_EOF');time.sleep(.5);send('stty echo; sh /run/c2-operator-checks.sh');wait('C2_FRESH_INSTALL_BEGIN')
   for prompt,key in [('Disk unlock: ','disk'),('Confirm disk unlock: ','disk'),('Recovery: ','recovery'),('Confirm recovery: ','recovery'),('Desktop password: ','login'),('Confirm desktop password: ','login'),('C2 seed disk unlock: ','disk'),('C2 recovery unlock: ','recovery')]:
    wait(prompt);send(keys[key]);time.sleep(.2)
   wait('C2_INDEPENDENT_MATRIX_PASS');p.wait(timeout=180);assert p.returncode==0
  s=text();assert all(v not in s for v in keys.values()) and 'reboot: Power down' in s
  for marker in ['C3_RESCUE_SCHEMA1_BACKUP_VERIFIED','C3_MISSING_BOOT_STATE_RESTORED_IN_RESCUE','C3_INVALID_BOOT_STATE_RESTORED_IN_RESCUE']:assert marker in s,marker
  assert s.count('C2_FILESYSTEM_REFUSAL_PASS')==2 and s.count('C2_RECOVERY_REFUSAL_PASS')==7 and 'C2_EXISTING_REFUSAL_PASS' in s
  assert all(x in s for x in ['C2_RESCUE_FILESYSTEM_REFUSAL_PASS','C2_RESCUE_SPACE_REFUSAL_PASS','C2_TARGET_REFUSAL_PASS /dev/vdd','C2_TARGET_REFUSAL_PASS /work/symlink.img'])
  assert 'non_header_bytes_unchanged=1 source_unchanged=1' in s and 'C2_ACCOUNT_FILE_STATE_PRESERVED' in s and 'C2_REFUSALS_SOURCE_UNCHANGED' in s
  assert not re.search(r'C2_MATRIX_EXIT=[1-9]',s)
  binding=s.split('ZUNO_RESCUE BINDING_CREATED sha256=')[1].split('C2_BINDING_END')[0];lines=binding.splitlines()[1:];metadata=dict(line.strip().split('=',1) for line in lines if '=' in line and not '[' in line)
  (E/(arch+'-independent-rescue-runtime.json')).write_text(json.dumps({'result':'verified independent C2 rescue boot-state restore workflow','arch':arch,'revision':revision,'command':cmd,'no_host_share_no_compiler_no_external_kernel_initrd':True,'rescue_sha256':sha(D/'rescue.img'),'ready_wall_seconds_observation':ready_seconds,'not_physical_boot_benchmark':True,'source_test_script_sha256':sha(Path('tests/c3-r1/operator-checks.sh')),'controller_sha256':sha(Path(__file__)),'serial_sha256':sha(log),'credentials_not_logged':True,'filesystem_refusals_front_and_backend':2,'recovery_refusals_before_output':7,'unsupported_recovery_filesystem_refused':True,'insufficient_recovery_space_refused':True,'symlink_and_block_destinations_refused':True,'existing_output_refused':True,'matching_backup_restore_new_copy':'passed','missing_and_malformed_grubenv_restored_inside_independent_rescue':'passed','all_non_header_bytes_preserved':'passed','damaged_source_unchanged':'passed','native_recovery_key_unlock_and_fsck':'passed','account_identity_shadow_file_hashes_unchanged':'passed','binding':metadata,'regular_file_install_contract':True,'virtual_export_disks_are_test_transport_not_physical_installation':True,'clean_shutdown':True,'physical_ARM64':'pending'},indent=2)+'\n');print('C3_INDEPENDENT_RESCUE_PASS',arch,revision,flush=True)
 finally:
  if p and p.poll() is None:
   try:send('sync; umount /work; poweroff -f');p.wait(timeout=45)
   except Exception:pass
   if p.poll() is None:p.terminate();p.wait(timeout=15)
