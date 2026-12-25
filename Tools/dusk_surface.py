"""Generate UV meshes, albedo, tangent normals and a seamless sky for the dusk map.
Run from Tools with Python 3.10+ and NumPy. No downloaded data or source photos.
"""
from pathlib import Path
import math
import json
import struct
import zlib
import numpy as np
from generate import GO, BACK, elevation, ROOT, shore

OUT = ROOT / 'Data' / 'Dusk'
OUT.mkdir(exist_ok=True)
rng = np.random.default_rng(20261225)


def png(name, data):
    pixels = np.clip(np.round(data * 255), 0, 255).astype('uint8')
    h, w, c = pixels.shape
    def chunk(key, value):
        return struct.pack('>I',len(value))+key+value+struct.pack('>I',zlib.crc32(key+value))
    ihdr = struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)
    scan = b''.join(bytes([0])+row.tobytes() for row in pixels)
    (OUT/(name+'.png')).write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',ihdr)+chunk(b'IDAT',zlib.compress(scan,6))+chunk(b'IEND',b''))


def glb(name, verts, normals, uv, indices):
    blob=bytearray()
    views=[]; acc=[]
    def add(data, mode, kind, isidx=False):
        a=np.ascontiguousarray(data, dtype='<u4' if isidx else '<f4')
        entry=dict(bufferView=len(views),componentType=5125 if isidx else 5126,type=kind,count=a.shape[0])
        if not views:
            entry.update(min=a.min(axis=0).tolist(),max=a.max(axis=0).tolist())
        views.append(dict(buffer=0,byteOffset=len(blob),byteLength=a.nbytes,target=mode))
        blob.extend(a.tobytes());acc.append(entry)
    add(verts[:,[0,2,1]],34962,'VEC3')
    add(normals[:,[0,2,1]],34962,'VEC3')
    add(uv,34962,'VEC2')
    add(indices[:,[0,2,1]].ravel(),34963,'SCALAR',True)
    p=dict(attributes=dict(POSITION=0,NORMAL=1,TEXCOORD_0=2),indices=3,material=0)
    doc=dict(asset=dict(version='2.0'),scene=0,scenes=[dict(nodes=[0])],nodes=[dict(name=name,mesh=0)],
             meshes=[dict(name=name,primitives=[p])],buffers=[dict(byteLength=len(blob))],
             accessors=acc,bufferViews=views,materials=[dict(name='DuskBase',pbrMetallicRoughness=dict(metallicFactor=0,roughnessFactor=.86))])
    js=json.dumps(doc,separators=(',',':'),allow_nan=False).encode()
    js+=b' '*(-len(js)%4)
    (OUT/(name+'.glb')).write_bytes(struct.pack('<4sIII4s',b'glTF',2,28+len(js)+len(blob),len(js),b'JSON')+js+struct.pack('<I4s',len(blob),b'BIN\0')+blob)


def grid(a,b):
    v,u=np.meshgrid(np.linspace(0,1,b+1),np.linspace(0,1,a+1),indexing='ij')
    i=np.arange(u.size).reshape(u.shape)[:-1,:-1].ravel()
    f=np.vstack([np.column_stack([i,i+1,i+a+1]),np.column_stack([i+1,i+a+2,i+a+1])])
    return u,v,np.column_stack([u.ravel(),v.ravel()]),f


def geometry():
    u,v,uv,idx=grid(192,160)
    x,y=u*384-192,v*320-160
    z=np.array([[elevation(i,j) for i in range(-192,193,2)] for j in range(-160,161,2)])
    dy,dx=np.gradient(z,2.)
    n=np.stack([-dx,-dy,np.ones_like(z)],axis=-1).reshape(-1,3)
    n/=np.linalg.norm(n,axis=1,keepdims=True)
    glb('Tw_Ground',np.stack([x,y,z],axis=-1).reshape(-1,3),n,uv,idx)
    u,v,uv,idx=grid(128,64)
    angle=u*math.tau
    alt=(.5-v)*math.pi
    n=np.stack([np.cos(angle)*np.cos(alt),np.sin(angle)*np.cos(alt),np.sin(alt)],axis=-1).reshape(-1,3)
    # Omit degenerate pole faces. The camera and skylight look at the inside.
    a,b,c=n[idx].transpose((1,0,2))
    idx=idx[np.linalg.norm(np.cross(b-a,c-a),axis=1)>1.e-10]
    glb('Tw_Dome',n*480,-n,uv,idx)


def smooth(x):
    y=np.clip(x,0.,1.)
    return y*y*(3-2*y)


def noise(u,v,nx,ny):
    # Periodic smooth value noise with independent grids at each octave.
    grid=rng.uniform(-1,1,(ny,nx)).astype('f')
    a=u*nx;b=v*ny
    i,j=np.floor(a).astype('i'),np.floor(b).astype('i')
    f,g=smooth(a-i.astype('f')),smooth(b-j.astype('f'))
    return sum(grid[(j+y)%ny,(i+x)%nx]*(f if x else 1-f)*(g if y else 1-g) for y in range(2) for x in range(2))


