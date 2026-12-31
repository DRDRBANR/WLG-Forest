"""Build the three outdoor mill stacks from the final L_Story terrain, metres in UE axes."""
from pathlib import Path
import math,sys,struct,json
from functools import lru_cache
from collections import defaultdict
from random import Random

HERE=Path(__file__).resolve().parent
ROOT=next(path for path in (HERE,*HERE.parents) if (path/'Tools/story_woodland.py').exists())
sys.path.insert(0,str(ROOT/'Tools'))
from crown import Crown, write
from generate import unit
DATA=ROOT/'Data/Boreal'
STORY=json.loads((DATA/'Layout_Story.json').read_text('utf-8-sig'))
MILL,=[o for o in STORY['objects'] if o['mesh']=='Mill']
MX,MY,MZ=MILL['p']
CA=math.cos(math.radians(MILL['yaw']))
SA=math.sin(math.radians(MILL['yaw']))

def world(x,y):
    return MX+CA*x-SA*y,MY+SA*x+CA*y

def local(x,y):
    return CA*(x-MX)+SA*(y-MY),-SA*(x-MX)+CA*(y-MY)

def meshdata(path):
    raw=path.read_bytes()
    if raw[:4]!=b'glTF':raise ValueError(path)
    size=struct.unpack_from('<I',raw,12)[0]
    doc=json.loads(raw[20:20+size])
    binary=memoryview(raw)[28+size:]
    def accessor(index):
        a=doc['accessors'][index]
        view=doc['bufferViews'][a['bufferView']]
        k=view.get('byteOffset',0)+a.get('byteOffset',0)
        return binary[k:k+view['byteLength']]
    for p in doc['meshes'][0]['primitives']:
        yield accessor(p['attributes']['POSITION']),accessor(p['indices'])

@lru_cache(maxsize=1)
def snow():
    (pos,indices),=meshdata(DATA/'Land_Story.glb')
    vertices=pos.cast('f')
    # Use the *actual* Land_Story triangles, not a reconstruction of its noise.
    cells=defaultdict(list)
    for tri in struct.iter_unpack('<III',indices):
        i=tri[0]*3
        if abs(vertices[i]-MX)>16 or abs(vertices[i+2]-MY)>16:continue
        p=[(vertices[i*3],vertices[i*3+2],vertices[i*3+1]) for i in tri]
        cell=(min(x for x,y,z in p),min(y for x,y,z in p))
        cells[cell].append(p)
    return cells

def ground(x,y):
    x,y=world(x,y)
    for (a,b,h),(c,d,i),(e,f,j) in snow()[math.floor(x),math.floor(y)]:
        det=(d-f)*(a-e)+(e-c)*(b-f)
        u=((d-f)*(x-e)+(e-c)*(y-f))/det
        v=((f-b)*(x-e)+(a-e)*(y-f))/det
        if min(u,v,1-u-v)>-1e-8:return h*u+i*v+j*(1-u-v)-MZ
    raise ValueError((x,y))

# x faces the yard, so the cuts read from the trail. Keep a walking lane
# between stacks and a clear aisle on the two long sides of the mill.
# (centre x, centre y, average length, radius, bottom count, courses)
STACKS=((3.07,-6.86,3.54,.180,6,4),
        (-1.84,-6.89,3.29,.170,5,3),
        (2.27,6.89,3.52,.191,5,4))
SLOTS=('TaigaBark','TaigaSnow','EndGrain','Latewood')
COLORS=('643e28','d5e0ef','d2a775','ac7849')
N=24

def plan():
    rng=Random(17017)
    stacks=[]
    for cx,cy,length,radius,count,rows in STACKS:
        courses=[]
        spacing=radius*2-.005
        for row in range(rows):
            course=[]
            for k in range(count-row):
                x=cx+rng.uniform(-.082,.082)
                h=length*.5+rng.uniform(-.065,.065)
                r=radius+rng.uniform(-.0018,.0018)
                if not row:
                    y=cy+(k-(count-1)*.5)*spacing
                    # Check all faces under each log, including both ends.
                    floor=min(ground(x+h*i/40,y+v) for i in range(-40,41) for v in (-.04,0.,.04))
                    z=floor+r-.034
                else:
                    # Solve the two lower supports as intersecting circles,
                    # so every upper log has two points of contact.
                    _,ya,za,ra,_=courses[-1][k]
                    _,yb,zb,rb,_=courses[-1][k+1]
                    a,b=yb-ya,zb-za
                    d=math.hypot(a,b)
                    u,v=r+ra-.006,r+rb-.006
                    w=(u*u-v*v+d*d)/(2*d)
                    t=math.sqrt(u*u-w*w)
                    y=ya+(w*a-t*b)/d
                    z=za+(w*b+t*a)/d
                course.append((x,y,z,r,h))
            courses.append(course)
        stacks.append(courses)
    return stacks


