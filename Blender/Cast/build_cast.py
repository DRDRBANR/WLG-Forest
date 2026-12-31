"""WLG character atelier. Authored in cm, right-handed, Y up, face +Z.
Run with Python 3.10+ and numpy. Output glTF skin matrices are in metres.
The hand-painted garment patterns and hair locks are geometry, not alpha cards.
"""
import json
import struct
from collections import defaultdict
from pathlib import Path
import numpy as np
from numpy import pi, sin, cos, exp

if __package__:
    from . import denim
else:
    import denim

HERE = Path(__file__).resolve().parent
V = lambda *a: np.array(a, dtype=float)
TAU = 2*pi
# sRGB, roughness, metal
SWATCH = {
    'Portrait': ('ffffff', .72, 0), 'Skin': ('df966a', .66, 0), 'Hands': ('df966a', .66, 0),
    'Lip': ('a86653', .68, 0), 'Nail': ('eeb29e', .46, 0),
    'Walnut': ('512b19', .73, 0), 'Chestnut': ('704126', .65, 0),
    'Espresso': ('251a19', .65, 0), 'Silk': ('3c2923', .54, 0),
    'Night': ('262143', .77, 0), 'Citrus': ('fd6416', .70, 0),
    'Wine': ('883340', .79, 0), 'Pine': ('1a3538', .78, 0),
    'Linen': ('ffedd0', .75, 0), 'Lens': ('194654', .16, .56),
    'Ice': ('89c6d3', .26, .36), 'Plaid': ('a44440', .76, 0),
    'Tartan': ('4c242f', .81, 0),
    'Graphite': ('20202b', .83, 0), 'Rib': ('32313f', .78, 0),
    'Jeans': ('2c3345', .85, 0), 'Leather': ('37282b', .46, 0),
    'Rubber': ('19171c', .79, 0), 'Silver': ('c1c7d7', .33, .71),
    'Lilac': ('b3a5d9', .66, 0), 'Pearl': ('ebe4e3', .72, 0),
    'Gold': ('efb55c', .35, .63), 'Citrine': ('ffb922', .21, .22),
    'Plum': ('583b66', .41, .18), 'Heather': ('757889', .87, 0),
    'Spectacles': ('211926', .26, .47), 'Scar': ('813127', .73, 0),
    'ScarEdge': ('e59772', .62, 0),
    'Fade': ('473327', .78, 0), 'Cocoa': ('291c19', .66, 0),
    'Coffee': ('39251f', .63, 0), 'Toffee': ('543829', .62, 0),
}


def unit(p):
    return p / np.maximum(1e-10, np.linalg.norm(p, axis=-1, keepdims=True))


def smooth(x):
    x = np.clip(x, 0., 1.)
    return (3.-2.*x)*x*x


def curve(values, samples=4):
    """Catmull-Rom with duplicated ends. Supports a radius column."""
    a = np.asarray(values, float)
    b = np.vstack([a[0], a, a[-1]])
    u = np.arange(samples)[:, None] / samples
    sections = []
    for p, q, r, s in zip(b, b[1:], b[2:], b[3:]):
        sections.append(q + u*.5*((r-p)+u*((2*p-5*q+4*r-s)+u*(3*(q-r)+s-p))))
    return np.vstack([*sections, a[-1]])


def gradient(a, axis, loop):
    if loop:
        return np.roll(a, -1, axis)-np.roll(a, 1, axis)
    return np.gradient(a, axis=axis)


