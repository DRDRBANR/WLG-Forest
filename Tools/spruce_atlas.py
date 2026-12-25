"""Generate NeedleAtlas.png for the two-sided masked spruce sprays, using NumPy.

2 x 2 cells, increasing snow load in reading order. Branches grow from the
bottom centre of each cell towards the top edge (glTF and UE UV convention).
The rib, side twigs, spurs and individual tapered needles share a skeleton.
"""
from pathlib import Path
import math
import random
import struct
import zlib

import numpy as np


OUTPUT = Path(__file__).resolve().parents[1] / 'Data' / 'Boreal' / 'NeedleAtlas.png'
N = 2048
STRETCH = (1.90, 1.93, 1.64, 1.50)  # fit each silhouette with transparent padding


def write_png(path, pixels):
    h, w, channels = pixels.shape
    def chunk(tag, b):
        return struct.pack('>I', len(b)) + tag + b + struct.pack('>I', zlib.crc32(tag + b))
    header = struct.pack('>2I5B', w, h, 8, 6 if channels == 4 else 2, 0, 0, 0)
    stream = b''.join(b'\0' + row.tobytes() for row in pixels)
    path.write_bytes(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', header) +
                     chunk(b'IDAT', zlib.compress(stream, 5)) + chunk(b'IEND', b''))


def mip_fill(rgba):
    """Push-pull colour extrapolation for transparent borders, per atlas cell."""
    mask = rgba[:, :, 3] > 0
    fields = [rgba[:, :, :3].astype('f') * mask[:, :, None]]
    weights = [mask.astype('f')]
    while len(weights[-1]) > 1:
        s = len(weights[-1]) // 2
        fields.append(fields[-1].reshape(s, 2, s, 2, 3).sum((1, 3)))
        weights.append(weights[-1].reshape(s, 2, s, 2).sum((1, 3)))
    for i in reversed(range(len(fields))):
        color = fields[i] / np.maximum(weights[i], 1.)[:, :, None]
        if i < len(fields) - 1:
            up = result.repeat(2, 0).repeat(2, 1)
            np.copyto(color, up, where=(weights[i] == 0)[:, :, None])
        result = color
    rgba[:, :, :3] = np.rint(result).astype('uint8')


def noise(rng, n):
    field = rng.uniform(-1, 1, (n + 1, n + 1)).astype('f')
    p = np.arange(N, dtype='f') * (n / N)
    i = p.astype('i')
    f = p - i.astype('f')
    f = f * f * (3 - 2 * f)
    a = field[:, i] * (1 - f) + field[:, i + 1] * f
    return a[i, :] * (1 - f[:, None]) + a[i + 1, :] * f[:, None]


def step(a, b, x):
    r = np.clip((x - a) / (b - a), 0, 1)
    return r * r * (3 - 2 * r)


def offset(x, y, angle, length):
    return x + math.sin(angle) * length, y - math.cos(angle) * length


