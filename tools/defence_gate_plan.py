from collections import deque
W,H,x0,y0=39,25,-3,-8
g={}
def rect(a,b,c,d,k):
    for x in range(a,b+1):
        for y in range(c,d+1): g[(x,y)]=k
rect(-3,35,-8,16,'#')
rect(-3,-1,-1,1,'o')            # ground outside
rect(0,0,-1,1,'G')              # outer bridge
rect(1,27,-1,1,'.')             # lane and corner
rect(1,24,-3,-2,'~')            # trench under the windows
rect(1,24,-4,-4,'#')
for x in range(3,23,2): g[(x,-4)]='F'; 
rect(2,23,-5,-5,'.')            # the archers' walk, one deep
for x in range(3,23,2): g[(x,-5)]='A'
g[(23,-6)]='s'
rect(28,29,-1,1,'~'); g[(30,-1)]=g[(30,1)]='F'; g[(31,-1)]=g[(31,1)]='T'; rect(32,32,-1,1,'O'); g[(31,0)]='#'; g[(33,0)]='s'; g[(30,0)]='#'
rect(25,27,2,2,'B')             # inner bridge
rect(23,29,3,9,'.')             # the cup
rect(5,19,3,8,'m')              # muster hall
rect(20,22,5,6,'d')             # its way to the cup
rect(6,8,2,2,'P'); rect(16,18,2,2,'P')      # sally bridges
rect(25,27,10,10,'C')           # last bridge
rect(23,29,11,15,'D')           # depot
g[(21,13)]='s'; rect(22,22,13,13,'.')
solid=set('#F~')
def reach(start,shut):
    q=deque([start]);seen={start}
    while q:
        x,y=q.popleft()
        for dx in(-1,0,1):
            for dy in(-1,0,1):
                n=(x+dx,y+dy)
                if n in seen or n not in g or g[n] in solid or g[n] in shut: continue
                if dx and dy and (g.get((x+dx,y)) in solid|shut and g.get((x,y+dy)) in solid|shut): continue
                seen.add(n); q.append(n)
    return seen
out=(-2,0)
r=reach(out,set('BPC')); print('siege, G open: they reach the lane',(13,0) in r,'| cup',(26,5) in r,'| hall',(10,5) in r,'| archers',(5,-5) in r,'| throwers',(32,0) in r)
r=reach((10,5),set('GBC')); print('ambush: hall reaches lane by the ports',(13,0) in r,'| and not outside',out not in r)
r=reach(out,set('PC')); print('inner bridge lost: cup',(26,5) in r,'| hall too',(10,5) in r,'| depot',(26,13) in r)
# wagon 3 wide
def wag(a,b):
    q=deque([a]);s={a}
    ok=lambda c:all(g.get((c[0]+i,c[1]+j)) in tuple('oG.BCD') for i in(-1,0,1) for j in(-1,0,1))
    while q:
        c=q.popleft()
        if c==b: return True
        for d in((1,0),(-1,0),(0,1),(0,-1)):
            n=(c[0]+d[0],c[1]+d[1])
            if n not in s and ok(n): s.add(n); q.append(n)
print('wagon, 3 wide, to the depot:',wag((-2,0),(26,13)))
A=[p for p,k in g.items() if k=='A']; print('archers',len(A),'each at a window',all(g[(x,y+1)]=='F' for x,y in A))
near=min(max(abs(x-a),abs(y-b)) for (x,y),k in g.items() if k=='F' and y==-4 for (a,b),j in g.items() if j=='.' and -1<=b<=1); print('nearest lane tile to a window:',near)
print('lane tiles',sum(k=='.' and -1<=y<=1 and x<28 for (x,y),k in g.items()),'hall tiles',sum(k=='m' for k in g.values()),'built/dug tiles',len([1 for k in g.values() if k not in'#o']))
rows=[''.join(g[(x,y)] for x in range(-3,36)) for y in range(-8,17)]
while set(rows[-1])=={'#'} and set(rows[-2])=={'#'}: rows.pop()
open('plan.txt','w').write('\n'.join(rows)); print('\n'.join(rows))
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt; from matplotlib.patches import Rectangle
col={'#':'#5b5f66','o':'#cfe3bd','.':'#f3ecdd','G':'#b5763a','B':'#b5763a','C':'#b5763a','P':'#b5763a','~':'#23262b','F':'#8fb3d9','A':'#2f6db3','T':'#c23b3b','O':'#eab6b6','m':'#cfe0f5','d':'#cfe0f5','D':'#f1d58a','s':'#8c6bb1'}
fig,ax=plt.subplots(figsize=(13,8.6))
for (x,y),k in g.items(): ax.add_patch(Rectangle((x-.5,y-.5),1,1,fc=col[k],ec='white',lw=.5))
def t(x,y,s,c='black',**k): ax.text(x,y,s,ha='center',va='center',fontsize=k.pop('fs',10.5),color=c,**k)
t(12.5,0,'THE LANE: 3 wide, 27 long, roofed',weight='bold'); t(0,2.1,'outer\nbridge','white',fs=9.5); t(26,6.2,'THE CUP\n7 by 7',weight='bold'); t(12,5.5,'AMBUSH HALL: three squads wait here',weight='bold')
t(26,13,'trade depot',weight='bold'); t(12.5,-6.7,'archers\' walk, one deep: 10 windows, 10 archers, its own stair','white',weight='bold'); t(12.5,-2.5,'dry trench, 2 wide','white',fs=9.5)
t(33.4,-2.6,'2 bolt\nthrowers','white',fs=9.5); t(31,2.7,'inner bridge','white',fs=9.5); t(31.6,10,'last bridge','white',fs=9.5); t(12,1.95,'side bridge','white',fs=9.5); t(22,1.95,'side bridge','white',fs=9.5) if False else None
ax.annotate('',(7,0.9),(7,3.6),arrowprops=dict(arrowstyle='-|>',color='#1f4e8c',lw=2.5)); ax.annotate('',(17,0.9),(17,3.6),arrowprops=dict(arrowstyle='-|>',color='#1f4e8c',lw=2.5))
ax.annotate('',(1.6,-.75),(-3.3,-.75),arrowprops=dict(arrowstyle='-|>',color='#a02020',lw=2.5))
t(-2,2.1,'invaders,\nwagons','white',fs=9)
ax.set_xlim(-3.6,35.6); ax.set_ylim(16.6,-8.6); ax.set_aspect('equal'); ax.axis('off')
plt.tight_layout(); plt.savefig('gate-plan.png',dpi=110)
