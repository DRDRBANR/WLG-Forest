"""WLG • Blue Hour. Sculpted character profiles use millimetres. Follows the sled's +X heading."""
from base import *
import numpy as np
from math import sin, cos, pi

def _m(*v):
    return np.asarray(v,float)*.001

def _b(c,p,r,n=14,k=8):
    ball(c,_m(*p),_m(*r),n,k)

def _line(c,path,r,n=7,basis=None):
    tube(c,np.array(path,float)*.001,np.asarray(r)*.001,n,basis=basis)

def _skin(c,profiles,sides=22,inter=2,axes=None,basepos=(0,0,0)):
    """Offset elliptical sections. Rows are (h, offsetU, offsetV, radiusU, radiusV).
    Tangents run along sections and meridians. The local frame can be mirrored."""
    frame=np.eye(3) if axes is None else np.array(axes)
    p=spline(profiles,inter) if inter>1 else vec(profiles)
    h,u,v,U,V=(i[:,None] for i in p.T)
    U=U.clip(.03);V=V.clip(.03)
    t=np.linspace(0,2*pi,sides+1)[None,:]
    cm,sm=np.cos(t),np.sin(t)
    h=np.broadcast_to(h,(len(p),sides+1))
    w=np.stack([u+U*cm,v+V*sm,h],axis=2)
    d=np.stack([-U*sm,V*cm,0*h],axis=2)
    N=unit(np.cross(d,np.gradient(w,axis=0)))@frame
    W=((w@frame)+vec(basepos))*.001
    a,b=np.meshgrid(np.linspace(0,1,sides+1),np.linspace(0,1,len(p)))
    grid(c,W,N,np.stack([a,b],-1))
    for j,k in [(0,-1),(-1,1)]:
        cap=W[j,:-1]
        disk(c,cap.mean(axis=0),cap,frame[2]*k)

def _eye(o,r):
    x,y,z=o
    _b(ink,o,(r,r,r*1.14),16,10)
    _b(milk,(x+.784*r,y-.26*r,z+.55*r),(.26*r,)*3,8,6)
    _b(milk,(x+.866*r,y+.36*r,z-.32*r),(.104*r,)*3,6,4)

def _almond(c,a,b,width,depth,flat=Y,n=10):
    v=unit(vec(b)-a)
    u=unit(np.cross(flat,v))
    w=np.cross(v,u)
    h=np.linalg.norm(vec(b)-a)
    f=[(s*h,0,0,width*t,depth*t) for s,t in ((0,.12),(.14,.83),(.33,1),(.62,.86),(.87,.52),(1,.05))]
    _skin(c,f,n,1,(u,w,v),a)

def _cloth(c,path,r,n=20):
    _skin(c,[(a,x,0,w,h) for a,x,w,h in path],n,1)

ink=mat('Fa_Ink','19162b',0,.19)
milk=mat('Fa_Milk','fff4d8',0,.67)
scarlet=mat('Fa_Wool','ba2d39',0,.8)
merlot=mat('Fa_Rib','792037',0,.74)
cadet=mat('Fa_Cadet','155266',0,.69)
emerald=mat('Fa_Mallard','09685f',.09,.39)
thyme=mat('Fa_Thyme','1b484e',.07,.42)
berry=mat('Fa_Berry','d45847',0,.57)
bill=mat('Fa_Mandarin','ffa928',0,.39)
apricot=mat('Fa_Apricot','dc6e26',0,.47)
cocoa=mat('Fa_Sable','724234',0,.73)
ecru=mat('Fa_Chest','dbc39f',0,.72)
truffle=mat('Fa_Truffle','836e66',0,.74)
ash=mat('Fa_Fold','b39c82',0,.75)
lapis=mat('Fa_Lapis','274f91',.13,.37)

