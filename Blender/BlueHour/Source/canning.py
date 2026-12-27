"""Blue Hour • wire-bail preserving jar, designed in mm. No external fonts."""
from base import *
from PIL import ImageFilter
_label='Jar_Paper.jpg'
_grain='Jar_Grain.png'
_metal='Jar_Steel.jpg'
_stain='Jar_Roughness.png'
def textures():
    TEX.mkdir(exist_ok=True)
    rng=np.random.default_rng(1926)
    W,H=1024,512
    def noise(u,v):
        a=Image.fromarray(rng.standard_normal((v,u)).astype('f'))
        return np.asarray(a.resize((W,H),Image.Resampling.BICUBIC))
    def save(a,k):
        Image.fromarray(np.clip(a,0,255).astype(np.uint8)).save(TEX/k,quality=94,subsampling=0)
    fine=noise(W,H)
    pulp=noise(410,334)+.52*noise(52,300)
    cloud=noise(19,10)+.4*noise(68,41)
    Y0,X0=np.indices((H,W))
    edge=np.minimum.reduce([X0,W-1-X0,Y0,H-1-Y0])
    age=np.exp(-np.maximum(0,edge-3*cloud)/18)+.09*cloud+.041*noise(76,35)
    age+=.47*np.clip(noise(160,86)-2.2,0,1)
    age+=.23*np.clip(noise(6,3)-.3,0,1)
    sheet=vec([236,224,194])+(fine*5+pulp*4)[...,None]-age[...,None]*[43,59,68]
    # Print border and handwritten block characters with pressure variation.
    density=2
    size=(W*density,H*density)
    press=Image.new('L',size,0);ink=Image.new('L',size,0)
    fillet=ImageDraw.Draw(press);pen=ImageDraw.Draw(ink)
    for offset,width in [(24,5),(36,2)]:
        x=offset;y=offset;e=W-offset;h=H-offset;bevel=26
        v=[(x+bevel,y),(e-bevel,y),(e,y+bevel),(e,h-bevel),(e-bevel,h),(x+bevel,h),(x,h-bevel),(x,y+bevel),(x+bevel,y)]
        fillet.line([(a*density,b*density) for a,b in v],fill=255,width=width*density,joint='curve')
    def mark(d,pts):
        q=spline(pts,124)*density
        for x,y,r in q:
            r=max(1,r)
            d.ellipse((x-r,y-r,x+r,y+r),fill=255)
    for side in (-1,1):
        def leaf(points):
            mark(fillet,[(W/2+side*x,y,w) for x,y,w in points])
        leaf([(62,84,2),(130,81,2),(243,67,1)])
        for k in range(6):
            x=75+24*k;y=84-k*2.3
            for side2 in (-1,1):
                leaf([(x,y,1),(x+19,y+side2*8,4.2),(x+32,y+side2*13,1)])
        leaf([(154,439,1),(234,440,2.5),(390,441,1)])
        leaf([(139,439,5),(139,440,5)])
    for i in [0,1,2]:
        x=489+i*23
        mark(fillet,[(x-7,77,1.5),(x+1,85,4),(x+7,77,1.5),(x,69,4),(x-7,77,1.5)])
    def stroke(*p):
        mark(pen,[(x+.116*(326-y),y,w) for x,y,w in p])
    # Б
    stroke((158,150,7),(151,185,14),(146,272,12),(142,354,10))
    stroke((131,158,4),(185,146,13),(249,137,8),(264,143,2))
    stroke((149,249,7),(192,224,8),(239,228,12),(258,264,13),(232,321,11),(175,351,8),(128,355,4))
    # А
    stroke((270,368,4),(288,313,11),(329,208,11),(356,143,8),(369,138,11),(386,202,12),(406,308,13),(420,354,5))
    stroke((282,283,4),(313,269,9),(383,259,8),(410,255,2))
    # Н
    stroke((470,141,6),(466,200,13),(465,294,14),(467,351,8))
    stroke((451,258,4),(487,247,10),(560,230,9),(596,232,3))
    stroke((593,126,6),(584,186,13),(581,253,12),(583,334,13),(590,346,4))
    # ка
    stroke((647,221,7),(640,274,11),(633,345,8))
    stroke((734,212,5),(703,222,11),(678,266,9),(637,282,5),(679,275,7),(719,334,11),(757,313,4))
    stroke((860,246,4),(845,219,9),(811,218,8),(775,254,10),(758,310,12),(772,338,11),(806,326,8),(844,264,6),(867,215,9),(850,289,11),(855,333,8),(898,302,2))
    stroke((146,400,2),(377,380,4),(698,374,5),(855,382,2),(717,390,1))
    # Tiny batch mark 31 XII 26 in the lower imprint.
    glyphs={'3':'abgcd','1':'bc','X':'xy','I':'i','2':'abged','6':'afegcd'}
    lines={'a':(0,0,15,0),'b':(15,0,15,14),'c':(15,14,15,28),'d':(15,28,0,28),
           'e':(0,28,0,14),'f':(0,14,0,0),'g':(0,14,15,14),'x':(0,0,15,28),'y':(15,0,0,28),'i':(7,0,7,28)}
    for k,c in enumerate('31 XII 26'):
        x=410+k*24
        for a in glyphs.get(c,''):
            r,s,t,u=lines[a];fillet.line([(x+r)*2,(425+s)*2,(x+t)*2,(425+u)*2],fill=255,width=7)
        if c==' ':fillet.ellipse((2*x+9,872,2*x+21,884),fill=255)
    for img,c,alpha in [(press,[131,59,37],.84),(ink,[31,42,53],.97)]:
        a=np.asarray(img.resize((W,H),Image.Resampling.LANCZOS)).astype(float)/255
        a*=np.clip(alpha+.04*cloud+.035*fine+.05*pulp,0,1)
        sheet=sheet*(1-a[...,None])+vec(c)*a[...,None]
    save(sheet,_label)
    # Fine pulp, slight orange peel and brushed nickel, generated at tile scale.
    W=H=256
    n=noise(W,H)
    profile=.12*noise(90,90)+.07*n+.05*noise(8,8)
    dy,dx=np.gradient(profile);norm=unit(np.stack([-dx,dy,np.ones_like(dx)],2))
    save(127.5*(1+norm),_grain)
    brush=noise(8,256)*.09+n*.047+noise(14,13)*.067
    save((1+brush[...,None])*[183,179,169],_metal)
    save(np.stack([n*0+255,205+brush*178,n*0+255],2),_stain)

