"""WLG near-field spruce modules. Metres, Z up.

Generate or replace the three procedural GLBs from the project root:
    python3 -B Tools/needle_boughs.py

Open the existing GLBs as an editable scene in Blender 4.5:
    Scripting > Text > Open > Tools/needle_boughs.py > Run Script.
    This creates a separate scene and does not write to disk. Use its vertex
    groups for material selection. Boughs point along +X, their origins lie on
    the older stem, and the sapling pivots at snow level. Offsets in the
    gallery are for presentation. Reset the chosen object's location to zero
    before exporting it for placement. Keep the original module names in UE.

Alternatively, generate Blender/BorealBranches.blend beside Blender/BuildBlend.py:
    /Applications/Blender.app/Contents/MacOS/Blender --background --factory-startup --python-exit-code 1 --python Tools/needle_boughs.py -- --blend
    Existing Blender documents are never overwritten.
"""
import json
import math
from pathlib import Path
import random
import struct
import sys
import tempfile

try:
    import bpy
except ImportError:
    bpy = None


def script_dir():
    if bpy is not None:
        text = getattr(getattr(bpy.context, "space_data", None), "text", None)
        if getattr(text, "filepath", ""):
            file = Path(bpy.path.abspath(text.filepath)).resolve()
            if file.name == "needle_boughs.py":
                return file.parent
    return Path(__file__).resolve().parent


HERE = script_dir()
OUT = HERE.parent / 'Data'
if bpy is None:
    if str(HERE) not in sys.path:
        sys.path.insert(0, str(HERE))
    from generate import SEED, Mesh, sub, unit, cross
    from winter_conifers import lerp, radial, write_mesh, check_uv, PALETTE
    from check import read

NAMES = ('BoughA', 'BoughB', 'YoungFir')
FOLDER = OUT / 'Boreal'
NEEDLE_COLORS = {
    'FirStem': '79503A', 'FirShade': '193C34', 'FirNeedle': '335C4C',
    'FirTips': '547966', 'TwSnow': 'D1DFEA', 'FirCone': '986243',
}
UP = (0., 0., 1.)
ORIGIN = (0., 0., 0.)
sin, cos, pi = math.sin, math.cos, math.pi


def move(p, direction, distance):
    return tuple(x + distance*v for x, v in zip(p, direction))


def frame(tangent):
    side = unit(cross(UP if abs(tangent[2]) < .94 else (0., 1., 0.), tangent))
    return side, cross(tangent, side)


def polar(p, u, v, angle, a, b):
    return move(move(p, u, a*cos(angle)), v, b*sin(angle))