def Duck():
    import plumage as plum
    bill,apricot=plum.bill,plum.foot
    new('Root')
    # Body is a plum-like series of offset rings, rising to meet the neck.
    _skin(plum.flank,[(45,-9,0,18,18),(48,-18,0,62,54),(62,-26,0,106,82),
        (94,-31,0,148,104),(133,-28,0,165,108),(164,-22,0,156,101),
        (196,1,0,115,89),(210,17,0,85,76),(233,48,0,53,48)],40)
    _skin(plum.chest,[(74,74,0,20,20),(82,84,0,27,51),(113,78,0,57,79),
        (149,75,0,66,92),(182,63,0,65,88),(219,54,0,57,72),
        (250,55,0,47,51)],32)
    plum.down("Root",(5.,2.))
    plum.tail()
    for s,k in ((1,'L'),(-1,'R')):
        new('Foot_'+k,_m(4,s*45,60),'Root')
        _line(apricot,[(3,s*45,65),(0,s*47,28),(10,s*48,12)],[14,11,13],10)
        _skin(apricot,[(-17,0,7,3,2),(-9,0,9,13,7),(15,0,8,17,7.8),
             (39,0,7,26,6.48),(68,0,6,34,5),(75,0,6,29,4),(77,0,6,18,1)],14,2,(Y,Z,X),(0,s*48,0))
        for j in range(-1,2):
            pts=[(11,s*48+j*4,11),(26,s*48+j*14,10),(73,s*48+j*32,7),(86-6*abs(j),s*48+j*34,9)]
            _line(bill,pts,[5,6,6,4],7,Z)
            _b(bill,pts[-1],(5,4,4),8,4)
        # Wing rolls outwards for the aerial scene. Scalloped primaries and the blue speculum turn with it.
        wing='Wing_'+k
        new(wing,_m(36,s*85,184),'Root')
        _skin(plum.broad,[(53,-93,116,7,4),(70,-76,117,43,14),(101,-45,113,88,23),
             (133,-34,106,110,29),(167,-17,93,91,28),(191,3,83,60,21),
             (200,8,82,15,7)],18,2,(X,s*Y,Z))
        plum.down(wing,(3.,1.5))
        plum.wing(s)
        if s<0: hook('Net',_m(-95,-147,69),wing)
        spin(wing,X,[(0,0),(.72,s*6),(.98,0),(1.2,s*49),(1.47,s*75),(1.86,s*76),(2.28,s*12),(2.48,0)])
    import wool
    wool.scarf()
    # Chief inspector of ducks, knitted bobble hat and detachable beak.
    new('Head',_m(58,0,229),'Root')
    _skin(plum.crown,[(205,55,0,31,38),(217,57,0,62,67),(242,68,0,83,86),
           (277,69,0,86,88),(311,68,0,80,81),(334,63,0,61,65),
           (349,61,0,27,30),(351,61,0,5,5)],40)
    plum.down("Head",(6.,3.9))
    for s in (-1,1):
        _b(thyme,(129,s*56,275),(16,16,19),16,8)
        _eye((135,s*56,275),15)
        _line(thyme,[(129,s*44,296),(122,s*53,300),(115,s*63,299)],[1.6,3,1.2],7)
        for j in range(2):
            _line(mat('Plume_Cheek','d97a55',0,.91),
                [(132-j*6,s*(60+j*5),255-j),(126-j*6,s*(66+j*5),253-j),(118-j*6,s*(71+j*5),249-j)],[.27,1.86,.19],8)
    _skin(bill,[(123,0,254,26,8),(139,0,253,45,17),(154,0,250,45,13),
              (181,0,248,43,9),(205,0,247,45,7),(216,0,247,34,6),
              (221,0,248,17,5),(222,0,248,3,2)],24,2,(Y,Z,X))
    for s in (-1,1):
        _b(cocoa,(161,s*17,259.5),(6,2.5,2.4),10,6)
    hook('Bill',_m(219,0,241),'Head')
    new('Jaw',_m(135,0,241),'Head')
    _b(ink,(176,0,241),(42.5,43,3),22,6)
    _skin(apricot,[(129,0,240,23,4),(145,0,237,42,6),(176,0,236,40,8),
                (201,0,237,39,6),(212,0,239,29,4),(219,0,240,9,1)],20,2,(Y,Z,X))
    spin('Jaw',Y,[(0,0),(.42,0),(.52,22),(.67,0),(.75,15),(.93,0),(2.48,0)])
    spin('Head',Z,[(0,0),(.34,-13),(.65,-11),(.95,14),(1.24,14),(1.7,-8),(2.48,0)])
    wool.hat()

