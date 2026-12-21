import sys;from lab import *;import dbgcfg
fs=['-fsdev',f'local,id=u,path={W}/inbox-ui,security_model=none,readonly=on','-device','virtio-9p-pci,fsdev=u,mount_tag=zuno-updates']
def key(g,*k):g.qmp('send-key',keys=[{'type':'qcode','data':x} for x in k]);time.sleep(.25)
def typ(g,t):
    for c in t:
        q={'-':'minus',' ':'spc','.':'dot','/':'slash'}.get(c,c.lower());key(g,*(['shift',q] if c.isupper() else [q]))
