"""Bake the desk chat to BGRA video slices and a 60 Hz vertical seek table.

Run from the checkout with Python 3 and Pillow. Use --font to select a
different installation of Engine/Content/Slate/Fonts/Roboto-Bold.ttf.
"""
import argparse
import csv
import hashlib
from pathlib import Path
import re
import zlib

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
WINTER = HERE.parents[1] / 'Gameplay' / 'Winter'
FONT = Path.home() / 'Epic Games/UE_5.9/Engine/Content/Slate/Fonts/Roboto-Bold.ttf'
WIDTH, HEADER, PITCH, ROWS, FPS, END = 960, 102, 86, 5, 60, 7.5
HEIGHT = HEADER + ROWS * PITCH
INK, SNOW, VIOLET, GREY = '#0c1020', '#f4f8ff', '#caaaFF', '#b1bfd8'
VIEWERS = {
    'Mandarin': '#ffc469', 'north_star': '#93d7ff', 'tyho': VIOLET,
    'sneg': '#ffa6be', '1001': '#78efd9', 'kot': '#d8ef93',
}


def cipher(label):
    # Same stable substitution as WLGWords::Cipher. Digits never change.
    alphabet = '#%?*@&<>+=/|~^$[]{}'
    seed, out = 937, []
    for ch in label:
        if ch.isalpha() or 0x400 <= ord(ch) <= 0x4ff:
            seed = (seed * 1664525 + 1013904223 + ord(ch) * 7919) & 0xffffffff
            ch = alphabet[(seed >> 8) % len(alphabet)]
        out.append(ch)
    return ''.join(out)


def schedule(messages):
    """Cubic Hermite interpolation through the original message timestamps.

    The next row starts entering at its cue. At adjacent cues the incoming
    and outgoing velocities match. Zero speed only at the two still frames.
    """
    t = [float(m['delay']) for m in messages[ROWS:]] + [END]
    if t[0] != 0 or any(a >= b for a, b in zip(t, t[1:])):
        raise ValueError('Expected strictly increasing reply times from 0 to 7.5 s')
    slopes = [0.] + [2. / (b - a) for a, b in zip(t, t[2:])] + [0.]
    frame, seg = [], 0
    for i in range(round(END * FPS) + 1):
        now = i / FPS
        while now > t[seg + 1]:
            seg += 1
        dt = t[seg + 1] - t[seg]
        u = (now - t[seg]) / dt
        value = (seg + u * u * (3 - 2 * u)
                 + u * (1 - u) * dt * ((1 - u) * slopes[seg] - u * slopes[seg + 1]))
        frame.append(round(PITCH * value))
    if any(a > b for a, b in zip(frame, frame[1:])) or frame[-1] > 65535:
        raise ValueError('Invalid scroll order or 16-bit pixel address')
    return frame


def raster(font_path, messages, translate):
    im = Image.new('RGBA', (WIDTH, HEADER + len(messages) * PITCH), INK)
    pen = ImageDraw.Draw(im)
    fonts = {}

    def text(label, x, baseline, width, size, colour, right=False):
        label = translate(label)
        while size > 20:
            if size not in fonts:
                fonts[size] = ImageFont.truetype(str(font_path), size, layout_engine=ImageFont.Layout.BASIC)
            font = fonts[size]
            if pen.textlength(label, font=font) <= width:
                break
            size -= 1
        else:
            raise ValueError('String too long for reserved column: ' + label)
        # Shared baselines and fixed columns for all names, including north_star.
        pen.text((x, baseline), label, font=font, anchor='rs' if right else 'ls', fill=colour)

    text('ЧАТ', 54, 68, 274, 52, VIOLET)
    text('WELOVEGAMES', WIDTH - 54, 63, 421, 39, GREY, right=True)
    pen.rectangle((53, 89, WIDTH - 53, 92), fill=VIOLET)
    for i, msg in enumerate(messages):
        name = msg['viewer']
        ink = VIEWERS[name]
        y = HEADER + i * PITCH + PITCH // 2
        if name == '1001':
            pen.rectangle((39, y - 38, WIDTH - 39, y + 37), fill='#30264e')
            pen.rectangle((39, y - 38, 44, y + 37), fill=ink)
        pen.rectangle((65, y - 11, 86, y + 10), fill=ink)
        text(name, 112, y + 15, 250, 44, ink)
        text(msg['body'], 399, y + 16, 492, 54, SNOW)
    return im


def array(name, values, kind='uint8'):
    rows = (','.join(map(str, values[i:i + 32])) for i in range(0, len(values), 32))
    return 'inline constexpr ' + kind + ' ' + name + '[] = {\n    ' + ',\n    '.join(rows) + '\n};\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--font', type=Path, default=FONT)
    parser.add_argument('--output', type=Path, default=WINTER / 'WLGChatFilm.h')
    args = parser.parse_args()
    with (HERE / 'messages.csv').open(encoding='utf-8-sig', newline='') as f:
        messages = list(csv.DictReader(f))
    if any(None in m or not m.get('body') for m in messages):
        raise ValueError('Missing message or extra CSV field. Quote messages containing commas.')
    english = dict(re.findall(r'\{TEXT\("([^"]+)"\),TEXT\("([^"]+)"\)\}',
                              (WINTER / 'WLGWords.h').read_text(encoding='utf-8')))
    data = ['#pragma once\n#include "CoreMinimal.h"\n',
            '// Baked by Tools/ChatFilm/bake.py. Each frame shares the fixed header and\n'
            '// a losslessly encoded scroll strip. Offsets are relative to its first row.\n'
            'namespace WLGChatFilm\n{\n']
    for name, value in (('Width', WIDTH), ('Height', HEIGHT), ('Header', HEADER),
                        ('FullHeight', HEADER + len(messages) * PITCH), ('FPS', FPS)):
        data.append(f'inline constexpr int {name} = {value};\n')
    data.append(array('Offsets', schedule(messages), 'uint16'))
    for lang, translate in [('Ru', str), ('En', lambda s: english.get(s, s)), ('Neural', cipher)]:
        sheet = raster(args.font, messages, translate)
        pixels = sheet.tobytes('raw', 'BGRA')
        packet = zlib.compress(pixels, 7)
        data.append(array(lang, packet))
        print(lang, sheet.size, len(packet), 'bytes', hashlib.sha256(pixels).hexdigest())
    data.append('}\n')
    args.output.write_bytes(''.join(data).encode('ascii'))


if __name__ == '__main__':
    main()
