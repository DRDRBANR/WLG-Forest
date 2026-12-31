"""Write a vector route plan directly from the forest data."""
import json, math, sys
from pathlib import Path
from generate import ROOT, OUT, W, H, shore
d=json.loads((OUT/'placements.json').read_text())
s=['''<svg xmlns="http://www.w3.org/2000/svg" width="1540" height="1200" viewBox="0 0 1540 1200">
<title>WLG • Маршрут между домом и лесопилкой</title>
<defs><clipPath id="crop"><rect x="50" y="130" width="1152" height="960" rx="14"/></clipPath></defs>
<style>text{font-family:Arial,Helvetica,sans-serif;fill:#123746}.t{font-size:21px;font-weight:bold}.b{font-size:17px}.k{font-size:15px;letter-spacing:1.3px;font-weight:bold;fill:#386674}</style>
<rect width="1540" height="1200" fill="#F6FAFB"/>
<text x="50" y="54" class="k">WLG  /  ЗА ДРОВАМИ С ОГОНЬКОМ</text>
<text x="50" y="102" font-size="38" font-weight="bold">От крыльца до лесопилки</text>
<text x="1490" y="99" text-anchor="end" class="k">ПЛАН ЛОКАЦИИ    /    0.1</text>
<g clip-path="url(#crop)"><rect x="50" y="130" width="1152" height="960" fill="#DEEBF0"/>''']
def xy(x,y,*z):return 626+3*x,610+3*y
def line(p):return " ".join("%.1f,%.1f"%xy(*q) for q in p)
ring=[]
for i in range(200):
    a=math.tau*i/200;c=math.cos(a);t=math.sin(a);lo=0;hi=2
    for j in range(17):
        v=(lo+hi)/2
        if shore(2+48*v*c,-4+34*v*t)>1:hi=v
        else:lo=v
    ring.append((2+48*lo*c,-4+34*lo*t))
s.append('<polygon points="'+line(ring)+'" fill="#95C2D3" stroke="#77AEBC" stroke-width="2"/>')
for o in d['objects']:
    x,y=xy(*o['p']);key=o['mesh']
    if key.startswith(('Pine','Fir')):
        size=o['s'][0]*6.4
        color='#638E95' if key.startswith('Pine') else '#286258'
        s.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{size:.1f}" fill="{color}" opacity=".57"/>')
    if key=='Boulder':s.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2.7" fill="#9AAFB9"/>')
for route,color in zip(d['paths'],['#B24A1E','#1F567B']):
    s.append(f'<polyline points="{line(route)}" stroke="white" fill="none" stroke-width="10" stroke-linejoin="round"/>')
    s.append(f'<polyline points="{line(route)}" stroke="{color}" fill="none" stroke-width="5" stroke-linejoin="round"/>')
    for j in range(9,len(route)-3,19):
        x,y=xy(*route[j]);xx,yy=xy(*route[j+1]);angle=math.degrees(math.atan2(yy-y,xx-x))
        s.append(f'<path d="M-5 -7L9 0L-5 7Z" transform="translate({x},{y}) rotate({angle})" fill="{color}"/>')
for o in d['objects']:
    x,y=xy(*o['p'])
    if o['mesh']=='Marker':
        s.append(f'<circle cx="{x}" cy="{y}" r="4.3" fill="#FFD47E" stroke="#703C1E" stroke-width="1.7"/>')
    if o['mesh'] in ('Cabin','Mill'):
        a,b=((14,11) if o['mesh']=='Cabin' else (21,14))
        s.append(f'<rect x="{x-a}" y="{y-b}" width="{2*a}" height="{2*b}" fill="#173844" stroke="white" stroke-width="3"/>')
for x,y,w,label in [(153,496,94,'Дом'),(981,748,161,'Лесопилка')]:
    s.append(f'<rect x="{x}" y="{y-21}" rx="7" width="{w}" height="42" fill="#123746"/><text x="{x+w/2}" y="{y+7}" font-size="20" font-weight="bold" text-anchor="middle" style="fill:white">{label}</text>')
s.append('''<text class="t" x="630" y="606" text-anchor="middle">Озеро</text></g>
<text class="k" x="1240" y="168">МАРШРУТ</text>
<text class="t" x="1240" y="218">655 м по кругу</text>
<path d="M1240 264h52" stroke="#B24A1E" stroke-width="6"/><text x="1308" y="270" class="b">Туда · 330 м</text>
<path d="M1240 310h52" stroke="#1F567B" stroke-width="6"/><text x="1308" y="316" class="b">Домой · 325 м</text>
<circle cx="1266" cy="355" r="6" fill="#FFD47E" stroke="#703C1E" stroke-width="2"/><text x="1308" y="362" class="b">Фонари</text>
<path d="M1240 416h246" stroke="#BDCFD5"/>
<text class="k" x="1240" y="466">ОКРУЖЕНИЕ</text>
<circle cx="1266" cy="514" r="7" fill="#286258"/><text class="b" x="1308" y="520">Ели</text>
<circle cx="1266" cy="558" r="7" fill="#638E95"/><text class="b" x="1308" y="564">Сосны</text>
<text class="b" x="1240" y="635">Размер участка</text><text class="t" x="1240" y="668">384 × 320 м</text>
<text class="b" x="1240" y="728">Перепад между</text><text class="b" x="1240" y="752">постройками</text><text class="t" x="1240" y="784">8,2 м</text>
<path d="M1240 1045v10h150v-10" fill="none" stroke="#123746" stroke-width="3"/>
<text class="b" x="1240" y="1080">0</text><text class="b" x="1390" y="1080" text-anchor="end">50 м</text>
<text class="b" x="50" y="1147">Положение объектов соответствует 3D-сцене. Вдоль троп оставлены свободные зоны для взаимодействий и отсылок.</text>
</svg>''')
(ROOT/'Route.svg').write_text(''.join(s),encoding='utf-8')
