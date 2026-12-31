"""Small loft props. Coordinates are in plan centimetres, +v towards the sink."""
from math import cos, sin, pi, tau


def peel_maps(folder):
    """A repeating 14 cm citrus rind with recessed pores and raised oil glands."""
    import numpy as np
    from PIL import Image
    rng=np.random.default_rng(63243)
    n=256
    y,x=np.mgrid[:n,:n].astype(np.float32)
    phase=tau/n
    hue=.43*np.sin(phase*(3*x+2*y))+.34*np.cos(phase*(x-3*y))+.23*np.sin(phase*(6*x-5*y))
    height=np.zeros((n,n),np.float32)
    centres=np.arange(4,n,8)
    dy,dx=np.mgrid[-6:7,-6:7].astype(np.float32)
    for row in centres:
        for col in centres:
            cx,cy=rng.uniform(-2.87,2.87,2)
            radius=rng.uniform(.72,1.52)
            d2=((dx-cx)**2+(dy-cy)**2)/(radius*radius)
            gland=.23*np.exp(-.095*d2)-.82*np.exp(-.72*d2)
            height[(row+dy.astype(int))%n,(col+dx.astype(int))%n]+=gland*rng.uniform(.68,1.12)
    height+=rng.normal(0,.026,height.shape)
    shade=height*35.+hue*7.+rng.normal(0,1.7,height.shape)
    rgb=np.stack((241.+.56*shade,115.+shade+9.*hue,18.+.48*shade),axis=2)
    # glTF tangents use +Y up, PNG rows increase downwards.
    nx=.63*(np.roll(height,1,1)-np.roll(height,-1,1))
    ny=.63*(np.roll(height,-1,0)-np.roll(height,1,0))
    normal=np.stack((nx,ny,np.ones_like(nx)),axis=2)
    normal/=np.linalg.norm(normal,axis=2,keepdims=True)
    for suffix,data in (('Peel',rgb),('Peel_N',127.5*(1.+normal))):
        Image.fromarray(np.clip(np.rint(data),0,255).astype('uint8')).save(folder/('T_Loft_'+suffix+'.png'))


def _rind(m,centre,rings,seed,top=None):
    """The U seam closes after two repeats. Each polar wedge has its own UV."""
    n=len(rings[0])
    stride=n+1
    verts,faces,uv,groups=[],[],[],[]
    v=(.363*seed)%1
    phase=(.187*seed)%1
    for i,ring in enumerate(rings):
        if i:
            a,b=rings[i-1][0],ring[0]
            v-=sum((x-y)**2 for x,y in zip(a,b))**.5/14.
        start=len(verts)
        verts.extend(ring+[ring[0]])
        uv.extend((phase+2*j/n,v) for j in range(stride))
        groups.append([start,start+n])
        if i:
            for j in range(start,start+n):
                faces.append((j-stride,j-stride+1,j+1,j))
    for pole,k,sign in ((centre,0,-1),(top,len(verts)-stride,1)):
        if pole is None: continue
        start=len(verts)
        groups.append(list(range(start,start+n)))
        for j in range(n):
            verts.append(pole)
            uv.append((phase+2*(j+.5)/n,uv[k][1]-.044*sign))
            faces.append((k+j,k+j+1,start+j) if sign>0 else (k+j+1,k+j,start+j))
    m.mesh('Peel',verts,faces,uv=uv,normal_groups=groups)


def vessel(m, x, y, z, mat, profile, n=16, bands=None):
    """Closed foot, turned wall, rim, inner wall and floor. Bands share edges."""
    bands = bands or {}
    rings = [[(x+r*cos(tau*j/n), y+r*sin(tau*j/n), z+h) for j in range(n)]
             for h,r in profile]
    start = 0
    for stop in range(1,len(rings)):
        key = bands.get(start,mat)
        if stop < len(rings)-1 and bands.get(stop,mat) == key:
            continue
        verts = [p for row in rings[start:stop+1] for p in row]
        faces = [(a+i,a+(i+1)%n,a+n+(i+1)%n,a+n+i)
                 for a in range(0,len(verts)-n,n) for i in range(n)]
        if not start:
            faces.append(tuple(range(len(verts)+n-1,len(verts)-1,-1)))
            verts.extend(rings[0])
        if stop == len(rings)-1:
            faces.append(tuple(range(len(verts),len(verts)+n)))
            verts.extend(rings[-1])
        m.mesh(key,verts,faces,True)
        start = stop


