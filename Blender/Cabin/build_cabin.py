"""Hand-hewn spruce lodge. Local centimetres in UE axes, front faces +X."""
from pathlib import Path
from math import sin, cos, pi, tau, atan, degrees, sqrt
import random, sys
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'Loft'))
from geometry import Model, ATLAS, SURFACE, unit
import interior

QA=HERE.parents[1]/'Local/CabinQA'
rng=random.Random(3107)
SURFACE.update({
    'Timber':('b99677',.86), 'Sapwood':('d9b990',.75), 'Heartwood':('95724d',.87),
    'Resin':('785039',.78), 'Sash':('284949',.53), 'Ice':('c3d6e0',.29,.15),
    'Powder':('e4edf5',.84), 'Needles':('184337',.75), 'Frost':('acc3d4',.85),
    'Chink':('544339',.94), 'Pane':('92b8c2',.24,.08), 'Coal':('251d1b',.81)
})

def log(m,p,q,r,mat='Timber',ends=True,n=16):
    # Split the UV seam along the underside. Offset the bark strip per trunk.
    a,b=np.array(p),np.array(q)
    d=unit(b-a)
    v=unit(np.cross(d,[0,0,1] if abs(d[2])<.9 else [0,1,0]))
    w=np.cross(d,v)
    verts,uv,faces=[],[],[]
    phase=rng.random()*tau
    s=rng.uniform(.02,.07)
    j=rng.uniform(.01,.53)
    for k in range(5):
        ctr=a+(b-a)*k/4
        for i in range(n+1):
            t=tau*i/n
            rad=r*(1+.024*sin(t*3+phase)+.013*sin(t*5+phase+.3*k)+.009*cos(3*k+t))
            verts.append(ctr+rad*(cos(t)*w+sin(t)*v))
            uv.append((s+.89*k/4,j+.45*i/n))
            h=k*(n+1)+i
            if i<n and k<4: faces.append((h,h+n+1,h+n+2,h+1))
    m.mesh(mat,verts,faces,True,uv)
    if not ends: return
    for pos,u in ((a,-d),(b,d)):
        # End grain with concentric latewood rings and radial splits.
        end=pos+.07*u
        m.tube('Sapwood',end-u*.52,end,r*.982,n)
        for k in range(1,6):
            rr=r*(.13*k+.045)
            rows=[]
            for offset in (0.,r*.016):
                for i in range(n):
                    t=i*tau/n
                    rows.append(end+u*.06+v*.035*r+
                                (rr+offset+.019*r*sin(4*t+phase))*(cos(t)*v+sin(t)*w))
            fs=[(i,i+n,(i+1)%n+n,(i+1)%n) for i in range(n)]
            m.mesh('Heartwood',rows,fs if np.dot(u,d)>0 else [t[::-1] for t in fs],False)
        for i in range(2):
            t=phase+i*2.15
            e=cos(t)*v+sin(t)*w
            m.tube('Resin',end+.12*u+e*r*rng.uniform(.15,.55),end+.12*u+e*r*.95,.19,4)

def walls(m):
    B=m.box
    for i in range(12):
        z=12+i*24
        over=(24 if i%2 else 36)+rng.uniform(-4,4)
        for d in (-1,1):
            front=d>0
            bounds=[(-355-over,355+over)]
            if front and i<9:
                bounds=[(-355-over,-82),(82,355+over)]
                if 4<=i<9: bounds=[(-355-over,-279),(-155,-82),(82,155),(279,355+over)]
            for a,b in bounds:
                log(m,(d*420,a,z),(d*420,b,z),14.7)
            bounds=[(-420-over,420+over)] if not 4<=i<9 else [(-420-over,-45),(165,420+over)]
            for a,b in bounds:
                log(m,(a,d*355,z),(b,d*355,z),14.25)
    for x in (-420,420):
        for i in range(6):
            y=(293-53*i)
            z=298+21*i
            log(m,(x,-y,z),(x,y,z),13.3,ends=False)
        B('Walnut',(x,0,286),(22,709,12),.65)
    B('Bark',(0,0,-12),(856,720,19),.5)
    for i in range(40):
        y=-351+18*i
        cut=rng.uniform(-241,247)
        for a,b in [(-425,cut),(cut,425)]:
            B('Oak',((a+b)*.5,y,-1.62),(b-a-.15,17.93,3.24),.135)
    for d in (-1,1):
        B('Walnut',(0,d*341,6),(818,5,12),.4)
        B('Walnut',(-405,d*172,6),(5,337,12),.4)
        B('Walnut',(405,d*212,6),(5,262,12),.4)
    for y in (-83,83):
        B('Walnut',(420,y,110),(39,15,220),1.1)
        B('Rafter',(442,y,110),(7,19,220),.74)
        for z in (14,198): B('Graphite',(420,y,z),(42,17,7),.38)
    B('Rafter',(420,0,222),(44,186,16),1.2)
    B('Brass',(420,0,.62),(35,155,1.3),.3)
    # Open leaf held against the right-hand porch stop. No blocker in the doorway.
    for i in range(9): B('Rafter',(446+16.2*i,92,104),(16.12,8,207),.6)
    for z in (26,172):
        B('Walnut',(511,86,z),(144,6,14),.4)
        B('Graphite',(483,82,z),(91,2,6),.5)
        for x in (446,465,489,516): m.ball('Steel',(x,80.8,z),(1.2,.6,1.2),8)
    m.tube('Brass',(563,88,102),(563,75,102),2)
    m.tube('Brass',(563,75,102),(545,75,102),1.6)
    for i in range(9):
        x=449+i*15
        B('Walnut',(x,86,33+16*i),(20,4,8),.32,tilt=45)
    for d in (-1,1):
        window(m,(420,217*d),True,124)
        window(m,(60,d*355),False,210)

