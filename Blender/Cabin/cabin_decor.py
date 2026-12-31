"""Cabin finish carpentry and textiles, local centimetres, +Z up."""
from math import cos, sin, pi, tau, radians
from random import Random
import numpy as np
from geometry import cuboid
from kitchen import _turned, _pipe


def _board(m,key,centre,size,bevel,uv):
    a,b,f=cuboid(True)
    points=a*(np.asarray(size)*.5)-b*bevel+centre
    m.mesh(key,points,f,False,uv(points))


def floor(m,rng):
    # Split the runs underneath the returns of the washroom. No plank goes
    # through the partition, the entry sill or the outer face of a log.
    m.box('Bark',(0,0,-13),(840,710,18),.5)
    edges=[*np.linspace(-339,42.5,24),*np.linspace(60,322.5,16),339.]
    rand=Random(519)
    for i,(lo,hi) in enumerate(zip(edges,edges[1:])):
        stop=-231.5 if 23<=i<39 else -403
        cut=rng.uniform(-108,108)
        for j,(a,b) in enumerate(((stop,cut),(cut,402.5))):
            lane=(i*3+j*5)%8
            start=rand.uniform(.018,.98-(b-a)/546.)
            flip=rand.randrange(2)
            def uv(points):
                x,y,z=points.T
                u=start+((b-x if flip else x-a)+.41*z)/546.
                v=(32+lane*64+(y-(lo+hi)*.5)*2.65+.65*z)/1024
                return np.column_stack((u,v))
            _board(m,'Floor',((a+b)*.5,(lo+hi)*.5,-1.62),(b-a-.12,hi-lo-.1,3.24),.135,uv)
    # Slate with recessed joints, then an inlaid brass saddle under the pin.
    m.box('Tile',(-317.75,182.5,-2.1),(172.4,280,3.5))
    for i in range(5):
        for j in range(9):
            m.box('Stone',(-383+30*i,64.5+29.5*j,-.34),(29.7,29.2,.65),.11)
    m.box('Brass',(-232,130,.4),(12,142,.8),.22)


def door_uv(points,u):
    # Continuous vertical oak across all three pieces around the crescent.
    x,y,z=np.asarray(points).T
    phase=(u*.0073)%.294
    return np.column_stack((.523+z*.00203+.00034*(x+5),
                            .577+phase+(y+u-.4)*.00265+(x+5)*.0011))


def door_panel(m,centre,u,size):
    _board(m,'DoorPlank',centre,size,.38,lambda p:door_uv(p,u))


def jamb(m,y):
    def uv(points):
        x,v,z=points.T
        return np.column_stack((.52+z*.002+.00035*(x+241),
                                .62+y*.0007+(v-y)*.0031+(x+241)*.001))
    _board(m,'DoorPlank',(-241,y,115),(12,16,230),.55,uv)


def washstand(m):
    # Vitreous china pedestal, recessed bowl, hinged walnut seat and cistern.
    m.box('Cream',(-381,125,39.8),(25,32,5.6),1.16)
    m.box('Cream',(-384,125,61),(19,44,37),2.6)
    m.box('Paper',(-384,125,80.4),(21,46,3.8),1.2)
    m.tube('Steel',(-384,125,82.2),(-384,125,82.9),2.35,16)
    m.tube('Graphite',(-384,125,82.8),(-384,125,83),1.65,12)
    m.tube('Steel',(-389,125,10),(-389,125,44),2.5,12)
    def oval(mat,profile):
        n=24
        verts=[(-350+1.23*r*cos(tau*i/n),125+r*sin(tau*i/n),z) for r,z in profile for i in range(n)]
        faces=[]
        for k in range(0,len(verts)-n,n):
            for i in range(n):
                j=(i+1)%n
                faces.append((k+i,k+j,k+j+n,k+i+n))
        m.mesh(mat,verts,faces)
    oval('Cream',[(14.,0),(14.6,1.4),(14,3),(10.5,9),(10.5,18),(14,23),
                  (18.6,29),(20,36),(20,40),(19.6,41.25),(16.4,41.3),
                  (15.8,40.5),(15.1,34),(12,28),(7.5,23)])
    m.tube('Tile',(-350,125,23),(-350,125,26),13.3,24)
    oval('Walnut',[(18.6,41.6),(19.81,42.15),(19.9,44.1),(19.12,45.1),
                   (14.65,45.1),(13.8,44.35),(13.8,42.7),(14.4,41.6)])
    for sign in (-1,1):
        y=125+sign*7.7
        m.tube('Steel',(-373,y-2.9,43),(-373,y+2.9,43),1.75,10)


