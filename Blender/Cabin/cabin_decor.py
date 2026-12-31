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


def _cushion(m,mat,welt,centre,size,pitch=0,yaw=0,button=False,seat=False):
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
    inset=.993 if seat else 1.002
    for k in rim:
        u,v=grid[k]
        for scale,side in ((inset,-.78),(1.012,0),(inset,.78)):
            seam.append(point(u*scale,v*scale,side))
    indices=[(k+j,(k+3)%len(seam)+j,(k+3)%len(seam)+j+1,k+j+1)
             for k in range(0,len(seam),3) for j in (0,1)]
    m.mesh(welt,seam,indices)
    if button:
        radii=(1.42,1.42,.68) if seat else (1.7,1.1,1.7)
        m.ball(welt,point(0,0,1),radii,12 if seat else 10)


def _cap_uv(m,starts):
    # Axial projection collapses the end grain of turned pieces and the
    # edge of the blanket to a line. Give just these faces their own UV
    # chart, preserving the shared normals and the original swatch.
    for slot,parts in m.parts.items():
        for i in range(starts.get(slot,0),len(parts)):
            verts,faces=parts[i]
            uv=verts[faces,6:8].astype(np.float16).astype(float)
            a,b=(uv[:,1]-uv[:,0]),(uv[:,2]-uv[:,0])
            flat=np.abs(a[:,0]*b[:,1]-a[:,1]*b[:,0])<1e-10
            if not flat.any():
                continue
            caps=verts[faces[flat]].copy()
            base=caps[:,:,6:8].mean(axis=1,keepdims=True)
            if slot[1]=='Rug':
                base[:]=[562/1024,907/1024]
            caps[:,:,6:8]=base+np.array([[-.003,-.003],[.003,-.003],[0,.003]])
            faces[flat]=len(verts)+np.arange(3*len(caps)).reshape(-1,3)
            parts[i]=(np.vstack((verts,caps.reshape(-1,8))),faces)


