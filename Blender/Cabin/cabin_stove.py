"""Cabin stove in centimetres. The open mouth faces the aisle (+X)."""
from math import cos, sin, sqrt, pi, tau
from random import Random
import numpy as np
from geometry import unit
from kitchen import _pipe


def _arch(m, mat, back, front, span, top, bottom, trim):
    # Offset iron profiles are open through the centre, including the arch.
    def contour(d, x):
        r=span+d
        return [(x,-110-r,bottom-d),(x,-110+r,bottom-d)]+[
            (x,-110+r*cos(j*pi/20),82+(top-82+d)*sin(j*pi/20)) for j in range(21)]
    rings=[contour(d,x) for d,x in ((0,back),(0,front),(trim,front),(trim,back))]
    n=len(rings[0])
    faces=[]
    for i in range(4):
        a,b=i*n,(i+1)%4*n
        for j in range(n):
            k=(j+1)%n
            faces.append((a+j,b+j,b+k,a+k))
    m.mesh(mat,sum(rings,[]),faces,False)


def _log(m, rand, p, q, radius):
    # Charred, split billets, with a continuous hot underlayer exposed by
    # longitudinal checks and staggered breaks across the bark.
    p,q=np.asarray(p),np.asarray(q)
    axis=unit(q-p)
    u=unit(np.cross(axis,[0.,0.,1.]))
    v=np.cross(axis,u)
    n=11
    m.tube('Cinder',p,q,radius*.916,n)
    for i in range(n):
        def point(k,t,r):
            angle=k*tau/n
            return p+(q-p)*t+(u*cos(angle)+v*sin(angle))*r*radius
        seams=[0.,rand.uniform(.16,.33),rand.uniform(.44,.67),rand.uniform(.77,.90),1.]
        for j,(a,b) in enumerate(zip(seams,seams[1:])):
            r=rand.uniform(.96,1.05)
            edge=rand.uniform(.008,.052)
            vs=[]
            for depth in (r,.825):
                for f,h in ((.015,a+.004),(.99,a+.007),(1.-edge,b-.007),(edge,b-.004)):
                    vs.append(point(i+f,h,depth))
            mat=rand.choice(('Black','Bark','Bark','Graphite'))
            m.mesh(mat,vs,[(0,1,2,3),(4,5,1,0),(5,6,2,1),(6,7,3,2),(7,4,0,3)],False)
    for end,side in ((q,axis),(p,-axis)):
        m.tube('Bark',end,end+.13*side,radius*.97,n)
        m.tube('Heartwood',end+.12*side,end+.19*side,radius*.74,n)
        m.tube('Resin',end+.19*side,end+.24*side,radius*.45,n)
        e=end+.25*side
        m.tube('Black',e+u*.36*radius,e-u*.8*radius+v*.11*radius,.16,4)


def _grille(m):
    # Cast iron arch, narrow brass pinstripe and a raised inner return.
    _arch(m,'Black',-296.,-286.,32.6,92.,44.2,6.65)
    _arch(m,'Brass',-286.2,-285.42,36.75,96.15,40.05,.86)
    _arch(m,'Graphite',-286.2,-284.64,32.6,92.,44.2,1.63)
    for z in (46.4,52.8):
        m.tube('Graphite',(-284,-144,z),(-284,-76,z),1.08,8)
    for s in (-1,1):
        for d in (10.4,24.6):
            y=-110+s*d
            z=82.+10.*sqrt(1.-(d/32.6)**2)
            m.tube('Black',(-284.8,y,45.),(-284.8,y,z+.45),.88,7)
            for h in (49.5,z-5.8):
                m.tube('Brass',(-284.8,y,h-.74),(-284.8,y,h+.74),1.19,7)
        # Paired shepherd's crooks curl back into open scrolls behind the bars.
        for center,height,size,flip in ((17.6,68.,6.25,1),(17.6,76.,6.25,-1)):
            def spot(a,b): return -284.45,-110+s*a,b
            points=[spot(center-size,height-8*flip)]
            for j in range(21):
                f=j/20
                angle=pi-1.86*pi*f
                r=size*(1.-.77*f*f)
                points.append(spot(center+r*cos(angle),height+flip*r*sin(angle)))
            _pipe(m,'Graphite',points,[.83-.36*(j/21)**3 for j in range(22)],6)
            m.ball('Black',points[-1],(.86,.86,.86),6)
    # Two distinct hinges and the opposing turned handle.
    for z in (53.,81.):
        m.tube('Black',(-286,-149,z-4),(-286,-149,z+4),2.,9)
        m.tube('Brass',(-286,-149,z-1),(-286,-149,z+1),2.17,9)
        m.box('Graphite',(-287.,-151.,z),(5,9,3),.45)
    for z in (58.,78.):
        m.tube('Brass',(-289,-73.8,z),(-278,-73.8,z),1.27,8)
    m.tube('Bark',(-278,-73.8,56.2),(-278,-73.8,79.8),2.02,10)
    for z in (56.2,79.8):
        m.tube('Brass',(-278,-73.8,z-.72),(-278,-73.8,z+.72),2.11,9)


