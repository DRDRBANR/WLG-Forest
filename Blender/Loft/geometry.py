"""Small deterministic cm-space modeller. Plan +h is right and +v is down.
We export the exact same triangles in one UE static mesh and as editable layers.
"""
from collections import defaultdict
from functools import lru_cache
import itertools, json, math, random, struct
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
ATLAS = dict(Honey=(0,0), Walnut=(1,0), Saddle=(0,1), Oak=(1,1), Rafter=(1,1))
# Colour (sRGB), roughness, metalness, optional linear emission and HDR strength.
SURFACE = {
    'Honey': ('fffdec', .48), 'Walnut': ('fffbf6', .51), 'Saddle': ('ecddce', .40),
    'Oak': ('dfd6d3', .54), 'Rafter': ('b3a5a1', .65), 'Brick': ('fff6f1', .88),
    'Mortar': ('775f52', .97), 'Piping': ('562919', .42), 'Brass': ('e4a866', .31,.68),
    'Teal': ('224749', .73), 'Wine': ('8e2a2a', .53), 'Cream': ('ebd5ac', .6),
    'Ochre': ('bb7842', .67), 'Graphite': ('302f30', .38,.36), 'Steel': ('afb4b6', .32,.75),
    'Amber': ('ffd796',.22,0,(1.,.51,.155)), 'Leaf': ('437049', .73), 'Orange': ('f47821',.47),
    'Wool': ('ffffff',.94), 'Peel': ('ffffff',.43), 'Coffee': ('32170e',.115), 'Crema': ('a56738',.23),
    'Stone': ('c1b6a5',.44), 'Black': ('15161a', .43), 'Bottle': ('174039', .27),
    'Cobalt': ('243a59', .55), 'Paper': ('f2e3bf', .69), 'Snow': ('cee4fa',.85,0,(.135,.24,.46)),
    'Dusk': ('212a39',.92,0,(.94,.97,1.)),
    'Twilight': ('23365b',.92,0,(.043,.105,.25)), 'Moon': ('e7fcff',.31,0,(.8,.93,1.)),
    'Fir': ('11293c',.66,0,(.012,.03,.067)), 'Pine': ('223f53',.68,0,(.03,.076,.133)),
    'Crimson': ('a71225',.46,0,(1.,.115,.157),14.), 'Opal': ('fff5e9',.33,0,(1.,.89,.81),2.6),
    'Bark': ('42312b',.74),
    'Tile': ('47585c',.55), 'Screen': ('202633',.18,.2), 'Glaze': ('96c9d8',.22,.19)
}

def unit(a):
    return a / np.maximum(1.e-14, np.linalg.norm(a,axis=-1,keepdims=True))

@lru_cache(None)
def cuboid(chamfer):
    # Three axial endpoints per corner for planar chamfers, no duplicate poles.
    signs = np.array(list(itertools.product([-1,1],repeat=3)))
    pts = np.repeat(signs,3,axis=0) if chamfer else signs
    bevel = pts * np.tile(1.-np.eye(3),(8,1)) if chamfer else pts*0
    sample = pts-bevel*.18
    polys = []
    for direction in itertools.product([-1,0,1],repeat=3):
        length = sum(map(abs,direction))
        if length == 0 or (not chamfer and length > 1): continue
        d = unit(np.array(direction))
        dot = sample @ d
        ids = np.where(dot > dot.max()-1.e-6)[0]
        u = unit(np.cross(d,np.eye(3)[np.argmin(abs(d))]))
        v = np.cross(d,u)
        ids = ids[np.argsort(np.arctan2(sample[ids] @ v,sample[ids] @ u))]
        polys.extend((ids[0],ids[k],ids[k+1]) for k in range(1,len(ids)-1))
    return pts,bevel,np.array(polys)

