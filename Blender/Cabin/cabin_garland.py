"""Winter swag over the porch, in cabin-local centimetres."""
from collections import defaultdict
from math import cos, sin, pi, tau
from random import Random
import numpy as np
from geometry import unit


def _spine(y):
    return np.array([448.+1.4*cos(y*.074),y,264.-18.*cos(y*pi/264.)**2])


def _cone(m,x,y,z,phase):
    # A hanging fir cone. Successive whorls overlap like small cupped scales.
    t=m.tube
    t('Bark',(x-5.,y,z+3.3),(x,y,z),.5,5)
    t('Bark',(x,y,z),(x+.5,y+.45,z-8.8),1.46,7)
    for k in range(5):
        h=z-1.6*k
        for j in range(7):
            a=phase+j*tau/7+.43*k
            r=(2.65,3.,2.85,2.38,1.71)[k]
            def pt(d,w,b):
                return x+.1*k+d*cos(a)-w*sin(a),y+.09*k+d*sin(a)+w*cos(a),h+b
            vs=[pt(1.,-.6,0),pt(r,-r*.4,-1.7),pt(r+.26,0.,-2.85),
                pt(r,r*.4,-1.7),pt(1.,.6,0),pt(r+.31,0.,-1.5)]
            m.mesh('Heartwood' if (j+2*k)%4 else 'Resin',vs,
                   [(i,(i+1)%5,5) for i in range(5)],False)


def garland(m):
    # All variation is local, independent of the cabin's timber UV sequence.
    rand=Random(17015)
    batches=defaultdict(list)
    for y in range(-132,132,6):
        m.tube('Bark',_spine(y),_spine(y+6),1.86,6)
    for y in (-132,-66,0,66,132):
        p=_spine(y)
        m.tube('Graphite',(423.,y,p[2]+2.7),p,.9,6)
    # Branchlets are staggered around the central binding, with a denser
    # lower skirt. Needles have three faces and can be seen end-on.
    for i in range(95):
        y=-132+264*i/94
        s=1 if y<=0 else -1
        a=i*2.39996
        p=_spine(y)
        axis=np.array([5.4+3.65*cos(a),s*rand.uniform(8.7,16.3),9.2*sin(a)-1.9])
        q=p+axis
        m.tube('Bark',p,q,.39,4)
        along=unit(axis)
        across=unit(np.cross(along,[1.,0.,0.]))
        normal=np.cross(along,across)
        for k in range(23):
            f=(k+.25)/23
            root=p+f*axis
            angle=k*2.39996+a+rand.uniform(-.31,.31)
            radial=cos(angle)*across+sin(angle)*normal
            side=np.cross(radial,along)
            length=rand.uniform(3.2,5.1)*(1.-.33*f)
            tip=root+length*(.86*along+.63*radial)+np.array([.0,.0,-.52])
            width=rand.uniform(.24,.42)
            # Winding gives outward faces on both sides of each tapered blade.
            batches['Needles' if k%4 else 'Leaf'].append(
                (root-width*side,root+width*side,root+radial*.27,tip))
    for mat,blades in batches.items():
        vs=np.asarray(blades).reshape(-1,3)
        tris=np.array([(0,1,3),(1,2,3),(2,0,3)])
        fs=(4*np.arange(len(blades))[:,None,None]+tris).reshape(-1,3)
        m.mesh(mat,vs,fs,False)
    for i,y in enumerate((-112,-67,-23,27,73,118)):
        _cone(m,458.,y,_spine(y)[2]-2.8,.33*i)
    for i,y in enumerate(range(-123,131,31)):
        p=_spine(y)
        b=np.array([457.,y,p[2]+3.*cos(i*2.27)])
        m.tube('Bark',p,b,.4,4)
        for j in range(4):
            q=b+np.array([rand.uniform(.4,2.),1.79*cos(j*1.76),1.55*sin(j*1.76)])
            m.ball('Wine',q,(1.27,1.21,1.36),7)
            m.ball('Resin',q+np.array([1.13,0.,.42]),(.31,.35,.27),5)
    def wire(y):
        return 458.5+1.5*sin(y*.13),y,_spine(y)[2]+.32+4.6*sin(.092*y)
    # Small amber bulbs in brass sockets, with their own dark twisted cord.
    for y in range(-132,132,6):
        m.tube('Needles',wire(y),wire(y+6),.32,4)
    for y in range(-126,127,18):
        x,u,z=wire(y)
        m.tube('Graphite',(x,u,z),(x+1.9,u,z-1.65),.74,7)
        m.tube('Brass',(x+1.9,u,z-1.3),(x+1.9,u,z-2.27),1.22,7)
        m.ball('Amber',(x+1.9,u,z-3.68),(1.57,1.57,2.19),8)
