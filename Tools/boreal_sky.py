"""Generate the seamless winter sky from scratch with NumPy.
The shader samples sRGB in an unlit material. Wrap longitude, clamp latitude.
The mesh uses metres, UE X/Y/Z, converted to glTF at export.
"""
from pathlib import Path
import math
import json
import struct
import zlib
import numpy as np

OUT = Path(__file__).resolve().parents[1] / "Data" / "Boreal"
WIDTH, HEIGHT = 8192, 4096
SUN_AZ, SUN_ALT = np.radians([15.5, 19.2])
SEED = 26001226


def dome():
    # The seam and both pole fans use bit-identical coordinates. The fan
    # vertices have individual half-step UVs to avoid spanning polar wedges.
    n, m = 256, 128
    u, v = np.meshgrid(np.arange(n+1)/n, np.arange(1,m)/m)
    az, alt = (u-.5)*math.tau, (.5-v)*math.pi
    rays = np.stack([np.cos(az)*np.cos(alt), np.sin(az)*np.cos(alt), np.sin(alt)], axis=-1)
    rays[:, -1] = rays[:, 0]
    uv = np.stack([u,v], axis=-1).reshape(-1,2)
    rays = rays.reshape(-1,3)
    r = np.arange(len(uv)).reshape(m-1,n+1)
    a, b = r[:-1,:-1].ravel(), r[1:,:-1].ravel()
    faces = [np.column_stack([a, a+1, b]), np.column_stack([a+1, b+1, b])]
    for y, row, sign in ((0, r[0], 1), (1, r[-1], -1)):
        tip = np.arange(n)[::sign]+len(uv)
        uv = np.vstack([uv, np.column_stack([(np.arange(n)+.5)/n, np.full(n,y)])])
        rays = np.vstack([rays, np.tile((0., 0., sign), (n,1))])
        base = row[::sign]
        faces.append(np.column_stack([tip,base[1:],base[:-1]]))
    # Axis swap to glTF Y-up also swaps triangle winding.
    normals = -rays[:,[0,2,1]].astype('<f4')
    xyz = -normals*1800
    idx = np.vstack(faces)[:,[0,2,1]].astype('<u4')
    a, b, c = xyz[idx].transpose((1,0,2))
    assert np.all(np.sum(np.cross(b-a,c-a)*a,axis=-1)<0)
    # After welding UV splits, there must be exactly two opposed faces per edge.
    _, ids = np.unique(xyz,axis=0,return_inverse=True)
    t = ids.reshape(-1)[idx]
    f = (t.astype('i8')<<32) + np.roll(t,-1,axis=1)
    g = (np.roll(t,-1,axis=1).astype('i8')<<32) + t
    assert np.array_equal(np.sort(f.ravel()),np.sort(g.ravel()))
    assert np.unique(f).size == f.size
    assert np.max(np.ptp(uv[idx,0],axis=1)) <= 1/n
    data = bytearray()
    accessors, views = [], []
    for i, (src, kind) in enumerate(((xyz,"VEC3"),(normals,"VEC3"),
                                     (uv.astype('<f4'),"VEC2"),(idx.ravel(),"SCALAR"))):
        views.append(dict(buffer=0,byteOffset=len(data),byteLength=src.nbytes,
                          target=34963 if i==3 else 34962))
        accessors.append(dict(bufferView=i,componentType=5125 if i==3 else 5126,
                              count=len(src),type=kind))
        data.extend(src.tobytes())
    accessors[0].update(min=xyz.min(axis=0).tolist(),max=xyz.max(axis=0).tolist())
    prim = dict(attributes=dict(POSITION=0, NORMAL=1, TEXCOORD_0=2), indices=3, material=0)
    doc = dict(asset=dict(version="2.0"),scene=0,scenes=[dict(nodes=[0])],
               nodes=[dict(name="BorealSky",mesh=0)],
               meshes=[dict(name="BorealSky",primitives=[prim])],
               materials=[dict(name="NightAir",doubleSided=True)],buffers=[dict(byteLength=len(data))],
               accessors=accessors,bufferViews=views)
    meta = json.dumps(doc,separators=(',',':')).encode()
    meta += b' '*(-len(meta)%4)
    header = struct.pack('<4sIII4s',b'glTF',2,28+len(meta)+len(data),len(meta),b'JSON')
    (OUT/'BorealSky.glb').write_bytes(header+meta+struct.pack('<I4s',len(data),b'BIN\0')+data)
    print("BorealSky",len(idx),"triangles, closed, inward, UV span <=",1/n,flush=True)


