import sys,os; sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from moves import *
R=[]
for n in MOVES:
    try: p=compile_move(n,FACE.copy(),0.)
    except Exception as e: print(n,type(e).__name__,e); continue
    if isinstance(p,tuple): p=p[0]
    if not p: continue
    p=np.array(list(p)); v=np.abs(np.diff(p,axis=0))*HZ; a=np.abs(np.diff(p,2,axis=0))*HZ*HZ
    R.append((float(np.mean(a[:,:5]@np.array([1,3,2,.6,.3]))),n,len(p)/HZ,v.max(0).round().tolist()))
for r in sorted(R,reverse=True)[:10]: print(f'{r[0]:.0f} {r[1]:10} {r[2]:.1f}s top speeds {r[3]}')