def mandarin(m, x, y, z, angle, seed, leaf):
    # Eight faint lobes converge into a depressed stem scar. Tilt the entire
    # fruit, including the green calyx, so the stems fan out of the bowl.
    tilt = .25+.16*sin(seed*1.72)
    ca,sa,ct,st = cos(angle),sin(angle),cos(tilt),sin(tilt)
    def point(a,b,c):
        u = a*ct+c*st
        return x+ca*u-sa*b,y+sa*u+ca*b,z-a*st+c*ct

    n = 24
    scale = 1+.025*cos(seed*2.7)
    rings=[]
    for r,h in ((1.16,-3.92),(2.83,-3.39),(4.13,-2.14),
                (4.52,-.24),(4.31,1.58),(3.42,2.99),
                (2.05,3.8),(1.05,3.88),(.53,3.56)):
        ring=[]
        for i in range(n):
            a = tau*i/n
            lobe = cos(8*a+seed)
            radius = r*scale*(1+.014*lobe+.009*sin(3*a+seed))
            ring.append(point(radius*cos(a),radius*sin(a),h+.045*lobe))
        rings.append(ring)
    _rind(m,point(0,0,-3.74),rings,seed,point(0,0,3.38))
    sepals = [point(0,0,3.85)]
    for j in range(10):
        a = tau*j/10
        r = 1.28 if j%2 else .53
        sepals.append(point(r*cos(a),r*sin(a),4.01 if j%2 else 3.74))
    m.mesh('Leaf',sepals,[(0,i+1,(i+1)%10+1) for i in range(10)],False)
    m.tube('Fir',point(0,0,3.46),point(-.16,.07,4.51),.21,6)
    if leaf:
        rows = [(-.08,.12,4.25),(1.8,1.34,5.51),(4.3,1.71,6.21),
                (6.2,1.04,6.44),(7.7,.06,6.16)]
        blade = [point(u,.14*u+w*j,h+.41*abs(j)*w) for u,w,h in rows for j in (-1,0,1)]
        quads = [(k,k+3,k+4,k+1) for k in range(12) if k%3!=2]
        m.mesh('Leaf',blade,quads+[q[::-1] for q in quads],False)
        for i in (1,4,7,10):
            m.tube('Ochre',blade[i],blade[i+3],.055,5)


def fruit(m, x, y):
    vessel(m,x,y,92,'Walnut',[(0,8.35),(.55,8.5),(.88,8.45),(1.1,10.6),
           (2.1,13.4),(4.1,15.8),(8.8,19.36),(9.42,19.71),(9.74,19.84),
           (10.68,20),(11.26,19.77),(11.35,19.18),(10.95,18.76),(8.91,18.01),
           (5.4,15),(2.4,11)],32,{7:'Brass',10:'Honey'})
    for layer,count,radius,height in ((0,7,10.72,99.37),(1,5,7.84,106.52),(2,1,0,110.72)):
        for i in range(count):
            a = tau*i/count+.45*layer
            mandarin(m,x+radius*cos(a),y+radius*sin(a),height+.12*sin(2*a),
                     a+.22*cos(i),7*layer+i,layer==2 or i%3==1)


