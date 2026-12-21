"""Rebuild B on an isolated child with a test-only delay in the compositor launcher."""
from f18_trial import *
from f18_vm import assemble
def delayed(src,folder):
    before=read(completed('picker',arch)/'verified.json')
    parent=stamp(src)
    disk=folder/'late-desktop.qcow2'
    subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','qcow2','-b',src,disk],check=True)
    cmd=(scripts/'f19-preview.sh').read_text()
    cmd=cmd.replace('@AROOT@',before['initial_A']['partition_sha256']).replace('@BROOT@',before['confirmed_B']['partition_sha256'])
    cmd=cmd[:cmd.index("echo '@SCRIPT@'")]+cmd[cmd.index('mount -t squashfs'):]
    cmd=cmd[:cmd.index('sh ./install-confirmation.sh')]+r"""
launcher=usr/lib/zunoos/z19-delay
ini=etc/xdg/weston/weston.ini
test -x lower/usr/lib/zunoos/zuno-shell
test ! -e "lower/$launcher"
grep -Fx 'client=/usr/lib/zunoos/zuno-shell' "lower/$ini"
cat >delayed <<'DELAY'
#!/bin/sh
echo Z19_SESSION_WAIT
/usr/bin/sleep 32
exec /usr/lib/zunoos/zuno-shell "$@"
DELAY
install -m755 delayed "merged/$launcher"
sed "s|^client=/usr/lib/zunoos/zuno-shell$|client=/$launcher|" "lower/$ini" > delayed.ini
cat delayed.ini > "merged/$ini"
grep -Fx "client=/$launcher" "merged/$ini"
test "$(find upper -type f -printf '%P\n' | sort)" = "$(printf '%s\n' "$ini" "$launcher")"
test -z "$(find upper ! -type f ! -type d -print -quit)"
"""+cmd[cmd.index('mksquashfs merged'):]
    cmd=cmd.replace('cmp "view/etc/systemd/system/$drop" "$drop"','cmp "view/$launcher" delayed && cmp "view/$ini" delayed.ini')
    write(out/'delay.sh',cmd)
    t=assemble(cmd,[(disk,'qcow2','z19-preview')],out/'assembly.log')
    need('PREVIEW_DISK_VERIFIED' in t and stamp(src)==parent,'late preview')
    disk.chmod(0o400)
    write(out/'delay.json',dict(parent=str(src),stamp=parent,seconds=32,root=re.search('([0-9a-f]{64})  preview.sq',t).group(1)))
    return disk
if __name__=='__main__':
    import f18_fixture
