"""Generate the WLG frozen lake in local metres. Run with Python 3.10+ and NumPy.

Position IceSurface at the lake centre, with its top at the waterline. The
displaced coastline is shared with generate.shore. Scaling and moving the mesh
scales and moves the ice pattern and snow-covered rim together.
"""
from pathlib import Path
import math
import random

import numpy as np

import dusk_surface as surface
import generate as base

OUT = Path(__file__).resolve().parents[1] / 'Data' / 'Boreal'
N = 2048
RX, RY = 53., 38.
SEED = 26001226
TAU = math.tau


def coast(x, y):
    """Same signed shore coordinate in both scalar metres and texture space."""
    return (np.hypot(x / 48, y / 34) + .052 * np.sin(.116*(x+2) + .092*(y-4))
            + .034 * np.cos(.108*(x+2) - .143*(y-4)))


def lake():
    # A single winding, with vertices on the footprint rather than a giant
    # square hidden below the map. All triangles have an identical UV basis.
    sides = 384
    theta = np.arange(sides) * TAU / sides
    dx, dy = 48*np.cos(theta), 34*np.sin(theta)
    lo, hi = np.full(sides, .90), np.full(sides, 1.10)
    for _ in range(24):
        r = (lo + hi) / 2
        inside = coast(dx*r, dy*r) < 1.
        lo, hi = np.where(inside, r, lo), np.where(inside, hi, r)
    x, y = dx*(lo+hi)/2, dy*(lo+hi)/2
    assert np.abs(coast(x, y)-1.).max() < 1.e-6
    assert max(abs(base.shore(a+2, b-4)-1) for a,b in zip(x,y)) < 1.e-6
    pos = np.vstack([[0., 0., 0.], np.column_stack([x, y, x*0])])
    uv = .5 + pos[:, :2]/[2*RX, 2*RY]
    assert np.all((uv > 0) & (uv < 1))
    normal = np.zeros_like(pos)
    normal[:,2] = 1.
    ring = np.arange(1, sides+1)
    faces = np.column_stack([ring*0, ring, np.roll(ring, -1)])
    surface.glb('IceSurface', pos, normal, uv, faces)


def fractures():
    """Soft narrow ridges with smaller secondary breaks and trapped bubbles."""
    rng = random.Random(SEED+22)
    un = rng.uniform
    seam = np.zeros((N, N), dtype='f')
    air = seam.copy()

    def stroke(p, q, radius, value):
        x, y = p
        tx, ty = q
        a, b = max(0, int(min(x,tx)-4)), min(N, int(max(x,tx)+5))
        c, d = max(0, int(min(y,ty)-4)), min(N, int(max(y,ty)+5))
        if a >= b or c >= d:
            return
        dx, dy = tx-x, ty-y
        i = np.arange(a,b,dtype='f')[None,:] - x
        j = np.arange(c,d,dtype='f')[:,None] - y
        t = np.clip((i*dx+j*dy)/max(.001, dx*dx+dy*dy), 0., 1.)
        s = ((i-t*dx)**2 + (j-t*dy)**2)
        profile = value * np.exp(-s/(.27+radius**2)) * min(1., radius*2.7)
        np.maximum(seam[c:d,a:b], profile, out=seam[c:d,a:b])

    def fault(p, direction, length, radius, strength, depth):
        left = length
        a = direction
        while left > .5 and -5 < p[0] < N+5 and -5 < p[1] < N+5:
            step = min(left, un(4., 22.) if depth == 0 else un(8., 46.))
            a += un(-.25, .25) + .14*(direction-a)
            q = (p[0]+step*math.cos(a), p[1]+step*math.sin(a))
            fade = (.13+.87*left/length)**.43
            mid = ((p[0]+q[0])*.5+un(-1,1), (p[1]+q[1])*.5+un(-1,1))
            stroke(p, mid, radius*fade, strength*fade)
            stroke(mid, q, radius*fade, strength*fade)
            if depth and rng.random() < .235:
                angle = a + rng.choice((-1,1))*un(.48,1.34)
                fault(mid, angle, un(.14,.43)*min(left,610), radius*.64, strength*.8, depth-1)
            p, left = q, left-step

    for j in range(39):
        p = un(.04,.96)*N, un(.04,.96)*N
        angle = un(0., TAU)
        scale = un(.5, 1.) if j < 11 else un(.10,.36)
        for k in range(rng.randint(2, 4)):
            fault(p, angle + k*2.16 + un(-.26,.26), un(410, 1280)*scale,
                  .29 + .65*scale, un(.57,.98), 2 if j < 11 else 1)

    for _ in range(255):
        cx, cy = un(8,N-8), un(8,N-8)
        size = un(.6, 2.4)
        for _ in range(rng.randint(5, 26)):
            x, y = rng.gauss(cx, size*8), rng.gauss(cy, size*6)
            if not (9 < x < N-9 and 9 < y < N-9):
                continue
            r = (.3+1.85*rng.random()**3)*size
            bx, by = round(x), round(y)
            u = np.arange(bx-8, bx+9, dtype='f')[None,:]-x
            v = np.arange(by-8, by+9, dtype='f')[:,None]-y
            d = np.hypot(u, .78*v)
            light = (.29+.44*np.exp(-((d-.84*r)/.63)**2)
                     + .21*np.clip(-v/r,0,1))*np.clip(r+.55-d,0,1)
            sl = air[by-8:by+9,bx-8:bx+9]
            np.maximum(sl, light*un(.39,.89), out=sl)
    return seam, air