def mug(m, x, y, z, mat, side=1, filled=True):
    ink = 'Teal' if mat=='Cream' else 'Cream'
    vessel(m,x,y,z,mat,[(0,3.18),(.4,3.26),(.5,3.72),(1.09,4),(1.36,4.06),
           (1.63,4.09),(8.1,4.53),(8.56,4.56),(9.38,4.61),(9.74,4.57),
           (9.94,4.41),(9.9,4.23),(9.68,4.11),(8.35,4),(1.82,3.57),(1.12,3.12)],
           20,{4:ink,6:ink,9:'Brass',10:'Cream',11:'Cream',12:'Cream',
               13:'Cream',14:'Cream'})
    # Flattened loop, flared thumb rest and two broad joins into the glaze.
    centres = [(4.1,8.31,1.04),(5.72,8.72,.84),(7.11,8.45,.75),(7.94,7.29,.68),
               (8,5.76,.66),(7.39,4.39,.67),(5.87,3.06,.7),(3.81,2.23,.99)]
    verts,faces = [],[]
    for i,(u,h,r) in enumerate(centres):
        p,q = centres[max(0,i-1)],centres[min(len(centres)-1,i+1)]
        dx,dz = q[0]-p[0],q[1]-p[1]
        length = (dx*dx+dz*dz)**.5
        for j in range(8):
            a = tau*j/8
            verts.append((x+side*(u-r*dz*sin(a)/length),y+side*1.22*r*cos(a),
                          z+h+r*dx*sin(a)/length))
            if i:
                l,k = 8*i+j,8*i+(j+1)%8
                faces.append((l-8,k-8,k,l))
    m.mesh(mat,verts,faces)
    # Painted firs on front and back follow the taper of the cup.
    for sign in (-1,1):
        def paint(u,h):
            return x-sign*u,y+sign*(4.022+.068*h-.1584*abs(u)),z+h
        for i in range(3):
            w,h = 1.28-.25*i,3.38+1.12*i
            m.mesh(ink,[paint(-w,h),paint(0,h),paint(w,h),paint(0,h+1.8)],
                   [(0,1,3),(1,2,3)],False)
        m.mesh(ink,[paint(u,h) for u,h in ((-.22,2.64),(.22,2.64),(.22,3.39),(-.22,3.39))],
               [(0,1,2,3)],False)
    if filled:
        # A glossy, level liquid with a turned-up contact line against the
        # inner glaze. The nominal inner radius at this height is 4.03 cm.
        vessel(m,x,y,z,'Coffee',[(8.38,4.025),(8.75,4.054),(8.77,4.023),
               (8.68,3.962),(8.62,3.846),(8.61,3.62)],20)
        for i,r in enumerate((.043,.061,.084,.033,.049,.026)):
            a=.57*x+.041*i
            d=3.65+.043*cos(i*4.17)
            m.ball('Crema',(x+d*cos(a),y+d*sin(a),z+8.617),(r,r,.39*r),8)
        # Preserve subsequent atlas offsets after removing the Walnut surface.
        m.rng.random()
        m.rng.random()
        m.rng.randrange(2)


def plate(m, x, y, z, radius, mat):
    rim = 'Teal' if mat=='Cream' else 'Cream'
    vessel(m,x,y,z,mat,[(0,.55*radius),(.38,.57*radius),(.6,.68*radius),
           (2.58,.963*radius),(2.95,radius),(3.27,.998*radius),(3.38,.965*radius),
           (3.32,.93*radius),(3.14,.904*radius),(2.95,.876*radius),
           (1.16,.662*radius),(.98,.59*radius)],24 if radius>12 else 16,
           {5:'Brass',6:rim,7:rim})


def cutlery(m,x,y,z,fork=False,scale=1):
    """Shaped metal handles, four lifted tines or a two-sided concave spoon."""
    def p(a,b,c):
        return x+a*scale,y+b*scale,z+c*scale
    def strip(mat,rows):
        verts = [p(w*cos(tau*j/8),b,c+r*sin(tau*j/8)) for b,w,c,r in rows for j in range(8)]
        faces = [(i,i+8,k+8,k) for a in range(0,len(verts)-8,8)
                 for i,k in ((a+j,a+(j+1)%8) for j in range(8))]
        faces.extend([tuple(range(8)),tuple(range(len(verts)-1,len(verts)-9,-1))])
        m.mesh(mat,verts,faces)
    strip('Brass',[(-11.4,.33,.41,.13),(-10.81,1.06,.41,.38),(-9.45,1.1,.38,.38),
                   (-5,.78,.36,.33),(-1,.52,.62,.27),(.51,.53,.78,.27)])
    strip('Steel',[(.35,.47,.77,.24),(1.03,.49,.8,.24),(2.51,.39,.69,.19)])
    if fork:
        strip('Steel',[(2.2,.38,.71,.18),(3.56,1.58,.33,.23),(4.96,1.62,.26,.23)])
        for i in (-1.26,-.42,.42,1.26):
            m.tube('Steel',p(i,4.74,.26),p(i,7.05,.21),.181,6)
            m.tube('Steel',p(i,7.05,.21),p(i,10.38,.78),.145,6)
    else:
        verts,faces = [],[]
        for i,(r,h) in enumerate(((.12,.02),(.56,.28),(.94,1.09),(1,1.42),
                                 (.96,1.53),(.87,1.18),(.54,.51),(.12,.25))):
            for j in range(14):
                a = tau*j/14
                verts.append(p(2.46*r*cos(a)*(1+.18*sin(a)),5.89+4.54*r*sin(a),h))
                if i:
                    u,v = (i-1)*14+j,(i-1)*14+(j+1)%14
                    faces.append((u,v,v+14,u+14))
        faces.extend([tuple(range(13,-1,-1)),tuple(range(98,112))])
        m.mesh('Steel',verts,faces)


