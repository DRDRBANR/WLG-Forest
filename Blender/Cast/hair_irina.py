"""Irina's swept part, face framing waves and tapered shoulder-length layers.

All dimensions use build_cast's centimetres. The hair shares the existing
Espresso and Silk materials and stays on the head bone with the headphones.
"""
import numpy as np
from numpy import cos, sin, pi


def make_hair(model):
    if __package__:
        from .build_cast import curve, smooth, unit
    else:
        from build_cast import curve, smooth, unit

    h = model.height
    rng = np.random.default_rng(4113)
    dark, light = 'Espresso', 'Silk'
    # A recessed, dark foundation. The hairline dips just below the part.
    t = np.linspace(0.,2*pi,96,endpoint=False)
    edge = 1.012+.69*(1.-cos(t))+.018*sin(9*t)+.012*cos(15*t)
    a = edge*np.linspace(1.,.002,28)[:,None]
    cap = np.stack((12.17*sin(t)*sin(a),h-15.5+16.06*cos(a),
                    13.13*cos(t)*sin(a)),axis=-1)
    model.surface(dark,cap,'head')

    # Comb guides from the front of the part towards the nape. The first
    # two have a broad S over the shoulder, the rest slip behind the ear.
    guides = np.array([
        [(0,-7.68,11.02),(2.8,-7.05,11.35),(6.1,-8.6,10.48),
         (8.2,-12.1,8.48),(9.05,-17.5,8.08),(9.86,-23.9,8.97),
         (11.24,-30.3,11.65),(10.75,-36.7,14.4),(8.62,-42.9,15.87),
         (8.75,-46.8,16.3),(7.64,-49.5,16.5)],
        [(0,-3.15,8.6),(3.8,-3.23,9.78),(8.12,-6.1,9.14),
         (10.56,-11.2,7.23),(11.06,-17.5,6.41),(11.44,-24.,7.53),
         (12.68,-30.2,10.57),(13.07,-37.,13.22),(11.52,-43.9,15.15),
         (10.24,-48.9,16.9),(11.1,-52.5,17.2)],
        [(0,.18,3.8),(4.54,-.54,4.62),(9.48,-4.58,4.25),
         (11.54,-10.51,3.72),(12.04,-17.7,3.63),(11.96,-24.,4.6),
         (13.55,-30.6,7.5),(14.66,-37.4,11.26),(14.32,-44.3,13.2),
         (13.45,-48.9,14.23),(11.86,-51.8,15.97)],
        [(0,.23,-2.16),(4.25,-.6,-2.6),(9.49,-4.46,-3.21),
         (11.7,-10.34,-3.36),(12.12,-17.4,-3.94),(12.8,-24.6,-3.96),
         (14.2,-31.6,-5.7),(15.26,-37.8,-8.5),(16.01,-44.5,-11.65),
         (15.25,-50.35,-13.31),(13.56,-55.4,-14.31)],
        [(0,-2.41,-8.15),(3.6,-3.78,-9.6),(7.2,-7.3,-10.4),
         (9.5,-12.2,-10.52),(10.05,-17.2,-10.45),(10.49,-24.3,-10.26),
         (11.55,-32.6,-11.02),(12.43,-39.5,-13.38),(11.85,-46.3,-14.61),
         (10.1,-51.2,-15.04),(10.72,-57.7,-15.)],
        [(0,-2.8,-8.26),(.18,-4.51,-10.5),(.37,-8.,-13.),
         (.34,-12.1,-14.36),(.44,-17.4,-14.65),(.62,-24.4,-13.7),
         (.34,-32.1,-13.82),(.87,-39.5,-14.4),(.02,-46.3,-15.02),
         (.64,-52.,-15.51),(.11,-57.1,-15.41)]
    ])
    comb = curve(guides.reshape(len(guides),-1),12).reshape(-1,11,3)
    for sign in (-1,1):
        # A continuous underlayer joins both sides along an offset part.
        # It covers the spaces between the roots without a visible scalp strip.
        locks = comb.copy()
        k = np.arange(len(locks))[:,None]
        locks[:,:,0] *= sign
        locks[:,:4,0] += np.array([-1.45,-1.02,-.43,-.11])*smooth((56.-k)/35.)
        locks[:,:3,1] += sign*np.array([0.,.39,.26])*smooth((25.-k)/14.)
        roots = np.stack([curve(g[:4],5) for g in locks[:34]])
        out = unit((roots+[0,15.5,0])*[1.,.83,1.])
        roots += out*np.interp(np.arange(16),[0,1,3,6,10,15],
                               [.12,.51,.69,.52,.33,-.51])[None,:,None]
        roots[:,:,1] += h
        model.surface(dark,roots,'head',loop=False,reverse=sign<0)

        for i,k in enumerate([0,3,6,9,12,16,20,24,28,33,38,43,48,52,56,60]):
            g = locks[k].copy()
            phase = rng.uniform(0.,2*pi)
            front = k<27
            g[6:,0] += rng.uniform(-.72,.72)+sin(phase+np.arange(5)*.8)*.57
            g[7:,1] += np.linspace(0.,rng.uniform(-2.9,3.8),4)
            g[7:,2] += rng.uniform(-.38,.38)
            if front:
                # Break the bilateral symmetry of the curl over the collar.
                g[6:,0] += np.array([-.31,.18,.84,1.12,-.14])
                g[7:,1] += sign*np.linspace(0.,1.24,4)
                g[9:,0] += sin(phase)*np.array([.48,1.83])
            path = curve(g,3)
            u = np.linspace(0.,1.,len(path))
            tangent = unit(np.gradient(path,axis=0))
            normal = unit((path+[0,15.5,0])*[1.,.83,1.])
            outward = np.array([sign*.26,0.,1. if front else -1.])
            normal += (outward-normal)*smooth((u[:,None]-.31)/.36)
            side = unit(np.cross(tangent,normal))
            normal = np.cross(side,tangent)
            width = np.interp(u,[0,.08,.23,.49,.75,.86,.95,1],
                              [.19,1.34,1.53,1.48,1.61,1.14,.47,.008])
            if k>=24:
                width *= 1.46
            depth = width*(.55 if front else .59)
            width *= 1.+.065*sin(15*u+phase)
            path[:,1] += h
            # Flattened sections and shallow longitudinal ridges prevent the
            # broad locks from reading as round tubes in grazing light.
            def point(angle):
                wave = 1.+.035*cos(7*angle+phase+u*3)+.018*cos(11*angle-u*4)
                return (path+side*(width*sin(angle))[:,None]
                        +normal*(depth*cos(angle)*wave)[:,None])
            section = np.stack([point(t) for t in np.arange(16)*pi/8],axis=1)
            model.surface(light if i in (0,3,6,12) else dark,section,'head')
            # Slender strands follow each surface, separate near the ends
            # and taper to a point. Use fewer strands on the hidden layers.
            for j in range(4 if i<7 else 2):
                offset = rng.uniform(-1.35,1.35)
                angle = offset+.16*sin(phase+j+u*6.4)
                line = point(angle)
                splay = smooth((u-.59)/.41)
                line += side*(splay*rng.uniform(-.78,.78))[:,None]
                line += normal*(.032+splay*rng.uniform(-.04,.46))[:,None]
                line[:,1] -= splay*rng.uniform(-.7,1.32)
                radius = rng.uniform(.033,.073)*(.04+.96*sin(pi*u)**.47)
                model.rope(dark if i in (0,3,6,12) or j==2 else light,
                           line,radius,'head',n=5,samples=1,flat=.78)
        # A few shorter locks break away from the face and merge again
        # above the shoulder. The longest tips fall separately on the knit.
        for j in range(4):
            g = locks[j,1:10].copy()
            g[:,0] += sign*np.array([0.,-.25,-.53,-.42,-.75,-1.46,-1.82,-.66,-1.4])
            g[:,1] += h+np.linspace(.1,2.1*j-3.1,9)
            g[:,2] += np.array([.51,.7,.76,.98,.44,.49,.57,1.14,1.38])
            g[:,0] += .43*sin(np.arange(9)*1.12+sign*j)
            r = np.array([.01,.10,.13,.115,.092,.121,.1,.049,.004])*(1. if j==0 else .52)
            model.rope(light if j==0 else dark,g,r,'head',n=7,samples=4,flat=.54)
    model.headset()
