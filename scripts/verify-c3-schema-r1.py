from pathlib import Path
import hashlib, json

E = Path('evidence/c3-r1/schema-r1')
cfg = Path('config/updates/grub.cfg').read_text()
assert 'set STATE_SCHEMA=1' in cfg
assert 'load_env -f ($bootstate)/grub/grubenv ORDER A_OK A_TRY B_OK B_TRY STATE_SCHEMA' in cfg
assert 'if [ "$STATE_SCHEMA" != "1" ]; then' in cfg and 'UNSUPPORTED_STATE_SCHEMA' in cfg and 'halt' in cfg
generators = list(Path('scripts').glob('build-m*-disk.sh')) + list(Path('scripts').glob('build-m*-template.sh'))
assert generators and all('STATE_SCHEMA=1' in p.read_text() for p in generators)
rows=[]
for arch in ('amd64','arm64'):
    for case in ('schema1','legacy','unknown'):
        record=json.loads((E/f'{arch}-{case}.json').read_text())
        log=E/f'{arch}-{case}.serial.log'
        actual=hashlib.sha256(log.read_bytes()).hexdigest()
        assert record['architecture']==arch and record['case']==case
        assert actual==record['serial_sha256']
        text=log.read_text(errors='replace')
        if case=='unknown':
            assert 'ZUNO_M9 UNSUPPORTED_STATE_SCHEMA schema=99 recovery_media_required=1' in text
            assert 'ZUNO_M9 GRUB_SELECT' not in text and 'Enter passphrase for ' not in text
        else:
            assert 'ZUNO_M9 STATE_SCHEMA_ACCEPTED schema=1' in text
            assert 'ZUNO_M9 GRUB_SELECT slot=A' in text and 'M12_ENCRYPTED_STATE_UNLOCKED' in text
        assert record['credentials_not_logged']
        rows.append({'architecture':arch,'case':case,'serial_sha256':actual,'result':record['result']})
summary=json.loads((E/'verified-results.json').read_text())
assert summary['result']=='all six schema cases passed' and len(rows)==6
state=json.loads((E/'image-state.json').read_text())
expected={('amd64','schema1'):'1',('amd64','legacy'):'',('amd64','unknown'):'99',
          ('arm64','schema1'):'1',('arm64','legacy'):'',('arm64','unknown'):'99'}
assert {(r['architecture'],r['case']):r['schema_marker'] for r in state['cases']}==expected
print(json.dumps({'result':'C3 schema evidence and source contracts verified','generator_count':len(generators),'cases':rows},indent=2))