def kettle(m,x=-317,y=-137,z=113.65):
    # Hammered copper, rolled rims and a blackened base.
    def lathe(key,profile,caps=True):
        _turned(m,key,x,y,[(z+h,r) for h,r in profile],24,caps)
    lathe('Graphite',[(0,10.4),(.45,11.38),(1.62,11.47)])
    lathe('Brass',[(1.35,11.16),(1.79,11.95),(2.6,12.4),(4.1,12.88),
                   (7.5,13.2),(11,12.91),(13.5,12.15),(15.6,10.74),
                   (17.35,8.35),(18.1,7.8),(18.59,7.82)])
    lathe('Steel',[(2.32,12.45),(2.78,12.6),(3.1,12.57)],False)
    lathe('Graphite',[(18.18,7.86),(18.62,8.35),(19.08,8.28)])
    lathe('Brass',[(19,8.36),(19.3,8.58),(19.79,8.25),(20,6.51),
                   (20.62,5.62),(21.16,4.14),(21.41,2.52)])
    lathe('Black',[(21.3,2.34),(21.9,1.76),(22.63,1.42),(23.65,2.38),
                   (24.47,2.24),(24.8,1.93)])
    for dx in (-1,0,1):
        m.tube('Black',(x+dx,y-6.1,z+19.7),(x+dx,y-6.1,z+20.42),.235,8)
    # S-bend with an open, double-walled tip. Recess the dark throat.
    def pt(d,h):
        return x+.8*d,y-.6*d,z+h
    _pipe(m,'Brass',[pt(9,7),pt(13,8),pt(15.7,9.12),pt(17.65,11.12),pt(18.8,14.4),
                     pt(19.5,17.4),pt(20.35,19.5),pt(21.3,20.72),pt(22.7,21.82)],
          [5.,4.7,3.8,3.07,2.53,2.2,2.1,2.19,2.43],16)
    _pipe(m,'Steel',[pt(22.35,21.54),pt(22.85,21.94),pt(23,22.06)],
          [2.41,2.57,2.12],16)
    _pipe(m,'Graphite',[pt(23,22.06),pt(21.9,21.17)],[2.12,1.98],16)
    m.tube('Black',pt(21.58,20.94),pt(21.92,21.2),2.,16)
    def handle(d,h):
        return x+.6*d,y+.8*d,z+h
    for side in (-1,1):
        m.tube('Graphite',handle(side*10,13),handle(side*13.85,13),2.48,12)
        m.tube('Brass',handle(side*13.7,13),handle(side*14.37,13),1.25,12)
        _pipe(m,'Steel',[handle(side*d,h) for d,h in
                         ((13.1,13),(14,18.3),(14.2,24.5),(13.4,28.2),
                          (11,30.84),(8.3,31.9),(5.5,32.2))],.95,10)
    _pipe(m,'Graphite',[handle(d,32.74-.012*d*d) for d in (-8,-7.2,-6.,-3,0,3,6,7.2,8)],
          [1.32,1.94,1.84,1.65,1.62,1.65,1.84,1.94,1.32],12)


def _cushion(m,mat,welt,centre,size,pitch=0,yaw=0,button=False):
    # Two stuffed panels, joined by a pinched seam. Pitch tips the normal
    # towards the aisle. Coordinate weights soften the four square corners.
    a,b=radians(pitch),radians(yaw)
    def pos(x,y,z):
        y,z=y*cos(a)-z*sin(a),y*sin(a)+z*cos(a)
        return (centre[0]+x*cos(b)-y*sin(b),centre[1]+y*cos(b)+x*sin(b),centre[2]+z)
    def point(u,v,side):
        x=u*(1-.102*abs(v)**6*u*u)*size[0]*.5
        y=v*(1-.102*abs(u)**6*v*v)*size[1]*.5
        inset=max(0,(1-u*u)*(1-v*v))**.45
        wrinkle=(sin(12*u+2*v)+.8*sin(10*v-3*u))*inset*(1-inset)
        tuft=.33*np.exp(-18*(u*u+v*v)) if button else 0
        z=side*size[2]*.5*(.08+.92*inset+.14*wrinkle-tuft)
        return pos(x,y,z)
    nx,ny=14,10
    stride=nx+1
    offset=stride*(ny+1)
    grid=[(2*i/nx-1,2*j/ny-1) for j in range(ny+1) for i in range(nx+1)]
    verts=[point(u,v,side) for side in (1,-1) for u,v in grid]
    faces=[]
    for j in range(ny):
        for i in range(nx):
            k=j*stride+i
            quad=(k,k+1,k+1+stride,k+stride)
            faces.extend((quad,[v+offset for v in reversed(quad)]))
    rim=[*range(nx),*(j*stride+nx for j in range(ny)),
         *range(offset-1,offset-1-nx,-1),*(j*stride for j in range(ny,0,-1))]
    for i,k in enumerate(rim):
        q=rim[(i+1)%len(rim)]
        faces.append((q,k,k+offset,q+offset))
    m.mesh(mat,verts,faces)
    # One continuous piping strip follows the rounded rectangle.
    seam=[]
    for k in rim:
        u,v=grid[k]
        for scale,side in ((1.002,-.78),(1.012,0),(1.002,.78)):
            seam.append(point(u*scale,v*scale,side))
    indices=[(k+j,(k+3)%len(seam)+j,(k+3)%len(seam)+j+1,k+j+1)
             for k in range(0,len(seam),3) for j in (0,1)]
    m.mesh(welt,seam,indices)
    if button:
        m.ball(welt,point(0,0,1),(1.7,1.1,1.7),10)