def place(m,x,y,side):
    m.box('Wine',(x,y,92.23),(56,38,.45),.18)
    for sign in (-1,1):
        for offset in (23,25):
            m.box('Cream',(x+sign*offset,y,92.48),(.65,37.7,.11))
        cutlery(m,x+18*sign,y,92.46,sign<0)
    plate(m,x,y,92.46,14,'Cream')
    mug(m,x+side*19,y+26,92,'Teal' if side==1 else 'Wine',side)


def canister(m,x,top,mat):
    vessel(m,x,884,150.25,mat,[(0,6.95),(.6,7.67),(1.4,8),(top-152.2,8),
           (top-151.2,7.89),(top-150.25,7.22)],16,{1:'Brass'})
    vessel(m,x,884,top,'Walnut',[(-.18,7.92),(.42,8.26),(1.47,8.26),
           (1.8,7.84),(2.19,6.61)],16,{1:'Honey'})
    vessel(m,x,884,top,'Brass',[(2.14,1.25),(2.82,.94),(3.35,1.74),(3.87,1.48)],10)
    for key,w,d,r in (('Brass',3.65,2.8,8.12),('Paper',3.18,2.35,8.18)):
        verts = [(x+r*sin(t*w/r),884-r*cos(t*w/r),161+h) for h in (-d,d)
                 for t in (-1,-.5,0,.5,1)]
        m.mesh(key,verts,[(i,i+1,i+6,i+5) for i in range(4)])


def mill(m,x,mat):
    vessel(m,x,681,92,mat,[(0,3.45),(.61,3.92),(1.32,4.02),(1.79,3.95),
           (2.23,3.78),(4.12,3.68),(9.41,2.37),(10.91,2.46),(12.48,3.78),
           (13.08,3.93),(13.73,3.88),(14.59,2.72),(15.02,2.76)],16,
           {2:'Brass',9:'Brass',11:'Graphite'})
    vessel(m,x,681,107,mat,[(0,2.72),(.91,3.82),(2.71,4.16),(4.2,3.95),
           (5.89,2.82),(6.51,1.35)],16)
    vessel(m,x,681,113.5,'Brass',[(0,.8),(.74,.58),(.82,1.22),(1.62,1.21),
           (1.75,1.02)],10)
    m.box('Graphite',(x,681,115.26),(1.59,.18,.07))


def citrus_slice(m,x,y,z):
    skin=[[(x+r*cos(tau*j/24),y+r*sin(tau*j/24),z+h) for j in range(24)]
          for h,r in ((0,4.37),(.15,4.57),(.64,4.6),(.78,4.42))]
    _rind(m,(x,y,z),skin,x)
    inner=[(x+3.96*cos(tau*j/24),y+3.96*sin(tau*j/24),z+.81) for j in range(24)]
    m.mesh('Cream',skin[-1]+inner,[(j,(j+1)%24,24+(j+1)%24,24+j) for j in range(24)]+
           [tuple(range(24,48))],False)
    for j in range(9):
        a = j*tau/9
        points = [(x+r*cos(a+t),y+r*sin(a+t),z+h)
                  for r,t,h in ((.49,.18,.808),(3.91,.039,.807),(3.94,.32,.81),
                                (3.92,.66,.807),(.5,.53,.808),(2.33,.33,.975))]
        m.mesh('Orange',points,[(k,(k+1)%5,5) for k in range(5)],False)


def bar_set(m):
    vessel(m,57,796,102.41,'Cream',[(0,4.27),(.29,5.86),(1.24,7.36),(1.6,7.31),
           (1.62,6.87),(.58,4.38),(.5,3.75)],20,{3:'Teal'})
    mug(m,57,796,102.91,'Cream',-1)
    cutlery(m,67,796,102.41,scale=.69)
    citrus_slice(m,43,787,102.41)
    citrus_slice(m,46,789,103.366)
    for x in (83,95):
        vessel(m,x,803,102,'Teal',[(0,3.23),(.51,3.61),(1.28,3.62),
               (1.59,3.66),(9.81,4.15),(10.32,4.18),(10.82,4.28),
               (11.06,4.15),(11.02,3.86),(10.62,3.79),(1.53,3.2),(1.1,3.05)],
               20,{2:'Brass',4:'Cream',7:'Brass'})