# Hues remain identifiable even when bloom is disabled.
honey=mat('Fa_Sun','ffb334',0,.42,'',(.82,.22,.02))
lemon=mat('Fa_Silk','fff9b4',0,.49,'',(.69,.46,.13))
lilac=mat('Fa_Moon','9860f4',0,.42,'',(.30,.09,.91))
iris=mat('Fa_Iris','ffe3ff',0,.48,'',(.39,.24,.64))
ruby=mat('Fa_Bad','ff2838',0,.4,'',(.70,.016,.028))
rose=mat('Fa_Fire','ff9c6e',0,.47,'',(.6,.11,.08))

from glints import Ember1001,EmberGold,EmberViolet,BotRed

smoke=mat('Fa_Smoke','445274',0,.8)
shadow=mat('Fa_Shadow','293554',0,.72)
pinknose=mat('Fa_Nose','ea8c8d',0,.52)
amber=mat('Fa_Eye','ffbd53',.03,.19)
brass=mat('Fa_Bell','f1b650',.74,.22)

def _cat_lock(col,points,width,depth,normal):
    """A low rounded lock following the surface, tapered at the free end."""
    centres=spline(points,3)
    v=unit(np.gradient(centres,axis=0))
    u=unit(np.cross(vec(normal),v))
    w=np.cross(v,u)
    f=np.linspace(0,1,len(v))
    weight=np.interp(f,[0,.16,.34,.64,.87,1],[.12,.79,1.,.61,.21,.023])
    a=np.linspace(0,2*pi,10)[None,:,None]
    coat=u[:,None]*np.cos(a)*width+w[:,None]*np.sin(a)*depth
    p=centres[:,None]+coat*weight[:,None,None]
    n=unit(np.cross(np.gradient(p,axis=1),np.gradient(p,axis=0)))
    uv=np.stack(np.meshgrid(np.linspace(0,1,10),f),axis=-1)
    grid(col,p*.001,n,uv)
    for i,sign in ((0,-1),(-1,1)):
        disk(col,centres[i]*.001,p[i,:-1]*.001,v[i]*sign)


def _cat_curve(col,points,r,n=6):
    p=spline(points,3)
    _line(col,p,np.interp(np.linspace(0,1,len(p)),np.linspace(0,1,len(r)),r),n)


def _cat_eye(s):
    # The outer corner rises slightly. Tapering each end of the iris keeps
    # the gold rim visible below the pupil even from the sofa camera.
    def lens(col,x,width,height,depth,pinch,offset=0):
        a,b=np.meshgrid(np.linspace(0,2*pi,25),np.linspace(-pi/2,pi/2,13))
        y=width*np.cos(b)*np.sin(a)+offset
        z=height*np.sin(b)*(1-pinch*(y/width)**2)+s*.115*y
        q=x+depth*np.cos(b)*np.cos(a)-s*.19*y
        p=np.stack([q,s*48+y,284+z],axis=-1)
        n=unit(np.cross(np.gradient(p,axis=1),np.gradient(p,axis=0)))
        n[0]=[0,s*.115,-1]
        n[-1]=[0,-s*.115,1]
        n[:,0]=n[:,-1]=unit(n[:,0]+n[:,-1])
        grid(col,p*.001,n,np.stack([a/(2*pi),b/pi+.5],-1))
    lens(shadow,117,25.4,25.8,18,.27)
    lens(amber,119,22.4,23.2,18,.21)
    lens(ink,130,11.9,18.3,10.5,.04,-1.2*s)
    _cat_curve(ink,[(125,s*27,288),(129,s*35,301),(126,s*49,307),
                    (122,s*63,303),(114,s*75,293)],[.48,1.4,1.67,1.5,.25])
    # Seat all three catchlights on the curved pupil, even in profile.
    for y,z,r in ((-4.5,10,4.43),(4.5,-5.5,1.94),(-8.,4.7,1.06)):
        u=(y+1.2*s)/11.9
        v=(z-s*.115*y)/(18.3*(1-.04*(y/11.9)**2))
        x=130+10.5*math.sqrt(1-u*u-v*v)-s*.19*y
        _b(milk,(x,48*s+y,284+z),(r*.82,r,r),12 if r>2 else 8,8 if r>2 else 5)


