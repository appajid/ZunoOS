"""Independent negative controls only. Never produce a signed R5 receipt."""
from core06_r5_index import *
from types import SimpleNamespace
from f18_vm import strict_fsck
import core06_guest,base64
need(arch in arches,'guest')
locate=good('slotr5locate','both')
need(read(locate/'search.json')['index']==ipin,'search binding')
if arch=='amd64':
    first=good('slotr5negative','arm64')
    need(read(first/'verified.json')['index']==ipin,'ordered controls')
shell=core06_guest.CHECK.read_bytes()
ref=(packet/'evidence.sha256').read_text()
need(digest(shell)+'  '+str(core06_guest.CHECK) in ref.splitlines(),'unchanged verifier')
# Put an unmodified verifier inside a disposable VM. Its preflight runs last.
wrapper=out/'control.sh'
def embed(name,data):
    return "base64 -d > "+name+" <<'B64'\n"+base64.encodebytes(data).decode()+"B64\n"
code="""#!/bin/bash
set -euo pipefail
export LC_ALL=C
cd /run/zuno-rc1
test ! -e release-index.cms
"""+embed('original.sh',shell)+embed('r4.cms',old_sig)+embed('r4.json',(r4/'release-index.json').read_bytes())
code+=f"""echo '{old_cms}  r4.cms' | sha256sum -c -
echo '{old_index}  r4.json' | sha256sum -c -
echo '{digest(shell)}  original.sh' | sha256sum -c -
"""+r"""
reject() {
    if bash original.sh "$1" "$2" "$3" "$4" signed "$6" > "$7.log" 2>&1; then exit 1; fi
    cat "$7.log"
    grep -Fq '/mnt/enrolled-public/bootstrap/leaf.pem: OK' "$7.log"
    if grep -Eq 'PRODUCTION_INDEX_VERIFIED|CONTENT_VERIFIED' "$7.log"; then exit 1; fi
}
reject "$@" missing
grep -Fq '/run/zuno-rc1/release-index.cms' missing.log
grep -Fiq 'no such file or directory' missing.log
echo CONTROL_R5_MISSING_REFUSED
mv r4.cms release-index.cms
reject "$@" previous
grep -Fq 'CMS_verify:content verify error' previous.log
echo CONTROL_R5_R4_SIGNATURE_REFUSED
mv release-index.cms r4.cms
verify4() {
    openssl cms -verify -binary -inform DER -x509_strict -purpose any -nointern -no-CApath -no-CAstore \
      -CAfile /mnt/enrolled-public/bootstrap/ca.pem -certfile /mnt/enrolled-public/bootstrap/leaf.pem \
      -in r4.cms -content "$1" -out /dev/null
}
verify4 r4.json
echo CONTROL_R4_VALID
cp r4.json r4-altered.json
printf '\n' >> r4-altered.json
sha256sum r4-altered.json
if verify4 r4-altered.json 2>altered.log; then exit 1; fi
cat altered.log
grep -Fq 'CMS_verify:content verify error' altered.log
echo CONTROL_R4_ALTERED_REFUSED
exec bash original.sh "$@"
"""
write(wrapper,code)
subprocess.run(['bash','-n',wrapper],check=True)
core06_guest.CHECK=wrapper
args=SimpleNamespace(phase='preflight',candidate='1319-r5',evidence=out,enrollment=trust,
    package=r5,expected_index_sha256=ipin,expected_enrollment_sha256=enrollment)
result=core06_guest.run(arch,(base/('a32cleanup-r1-'+arch)).resolve(),args,b'',pins['checksums'])
log=out/(arch+'.serial.log')
txt=log.read_text(errors='replace')
markers=['CONTROL_R5_MISSING_REFUSED','CONTROL_R5_R4_SIGNATURE_REFUSED','CONTROL_R4_VALID',
         digest((r4/'release-index.json').read_bytes()+b'\n')+'  r4-altered.json','CONTROL_R4_ALTERED_REFUSED']
pos=0
for m in markers:
    need(txt.splitlines().count(m)==1,m)
    pos=txt.index(m,pos)+len(m)
for label in ('C2ROOT','C2PAYLOAD'):strict_fsck(txt,label)
names=[r['path'] for r in json.loads(blob)['artifacts'] if r['arch'] in ('all',arch)]
need(len(names)==6 and all(txt.splitlines().count(k+': OK')==1 for k in names+['release-index.json']),'artifact readback')
need('PRODUCTION_INDEX_VERIFIED' not in txt and not re.search('File system check failed|fsck exited|I/O error|Kernel panic|EXT4-fs error|: FAILED',txt),'diagnostics')
need(frozen5()==(frozen,pins) and sha(log)==result['serial_sha256'],'unchanged')
write(out/'verified.json',dict(**result,index=ipin,candidate=cid,prior_cms=old_cms,prior_index=old_index,
    controls=markers,artifacts=names,wrapper=sha(wrapper),r5_signature_verified=False,physical_arm64='pending',release=False))
print('Controls passed. R5 signature and R5 altered-index check remain pending.')
