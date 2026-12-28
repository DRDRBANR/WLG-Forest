"""Build two L_Story surface materials. No changes to the shared Dusk assets.

The detail fields are generated only on first import. Units in these functions
are texels. The ground UV covers 384 x 320 m, the Story ice UV 84.8 x 59.28 m.
"""
import math
from pathlib import Path
import random
import struct


SIZE = 512
DEST = '/Game/WLG_Story/Surfaces'
SHARED = '/Game/WLG_Dusk/Imports'


def _byte(x):
    return max(0, min(255, round(255*x)))


def _disc(x, y, radius):
    """Periodic brush so the field and its derivatives cross every tile edge."""
    for j in range(math.ceil(y-radius), math.floor(y+radius)+1):
        for i in range(math.ceil(x-radius), math.floor(x+radius)+1):
            d2 = (i-x)**2 + (j-y)**2
            if d2 < radius*radius:
                yield (j % SIZE)*SIZE + i % SIZE, d2, j-y


def powder():
    """A 1.6 m repeat. Pack micro-height, loose snow and ice facets in RGB."""
    rng = random.Random(26122819)
    rand = rng.uniform
    h = [rand(-.16, .16) for _ in range(SIZE*SIZE)]
    # Aggregates from ~1 to 12 cm. Larger clumps have a shallow, wind-softened
    # profile. Small straight-sided facets interrupt the powder only locally.
    for count, low, high, gain in ((740, 8, 21, 1.03), (4800, 3, 8, .62), (13500, 1, 3, .26)):
        for _ in range(count):
            x, y = rand(0, SIZE), rand(0, SIZE)
            radius, amp = rand(low, high), rand(-.36, 1.) * gain
            for idx, d2, _ in _disc(x, y, radius):
                h[idx] += amp * (1.-d2/(radius*radius))**2

    facets = {}
    for _ in range(175):
        x, y = rand(0, SIZE), rand(0, SIZE)
        radius, slope, angle = rand(1.4, 2.85), rand(.08, .53), rand(0, math.tau)
        nx, ny = slope*math.cos(angle), slope*math.sin(angle)
        for idx, d2, _ in _disc(x, y, radius):
            facets[idx] = (min(1., (radius-math.sqrt(d2))*1.6), nx, ny)

    normal, packed = bytearray(), bytearray()
    for i, z in enumerate(h):
        col = i % SIZE
        dx = .60*(h[i-1 if col else i+SIZE-1] - h[i+1 if col<SIZE-1 else i-SIZE+1])
        dy = .60*(h[i-SIZE] - h[(i+SIZE) % len(h)])
        facet, nx, ny = facets.get(i, (0., 0., 0.))
        dx += facet*(nx-dx)
        dy += facet*(ny-dy)
        inv = .5 / math.sqrt(1.+dx*dx+dy*dy)
        # Unreal +Y normal, top-left TGA in BGRA order.
        normal.extend((_byte(.5+inv), _byte(.5+dy*inv), _byte(.5+dx*inv), 255))
        packed.extend((_byte(facet), _byte(.57+.25*z), _byte(.40+.42*z), 255))
    return normal, packed


def inclusions():
    """An air lens catches light on a rim. A few finer hairs follow a stress line."""
    rng = random.Random(26122820)
    rand = rng.uniform
    packed = bytearray((0, 0, 0, 255)) * (SIZE*SIZE)
    for _ in range(22):
        cx, cy = rand(0, SIZE), rand(0, SIZE)
        size = rand(.5, 1.4)
        for _ in range(rng.randint(6, 24)):
            x, y = rng.gauss(cx, size*11), rng.gauss(cy, size*7)
            radius, value = size * (.55 + 3.35*rng.random()**3), rand(.45, 1.)
            for i, d2, dy in _disc(x, y, radius+.6):
                d = math.sqrt(d2)
                edge = math.exp(-((d-.7*radius)/.68)**2)
                mask = min(1., radius+.6-d)
                signal = value*mask*(.46+.47*edge-.14*dy/radius)
                packed[4*i+2] = max(packed[4*i+2], _byte(signal))
    for _ in range(9):
        x, y = rand(0, SIZE), rand(0, SIZE)
        direction, length = rand(0, math.tau), rng.randint(55, 202)
        a = direction
        for j in range(length):
            a += rand(-.19, .19) + .1*(direction-a)
            x += .70*math.cos(a)
            y += .70*math.sin(a)
            strength = math.sin(math.pi*j/length)**.7
            for i, d2, _ in _disc(x, y, 1.42):
                v = strength*math.exp(-d2/.66)
                packed[4*i+1] = max(packed[4*i+1], _byte(v))
    return packed


def _tga(path, pixels):
    if len(pixels) != SIZE*SIZE*4:
        raise ValueError('Invalid surface field size')
    header = struct.pack('<BBBHHBHHHHBB', 0, 0, 2, 0, 0, 0, 0, 0, SIZE, SIZE, 32, 40)
    path.write_bytes(header+pixels)
    return path


