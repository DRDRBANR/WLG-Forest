"""Hand-shaped Chesterfield and a woven kilim for the TV corner.

Plan coordinates (right, down, up), centimetres. The leather is shaped at
the button holes, the piping follows the cushions and the rug is part of
the visible set only. The game supplies a single simple sofa collider.
"""
import numpy as np
from math import cos, sin, pi


def _unit(a):
    return a / np.maximum(1.e-8, np.linalg.norm(a, axis=-1, keepdims=True))


def _smooth(x):
    x = np.clip(x, 0., 1.)
    return x*x*(3.-2.*x)


def _surface(m, mat, rows, wrap=False, reverse=False, close=False):
    a = np.asarray(rows, dtype=float)
    h, w, _ = a.shape
    p = [(i*w+j, i*w+(j+1)%w, (i+1)*w+(j+1)%w, (i+1)*w+j)
         for i in range(h-1) for j in range(w if wrap else w-1)]
    v = a.reshape(-1, 3).tolist()
    if close:
        v.extend((a[0].mean(axis=0).tolist(),a[-1].mean(axis=0).tolist()))
        for i in range(w):
            j = (i+1)%w
            p.append((h*w,j,i))
            p.append((h*w+1,(h-1)*w+i,(h-1)*w+j))
    if reverse:
        p = [face[::-1] for face in p]
    m.mesh(mat, v, p, smooth=True)


def _welt(m, mat, path, r=.31, closed=False):
    """One continuous cord along each upholstery seam."""
    p = np.asarray(path, dtype=float)
    if closed:
        p = np.concatenate((p,p[:1]))
    t = _unit(np.gradient(p, axis=0))
    if closed:
        t[-1] = t[0] = _unit(p[1]-p[-2])
    u = [np.eye(3)[np.argmin(np.abs(t[0]))]]
    for d in t:
        u.append(_unit(u[-1]-d*np.dot(u[-1],d)))
    u = np.asarray(u[1:])
    if closed:
        u[-1] = u[0]
    v = np.cross(t,u)
    a = np.arange(6)[None, :, None]*(pi/3)
    _surface(m,mat,p[:,None,:]+r*(u[:,None,:]*np.cos(a)+v[:,None,:]*np.sin(a)),True)


def _back(m):
    # The valleys of two families of diagonal gathers meet at the buttons.
    xs = np.linspace(-101.5,101.5,197)
    zs = np.linspace(37.,79.6,43)[:,None]
    u,v = xs/20., (zs-46.)/10.2
    a,b = np.abs(np.sin(pi*(u+v*.5))),np.abs(np.sin(pi*(u-v*.5)))
    puff = (a*b)**.53
    dimple = np.exp(-(a*a+b*b)*5.5)
    tension = _smooth((zs-37.)/9.)*_smooth((79.6-zs)/2.8)
    y = (17.+.094*(zs-37.) - (.36*np.cos(xs*.14)) +
         tension*(2.14*dimple-3.68*puff+.12*np.sin(v*17.+u*8.)))
    def row(y,z):
        return np.stack((390.+xs, 318.+y+0*xs, z+0*xs),axis=-1)
    upholstery = [row(19.,21.),row(17.5,32.)]
    upholstery.extend(row(d,z) for d,z in zip(y,zs[:,0]))
    # A scroll wraps over the top and down to a full, upholstered rear.
    top = [(20.9,82.),(22.,85.),(24.,88.5),(27.,91.),(31.,92.95),
           (35.,93.7),(39.,93.5),(43.,92.),(46.4,89.),(48.5,85.),
           (49.3,81.),(49.4,77.),(49.,72.),(48.4,39.),(47.8,24.),
           (47.,21.),(45.,19.),(22.,19.),(19.,21.)]
    for depth,height in top:
        x = xs/101.5
        upholstery.append(row(depth-2.0*x**12*_smooth((depth-36.)/10.),
                            height-1.6*x**10*_smooth((height-78.)/12.)))
    _surface(m,'Saddle',upholstery)
    for k in (0,-1):
        rim = [p[k].tolist() for p in upholstery[:-1]]
        n = len(rim)
        rim.append(np.mean(rim,axis=0).tolist())
        cap = [(n,j,(j+1)%n) for j in range(n)]
        m.mesh('Saddle',rim,cap if k==0 else [t[::-1] for t in cap],smooth=False)
    _welt(m,'Piping',row(43.1-1.41*(xs/101.5)**12,92.2-1.6*(xs/101.5)**10)[::4],.34)
    # Tufting tacks with a leather-covered collar and antiqued brass centre.
    for j in range(4):
        z = 46.+10.2*j
        for x in range(-80-10*(j%2),91,20):
            depth = 318.+17.+.094*(z-37.)-.36*cos(x*.14)
            m.ball('Piping',(390.+x,depth+.81,z),(1.56,1.1,1.53),n=10)
            m.ball('Brass',(390.+x,depth-.1,z),(.91,.42,.90),n=9)
    # Vertical double seams on the back anchor the three cushion divisions.
    for x in (-93.,-31.3,31.3,93.):
        _welt(m,'Piping',[(390.+x,318.+d-2.*(x/101.5)**12,h)
                           for d,h in top[7:15]],.25)