def firebox(m):
    b,t=m.box,m.tube
    rand=Random(62031)
    # Back and sides enclose a real 74 cm deep chamber. The flue, kettle,
    # four feet and floor hearth are supplied by interior._stove.
    b('Graphite',(-375.7,-110,65.),(5.6,94,94),1.7)
    for s in (-1.,1.):
        b('Graphite',(-335.,-110+43.*s,65.),(83,8.,94),1.45)
        b('Black',(-333.,-110+38.5*s,68.),(74,1.9,53),.35)
        b('Graphite',(-302.,-110+38.*s,67.),(17,9.5,65.),.9)
        for x in (-364,-344,-324):
            b('Black',(x,-110+47.*s,64.),(1.9,1.65,68.),.66)
    b('Graphite',(-336.,-110,31.),(85,94,26.),1.8)
    b('Graphite',(-336.,-110,101.5),(85,94,17.),1.5)
    b('Black',(-336.,-110,43.2),(77,77,2.),.6)
    b('Black',(-372.,-110,68.),(3.,78,51.),.7)
    # Fill just the spandrels above the opening. Nothing spans the aperture.
    for j in range(20):
        def point(i,z):
            a=pi*i/20
            return -110+32.6*cos(a),94.5 if z else 82.+10.*sin(a)
        poly=[point(j,0),point(j,1),point(j+1,1),point(j+1,0)]
        vs=[(x,y,z) for x in (-311.,-294.) for y,z in poly]
        m.mesh('Graphite',vs,[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],False)
    for z in (20,110):
        b('Black',(-336,-110,z),(93,102,6),1.4)
        b('Brass',(-336,-110,z+3.1),(91,100,1.1),.5)
    b('Black',(-292.,-110.,31.),(4.6,63.,12.),1.2)
    for y in range(-134,-84,6):
        b('Graphite',(-289.5,y,31.),(2.1,2.1,8.2),.53,tilt=16)
    t('Brass',(-288.,-110,31),(-283.,-110,31),1.5,10)
    t('Black',(-283.,-116,31),(-283.,-104,31),1.6,9)
    # The low front billet remains visible under the arch to a standing player.
    for y in (-131,-91):
        t('Graphite',(-349,y,49),(-296,y,49),1.55,7)
        t('Black',(-296,y,44),(-296,y,55),1.42,7)
    for k in range(55):
        x,y=rand.uniform(-345,-296),rand.uniform(-140,-80)
        mat=rand.choice(('Black','Graphite','Bark','Crimson','Cinder','Amber'))
        m.ball(mat,(x,y,rand.uniform(44.,47.4)),(rand.uniform(2,5),rand.uniform(2,4),rand.uniform(1,2.5)),6)
    _log(m,rand,(-333,-137,55.),(-329,-83,55.),5.15)
    _log(m,rand,(-314,-138,55.),(-309,-84,54.8),4.77)
    _log(m,rand,(-339,-134,63.4),(-309,-105,64.1),4.15)
    _log(m,rand,(-298,-135,53.8),(-297,-85,53.8),3.42)
    _grille(m)