class Model:
    def __init__(self):
        self.parts = defaultdict(list)
        self.layer = 'Interior'
        self.rng = random.Random(1902)

    def mesh(self,mat,verts,faces,smooth=True,uv=None,normal_groups=()):
        p = np.asarray(verts,float)
        if isinstance(faces,np.ndarray) and faces.shape[1]==3:
            f = faces
        else:
            f = np.array([(face[0],face[i],face[i+1]) for face in faces for i in range(1,len(face)-1)])
        fn = np.cross(p[f[:,1]]-p[f[:,0]],p[f[:,2]]-p[f[:,0]])
        good = np.sum(fn*fn,axis=1)>1.e-13
        if not good.all(): fn, f = fn[good],f[good]
        if smooth:
            n = np.zeros_like(p)
            for k in range(3): np.add.at(n,f[:,k],fn)
            # Duplicated UV seam and pole vertices share a single normal.
            for group in normal_groups:
                indices=np.asarray(group)
                n[indices]=n[indices].sum(axis=0)
            n = unit(n)
        else:
            p = p[f.ravel()]
            if uv is not None: uv = np.asarray(uv)[f.ravel()]
            n = np.repeat(unit(fn),3,axis=0)
            f = np.arange(len(p)).reshape(-1,3)
        if uv is None:
            # Dominant-axis projections, consistent across a single plank.
            span = np.ptp(p,axis=0)
            if mat in ATLAS:
                pos = (p-p.min(axis=0))/np.maximum(.001,span)
                axes = np.argsort(-span)
                if smooth:
                    u,v,w = axes
                    uv = np.stack((pos[:,u],.82*pos[:,v]+.18*pos[:,w]),axis=1)
                else:
                    order = np.argsort((np.abs(n)[:,axes]>.74)*3+np.arange(3),axis=1)
                    uv = np.take_along_axis(pos,axes[order[:,:2]],axis=1)
                width = np.clip(np.sort(span)[::-1][:2]/(105 if mat=='Saddle' else 162),.21,1)
                offset = (1.-width)*np.array([self.rng.random(),self.rng.random()])
                if self.rng.randrange(2): uv[:,0]=1.-uv[:,0]
                uv = .5*np.array(ATLAS[mat])+.010+.48*(uv*width+offset)
            else:
                uv = np.stack((p[:,0]+.31*p[:,1],p[:,2]-.82*p[:,1]),axis=1)*.01
        self.parts[self.layer,mat].append((np.column_stack((p,n,uv)).astype('<f4'),f.astype('<u4')))

    def box(self,mat,centre,size,bevel=0,yaw=0,tilt=0):
        s = np.asarray(size)*.5
        a,b,f = cuboid(bevel>0)
        p = a*s-b*min(bevel,min(s)*.86)
        for degrees,i,j in [(tilt,0,2),(yaw,0,1)]:
            if degrees:
                ang=math.radians(degrees)
                c,t=math.cos(ang),math.sin(ang)
                p[:,[i,j]]=p[:,[i,j]]@np.array([[c,t],[-t,c]])
        self.mesh(mat,p+centre,f,False)

    def ball(self,mat,centre,radii,n=16,uv=None):
        steps=max(3,n//2)
        a,b=np.meshgrid(np.arange(n)*math.tau/n,np.linspace(-math.pi*.5,math.pi*.5,steps+1)[1:-1])
        p=np.stack((np.cos(a)*np.cos(b),np.sin(a)*np.cos(b),np.sin(b)),axis=-1).reshape(-1,3)
        length=len(p)
        p=np.vstack((p,[0,0,-1],[0,0,1]))
        f=[]
        for i in range(n):
            j=(i+1)%n
            f.extend([(length,j,i),(length+1,length-n+i,length-n+j)])
            for k in range(0,length-n,n): f.append((k+i,k+j,k+n+j,k+n+i))
        self.mesh(mat,p*radii+centre,f,uv=uv(p) if uv else None)

    def tube(self,mat,p1,p2,r,n=12):
        d=unit(np.subtract(p2,p1))
        if not d.any(): return
        x=unit(np.cross(d,np.eye(3)[np.argmin(abs(d))]))
        a=np.arange(n).reshape(-1,1)*math.tau/n
        ring=r*(np.cos(a)*x+np.sin(a)*np.cross(d,x))
        sides=np.vstack((ring+p1,ring+p2))
        f=[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
        f.extend([list(range(3*n-1,2*n-1,-1)),list(range(3*n,4*n))])
        self.mesh(mat,np.vstack((sides,sides)),f)

    def write(self,path,layered=False,*,scene='Loft',plan=True,images=None,bindings=None,glass=None):
        data=bytearray()
        doc=dict(asset={'version':'2.0','generator':'WLG Forest / '+scene},scene=0,
                 scenes=[{'nodes':[]}],nodes=[],meshes=[],materials=[],images=[],textures=[],
                 accessors=[],bufferViews=[])
        def view(binary):
            idx=len(doc['bufferViews'])
            data.extend(b'\0'*(-len(data)%4))
            doc['bufferViews'].append(dict(buffer=0,byteOffset=len(data),byteLength=len(binary)))
            data.extend(binary)
            return idx
        def accessor(a):
            idx=len(doc['accessors'])
            entry=dict(bufferView=view(a.tobytes()),type='SCALAR' if a.ndim==1 else 'VEC'+str(a.shape[1]),
                       componentType=5125 if a.ndim==1 else 5126,count=len(a))
            if a.ndim==2 and a.shape[1]==3: entry.update(min=a.min(0).tolist(),max=a.max(0).tolist())
            doc['accessors'].append(entry)
            return idx
        images=images or [HERE/('T_Loft_'+tex+'.png') for tex in ('Brick','Grain','Dusk','Flex','Peel','Peel_N','Wool')]
        bindings=bindings or {'Brick':0, 'Peel':4, 'Wool':6, **dict.fromkeys(ATLAS,1)}
        for image in images:
            name=image.stem
            doc['images'].append(dict(name=name,mimeType='image/png',bufferView=view(image.read_bytes())))
            doc['textures'].append(dict(name=name,source=len(doc['textures'])))
        batches=defaultdict(lambda:defaultdict(list))
        for (layer,mat),parts in self.parts.items():
            batches[layer if layered else 'SM_WLG_'+scene][mat].extend(parts)
        slots={}
        for layer,group in batches.items():
            prim=[]
            for key,parts in group.items():
                if key not in slots:
                    rgb,rough,*extra=SURFACE[key]
                    color=[(int(rgb[i:i+2],16)/255.)**2.2 for i in range(0,6,2)]
                    pbr=dict(baseColorFactor=color+[1.],roughnessFactor=rough,metallicFactor=extra[0] if extra else 0.)
                    if key in bindings: pbr['baseColorTexture']=dict(index=bindings[key])
                    mat=dict(name='M_'+scene+'_'+key,pbrMetallicRoughness=pbr)
                    if key=='Peel' and scene=='Loft':
                        mat['normalTexture']=dict(index=5)
                    if key==glass:
                        mat.update(alphaMode='BLEND',doubleSided=True)
                        pbr['baseColorFactor'][3]=.14
                    if len(extra)>1: mat['emissiveFactor']=extra[1]
                    if len(extra)>2:
                        extension = 'KHR_materials_emissive_strength'
                        used = doc.setdefault('extensionsUsed', [])
                        if extension not in used: used.append(extension)
                        mat['extensions'] = {extension:dict(emissiveStrength=extra[2])}
                    if key=='Dusk': mat['emissiveTexture']=dict(index=2)
                    if key=='Crimson' and scene=='Loft': mat['emissiveTexture']=dict(index=3)
                    slots[key]=len(doc['materials'])
                    doc['materials'].append(mat)
                starts=np.cumsum([0]+[len(v) for v,_ in parts[:-1]])
                vs=np.concatenate([v for v,_ in parts])
                faces=np.concatenate([f+np.uint32(base) for base,(_,f) in zip(starts,parts)])
                pos=vs[:,[0,2,1]]
                norm=vs[:,[3,5,4]]
                if plan:
                    pos=pos*[-1.,1.,-1.]+[565,0,450]
                    norm=norm*[-1.,1.,-1.]
                pos=pos*.01
                attrs=dict(POSITION=accessor(pos.astype('<f4')),NORMAL=accessor(norm.astype('<f4')),
                           TEXCOORD_0=accessor(vs[:,6:]))
                prim.append(dict(attributes=attrs,indices=accessor(faces[:,::-1].ravel()),material=slots[key]))
            doc['scenes'][0]['nodes'].append(len(doc['nodes']))
            doc['nodes'].append(dict(name=layer,mesh=len(doc['meshes'])))
            doc['meshes'].append(dict(name=layer,primitives=prim))
        data.extend(b'\0'*(-len(data)%4))
        doc['buffers']=[dict(byteLength=len(data))]
        meta=json.dumps(doc,separators=(',',':'),allow_nan=False).encode()
        meta+=b' '*(-len(meta)%4)
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open('wb') as fp:
            fp.write(struct.pack('<4s3I4s',b'glTF',2,28+len(meta)+len(data),len(meta),b'JSON'))
            fp.write(meta)
            fp.write(struct.pack('<I4s',len(data),b'BIN\0'))
            fp.write(data)
        print(path.name,len(slots),'slots,',sum(len(f) for parts in self.parts.values() for _,f in parts),'triangles')

