"""Reject incomplete or ambiguous read-only rescue checks before crediting data."""
import re
def require(ok,msg):
    if not ok:raise ValueError(msg)
def classify(raw):
    text=raw.replace('\r','')
    warning='Warning: File system check failed but did not detect errors'
    if warning not in text:return None
    require(text.count(warning)==1 and 'ZunoOS independent rescue' in text,'unrecognized boot warning')
    fragment=text.split(warning)[0].rsplit('Begin: Will now check root file system',1)[-1]
    require(len(fragment)<1024 and 'fsck.ext4 -a -C0 /dev/vda3' in fragment and
            'Operation not permitted while trying to open /dev/vda3' in fragment and
            'fsck exited with status code 8' in fragment,'different cause')
    require(not re.search('EXT4-fs error|I/O error|Buffer I/O|journal recovery failed|UNCORRECTED',text,re.I),'new storage error')
    return {'device':'/dev/vda3','mode':'automatic repair','fsck_status':8,'boot_check':'incomplete'}
def validate(text):
    text=text.replace('\r','')
    a='F17_UNMOUNTED_READONLY\n'
    b='F17_OFFLINE_END'
    require(text.count(a)==text.count(b)==1 and text.index(a)<text.index(b),'unbounded offline check')
    body=text.split(a,1)[1].split(b,1)[0]
    require(re.findall(r'(?m)^Pass (\d+):',body)==list('12345'),'incomplete filesystem passes')
    require(re.search(r'(?m)^C2ROOT: [0-9]+/[0-9]+ files .* [0-9]+/[0-9]+ blocks$',body),'no C2ROOT summary')
    require(not re.search(r'(?i)unexpected inconsistency|warning|aborted|errors? left|corrupt|journal needs recovery|modified|unable to|error reading|skipping journal|I/O error|EXT4-fs error|count wrong|fix\?|wrong count',body),'filesystem anomalies')
    require('F17_OFFLINE_END rc=0' in text.splitlines() and 'F17_DONE=0' in text.splitlines(),'offline check did not return cleanly')
    require('F17_RO_UNMOUNTED_AFTER' in text and 'reboot: Power down' in text,'incomplete inspection')
    require(re.search('Filesystem state: +clean[ \t]*$',text,re.M),'unclean state')