def end(g,piece,side,rim,rng):
    # Slightly eccentric sapwood, heart, early/late growth and bark lip.
    x,y,z,r,h=piece
    x+=h*side
    sy=y+r*rng.uniform(-.10,.10)
    sz=z+r*rng.uniform(-.10,.10)
    normal=(side,0.,0.)
    outer=None
    for ring,k in enumerate((1.,.90,.785,.755,.586,.566,.39,.362,.165,.135)):
        inner=[]
        for i,(p,_,_) in enumerate(rim):
            a=math.tau*i/N
            scale=k*(1+(.022*math.cos(3*a+k*2)+.018*math.sin(5*a+sz*3))*(1-k))
            pt=(x-side*.004*min(1.,(1.-k)*10),sy+scale*(p[1]-sy),sz+scale*(p[2]-sz))
            inner.append((pt,normal,(.5+.49*k*math.cos(a),.5-side*.49*k*math.sin(a))))
        if outer:
            slot='TaigaBark' if ring==1 else 'EndGrain' if ring%2==0 else 'Latewood'
            g.strip(slot,[outer,inner] if side==1 else [inner,outer])
        outer=inner
    for a,b in zip(outer,outer[1:]):
        centre=((x-side*.004,sy,sz),normal,(.5,.5))
        g.faces['EndGrain'].append((a,b,centre) if side==1 else (b,a,centre))
    # Hairline splits on a few of the sawn ends. Embed tips inside the lip.
    for _ in range(rng.choice((0,1,1,2))):
        phase=rng.random()*math.tau
        def split(rad,offset):
            a=phase+offset
            return ((x-side*.0025,sy+r*rad*math.cos(a),sz+r*rad*math.sin(a)),normal,(rad,offset))
        a,b,c=split(.835,-.018),split(.835,.018),split(rng.uniform(.28,.65),.027)
        g.faces['TaigaBark'].append((a,b,c) if side==1 else (b,a,c))


def bark(g,log,rng):
    x,y,z,r,h=log
    phase=rng.random()*math.tau
    stem=[]
    for j in range(7):
        u=j/6
        row=[]
        for i in range(N+1):
            a=math.tau*i/N
            folds=.016*math.cos(7*a+.53*u+phase)+.010*math.sin(11*a+.5*u)
            d=r*(1+folds+.006*math.cos(4*a-u+phase)+.009*math.cos(phase)*(2*u-1))
            p=(x+h*(2*u-1),y+d*math.cos(a),z+d*math.sin(a))
            aa=a+.08*math.sin(7*a+.53*u+phase)-.06*math.cos(11*a+.5*u)
            n=unit((-.002*math.cos(phase),math.cos(aa),math.sin(aa)))
            row.append((p,n,(i/N+phase,-2*h*u/1.53+phase)))
        stem.append(row)
    g.strip('TaigaBark',stem)
    end(g,log,-1,stem[0],rng)
    end(g,log,1,stem[-1],rng)


def powder(g,log,side,rng):
    x,y,z,r,h=log
    phase=rng.random()*math.tau
    a=side*.82
    # Powder clings to individual crowns and shoulders, never a flat cap.
    # The tips and underside are buried in the timber.
    cs,sn=math.cos(a),math.sin(a)
    rows=[]
    width,height=(.39,.33) if side else (.77,.54)
    for j in range(17):
        u=j/16
        cx=x+(u*2-1)*(h-.04)
        edge=min(1.,(.94*min(j,16-j))**.64)
        drift=.86+.11*math.sin(phase+u*11)+.04*math.sin(7*cx)
        w=r*(.035+width*edge*drift)
        d=r*(.045+height*edge*(.94+.14*math.cos(8*cx+phase)))
        lift=r*(.57+edge*.21)
        offset=r*(.06*math.sin(5*cx+phase))
        ring=[]
        for i in range(13):
            p=math.tau*i/12
            l=offset+w*math.cos(p)
            t=lift+d*math.sin(p)*(1+.058*math.cos(3*p+phase+cx))
            vertex=(cx,y+cs*l+sn*t,z-sn*l+cs*t)
            ny,nz=math.cos(p)*d/w,math.sin(p)
            normal=unit(((2*u-1)*(1-edge)*2+.07*math.sin(8*cx+phase),cs*ny+sn*nz,-sn*ny+cs*nz))
            ring.append((vertex,normal,(i/12,u)))
        rows.append(ring)
    g.strip('TaigaSnow',rows)


def model(stacks):
    g=Crown()
    g.faces=defaultdict(list)
    rng=Random(7103)
    for courses in stacks:
        for index,course in enumerate(courses):
            for i,log in enumerate(course):
                bark(g,log,rng)
                if index==len(courses)-1:powder(g,log,0,rng)
                elif index and i in (0,len(course)-1):powder(g,log,1 if i else -1,rng)
    return g


def build(path):
    piles=plan()
    g=model(piles)
    write('StoryPiles',g,path,SLOTS,COLORS)
    print(path, path.stat().st_size, 'bytes',sum(len(f) for f in g.faces.values()),'triangles')


if __name__=='__main__':
    build((DATA if HERE==ROOT/'Tools' else HERE)/'StoryPiles.glb')
