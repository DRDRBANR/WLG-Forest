"""Bake the loft TV's silent looping fireplace. Python 3.11, Pillow and numpy."""
import argparse
from math import tau
from pathlib import Path
import zlib

import numpy as np
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parents[2]
WIDTH, HEIGHT, FPS, FRAMES = 384, 216, 24, 120
CLIP = ROOT/'Design/Exports/LS_Apartment/Art/Fireplace.zlib'


def sat(v):
    return np.clip(v, 0., 1.)


def ease(v):
    v = sat(v)
    return v * v * (3 - 2 * v)


def ramp():
    # A single radiance channel keeps the film small, even with bright sparks.
    keys = [(0, 5, 6, 11), (9, 21, 14, 18), (23, 50, 23, 18), (39, 93, 34, 19),
            (62, 155, 44, 13), (87, 206, 54, 7), (123, 245, 83, 9),
            (154, 255, 130, 18), (189, 255, 179, 44), (222, 255, 219, 108),
            (245, 255, 244, 179), (255, 255, 251, 221)]
    stops, *rgb = np.array(keys).T
    return np.array([np.interp(np.linspace(0,255,128), stops, c) for c in rgb]).T.round().astype('u1')


def noise(u, v, period=32):
    # The vertical coordinate wraps exactly after each integer advection cycle.
    i, j = np.floor(u).astype('i4'), np.floor(v).astype('i4')
    a, b = ease(u - i.astype('f')), ease(v - j.astype('f'))
    ii, jj = i & 127, j % period
    i1, j1 = (i + 1) & 127, (j + 1) % period
    lo = TABLE[jj, ii] * (1-a) + TABLE[jj, i1] * a
    hi = TABLE[j1, ii] * (1-a) + TABLE[j1, i1] * a
    return lo * (1-b) + hi * b


TABLE = np.random.default_rng(202612).uniform(-1, 1, (128, 128)).astype('f')
Y, X = np.mgrid[:HEIGHT, :WIDTH].astype('f')
Y = 1 - (Y + .5) / HEIGHT
X = (X + .5) / WIDTH


def log_mask(ax, ay, bx, by, radius, seed):
    """Cylinder with an elliptical sawn end, growth rings and cracked bark."""
    dx, dy = (bx-ax)*WIDTH, (by-ay)*HEIGHT
    span = np.hypot(dx, dy)
    u = ((X-ax)*WIDTH*dx + (Y-ay)*HEIGHT*dy) / span
    v = ((Y-ay)*HEIGHT*dx - (X-ax)*WIDTH*dy) / span * np.sign(dx)
    jitter = noise(21 + u*.063, v*.2 + seed)
    grain = noise(u*.25 + seed, v*.83 + jitter*.53)
    across = (v + 1.25*jitter + .46*grain + 1.2*np.sin(.07*u+seed)) / radius
    length = u + radius * .02 * jitter
    radial = np.hypot(length / (.61*radius), across)
    face = ease((1-radial)*radius + .5)
    shoulder = np.maximum(0., length-span) / (.63*radius)
    body = ease((1-np.hypot(across,shoulder))*radius + .55)*ease(length+1)
    theta = np.arcsin(np.clip(across, -1, 1))
    # Exposed coal between longitudinal strips of bark.
    ridge = np.sin(theta*radius*1.52 + jitter*1.75 + .23*grain)
    seams = ease((ridge - .61)*4) * ease((jitter+.27)*3)
    split = np.sin(u*.32 + 3*jitter + seed)
    seams = np.maximum(seams, ease((-split-.90)*12)*ease((grain+jitter-.2)*2))
    bark = (.036 + .094*sat(across+.3) + .038*grain + .022*ridge +
            .051*jitter + seams*(.23+.16*grain) + .31*ease((across-.78)*5))
    bark *= 1. - .6*ease((length-span*.76)/(.24*span))
    angle = np.arctan2(v, length/.61)
    rings = np.sin(39*radial + 1.7*jitter + .55*grain)
    cracks = ease((np.cos(angle*5.0 + .48*jitter)-.966)*34)*ease((radial-.32)*3)
    cut = (.086 + .048*rings + .033*grain + .094*sat(across+.36) +
           .29*cracks + .23*ease((radial-.77)*5))
    wood = (1-face)*bark + face*cut
    return np.maximum(face, body), np.maximum(.016, wood)


def bed():
    rng = np.random.default_rng(1975)
    ash = np.zeros_like(X)
    for i in range(430):
        cx, cy = rng.uniform(.025,.975), rng.uniform(.017,.30)
        r = rng.uniform(2, 13)
        x0, x1 = max(0,int(cx*WIDTH-r-2)), min(WIDTH,int(cx*WIDTH+r+3))
        y0, y1 = max(0,int((1-cy)*HEIGHT-r-2)), min(HEIGHT,int((1-cy)*HEIGHT+r+3))
        section = np.s_[y0:y1, x0:x1]
        a = (X[section]-cx)*WIDTH/r
        b = (Y[section]-cy)*HEIGHT/(r*rng.uniform(.31,.78))
        dist = np.hypot(a+b*rng.uniform(-.45,.45), b)
        rim = ease((1.-dist)*r)
        tone = rng.uniform(.065,.61) + .22*b + .18*ease((dist-.72)*4)
        ash[section] = ash[section]*(1-rim) + np.maximum(tone, .014)*rim
    return ash