class Spruce:
    """Lateral shoots are curved, carrying needles and snow on the same axis."""
    def __init__(self, key):
        self.rng = random.Random(SEED + 723 + NAMES.index(key))
        self.r = self.rng.uniform
        self.g = Mesh()
        self.needles = 0

    def axis(self, start, azimuth, span, rise, bow, twist):
        # Sag under load, then a short upturn into this year's growth.
        def point(t):
            return radial(start, azimuth+twist*t, span*t, rise*t - bow*sin(pi*t))
        return point

    def rings(self, name, circles):
        previous = None
        for ring in circles:
            for i, p in enumerate(ring):
                if previous:
                    self.g.quad(name, previous[i-1], previous[i], p, ring[i-1])
            previous = ring

    def stem(self, line, radius, tip_radius, steps=4, n=5):
        circles = []
        for j in range(steps+1):
            t = j/steps
            basis = frame(unit(sub(line(t+.001), line(t-.001))))
            size = radius*(1-t) + tip_radius*t
            circles.append([polar(line(t), *basis, i*math.tau/n, size, size)
                            for i in range(n)])
        self.rings('FirStem', circles)

    def pillow(self, line, start, stop, width, thickness, lift, steps, n):
        # Uneven banks of powder with a rounded crown and a flatter underside.
        r = self.r
        circles = []
        phase = r(0, math.tau)
        for j in range(1, steps):
            t = (1 - cos(j*pi/steps))/2
            s = start + t*(stop-start)
            a = line(s)
            side, up = frame(unit(sub(line(s+.001), line(s-.001))))
            profile = (sin(t*pi)**.48)*(1.12-.25*t)
            drift = .11*width*sin(5*t+phase)
            a = move(move(a, side, drift*profile), UP, lift*profile)
            ring = []
            for i in range(n):
                theta = math.tau*i/n
                k = profile*r(.91, 1.09)
                ring.append(polar(a, side, up, theta, k*width,
                                  k*thickness*(.57 if sin(theta)<0 else 1.)))
            circles.append(ring)
        self.rings('TwSnow', circles)
        for i in range(n):
            self.g.tri('TwSnow', line(start), circles[0][i], circles[0][i-1])
            self.g.tri('TwSnow', line(stop), circles[-1][i-1], circles[-1][i])

    def spray(self, line, amount, length, radius, start=.15):
        r = self.r
        phase = r(0, math.tau)
        for i in range(amount):
            t = start+(1-start)*(i+r(.05,.95))/amount
            a = line(t)
            forward = unit(sub(line(t+.002), line(t-.002)))
            side, up = frame(forward)
            angle = phase+2.399963*i+r(-.20,.20)
            # Flatten the radial spiral slightly, as on a shaded lateral spray.
            outward = unit(polar(ORIGIN, side, up, angle, 1., .7))
            direction = unit(move(outward, forward, r(.24,.91)+.72*t**4))
            root = move(a, outward, radius*(.94-.65*t)*.72)
            size = length*r(.71,1.19)*(1-.26*t**6)
            tip = move(root, direction, size)
            blade = unit(cross(direction, forward))
            ridge = cross(direction, blade)
            w = max(.0018, size*r(.048,.083))
            # A three-sided needle has a silhouette from any viewing angle.
            # Its open base sits in the twig. No alpha cards or two-sided shading.
            left = move(root, blade, -w)
            right = move(root, blade, w)
            back = move(root, ridge, .93*w)
            green = 'FirShade' if (sin(angle)<-.35 or t<.24) else 'FirNeedle'
            if t>.78 or (sin(angle)>.23 and r(0.,1.)<.23):
                green = 'FirTips'
            self.g.tri(green, left, right, tip)
            self.g.tri(green, right, back, tip)
            self.g.tri(green, back, left, tip)
            self.needles += 1

    def cone(self, base, angle, scale):
        # A downward seed cone with overlapping alternating whorls of scales.
        end = radial(base, angle, .024*scale, -.123*scale)
        self.g.rod('FirStem', base, end, .009*scale, .007*scale, 6)
        for j in range(8):
            t = (j+.5)/8
            radius = .019*scale*(sin(pi*t)**.54)
            c = lerp(base, end, .89*t)
            for i in range(7):
                theta = math.tau*i/7+j*2.399963
                top = radial(c, theta, .003*scale, .008*scale)
                left = radial(c, theta-.55, radius, -.008*scale)
                right = radial(c, theta+.55, radius, -.008*scale)
                tip = radial(c, theta, radius*1.13, -.023*scale)
                self.g.quad('FirCone', top, left, tip, right)

    def bough(self, heavy):
        r = self.r
        span = 2.01 if heavy else 1.83
        trunk = self.axis(ORIGIN, 0, span, -.43 if heavy else -.27,
                          .146 if heavy else .108, .06 if heavy else -.09)
        self.stem(trunk, .036, .003, 15, 8)
        self.spray(trunk, 64, .059, .007, .76)
        for sign in (-1, 1):
            for j in range(11):
                t = .089 + .083*j + r(-.019,.019)
                a = trunk(t)
                angle = sign*r(.83,1.44)*(1.05-.36*t)
                span2 = (.22+.59*(1-t)**.74)*r(.8,1.11)
                dy = span2*r(-.42,-.09)
                second = self.axis(a, angle, span2, dy, span2*.12, sign*r(-.21,.17))
                self.stem(second, .012*(1-.37*t), .0026, 5, 5)
                self.spray(second, 46, .051, .006, .46)
                snow = r(0, 1) < (.87 if heavy else .46)
                if snow:
                    w = max(.058, span2*r(.14,.20))
                    self.pillow(second,.018,r(.65,.94),w,w*.79,w*.38,8,8)
                for k in range(7):
                    f = .18+.111*k+r(-.025,.025)
                    d = (1 if k%2 else -1)
                    az = angle + sign*d*r(.47,1.1)
                    length = max(.108, span2*r(.37,.6)*(1-.64*f))
                    height = length*r(-.96,.14)
                    third = self.axis(second(f), az, length, height,
                                      length*r(.095,.22), r(-.24,.24))
                    self.stem(third, .0057,.0019, 3, 3)
                    self.spray(third, int(22+length*39), .055, .0045)
                    if snow and height>-.14 and r(0,1)<.45:
                        self.pillow(third, .03,.8,.049,.043,.018,5,6)
                if j in ((3,8) if sign>0 else (5,)) and not heavy:
                    self.cone(second(.67), angle, r(.85,1.18))
        self.pillow(trunk,.07 if heavy else .18,.73 if heavy else .55,
                    .154 if heavy else .10,.106,.066,14,9)
        for s in (-1, 0, 1):
            end = self.axis(trunk(.9), .46*s, .22, r(-.066,.045), .028, .06*s)
            self.stem(end, .006,.002, 3,4)
            self.spray(end, 52,.056,.005)
        return self.g

    def sapling(self):
        r = self.r
        height = 2.09
        def stem(t):
            return (.039*sin(5*t)*t, -.053*t*t, t*height)
        self.stem(stem, .047,.004,12,8)
        self.g.rod('FirStem',(0,0,-.116),ORIGIN,.054,.047,8,False)
        self.spray(stem,84,.058,.006,.875)
        for j in range(8):
            frac = .113+j*.11
            n = 6 - j//3
            for i in range(n):
                t = frac + r(-.027, .027)
                direction = math.tau*i/n + j*2.4 + r(-.23,.23)
                span = (.75*(1.-t)**.86+.044)*r(.81,1.19)
                rise = (t-.34)*.29+r(-.072,.053)
                primary = self.axis(stem(t),direction,span,rise,span*.16,r(-.14,.11))
                self.stem(primary,.014-.007*t,.0025,4,5)
                self.spray(primary, 38, .057,.006,.51)
                snow = r(0,1)<.74
                if snow:
                    width = .043+.081*span
                    self.pillow(primary,.03,.87,width,width*.92,width*.44,7,7)
                for k in range(6 if j<6 else 3):
                    a = .16+k*.124+r(-.041,.041)
                    sign = (1 if k%2 else -1)
                    angle = direction+sign*r(.56,1.08)
                    length = span*(1-.74*a)*r(.43,.69)
                    dz = r(-.74,.19)*length + rise*.33
                    shoot = self.axis(primary(a),angle,length,dz,length*.143,sign*.08)
                    self.stem(shoot,.005,.0019,3,3)
                    self.spray(shoot,int(20+length*40),.056,.0046)
                    if snow and length>.144 and r(0,1)<.52:
                        self.pillow(shoot,.06,.82,.057,.046,.024,5,6)
        return self.g


