"""Walls, pitched roof and winter city. h/v follow the supplied floor plan."""
from math import sin, cos, pi, tau, sqrt, atan, degrees
import random

def height(h):
    return 500-abs(h-532.5)*.5

def bricks(m, axis, plane, inward, a, b, low=0, high=235, gable=False):
    """Individual bevelled faces in running bond, trimmed at the roof and openings.
    Sample between the actual joint centres, alternating the sixteen scanned rows.
    """
    def point(u,z,depth):
        return (plane+inward*depth,u,z) if axis==0 else (u,plane+inward*depth,z)
    sign=inward if axis==0 else -inward
    rng=random.Random(int(349+plane+a*2))
    def cap(u): return min(high,height(u)+1.2) if gable else high
    extent=[(a,low),(b,low),(b,cap(b))]
    if gable and a<532.5<b: extent.append((532.5,high))
    extent.append((a,cap(a)))
    # Continuous mortar return keeps light from leaking at door and window reveals.
    m.mesh('Mortar',[point(x,z,k) for k in (0,-12) for x,z in extent],
           [list(range(len(extent)))[::sign],list(range(len(extent),len(extent)*2))[::-sign]]+
           [(j,i,i+len(extent),j+len(extent))[::sign] for i in range(len(extent))
            for j in [(i+1)%len(extent)]],False)
    verts,uv,quads=[],[],[]
    for row in range(int(low//8.5),int(high//8.5)+1):
        z=row*8.5
        u=(a//29-.5*(row%2))*29
        while u<b:
            left=max(a,u+.18)
            right=min(b,u+28.82)
            lower=max(low,z+.17)
            upper=min(high,z+8.33,cap(left),cap(right))
            if right-left>1.3 and upper-lower>1.3:
                idx=len(verts)
                depth=rng.uniform(.49,.95)
                r=(15-row)%16
                src=(.096 if r%2 else .209)+.231*rng.randrange(3)
                for bevel,d in ((0,-.045),(.34,depth)):
                    for x,y in ((left+bevel,lower+bevel),(right-bevel,lower+bevel),
                                (right-bevel,upper-bevel),(left+bevel,upper-bevel)):
                        verts.append(point(x,y,d))
                        uv.append((src+(x-u)/29*.231,(r+1-(y-z)/8.5)/16))
                quads.append(tuple(idx+i for i in (4,5,6,7))[::sign])
                for i in range(4):
                    j=(i+1)%4
                    quads.append(tuple(idx+k for k in (i,j,j+4,i+4))[::sign])
            u+=29
    if verts: m.mesh('Brick',verts,quads,False,uv)

def make(m):
    B,T=m.box,m.tube
    m.layer='01_Oak_floor'
    rng=random.Random(27)
    B('Bark',(532.5,450,-5),(1089,924,7))
    for j in range(50):
        h=0
        while h<1065:
            end=min(1065,h+(rng.uniform(54,235) if h==0 else rng.uniform(219,318)))
            if end-h>.5: B('Oak',((h+end)*.5,9+18*j,-.92),(end-h-.13,17.87,1.84),.14)
            h=end
    m.layer='02_Red_brick'
    for pos,dr in ((0,1),(900,-1)):
        bricks(m,1,pos,dr,0,1065,0,500,True)
        B('Walnut',(532, pos+dr*1.7,6),(1065,3.8,12),.4)
    for a,b in ((0,395),(505,900)):
        bricks(m,0,1065,-1,a,b)
        B('Walnut',(1063,(a+b)*.5,6),(4,b-a,12),.5)
    bricks(m,0,1065,-1,395,505,218)
    for a,b in ((0,89),(333,352),(555,900)): bricks(m,0,0,1,a,b)
    for a,b in ((89,333),(352,555)):
        bricks(m,0,0,1,a,b,0,84)
        bricks(m,0,0,1,a,b,221)
    B('Walnut',(2,450,6),(4,900,12),.5)
    # Freestanding spine, the return and the recessed bathroom door.
    for axis,plane,a,b,d,top in [(0,628,233,615,22,294),(1,615,725,1065,20,228),
                                 (1,744,605,725,20,228),(0,605,744,900,20,228)]:
        bricks(m,axis,plane,-1,a,b,0,top)
        bricks(m,axis,plane+d,1,a,b,0,top)
        dims=(d+3,b-a+2,5) if axis==0 else (b-a+2,d+3,5)
        pt=(plane+d/2,(a+b)/2) if axis==0 else ((a+b)/2,plane+d/2)
        B('Walnut',(*pt,top+2),dims,.6)
        B('Walnut',(*pt,6),(*dims[:2],12),.4)
    for plane,v,w in [(639,233,23),(639,615,23),(615,744,21),(735,615,21)]:
        z=294 if plane==639 else 228
        B('Graphite',(plane,v,z*.5),(w,5,z),.7)
    for v in (628,751):
        B('Walnut',(735,v,114),(21,26,228),.8)
    B('Walnut',(735,690,220),(21,102,16))
    B('Teal',(736,690,106),(9,102,212),.6)
    for k in range(5): B('Oak',(730.7,650+20*k,106),(2,19.5,209),.3)
    B('Black',(728,654,98),(2,6,19),.8)
    T('Brass',(727,654,101),(720,654,101),1.25)
    T('Brass',(720,654,101),(720,669,101),1.3)
    # Strap hinges, escutcheon screws, a mortise and the reverse lever.
    for z in (21, 107, 192):
        B('Graphite',(729.3,729,z),(1.6,19,4.7),.38)
        T('Brass',(727.8,739,z-4),(727.8,739,z+4),1.85)
        for v in (722,732):
            T('Brass',(728.7,v,z),(728.1,v,z),.71)
    for z in (90.9,105.1):
        T('Brass',(727.2,654,z),(726.6,654,z),.52)
    T('Brass',(727.2,654,95),(726,654,95),1.56)
    T('Black',(726.1,654,95),(725.9,654,95),.71)
    B('Brass',(741,654,98),(1.3,6,18),.45)
    T('Black',(741,654,101),(748,654,101),1.45)
    T('Brass',(748,654,101),(748,669,101),1.3)
    B('Walnut',(1042,560,95),(46,90,6),.5)
    for y in (527,593): T('Graphite',(1061,y,51),(1024,y,92),2.4)
    # A stack of correspondence on the entry shelf, held down by a key.
    for i, mat in enumerate(('Paper','Ochre','Paper')):
        B(mat,(1041+2*i,549-i,98.18+.36*i),(23,15,.36),.12)
    for sign in (-1,1):
        T('Honey',(1045+sign*11,540,99.1),(1045,549,99.1),.115,6)
    T('Wine',(1045,549,99.04),(1045,549,99.44),1.6,12)
    T('Brass',(1034,577,98.4),(1044,577,98.4),.41,8)
    for h in (1034.5,1036,1037):
        B('Brass',(h,578,98.4),(.6,2.1,.78))
    for j in range(12):
        def tip(t):
            return 1046.5+2.6*cos(t),577+2.6*sin(t),98.4
        T('Brass',tip(j*tau/12),tip((j+1)*tau/12),.4,6)
    # A small enamel night landscape leans against the wall over the shelf.
    B('Walnut',(1061,574,114),(3,39,32),.6)
    B('Brass',(1059.5,574,114),(.6,36,29),.23)
    B('Twilight',(1059,574,114),(.55,34,27))
    T('Snow',(1058.7,584,122),(1058.4,584,122),2.82,20)
    for h,mat,trees in [(1058.32,'Pine',[(562,18),(571,20),(578,12),(585,13)]),
                        (1058.1,'Fir',[(566,14),(574,11),(582,9),(587,16)])]:
        for y,ht in trees:
            for i in range(3):
                z=101+ht*i*.22
                w=4.2-i*.94
                verts=[(h,y-w,z),(h,y+w,z),(h,y,z+ht*.56)]
                m.mesh(mat,verts,[(0,1,2),(2,1,0)],smooth=False)
    B('Snow',(1057.95,574,101.5),(.27,34,2))
    # Fluted porcelain corridor lights and a brass rail on the partition.
    for h,v,z in ((1058,555,184),(655,378,185),(655,556,185)):
        s=-1 if h>900 else 1
        T('Graphite',(h-6*s,v,z),(h+7*s,v,z),4)
        T('Amber',(h+7*s,v,z-11),(h+7*s,v,z+11),4.8,16)
        for t in (z-11,z+11): T('Brass',(h+7*s,v,t-1),(h+7*s,v,t+1),5.5,16)
    m.layer='03_Window_frames'
    for a,b in ((89,333),(352,555)):
        v=(a+b)*.5
        B('Oak',(7,v,84),(34,b-a+12,5),.7)
        for k in range(5):
            y=a+(b-a)*k/4
            B('Graphite',(-2,y,153),(12 if k%2==0 else 8,5 if k%2==0 else 3.2,137),.44)
            B('Brass',(4.3,y,153),(1,.67,134))
        for z in (88,169,216):
            B('Graphite',(-2,v,z),(10,b-a,5),.5)
        # Snow on the outside ledge, below the sill.
        for i in range(11):
            m.ball('Snow',(-14,a+(i+.5)*(b-a)/11,85+rng.random()*2),(8,15,2+rng.random()*2),10)
    # A run of incandescent fairy lights with the centre left free for the globe.
    pts=[(7,74+8*i,220-10*sin(i*pi/20)**2) for i in range(63)]
    for i,p in enumerate(pts[1:]):
        T('Graphite',pts[i],p,.44,6)
        if i%2==0:
            T('Black',p,(7,p[1],p[2]-2.2),.93,6)
            m.ball('Amber',(7,p[1],p[2]-3.4),(1.57,1.57,2.1),8)
    m.layer='04_Roof'
    # Low knee walls, 1:2 pitched boards, exposed purlins and strapped rafters.
    for d in (-1,1):
        tilt=-d*degrees(atan(.5))
        x=532.5+d*266.25
        for j in range(45):
            B('Rafter',(x,10+20*j,372),(612,19.95,12),.15,tilt=tilt)
        for t in (163,391,521):
            u=532.5+t*d
            B('Walnut',(u,450,height(u)-11),(16,905,19),.7,tilt=tilt)
        for y in (15,185,355,525,695,880):
            B('Rafter',(x,y,357),(595,18,24),.83,tilt=tilt)
            for t in (163,391,511):
                u=532.5+t*d
                B('Graphite',(u,y,height(u)-13),(10,19,26),.37,tilt=tilt)
                T('Brass',(u,y-10.4,height(u)-15),(u,y+10.4,height(u)-15),1.75,8)
    B('Walnut',(532.5,450,471),(32,912,44),1.2)
    for y in (185,525,880):
        B('Graphite',(532.5,y,472),(34,22,47),.8)
        T('Brass',(532.5,y-12,463),(532.5,y+12,463),2.8)
    for y in (158,459,778):
        T('Graphite',(369,y,407),(369,y,343),1.4)
        T('Graphite',(369,y,343),(369,y,334),8)
        m.ball('Amber',(369,y,332),(6,6,5))
    B('Walnut',(842,756,233),(446,280,7))
    B('Walnut',(672,831,233),(125,138,7))

def winter_city(m):
    m.layer='05_Window_view'
    rng=random.Random(172)
    # One continuous skyline behind both desks. Centre the view on the
    # broadcast seat, with the office towers and the mast in separate panes.
    # Only the edges of the sky and street curve over and under the viewer.
    # Keep the verticals straight on every facade in the central band.
    radius=1900.
    bands=[(.002,0.,1.4),(.085,.88,.69),(.18,1.,.37),
           (.81,1.,-.45),(.95,.83,-.82),(.998,0.,-1.42)]
    segments=96
    for i in range(segments):
        u0,u1=[.002+.996*k/segments for k in (i,i+1)]
        a,b=[(k/segments-.5)*pi for k in (i,i+1)]
        def point(t,r,z):
            return (-radius*r*cos(t),211-radius*r*sin(t),160+radius*z)
        for (v0,r0,z0),(v1,r1,z1) in zip(bands,bands[1:]):
            m.mesh('Dusk',[point(a,r0,z0),point(b,r0,z0),point(b,r1,z1),point(a,r1,z1)],
                   [(0,1,2,3)],False,[(u0,v0),(u1,v0),(u1,v1),(u0,v1)])
    for i in range(580):
        x,y,z=rng.uniform(-335,-48),rng.uniform(-53,704),rng.uniform(-75,386)
        r=rng.uniform(.17,.79)
        m.mesh('Moon',[(x,y-r,z),(x,y,z-r),(x,y+r,z),(x,y,z+r)],[(0,1,2,3)],False)