def window(m,pos,front,width):
    x,y=pos
    d=1 if front or y>0 else -1
    def box(mat,l,t,z,w,h,b,bevel=.22):
        p=(x+d*t,y+l,z) if front else (x+l,y+d*t,z)
        m.box(mat,p,(h,w,b) if front else (w,h,b),bevel)
    for q in (-1,1):
        box('Walnut',q*width/2,0,156,12,39,127,.56)
        box('Sash',q*width/2,20,156,16,6,140,.63)
        box('Cream',q*width/2,24,156,2,2,131)
        for z in (99,214):
            box('Brass',q*width/2,24.8,z,4,2,4)
    for z in (97,216):
        box('Walnut',0,0,z,width+15,39,11,.58)
        box('Sash',0,20,z,width+28,7,13,.4)
    box('Oak',0,2,96,width+32,54,6,.45)
    box('Powder',0,23,100,width+18,15,4,1.53)
    box('Powder',0,22,225,width+23,12,5,1.8)
    box('Pane',0,0,156,width-8,.55,113,0)
    for i in range(1,2 if front else 4):
        box('Walnut',width*(i/(2 if front else 4)-.5),0,156,4.3,9,119)
    box('Walnut',0,0,165,width,8,4.3)
    for z in (104,210): box('Frost',0,1,z,width-10,2,3)

def roof(m):
    B,T=m.box,m.tube
    slope=.367
    angle=degrees(atan(slope))
    for d in (-1,1):
        y=d*214
        for i in range(48):
            x=-470+22*i
            B('Rafter',(x,y,340),(463,21.98,12),.22,yaw=90,tilt=-d*angle)
        for x in (-460,-310,-160,-10,140,290,438,555):
            B('Walnut',(x,y,328),(459,15,18),.88,yaw=90,tilt=-d*angle)
            for u in (50,323): B('Graphite',(x,u*d,407-u*slope),(11,17,20),.4,yaw=90,tilt=-d*angle)
        B('Bark',(48,y,349),(465,1062,14),.6,yaw=90,tilt=-d*angle)
        B('Powder',(48,y,363),(474,1076,22),8,yaw=90,tilt=-d*angle)
        for x in (-486,582):
            B('Rafter',(x,y,341),(467,11,23),1,yaw=90,tilt=-d*angle)
            B('Sash',(x+(6 if x>0 else -6),y,337),(463,3,7),.4,yaw=90,tilt=-d*angle)
            for k in range(14):
                yy=d*(k+.5)*30
                m.ball('Powder',(x,yy,440-abs(yy)*slope),(11,22,rng.uniform(8,13)),10)
            for i in range(24):
                yy=d*rng.uniform(50,420)
                z=436-abs(yy)*slope
                tip=z-rng.uniform(19,52)
                vs=[(x+(10 if x>0 else -10)+2*cos(j*tau/6),yy+2*sin(j*tau/6),z) for j in range(6)]
                vs.append((x+(10 if x>0 else -10),yy,tip))
                m.mesh('Ice',vs,[(i,6,(i+1)%6) for i in range(6)],False)
        log(m,(-470,d*341,272),(565,d*341,272),10,'Timber',True)
    log(m,(-470,0,396),(572,0,396),14)
    B('Powder',(49,0,435),(1071,22,22),8)
    for x in (-258,101,387):
        B('Walnut',(x,0,264),(14,681,17),.88)
        T('Rafter',(x,0,266),(x,0,397),6,10)
        for d in (-1,1):
            T('Walnut',(x,240*d,264),(x,80*d,366),7,8)
            B('Graphite',(x,240*d,263),(17,11,19),.48)
    T('Graphite',(101,0,265),(101,0,228),.95)
    lantern(m,(101,0,219))

