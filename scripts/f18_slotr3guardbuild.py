from core06_guard import *
child=overlay(source,folder/'guard.qcow2')
def expand(text):
    return text.replace('@A_SHA@',ref['A']).replace('@B_SHA@',ref['B']).replace('@B_SIZE@',str(ref['size']))
body=expand(policy.read_text()).encode()
write(out/'verify-squashfs-root',body.decode())
cmd=expand((scripts/'core06-guard-build.sh').read_text()).replace('@INIT@',ref['initrd']).replace('@GUARD@',base64.encodebytes(body).decode()).replace('@SCRIPT_SHA@',digest(body))
log=out/'assembly.log'
t=assemble(cmd,[(child,'qcow2','r3-guard-child')],log)
trace(log,['ROOT_INPUTS_OK','ir/scripts/zuno-root-verify: OK','GUARD_READY'])
need('FAILED_LINE_' not in t and 'SQUASHFS error' not in t,'assembly health')
child.chmod(0o400)
lineage(child,source)
sizes=[int(x) for x in re.findall(r'GUARD_SIZE (\d+)',t)]
need(len(sizes)==2,'disk footprint')
done(disk=stable(child),guard=digest(body),assembly=sha(log),sizes=sizes,recipe=sha(scripts/'core06-guard-build.sh'))
print('PASS',arch,'disposable guarded boot pair prepared',sizes)