class Brush:
    def __init__(self, variant):
        seed = 11500 + variant
        self.r = random.Random(seed).uniform
        self.np = np.random.default_rng(seed)
        self.variant = variant
        self.stretch = STRETCH[variant]
        self.ribs, self.bristles, self.tips = [], [], []
        self.snow = np.zeros((N, N), dtype='f')

    def powder(self, x, y, width, vertical):
        x = N / 2 + x * self.stretch
        width *= self.stretch
        x0, x1 = max(0, int(x - width)), min(N, int(x + width + 1))
        y0, y1 = max(0, int(y - vertical)), min(N, int(y + vertical + 1))
        u = (np.arange(x0, x1, dtype='f')[None, :] - x) / width
        v = (np.arange(y0, y1, dtype='f')[:, None] - y) / vertical
        h = (1 - (u * u + v * v)) * (0.25 + .75 * vertical / 90)
        part = self.snow[y0:y1, x0:x1]
        # Smooth maximum joins adjacent lumps without counting them twice.
        part[:] = np.maximum(part, h) + np.maximum(.11 - abs(part - h), 0) ** 2 / .44

    def axis(self, x, y, angle, length, bend, radius, value, start, spacing, size):
        r = self.r
        def point(t):
            return offset(x, y, angle + t * bend * .5, t * length)
        steps = max(2, math.ceil(length / 27))
        for j in range(steps):
            t = j / steps
            u, v = point(t)
            end = point((j + 1) / steps)
            self.ribs.append((u, v, *end, (1 - t) * radius + 1.3,
                              1.4 + (1 - t - 1 / steps) * radius, value * r(.83, 1.17)))
        count = round((1 - start) * length / spacing)
        # Spiral ranks of needles foreshorten toward the eye and converge at the bud.
        phase = r(-math.pi, math.pi)
        for i in range(count):
            t = start + (1 - start) * (i + r(.08, .92)) / count
            a = angle + bend * t
            roll = i * 2.39996323 + phase + r(-.17, .17)
            radial = math.sin(roll)
            along = r(.27, .73) + .62 * t ** 5
            size_i = size * r(.70, 1.24) * (1 - .30 * t ** 8)
            facing = math.cos(roll)
            direction = a + math.atan2(radial, along) + r(-.15, .15)
            span = size_i * math.hypot(radial, along) / math.hypot(1, along)
            root = point(t)
            tip = offset(*root, direction, span)
            gain = value * r(.62, 1.34) * (.79 + .24 * t + .22 * t ** 5)
            gain *= 1. + .17 * facing + .1 * math.sin(direction)
            self.bristles.append((facing + r(-.29, .29), *root, *tip,
                                  r(1.48, 2.10), gain, r(-1, 1)))
        return point

    def grow(self):
        r = self.r
        stem = self.axis(0, 2016, r(-.052, .052), 1898, r(-.068, .068),
                         14, .92, .025, 2.1, 60)
        load = self.variant
        for sign in (-1, 1):
            # Lateral shoots of differing ages and length along the leader.
            for j in range(12):
                f = .081 + j * .075 + r(-.026, .026)
                x, y = stem(f)
                angle = sign * r(.82, 1.21) * (1.15 - .56 * f)
                extent = (522 * (1 - f) ** .68 + 56) * r(.70, 1.1)
                bend = -sign * r(.1, .6)
                value = r(.84, 1.14) * (.90 + .19 * f)
                side = self.axis(x, y, angle, extent, bend, extent * .014,
                                 value, .022, 1.63, 61)
                cap = r(0, 1) < [0, .30, .65, .93][load]
                if cap:
                    self.dust(side, extent, r(.33, .77), r(.60, 1.13) * (22 + 23 * load + (18 if load == 3 else 0)))
                for k in range(max(4, round(extent / 37))):
                    u = .07 + (k + r(.0, .64)) * .87 / max(4, round(extent / 37))
                    d = sign * (1 if k % 2 else -1)
                    az = angle + bend * u + d * r(.38, 1.06)
                    length = min(extent * .48, r(144, 253)) * (1 - .63 * u)
                    gain = value * r(.79, 1.20)
                    start = len(self.bristles)
                    twig = self.axis(*side(u), az, length, -d * r(.08, .4),
                                     2.6, gain, .015, 1.38, r(48, 66))
                    if (11 * k + j * 7 + sign) % 17 < 3 and cap:
                        self.tips.extend(self.bristles[start + int((len(self.bristles) - start) * .52):])
                    if cap and u < .73 and r(0, 1) < (.01 + load * .21):
                        self.dust(twig, length, r(.28, .9), r(.6, 1.3) * (22 + load * 8))
                    if length > 102:
                        for direction in [-1, 1]:
                            self.axis(*twig(r(.28, .69)), az + direction * r(.4, 1.08),
                                      length * r(.24, .52), -.14 * direction, 1.5,
                                      gain * r(.87, 1.21), .04, 1.28, r(39, 57))
            # Inner shoots obscure the bare midrib, keeping a few glimpses of wood.
            for k in range(11):
                t = .097 + k * .083 + r(-.028, .028)
                for i in range(2):
                    self.axis(*stem(t), sign * r(.11, .77), r(125, 263) * (1 - .56 * t),
                              -sign * r(.03, .15), 2.8, r(.93, 1.24), .04, 1.52, r(45, 70))
        if load:
            for t in range(19):
                a = t / 21 + .05
                if r(0, 1) < [0, .24, .66, .95][load]:
                    self.powder(*stem(a), r(27, 60) * load / 2.1, r(39, 102))

    def dust(self, line, size, end, radius):
        r = self.r
        for j in range(1, int(size * end / 15) + 1):
            u = j * 15 / size
            x, y = line(u)
            w = radius * r(.76, 1.08) * (1 - .30 * u)
            self.powder(x + r(-10, 10), y + r(-12, 12), w, w * r(.86, 1.47))
            for _ in range(3):
                self.powder(x + r(-w, w), y + r(-w, w), w * r(.12, .48), w * r(.22, .58))

    def raster(self, img, source, needle):
        # A separate packed scan grid for each taper gives fins a bright central rib.
        data = np.asarray(source, dtype='f')
        if needle:
            data = data[np.argsort(data[:, 0]), 1:]
        for first in range(0, len(data), 512):
            group = data[first:first + 512]
            x, y, x1, y1, w, p, q = (z[:, None, None] for z in group.T)
            dx, dy = x1 - x, y1 - y
            length = np.hypot(dx, dy)
            t = np.linspace(0, 1, int(length.max() * self.stretch * 1.2) + 2, dtype='f')[None, :, None]
            across = np.linspace(-1, 1, int(w.max() * 4) + 4, dtype='f')[None, None, :]
            if needle:
                width = w * ((1 - t) ** .39) * (.84 + .74 * t)
                brightness = p * (.59 + .64 * t) * (1.15 - abs(across) * .34 + .14 * across)
                base = (54 + q * 8, 92 + q * 6, 72 - q * 9)
            else:
                width = w * (1 - t) + p * t
                brightness = q * (1 - across ** 2 * .40) * (1 + t * .04)
                base = (100, 65, 36)
            offset = across * width / length
            u = np.rint(N / 2 + (x + dx * t + dy * offset) * self.stretch).astype('i')
            v = np.rint(y + dy * t - dx * offset).astype('i')
            u = np.clip(u, 0, N - 1)
            v = np.clip(v, 0, N - 1)
            pixel = np.empty((*u.shape, 4), dtype='uint8')
            for i, channel in enumerate(base):
                pixel[..., i] = np.minimum(channel * brightness, 255)
            pixel[..., 3] = 255
            img[v, u] = pixel

    def paint(self):
        self.grow()
        card = np.zeros((N, N, 4), dtype='uint8')
        self.raster(card, self.ribs, False)
        self.raster(card, self.bristles, True)
        if self.variant:
            self.blanket(card)
        assert not any(border[:, :, 3].any() for border in
                       [card[:24], card[-24:], card[:, :24], card[:, -24:]])
        mask = card[..., 3] > 127
        yy, xx = np.where(mask)
        snow = card[..., 0] > 132
        print(self.variant, 'needles', len(self.bristles), 'coverage', round(mask.mean(), 3),
              'powder', round(snow.sum() / mask.sum(), 3),
              'bbox', xx.min(), yy.min(), xx.max(), yy.max(), flush=True)
        mip_fill(card)
        return card

    def blanket(self, card):
        turbulence = sum(a * noise(self.np, f) for f, a in
                         [(15, .12), (53, .10), (138, .081), (367, .045), (827, .044)])
        # Mask small flecks with the needle silhouette to avoid free-floating snow.
        h = self.snow * (1 + .14 * noise(self.np, 19)) + turbulence
        empty = card[:, :, 3] == 0
        edge = h - .18 - .09 * empty
        cover = step(-.042, .042, edge)
        cover[empty & (self.snow < .08)] = 0
        slope = (np.roll(h, 6, 0) - np.roll(h, -6, 0)) * -.32
        slope += (np.roll(h, 9, 1) - np.roll(h, -9, 1)) * -.15
        shade = np.clip(slope, -.24, .12) + .21 * step(-.15, .56, edge) + .018 * self.np.standard_normal(h.shape, dtype='f')
        shadow = step(.03, .44, np.roll(h, (14, 5), (0, 1)))
        for i, (base, strength) in enumerate([(168, 206), (189, 168), (210, 135)]):
            leaf = card[..., i] * (1 - .49 * shadow)
            powder = np.clip(base + shade * strength, 70, 250)
            card[..., i] = (1 - cover) * leaf + cover * powder
        card[..., 3] = np.maximum(card[..., 3], 255 * cover)
        # Loose tips poking out of shallow drifts, with soft contact shadows.
        if self.tips:
            front = np.zeros_like(card)
            self.raster(front, self.tips, True)
            show = (front[:, :, 3] > 0) * (1 - step(.02, .38, edge))
            penumbra = sum(np.roll(show, (i, j), (0, 1)) for i in [3, 5, 8, 11] for j in [-2, 1, 4])
            for i in range(3):
                under = card[..., i] * (1 - .042 * penumbra * cover)
                card[..., i] = under * (1 - show) + front[..., i] * show


def generate():
    img = np.empty((2 * N, 2 * N, 4), dtype='uint8')
    for cell in range(4):
        y, x = divmod(cell, 2)
        img[y*N:(y+1)*N, x*N:(x+1)*N] = Brush(cell).paint()
    return img


if __name__ == '__main__':
    OUTPUT.parent.mkdir(exist_ok=True, parents=True)
    write_png(OUTPUT, generate())