def computer_chair(m):
    """Turned walnut chair in the computer's existing 44 x 46 cm collision box."""
    cx,cy=241,-217
    # The chair is part of the cabin now. Do not shift the grain on later props.
    starts={k:len(v) for k,v in m.parts.items()}
    grain=m.rng.getstate()
    for x in (cx-17,cx+17):
        for y in (cy-17,cy+18.5):
            _turned(m,'Graphite',x,y,[(0,1.8),(.35,2.1),(1.6,2.1)],12)
            _turned(m,'Walnut',x,y,[(1.2,1.93),(3,2.1),(4.5,2.6),(6,2.6),(7,2.2),
                    (9,1.88),(16,2.3),(19,2.3),(21,1.9),(27,1.76),(30,2.5),
                    (32,2.5),(33,2.23),(40.8,2.48)],14)
            _turned(m,'Oak',x,y,[(6.8,2.22),(7.2,2.41),(8,2.35),(8.3,1.98)],12)
        m.tube('Oak',(x,cy-17,17),(x,cy+18.5,17),1.52)
        m.box('Walnut',(x,cy,37),(3.8,36,7),.55)
    for y in (cy-17,cy+18.5):
        m.box('Walnut',(cx,y,37),(34,3.8,7),.55)
        m.tube('Oak',(cx-17,y,18),(cx+17,y,18),1.48)
    m.box('Walnut',(cx,cy,41.25),(43.6,43.8,3.9),1.5)
    m.box('Oak',(cx,cy,42.85),(43.2,43.4,1.6),.58)
    _cushion(m,'Teal','Ochre',(cx,cy-2.65,44.78),(41.8,36.5,9),button=True,seat=True)

    # Every joint follows the same rake, including the two ends of the crest.
    def back(z):
        return cy+18.5+.05*(z-42)

    def spindle(x,mat,profile):
        _pipe(m,mat,[(x,back(z),z) for z,r in profile],[r for z,r in profile],14)

    for x in (cx-17,cx+17):
        spindle(x,'Walnut',[(40,2.42),(51,2.4),(53,2.62),(54,2.32),(57,1.97),
                            (72,1.91),(76,2.54),(78,2.54),(79,2.22),(88.5,2.4),(90,1.76)])
        spindle(x,'Oak',[(77.6,2.45),(78,2.69),(79,2.69),(79.5,2.1)])
        m.ball('Oak',(x,back(90),90),(2.8,2.8,2.93),16)
        m.ball('Brass',(x,back(85)+2.22,85),(.78,.44,.78),10)
    m.box('Walnut',(cx,back(50),50),(34,3.25,4.6),.73)

    def arch(dx):
        return 3.25*(1-(dx/17)**2)

    for dx in (-11.6,-5.8,0,5.8,11.6):
        end=82+arch(dx)
        spindle(cx+dx,'Oak',[(50,1.32),(54,1.24),(55,1.61),(56,1.61),(57,1.1),
                             (64,.92),(end-6,1.08),(end-4,1.57),(end-3,1.57),(end,1.25)])

    # A bent, bevelled top rail with two maple-coloured beads and a small
    # eight-point star on the side that faces the aisle.
    section=[(-1.48,-4.1),(1.48,-4.1),(2,-3.58),(2,3.58),
             (1.48,4.1),(-1.48,4.1),(-2,3.58),(-2,-3.58)]
    rail=[]
    faces=[]
    for dx in range(-17,18,2):
        k=len(rail)
        for dy,dz in section:
            z=85+arch(dx)+dz
            rail.append((cx+dx,back(z)+dy,z))
        if k:
            for i in range(8):
                a,b=k+i,k+(i+1)%8
                faces.append((a-8,b-8,b,a))
    faces.extend((tuple(reversed(range(8))),tuple(range(k,k+8))))
    m.mesh('Walnut',rail,faces,False)
    for dz in (-3.15,3.15):
        curve=[(cx+dx,back(85+dz)+2,85+dz+arch(dx)) for dx in range(-16,17,2)]
        _pipe(m,'Oak',curve,.28)
    z=85+arch(0)
    points=[(cx,back(z)+2.33,z)]
    for i in range(16):
        r=(2.65,1.1,2.13,1.1)[i%4]
        h=z+r*sin(tau*i/16)
        points.append((cx+r*cos(tau*i/16),back(h)+2.08,h))
    points.append((cx,back(z)+1.55,z))
    faces=[]
    for i in range(16):
        j=1+(i+1)%16
        faces.extend(((0,j,i+1),(17,i+1,j)))
    m.mesh('Brass',points,faces,False)
    m.rng.setstate(grain)
    _cap_uv(m,starts)


