"""Authenticate saved public pin documents and demand specific negative evidence."""
from f18_common import *
def validate():
    inv=inventory()
    old=base/'first-picker-1312-r1'
    role=trust/'rescue'
    enrollment_lines=(trust/'enrollment.txt').read_text().splitlines()
    for name in ['ca.pem','leaf.pem','crl.pem']:
        need(f'{sha(role/name)}  rescue/{name}' in enrollment_lines,'public rescue enrollment')
    subprocess.run([openssl,'verify','-check_ss_sig','-x509_strict','-crl_check','-trusted',role/'ca.pem',
                    '-CRLfile',role/'crl.pem',role/'leaf.pem'],check=True)
    test={}
    for cpu in arches:
        r=inv['architectures'][cpu]['rescue']
        cms=old/'public-signatures'/(cpu+'-rescue.cms')
        doc=old/cpu/'rescue-template-pin.txt'
        boot=read(completed('boot',cpu)/'verified.json')
        need(sha(cms)==r['cms_sha256'] and sha(doc)==r['signed_pin_sha256']==boot['template_pin'] and
             doc.read_bytes()==('ZUNO_RESCUE_PIN_V1\n'+cpu+' '+boot['template']+'\n').encode(),'guest binding')
        args=[openssl,'cms','-verify','-binary','-inform','DER','-in',cms,'-nointern','-no-CAstore','-no-CApath',
              '-certfile',role/'leaf.pem','-CAfile',role/'ca.pem','-purpose','any','-content']
        need(subprocess.run(args+[doc],capture_output=True,check=True).stdout==doc.read_bytes(),'public CMS')
        other=arches[1-arches.index(cpu)]
        bad=subprocess.run(args+[old/other/'rescue-template-pin.txt'],capture_output=True)
        need(bad.returncode!=0 and b'content verify error' in bad.stderr,'different architecture must fail verification')
        write(out/(cpu+'-cross-refusal.log'),bad.stderr.decode(errors='replace'))
        test[cpu]=dict(pin=r['signed_pin_sha256'],cms=sha(cms),other_architecture_refused=True)
    write(out/'public-pin-tests.json',test)
    print('Both rescue signatures verified and rejected opposite-architecture content')
    with tempfile.TemporaryDirectory(dir=scratch) as tmp:
        for cpu in arches:
            for label,src in [('good-1',completed('boot',cpu)/'rescue.log'),('damaged-1',completed('check',cpu)/'damaged.log')]:
                d=Path(tmp)/cpu/'variants-1'/label
                d.mkdir(parents=True)
                shutil.copyfile(src,d/'boot.log')
        result=subprocess.check_output([sys.executable,'-B',scripts/'f17_replay_transcripts.py','1','1',tmp],text=True,cwd=scripts.parent)
        need(all(cpu+' 14 transcript checks passed' in result for cpu in arches),'transcript test count')
        write(out/'transcript-tests.txt',result)
        print(result)