class _Graph:
    """Small checked wrapper around MaterialEditingLibrary. Channels are (node, pin)."""
    def __init__(self, ue, material):
        self.ue, self.mat, self.mel = ue, material, ue.MaterialEditingLibrary

    @staticmethod
    def _pin(source):
        return source if isinstance(source, tuple) else (source, '')

    def node(self, kind, x, y, inputs=None, **props):
        cls = getattr(self.ue, 'MaterialExpression'+kind)
        expr = self.mel.create_material_expression(self.mat, cls, x, y)
        for key, value in props.items():
            expr.set_editor_property(key, value)
        for slot, source in (inputs or {}).items():
            if not self.mel.connect_material_expressions(*self._pin(source), expr, slot):
                raise RuntimeError(f'Cannot wire {kind} input {slot}')
        return expr

    def sample(self, tex, x, y, uv=None, sampler='COLOR'):
        pins = {'UVs': uv} if uv is not None else {}
        return self.node('TextureSample', x, y, pins, texture=tex,
                         sampler_type=getattr(self.ue.MaterialSamplerType, 'SAMPLERTYPE_'+sampler))

    def slope(self, base, micro, x, y, gain):
        xy = self.node('Constant3Vector', x, y+180, constant=self.ue.LinearColor(gain, gain, 0., 1.))
        offset = self.node('Multiply', x+210, y, {'A': micro, 'B': xy})
        combined = self.node('Add', x+400, y, {'A': base, 'B': offset})
        return self.node('Normalize', x+590, y, {'': combined})

    def output(self, color, normal, roughness, specular):
        for prop, source in (('BASE_COLOR', color), ('NORMAL', normal),
                             ('ROUGHNESS', roughness), ('SPECULAR', specular)):
            port = getattr(self.ue.MaterialProperty, 'MP_'+prop)
            if not self.mel.connect_material_property(*self._pin(source), port):
                raise RuntimeError('Cannot wire surface '+prop)
        if '-nullrhi' not in self.ue.SystemLibrary.get_command_line().lower():
            self.mel.recompile_material(self.mat)
        if not self.ue.EditorAssetLibrary.save_loaded_asset(self.mat, False):
            raise RuntimeError('Cannot save '+self.mat.get_name())
        return self.mat


def _snow(g, t):
    # The placement map alone carries the trail. Keep the two finer fields
    # continuous across both packed snow and erased sections of the route.
    n = g.node
    base = g.sample(t['snow'], -790, -570)
    uv = n('TextureCoordinate', -2110, -235, u_tiling=240., v_tiling=200.)
    grain = g.sample(t['powder'], -1830, -265, uv, 'MASKS')
    tone = n('LinearInterpolate', -815, -250, {'Alpha': (grain, 'R')}, const_a=.92, const_b=1.075)
    color = n('Multiply', -440, -395, {'A': base, 'B': tone})

    # Only the moon has nonzero specular scale in this map. Use the actual lit
    # BRDF so tree shadows suppress glints and a moving eye sees different facets.
    # Filtered mip masks and a 2.5–6 m fade keep distant pixels matte under TSR.
    depth = n('PixelDepth', -1900, 145)
    falloff = n('Multiply', -1690, 145, {'A': depth}, const_b=-1./350.)
    ramp = n('Add', -1470, 145, {'A': falloff}, const_b=600./350.)
    near = n('Saturate', -1260, 145, {'': ramp})
    facets = n('Multiply', -1020, 120, {'A': (grain, 'B'), 'B': near})
    dry = n('LinearInterpolate', -770, -35, {'Alpha': (grain, 'G')}, const_a=.77, const_b=.94)
    rough = n('LinearInterpolate', -435, 0, {'A': dry, 'Alpha': facets}, const_b=.20)
    spec = n('LinearInterpolate', -435, 195, {'Alpha': facets}, const_a=.30, const_b=.55)

    uv_drift = n('TextureCoordinate', -1870, 390, u_tiling=44., v_tiling=37.)
    drift = g.sample(t['drift'], -1550, 390, uv_drift, 'NORMAL')
    grains = g.sample(t['grain_n'], -1550, 740, uv, 'NORMAL')
    normal = g.slope(drift, grains, -1170, 610, 1.)
    return g.output(color, normal, rough, spec)


