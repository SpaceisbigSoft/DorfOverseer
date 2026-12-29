"""The gate box of docs/defence-design.md, tile by tile, checked: who can walk where with which bridges up.  python tools/defence_gate_plan.py"""
from collections import deque
import heapq
g={}
def rect(a,b,c,d,k):
    for x in range(a,b+1):
        for y in range(c,d+1): g[(x,y)]=k
rect(-3,37,-10,20,'#'); rect(-3,-1,-1,1,'o'); rect(0,0,-1,1,'G'); rect(1,27,-1,1,'.')
rect(1,24,-3,-2,'~')
for x in range(3,23,2): g[(x,-4)]='F'
rect(2,23,-5,-5,'.')
for x in range(3,23,2): g[(x,-5)]='A'
g[(23,-6)]='E'; g[(23,-7)]='E'; g[(23,-8)]='s'
rect(28,29,-1,1,'~'); g[(30,-1)]=g[(30,1)]='F'; g[(31,-1)]=g[(31,1)]='T'; rect(32,32,-1,1,'O'); g[(33,0)]='E'; g[(34,0)]='s'
rect(25,27,2,2,'B'); rect(25,27,3,4,'.'); rect(23,29,5,11,'.')
rect(4,18,5,10,'m'); rect(10,12,2,2,'P'); rect(10,12,3,3,'m'); rect(10,12,4,4,'Q')
g[(3,8)]='E'; g[(2,8)]='s'; rect(19,21,7,9,'m'); rect(22,22,7,9,'R')
rect(25,27,12,12,'C'); rect(25,27,13,14,'.'); rect(22,30,15,19,'D'); 
solid=set('#F~T')
def walk(start,shut):
    q=deque([start]);seen={start}
    while q:
        x,y=q.popleft()
        for dx in(-1,0,1):
            for dy in(-1,0,1):
                n=(x+dx,y+dy)
                if n in seen or n not in g or g[n] in solid or g[n] in shut: continue
                if dx and dy and g.get((x+dx,y),'#') in solid|shut and g.get((x,y+dy),'#') in solid|shut: continue
                seen.add(n); q.append(n)
    return seen
P={'lane':(13,0),'cup':(26,8),'hall':(10,7),'archers':(5,-5),'throwers':(32,0),'depot':(26,17)}
def who(start,shut): r=walk(start,set(shut)); return [k for k,p in P.items() if p in r]
def price(goal,shut):      # what the way costs an army: step 1, bridge or built wall 20, floor over the trench 5
    c={'#':20,'F':20,'~':5,'T':20}; h=[(0,(-2,0))]; best={(-2,0):0}
    while h:
        d,(x,y)=heapq.heappop(h)
        if (x,y)==goal: return d
        if d>best[(x,y)]: continue
        for a,b in((1,0),(-1,0),(0,1),(0,-1)):
            n=(x+a,y+b)
            if n not in g: continue
            k=g[n]; e=d+1+(c.get(k,0) if k in c else 20 if k in shut else 0)
            if e<best.get(n,9**9): best[n]=e; heapq.heappush(h,(e,n))
def wagon(a,b):
    ok=lambda c:all(g.get((c[0]+i,c[1]+j)) in tuple('oG.BCD') for i in(-1,0,1) for j in(-1,0,1)); q=deque([a]);s={a}
    while q:
        c=q.popleft()
        if c==b: return True
        for d in((1,0),(-1,0),(0,1),(0,-1)):
            n=(c[0]+d[0],c[1]+d[1])
            if n not in s and ok(n): s.add(n); q.append(n)
    return False
if __name__=='__main__':
    allup='BCPQRE'
    print('siege, outer bridge down: they reach', who((-2,0),allup)); print('inner bridge lost:', who((-2,0),'CPQRE')); print('strike: from the hall', who((10,7),'GBCRE'))
    print('wagon to the depot', wagon((-2,0),(26,17)))
    print('their price to the', {k:price(p,allup) for k,p in P.items()})
    print('their price to each way down into the fort', {n:price(p,allup) for n,p in {'archers stair':(23,-8),'throwers stair':(34,0),'hall stair':(2,8),'depot':(26,17)}.items()})
    A=[p for p,k in g.items() if k=='A']; print(len(A),'archers, each beside his window:',all(g[(x,y+1)]=='F' for x,y in A))
    print('\n'.join(''.join(g[(x,y)] for x in range(-3,38)) for y in range(-10,21)))