def Cat():
    # The crown at z=356 is Irina's contact surface in the winter finale.
    # Preserve the paw plane, joint pivots and original eight material slots.
    new('Root')
    _skin(smoke,[(0,-28,0,70,69),(21,-36,0,92,98),(69,-39,0,101,103),
                 (141,-21,0,90,90),(210,1,0,70,77),(257,23,0,59,68)],34)
    _skin(milk,[(71,31,0,21,32),(118,43,0,42,49),(177,55,0,43,62),
               (212,57,0,40,64),(262,55,0,21,46)],28)
    for s in (-1,1):
        _b(smoke,(-51,64*s,61),(77,51,60),22,12)
        _b(milk,(2,s*82,18),(52,28,18),18,10)
        _skin(smoke,[(20,70,44*s,18,18),(37,67,43*s,23,21),(114,48,44*s,27,24),
            (169,33,44*s,33,27),(189,29,42*s,18,16),(197,21,40*s,5,4)],20)
        _b(milk,(79,s*45,18),(37,24,18),20,12)
        for i in (-1,0,1):
            _b(milk,(105,45*s+i*12.7,12.5),(15-abs(i)*2,9,10.9),14,8)
            _b(milk,(39-abs(i)*2,82*s+i*12,12),(15,10,10.4),12,7)
        for i in (-1,1):
            u=45*s+6.4*i
            _cat_curve(smoke,[(115,u,8),(116,u,13),(113,u,18),(110,u,20)],[.21,.66,.61,.12],5)
        _cat_lock(milk,[(60,s*36,199),(77,s*50,181),(76,s*57,166),(71,s*64,142)],11,6,X)
        _cat_lock(milk,[(74,s*22,188),(87,s*27,157),(82,s*33,129),(73,s*40,105)],12,5.5,X)
        _cat_lock(milk,[(79,s*7,171),(89,s*16,139),(81,s*16,113),(74,s*18,91)],10.5,4.5,X)
        _cat_lock(smoke,[(-71,s*78,109),(-77,s*105,86),(-68,s*116,64)],10,4,Y)
        _cat_lock(smoke,[(17,s*56,183),(7,s*81,154),(-9,s*94,130)],12,5,Y)
    _cat_lock(milk,[(80,0,168),(87,0,130),(75,0,104),(63,1,74)],10.,4.4,X)
    _cloth(scarlet,[(201,14,76,73),(212,14,84,78),(223,14,81,75),(227,17,68,71)],30,40)
    for z,rx,ry in ((206,80.,76.),(219,82.5,77.)):
        _line(scarlet,[(14+rx*cos(a),ry*sin(a),z) for a in np.linspace(0,2*pi,41)],1.35,6,Z)
    new('Bell',_m(99,0,214),'Root')
    ring(brass,_m(100,0,205),Y,.009,.002,20,7)
    _b(brass,(109,0,187),(17,17,17),20,12)
    ring(brass,_m(109,0,187),Z,.017,.002,24,7)
    ring(brass,_m(109,0,191),Z,.0165,.00075,24,5)
    _cat_curve(ink,[(125,0,183),(124,0,179),(120,0,174),(112,0,170)],[1.2,1.15,.85,.58])
    _b(ink,(124.8,0,181.6),(1.65,2.1,2.2),9,6)
    spin('Bell',X,[(0,0),(.52,7),(.94,-9),(1.24,4),(1.69,0),(2.4,0)])
    new('Tail',_m(-81,-72,72),'Root')
    tail=spline([(-82,-72,72),(-128,-96,39),(-71,-145,28),(22,-146,28),(94,-132,34),(122,-103,57),(114,-81,76)],3)
    radii=np.array([18,20,22,23,24,24,25,26,26,26,26,26,25,24,23,22,20,17,11])
    # Preserve the striped tail silhouette and its white, upturned brush.
    _line(smoke,tail,radii,24,Z)
    surf=M['Tail'][smoke].pop(0)
    cap=M['Tail'][smoke].pop()
    for i,j,c in ((0,6,smoke),(6,8,shadow),(8,10,smoke),(10,12,shadow),(12,14,smoke),(14,18,milk)):
        M['Tail'].setdefault(c,[]).append(surf[i*48:j*48])
    M['Tail'][milk].append(cap)
    _b(milk,tail[-1],(12,12,12),14,8)
    for i in (-1,0,1):
        _cat_lock(milk,[(126,-117,50+i*7),(135,-101+i*5,62+i*6),(124,-79+i*5,79+i*9)],7,5,X)
    spin('Tail',Z,[(0,0),(.62,-12),(1.4,-5),(1.77,-7),(2.4,0)])
    new('Head',_m(17,0,226),'Root')
    _skin(smoke,[(212,51,0,31,38),(223,46,0,73,83),(251,48,0,86,109),(282,44,0,90,107),
            (315,38,0,87,98),(343,31,0,67,75),(355,28,0,31,35),(356,29,0,6,5)],40)
    _skin(milk,[(213,85,0,17,24),(222,99,0,29,49),(243,109,0,34,58),
         (271,121,0,18,22),(295,127,0,8,11),(321,119,0,3,2)],24)
    for s in (-1,1):
        for i in range(3):
            _cat_lock(smoke,[(55,s*77,289-i*14),(56,s*103,281-i*15),
                             (46,s*(116+i),273-i*19),(31,s*(127-i*2),271-i*25)],16,13,X)
        _cat_lock(smoke,[(93,s*59,271),(92,s*80,250),(80,s*93,230),(70,s*91,217)],17,10,X)
        _cat_lock(milk,[(115,s*32,248),(119,s*52,239),(104,s*70,220)],11,7,X)
        _cat_eye(s)
        _b(milk,(126,s*26,245),(26,31,24),22,12)
        _cat_curve(ink,[(148,0,248),(149,s*4,239),(149,s*13,236),(150,s*18,240)],[1.3,1.6,1.5,.68])
        for z,dy in ((249,32),(242,36),(246,43)):
            x=126+26*math.sqrt(1-((dy-26)/31)**2-((z-245)/24)**2)
            _b(shadow,(x,s*dy,z),(.86,1.10,1.03),8,5)
        for j in range(4):
            q=j-1.5
            _cat_curve(milk,[(146,s*(38+j*1.6),244+j*2),(146,s*67,247+4*q),
                (138,s*104,246+12*q),(122,s*(134.9707-3*j),241+18*q)],[1.01,.91,.7,.21],6)
        for j in range(2):
            _cat_curve(shadow,[(65,23*s+j*31*s,345-j*8),(92-j*9,s*(21+j*33),336-j*6),
                (108-j*7,s*(15+j*30),317-j*5)],[7,7,1.25],8)
            _cat_curve(milk,[(96,s*(51+j*5),315),(93,s*(68+j*7),329),(86,s*(81+j*8),344-j*6)],[.7,.53,.13],5)
    _skin(pinknose,[(246,149,0,2,2),(254,149,0,7,11),(259,149,0,6,13),(262,148,0,2,8)],20)
    for s in (-1,1):
        _b(ink,(154.62,s*6.3,255.7),(.71,1.8,1.15),8,5)
    spin('Head',Z,[(0,0),(.5,11),(1.08,9),(1.58,-18),(2,-12),(2.4,0)])
    for s,k in ((1,'L'),(-1,'R')):
        ear='Ear_'+k
        new(ear,_m(31,s*66,316),'Head')
        _skin(smoke,[(297,33,67*s,27,33),(320,33,66*s,34,37),(346,29,76*s,26,27),
             (373,24,86*s,16,16),(391,19,96*s,7,6),(394,18,96*s,2,2)],24)
        _skin(pinknose,[(321,60,74*s,7,19),(335,55,78*s,9,20),
            (364,41,86*s,6,12),(383,29,93*s,3,2)],18)
        _cat_lock(smoke,[(52,92*s,318),(53,95*s,335),(46,99*s,352),(30,99*s,378)],5,4,X)
        for j in range(3):
            _cat_lock(smoke,[(58,(64+j*7)*s,315),(66-j,(65+j*7)*s,326),
                            (59-j,(74+j*6)*s,345-j*3)],3.8,2.2,X)
        q=.52 if s==1 else 1.15
        spin(ear,X,[(0,0),(q,0),(q+.08,-19*s),(q+.2,3*s),(q+.33,0),(2.4,0)])