def axes(w,h):
    return (np.arange(w,dtype='f')[None,:]+.5)/w,(np.arange(h,dtype='f')[:,None]+.5)/h


def terrain():
    n=2048
    u,v=axes(n,n);x=u*384-192;y=v*320-160
    d=np.full((n,n),100.,dtype='f')
    for route in (GO,BACK):
        for (x0,y0),(x1,y1) in zip(route,route[1:]):
            ix=slice(int((min(x0,x1)+186)*n/384),int((max(x0,x1)+198)*n/384))
            iy=slice(int((min(y0,y1)+154)*n/320),int((max(y0,y1)+166)*n/320))
            a=x[:,ix]-x0;b=y[iy,:]-y0
            dx=x1-x0;dy=y1-y0
            f=np.clip((a*dx+b*dy)/(dx*dx+dy*dy),0.,1.)
            np.minimum(d[iy,ix],(a-f*dx)**2+(b-f*dy)**2,out=d[iy,ix])
    micro=noise(u,v,630,550)
    wind=noise(u,v,114,83)+micro*.37
    base=.035*noise(u,v,28,21)+.045*wind+.016*micro
    r=np.sqrt(d)+.113*wind
    trail=(1-smooth((r-1.11)/1.07))
    grooves=np.exp(-((r-.395)/.135)**2)*trail
    z=np.hypot((x-2)/48,(y+4)/34)+.052*np.sin(.116*x+.092*y)+.034*np.cos(.108*x-.143*y)+.004*wind
    ice=1-smooth((z-.948)/.058)
    edge=1-smooth(np.abs(z-1.0)/.067)
    val=.88+base-.125*trail-.067*grooves-.071*edge
    rgb=np.stack([val-.032*trail,val+.017,val+.035],axis=-1)
    frozen=np.stack([.295+base,.439+base,.539+base],axis=-1)
    png('T_Drift',rgb*(1-ice[...,None])+frozen*ice[...,None])
    # A separate, tileable normal field, about 9 metres per repeat.
    u,v=axes(1024,1024)
    q=noise(u,v,5,7)*.035+v
    h=sum(amp*noise(u,q if nx<100 else v,nx,ny) for amp,nx,ny in [(1.,9,27),(.38,29,60),(.18,65,136),(.083,202,240),(.031,480,500)])
    dx=np.roll(h,-1,1)-np.roll(h,1,1);dy=np.roll(h,-1,0)-np.roll(h,1,0)
    normal=np.stack([-dx*.99,dy*.99,np.ones_like(h)],axis=-1)
    normal/=np.linalg.norm(normal,axis=-1,keepdims=True)
    png('T_Sastrugi_N',normal*.5+.5)


def sky():
    w=2048;h=1024
    u,v=axes(w,h)
    az=u*math.tau
    alt=(.5-v)*math.pi
    t=np.maximum(alt,0.)
    # Narrow dusk band on the west, cool scattered light overhead.
    sunset=np.maximum(0,np.cos(az+1.93))**5 * np.exp(-((t-.03)/.145)**2)
    haze=np.exp(-t*3.1)
    cl=noise(u,v,15,28)+.45*noise(u,v,35,54)+.22*noise(u,v,72,112)+.10*noise(u,v,131,227)
    mask=smooth((cl+.13)*1.23)*np.clip(np.cos(t),0,1)*smooth((alt+.03)*14)
    rgb=np.array([.094,.15,.285],dtype='f')+haze[...,None]*np.array([.412,.435,.409],dtype='f')
    rgb=rgb+sunset[...,None]*np.array([.325,.047,-.176],dtype='f')
    rgb+=mask[...,None]*(.043+(.045-.215*haze[...,None]))
    rgb*=np.clip(1+alt[...,None]*3.8,.22,1.)
    for i in range(1950):
        xx=int(rng.integers(0,w)); yy=int(rng.integers(30,int(h*.46)))
        a=(.12+rng.random()**3*.62)*float(1-mask[yy,xx])*float(math.cos(alt[yy,0]))
        rgb[yy,xx]+=a
        if a>.42:
            rgb[yy-1:yy+2,xx:xx+1]+=.12*a
            rgb[yy,[(xx-1)%w,(xx+1)%w]]+=.14*a
    q=np.cos(az-.27)*np.cos(alt)*math.cos(.335)+np.sin(alt)*math.sin(.335)
    rgb+=np.maximum(0,q)[...,None]**750*.135
    rgb+=np.maximum(0,q)[...,None]**85*.042
    rgb+=smooth((q[...,None]-.99979)/.000052)*np.array([.80,.76,.62])
    png('T_BlueHour',rgb)


if __name__=='__main__':
    geometry()
    terrain()
    sky()
    for f in sorted(OUT.iterdir()):
        print(f.name,f.stat().st_size)