def create(key):
    tree = Spruce(key)
    mesh = tree.sapling() if key == 'YoungFir' else tree.bough(key == 'BoughA')
    return tree, mesh


def export():
    FOLDER.mkdir(parents=True, exist_ok=True)
    for name in NAMES:
        tree, mesh = create(name)
        path = FOLDER/(name+'.glb')
        previous = PALETTE.copy()
        try:
            PALETTE.update(NEEDLE_COLORS)
            write_mesh(name,mesh,path)
        finally:
            PALETTE.clear()
            PALETTE.update(previous)
        doc,models = read(path)
        check_uv(doc,path)
        assert len(doc['nodes'])==1 and set(models)=={name}
        count = sum(len(tris) for tris in mesh.f.values())
        bounds = [tuple(round(fn(v),3) for v in zip(*(p for faces in mesh.f.values()
                  for tri in faces for p in tri))) for fn in (min,max)]
        print(name, tree.needles,'needles,',count,'triangles,',bounds,flush=True)


def native_mesh(key):
    """Read our own single-node glTF, linking vertices but retaining loop data."""
    blob = (FOLDER/(key+'.glb')).read_bytes()
    sig, version, length, size, tag = struct.unpack_from('<4sIII4s', blob)
    if (sig, version, length, tag) != (b'glTF', 2, len(blob), b'JSON'):
        raise ValueError(f'Invalid asset {key}. Check Git LFS.')
    doc = json.loads(blob[20:20+size])
    if len(doc['meshes']) != 1 or len(doc['nodes']) != 1 or doc['nodes'][0]['mesh'] != 0:
        raise ValueError(f'Expected one mesh in {key}.')
    data = memoryview(blob)[28+size:]

    def values(index, fmt):
        acc = doc['accessors'][index]
        view = doc['bufferViews'][acc['bufferView']]
        off = view.get('byteOffset', 0) + acc.get('byteOffset', 0)
        return list(struct.iter_unpack(fmt, data[off:off+acc['count']*struct.calcsize(fmt)]))

    verts, indices, faces, slots = [], {}, [], []
    groups, shades, uv, normals = {}, {}, [], []
    for slot, section in enumerate(doc['meshes'][0]['primitives']):
        material = doc['materials'][section['material']]
        shade = material['name']
        shades[shade] = material['pbrMetallicRoughness']
        group = groups[shade] = set()
        attr = section['attributes']
        points = values(attr['POSITION'], '<3f')
        vectors = values(attr['NORMAL'], '<3f')
        coords = values(attr['TEXCOORD_0'], '<2f')
        links = values(section['indices'], '<I')
        for (i,) in links:
            x, y, z = points[i]
            p = (x, -z, y)
            if p not in indices:
                indices[p] = len(verts)
                verts.append(p)
            group.add(indices[p])
            if len(normals) % 3 == 0:
                faces.append([])
                slots.append(slot)
            faces[-1].append(indices[p])
            nx, ny, nz = vectors[i]
            normals.append((nx, -nz, ny))
            u, v = coords[i]
            uv.append((u, 1.-v))
    return verts, faces, slots, shades, groups, uv, normals