def _materials():
    if any(not (TEX/f).exists() for f in (_label,_grain,_metal,_stain)):textures()
    g=mat('Jar_SodaLime','e4f5ef',0,.084)
    GLASS[g]=(.97,1.51)
    ALPHAS[g]=.12
    p=mat('Jar_Kraft','ffffff',0,.86,_label)
    NORMALS[p]=(_grain,.73)
    m=mat('Jar_Nickel','ffffff',.91,.46,_metal)
    ORM[m]=_stain
    s=mat('Jar_Seal','95432a',0,.72)
    NORMALS[s]=(_grain,.32)
    return g,p,m,s

def _turned(col,profile,n,closed=False):
    """Revolve an ordered cross section with outward normals and an inside wall."""
    pr=vec(profile)
    if closed:pr=np.vstack((pr,pr[0]))
    theta=np.linspace(-pi,pi,n+1)[None,:]
    cs=np.cos(theta);sn=np.sin(theta)
    r=pr[:,0,None];z=pr[:,1,None]
    surf=np.stack([r*cs,r*sn,z+cs*0],-1)*.001
    seg=unit(np.diff(pr,axis=0))
    lo=seg[-1] if closed else seg[0];hi=seg[0] if closed else seg[-1]
    tangent=unit(np.vstack([lo,seg])+np.vstack([seg,hi]))
    dr=tangent[:,0,None];dz=tangent[:,1,None]
    normals=np.stack([dz*cs,dz*sn,-dr+cs*0],-1)
    length=np.r_[0,np.cumsum(np.linalg.norm(np.diff(pr,axis=0),axis=1))]
    u,v=np.meshgrid(np.linspace(0,4,n+1),-length/62)
    grid(col,surf,normals,np.stack([u,v],-1))
    if not closed:
        disk(col,Z*z[0,0]*.001,surf[0,:-1],-Z)
        disk(col,Z*z[-1,0]*.001,surf[-1,:-1],Z)

