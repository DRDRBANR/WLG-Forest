"""Hand-hewn spruce lodge. Local centimetres in UE axes, front faces +X."""
from pathlib import Path
from math import sin, cos, pi, tau, atan, degrees, sqrt
import random, sys
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'Loft'))
from geometry import Model, ATLAS, SURFACE, unit
import interior
import cabin_decor as decor

QA=HERE.parents[1]/'Local/CabinQA'
rng=random.Random(3107)
SURFACE.update({
    # Keep the original embers and porch berries independent of the loft neon.
    'Crimson':('f84226',.28,0,(1.,.075,.012)),
    'Rafter':('d9cbb9',.64),
    'Mantle':('fff0be',.41,0,(1.,.56,.19),4.6),
    'Cinder':('ff8130',.72,0,(1.,.129,.018),3.7),
    'Floor':('ffffff',.72), 'Rug':('ffffff',.94), 'DoorPlank':('e2d7c6',.63),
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
    # A short window return should not squeeze a whole tree into one metre.
    span=min(.94,np.linalg.norm(b-a)/975.)
    s=rng.uniform(.02,.98-span)
    j=rng.uniform(.01,.53)
    for k in range(5):
        ctr=a+(b-a)*k/4
        for i in range(n+1):
            t=tau*i/n
            rad=r*(1+.024*sin(t*3+phase)+.013*sin(t*5+phase+.3*k)+.009*cos(3*k+t))
            verts.append(ctr+rad*(cos(t)*w+sin(t)*v))
            uv.append((s+span*k/4,j+.45*i/n))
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
    decor.floor(m,rng)
    interior.advance_grain(m,80)  # Keep the timber on the unaffected props.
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
    # The moving front door is owned by the game. Keep the sill and frame.
    interior.advance_grain(m,20)
    for d in (-1,1):
        window(m,(420,217*d),True,124)
        window(m,(60,d*355),False,210)

def window(m,pos,front,width):
    x,y=pos
    half=width*.5
    d=1 if front or y>0 else -1
    def point(l,t,z):
        return (x+d*t,y+l,z) if front else (x+l,y+d*t,z)
    def box(mat,l,t,z,w,h,b,bevel=.22):
        m.box(mat,point(l,t,z),(h,w,b) if front else (w,h,b),bevel)

    # Keep the glass, mullions and sill in the original order for the grain
    # atlas and the six window interactions. Butt the jambs into the rails.
    for q in (-1,1):
        box('Walnut',q*half,0,156.5,12,38.8,108.6,.56)
    for z in (97,216):
        box('Walnut',0,0,z,width+15,39,11,.58)
    box('Oak',0,2,96,width+32,54,6,.45)
    box('Pane',0,0,156,width-8,.55,113,0)
    for i in range(1,2 if front else 4):
        box('Walnut',width*(i/(2 if front else 4)-.5),0,156,4.3,9,119)
    box('Walnut',0,0,165,width,8,4.3)
    for z in (104,210): box('Frost',0,1,z,width-10,2,3)

    grain=m.rng.getstate()
    def relief(mat,verts,faces,smooth=False):
        # Local axes run along the glass, out of the cabin, then up.
        if front or d<0: faces=[f[::-1] for f in faces]
        m.mesh(mat,[point(*v) for v in verts],faces,smooth)
    def sweep(mat,rings,smooth=False):
        n=len(rings[0])
        last=(len(rings)-1)*n
        faces=[(i+j,i+(j+1)%n,i+n+(j+1)%n,i+n+j)
               for i in range(0,last,n) for j in range(n)]
        faces.extend([tuple(reversed(range(n))),tuple(range(last,last+n))])
        relief(mat,[p for ring in rings for p in ring],faces,smooth)
    def board(mat,profile,back,face,b):
        # Saw the silhouette through the board, then plane both front edges.
        sweep(mat,[[(l,back,lo),(l,face-b,lo),(l,face,lo+b),
                    (l,face,hi-b),(l,face-b,hi),(l,back,hi)] for l,lo,hi in profile])
    def petal(mat,l,t,z,a,length,rise,thick):
        # Four shallow chisel facets meet on a ridge, embedded in the paint.
        u,v=cos(a),sin(a)
        p=[(l+u*i-v*j,t,z+v*i+u*j) for i,j in
           ((length,0),(0,-rise),(-length,0),(0,rise))]
        p.append((l+.14*u*length,t+thick,z+.14*v*length))
        f=[(i,(i+1)%4,4) for i in range(4)]+[(3,2,1,0)]
        relief(mat,p,f if thick>0 else [face[::-1] for face in f])
    def rose(t,z,r,side):
        for i in range(8):
            a=i*pi/4
            k=r*(.78 if i%2 else 1.)
            petal('Sapwood' if i%2 else 'Cream',.58*k*cos(a),t,z+.58*k*sin(a),
                  a,k*.46,k*.19,side*.19*r)
        m.tube('Brass',point(0,t,z),point(0,t+side*.17*r,z),r*.155,8)

    # Scalloped brow and a narrower, undercut apron. The centre and corner
    # carvings keep their scale on the wider side windows.
    edge=half+15
    arc=[(0,236.),(6,234.7),(14,230.1),(24,226.6),(.6*edge,224.1),
         (edge-21,225.7),(edge-12,228.),(edge-7,226.3),(edge,224.8)]
    arc=[(-l,z) for l,z in arc[:0:-1]]+arc
    board('Walnut',[(l,209.6,h) for l,h in arc],14.1,23.2,.72)
    board('Sash',[(l,211.5,h-2.3) for l,h in arc[1:-1]],23.,24.1,.24)
    board('Oak',[(l,h-.85,h+1.55) for l,h in arc],13.8,27.3,.51)
    rose(24.,221.4,8.25,1)
    foot=[(0,81.7),(9,85.6),(23,87.6),(.58*edge,86.8),
          (half-10,83.5),(half-5,79.8),(half+1,75.2),(half+6,81.2),(half+9,89.)]
    foot=[(-l,z) for l,z in foot[:0:-1]]+foot
    board('Rafter',[(l,h,93.65) for l,h in foot],14.,21.,.55)
    box('Sash',0,21.1,91.4,width+15,2.1,2.9,.51)
    for q in (-1,1):
        l=q*(half+1.)
        box('Oak',l,19.5,154.3,18,6.6,110.8,.66)
        box('Sash',l,23.1,154.4,12.6,2.,108.6,.47)
        box('Sapwood',l+q*7.5,22.94,154.5,1.28,1.52,108.,.38)
        # A restrained spruce sprig on each stile, with a matching drop below.
        petal('Sapwood',l,24.,147.,pi*.5,36.,1.16,1.12)
        for k in range(3):
            for s in (-1,1):
                petal('Cream',l+2.67*s,24.,173.+6.2*k,pi*.5-.51*s,4.6,1.3,1.08)
        petal('Sapwood',l,24.,192.,pi*.5,6.2,1.7,1.14)
        petal('Sash',l,20.8,84.,pi*.5,6.6,3.8,1.55)
        for z in (106.,203.):
            m.tube('Brass',point(l,23.9,z),point(l,24.8,z),1.18,8)
        for k in range(2 if front else 3):
            petal('Sapwood',q*(19.+13*k),24.,219.1-.85*k,-.10*q,6.55,1.22,1.)
        # The room side has an unpainted reveal with a narrow green bead.
        box('Oak',l,-18.95,156.,13.,5.3,108.,.69)
        box('Sash',l-q*3.1,-21.6,156.,1.65,1.56,106.9,.34)
    box('Oak',0,-19.2,216.,width+20,5.9,12.4,.74)
    box('Sash',0,-22.3,216.,width+16,1.8,8.4,.44)
    rose(-23.1,216.,3.85,-1)
    m.rng.setstate(grain)  # No change to subsequent timber or furniture UVs.

    # A thin, uneven drift follows the high side of the moulding. Split the
    # lower patch around the porch rail; leave some of the oak sill exposed.
    def snow(a,b,top,depth):
        rings=[]
        cuts=set(np.linspace(a,b,13))
        if top: cuts.update(l for l,_ in arc if a<l<b)
        for l in sorted(cuts):
            u=(l-a)/(b-a)
            w=.08+.92*sin(pi*u)**.43
            h=depth*w*(.91+.12*sin(7*u+y)+.07*cos(.17*l))
            z=float(np.interp(l,*zip(*arc)))+1.22 if top else 98.72
            t=(22.4 if top else 24.)+.43*sin(.2*l+y)
            rings.append([(l,t+w*j,z+h*k) for j,k in
                          ((-6.,-.08),(5.,-.08),(6.,.27),(4.1,.81),(.5,1.),(-4.,.78),(-6.5,.32))])
        sweep('Powder',rings,True)
    snow(-edge+3.,edge-2.,True,3.1 if front else 4.5)
    if front:
        sign=1 if y>0 else -1
        for a,b in ((-half+4,21.),(41.,half-3)):
            snow(*sorted((a*sign,b*sign)),False,3.12)
    else:
        snow(-half+5.,half-8.,False,3.4)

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
    decor.lantern(m,x,y,z-15.,suspended=True)


def porch(m):
    B,T=m.box,m.tube
    B('Walnut',(500,0,-12),(160,544,20))
    for i in range(9): B('Rafter',(445.5+16*i,0,-1.9),(15.9,548,3.8),.36)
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
    import cabin_garland
    cabin_garland.garland(m)
    interior.advance_grain(m,2)  # Former porch skids.

def split_grain(model):
    # The walking door and computer use engine cubes with full 0..1 UVs.
    # Convert the shell and WC leaf to the very same single-species maps.
    # The engraved jamb, notched crescent and upholstery keep the atlas.
    for (_,mat),parts in model.parts.items():
        if mat in ('Oak','Walnut','Rafter'):
            for vertices,_ in parts:
                vertices[:,6:8]=2.*vertices[:,6:8]-ATLAS[mat]
                if not ((vertices[:,6:8]>=0.) & (vertices[:,6:8]<=1.)).all():
                    raise ValueError('Cabin grain outside swatch: '+mat)


def make():
    m=Model()
    for name,fn in [('Log_shell',walls),('Pitched_roof',roof),('Porch',porch),('Interior',interior.make)]:
        m.layer=name
        fn(m)
    from PIL import Image
    from tempfile import TemporaryDirectory
    QA.mkdir(exist_ok=True,parents=True)
    grain=HERE.parent/'Loft/T_Loft_Grain.png'
    leaf=Model()
    interior.door(leaf)
    # The upper logs get shorter in steps under a straight roof. A solid
    # infill buried inside the rear gable closes the sawtooth gaps.
    m.layer='Log_shell'
    contour=[(-346,284),(346,284),(346,290),(0,417),(-346,290)]
    points=[(x,y,z) for x in (-420,-424) for y,z in contour]
    faces=[(0,1,2,3,4),(9,8,7,6,5)]
    for i in range(5):
        j=(i+1)%5
        faces.append((i,i+5,j+5,j))
    m.mesh('Walnut',points,faces,False)
    split_grain(m)
    split_grain(leaf)
    with TemporaryDirectory(dir=QA) as scratch:
        oak,walnut=(Path(scratch)/('T_Cabin_'+key+'.png') for key in ('Oak','Walnut'))
        with Image.open(grain) as atlas:
            w,h=atlas.width//2,atlas.height//2
            for key,output in (('Oak',oak),('Walnut',walnut)):
                i,j=ATLAS[key]
                # Drop the old atlas gutters, including neighbouring texels.
                atlas.crop((i*w+5,j*h+5,(i+1)*w-5,(j+1)*h-5)).save(output)
        params=dict(scene='Cabin',plan=False,
                    images=[HERE/'T_Cabin_Timber.png',grain,HERE/'T_Cabin_Floor.png',oak,walnut],
                    bindings={'Timber':0,'DoorPlank':1,'Floor':2,'Rug':2,'Saddle':1,
                              'Honey':1,'Oak':3,'Rafter':3,'Walnut':4},glass='Pane')
        m.write(HERE/'SM_WLG_Cabin.glb',**params)
        m.write(QA/'Layers.glb',layered=True,**params)
        leaf.write(HERE/'SM_WLG_CabinDoor.glb',scene='CabinDoor',plan=False,
                   images=[grain,walnut],bindings={'DoorPlank':0,'Walnut':1})

if __name__=='__main__': make()