def lantern(m,p):
    x,y,z=p
    m.tube('Amber',(x,y,z-8),(x,y,z+8),6.4,8)
    for s in (-1,1): m.tube('Graphite',(x,y,z+s*8-1.6),(x,y,z+s*8+1.6),9.2,8)
    for k in range(4):
        t=tau*(k+.5)/4
        a,b=x+6.6*cos(t),y+6.6*sin(t)
        m.tube('Graphite',(a,b,z-8),(a,b,z+8),.76,6)
    m.ball('Graphite',(x,y,z+10),(9,9,3),8)
    m.tube('Brass',(x,y,z+10),(x,y,z+13),2.3)

def porch(m):
    B,T=m.box,m.tube
    B('Walnut',(500,0,-12),(160,544,20))
    for i in range(9): B('Rafter',(429+18*i,0,-1.9),(17.9,548,3.8),.36)
    for j in range(2):
        x=610+j*44
        z=-8-j*8
        B('Rafter',(x,0,z-5),(44,248+12*j,10),.65)
        B('Walnut',(x+20,0,z-5),(6,254+12*j,11),.38)
        for k in (-1,1): m.ball('Powder',(x,k*(121+j*6),z),(24,17,6),12)
    for d in (-1,1):
        y=248*d
        log(m,(546,y,-17),(546,y,298),12)
        for z in (13,230): T('Graphite',(546,y,z-4),(546,y,z+4),13.25,12)
        T('Walnut',(546,y,229),(469,y,304),7.2,10)
        T('Walnut',(546,y,229),(546,d*133,343),7.2,10)
        T('Graphite',(545,193*d,327),(545,193*d,235),1)
        lantern(m,(545,193*d,223))
        for x in (455,532):
            B('Walnut',(x,y,47),(12,12,94),.67)
        B('Walnut',(501,y,95),(124,15,9),.67)
        B('Powder',(501,y,101),(125,15,5),1.8)
        for j in range(5): T('Rafter',(462+j*16,y,6),(462+j*16,y,94),3.7,8)
        for j in range(17):
            t=rng.uniform(0,1)
            m.ball('Powder',(464+104*t,d*rng.uniform(244,269),0),(22,18,rng.uniform(5,12)),10)
        for j in range(26):
            x=rng.uniform(-415,440)
            m.ball('Powder',(x,d*rng.uniform(374,398),-16),(rng.uniform(30,58),36,rng.uniform(15,35)),10)
        for j in range(17):
            y=d*rng.uniform(148,369)
            m.ball('Powder',(551+rng.uniform(-34,28),y,-21),(36,rng.uniform(20,46),rng.uniform(20,33)),10)
    # Hanging fir swag above the door with small amber bulbs, berries and cones.
    for k in range(45):
        y=k*6-132
        z=263-19*sin(pi*k/44)**2
        if k: T('Bark',last,(446,y,z),1.2,6)
        last=(446,y,z)
        for j in range(4):
            leaf=(451+rng.uniform(-3,4),y+rng.uniform(-11,11),z+rng.uniform(-10,6))
            T('Needles' if j%2 else 'Leaf',last,leaf,2.1,5)
        if k%4==0: m.ball('Crimson' if k%8 else 'Amber',(454,y,z-3),(2.7,2.7,2.7),10)
    # Split firewood under shelter at the left of the steps.
    for row in range(5):
        for j in range(5-row//2):
            x=460+17*j+row%2*8
            log(m,(x,-216,row*14+8),(x,-165,row*14+8),8.35,'Timber',True,10)
    for y in (-219,-162): B('Rafter',(498,y,4),(109,7,8),.4)

def make():
    m=Model()
    for name,fn in [('Log_shell',walls),('Pitched_roof',roof),('Porch',porch),('Interior',interior.make)]:
        m.layer=name
        fn(m)
    params=dict(scene='Cabin',plan=False,images=[HERE/'T_Cabin_Timber.png',HERE.parent/'Loft/T_Loft_Grain.png'],
                bindings={'Timber':0, **dict.fromkeys(ATLAS,1)},glass='Pane')
    m.write(HERE/'SM_WLG_Cabin.glb',**params)
    QA.mkdir(exist_ok=True,parents=True)
    m.write(QA/'Layers.glb',layered=True,**params)
    leaf=Model()
    interior.door(leaf)
    leaf.write(HERE/'SM_WLG_CabinDoor.glb',scene='CabinDoor',plan=False,
               images=[HERE.parent/'Loft/T_Loft_Grain.png'], bindings=dict.fromkeys(ATLAS,0))

if __name__=='__main__': make()