class Model:
    def __init__(self, woman, player=False):
        self.woman = woman
        self.player = player
        self.swatches = SWATCH.copy()
        self.emission = {'Citrine': [.58,.155,.01]}
        self.texture = 'T_WLG_Denis.png' if self.player else 'T_WLG_Faces.png'
        self.name = 'SK_WLG_' + ('Player' if player else 'Irina' if woman else 'Juice')
        self.pieces = defaultdict(list)
        self.bones = {}
        self.children = defaultdict(list)
        self.pos = []
        self.height = 170 if woman else 181
        self.shoulder = self.height-40
        self.hip = 86 if woman else 88
        self.joint('root', None, (0,0,0))
        self.joint('pelvis', 'root', (0,self.hip,0))
        parent = 'pelvis'
        self.spine = [(self.hip,parent)]
        for i, t in enumerate((.17,.34,.54,.75,.93), 1):
            h = self.hip+(self.shoulder-self.hip)*t
            key = 'spine_%02d' % i
            self.joint(key, parent, (0,h,-1.2))
            parent = key
            self.spine.append((h,key))
        self.joint('neck_01', parent, (0,self.shoulder+1,0))
        self.joint('neck_02', 'neck_01', (0,self.shoulder+5,0))
        self.joint('head', 'neck_02', (0,self.height-23,1))
        self.joint('jaw', 'head', (0,self.height-22,0))

    def joint(self, key, parent, xyz):
        if parent:
            self.children[self.bones[parent]].append(len(self.pos))
        self.bones[key] = len(self.pos)
        self.pos.append(np.array(xyz, float))

    def surface(self, material, points, bone, uv=None, loop=True, reverse=False):
        a = np.asarray(points, float)
        h, w, _ = a.shape
        normal = unit(np.cross(gradient(a,1,loop), gradient(a,0,False)))
        if reverse:
            normal *= -1.
        ids = np.arange(h*w).reshape(h,w)
        p, q = ids[:-1], ids[1:]
        triangles = np.stack((p, np.roll(p,-1,1), q, q, np.roll(p,-1,1),
                              np.roll(q,-1,1)),axis=-1)[:, :w if loop else w-1].reshape(-1,3)
        if reverse:
            triangles = triangles[:,::-1]
        if uv is None:
            v, u = np.mgrid[0:h,0:w]
            uv = np.stack((u/w, v/(h-1)),axis=-1)
        joints = np.zeros((h*w,4), np.uint16)
        weights = np.zeros((h*w,4), np.float32)
        if isinstance(bone,str):
            joints[:,0] = self.bones[bone]
            weights[:,0] = 1.
        else:
            # Piecewise skin weights driven by a spatial coordinate or path length.
            x, keys = bone if isinstance(bone,tuple) else (a[:,:,1],bone)
            t = np.broadcast_to(x, (h,w)).flatten()
            stops = np.asarray([k for k,_ in keys])
            idx = np.clip(np.searchsorted(stops,t), 1,len(stops)-1)
            palette = np.asarray([self.bones[b] for _,b in keys])
            joints[:,0], joints[:,1] = palette[idx-1], palette[idx]
            weights[:,1] = smooth((t-stops[idx-1])/(stops[idx]-stops[idx-1]))
            weights[:,0] = 1.-weights[:,1]
        self.pieces[material].append((a.reshape(-1,3),normal.reshape(-1,3),
                                      uv.reshape(-1,2),joints,weights,triangles))

    def lathe(self, mat, profile, bone, x=0., n=48, folds=0., samples=2, deform=None):
        # y, horizontal half-width, depth, depth offset
        y,w,d,z = curve(profile,samples).T[:,:,None]
        t = np.arange(n)*TAU/n
        wrinkle = folds*(.6*cos(9*t+y*.25)+.27*sin(13*t-y*.33)+.2*cos(y*1.6+3*t))
        xyz = np.stack((x+(w+wrinkle)*sin(t), y+0*t, z+(d+wrinkle)*cos(t)),axis=-1)
        if deform:
            xyz = deform(xyz,t,y)
        self.surface(mat,xyz,bone)
        return xyz

    def oval(self, mat, pos, size, bone, n=20, rings=12, basis=None):
        t = np.arange(n)*TAU/n
        v = np.linspace(-pi/2+.002,pi/2-.002,rings)[:,None]
        p = np.stack((sin(t)*cos(v),sin(v)+0*t,cos(t)*cos(v)),axis=-1)*size
        if basis is not None:
            p = p @ basis
        self.surface(mat,np.asarray(pos)+p,bone)

    def rope(self, mat, path, radius, bone, n=10, samples=3, flat=1., axis=(0,0,1)):
        line = np.array(path,float)
        if line.shape[1]==3:
            line = np.column_stack((line, np.broadcast_to(radius,len(line))))
        path = curve(line,samples)
        pos = path[:,:3]
        t = np.arange(n)*TAU/n
        tangent = unit(np.gradient(pos,axis=0))
        # Parallel transport prevents twists where a cable points at the camera.
        front = np.array(axis,float)
        if abs(tangent[0] @ front)>.96:
            front = np.eye(3)[np.argmin(abs(tangent[0]))]
        frames = []
        for direction in tangent:
            right = unit(np.cross(direction,front))
            front = np.cross(right,direction)
            frames.append(sin(t[:,None])*right+flat*cos(t[:,None])*front)
        points = pos[:,None]+np.maximum(path[:,3,None,None],.005)*np.asarray(frames)
        if callable(bone):
            bone = bone(pos)
        self.surface(mat,points,bone)
        return points

    def write(self, dest):
        data = bytearray()
        views, accessors, primitives, materials = [],[],[],[]

        def add(binary):
            views.append(dict(buffer=0,byteOffset=len(data),byteLength=len(binary)))
            data.extend(binary)
            data.extend(b'\0'*(-len(data)%4))
            return len(views)-1

        def attr(a, dtype='<f4', bounds=False):
            a = np.asarray(a,dtype=dtype)
            acc = dict(bufferView=add(a.tobytes()),componentType={'<u2':5123,'<u4':5125,'<f4':5126}[dtype],
                       count=len(a),type={1:'SCALAR',2:'VEC2',3:'VEC3',4:'VEC4',16:'MAT4'}[a.shape[1]])
            if bounds:
                acc.update(min=a.min(axis=0).tolist(),max=a.max(axis=0).tolist())
            accessors.append(acc)
            return len(accessors)-1

        if __package__:
            from . import textile
        else:
            import textile
        fabric=[]
        for mat, groups in self.pieces.items():
            color,rough,metal = self.swatches[mat]
            rgb = np.array(list(bytes.fromhex(color)))/255.
            pbr = dict(baseColorFactor=[*(((rgb+.055)/1.055)**2.4),1.],
                       metallicFactor=metal,roughnessFactor=rough)
            if mat=='Portrait':
                pbr['baseColorTexture'] = dict(index=0)
            if mat in textile.KNIT or mat in textile.WEAVE:
                tile = (denim.bake(self.name) if mat=='Jeans' and not self.player
                        else textile.bake(mat,color))
                fabric.append((mat,tile))
                pbr.update(baseColorFactor=[1.,1.,1.,1.],roughnessFactor=.93,metallicFactor=0.,
                           baseColorTexture=dict(index=len(fabric)))
            material = dict(name='M_'+self.name[7:]+'_'+mat,pbrMetallicRoughness=pbr)
            if mat in self.emission:
                material['emissiveFactor'] = self.emission[mat]
            materials.append(material)
            pos, normals, uv, joints, weights = [np.concatenate(k) for k in list(zip(*groups))[:5]]
            if mat=='Jeans':
                uv=denim.mapping(pos,uv,self.player)
            elif mat in textile.KNIT or mat in textile.WEAVE:
                uv=textile.mapping(mat,pos,uv)
            offsets = np.cumsum([0]+[len(g[0]) for g in groups])
            triangles = np.concatenate([g[5]+offset for g,offset in zip(groups,offsets)])
            assert np.isfinite(pos).all() and np.min(np.linalg.norm(normals,axis=1))>.99, mat
            primitives.append(dict(attributes=dict(POSITION=attr(pos*.01,bounds=True),
                NORMAL=attr(normals),TEXCOORD_0=attr(uv),JOINTS_0=attr(joints,'<u2'),
                WEIGHTS_0=attr(weights)),indices=attr(triangles.reshape(-1,1),'<u4'),
                material=len(materials)-1))
        nodes = [dict(name=b) for b in self.bones]
        for parent, kids in self.children.items():
            nodes[parent]['children'] = kids
            for k in kids:
                nodes[k]['translation'] = ((self.pos[k]-self.pos[parent])*.01).tolist()
        bind = np.tile(np.eye(4),(len(nodes),1,1))
        bind[:,3,:3] = -np.array(self.pos)*.01
        skin = dict(name='Rig_'+self.name[7:], skeleton=0, joints=list(range(len(nodes))),
                    inverseBindMatrices=attr(bind.reshape(-1,16)))
        nodes.append(dict(name=self.name,mesh=0,skin=0))
        doc = dict(asset=dict(version='2.0',generator='WLG Cast'),scene=0,
                   scenes=[dict(nodes=[0,len(nodes)-1])],nodes=nodes, skins=[skin],
                   meshes=[dict(name=self.name,primitives=primitives)],materials=materials,
                   bufferViews=views,accessors=accessors)
        if 'Portrait' in self.pieces:
            atlas = add((HERE/self.texture).read_bytes())
            doc['images'] = [dict(name='T_'+self.name[7:]+'_Portrait',bufferView=atlas,mimeType='image/png')]
            doc['textures'] = [dict(source=0)]
            for mat,tile in fabric:
                name='T_'+self.name[7:]+'_'+mat+'_Yarn'
                doc['textures'].append(dict(source=len(doc['images'])))
                doc['images'].append(dict(name=name,bufferView=add(tile),mimeType='image/png'))
        doc['buffers'] = [dict(byteLength=len(data))]
        meta = json.dumps(doc,separators=(',',':')).encode('utf-8')
        meta += b' '*(-len(meta)%4)
        blob = struct.pack('<4sIII4s',b'glTF',2,28+len(meta)+len(data),len(meta),b'JSON')
        blob += meta + struct.pack('<I4s',len(data),b'BIN\0') + data
        (dest/(self.name+'.glb')).write_bytes(blob)
        print(self.name, len(nodes)-1,'bones,',sum(len(g[5]) for t in self.pieces.values() for g in t),'tris')

    def portrait(self):
        # Silhouette and landmarks in pixels of the painted diffuse atlas. The
        # two different profiles include the chin, mouth, nose and brow ridge.
        f, h = self.woman, self.height
        centre = 1331 if f else 462
        scale = .039 if f else .040
        profile = ([
            (24,10,-10,-15), (50,113,80,-105), (100,188,153,-179),
            (170,242,205,-228), (245,261,236,-255), (315,264,248,-263),
            (403,257,241,-266), (460,252,226,-263), (530,242,228,-251),
            (600,223,227,-215), (665,202,229,-146), (710,179,224,-73),
            (755,139,210,6), (790,100,212,105), (824,54,204,154),(836,7,187,179)
        ] if f else [
            (24,9,-30,-38), (55,130,80,-150), (115,208,161,-206),
            (180,254,214,-249), (260,275,248,-270), (345,277,262,-274),
            (420,281,246,-270), (491,286,244,-251), (547,290,245,-233),
            (630,291,264,-175), (685,281,252,-134), (743,256,251,-91),
            (790,210,250,-20), (835,132,238,58), (869,65,215,141),(880,8,189,180)])
        y, radius, front, back = curve(profile,7)[::-1].T[:,:,None]
        t = np.arange(152)*TAU/152
        x = radius*sin(t)
        z = (front+back)*.5+(front-back)*.5*cos(t)
        def bump(cx,cy,sx,sy):
            return exp(-((x-cx)/sx)**2-((y-cy)/sy)**2)
        def both(cx,cy,sx,sy):
            return bump(cx,cy,sx,sy)+bump(-cx,cy,sx,sy)
        eyes, nose, lip = (465,600,694) if f else (428,539,635)
        g = both(113,eyes,81,48)
        relief = (23*both(146,eyes+78,97,72) - 19*g + 26*both(112,eyes,49,32)
                  + 15*both(100,eyes-74,78,32) + 32*bump(0,eyes+56,34,98)
                  + (52 if f else 62)*bump(1,nose-7,47,38)
                  + 21*both(44,nose+5,27,19) - 13*both(30,nose+20,15,8)
                  + 12*bump(0,lip-13,79,15)+15*bump(0,lip+22,72,17)
                  - 6*bump(0,lip+1,84,6) - 10*both(95,lip-12,22,18)
                  + 7*bump(0,lip+90,73,36))
        z += smooth(cos(t)*2)*relief
        points = np.stack((scale*x, h-scale*(y-24)+0*x,scale*z+1.65),axis=-1)
        # Continue local skin and beard colours behind the visible cheek.
        u = centre+x*(1.-.20*smooth((-cos(t)-.02)*3))
        v = np.maximum(y, 63+60*(x/270)**2)
        uv = np.stack((u/1774.,v/887.),axis=-1)
        jaw_mix = smooth((y-lip+3)/67)*smooth(cos(t)*1.8)
        self.surface('Portrait',points,(jaw_mix,[(0.,'head'),(1.,'jaw')]),uv)
        self.lathe('Skin',[(h-45,7,7,-.5),(h-38,7.3,7,-.7),
                            (h-32,6.6,6.3,0),(h-23,7,7,0)],
                   [(h-41,'spine_05'),(h-35,'neck_01'),(h-31,'neck_02'),(h-25,'head')])
        for sign, side in ((-1,'r'),(1,'l')):
            self.joint('eye_'+side, 'head', (sign*4.4,h-scale*(eyes-24),9.2))
            ear = V(sign*(10.15 if f else 11.4),h-19,1.3)
            self.oval('Skin',ear,(2.2,3.8,1.84),'head')
            self.oval('Lip',ear+V(sign*.5,.1,1.22),(1.2,2.52,.68),'head')
        self.hair()
        if not f:
            self.spectacles(points)

    def spectacles(self, face):
        # All dimensions in cm. A dark acetate front, inset brass hardware
        # and temples that turn back just above the ears. Rims follow the head.
        height = self.height-16.52
        for side in (-1,1):
            def at(x,y,z):
                return (side*x,height+y,z)
            a = np.linspace(0, TAU, 65)
            for r,depth,wire,mat in [(3.54,12.99,.235,'Spectacles'),(3.355,13.07,.058,'Gold')]:
                self.rope(mat,[at(4.5+r*cos(u),r*sin(u),depth-.56*cos(u)) for u in a],
                          wire,'head',n=12,samples=1)
            self.rope('Spectacles',[at(*p) for p in ((7.89,.44,12.45),(9.04,.55,12.12),
                (10.51,.44,10.05),(11.82,.38,5.62),(12.02,.47,1.58),
                (11.8,-.52,-.17),(11.19,-1.69,-.8))],.205,'head',n=12)
            self.oval('Gold',at(8.43,.57,12.46),(.34,.235,.145),'head')
            self.oval('Spectacles',at(1.11,-.29,12.39),(.19,.52,.52),'head')
        self.rope('Spectacles',[(-1.18,height+.84,13.53),(-.72,height+1.16,13.88),
            (0.,height+1.29,14.01),(.72,height+1.16,13.88),(1.18,height+.84,13.53)],
            .217,'head',n=12)
        # Project the lightning-shaped scar directly onto the brow patch,
        # sampling across successive profile rows for an unbroken silhouette.
        front = face[:,:face.shape[1]//4+1]
        def depth(x,y):
            return np.interp(y, front[:,0,1], [np.interp(x,row[:,0],row[:,2]) for row in front])
        path=np.array([(3.37,173.55,.026),(1.89,171.23,.193),(3.36,171.60,.172),(2.20,169.03,.018)])
        for mat,dx,dz,w in [('ScarEdge',.062,.018,1.23),('Scar',0.,.05,1.)]:
            line=[]
            for a,b in zip(path[:-1],path[1:]):
                for x,y,width in np.linspace(a,b,13,endpoint=False):
                    line.append((x+dx,y,depth(x+dx,y)+dz,width*w))
            x,y,width=path[-1]
            line.append((x+dx,y,depth(x+dx,y)+dz,width*w))
            self.rope(mat,line,1.,'head',n=10,samples=1,flat=.38)

    def hair(self):
        if self.woman:
            if __package__:
                from .hair_irina import make_hair
            else:
                from hair_irina import make_hair
        else:
            if __package__:
                from .hair_juice import make_hair
            else:
                from hair_juice import make_hair
        make_hair(self)

    def headset(self):
        h = self.height
        a = np.linspace(-pi/2,pi/2,32)
        band = np.stack((14.45*sin(a),h-17.4+19.2*cos(a),cos(a)*.5),axis=-1)
        self.rope('Graphite',band,1.13,'head',16,1,1.66)
        self.rope('Plum',band+V(0,0,1.72),.35,'head',10,1)
        for s in (-1,1):
            ear = V(s*14.5,h-19,1.)
            self.oval('Rubber',ear,(3.94,6.87,5.55),'head',32,18)
            self.oval('Plum',ear+V(s*1.84,0,0),(2.6,6.23,5.27),'head',32,18)
            self.oval('Graphite',ear+V(s*2.7,0,0),(2.1,5.55,4.7),'head',32,18)
            self.oval('Lilac',ear+V(s*4.68,0,0),(.18,1.65,1.4),'head')

    def legs(self, s, side):
        f, hip = self.woman, self.hip
        x = s*(9.6 if f else 11.)
        thigh,calf,foot,toe = (name+'_'+side for name in ('thigh','calf','foot','ball'))
        self.joint(thigh,'pelvis',(x,hip,0))
        self.joint(calf,thigh,(x,47,1.4))
        self.joint(foot,calf,(x,10,0))
        self.joint(toe,foot,(x,4,10))
        skin = [(19,foot),(26,calf),(40,calf),(53,thigh),(hip-9,thigh),(hip+6,'pelvis')]
        self.lathe('Jeans',[(15,6.6,6.2,0),(27,7,6.8,-1),(34,7.3,7,-.7),
                   (39,6.5,6.7,1),(42,6.9,7,1),(46,7,7.2,1.3),(49,7.5,7.3,1.2),
                   (52,7.2,7.7,.3),(67,9.3,9.7,.2),(hip-9,10.6,11.5,-.4),
                   (hip,9.3,10.1,-.8),(hip+6,8.1,8.1,-1)],skin,x,36,.26,
                   deform=lambda p,a,y:denim.fit(p,a,s,self.name))
        leather = 'Graphite' if f else 'Leather'
        shoe = [(0.,1.,1.,4),(.05,7.,12.,4),(.53,8.35,14.4,4),
                (2.65,8.6,14.7,4),(3.1,8.23,14.37,4),(3.2,7.75,14.,4)]
        self.lathe('Rubber',shoe,foot,x)
        self.lathe(leather,[(3.,8.,14.,4.),(5.,8.15,14.3,4.),(7.,8.,13.9,3.8),
                 (8.6,7.74,13.3,3.45),(10.7,7.44,11.2,2.),(13.,7.28,8.4,.4),
                 (16.,7.66,7.97,0),(18.,7.65,7.5,0),(22.,8.25,8.,-.44),
                 (27.,8.45,8.8,-.4)],skin,x,48,.09)
        self.lathe('Rib' if f else 'Leather',[(18.,7.6,7.6,0),(18.4,8.3,8.3,0),
                   (21.5,8.45,8.43,0),(21.8,8.2,8.25,0)],skin,x)
        self.lathe('Lilac' if f else 'Gold',[(19.,8.33,8.3,0),(19.5,8.45,8.41,0),
                   (19.8,8.39,8.4,0)],skin,x)
        self.lathe('Rib' if f else 'Leather',[(25.,8.4,8.6,-.4),(25.4,9.,9.2,-.4),
                   (30.4,9.,9.2,-.4),(31.,8.3,8.6,-.4),(30.9,6.1,6.,-.4)],calf,x,64,.1)
        self.oval('Silver' if f else 'Gold',(x+s*5.9,20.,6.),(1.34,1.27,.79),skin)
        for i in range(3):
            y = 11.+i*1.9
            z = (13.,10.4,8.8)[i]
            self.rope('Lilac' if f else 'Leather',[(x-3.1,y-.33,z-1),(x,y,z+.25),
                       (x+3.1,y+.33,z-1.6)],.33,foot)

    def hands(self,s,side,wrist,forward,dorsal_axis=None):
        # The right hand of the wizard is closed around the staff. Both skeletons
        # retain separate metacarpals and three deforming joints for every digit.
        hold = not self.woman and not self.player and s<0
        key = 'hand_'+side
        self.joint(key,'lowerarm_'+side,wrist)
        along = unit(forward)
        across = unit(np.cross(V(s,0,0) if dorsal_axis is None else dorsal_axis,along))
        back = unit(np.cross(along,across))
        frame = np.array([back,along,across])
        def at(b,d,a):
            return wrist+V(b,d,a)@frame
        digits = []
        if not self.player:
            self.oval('Skin',at(0,4.2,0),(2.74,6.17,5.08),key,32,20,frame)
        for i,name in enumerate(('index','middle','ring','pinky','thumb')):
            a = (3.33,1.13,-1.07,-3.11,4.2)[i]
            d = (8.15,8.8,8.36,7.52,3.3)[i]
            span = (7.55,8.22,7.71,6.4,6.1)[i]
            if i==4:
                path = [(-.68,d,a),(-2.01,4.9,5.18),(-2.9,6.37,5.83),(-3.1,8.4,5.26)]
                if hold:
                    path = [(-.68,d,a),(-2.95,4.56,4.36),(-5.1,6.85,3.95),(-5.13,9.28,2.1)]
            elif hold:
                path = [(.15,d,a),(-.92,10.52,a),(-3.23,11.33,a),(-5.24,9.59,a)]
            else:
                path = [(-.06,d,a),(-.32,d+.42*span,a*1.09),
                        (-1.1,d+.76*span,a*1.15),(-2.22,d+span*.98,a*1.16)]
            pts = np.array([at(b,d,-s*u) for b,d,u in path])
            parent = key
            if i!=4:
                parent = name+'_metacarpal_'+side
                self.joint(parent,key,at(0,2,-s*a*.51))
            names = [name+'_%02d_'%j+side for j in (1,2,3)]
            for k, point in zip(names,pts):
                self.joint(k,parent,point)
                parent = k
            if self.player:
                digits.append((np.asarray(path),names))
                continue
            def fingers(pos):
                u = np.linspace(0.,4.,len(pos))[:,None]
                return (u,[(0.,key),(.34,names[0]),(.72,names[0]),(1.28,names[1]),
                           (1.72,names[1]),(2.28,names[2])])
            end = pts[-1]+unit(pts[-1]-pts[-2])*.62
            r = (1.075,1.1,1.065,.97,1.28)[i]
            self.rope('Skin',np.vstack((pts,end)),r*V(1.11,1.,.94,.76,.01),fingers,
                      n=20,samples=5,axis=back)
            if not hold:
                axis = unit(pts[3]-pts[2])
                lateral = unit(np.cross(axis,back))
                dorsal = np.cross(lateral,axis)
                # Cross-section ordered for a positive determinant.
                self.oval('Nail',pts[3]-.56*axis+dorsal*(r*.82),
                          (.13,.89,.64*r),names[-1],12,8,np.array([dorsal,axis,lateral]))
        if hold:
            self.wand(at(-3.25,8.35,0),across,key)
        if not self.player:
            return

        # Denis. Work in a mirrored hand frame (back, length, thumb side).
        # Keep every part, including the nails, in the removable Hands section.
        basis = np.array([back,along,-s*across])
        parts = self.pieces['Hands']
        start = len(parts)
        def skin(points,weights,loop=True):
            self.surface('Hands',wrist+points@basis,weights,loop=loop,reverse=s<0)

        # Four roots share the sides between adjacent fingers. Their outer
        # perimeter forms the last ring of the palm. The web extends further
        # on the palm side than the row of knuckles on the back of the hand.
        theta = np.arange(-4,20)*pi/12
        q = np.clip(2*cos(theta),-1.,1.)
        edge = np.clip(sin(theta)/sin(pi/3),-1.,1.)
        ends = V(4.14,2.23,.03,-2.09,-3.96)
        roots = []
        for i in range(4):
            a = (ends[i]+ends[i+1]+edge*(ends[i]-ends[i+1]))*.5
            d = np.interp(a,[-3.96,-3.11,-1.07,1.13,3.33,4.14],[7.19,7.52,8.36,8.8,8.15,7.98])
            bump = sum(exp(-((a-p[0,2])/.67)**2) for p,_ in digits[:4])
            b = q*(1.12-.43*(a/4.15)**4+(.16+.075*q)*bump)-.18*(a/4.15)**2
            sidewall = 1.-q*q
            outside = ((i==0)&(edge>.99)) | ((i==3)&(edge<-.99))
            d += .52-.45*q+.56*sidewall*(~outside)
            a += .26*edge*sidewall*outside
            roots.append(np.stack((b,d,a),axis=-1))
        rim = np.concatenate([*(r[:8] for r in roots[:0:-1]),roots[0][:12],
                              *(r[12:20] for r in roots[:3]),roots[3][12:]])
        u = rim[:,2]/4.4
        t = np.linspace(-.3,1,23)[:,None]
        d = -.8+(rim[:,1]+.8)*t
        # The thenar pad wraps around the thumb joint. Leave a hollow in
        # the middle of the palm between it and the heel below the pinky.
        a = u*(3.25+1.15*smooth(t/.73))+.52*exp(-((d-4.)/2.1)**2)*smooth(u)
        pad = .97*exp(-((a-2.32)/1.77)**2-((d-3.52)/2.74)**2)
        pad += .52*exp(-((a+2.35)/1.46)**2-((d-3.6)/3.2)**2)
        depth = np.sign(rim[:,0])*np.sqrt(np.maximum(0.,1.-u**4))
        b = depth*(1.93-.72*smooth(t/.77)+pad*(depth<0))
        tendons = sum(exp(-((a-p[0,2]*(.52+.48*t))/.37)**2) for p,_ in digits[:4])
        b += .115*tendons*(depth>0)*smooth(t/.54)
        b += (rim[:,0]-b)*smooth((t-.62)/.38)
        palm = np.stack((b,d,a),axis=-1)
        palm[-1] = rim
        skin(palm,(d,[(-.8,'lowerarm_'+side),(1.,key)]))
        # Open the palm along its radial side. The thumb grows out of this
        # boundary so there is no separate cylinder embedded in the palm.
        keep = np.ones((len(palm)-1,len(rim)),bool)
        keep[9:17,31:43] = False
        *data,faces = parts.pop()
        parts.append((*data,faces.reshape(*keep.shape,2,3)[keep].reshape(-1,3)))
        socket = np.concatenate((palm[13:9:-1,31],palm[9,31:43],palm[9:17,43],
                                 palm[17,43:31:-1],palm[17:13:-1,31]))

        # Profile along the three phalanges. Width, dorsal height and pad
        # depth vary independently. Shallow creases face into the grasp.
        profile = np.array([
            (0.,1.05,1.12,1.17),(.57,.98,.89,1.01),(.83,.94,.87,.94),
            (.96,.98,.96,.86),(1.,.985,.97,.80),(1.08,.97,.95,.88),
            (1.24,.90,.82,.92),(1.68,.84,.74,.83),(1.90,.87,.80,.74),
            (2.,.89,.83,.68),(2.09,.87,.79,.78),(2.28,.82,.72,.82),
            (2.54,.79,.67,.87),(2.86,.77,.63,.85),(3.,.73,.60,.78),
            (3.12,.64,.54,.67),(3.21,.47,.40,.48),(3.26,.28,.24,.29),
            (3.28,0.,0.,0.)])
        for i,(path,names) in enumerate(digits):
            thumb = i==4
            scale = (.96,.98,.935,.82,1.11)[i]
            if thumb:
                path[2] = (-2.72,6.51,5.67)
                path[3] = (-3.38,8.52,5.36)
            spine = curve(path,16)
            spine = np.vstack((spine,spine[-1]+.28*(path[-1]-path[-2])))
            station = np.r_[np.arange(49)/16,3.28]
            seed = V(.49,0,.87) if thumb else V(1,0,0)
            def section(t,angle,lift=0.):
                # Parallel cross-sections follow the relaxed curl of each digit.
                def sample(array):
                    return np.stack([np.interp(t,station,v) for v in array.T],axis=-1)
                direction = unit(sample(np.gradient(spine,station,axis=0)))
                lateral = unit(np.cross(seed,direction))
                dorsal = np.cross(direction,lateral)
                w,h,p = [scale*np.interp(t,profile[:,0],v) for v in profile.T[1:]]
                x,z = sin(angle),cos(angle)
                # A flatter nail bed and a round, slightly asymmetric pulp.
                y = np.where(z>0,h*z*(1.+.22*x*x),p*z)+lift
                return sample(spine)+lateral*(w*x)[...,None]+dorsal*y[...,None]
            t = profile[:,0,None]
            angle = np.arange(len(socket))*TAU/len(socket) if thumb else theta
            finger = section(t,angle)
            # The root and its shared webs stay with the palm. Transfer
            # the weight onto the proximal phalanx just past the web.
            finger[0] = socket if thumb else roots[i]
            if thumb:
                finger[1] = .45*socket+.55*finger[2]
            else:
                # Ease out of the web into a rounder first phalanx.
                middle = .5*(finger[0]+finger[1])
                middle[:,0] += .065*cos(angle)
                finger = np.insert(finger,1,middle,axis=0)
                t = np.insert(t,1,.285,axis=0)
            weights = [(0.,key),(.53,names[0]),(.76,names[0]),(1.24,names[1]),
                       (1.74,names[1]),(2.26,names[2])]
            skin(finger,(t,weights))
            # The last ring converges to one point. Keep one triangle per
            # sector there and weld all copies of the tip below.
            *data,faces = parts.pop()
            end = len(faces)-2*len(angle)
            parts.append((*data,np.vstack((faces[:end],faces[end::2]))))
            # A shallow plate with an arched cuticle, rounded corners and a
            # narrow bevel sunk into the fingertip. One rigid distal weight.
            v,x = np.meshgrid(np.linspace(-1,1,9),np.linspace(-1,1,13),indexing='ij')
            t = 2.77+.34*v*(1.-.26*x**4)
            angle = x*.79*(1.-.13*v**4)
            lift = scale*(.064-.095*(v**8+x**8))
            skin(section(t,angle,lift),names[2],loop=False)

        # Weld the shared rings, then compute smooth normals over the joins.
        patches = parts[start:]
        pos,_,uv,j,w = [np.concatenate(a) for a in list(zip(*patches))[:5]]
        offsets = np.cumsum([0]+[len(g[0]) for g in patches])
        tri = np.concatenate([g[5]+o for g,o in zip(patches,offsets)])
        _,ids,remap = np.unique(pos.round(7),axis=0,return_index=True,return_inverse=True)
        used,tri = np.unique(remap.reshape(-1)[tri],return_inverse=True)
        ids,tri = ids[used],tri.reshape(-1,3)
        normals = np.zeros_like(pos[ids])
        a,b,c = pos[ids][tri.T]
        face = unit(np.cross(b-a,c-a))
        for column in tri.T:
            np.add.at(normals,column,face)
        parts[start:] = [(pos[ids],unit(normals),uv[ids],j[ids],w[ids],tri)]

    def wand(self, grip, axis, parent):
        self.joint('FX_Wand',parent,grip)
        key = 'FX_Wand'
        # The staff passes between curled fingers and the opposed thumb.
        if axis[1]<0:
            axis = -axis
        def piece(mat,heights,radii):
            self.rope(mat,[grip+axis*q for q in heights],radii,key,20,2)
        piece('Leather',[-9,-8,-6,6,9,10,12,43,44],[.12,1.66,1.4,1.35,1.65,1.65,1.,.45,.07])
        for q,r in ((-7,1.7),(-5,1.55),(6.4,1.58),(9.5,1.78),(12.3,1.1),(38,.75),(43,.8)):
            piece('Gold',[q-.5,q,q+.5],[r*.89,r,r*.89])
        top = grip+axis*46.
        right = unit(np.cross(axis,V(0,0,1.)))
        angle = np.linspace(0,TAU,36)
        self.rope('Gold',[top+3.15*(right*cos(a)+axis*sin(a)) for a in angle],.34,key,10,1)
        piece('Citrine',[43.2,45.9,46.25,48.8],[.01,1.76,1.74,.01])

    def arm(self,s,side):
        f, h = self.woman, self.shoulder
        wand = not f and not self.player and s<0
        shoulder = V(s*(19.5 if f else 24),h-2.,0)
        elbow = V(s*(29.4 if f else 35.),h-29,3.6)
        wrist = V(s*(34.5 if f else 43),h-53,12.4)
        if wand:
            elbow = V(-39,h-25,5.2)
            wrist = V(-44,h-14,32.7)
        clav,upper,lower = (name+'_'+side for name in ('clavicle','upperarm','lowerarm'))
        self.joint(clav,'spine_05',(s*5,h-2,0))
        self.joint(upper,clav,shoulder)
        self.joint(lower,upper,elbow)
        direction = unit(wrist-elbow)
        def weights(pos):
            v = np.linalg.norm(pos-shoulder,axis=-1)[:,None]
            return (v,[(0.,clav),(9.,upper),(24.,upper),(34.,lower)])
        mat = 'Graphite' if f else 'Wine' if self.player else 'Night'
        width = 8.7 if f else 10.2
        sleeve = (shoulder+V(-s*6,2,0),shoulder,shoulder*.56+elbow*.44,elbow,
                  elbow*.8+wrist*.2,elbow*.5+wrist*.5, wrist-6*direction, wrist-3*direction,
                  wrist-2*direction)
        self.rope(mat,sleeve,width*V(.37,.99,1.,.96,.97,1.03,1.13,1.,.52),weights,44,5)
        self.oval(mat,shoulder+V(-s*1.35,-1,0),(width*1.07,width*.99,width),upper,36,19)
        def cuff(color,offset,dist,radius):
            p = wrist+direction*offset
            self.rope(color,[p+q*dist*direction for q in (-.5,-.45,.4,.5)],
                      radius*V(.99,1.,1.,.98),lower,48,1)
        if self.player:
            cuff('Wine',-7.,6.,11.84)
            cuff('Linen',-7.5,.87,11.96)
            cuff('Linen',-1.,6.,6.5)
        elif f:
            cuff('Rib',-2.,6.,6.72)
            for i in (-2.8,-1.55):
                cuff('Lilac',i,.53,6.8)
        else:
            cuff('Gold',-8.,.65,11.65)
            cuff('Gold',-5.2,.51,11.72)
            cuff('Citrus',-2.27,2.,10.03)
            self.oval('Skin',wrist-direction*1.72,(3.94,4.31,4.24),lower)
        self.oval('Linen' if self.player else 'Rib' if f else 'Citrus',
                  wrist-direction*2.83,(6.6 if f or self.player else 9.83,
                  6.6 if f or self.player else 9.83,1.8),lower,36,14,
                  np.array([unit(np.cross(direction,V(1,0,0))),
                            unit(np.cross(direction,np.cross(direction,V(1,0,0)))),direction]))
        self.hands(s,side,wrist,direction)

    def robe(self):
        # Continuous pleats, orange insert and brass embroidery repeat the
        # palette and five-pointed stars of BlueHour/06_House/Robe.
        profile = [(26,36,29,0),(37,35,28,0),(58,32,25.8,0),(81,29,23.,.4),
                   (102,26,21.3,1.),(114,25.5,20.5,1.3),(128,26.8,19.5,1.),
                   (137,26.3,17.4,.4),(142,22.5,13.3,-.25),(145,14.4,10.3,0),
                   (146,6.,6.,0)]
        p = curve(profile,6)
        def garment(angle,y,extra=0.):
            a,y = np.broadcast_arrays(angle,y)
            w,d,z = [np.interp(y,p[:,0],p[:,k]) for k in (1,2,3)]
            pleat = (1.-smooth((y-28.)/101))*(1.34*cos(10*a+.007*y)+.45*sin(17*a-.024*y))
            return np.stack(((w+extra+pleat)*sin(a),
                             y+smooth((51-y)/25.)*1.12*sin(8*a),
                             (d+extra+.84*pleat)*cos(a)+z),axis=-1)
        def cloth(mat,lo,hi,n,m,extra,a0,a1):
            y = np.linspace(lo,hi,m)[:,None]
            self.surface(mat,garment(np.linspace(a0,a1,n),y,extra),self.spine,loop=False)
        cloth('Night',26.,146.,121,69,0.,0.,TAU)
        cloth('Citrus',26.1,145.,19,68,.21,-.218,.218)
        for y,w,mat in ((26.,2.8,'Citrus'), (30.4,.63,'Gold'),(33.,.47,'Gold')):
            cloth(mat,y,y+w,121,3,.37,0.,TAU)
        for s in (-1,1):
            a = s*.218
            cloth('Gold',26.2,144.,3,65,.48,a-.012,a+.012)
            self.rope('Citrus',[(s*6,145,7),(s*11.8,143,12),(s*13,138,15.8),
                      (s*8.6,132,19.6),(s*4.,123.,21.65),(s*2.7,120,21.7)],
                      [1.32,2.77,2.92,2.8,2.21,.13],self.spine,24,4,.52)
            self.rope('Gold',[(s*5.6,144,8.5),(s*10.8,143,13.7),(s*11.5,138,17.55),
                     (s*7.4,132,21.4),(s*3.,122.,22.9)],.31,self.spine)
        for i in range(24):
            a = (i+.5)*TAU/24
            if min(a,TAU-a)<.23:
                continue
            ray = np.arange(11)*pi/5
            size = np.where(np.arange(11)%2,1.44,3.04)
            outline = garment(a+sin(ray)*size/33,50.+cos(ray)*size,.49)
            centre = garment(a,50.,.8)
            self.surface('Gold',np.array([outline,centre+(outline-centre)*.01]),'pelvis',
                         loop=False,reverse=True)
        for r,z,mat in ((4.76,22.1,'Gold'),(3.88,22.94,'Night'),(2.87,23.41,'Citrine')):
            self.oval(mat,(0,123.,z),(r,r,1.21),self.spine,32,18)

    def sweater(self):
        self.swatches['SnowKnit']=self.swatches['Graphite']
        self.lathe('SnowKnit',[(76.,14,9,0),(76.6,19.6,13.4,0),(81.,21.,13.4,0),
            (84.,22.3,14.2,0),(86.,22.,14.,0),(90.,20.3,13.6,0),
            (94.,20.9,13.4,0),(99.,19.46,13.1,.2),(108.,19.5,13.96,.6),
            (115.,21.,15.4,1.5),(119.,21.9,15.,1.5),(126.,22.,12.98,1.4),
            (130.,19.,11.4,.4),(134.,11.,8.7,0),(135.,6.,6.6,0)],self.spine,n=64,folds=.28,samples=4)
        self.lathe('Rib',[(74,18.,12.8,0),(74.2,20.,13.6,0),(75.,21.,14.1,0),
                     (81.,21.6,14.,0),(82.,20.6,13.8,0)],self.spine,n=80,folds=.11)
        self.lathe('Rib',[(131.,10.,10.,0),(132.,11.8,10.4,0),
                         (135.6,10.4,9.,0),(136.6,8.7,8.,0),(136.,6.,6.,0)],self.spine,n=64,folds=.06)
        for y in (76.1,78.):
            self.lathe('Lilac',[(y,21.45,14.4,0),(y+.54,21.48,14.4,0)],self.spine,n=64)
        # The six branches are knitted into the chest texture around the pin.
        self.oval('Plum',(0,107.,14.85),(4.1,4.1,1.26),self.spine)
        self.oval('Lilac',(0,107.,15.72),(3.24,3.24,1.15),self.spine)
        self.rope('Graphite',[(-14.,145.,3.),(-16.,138.,7.7),(-14.,127.,12.),
               (-13.,111.,13.9),(-14.,94.,12.),(-18.,82.,9.),(-17.,77.,7.2)],.29,self.spine)

    def winter_coat(self):
        if __package__:
            from .denis import make_head
        else:
            from denis import make_head
        make_head(self)
        shell = self.lathe('Wine',[(79.,12.,9.,0),(80.,22.,15.,0),(83.,23.,16.,0),(96.,22.,15.,0),
            (102.,22.6,15.6,0),(116.,24.,16.8,0),(133.,26.,17.4,0),
            (139.,24.,16.,0),(141.,18.,13.,0),(141.6,6.,5.,0)],self.spine,n=72,folds=.22,samples=4)
        def jacket(a,y):
            width = np.interp(y,[83,96,116,133,140],[23,22,24,26,24])
            depth = np.interp(y,[83,96,116,133,140],[16,15,16.8,17.4,16])
            return V((width+.34)*sin(a),y,(depth+.34)*cos(a))
        # Woven check. Split the shell by face instead of adding intersecting
        # piping over the fabric. Share smooth normals at all colour boundaries.
        original = self.pieces['Wine'].pop()
        tri = original[-1].reshape(-1,2,3)
        v,u = np.divmod(tri[:,0,0],shell.shape[1])
        a = np.minimum(u % 6,5-u%6)
        b = np.minimum(v % 6,5-v%6)
        pattern = np.where((a==0)&(b==0),0,np.where((a==0)|(b==0),1,
                  np.where((a==2)&(b==2),2,3)))
        for i,mat in enumerate(('Tartan','Wine','Plaid','Wine')):
            ids,ix = np.unique(tri[pattern==i],return_inverse=True)
            self.pieces[mat].append((*[array[ids] for array in original[:-1]],ix.reshape(-1,3)))
        self.rope('Leather',[jacket(0.,y)+V(0.,0.,.3) for y in range(82,141,3)],
                  1.84,self.spine,14,2,.56)
        for y in (85,101,110,119,128,137):
            self.oval('Gold',jacket(0.,y)+V(0.,0.,1.41),(1.1,1.1,.54),self.spine)
        self.lathe('Leather',[(89.,23.,16.,0),(90.,24.,17.,0),(95.,24.,17.,0),
                   (95.6,23.,16.,0)],self.spine,n=64)
        self.rope('Gold',[(-4,90,17.6),(-4,95,17.6),(4,95,17.6),(4,90,17.6),(-4,90,17.6)],
                  .65,self.spine,12,2)
        for s in (-1,1):
            self.oval('Leather',(s*15.3,91.7,13.8),(5.4,7.1,3.9),self.spine,28,18)
            self.oval('Gold',(s*15.3,92.4,17.5),(1.,1.,.51),self.spine)
        for y,w,d,z in [(139.,21.2,19.5,1.3),(143.9,18.,17.65,1.65)]:
            def fold(xyz,t,_):
                xyz[:,:,1] += .77*sin(2*t+y*.3)-2.85*cos(t)
                return xyz
            self.lathe('Pine',[(y-5,w-2,d-2,z),(y-3,w,d,z),(y,w+.7,d+.63,z),
                       (y+2.6,w,d,z),(y+4.4,w-3,d-3,z),(y+4.55,w-6,d-6,z),
                       (y+3.8,7.3,7.,.1),(y+2.,5.,4.75,-.3)],
                       [(139,'spine_05'),(146,'neck_01'),(155,'neck_02')],n=72,folds=.14,deform=fold)
        self.oval('Gold',(11.6,138.6,18.18),(3.36,3.36,1.82),'spine_05')
        self.oval('Pine',(11.6,138.6,19.0),(2.85,2.85,1.44),'spine_05')
        for a in np.arange(3)*pi/3:
            self.rope('Linen',[(11.6+sin(a)*t,138.6+cos(a)*t,20.46-.08*t*t)
                      for t in (-2.28,0.,2.28)],.26,'spine_05',8,3)

    def assemble(self):
        if self.player:
            self.winter_coat()
        else:
            self.portrait()
        for s,side in ((-1,'r'),(1,'l')):
            self.legs(s,side)
            self.arm(s,side)
        if self.player:
            return self
        if self.woman:
            self.sweater()
        else:
            self.robe()
        return self


if __name__ == '__main__':
    for female in (False,True):
        Model(female).assemble().write(HERE)
    Model(False,player=True).assemble().write(HERE)