def _ice(g, t):
    n = g.node
    # Keep the existing unique fracture lines and shoreline registered to the
    # mesh. The fine bubbles lie a few cm deeper. Bound the approximate refracted
    # ray by using view XY directly, with no division by a grazing view angle.
    base = g.sample(t['ice'], -640, -940)
    rough_map = g.sample(t['ice_r'], -2280, 10, sampler='MASKS')
    roughness = (rough_map, 'R')
    dark = n('Multiply', -1940, 30, {'A': roughness}, const_b=-3.6)
    clear = n('Add', -1730, 30, {'A': dark}, const_b=2.04)
    glass = n('Saturate', -1540, 30, {'': clear})
    view = n('CameraVectorWS', -2300, -510)
    xy = n('ComponentMask', -2090, -510, {'': view}, r=True, g=True, b=False, a=False)
    shift = n('Multiply', -1870, -510, {'A': xy}, const_b=-.018)
    uv = n('TextureCoordinate', -1870, -790, u_tiling=22., v_tiling=15.4)
    through = n('Add', -1610, -695, {'A': uv, 'B': shift})
    deep = g.sample(t['air'], -1390, -730, through, 'MASKS')
    hairlines = n('Multiply', -1060, -455, {'A': (deep, 'G')}, const_b=.31)
    detail = n('Add', -875, -565, {'A': hairlines, 'B': (deep, 'R')})
    visible = n('Multiply', -670, -420, {'A': detail, 'B': glass})
    mask = n('Multiply', -445, -420, {'A': visible}, const_b=.51)
    air = n('Constant3Vector', -450, -645, constant=g.ue.LinearColor(.55, .77, .87, 1.))
    color = n('LinearInterpolate', -230, -550, {'A': base, 'B': air, 'Alpha': mask})

    # Reduce roughness inside the dark pools only. The snow rim retains its
    # original high roughness and receives the same grains as the bank.
    polish = n('Multiply', -960, -135, {'A': glass}, const_b=-.055)
    rough = n('Add', -380, -145, {'A': roughness, 'B': polish})
    spec = n('LinearInterpolate', -380, 50, {'Alpha': glass}, const_a=.25, const_b=.35)
    uv_rime = n('TextureCoordinate', -1910, 550, u_tiling=53., v_tiling=37.05)
    grains = g.sample(t['grain_n'], -1610, 550, uv_rime, 'NORMAL')
    amp = n('LinearInterpolate', -1230, 355, {'Alpha': glass}, const_a=.88, const_b=.09)
    rime = n('Multiply', -1000, 460, {'A': grains, 'B': amp})
    relief = g.sample(t['ice_n'], -1010, 80, sampler='NORMAL')
    normal = g.slope(relief, rime, -870, 415, 1.)
    return g.output(color, normal, rough, spec)


def build(snow_path=None, dest=DEST):
    """Return Ground/Lake overrides without changing any actor or shared asset."""
    import unreal as ue
    lib = ue.EditorAssetLibrary
    tools = ue.AssetToolsHelpers.get_asset_tools()
    if snow_path is not None:
        snow_path = Path(snow_path).resolve(strict=True)
    folder = dest.rstrip('/')
    if lib.does_directory_exist(folder) and lib.list_assets(folder, True, False):
        raise RuntimeError('Build Story materials in a clean staging copy. Already occupied: '+folder)
    saved = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_saved_dir())) / 'WLG_Surfaces'
    saved.mkdir(parents=True, exist_ok=True)
    if not lib.does_directory_exist(folder):
        lib.make_directory(folder)

    def load(path, cls):
        value = lib.load_asset(path)
        if not isinstance(value, cls):
            raise RuntimeError('Missing Story surface asset '+path)
        return value

    def texture(path, kind):
        target = folder+'/'+path.stem
        task = ue.AssetImportTask()
        for key, value in dict(filename=str(path), destination_path=folder, automated=True,
                               replace_existing=False, save=False).items():
            task.set_editor_property(key, value)
        tools.import_asset_tasks([task])
        tex = load(target, ue.Texture2D)
        tex.set_editor_property('compression_settings', getattr(ue.TextureCompressionSettings, 'TC_'+kind))
        tex.set_editor_property('srgb', kind == 'DEFAULT')
        tex.set_editor_property('address_x', ue.TextureAddress.TA_WRAP)
        tex.set_editor_property('address_y', ue.TextureAddress.TA_WRAP)
        tex.set_editor_property('mip_gen_settings', ue.TextureMipGenSettings.TMGS_SIMPLE_AVERAGE)
        if not lib.save_loaded_asset(tex, False):
            raise RuntimeError('Cannot save '+target)
        return tex

    recipes = {'Ground': ('M_ForestPowder', _snow), 'Lake': ('M_DeepIce', _ice)}
    built = {}

    shared = dict(drift='T_Sastrugi_N', ice='IceColor', ice_r='IceRoughness', ice_n='IceDetail_N')
    if snow_path is None:
        shared['snow'] = 'Snow_Story'
    t = {key: load(f'{SHARED}/{name}/{name}', ue.Texture2D) for key, name in shared.items()}
    if snow_path is not None:
        t['snow'] = texture(snow_path, 'DEFAULT')
    normal, packed = powder()
    t['grain_n'] = texture(_tga(saved/'T_Powder_N.tga', normal), 'NORMALMAP')
    t['powder'] = texture(_tga(saved/'T_Powder.tga', packed), 'MASKS')
    t['air'] = texture(_tga(saved/'T_EntrainedAir.tga', inclusions()), 'MASKS')
    for key, (name, assemble) in recipes.items():
        mat = tools.create_asset(name, folder, ue.Material, ue.MaterialFactoryNew())
        if not mat:
            raise RuntimeError('Cannot create '+folder+'/'+name)
        built[key] = assemble(_Graph(ue, mat), t)
    return built
