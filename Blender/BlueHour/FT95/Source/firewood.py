"""Small silver-birch billets, X axis, metres. All image sources are synthesised here."""
import math as m
import numpy as np
try:
    import bpy
except ImportError:
    bpy=None

# Blend noise on grids tileable around the log circumference.
def _noise(r, w, h, n):
    t = np.arange(n, dtype=np.float32) / n
    i, j = (t*w).astype(np.int32), (t*h).astype(np.int32)
    a, b = t*w-i, (t*h-j)[:,None]
    a = (a*a*(3-2*a)).astype(np.float32)
    b = (b*b*(3-2*b)).astype(np.float32)
    z = r.standard_normal((h,w+1)).astype(np.float32)
    q = z[:,i]*(1-a)+z[:,i+1]*a
    return q[j]*(1-b)+q[(j+1)%h]*b

def _bark(seed, n):
    r = np.random.default_rng(998+seed)
    t = np.arange(n,dtype=np.float32)/n
    x, y = t[None,:], t[:,None]
    f = lambda w,h:_noise(r,w,h,n)
    g = f(6,5)
    streak = f(140,12)*4.7 + f(390,35)*5.5
    grain = f(72,59)*4.5 + f(240,190)*5 + f(n//2,n//2)*4
    warp = .005*f(7,6)+.0018*f(46,27)+.00085*f(180,120)
    u = x + warp
    l = 206 + g*12 + streak + grain - 12*np.maximum(0,f(22,12))
    # Papery bark sheets and ragged rim shadows.
    q = f(14,6)+.24*f(50,16)+.09*f(240,100)
    l += (q>.28)*14 - (np.abs(q-.28)<.065)*26
    l -= np.clip((-q-1.6)*.8,0,.8)*68
    # Elongated dark lenticels lie across the grain, never along the stem.
    patch = f(48,22)
    for k in range(225):
        cy = r.uniform(0,1)
        cx = r.uniform(0,1)
        sy = r.uniform(.008,.066) if k<64 else r.uniform(.003,.022)
        sx = r.uniform(.0018,.0058) if k<64 else r.uniform(.0009,.0026)
        for yc in (cy,cy-1 if cy>.5 else cy+1):
            row = slice(max(0,int(n*(yc-1.35*sy))),max(0,int(n*(yc+1.35*sy))+1))
            col = slice(max(0,int(n*(cx-.034))),int(n*(cx+.034))+1)
            yy = (y[row]-yc)/sy
            uu = (u[row,col]-cx)/sx
            d = uu*uu+yy*yy+.06*grain[row,col]
            ink = np.clip(2*(1-d),0,1)
            l[row,col] += 18*np.clip(2-(uu-1.2)**2-yy*yy*2,0,1)
            l[row,col] -= ink*(125+25*patch[row,col])
    # Small branch scars at different positions on each billet.
    for k in range(3):
        cx = r.uniform(.07,.93)
        cy = r.uniform(.1,.9)
        s = r.uniform(.015,.033)
        a = (u-cx)/s
        b = (y-cy)/s*.72
        dist = np.sqrt(a*a+b*b)+.01*grain
        l -= 117*np.clip(4*(.87-dist),0,1)
        l -= 73*np.exp(-((dist-1.21)/.15)**2)
        l += 19*np.exp(-((dist-1.45)/.23)**2)
    l -= 72*np.clip(-patch-g*.16-1.9,0,1)
    l = np.maximum(35+grain,l)
    return np.dstack((l+12,l+4,l-9+g*1.6))

def _end(seed,n):
    r=np.random.default_rng(1453+seed)
    t=np.arange(n,dtype=np.float32)/n-.5
    y,x=t[:,None],t[None,:]
    f=lambda w,h:_noise(r,w,h,n)
    X,Y=x+r.uniform(-.043,.043),y+r.uniform(-.05,.05)
    th=np.arctan2(Y,X)
    rad=np.hypot(X,Y)
    rip=rad*(1+.029*np.sin(3*th+seed)+.016*np.cos(5*th))+.0027*f(8,9)
    phase=rip*(31+seed*3)+.21*np.sin(42*rip+seed)+.026*f(70,50)
    rings=np.mod(phase,1.)
    grain=f(260,230)*5.7+f(36,51)*3.1+f(16,310)*3.4
    l=grain+6*np.sin(phase*6.283)-27*np.exp(-((rings-.81)/.087)**2)
    l-=14*np.exp(-rad*rad/.043)
    l-=40*np.exp(-rad*rad/.0003)
    # Radial drying checks.
    for j in range(4):
        angle=r.uniform(-m.pi,m.pi)
        a=x*m.cos(angle)+y*m.sin(angle)
        d=x*m.sin(angle)-y*m.cos(angle)+.0023*f(29,35)+.009*np.sin(a*19)
        l-=np.clip((a-r.uniform(.18,.36))*7,0,1)*90*np.exp(-(d/.0031)**2)
    return np.dstack((221+l,173+l,119+l))

def _pixels(fn,n):
    # Four UV islands per atlas, with 8 px of copied border on each edge.
    grid=np.empty((2*(n+16),2*(n+16),4),dtype=np.float32)
    for k in range(4):
        a,b=(k%2)*(n+16),(k//2)*(n+16)
        raw=np.pad(fn(k,n),((8,8),(8,8),(0,0)),mode='edge')
        grid[b:b+n+16,a:a+n+16,:3]=np.clip(raw/255.,0,1)
    grid[:,:,3]=1
    return grid

def textures():
    return [(_pixels(fn,n)[:,:,:3][::-1]*255+.5).astype(np.uint8) for fn,n in [(_bark,1008),(_end,496)]]

def _image(name,fn,n):
    grid=_pixels(fn,n)
    img=bpy.data.images.new('T_WLG_Birch_'+name+'_BC',width=len(grid),height=len(grid),alpha=False)
    img.colorspace_settings.name='sRGB'
    img.pixels.foreach_set(grid.ravel())
    img.update()
    img.file_format='PNG'
    img.pack()
    return img

def _make_mat(name,fn,n,rough):
    mat=bpy.data.materials.new('M_WLG_Birch_'+name)
    mat.use_nodes=True
    nd=mat.node_tree
    tex=nd.nodes.new('ShaderNodeTexImage')
    tex.image=_image(name,fn,n)
    bsdf=nd.nodes.get('Principled BSDF')
    tex.location=(bsdf.location.x-350,bsdf.location.y)
    nd.links.new(tex.outputs['Color'],bsdf.inputs['Base Color'])
    bsdf.inputs['Roughness'].default_value=rough
    return mat

def raw_logs():
    models=[]
    sides=24
    for k,(length,radius) in enumerate(zip((.418,.405,.424,.396),(.057,.056,.058,.0565))):
        verts=[];faces=[];uvs=[];slots=[]
        def vertex(v):
            verts.append(v)
            return len(verts)-1
        def add(ids, coords, slot=0):
            faces.append(ids)
            n=(1008,496)[slot]
            uvs.append([(((k%2)+(8+u*n)/(n+16))/2,((k//2)+(8+v*n)/(n+16))/2) for u,v in coords])
            slots.append(slot)
        def ring(t,scale):
            ids=[]
            for j in range(sides):
                th=2*m.pi*j/sides
                r=radius*scale*(1+.027*m.sin(3*th+k+.55*t)+.014*m.cos(5*th-k+t)+.008*m.sin(11*th+9*t)+.012*m.cos(8*t+k))
                y=r*m.cos(th)+.00135*m.sin(5*t+k)
                z=r*m.sin(th)+.00155*m.sin(6*t+1.2*k)
                x=length*(t-.5)+y*.037*m.cos(k+3*t)+z*.049*m.sin(k+4*t)
                ids.append(vertex((x,y,z)))
            return ids
        ts=[.004]+[.014+.972*i/10 for i in range(11)]+[.996]
        rings=[ring(t,1 if .008<t<.992 else .981) for t in ts]
        for i in range(len(ts)-1):
            a,b=rings[i:i+2]
            for j in range(sides):
                u,v=ts[i:i+2]
                y,z=j/sides,(j+1)/sides
                n=(j+1)%sides
                add([a[j],a[n],b[n],b[j]],[(u,y),(u,z),(v,z),(v,y)])
        for end in (0,1):
            a=rings[-1 if end else 0]
            b=ring(end,.958); d=ring(end,.915)
            # Use a truly planar cross-section for each end face.
            pt=vertex((length*(end-.5),0,0))
            def enduv(idx):
                _,y,z=verts[idx]
                return (.5+y/(radius*2.15),.5+z/(radius*2.15)*(1 if end else -1))
            for j in range(sides):
                n=(j+1)%sides
                lo,hi=j/sides,(j+1)/sides
                for ids,uv in (([a[j],a[n],b[n],b[j]],[(.02,lo),(.02,hi),(.024,hi),(.024,lo)]),([b[j],b[n],d[n],d[j]],[(.024,lo),(.024,hi),(.032,hi),(.032,lo)])):
                    if not end:ids.reverse();uv.reverse()
                    add(ids,uv)
                ids=[pt,d[j],d[n]] if end else [pt,d[n],d[j]]
                add(ids,[enduv(v) for v in ids],1)
        # Recenter the closed solid on its volume centroid for animation.
        v=np.asarray(verts)
        tri=np.array([[f[0],f[i],f[i+1]] for f in faces for i in range(1,len(f)-1)])
        A,B,C=v[tri].transpose((1,0,2))
        weights=(np.cross(A,B)*C).sum(axis=1)
        assert weights.sum()>0
        center=(weights[:,None]*(A+B+C)).sum(axis=0)/(4*weights.sum())
        models.append(((v-center).tolist(),faces,uvs,slots))
    return models

def make_logs():
    bark=_make_mat('Bark',_bark,1008,.83)
    cross=_make_mat('Endgrain',_end,496,.73)
    models=[]
    for k,(verts,faces,uvs,slots) in enumerate(raw_logs()):
        mesh=bpy.data.meshes.new('SM_WLG_Log_%02d'%(k+1))
        mesh.from_pydata(verts,[],faces)
        mesh.materials.append(bark);mesh.materials.append(cross)
        uv0=mesh.uv_layers.new(name='UV0')
        for face,uv,slot in zip(mesh.polygons,uvs,slots):
            face.material_index=slot
            face.use_smooth=not slot
            for loop,co in zip(face.loop_indices,uv):
                uv0.data[loop].uv=co
        mesh.update()
        obj=bpy.data.objects.new(mesh.name,mesh)
        bpy.context.scene.collection.objects.link(obj)
        models.append(obj)
    return models