def smooth(t):
    x = np.clip(t,0.,1.)
    return x*x*(3-2*x)


field = np.random.default_rng(SEED).uniform(-1,1,512*512).astype('f')


def noise(x,y):
    i,j = np.floor(x).astype('i'),np.floor(y).astype('i')
    f,g = smooth(x-i.astype('f')),smooth(y-j.astype('f'))
    a,b = i&511,(i+1)&511
    c,d = (j&511)*512,((j+1)&511)*512
    return (field[c+a]*(1-f)+field[c+b]*f)*(1-g)+(field[d+a]*(1-f)+field[d+b]*f)*g


def clouds(x,y,z):
    # A finite slant range through a curved cloud deck. In particular there
    # are no independent longitude noise strips or tangent-cube face borders.
    r = 1/(.124+np.maximum(0,z))
    u,v = (x*.91+y*.58)*r, (y*.91-x*.58)*r
    p = noise(2*u+31.8, 2*v-14.4)
    q = noise(1.7*u-8.1, 2.2*v+70.1)
    a,b = u+q*.17, v+p*.13
    density = .61*p+.32*q
    scale = 1.
    for weight in (.31,.19,.116,.073,.047,.03,.019):
        density += weight*noise(a*3.4*scale+41.,b*6.2*scale+17.)
        a,b = a*.953 + b*.303, b*.953-a*.303
        scale *= 2.08
    return density


