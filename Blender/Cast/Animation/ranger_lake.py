"""The blue-hour shore for the ranger's Blender preview. Units are metres.

The pier is the project's own mesh with its lamp sockets. All other scenery
uses linked meshes and built-in materials, without linked .blend libraries.
"""
from pathlib import Path
from math import sin, cos, exp, pi, tau, radians
from random import Random

import bpy

PIER = Path(__file__).resolve().parents[2] / 'BlueHour' / '04_Lake' / 'Pier.glb'


def make_landscape(scene):
    rng = Random(2109)
    rr = rng.uniform

    def group(label):
        col = bpy.data.collections.new(label)
        scene.collection.children.link(col)
        return col

    shore = group('Озеро • берег и осока')
    jetty = group('Озеро • причал')
    grove = group('Озеро • лапник')
    horizon = group('Озеро • дальний берег')

    def mat(name, rgb, rough=.82, haze=(0., 0., 0.)):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        p = m.node_tree.nodes.get('Principled BSDF')
        p.inputs['Base Color'].default_value = (*rgb, 1)
        p.inputs['Roughness'].default_value = rough
        p.inputs['Emission Color'].default_value = (*haze, 1)
        p.inputs['Emission Strength'].default_value = 1 if any(haze) else 0
        m.diffuse_color = (*rgb, 1)
        return m

    def obj(col, data, name, xyz=(0., 0., 0.), scale=(1., 1., 1.), rot=0.):
        o = bpy.data.objects.new(name, data)
        col.objects.link(o)
        o.location = xyz
        o.scale = scale
        o.rotation_euler.z = rot
        return o

    class Batch:
        def __init__(self):
            self.verts, self.faces, self.ids = [], [], []

        def surface(self, rows, idx, wrap=True):
            start = len(self.verts)
            n = len(rows[0])
            for row in rows:
                self.verts.extend(row)
            for i in range(len(rows)-1):
                for j in range(n if wrap else n-1):
                    a, b = start+i*n+j, start+i*n+(j+1) % n
                    self.faces.append((a, b, b+n, a+n))
                    self.ids.append(idx)

        def data(self, name, mats):
            mesh = bpy.data.meshes.new(name)
            mesh.from_pydata(self.verts, [], self.faces)
            for m in mats:
                mesh.materials.append(m)
            mesh.polygons.foreach_set('material_index', self.ids)
            mesh.polygons.foreach_set('use_smooth', [True]*len(self.faces))
            mesh.update()
            return mesh

    snow = mat('Сумерки • свежий снег', (.57, .70, .83))
    crust = mat('Сумерки • наст', (.32, .44, .58))
    granite = mat('Сумерки • валуны', (.095, .113, .145))
    grass = mat('Сумерки • охра', (.24, .12, .042))
    straw = mat('Сумерки • лён', (.51, .28, .096))
    ice = mat('Сумерки • лёд', (.064, .14, .223), .205, (.004, .011, .023))

    def level(x, y):
        # Keep the entire footprint of the character and the fire flat.
        d = min(1., max(0., -x-.84, x-1.42, -y-1.26, y-1.12)*1.44)
        h = .07+.038*sin(4*x-1.4*y)+.037*cos(3*y+2*x)+.016*sin(7*x+y)*sin(9*y)
        h += .23*exp(-((x-2.37)**2/.75+(y-1.47)**2/.68))
        h += .21*exp(-((x+1.6)**2/.83+(y-.8)**2/.63))
        edge = min(1., max(0., (y-1.97-.15*cos(3*x)-.32*x)/.48))
        return -.003+d*d*(3.-2.*d)*h-.41*edge*edge*(3.-2.*edge)

    ground = Batch()
    xx = [-4.+.075*j for j in range(160)]
    yy = [-4.+.075*j for j in range(122)]
    ground.surface([[(x, y, level(x, y)) for x in xx] for y in yy], 0, False)
    ground.surface([[(-40, -2, -.173), (40, -2, -.173)], [(-40, 45, -.173), (40, 45, -.173)]], 1, False)
    obj(shore, ground.data('Тропа', (snow, ice)), 'Тропа и лёд')

    # Rounded shore rocks, cornices and low winter seed heads.
    lumps = Batch()

    def mound(x, y, z, w, d, h, idx, n=14):
        phase = rr(0, tau)
        rows = []
        for j in range(7):
            a = (j/6-.5)*(pi-.01)
            rows.append([])
            for i in range(n):
                b = tau*i/n
                r = cos(a)*(1.+.086*sin(3*b+phase+a*.3)+.043*cos(b*5))
                rows[-1].append((x+w*r*cos(b), y+d*r*sin(b), z+h*sin(a)))
        lumps.surface(rows, idx)

    for x, y, w in [(-1.3, .06, .48), (-1.6, 1.15, .55), (1.84, .32, .48),
                     (2.12, 1.91, .61), (1.61, 1.06, .31), (-.99, -.79, .19)]:
        z = level(x,y)
        mound(x,y,z,w,.82*w,w*.61,1)
        mound(x,y,z+w*.33,w*.95,w*.84,w*.43,0)
    for i in range(23):
        x = -.51+rr(-.16,.16)+i*.224
        y = 2.023+.15*cos(3*x)+.32*x
        mound(x,y,level(x,y)-.05,rr(.22,.45),.34,rr(.086,.181),0)
    for i in range(48):
        x = rr(-13,24)
        mound(x,rr(10.3,13.2),-.23,rr(1.3,3.8),rr(1.,2.8),rr(.45,1.12),4)
    for x, y in [(-1.,.04),(-.92,1.34),(-1.06,-.6),(-1.15,-.72),(-1.29,.43),
                 (1.5,.4),(1.72,.44),(1.62,1.25),(1.15,1.8),(1.4,1.9),(1.52,2.1),
                 (-.58,1.57),(-.41,1.75),(.61,1.65),(1.28,-.77),(-.36,-1.84)]:
        for i in range(13):
            phase, height = rr(0,tau), rr(.071,.316)
            dx, dy = cos(phase), sin(phase)
            x0, y0 = x+rr(-.072,.072), y+rr(-.066,.066)
            z0 = level(x0,y0)-.022
            rows = []
            lean = rr(.18,.79)
            for a in (0., .35, .76, 1.):
                r = height*a**1.5*lean
                w = (.5+.5*sin(a*pi))*.005 if a < 1 else .0003
                rows.append([(x0+dx*r+u*dy*w, y0+dy*r-u*dx*w, z0+a*height) for u in (-1,1)])
            lumps.surface(rows, 2+i%2, False)
            if i%6 == 1:
                mound(x0+dx*r, y0+dy*r,z0+height,.009,.009,.026,3,6)
    obj(shore, lumps.data('Зимний берег', (snow,granite,grass,straw,crust)), 'Сугробы и осока')

    # Place the same pier as at the mission marker. Keep its original dimensions.
    old = set(scene.objects)
    bpy.ops.import_scene.gltf(filepath=str(PIER), disable_bone_shape=True, import_pack_images=True)
    imported = set(scene.objects)-old
    dock, = (o for o in imported if o.type == 'MESH' and not o.parent and o.data.materials)
    for o in imported:
        if o.type == 'MESH' and not o.data.materials:
            bpy.data.objects.remove(o, do_unlink=True)
            continue
        for c in list(o.users_collection):
            c.objects.unlink(o)
        jetty.objects.link(o)
        o.animation_data_clear()
    dock.name = 'Пристань'
    dock.location = (-1.028, 4.14, -.174)
    dock.rotation_mode = 'XYZ'
    dock.rotation_euler.z = radians(-84.8)
    for m in dock.data.materials:
        if m.name.startswith('M_Amber'):
            m.node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value = 5.
    for o in tuple(jetty.objects):
        if o.name.startswith('FX_Lamp'):
            source = bpy.data.lights.new('Керосин', 'POINT')
            source.energy = 3.6
            source.shadow_soft_size = .21
            source.color = (1., .4, .116)
            lamp = obj(jetty,source,'Свет на причале')
            lamp.parent = o
            lamp.location = (0,0,.026)


    # Foreground boughs are individual, flattened sprays. Snow follows the
    # downward arc of each bough and accumulates on the upper side.
    bark = mat('Сумерки • сосна', (.055, .029, .021))
    needles = mat('Сумерки • хвоя', (.011, .048, .047), .82, (.001, .004, .006))
    tips = mat('Сумерки • пихта', (.028, .092, .081), .8)
    tree = Batch()
    tree.surface([[(r*cos(j*tau/15),r*sin(j*tau/15),z) for j in range(15)]
                  for z,r in [(-.12,.18),(.25,.113),(1.2,.079),(3.45,.045),(4.85,.009)]], 0)

    def spray(x, y, z, angle, length, width, drop, idx, snowy):
        dx,dy = cos(angle),sin(angle)
        for cover in (False,True) if snowy else (False,):
            rings = []
            for t, mult in [(0,.02),(.22,.85),(.44,1.),(.71,.81),(.9,.53),(1.,.02)]:
                along = length*(.061+.882*t if cover else t)
                thick = width*mult*(.94 if cover else 1.)
                high = z-drop*(along/length)**1.43+.06*sin(t*pi)
                if cover:
                    high += width*(.36+.14*mult)
                rings.append([])
                for j in range(7):
                    phase = tau*j/7
                    b = thick*cos(phase)
                    v = thick*sin(phase)*(.37 if cover else .57)
                    rings[-1].append((x+dx*along-dy*b,y+dy*along+dx*b,high+v))
            tree.surface(rings,3 if cover else idx)

    for i in range(12):
        f = i/12
        z = .65+4.14*f
        count = 10-i//3
        for j in range(count):
            angle = tau*j/count+i*1.713+rr(-.12,.12)
            length = (.155+(1.-f)*1.31)*rr(.76,1.12)
            drop = rr(.18,.37)*length
            width = .188*length
            root = z+rr(-.11,.11)
            spray(0,0,root,angle,length,width,drop,1,rng.random()<.87)
            for k in (-1,1):
                for t in (.242,.5,.715):
                    x,y=length*t*cos(angle),length*t*sin(angle)
                    base=root-drop*t**1.43+.03
                    spray(x,y,base,angle+k*rr(.46,.79),length*(.681-.49*t),
                          width*.543,drop*rr(.37,.81),rng.choice((1,1,2)),rng.random()<.52)
    spruce = tree.data('Ель • заснеженные лапы', (bark,needles,tips,snow))
    for x,y,size in [(-2.42,.79,1.12),(-3.13,1.8,1.14),(3.04,.66,1.12),
                     (3.93,1.86,1.25),(3.93,3.55,1.11),(2.82,2.36,.71),
                     (4.38,2.3,.95),(5.07,2.12,1.33),(-2.86,4.,1.02)]:
        obj(grove,spruce,'Ель',(x,y,level(x,y)),(size,size,size*rr(.96,1.24)),rr(0,tau))

    # Haze integrated into the distant materials avoids a volume ray-march.
    for layer in range(3):
        mist = ((.018,.042,.076),(.034,.079,.153),(.063,.141,.256))[layer]
        far = mat('Сумерки • лес '+str(layer),(.014,.025,.042),.8,mist)
        back = Batch()
        n = 30
        for band in range(12):
            z = .45+.332*band
            width = 1.12*(1.-band/12)**.81
            rows = []
            ripples = [rr(.53,1.4) for j in range(n)]
            for a,r in [(0,.05),(.06,1.),(.25,.68),(.68,.16),(.92,.01)]:
                ring=[]
                for j in range(n):
                    t=tau*j/n+band*.56
                    u=r*width*ripples[j]
                    ring.append((u*cos(t),u*sin(t),z+a-(ripples[j]-.8)*.45*r))
                rows.append(ring)
            back.surface(rows,0)
        data = back.data('Ель • силуэт '+str(layer),(far,))
        for i in range(37):
            x = -9+i*(.94+.23*layer)+rr(-.38,.38)
            y = rr(11.45,14.06)+layer*4.5
            size = rr(.28,.65)
            h = rr(.26,.88)+.18*layer+.21*cos(x*.87)
            obj(horizon,data,'Дальний лес',(x,y,-.21),(size,size,h),rr(0,tau))

    sky=mat('Сумерки • зарево',(0.,0.,0.), .93, (.11,.23,.423))
    mesh=bpy.data.meshes.new('Лунный свет')
    mesh.from_pydata([(-60,29,-1),(60,29,-1),(60,29,39),(-60,29,39)],[],[(0,1,2,3)])
    mesh.materials.append(sky)
    background=obj(horizon,mesh,'Синяя дымка')
    background.visible_shadow=False
    background.visible_diffuse=False
    return shore, jetty, grove, horizon