def blend():
    """Add an independent, editable gallery, leaving the user's scene intact."""
    from mathutils import Vector
    dst = OUT.parent / 'Blender' / 'BorealBranches.blend'
    if bpy.app.background:
        if '--' not in sys.argv or '--blend' not in sys.argv[sys.argv.index('--')+1:]:
            raise RuntimeError('Include -- --blend after the script name.')
        if dst.exists():
            raise FileExistsError('Keep or rename the existing gallery first.')
    elif bpy.context.mode != 'OBJECT':
        raise RuntimeError('Switch to Object Mode first.')
    # Validate all binary data before creating any Blender data blocks.
    modules = {name: native_mesh(name) for name in NAMES}
    scene = bpy.data.scenes.new('WLG • Boreal collection')
    scene.unit_settings.system = 'METRIC'
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 32
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1200
    scene.render.resolution_percentage = 100
    scene.display.shading.color_type = 'MATERIAL'
    studio = bpy.data.collections.new('Lighting and camera')
    scene.collection.children.link(studio)
    materials = {}
    locations = {'YoungFir': (-1.28, 0, 0), 'BoughA': (-.145, .10, 1.845),
                 'BoughB': (-.145, -.10, .875)}
    for name in NAMES:
        verts, faces, slots, shades, groups, uv, normals = modules[name]
        mesh = bpy.data.meshes.new(name)
        for shade, pbr in shades.items():
            if shade not in materials:
                mat = bpy.data.materials.new(shade)
                mat.use_nodes = True
                mat.diffuse_color = pbr['baseColorFactor']
                bsdf = next(node for node in mat.node_tree.nodes
                            if node.type == 'BSDF_PRINCIPLED')
                bsdf.inputs['Base Color'].default_value = mat.diffuse_color
                bsdf.inputs['Roughness'].default_value = pbr['roughnessFactor']
                materials[shade] = mat
            mesh.materials.append(materials[shade])
        mesh.from_pydata(verts, [], faces)
        for face, slot in zip(mesh.polygons,slots):
            face.material_index = slot
            face.use_smooth = True
        if mesh.validate(): raise ValueError(f'Bad mesh: {name}')
        mesh.update()
        coords = mesh.uv_layers.new(name='SpruceUV')
        coords.data.foreach_set("uv", [val for pair in uv for val in pair])
        mesh.normals_split_custom_set(normals)
        obj = bpy.data.objects.new(name, mesh)
        for key, group in groups.items():
            obj.vertex_groups.new(name=key).add(sorted(group), 1., 'REPLACE')
        obj.location = locations[name]
        obj['source'] = 'Data/Boreal/' + name + '.glb'
        scene.collection.objects.link(obj)
    world = scene.world = bpy.data.worlds.new('WLG • Twilight')
    world.use_nodes = True
    bg = next(node for node in world.node_tree.nodes if node.type=='BACKGROUND')
    bg.inputs['Color'].default_value = (.085,.125,.19,1)
    bg.inputs['Strength'].default_value = .55

    def aim(obj, where):
        obj.rotation_euler = (Vector(where)-obj.location).to_track_quat('-Z','Y').to_euler()
    target = (.15,0,1.02)
    for name, pos, watt, color in (
            ('Skylight',(-2.,-3.,5.),420,(.85,.94,1.)),
            ('Snow bounce',(4.,-3.,2.),190,(1.,.86,.68)),
            ('Rim',(1.5,2.,4.),500,(.65,.83,1.))):
        light = bpy.data.lights.new(name, 'AREA')
        light.energy = watt
        light.color = color
        light.shape = 'DISK'
        light.size = 3.6
        obj = bpy.data.objects.new(name,light)
        studio.objects.link(obj)
        obj.location = pos
        aim(obj,target)
    camera = bpy.data.objects.new('Branch gallery', bpy.data.cameras.new('Gallery'))
    studio.objects.link(camera)
    camera.data.type = 'ORTHO'
    camera.data.ortho_scale = 4.75
    camera.location = (2.43,-8.,3.55)
    aim(camera,target)
    scene.camera = camera
    scene.view_layers[0].update()
    if bpy.app.background:
        with tempfile.TemporaryDirectory(dir=dst.parent) as tmp:
            staged = Path(tmp) / dst.name
            bpy.data.libraries.write(str(staged), {scene}, fake_user=True, compress=True)
            with dst.open('xb') as f:
                f.write(staged.read_bytes())
        print('WLG saved', dst)
    else:
        bpy.context.window.scene = scene
        print('WLG gallery ready. The original scene is unchanged.')


if __name__ == '__main__':
    if bpy is None:
        export()
    else:
        blend()