def star_field():
    rng = np.random.default_rng(SEED+1)
    atlas = np.zeros((HEIGHT//2, WIDTH), dtype='f')
    for _ in range(6200):
        az = rng.uniform(0,WIDTH)
        el = math.asin(rng.uniform(.09,.992))
        yy = (.5-el/math.pi)*HEIGHT-.5
        a = rng.random()**4
        strength = .065+.7*a
        s = .7+.67*a
        rx = s/math.cos(el)
        # One filtered core plus a much fainter aureole. Wrapping happens
        # while drawing each star, even if its centre straddles the seam.
        yi = np.arange(int(yy)-9,int(yy)+11)
        xi = np.arange(int(az)-int(7*rx)-2,int(az)+int(7*rx)+3)
        rad = ((yi[:,None]-yy)/s)**2+((xi[None,:]-az)/rx)**2
        atlas[yi[:,None],xi[None,:]%WIDTH] += strength*(np.exp(-.5*rad)+a*.083*np.exp(-.056*rad))
    return atlas


def colour(az, el, stars):
    x,y,z = np.cos(az)*np.cos(el), np.sin(az)*np.cos(el), np.sin(el)
    center = az-SUN_AZ
    # Lunar tangent-plane coordinates provide a round limb even in a wide view.
    lx = np.sin(center)*np.cos(el)/.020
    ly = (np.cos(SUN_ALT)*z-np.sin(SUN_ALT)*np.cos(center)*np.cos(el))/.020
    r = np.sqrt(lx*lx+ly*ly)
    moon_side = smooth(np.cos(center)*3.)
    moon = smooth((1.026-r)/.055)*moon_side
    haze = np.exp(-3.44*np.maximum(el,0.))
    afterglow = np.maximum(0,np.cos(az+1.93))**5*np.exp(-((el-.027)/.174)**2)
    base = np.array([.066,.112,.232],dtype='f')+haze[...,None]*np.array([.436,.468,.465],dtype='f')
    rgb = base + afterglow[...,None]*np.array([.334,.063,-.113],dtype='f')
    if el.max() < -.045:
        return rgb*np.clip(1+el[...,None]*3.8,.22,1.)
    glow = (.193*np.exp(-np.maximum(0,r-1.)*.61)+.095*np.exp(-r*.13)+.043*np.exp(-r*.034))*moon_side
    rgb += glow[...,None]*np.array([.82,.95,1.],dtype='f')
    # Fine, nearly vertical bands draped around an undulating magnetic arc.
    bearing = az+.84
    line = (.453 + .11*np.sin(2*bearing) + .061*np.cos(5*bearing+.5)
            + .024*np.sin(12*bearing+.74*np.sin(6*bearing)) + .007*np.sin(31*bearing))
    h = el-line
    ribbon = smooth((np.cos(bearing)+.56)*.91) * (.63+.27*np.cos(4*bearing)+.1*np.cos(13*bearing))
    twist = az + h*.061*np.sin(az*3) + .012*np.sin(17*az)
    strands = .88+.135*np.sin(147*twist+2.7*np.sin(25*twist))+.087*np.cos(331*twist)+.055*np.cos(607*twist)
    veil = ribbon*strands*smooth((h+.045)/.075)*np.exp(-np.maximum(h,0)*7.4)*smooth((1.25-el)*4)
    rgb += veil[...,None]*np.array([.038,.151,.117],dtype='f')
    rgb += (ribbon*np.exp(-((h-.19)/.14)**2))[...,None]*np.array([.028,.002,.033],dtype='f')
    if stars is not None:
        rgb[:len(stars)] += (stars*smooth((el[:len(stars)]-.095)/.214)*(1-moon[:len(stars)]))[...,None]*np.array([.87,.95,1.],dtype='f')
    sel = moon>0
    if sel.any():
        a,b = lx[sel],ly[sel]
        mare = noise(2.7*a+14.2,b*3.4+19.) + .42*noise(a*8,b*8)+.24*noise(a*20,b*21)
        shade = np.sqrt(np.maximum(0,1-a*a-b*b))
        disk = (.795+.122*shade-.04*a-.117*smooth(mare+.21))[:,None]*np.array([1.,.992,.947],dtype='f')
        rgb[sel] += moon[sel,None]*(disk-rgb[sel])
    layer = clouds(x,y,z)
    coverage = smooth((layer+.035)*1.48)*smooth((el+.012)*19.)*(1-.73*np.exp(-r*.053)*moon_side)
    grey = (.060-.205*haze +.065*layer)
    lit = (.121*np.exp(-r*.043)*moon_side + .066*afterglow) * (1.-.6*coverage)
    vapour = base+grey[...,None]+lit[...,None]*np.array([1.,.94,.83],dtype='f')
    vapour += afterglow[...,None]*np.array([.229,.028,-.136],dtype='f')
    rgb += coverage[...,None]*(vapour-rgb)
    if el.min()<0:
        under = base + afterglow[...,None]*np.array([.334,.063,-.113],dtype='f')
        rgb = under + smooth((el+.045)/.045)[...,None]*(rgb-under)
    return rgb*np.clip(1+el[...,None]*3.8,.22,1.)


def panorama():
    # Keep memory bounded. The lower hemisphere needs only the nadir gradient.
    rng = np.random.default_rng(SEED+2)
    stars = star_field()
    img = np.empty((HEIGHT,WIDTH,3),dtype='uint8')
    az = ((np.arange(WIDTH,dtype='f')[None,:]+.5)/WIDTH-.5)*math.tau
    for start in range(0,HEIGHT,64):
        el = (.5-(np.arange(start,start+64,dtype='f')[:,None]+.5)/HEIGHT)*math.pi
        sky = colour(az,el,stars[start:start+64] if start<HEIGHT//2 else None)
        pole = smooth((math.pi/2-np.abs(el))/.055)
        sky = sky[:,:1]+(sky-sky[:,:1])*pole[...,None]
        # Correlated channel dithering keeps dark gradients neutral.
        dither = (rng.random((64,WIDTH,1),dtype='f')-.5)*pole[...,None] if start<HEIGHT//2 else 0
        img[start:start+64] = np.clip(np.round(sky*255+dither),0,255)
    img[:,0] = img[:,-1] = ((img[:,0].astype('u2')+img[:,-1]+1)//2).astype('u1')
    img[0] = img[0,0]
    img[-1] = img[-1,0]
    assert np.array_equal(img[:,0],img[:,-1])
    assert np.all(img[0]==img[0,0]) and np.all(img[-1]==img[-1,0])
    def chunk(key,data):
        return struct.pack('>I',len(data))+key+data+struct.pack('>I',zlib.crc32(key+data))
    out = OUT/'BorealSkyColor.png'
    enc = zlib.compressobj(5)
    with out.open('wb') as file:
        file.write(b'\x89PNG\r\n\x1a\n')
        file.write(chunk(b'IHDR',struct.pack('>IIBBBBB',WIDTH,HEIGHT,8,2,0,0,0)))
        file.write(chunk(b'sRGB',b'\0'))
        for row in img:
            buf = enc.compress(b'\0'+row.tobytes())
            if buf:
                file.write(chunk(b'IDAT',buf))
        file.write(chunk(b'IDAT',enc.flush()))
        file.write(chunk(b'IEND',b''))
    print(out.name,out.stat().st_size,"bytes; U seam and poles matched",flush=True)


if __name__ == '__main__':
    OUT.mkdir(exist_ok=True,parents=True)
    dome()
    panorama()
