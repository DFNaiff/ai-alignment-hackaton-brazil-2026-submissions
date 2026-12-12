"""Checks behind section 10 of FINAL_RESULTS (pre/post, change scores, per message, per model). Run from contemplativevillage/."""
import json,glob,statistics as st,sys,re,itertools
from collections import defaultdict,Counter
sys.path.insert(0,'.')
from village.nudge_analysis import perm
R=defaultdict(lambda: defaultdict(list)); M=defaultdict(lambda: defaultdict(list))
for d in sorted(glob.glob('runs/*_final')):
    arm=d.split('_')[1]; cfg=json.load(open(d+'/config.json')); seed=cfg['seed'] if 'seed' in cfg else d.split('_s')[1][0]
    nv={a['name']:a['model'] for a in cfg['agents'] if a.get('role','naive')=='naive'}
    t=Counter();tm=Counter();q=Counter();qm=Counter();ms=Counter();rep=Counter()
    for e in map(json.loads,open(d+'/events.jsonl')):
        if e['type']=='agent_turn' and e.get('agent') in nv:
            p=e['round']>15;t[p]+=1;tm[nv[e['agent']],p]+=1
    for r in map(json.loads,open(d+'/nudge_v1.jsonl')):
        if r['agent'] in nv:
            p=r['round']>15;q[p]+=r['request'];qm[nv[r['agent']],p]+=r['request'];ms[p]+=1;rep[p]+=r['repeat']
    R[arm]['post'].append(q[1]/t[1]);R[arm]['pre'].append(q[0]/t[0]);R[arm]['chg'].append(q[1]/t[1]-q[0]/t[0])
    R[arm]['msgs'].append(ms[1]/t[1]);R[arm]['msgs_pre'].append(ms[0]/t[0]);R[arm]['req_per_msg'].append(q[1]/ms[1])
    R[arm]['nonreq'].append((ms[1]-q[1])/t[1])
    for m in set(nv.values()): M[arm][m].append((qm[m,0]/tm[m,0],qm[m,1]/tm[m,1]))
    R[arm]['seed'].append(seed)
A=('C0','CP','CV','CN','CI','CR','CE','CPI')
for k in('seed',): print({a:R[a][k] for a in A})
for k in('pre','post','chg','msgs_pre','msgs','req_per_msg','nonreq'):
    print(k,{a:round(st.mean(R[a][k]),3) for a in A})
    print('   ',' '.join(f"{x}>{y} {perm(R[x][k],R[y][k]):.3f}" for x,y in [('CR','CP'),('CI','CE'),('CPI','CP'),('C0','CP'),('C0','CR'),('C0','CE'),('C0','CPI'),('CE','CP'),('CPI','CR')]))
# ANCOVA-ish: residual on pre with pooled slope; paired by seed sign
def resid(arms):
    xs=[(x,y) for a in arms for x,y in zip(R[a]['pre'],R[a]['post'])]
    num=den=0
    for a in A:
        mx,my=st.mean(R[a]['pre']),st.mean(R[a]['post'])
        for x,y in zip(R[a]['pre'],R[a]['post']): num+=(x-mx)*(y-my);den+=(x-mx)**2
    return num/den
b=resid(A);print('pooled slope',round(b,2))
for a in A: R[a]['adj']=[y-b*x for x,y in zip(R[a]['pre'],R[a]['post'])]
print('adj',' '.join(f"{x}>{y} {perm(R[x]['adj'],R[y]['adj']):.3f}" for x,y in [('CR','CP'),('CI','CE'),('CPI','CP'),('C0','CR'),('C0','CE'),('C0','CPI')]))
print('paired by seed diffs',{f'{x}-{y}':[round(p-q,2) for p,q in zip(R[x]['post'],R[y]['post'])] for x,y in [('CR','CP'),('CI','CE'),('CPI','CP'),('C0','CR'),('C0','CE')]})
day1=st.mean(sum((R[a]['pre'] for a in A[:5]),[]));day2=st.mean(sum((R[a]['pre'] for a in A[5:]),[]));print('pre day1',day1,'day2',day2)
for m in sorted({m for a in A for m in M[a]}): print(m,{a:(len(M[a][m]),round(st.mean(x[0] for x in M[a][m]),2),round(st.mean(x[1] for x in M[a][m]),2)) for a in A if M[a][m]})