def _paper(p,mini):
    # The clipped paper follows the glass, including a barely lifted corner.
    n=12 if mini else 40
    U,V=np.meshgrid(np.linspace(0,1,n+1),vec([0,.03,.09,.65,.91,.97,1]))
    x=U*2-1;y=1-V*2
    arc=39*x-1.3*y-2.3*x*np.clip((abs(y)-.82)/.18,0,1)
    alt=66+19.5*y+1.27*x+.16*np.sin(arc*1.75)*abs(y)**8
    r=55.28+.075*np.sin(.53*arc+1.2*y)+.9*np.clip((x-y-1.59)*2.5,0,1)**2
    a=arc/55
    normal=np.stack([np.cos(a),np.sin(a),a*0],2)
    pos=.001*(r[...,None]*normal+alt[...,None]*Z)
    grid(p,pos,normal,np.stack([.003+.994*U,.003+.994*V],2))
    # Kraft reverse cut from the unprinted margin of the same paper.
    grid(p,pos-.00019*normal,-normal,np.stack([.2+.47*U,.004+.009*V],2))

def Jar(mini=False):
    g,p,m,s=_materials()
    new('Root')
    sides=24 if mini else 64
    # The base has a shallow punt and a contact ring. No plane across the mouth.
    if mini:
        profile=[(23,2),(45,0),(50,1),(55,10),(55,113),(53,121),(43,134),
                 (42,143),(46,149),(46,155),(38,156),(38,134),(50,116),(51,13),(45,7),(23,7)]
    else:
        profile=[(15,2.7),(32,2.2),(40,1.4),(43.4,.35),(44.3,0),(47.5,0),
                 (50.4,.96),(52.4,2.6),(54,5.3),(54.7,8),(54.9,12.0),(54.7,13),
                 (54.4,14.6),(54.4,16.4),(55,18.7),(55,111.8),(54.7,116.6),
                 (53.7,121.4),(51.8,125.6),(48.4,129.3),(44.2,133.3),(43,135.9),
                 (43,138),(43.9,140.1),(44.1,141),(43.9,142.1),(43.1,142.7),
                 (43.1,146.5),(43.9,147.2),(45.1,147.4),(46.4,148.7),(46.5,153.4),
                 (46.1,154.8),(45,155.5),(39.2,155.5),(38.3,155.1),(37.9,154),
                 (37.9,136.8),(38.64,133.7),(40.9,130.2),(46.7,124),
                 (49.5,119.4),(50.7,114),(51,109),(51,16.3),(50.3,12.6),
                 (48.3,9.4),(44.7,7.8),(39.7,7),(26,7.6),(15,7.7)]
    _turned(g,profile,sides)
    if not mini:
        # Thin mould parting line and capacity marks, embossed into the side.
        for j in (-1,1):
            rod(g,(0,.05486*j,.0189),(0,.05486*j,.112),.00031,6)
        for i in range(9):
            a=-1.23
            u=vec([cos(a),sin(a),0]);v=vec([-sin(a),cos(a),0])
            h=.006 if not i%2 else .0033
            c=.05487*u+(.025+i*.0096)*Z
            rod(g,c,c+v*h,.00047,6)
    _paper(p,mini)
    # Neck spring, rear hinge axle and front pivot are all fixed to the bottle.
    wire_n=6 if mini else 9
    def wire(pts,r=1.38,axis=Y,steps=2):
        path=vec(pts)
        if not mini and steps>1:path=spline(pts,steps)
        tube(m,.001*path,r*.001,wire_n,basis=axis)
    def pivot(x,z,w,r=1.55,center=0):
        axle(m,.001*vec((x,center,z)),Y,r*.001,w*.001,wire_n+2)
    def coil(x,y,z,r=2.94,wire=1.2):
        ring(m,vec((x,y,z))*.001,Y,.001*r,.001*wire,10 if mini else 16,6)
    for j in (-1,1):
        arc=np.linspace(.36,pi-.36,17 if mini else 33)
        pts=[(44.5*cos(a),j*44.5*sin(a),144.58) for a in arc]
        wire([(51.7,j*12,145.7),(46,j*15,145)]+pts+[(-45.2,j*16,146),(-49,j*16,153),(-50.5,j*16,160.8)],axis=Z,steps=1)
        coil(-51,j*16,161)
        coil(52,j*12,146)
    pivot(-51,161,36)
    pivot(52,146,29)
    new('Lid',(-.051,0,.161),'Root')
    # Compressed vulcanised gasket with a flat pull tab.
    _turned(s,[(38.7,155.48),(46.7,155.48),(48.1,156.18),(48.2,158.44),
               (47.26,159.2),(38.7,159.2)],sides,True)
    box(s,(0,-.049,.1574),(.016,.012,.0036),.00146)
    if mini:
        profile=[(29,155),(37,155),(38,159.2),(46,159.2),(47,162),(45,166),
                 (47,171),(44,176),(38,178),(35,173),(24,172)]
    else:
        profile=[(17.5,158.7),(30.7,157.2),(33.8,155.9),(35,153.4),(36,152.8),
                 (36.8,153.4),(36.9,157.8),(37.9,159.2),(45.6,159.2),(47.5,160.3),
                 (47.6,162.8),(46.2,163.9),(45.35,164.2),(45.35,167.6),
                 (46.5,168.1),(47.15,168.8),(47.1,171.6),(46.5,173.8),(44.3,175.4),
                 (42.6,176.4),(40.4,177.1),(38.3,177.1),(37.1,176),(36.4,174.4),
                 (34.6,173.1),(31.5,172.38),(18,172.38)]
    _turned(g,profile,sides)
    if not mini:
        ring(g,(0,0,.17258),Z,.0288,.00062,48,6)
        ring(g,(0,0,.17258),Z,.0264,.00062,48,6)
    for j in (-1,1):
        arc=np.linspace(.32,pi-.32,17 if mini else 33)
        pts=[(46.78*cos(a),j*46.78*sin(a),165.86) for a in arc]
        wire([(-51,j*11.6,161.2),(-49.8,j*11.6,165.76)]+pts[::-1]+[(48,j*10,165.8),(52.8,j*9.6,165.75)],axis=Z,steps=1)
        coil(-51,j*11.6,161,3.1,1.3)
    pivot(52.8,165.75,22.2,1.44)
    spin('Lid',Y,[(0,0),(.255,0),(.30,-7),(.51,-103),(.58,-112),(.66,-109),(.71,-109),(.88,-9),(.91,0),(1.15,0)])
    # Lever and retaining bail are separate articulated pieces. The bail rises
    # with the lever, clears the cap lug, then folds out of the way.
    new('Latch',(.052,0,.146),'Root')
    for j in (-1,1):
        coil(52,j*8.5,146,3.2,1.35)
        wire([(54,j*8.5,147.5),(56,j*9,140),(58.8,j*9,130),(60.3,j*9.8,121),(61,j*8,117),(63,j*5.4,115.5)],1.65)
    pivot(56,140,36,1.49)
    pivot(63,115.5,12.2,1.7)
    if not mini:
        for j in (-1,1):
            pivot(56,140,1.4,2.1,j*18.2)
            pivot(-51,161,1.4,2.1,j*18.5)
    spin('Latch',Y,[(0,0),(.045,-3),(.13,-61),(.22,-94),(.28,-90),(.9,-90),(1.02,-50),(1.10,-4),(1.15,0)])
    new('Bail',(.056,0,.14),'Latch')
    for j in (-1,1):
        coil(56,j*15.55,140,3.1,1.28)
        wire([(58.2,j*15.5,141),(58,j*15.5,148),(56.6,j*15.5,162),
              (55.3,j*15,166.7),(53.2,j*13,168.64),(52.8,j*9,168.64)],1.38)
    pivot(52.8,168.64,19,1.38)
    spin('Bail',Y,[(0,0),(.045,2),(.09,35),(.13,77),(.22,129),(.28,140),(.90,140),(1.02,69),(1.10,3),(1.15,0)])
    hook('Captive',(0,0,.111),'Root');hook('Note',(.039,0,.111),'Root');hook('Mist',(0,0,.16),'Root')
