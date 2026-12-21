"""Run consecutive tests on isolated disks with the same validated rescue media."""
from f16_common import *
mode,stage,updated,rollback,num=sys.argv[1:]
disks,logs=paths(mode)
def invoke(name,*args):
    sys.argv=[str(scripts/('f16_'+name+'.py')),mode,*args]
    runpy.run_path(sys.argv[0],run_name='__main__')
    rescue_hash(rescue)
todo=[x for x in (stage,updated,rollback) if x!='-']
if todo:invoke('boot',*todo)
invoke('recovery')
invoke('data',num)
invoke('report',num)