def _arm(m,s):
    # Cross section runs from the base to the outside of the scroll, then
    # rolls in to a narrow waist beside the seat. The rolled edge continues
    # around the front instead of ending in a cut circular cylinder.
    section = np.array([
        (96.,20.),(100.,18.),(116.,18.),(119.,19.),(121.,22.),(121.5,29.),
        (120.9,41.),(121.1,49.),(122.9,58.),(125.1,65.),(126.55,70.),
        (126.8,74.),(126.,78.),(124.3,81.7),(122.,84.8),(119.,87.2),
        (115.,88.85),(110.8,89.6),(106.7,89.3),(102.8,88.1),(99.3,86.2),
        (96.5,83.5),(94.4,80.2),(93.2,76.8),(93.,73.),(93.7,69.2),
        (95.1,66.),(97.4,62.),(99.,57.),(99.1,50.),(97.,36.),(95.,28.),
        (94.6,23.)])
    center = np.array([108.,58.])
    def ring(d,f):
        x,z = (center+(section-center)*f).T
        x = x-.86*_smooth((d+26.)/72.)*_smooth((x-118.)/9.)
        z = z+3.1*_smooth((d+22.)/63.)*_smooth((z-58.)/30.)
        return np.stack((390.+s*x,318.+d+0*z,z),axis=-1)
    rows = [ring(d,f) for d,f in [(-50.65,.18),(-50.5,.51),(-50.2,.83),
           (-49.6,.917),(-48.4,.963),(-46.35,.992),(-43.,1.),(-29.,1.),
           (-7.,1.),(9.,1.),(22.,1.),(37.,1.),(43.,.994),(47.,.969),
           (49.7,.916),(50.2,.805),(50.5,.51),(50.6,.22)]]
    _surface(m,'Saddle',rows,True,reverse=s>0,close=True)
    _welt(m,'Piping',ring(-49.3,.932),.42,True)
    _welt(m,'Piping',ring(49.92,.887),.36,True)
    for k in (8,26):
        _welt(m,'Piping',[p[k] for p in rows[5:14]],.31)
    # Space the nailheads by length rather than faceting density.
    path = ring(-50.38,.819)
    path = np.concatenate((path,path[:1]))
    length = np.r_[0.,np.cumsum(np.linalg.norm(np.diff(path,axis=0),axis=-1))]
    for d in np.arange(0.,length[-1]-1.,4.7):
        centre = [np.interp(d,length,v) for v in path.T]
        m.ball('Brass',centre,(.676,.48,.678),n=7)
    a = np.linspace(0.,2.55*pi,43)
    r = np.linspace(9.8,.85,len(a))
    _welt(m,'Piping',[(390.+s*(109.+v*cos(t)),267.27,72.6+v*sin(t)) for v,t in zip(r,a)],.33)
    m.ball('Brass',(390.+s*109.,267.,72.6),(1.,.51,1.),n=9)


def _seat(m,i):
    # A superellipse has no hard seam where the side and radius meet.
    t = np.arange(64)*pi/32.
    def soft(x):
        return np.sign(x)*np.abs(x)**.285
    u,v=soft(np.cos(t)),soft(np.sin(t))
    def ring(size,z):
        x = u*30.9*size
        y = v*33.44*size
        x += .24*np.sin(y*.19+i*2.35)*u*u
        y += .39*np.cos(x*.17+i*1.83)*v*v
        h = z + .34*np.sin(x*.115+i*2.2)*np.cos(y*.14)
        # Shallow gather marks taper away from the top welting.
        h -= (.34*np.sin((x+y)*.46+i)**10+.14*np.cos(y*.64))*_smooth((z-37.)/6.)*size**9
        return np.stack((390.+62.45*i+x,302.4+y,h),axis=-1)
    profile = [(.40,23.5),(.79,23.6),(.915,24.),(.965,25.),
               (.988,27.1),(1.,31.),(1.,36.),(.997,38.2),
               (.984,40.5),(.958,42.),(.92,43.),(.837,44.3),
               (.67,45.55),(.41,46.6),(.21,46.9),(.055,47.1)]
    _surface(m,'Saddle',[ring(u,z) for u,z in profile],True,close=True)
    _welt(m,'Piping',ring(.972,41.53),.355,True)
    _welt(m,'Piping',ring(.991,27.),.298,True)


def _base(m):
    # Turned walnut bun feet terminating in a tiny brass shoe.
    for dx in (-108.,108.):
        for dy in (-39.,39.):
            a = np.arange(12)*pi/6
            def ring(z,r):
                return np.stack((390.+dx+r*np.cos(a),318.+dy+r*np.sin(a),z+0*a),axis=-1)
            _surface(m,'Walnut',[ring(z,r) for z,r in [
                (.73,5.1),(1.65,5.45),(3.,4.8),(4.1,6.6),
                (5.7,7.41),(7.7,6.8),(9.,5.6),(11.2,7.4)]],True,close=True)
            _surface(m,'Brass',[ring(z,r) for z,r in [(1.26,5.5),(2.08,5.5)]],True)
    m.box('Walnut',(390.,318.,11.1),(241.,93.,4.75),bevel=1.64)
    m.box('Saddle',(390.,318.,18.5),(244.,96.,14.7),bevel=4.4)
    for z in (14.2,22.):
        _welt(m,'Piping',[(390.+x,269.8,z) for x in (-97.,0.,97.)],.34)
    for x in range(-90,91,9):
        m.ball('Brass',(390.+x,269.76,18.),(.64,.39,.64),n=7)