def upholstery(m):
    computer_chair(m)
    for x in (-2,90):
        _cushion(m,'Saddle','Bark',(x,-302,42.85),(90,55,12.3))
        _cushion(m,'Teal','Ochre',(x,-320,68),(88,43,15),-78)
    for x,mat,yaw in ((-24,'Wine',-8),(109,'Ochre',14)):
        _cushion(m,mat,'Cream',(x,-298,67),(36,37,18),-76,yaw,True)
    # Wrap the throw over both seat crowns and around the walnut rail.
    # Each row gives the inside y,z and how much of the seat hollow remains.
    profile=[(-309,49.16,1),(-306,49.26,1),(-302,49.28,1),(-299,49.23,1),
             (-296,49.11,.98),(-293,48.91,.96),(-289.5,48.59,.92),
             (-286,48.24,.86),(-283,47.82,.78),(-280,47.24,.67),
             (-278,46.54,.56),(-276,45.50,.4),(-274.4,44.1,.22),
             (-273,42.6,.1),(-272,40.8,0),(-271.52,38.5,0),
             (-271.25,36,0),(-271.18,33.,0),(-271.14,30.,0),(-271.1,27.,0)]
    band=len(profile)+3
    for z in (24.6,24.,23.1,22.5,21.5,20.5,19.5,18.5,17.5,16.5,15.5,14.5,13.9,13.,12.4,11.6):
        profile.append((-271.1+.024*(27-z),z,0))
    y,z,seat=np.asarray(profile).T[:,:,None]
    u=np.linspace(0,1,53)[None,:]
    length=np.cumsum(np.hypot(np.diff(y[:,0],prepend=y[0,0]),
                              np.diff(z[:,0],prepend=z[0,0])))[:,None]
    fall=np.clip((length-27)/23,0,1)
    x=27+54*u+1.38*np.sin(length*.064+2.7*u)+fall*(2.1*u-.7)
    # Bridge the piping at x=44 instead of following the slot between seats.
    radius=(46-np.hypot(x-44,3.3))/45
    crown=5.66*(1-(1-radius**2)**.45)
    y=y+.58*np.sin(7*u+.4)*np.clip(1-length/16,0,1)
    z=z-seat*crown+np.clip((35-z)/23,0,1)*(
        1.14*np.cos(5*u+.7)+.42*np.sin(.43*x)-.48*u)
    phase=.402*x+.029*length+.77*np.sin(length*.092+x*.078)
    folds=(.78+1.02*fall)*(.5+.5*np.cos(phase))**2
    folds+=.28*(.5+.5*np.sin(1.69*phase-.075*length))**2
    thickness=1.86+.13*np.sin(phase+.3)+.09*np.cos(7*u+.09*length)
    dy,dz=np.gradient(y,axis=0),np.gradient(z,axis=0)
    norm=np.hypot(dy,dz)
    def layer(t):
        lift=folds+t*thickness
        return np.stack((x,y-lift*dz/norm,z+lift*dy/norm),axis=-1).reshape(-1,3)
    face,lining=layer(1),layer(0)
    rows,w=x.shape
    last=len(face)-1
    verts=[*face,*lining]
    panels={key:[] for key in ('Wine','Ochre','Cream')}
    # Pieced diamonds and running stitches replace cloth triangles in place.
    # The diagonal follows each chevron, so there is no floating decal layer.
    for j in range(rows-1):
        for i in range(w-1):
            a=j*w+i
            b,c,d=a+1,a+w+1,a+w
            panels['Wine'].append(tuple(len(face)+q for q in (d,c,b,a)))
            if band<=j<band+8 and 2<=i<50:
                h,v=(i-2)%8-3.5,j-band-3.5
                pair=((a,b,d),(b,c,d)) if h*v>0 else ((a,b,c),(a,c,d))
                for tri in pair:
                    dist=abs(h+sum(q%w-i for q in tri)/3-.5)+abs(v+sum(q//w-j for q in tri)/3-.5)
                    key='Cream' if dist<1 else 'Ochre' if 3<dist<4 else 'Wine'
                    panels[key].append(tri)
            else:
                key='Wine'
                if i in (1,50) or j in (band-3,band+10):
                    key='Ochre'
                elif j in (band-1,band+8) and i%2==0:
                    key='Cream'
                panels[key].append((a,b,c,d))

    # Roll the exposed edges around a narrow ochre cord, including the corners.
    rim=np.r_[0:w-1,w-1:last:w,last:last-w+1:-1,last-w+1:0:-w]
    middle=(face[rim]+lining[rim])*.5
    outward=np.cross(np.roll(middle,-1,axis=0)-np.roll(middle,1,axis=0),
                     face[rim]-lining[rim])
    outward/=np.linalg.norm(outward,axis=1,keepdims=True)
    previous=rim
    for t,bow,key in ((.17,.43,'Wine'),(.42,.60,'Wine'),(.58,.60,'Ochre'),
                      (.83,.43,'Wine'),(1,0,'Wine')):
        ring=rim+len(face)
        if bow:
            ring=np.arange(len(rim))+len(verts)
            verts.extend((1-t)*face[rim]+t*lining[rim]+bow*outward)
        for k in range(len(rim)):
            panels[key].append((previous[k],previous[k-1],ring[k-1],ring[k]))
        previous=ring

    # Thirteen bound wool brushes, with a buried root, pinched collar and
    # softly flared, fluted ends. The knots sit between the lozenges.
    for i in range(2,w-1,4):
        k=last-w+1+i
        root=(face[k]+lining[k])*.5
        lean=.68*sin(i*.69)
        drop=5.75+.48*cos(i*1.12)
        n=12
        for row,(t,r,key) in enumerate(((-.03,.31,'Cream'),(.16,.42,'Cream'),
                (.23,.58,'Cream'),(.32,.54,'Cream'),(.36,.43,'Ochre'),
                (.43,.43,'Ochre'),(.54,.62,'Cream'),(.92,.9,'Cream'),(1,.79,'Cream'))):
            start=len(verts)
            for q in range(n):
                angle=tau*q/n+.39*t
                ridge=(q%2)*max(0,(t-.43)/.57)
                rad=r*(1-.28*ridge)
                verts.append(root+(lean*t*t+rad*cos(angle),.48*t+.8*rad*sin(angle),
                                   -drop*t+.24*ridge))
            if row:
                for q in range(n):
                    a,b=start+q,start+(q+1)%n
                    panels[key].append((a,b,b-n,a-n))
            else:
                panels[key].append(tuple(range(start,start+n)))
        panels['Cream'].append(tuple(reversed(range(start,start+n))))

    # Reindex just the vertices used by each colour. Match the diagonals
    # used by Model.mesh for the unpatterned quads.
    points=np.asarray(verts)
    starts={k:len(v) for k,v in m.parts.items()}
    for key,polys in panels.items():
        triangles=[(f[0],f[i],f[i+1]) for f in polys for i in range(1,len(f)-1)]
        ids,index=np.unique(triangles,return_inverse=True)
        if key=='Wine':
            # Sample only the unpatterned wool between two motifs on the
            # runner. Mirror the weave along the cloth, including the drop.
            # Keep each row on the loom as it rolls over the seat edge.
            # Both sides use the same coordinates. The return is on the hem.
            def weave(v):
                return 1-2*np.abs((v%2)-1)
            row=np.arange(rows)[:,None]
            tex=np.stack(np.broadcast_arrays(562+11*weave(np.arange(w)/4),
                            907+14*weave((row+np.minimum(row,20))/4)),axis=-1)
            uv=tex.reshape(-1,2)[ids%len(face)]/1024
            m.mesh('Rug',points[ids],index.reshape(-1,3),uv=uv)
        else:
            m.mesh(key,points[ids],index.reshape(-1,3))
    _cap_uv(m,starts)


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


def lantern(m,x,y,z,scale=1.,suspended=False):
    """Turned reservoir, clear chimney, mantle and a pierced copper vent."""
    def at(a,r,h):
        return x+scale*r*cos(a),y+scale*r*sin(a),z+scale*h
    def turn(key,profile,caps=True,n=20):
        _turned(m,key,x,y,[(z+h*scale,r*scale) for h,r in profile],n,caps)
    turn('Graphite',[(0,8.2),(.4,9.45),(1.6,9.5),(2.3,8.85),(2.6,7.3),(4.1,7.3),
                     (5.7,6.6),(6.1,7.8),(6.65,7.8),(6.9,6.1)])
    turn('Brass',[(1.4,9.54),(1.8,9.54),(2.1,9.19),(2.4,8.84)],False)
    turn('Brass',[(6.85,4.1),(7.7,3.8),(8.2,2.9),(9.5,2.45),(9.85,2.9),(10.2,2.8)])
    turn('Black',[(10.2,1.35),(11.8,1.18)])
    # One open, two-sided glass skin. The dark bars and the flame remain
    # separately visible through it, including between the curved shoulders.
    turn('Pane',[(6.7,5.65),(7.8,5.85),(10.2,6.83),(12.3,7.04),(15.1,6.86),
                 (19.8,5.65),(22.6,5.24),(24.4,5.22)],False,24)
    # Rolled glass beads and short frosted facets catch the light even
    # against the dark rafters. The broad centre stays completely clear.
    for h,r in ((7.65,5.87),(21.72,5.43)):
        turn('Pane',[(h-.4,r-.11),(h-.18,r+.23),(h+.19,r+.24),(h+.42,r-.05)],False,24)
        turn('Ice',[(h-.08,r+.25),(h+.08,r+.25)],False,24)
    for k in range(12):
        a=(k+.5)*tau/12
        m.mesh('Frost',[at(a,5.69,20.06),at(a+.041,5.60,20.55),
                        at(a,5.52,21.03),at(a-.041,5.60,20.55)],[(0,1,2,3)],False)
    turn('Mantle',[(10.65,.53),(11.5,1.7),(12.95,2.06),(14.3,1.9),(16.2,1.37),
                   (17.7,.67),(19.65,.11)],True,14)
    turn('Graphite',[(23.4,5.36),(23.9,8.73),(24.6,8.9),(25.2,8.26),
                     (26.45,5.25),(28.7,5.12),(29.15,5.92),(29.72,5.85),(30.64,2.28)])
    turn('Brass',[(24.,8.81),(24.43,8.99),(24.67,8.96)],False)
    for i in range(12):
        a=tau*(i+.5)/12
        m.box('Black',at(a,5.19,27.56),(.23*scale,1.16*scale,1.49*scale),.1*scale,yaw=15+30*i)
    for i in range(4):
        a=tau*(i+.5)/4
        profile=[at(a,r,h) for h,r in ((3.9,7.14),(5.4,7.91),(11.,8.47),(19.,8.27),(24.1,7.56))]
        _pipe(m,'Graphite',profile,.51*scale,7)
        m.ball('Brass',profile[1],(.8*scale,)*3,8)
    if suspended:
        turn('Brass',[(30.5,2.29),(31.,2.43),(31.65,1.6),(33.,1.4)])
    else:
        arc=[at(pi/2,8.95*cos(j*pi/16),24.38+12.65*sin(j*pi/16)) for j in range(17)]
        _pipe(m,'Graphite',arc,.49*scale,7)
        for p in (arc[0],arc[-1]): m.ball('Brass',p,(.93*scale,)*3,8)


def towel(m,y,index):
    """A woven strip passes over the wall peg with unequal front and back hems."""
    body=('Teal','Wine')[index]
    length=(81.,67.)[index]
    width=(12.8,11.3)[index]
    n=24
    # Follow the full length of the loop, not a row of vertical bars.
    steps=[0,.03,.075,.14,.23,.34,.47,.59,.72,.82,.88,.907,.92,.944,.966,.98,1.]
    path=[(-1.,f,0.) for f in reversed(steps)]
    path.extend((-cos(j*pi/10),0.,sin(j*pi/10)) for j in range(1,10))
    path.extend((1.,f,0.) for f in steps)
    def sample(k,j):
        side,f,rise=path[k]
        u=2*j/n-1.
        slack=1.-(1.-f)**2.4
        phase=3.35*pi*u+.48*sin(6.*f+2.7*u+index)
        fold=(1.34*sin(phase)+.36*cos(2.*phase))*slack
        # The back panel clears the wooden wall and its horizontal brace.
        x=-226.18+2.04*side+fold*(1. if side>0. else .66)
        v=y+u*(2.3+(width-2.3)*slack)+1.08*sin(f*4.+index)*f
        h=185.+2.04*rise-f*(length-(9.2 if side<0. else 0.))
        return x,v,h+f*(1.53*u*u+.56*cos(phase)+.97*u*(-1 if index else 1))
    outer=np.array([[sample(i,j) for j in range(n+1)] for i in range(len(path))])
    inner=outer.copy()
    for i,(side,_,rise) in enumerate(path):
        inner[i,:,0]-=.28*side
        inner[i,:,2]-=.28*rise
    for i in range(len(path)-1):
        f=.5*(path[i][1]+path[i+1][1])
        key='Cream' if .907<f<.92 or .944<f<.966 else body
        vertices=np.concatenate((outer[i],outer[i+1],inner[i],inner[i+1]))
        r=n+1
        faces=[(j,j+r,j+r+1,j+1) for j in range(n)]
        faces.extend((j,j+1,j+r+1,j+r) for j in range(2*r,2*r+n))
        faces.extend(((0,2*r,3*r,r),(n,n+r,n+3*r,n+2*r)))
        if not i: faces.extend((j,j+1,2*r+j+1,2*r+j) for j in range(n))
        if i==len(path)-2:
            faces.extend((r+j,3*r+j,3*r+j+1,r+j+1) for j in range(n))
        m.mesh(key,vertices,faces)
    # Twisted pairs hang directly from the scalloped lower seam.
    for j in range(1,n,2):
        a=outer[-1,j]
        b=a+np.array((.19*sin(j),.25*cos(j),-1.6-.42*sin(j*1.76)))
        m.tube('Cream',a,b,.19,5)
        m.tube(body,b,b+(.07,.08,-.85),.17,5)


def bottle(m,x,y,z,mat,scale):
    """Three silhouettes with a recessed foot, real fill line and printed label."""
    radius,barrel,shoulder,neck,lip,fill={
        'Bottle': (4.85,14.2,18.3,1.92,26.,13.4),
        'Teal':   (5.48,12.4,16.3,2.28,21.,8.7),
        'Wine':   (4.26,16.7,20.1,1.66,28.,17.2),
    }[mat]
    def turn(key,profile,caps=True):
        _turned(m,key,x,y,[(z+h*scale,r*scale) for h,r in profile],24,caps)
    turn('Pane',[(.75,.41*radius),(.05,.81*radius),(0.,.92*radius),(.38,.98*radius),
                 (1.3,radius),(barrel,radius),(barrel+.8,.97*radius),
                 (shoulder-1.3,.74*radius),(shoulder-.47,neck+.38),(shoulder,neck),
                 (lip-1.7,neck),(lip-1.4,neck+.38),(lip-.33,neck+.42),
                 (lip,neck+.19),(lip,neck-.23),(lip-.8,neck-.24)],False)
    turn(mat,[(.62,radius*.79),(1.44,radius-.32),(fill-.27,radius-.32),
              (fill,radius-.42),(fill-.06,radius*.7)])
    turn('Bark',[(lip-1.,neck-.34),(lip+.77,neck-.32),(lip+.95,neck-.52)])
    turn('Brass',[(lip-1.32,neck+.44),(lip-.98,neck+.49),(lip-.68,neck+.46)],False)
    # An open label facing the aisle (-Y), with a gold border, a fir and snow.
    def patch(key,h1,h2,u1,u2,offset):
        def p(h,u):
            a=u-.5*pi
            return x+scale*(radius+offset)*cos(a),y+scale*(radius+offset)*sin(a),z+h*scale
        count=max(1,int(10*max(u1,u2)))
        pts=[p(h,w*(2.*j/count-1.)) for h,w in ((h1,u1),(h2,u2)) for j in range(count+1)]
        m.mesh(key,pts,[(j,j+1,j+count+2,j+count+1) for j in range(count)])
    patch('Paper',3.65,11.8,1.45,1.45,.065)
    for h in (4.,11.18): patch('Ochre',h,h+.24,1.42,1.42,.13)
    if mat=='Teal':
        patch('Teal',4.98,7.63,.045,.68,.18)
        patch('Teal',7.63,10.26,.68,.045,.18)
        patch('Paper',6.26,9.1,.07,.07,.28)
        patch('Paper',7.44,7.91,.29,.29,.27)
    else:
        for j in range(3): patch(mat,5.1+1.39*j,7.57+1.39*j,.71-.135*j,.045,.18+.03*j)
        patch('Ochre',10.22,10.81,.09,.09,.19)