def textures():
    smooth = surface.smooth
    noise = surface.noise
    u, v = surface.axes(N, N)
    x, y = (2*u-1)*RX, (2*v-1)*RY
    edge = coast(x,y)
    seam, air = fractures()
    # Broad, uneven fields of dark ice, with low-frequency striations beneath.
    flow = noise(u,v,8,7) + .47*noise(u,v,16,19) + .18*noise(u,v,47,38)
    fine = noise(u,v,541,475)
    grain = np.random.default_rng(SEED+18).standard_normal((N,N),dtype='f')
    grain *= .43
    warp = v+.18*u + .019*flow + .0013*fine
    veil = noise(u,warp,13,74) + .53*noise(u,warp,35,135) + .27*noise(u,warp,68,295)
    rim = noise(u,v,22,18) + .49*noise(u,v,57,51) + .26*noise(u,v,139,125)
    snowline = edge + .031*rim + .011*fine + .004*grain
    frosting = smooth((snowline-.80)/.195)
    drift = smooth((.37*flow + .64*veil + .25*rim + .08*grain - .48)*1.3)
    frost = 1 - (1-.84*frosting)*(1-.68*drift)
    snow = smooth((snowline-.916)/.078)
    snow = np.maximum(snow, smooth((edge-.962)/.036))
    # A slight offset gives fine stress fractures a pale face and a dark lip.
    lip = np.roll(seam,(2,1),axis=(0,1))
    haze = (np.roll(seam,1,0) + np.roll(seam,-1,0)
            + np.roll(seam,1,1) + np.roll(seam,-1,1))*.25
    line = np.clip(.46*seam + .21*haze + .62*air - .15*lip, -.07, .82)
    fields = .41 + .18*flow + .08*veil + .08*rim + .023*grain
    bright = np.clip(fields,0.,1.)
    color = np.empty((N,N,3), dtype='f')
    for ch, (deep, blue, rime, white) in enumerate(((37,90,153,220),(73,136,188,225),(95,155,202,233))):
        tone = deep+(blue-deep)*bright
        tone += (219-tone)*line
        tone += (rime-tone)*frost
        tone += (white-tone)*snow
        color[:,:,ch] = (tone+2.6*fine+1.8*grain+3.7*veil)/255
    surface.png('IceColor',color)
    rough = (.305+.032*flow+.019*veil+.019*fine+.013*grain+.23*frost+.32*snow
             + .085*seam*(1-snow))
    color[:] = np.clip(rough[:,:,None],.24,.92)
    surface.png('IceRoughness',color)
    relief = ((.42*flow+.067*veil)*(1+.58*frost)+.10*seam+.007*air+
              (.009+.029*frost)*fine+.004*grain+.37*snow)
    dy, dx = np.gradient(relief)
    inv = .5 / np.sqrt(1 + dx*dx + dy*dy)
    color[:,:,0], color[:,:,1], color[:,:,2] = .5-dx*inv, .5+dy*inv, .5+inv
    surface.png('IceDetail_N',color)