def _kilim(m):
    # A muted field and nested diamonds reminiscent of a hand-woven northern
    # runner. The pile stays below the feet and the collision floor.
    m.box('Teal',(391.,259.5,.245),(314.,285.,.49),bevel=.18)
    triangles = {}
    def patch(mat,z,xy):
        v,f = triangles.setdefault(mat,([],[]))
        i = len(v)
        v.extend((x,y,z) for x,y in xy)
        f.extend((i,i+j,i+j+1) for j in range(1,len(xy)-1))
    def rectangle(mat,z,x,y,w,h):
        patch(mat,z,[(x-w,y-h),(x+w,y-h),(x+w,y+h),(x-w,y+h)])
    def diamond(mat,z,x,y,w,h):
        patch(mat,z,[(x-w,y),(x,y-h),(x+w,y),(x,y+h)])
    for step,mat,d in [(.505,'Ochre',2.2),(.521,'Wine',3.65),(.538,'Cream',16.),
                       (.552,'Teal',17.15),(.567,'Ochre',22.6),(.580,'Teal',23.6)]:
        rectangle(mat,step,391.,259.5,157.-d,142.5-d)
    for side in (-1,1):
        y = 259.5+side*132.7
        x = 391.+side*147.
        for i in range(-10,11):
            diamond('Ochre',.547,391.+14.*i,y,5.6,4.2)
            diamond('Wine',.573,391.+14.*i,y,2.4,2.)
        for i in range(-8,9):
            diamond('Ochre',.547,x,259.5+14.7*i,4.2,5.6)
            diamond('Wine',.573,x,259.5+14.7*i,2.,2.4)
        # Ragged clusters of wool fringe along the two short ends.
        for i in range(-62,63):
            x = 391.+2.45*i
            dy = 1.65+.54*cos(i*68.)
            rectangle('Cream',.114,x,259.5+side*(142.3+dy),.745,dy+.25)
            rectangle('Ochre',.17,x+.12,259.5+side*(142.5+dy),.21,dy*.96)
    for i in range(-2,3):
        x = 391.+i*52.
        for y in (203.,316.):
            a,b,c = ('Wine','Ochre','Cream') if i%2==0 else ('Ochre','Wine','Ochre')
            for mat,z,w,h in [(a,.594,25.5,50.),(b,.607,22.,44.),('Teal',.621,20.7,41.),
                              (c,.636,15.2,27.),(a,.65,12.4,23.5),('Teal',.668,8.,14.)]:
                diamond(mat,z,x,y,w,h)
            for j in (-1,1):
                diamond(c,.638,x,y+34.*j,2.2,3.8)
                diamond('Cream',.68,x+j*4.,y,3.,2.)
                diamond('Cream',.68,x,y+j*6.,1.8,5.)
            diamond('Ochre',.691,x,y,1.8,2.3)
    for i in range(-2,2):
        x = 391.+(i+.5)*52.
        for y in (156.,259.5,362.):
            diamond('Wine',.611,x,y,12.,15.)
            diamond('Ochre',.63,x,y,7.,10.)
            diamond('Wine',.65,x,y,3.,6.)
    for mat,(verts,faces) in triangles.items():
        m.mesh(mat,verts,faces,smooth=False)


def _remote(m):
    # A two-piece remote on the right cushion. Soft keys sit above the lip.
    x, y = 452.45, 302.4
    m.box('Graphite', (x, y, 47.49), (5.5, 18.2, 1.8), .68)
    m.box('Black', (x, y, 48.26), (5.32, 18, .47), .21)
    m.box('Wine', (x, y-9.08, 47.6), (3.3, .32, .72), .12)
    m.tube('Brass', (x, y-2, 48.45), (x, y-2, 48.78), 1.82, n=20)
    m.tube('Graphite', (x, y-2, 48.76), (x, y-2, 48.92), 1.63, n=20)
    m.tube('Cream', (x, y-2, 48.89), (x, y-2, 49.06), .82, n=16)
    for i, mat in enumerate(('Wine', 'Ochre', 'Teal', 'Cobalt')):
        m.box(mat, (x-1.89+1.26*i, y-5.22, 48.61), (.96, .8, .36), .15)
    for row in range(4):
        for col in (-1, 0, 1):
            m.box('Graphite', (x+col*1.52, y+1.62+row*1.71, 48.61), (1.25, 1, .41), .18)
    m.ball('Wine', (x-1.5, y-7.35, 48.51), (.69, .69, .32), n=10)


def make(m):
    _remote(m)
    _kilim(m)
    _base(m)
    _back(m)
    for s in (-1,1):
        _arm(m,s)
    for i in (-1,0,1):
        _seat(m,i)