def prepare():
    # The fire is framed tightly with two banks of coals and three split logs.
    ash = bed()
    shadow = ease(9*X)*ease(9*(1-X))*ease(19*Y)*ease(8*(1-Y))
    hearth = .019 + .014*noise(17*X, 15*Y)
    hearth += .104*np.exp(-((X-.49)**2*6 + (Y-.34)**2*5))
    hearth += (.16 + .14*noise(X*28,Y*24))*ease((.292-Y)*25)
    hearth = .79*hearth + ash*ease((.265-Y)*11)*(.71+.31*noise(160*X,105*Y))
    wood = [log_mask(*params) for params in (
        (.859,.205,.237,.29,15.,13), (.15,.169,.636,.345,19.,1),
        (.736,.127,.405,.283,17.3,6))]
    field = np.zeros_like(X)
    for u, spread, h in ((.114,.062,.27),(.254,.059,.47),(.39,.094,.61),
                         (.545,.051,.445),(.644,.087,.58),(.788,.047,.36),(.856,.039,.24)):
        field += h*np.exp(-((X-u)/spread)**2)
    return hearth, shadow, wood, field


def plume(t, field, front=False):
    offset = 19.68 if front else 0.
    z = (Y-(.112 if front else .215)) * (1.47 if front else 1.)
    drift = noise(7.5*X+offset, z*3.1-9*t, 9)
    roll = noise(15*X+1.23*drift, z*6-18*t, 18)
    ripple = noise(34*X+1.55*roll+offset, z*14-36*t, 36)
    # Backtrace the flickering fuel ribbon through a rising turbulent field.
    x = X + (.013+.11*sat(z))*(drift+.4*roll+.13*ripple)
    bias = noise(8*x+offset, z*3.4-12*t, 12)
    detail = noise(26*x+offset, z*12+1.1*roll-36*t, 36)
    d = noise(60*x+.72*detail, z*27-72*t, 72)
    warp = .19*bias+.14*roll+.059*ripple+.046*detail+.022*d
    if front:
        h = (.31*np.exp(-((x-.335)/.036)**2)+.36*np.exp(-((x-.515)/.045)**2)
             +.235*np.exp(-((x-.705)/.021)**2)+.17*np.exp(-((x-.197)/.02)**2))
        warp *= .77
    else:
        h = np.interp(x, X[0], field[0]).astype('f')
    fuel = h - .083 - z + warp
    tongue = ease(fuel*6.6)*(.38+.45*sat(fuel*2.4)+.19*detail+.12*roll)
    # Some luminous borders are thinner than the body of the flames.
    edge = np.exp(-((fuel-.077)*29)**2)*.24
    return np.maximum(0,tongue+edge)*ease(z*11)*ease(h*15)


def frame(parts, tick):
    hearth, shadow, wood, field = parts
    t = (tick % FRAMES) / FRAMES
    pulse = .947 + .078*np.sin(7*tau*t) + .05*np.sin(11*tau*t+.7)
    fire = plume(t, field)
    embers = hearth*(pulse + .21*noise(21*X, 4*Y-6*t, 6))
    image = embers + fire
    for i,(mask, bark) in enumerate(wood):
        lit = bark * (pulse + .18*np.sin(X*21+i*4-tau*t*4))
        image += (lit - image)*mask
    front = plume(t, field, True)
    image += front*.98
    for i in range(18):
        life = (t + .381966*i) % 1.
        u = .16 + .68*((i*.7549)%1.) + .037*np.sin(11*life+i*7)
        v = .204 + (.58+.18*np.sin(i*31))*life
        a, b = round(u*WIDTH), round((1-v)*HEIGHT)
        section = np.s_[b-4:b+5, a-4:a+5]
        dx,dy = (X[section]-u)*WIDTH, (Y[section]-v)*HEIGHT
        image[section] += np.sin(life*np.pi)**2*np.exp(-((dx-.15*dy)**2*2.9+dy*dy*.46))
    # Lens scatter with a warm halo near the coal bed.
    light = Image.fromarray((sat(image)*255).astype('u1'))
    image += np.asarray(light.filter(ImageFilter.GaussianBlur(6)),dtype='f')*(.22/255)
    image *= shadow
    return np.rint(sat(image)*127).astype('u1')


def bake():
    parts = prepare()
    frames = np.stack([frame(parts,i) for i in range(FRAMES)])
    # Temporal deltas leave stationary details (wood and dark corners) inexpensive.
    delta = frames.copy()
    delta[1:] -= frames[:-1]
    packet = zlib.compress(delta.tobytes(), 8)
    header = ['#pragma once', '#include "CoreMinimal.h"',
              '// Original clip generated offline by Tools/FireFilm/bake.py.',
              'namespace WLGFireFilm', '{']
    for name,value in (('Width', WIDTH), ('Height', HEIGHT), ('FPS', FPS),
                       ('Count', FRAMES), ('PacketBytes',len(packet))):
        header.append(f'inline constexpr int32 {name} = {value};')
    header.append('inline constexpr uint8 Palette[][3] = {')
    for r,g,b in ramp():
        header.append(f'    {{{r},{g},{b}}},')
    header.append('};\n}\n')
    return '\n'.join(header).encode('ascii'), packet


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT/'Gameplay/Winter/WLGFireFilm.h')
    parser.add_argument('--clip', type=Path, default=CLIP)
    parser.add_argument('--preview', type=Path)
    args = parser.parse_args()
    if args.preview:
        args.preview.mkdir(exist_ok=True, parents=True)
        setup = prepare()
        for i in (0, 10, 25, 50, 77, 119):
            Image.fromarray(ramp()[frame(setup, i)]).save(args.preview/f'frame{i:03}.png')
    else:
        header, packet = bake()
        args.clip.parent.mkdir(parents=True, exist_ok=True)
        args.clip.write_bytes(packet)
        args.output.write_bytes(header)
