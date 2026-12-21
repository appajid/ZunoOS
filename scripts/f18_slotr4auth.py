from core06_r4_public import *
need(arch=='both','paired authentication')
subprocess.run(['/usr/bin/shasum','-a','256','-c','SHA256SUMS'],cwd=kit,check=True)
signed_receipt(pair=pair())
