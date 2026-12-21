from f18_trial import *
from f18_vm import assemble
import base64
inv,assets=inputs()
need(arch in arches,'arch')
src=root/completed('picker',arch).name/arch/'first-update.qcow2'
need(src.resolve()==src and not src.stat().st_mode&0o222,'staged B')
probed=read(completed('probe','both')/'verified.json')
need(probed['roots'][arch]==inv[arch]['root_sha256'],'root binding')
drop=scripts.parent/'config/updates/zuno-update-health.service.d/20-rauc-ready.conf'
patch=drop.read_text()
write(out/drop.name,patch)
def cred(unit,text):
    return 'systemd.set_credential_binary=systemd.unit-dropin.'+unit+'.service:'+base64.b64encode(text.encode()).decode()
folder=scratch/task
folder.mkdir()
targets=[]
info={}
late=task.startswith('late-')
if late:
    from f18_late import delayed
    src=delayed(src,folder)
before=stamp(src)
body="""set -eu -o pipefail
mount -t proc proc /proc
mount -t sysfs sysfs /sys
mountpoint -q /dev || mount -t devtmpfs dev /dev
mkdir /run/test
"""
for letter,mode in zip('bcdefg',['late','protected'] if late else ['stock','ready','slow','fixed','fault','hung']):
    disk=folder/(mode+'.qcow2')
    subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','qcow2','-b',src,disk],check=True)
    targets.append((disk,'qcow2','lab-'+mode))
    delay=17 if late else 30 if mode=='hung' else 12 if mode in ('slow','fixed') else 0
    warm=mode not in ('stock','slow','late')
    instrument='[Service]\nStandardOutput=journal+console\nExecStartPre=/usr/bin/echo Z19_ACTIVATING\n'
    if delay:instrument+=f'ExecStartPre=/usr/bin/sleep {delay}\n'
    instrument+='ExecStartPost=/usr/bin/echo Z19_OWNED\nExecStopPost=/usr/bin/echo Z19_STOPPED\n'
    arg=cred('rauc',instrument)
    if warm:arg+=' '+cred('zuno-update-health',patch)
    if mode=='fault':arg+=' systemd.mask=zuno-session.service'
    need(len(arg)<1450,'cmdline')
    info[mode]=dict(delay=delay,fix=warm,extra=arg)
    body+=f"""
test "$(cat /sys/block/vd{letter}/serial)" = lab-{mode}
p=$(blkid -t LABEL=ZUNOBOOT -o device /dev/vd{letter}*)
test -b "$p"
mount "$p" /run/test
cd /run/test/grub
grub-editenv grubenv list >/run/start
grep -Fx 'ORDER=B A' /run/start
grep -Fx B_TRY=0 /run/start
test "$(grep -c '^linux ' grub.cfg)" = 1
test "$(grep -c 'set rootpart=5$' grub.cfg)" = 1
! grep -Eq 'debug_shell|set_credential|test_lab' grub.cfg || exit 11
sed -i 's@set rootpart=5$@set rootpart=5\\n  set test_lab="{arg}"@;s@ ro rootfstype=@ $test_lab ro rootfstype=@' grub.cfg
grep -Fq 'set test_lab=' grub.cfg
grep -Fq '$test_lab ro rootfstype=' grub.cfg
grub-editenv grubenv list | cmp - /run/start
cd /
sync
umount /run/test
echo READY_{mode}
"""
t=assemble(body,targets,out/'prepare.log')
need(stamp(src)==before,'parent')
for disk,_,_ in targets:
    need('READY_'+disk.stem in t,disk.stem)
    disk.chmod(0o400)
    info[disk.stem]['stamp']=stamp(disk)
write(out/'fixtures.json',dict(index=ipin,parent=str(src),stamp=before,modes=info,dropin=sha(drop)))
print('READY',arch)