loden=mat('Fa_Loden','315047',0,.86)
felt=mat('Fa_Felt','193538',0,.84)
mink=mat('Fa_Mink','513233',0,.66)
oat=mat('Fa_Oat','af6436',0,.74)
skin=mat('Fa_Skin','df966a',0,.64)
peach=mat('Fa_Peach','cb705a',0,.66)
sage=mat('Fa_Sage','c1c4b8',0,.82)
def _track(o,r):
    a=vec(o)
    axle(felt,a*.001,X,r*.001,.013,24)
    ring(brass,(a+X*7)*.001,X,.001*r,.003,24,5)
    for i in [-1,0,1]:
        _line(bill,[a+(9,0,-r*.34),a+(10,r*i*.5,r*(.58-.18*abs(i)))],[r*.14,r*.088],7)
    _b(bill,a+(9,0,-r*.24),(6,.33*r,.26*r),12,6)

def Ranger():
    # A pear-shaped winter silhouette. Sturdy felt boots and roomy quilted trousers.
    new('Root')
    _cloth(oat,[(551,0,199,264),(569,-4,227,283),(685,0,240,290),(893,9,228,267),
         (990,6,219,261),(1127,2,225,279),(1212,0,209,273),(1271,0,169,244),(1317,-9,127,141)],32)
    _cloth(ecru,[(534,-3,210,270),(539,-3,229,286),(570,-3,235,290),(594,-2,230,286),(611,-2,217,275)],32)
    _cloth(mink,[(806,4,228,274),(812,5,243,284),(896,7,238,277),(901,5,225,271)],32)
    box(brass,_m(252,0,850),_m(22,122,85),.009)
    box(mink,_m(260,0,850),_m(13,88,57),.004)
    box(brass,_m(266,28,850),_m(11,60,14),.003)
    _line(mink,[(233,0,600),(235,0,780),(230,0,959),(230,0,1130),(201,0,1232)],19,10)
    for z in [685,770,969,1063,1158]:
        box(cocoa,_m(239,0,z),_m(18,124,23),.007)
        axle(brass,_m(248,-48,z),X,.017,.017,10)
    for s,k in ((1,'L'),(-1,'R')):
        heading=unit(vec((1,.47*s,0)))
        tangent=np.cross(Z,heading)
        center=vec((198,142*s,706))
        box(cocoa,center*.001,_m(50,134,144),.021,[heading,tangent,Z])
        box(truffle,(center+Z*45+heading*16)*.001,_m(35,146,69),.014,[heading,tangent,Z])
        _b(brass,center+Z*34+heading*34,(12,13,13),10,6)
    _track((218,-119,1117),58)
    # Sherpa collar and scarf
    _cloth(ecru,[(1176,0,170,213),(1220,0,221,279),(1293,-21,216,269),(1341,-33,191,223),(1348,-29,135,161)],28)
    for j in range(18):
        t=2*pi*j/18
        _b(milk,(-14+177*cos(t),224*sin(t),1270-21*cos(t)),(65,67,66+5*sin(5*t)),10,6)
    _cloth(merlot,[(1253,0,152,145),(1288,3,200,192),(1343,4,187,190),(1384,0,152,153)],24)
    for s,k in ((1,'L'),(-1,'R')):
        new('Boot_'+k,_m(0,132*s,568),'Root')
        _skin(loden,[(247,0,131*s,85,80),(354,19,128*s,111,105),(399,25,129*s,124,113),
                (473,8,128*s,120,119),(621,0,125*s,113,115)],18)
        _skin(mink,[(70,0,138*s,105,95),(109,-12,138*s,100,92),(199,-18,136*s,92,90),
                (283,3,131*s,123,119),(329,8,131*s,122,114)],18)
        _skin(cocoa,[(273,3,131*s,125,124),(328,8,131*s,131,123),(341,8,131*s,115,112)],18)
        _skin(ecru,[(331,7,131*s,121,119),(349,9,131*s,128,121),(366,13,131*s,113,109)],18)
        _skin(mink,[(26,43,143*s,160,103),(77,45,143*s,166,106),(105,35,143*s,159,99),
                  (131,12,142*s,114,94),(153,-10,141*s,80,89)],20)
        _skin(ink,[(0,42,143*s,159,99),(9,45,143*s,174,109),(42,45,143*s,174,109),
                   (51,45,143*s,161,103)],22)
        box(brass,_m(132,132*s,305),_m(13,52,43),.005)
        box(mink,_m(138,132*s,305),_m(9,34,27),.003)
        arm='Arm_'+k
        new(arm,_m(0,243*s,1170),'Root')
        _b(oat,(0,260*s,1144),(132,121,139),14,9)
        elbow=vec((48,342*s,905))
        hand=vec((336,315*s,920)) if s<0 else vec((112,341*s,615))
        _line(oat,[(0,262*s,1160),(17,314*s,1068),elbow],[118,126,97],16,Y)
        _b(oat,elbow,(110,103,109),14,8)
        d=unit(hand-elbow)
        _line(oat,[elbow,elbow+84*d,hand-72*d,hand-35*d],[96,110,101,83],16,Y)
        _line(ecru,[hand-117*d,hand-103*d,hand-42*d,hand-26*d],[99,116,117,95],16,Y)
        _line(felt,[hand-44*d,hand,hand+55*d,hand+99*d,hand+113*d],[68,80,77,52,16],14,Y)
        _b(loden,hand+(22,-54*s,28),(55,44,41),12,7)
        if s<0:
            hook('Call',_m(365,-309,982),arm)
            spin(arm,Y,[(0,0),(.46,-6),(.98,-37),(1.72,-35),(2.02,-39),(2.76,0)])
        else:
            spin(arm,Y,[(0,0),(1.27,5),(2.76,0)])
    new('Head',_m(8,0,1328),'Root')
    _skin(skin,[(1285,50,0,66,79),(1350,43,0,119,135),(1442,35,0,139,152),
         (1520,20,0,142,146),(1595,14,0,121,123),(1648,0,0,61,72)],26)
    for s in (-1,1):
        _b(peach,(126,89*s,1428),(36,48,37),14,8)
        _b(milk,(151,60*s,1480),(25,33,31),16,10)
        _eye((170,56*s,1479),15)
        ring(brass,_m(190,64*s,1478),X,.052,.004,26,6)
        _line(brass,[(190,116*s,1479),(135,142*s,1488),(21,151*s,1499)],4,6)
        _line(sage,[(165,17*s,1527),(160,57*s,1544),(127,105*s,1530)],[14,20,8],10)
    _b(peach,(188,0,1448),(41,47,38),16,10)
    _line(brass,[(190,-13,1486),(191,0,1492),(190,13,1486)],4,7)
    new('Beard',_m(133,0,1408),'Head')
    _skin(sage,[(1090,237,0,9,12),(1143,199,0,49,61),(1214,169,0,87,104),
         (1287,140,0,117,131),(1389,98,0,114,148),(1418,92,0,80,135)],20)
    _b(ink,(211,0,1374),(17,39,29),14,8)
    for s in (-1,1):
        _line(milk,[(197,4*s,1410),(203,46*s,1400),(191,105*s,1398),(172,140*s,1426)],
            [21,38,25,5],12,Z)
        for j in range(3):
            _almond(milk,(196-15*j,(22+j*48)*s,1375),(251-12*j,s*(16+39*j),1123+58*j),40,23,X,11)
    spin('Beard',Y,[(0,0),(.39,2),(.55,-5),(.86,0),(1.41,-6),(1.66,3),(1.83,-5),(2.76,0)])
    spin('Head',Y,[(0,0),(.48,9),(1.36,-4),(1.83,6),(2.76,0)])
    new('Hat',_m(0,0,1540),'Head')
    _cloth(loden,[(1530,6,148,174),(1627,0,169,183),(1692,-21,165,173),(1740,-30,136,138),(1755,-36,77,97)],26)
    _cloth(felt,[(1541,2,164,177),(1557,2,179,187),(1654,2,186,191),(1669,1,160,177)],26)
    for s in (-1,1):
        _b(felt,(-6,s*154,1470),(102,44,137),14,8)
        _b(loden,(-8,s*183,1478),(86,26,120),14,8)
        _line(mink,[(-15,s*191,1384),(46,s*178,1321)],[14,17],8)
        _b(brass,(46,s*178,1322),(21,20,20),10,6)
    _track((189,0,1612),45)