def accents():
    rng = random.Random(SEED+71)
    un = rng.uniform
    def save(name,g):
        base.glb(OUT/(name+'.glb'),{name:g},
                 [dict(mesh=name,p=(0,0,0),yaw=0,s=(1,1,1))])
        all_pts=np.asarray([v for tris in g.f.values() for tri in tris for v in tri])
        print(name, len(all_pts)//3, 'triangles, bounds',
              all_pts.min(axis=0).round(3), all_pts.max(axis=0).round(3))

    shards = base.Mesh()
    # Rotated flakes of pressure ice have a snow cap and a blue fracture face.
    for i in range(13):
        a = un(0,TAU)
        x, y = un(-.57,.57), un(-.26,.26)
        w, d = un(.084,.25), un(.048,.15)
        depth = un(.038,.085)
        h = un(.085,.29) if i < 7 else un(.025,.079)
        n = rng.randint(4,7)
        lo, hi = [], []
        for j in range(n):
            t = (j+un(-.15,.15))*TAU/n
            r, s = w*math.cos(t)*un(.88,1.10), d*math.sin(t)
            px, py = x+math.cos(a)*r-math.sin(a)*s, y+math.sin(a)*r+math.cos(a)*s
            z = (.41+.61*r/w)*h
            lo.append((px,py,z-depth))
            hi.append((px,py,z))
        for j in range(n):
            shards.quad('IceEdge' if j%3 else 'IceCore',lo[j-1],lo[j],hi[j],hi[j-1])
        cap = rng.choice(['IceRind','IceRind','FloeSnow'])
        for j in range(2,n):
            shards.tri(cap,hi[0],hi[j-1],hi[j])
            shards.tri('IceCore',lo[0],lo[j],lo[j-1])
    save('IceShards',shards)

    reeds=base.Mesh()
    for i in range(16):
        a = un(0,TAU)
        x,y = un(-.28,.28), un(-.21,.21)
        h=un(.42,1.24)
        dx, dy = .12+un(-.22,.22),un(-.15,.19)
        def stem(t):
            return x+dx*t*t, y+dy*t*t, -.07+(h+.07)*t
        for t in (0., .5):
            reeds.rod('Sedge',stem(t),stem(t+.5),.008-t*.005,.005-t*.004,4,False)
        if i%3==0:
            reeds.rod('SeedHead',stem(.79),stem(.962),.024,.022,6)
            reeds.rod('FloeSnow',stem(.949),stem(.99),.024,.008,6)
        for k in range(2):
            t=un(.15,.55)
            x0,y0,z0=stem(t)
            b=a+k*2.85
            vx,vy=math.cos(b),math.sin(b)
            L=un(.13,.41)
            A=stem(t)
            mid=(x0+vx*L*.51,y0+vy*L*.51,z0+.13)
            left,right=[(mid[0]-vy*sign*.013,mid[1]+vx*sign*.013,mid[2]) for sign in (-1,1)]
            tip=(x0+vx*L,y0+vy*L,z0+un(-.07,.23))
            underside=(mid[0],mid[1],mid[2]-.012)
            for p,q in ((A,left),(left,tip),(tip,right),(right,A)):
                reeds.tri('Sedge',q,p,underside)
            reeds.quad('FloeSnow' if i%4==0 else 'RushGold',A,left,tip,right)
    save('FrostReed',reeds)


def main():
    OUT.mkdir(exist_ok=True, parents=True)
    old_out, old_rng = surface.OUT, surface.rng
    old_palette=base.COLORS
    try:
        # Reuse the project's native GLB/PNG writers without altering dusk files.
        surface.OUT, surface.rng = OUT, np.random.default_rng(SEED)
        base.COLORS = dict(old_palette, IceEdge='94bac9', IceCore='517e94',
                           IceRind='b7dae0', FloeSnow='e0ebf4', Sedge='967657',
                           RushGold='bc9964',SeedHead='754c34')
        lake()
        accents()
        textures()
    finally:
        surface.OUT, surface.rng, base.COLORS = old_out, old_rng, old_palette


if __name__ == '__main__':
    main()