def pumps(m):
    for y,mat in ((673,'Bottle'),(684,'Teal')):
        vessel(m,1046,y,82.5,mat,[(0,3.4),(.45,3.98),(1.01,4.1),(10.61,4.1),
               (11.84,3.91),(12.48,3.29),(13.33,1.53),(13.85,1.34)],16)
        vessel(m,1046,y,96,'Graphite',[(0,1.69),(.2,1.83),(1.38,1.83),
               (1.52,1.51),(1.65,.78),(2.92,.78)],12,{1:'Brass'})
        m.box('Brass',(1044,y,99),(6.6,1.6,1.1),.43)
        m.tube('Brass',(1041.12,y,98.92),(1040.73,y,97.68),.54,8)
        # A blank, unwrapped paper panel facing the room.
        points = [(1046-4.17*cos(j*pi/8),y-4.17*sin(j*pi/8),h)
                  for h in (84.91,91.68) for j in range(-2,3)]
        m.mesh('Paper',points,[(j,j+1,j+6,j+5) for j in range(4)],
               uv=[(j/4,v) for v in (1,0) for j in range(5)])


def boards(m):
    # Taper the shoulders into the handle, leaving a drilled hanging eye.
    for x,y,mat in ((540,892,'Walnut'),(563,888,'Honey')):
        m.box(mat,(x,y,104.7),(27,2.8,25.4),1.1)
        rows = [(13.49,116.22),(13.49,117.11),(11.3,119.44),(6.1,120.4),(3.3,122.4)]
        body = [(x+u*s,y+dy,h) for u,h in rows for dy,s in
                ((-1.38,-1),(-1.38,1),(1.38,1),(1.38,-1))]
        m.mesh(mat,body,[(k+i,k+(i+1)%4,k+4+(i+1)%4,k+4+i)
                         for k in range(0,16,4) for i in range(4)],False)
        outline = [(3.3,122.4),(3.1,127.51),(2.86,129.74),(1.73,131.12),(.63,131.46)]
        outline += [(-u,h) for u,h in reversed(outline)]
        n = len(outline)
        verts = []
        for dy in (-1.38,1.38):
            verts.extend((x+u,y+dy,h) for u,h in outline)
            verts.extend((x+1.24*cos(tau*(i-2)/n),y+dy,127.51+1.24*sin(tau*(i-2)/n))
                         for i in range(n))
        faces = []
        for i in range(n):
            j = (i+1)%n
            faces.extend([(i,j,n+j,n+i),(2*n+i,3*n+i,3*n+j,2*n+j),
                          (i,2*n+i,2*n+j,j),(n+i,n+j,3*n+j,3*n+i)])
        m.mesh(mat,verts,faces,False)
        for dx in (-9.3,-8.34):
            m.box('Honey' if mat=='Walnut' else 'Walnut',(x+dx,y-1.42,104.72),(.46,.13,22.94))


def fire_tools(m):
    # A shallow stamped ash shovel and a hooked poker share the old footprint.
    vessel(m,25,573,.4,'Graphite',[(0,12.41),(.42,13),(2.72,13),(2.99,12.3),
           (2.99,11.86),(1.71,11.52)],20,{2:'Brass'})
    for y in (567,579):
        m.tube('Graphite',(25,y,9),(25,y,90),1.18,10)
        vessel(m,25,y,84,'Walnut',[(0,1.21),(.8,2.1),(1.63,2.21),(3.46,1.74),
               (9.67,1.75),(10.34,2.15),(11.28,2.14),(12.1,1.23)],12,
               {1:'Brass',5:'Brass'})
        loop = [(25,y+3.01*sin(tau*i/12),98.25+3.01*cos(tau*i/12)) for i in range(12)]
        for i,p in enumerate(loop):
            m.tube('Brass',loop[i-1],p,.47,6)
    m.box('Graphite',(24,567,10.08),(1.18,9.98,15.95),.39)
    for side in (-1,1):
        m.box('Graphite',(25.48,567+side*4.86,9.42),(3.95,.62,14.61),.22)
        m.tube('Steel',(24.55,567+side*2.35,15),(24.91,567+side*2.35,15),.53,8)
    m.tube('Graphite',(25,579,2.1),(25,579,10),1.18,10)
    m.tube('Graphite',(25,579,13),(30.21,579,9),1.02,8)
    m.tube('Graphite',(30.21,579,9),(31.29,579,5.29),.9,8)