def upholstery(m):
    for x in (-2,90):
        _cushion(m,'Saddle','Bark',(x,-302,42.85),(90,55,12.3))
        _cushion(m,'Teal','Ochre',(x,-320,68),(88,43,15),-78)
    for x,mat,yaw in ((-24,'Wine',-8),(109,'Ochre',14)):
        _cushion(m,mat,'Cream',(x,-298,67),(36,37,18),-76,yaw,True)
    # Wrap the throw around the front of the bench as one continuous cloth.
    profile=((-320,48),(-309,49.5),(-294,49.6),(-283,48.5),(-275,47.4),
             (-270,46.6),(-267,44.8),(-265,41),(-264,33),(-264,22),(-264,11))
    def p(x,j):
        y,z=profile[j]
        fall=max(0,min(1,(j-4)*.26))
        ripple=sin(x*.49)+.39*cos(x*.72+j*.35)
        dip=np.exp(-.029*(x-44)**2)
        return (x+fall*.78*sin(.32*j+x*.31),y+fall*ripple,
                z+(.63*ripple-3.1*dip)*(1-fall)+.8*fall*cos(.53*x))
    xs=[*range(27,82,2)]
    for k,(a,b) in enumerate(zip(xs,xs[1:])):
        material='Ochre' if k in (1,3,23,25) else 'Wine'
        strip=[p(x,j) for j in range(len(profile)) for x in (a,b)]
        faces=[(q,q+1,q+3,q+2) for q in range(0,len(strip)-2,2)]
        m.mesh(material,strip,faces)
        if k%2==0:
            x,y,z=strip[-2]
            m.tube('Cream',(x,y,z+.25),(x+.65*cos(k),y+.65,z-4.8-.65*sin(k)),.52,6)


def rug(m):
    # The wool has a slight crown and a curled corner away from the boot path.
    nx,ny=28,16
    stride=nx+1
    def surface(u,v):
        height=.69+.09*sin(u*14+v*5)*cos(10*v)+.70*max(0,(-u+v-1.6)/.4)**2
        return (35+135.5*u+.39*sin(13*v+u),-171+69.5*v+.47*cos(11*u+v),height)
    grid=[(2*i/nx-1,2*j/ny-1) for j in range(ny+1) for i in range(nx+1)]
    verts=[surface(u,v) for u,v in grid]
    uv=[(.5+u*.492,.75+v*.241) for u,v in grid]
    faces=[(q,q+1,q+1+stride,q+stride) for q in range(stride*ny) if q%stride<nx]
    m.mesh('Rug',verts,faces,True,uv)
    def hem(a,b):
        ax,ay,h=a
        bx,by,k=b
        m.mesh('Wine',[a,(ax,ay,.035),(bx,by,.035),b],[(0,1,2,3)],False)
    for i in range(nx):
        hem(verts[i],verts[i+1])
        hem(verts[-i-1],verts[-i-2])
    for j in range(ny):
        k=j*stride
        hem(verts[k+stride],verts[k])
        hem(verts[k+nx],verts[k+nx+stride])
    fringe=Random(139)
    for s in (-1,1):
        for k in range(56):
            x,y,z=surface(s,(k-27.5)/28.)
            w=fringe.uniform(-1.3,1.3)
            start=(x-s*.5,y,z-.18)
            mid=(x+2.7*s,y+.53*w,.41)
            end=(x+s*fringe.uniform(6.,8.7),y+w,.31)
            m.tube('Cream',start,mid,.39,5)
            m.tube('Cream',mid,end,.30,5)


def bottle(m,x,y,z,mat,scale):
    def turn(key,profile,caps=True):
        _turned(m,key,x,y,[(z+h*scale,r*scale) for h,r in profile],16,caps)
    turn(mat,[(0,4.14),(.24,4.55),(.8,4.93),(15.5,4.93),(16.9,4.68),
              (18.35,3.8),(19.9,2.1),(20.71,1.86),(26.,1.86)])
    turn('Brass',[(25.,1.94),(25.3,2.28),(26.,2.28),(26.42,2.)])
    turn('Bark',[(26.39,1.61),(27.5,1.68),(27.67,1.45)])
    turn('Paper',[(5.,5.03),(13.5,5.03)],False)
    for h in (5.45,12.72):
        turn('Ochre',[(h,5.08),(h+.26,5.08)],False)
