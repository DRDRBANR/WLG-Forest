"""Generate two boot impressions in one atlas. Standalone math requires only Python 3."""
import math
from pathlib import Path
import random
import struct

DEST = "/Game/WLG_Story/Tracks"
RES = 256  # 36 x 18 cm per half, ~1.4 mm per texel.


def smooth(x):
    t = min(1., max(0., x))
    return t * t * (3 - 2*t)


def outline(x):
    # Right boot, heel to toe, x in centimetres. Narrower on the medial arch.
    arch = math.exp(-((x + 3.2) / 3.25)**2)
    width = 4.65 + 1.15*smooth((x + 6.)/11.) - 1.03*arch
    centre = .72*arch - .64*smooth((x - 3.) / 11.)
    return centre, width


def shape(x, y):
    c, r = outline(x)
    cross = y - c
    d = math.hypot(cross, max(0., x-9.2, -10.3-x)) - r
    return d, abs(cross), r


def relief(x, y, random_value):
    d, w, width = shape(x, y)
    # A softly compressed sole, a gap ahead of the heel and broad zigzag lugs.
    jitter = .09*math.sin(5.1*x + 1.8*y) + .11*math.cos(3.2*y - 1.9*x) + random_value*.15
    d += jitter
    inside = smooth((.5-d)/1.35)
    heel_cut = smooth((abs(x+5.25)-.2)/1.25)
    spacing = 2.85 if x > -5.25 else 2.55
    chevron = (x + (1.0 if x > -5.25 else -1.) * .57*w) % spacing
    pad = smooth((min(chevron, spacing-chevron)-.30)/.26)
    pad *= .5 + .5*smooth(abs(chevron - .5*spacing)/.17)
    pad *= smooth((w-.12)/.27)*smooth((width-w-1.42)/.26)
    edge = smooth((w-width+1.29)/.22) * smooth((abs(x % 2.35 - 1.175)-.13)/.24)
    tread = max(pad, edge) * smooth((-d-.22)/.36)
    compact = inside * (.44 + .56*heel_cut)
    lip = math.exp(-((d-.41)/.54)**2) * (.86 + .21*math.sin(3*x-y) + random_value*.20)
    depth = -(1.0 + .42*tread)*compact + .41*lip + .032*random_value
    coverage = min(.94, inside*.89 + lip*.83)
    value = .60 - compact*(.25 + .16*tread) + .34*lip + .043*random_value
    return depth, coverage, value


def atlas():
    rng = random.Random(261227)
    pitch = 36./RES
    heights, coverage, color = [], [], []
    for row in range(RES):
        right = row >= RES//2
        y = ((row % (RES//2)+.5)*pitch - 9.) * (1 if right else -1)
        for col in range(RES):
            h, a, v = relief((col+.5)*pitch-18., y, rng.uniform(-1,1))
            heights.append(h)
            coverage.append(a)
            color.append(v)
    # Small upheaved clumps and loose grains. Baked once; no objects or particles.
    for side in (-1, 1):
        for _ in range(111):
            x = rng.uniform(-15.65, 15.65)
            c, r = outline(x)
            arc = math.sqrt(max(0., r*r - max(0., x-9.2, -10.3-x)**2))
            y = c + rng.choice((-1,1)) * (arc + rng.uniform(.26, 2.0))
            radius = rng.uniform(.09,.43)
            i = (18.+x)/pitch - .5
            j = (9.+y*side)/pitch - .5 + (RES//2 if side == 1 else 0)
            for py in range(round(j)-3,round(j)+4):
                if not 3 <= py % (RES//2) < RES//2-3 or not 0 <= py < RES:
                    continue
                for px in range(round(i)-3,round(i)+4):
                    if not 3 <= px < RES-3:
                        continue
                    v = smooth(1.-math.hypot(px-i,py-j)*pitch/radius)
                    k = px + RES*py
                    heights[k] += v*radius*.71
                    coverage[k] = min(.96, coverage[k] + .69*v)
                    color[k] += v*.23
    base, normal = bytearray(), bytearray()
    for i, v in enumerate(color):
        x, y = i%RES, i//RES
        dx = dy = 0.
        if 1 <= x < RES-1 and 1 <= y % (RES//2) < RES//2-1:
            dx = .63*(heights[i-1]-heights[i+1])/(2*pitch)
            dy = .63*(heights[i-RES]-heights[i+RES])/(2*pitch)
        inv = .5/math.sqrt(dx*dx+dy*dy+1.)
        # Top-left TGA in BGRA order. Unreal expects +Y along increasing V.
        normal.extend((round((.5+inv)*255),round((.5+dy*inv)*255),round((.5+dx*inv)*255),255))
        srgb = min(.99, max(.035,v))**(1/2.2)
        alpha = coverage[i] if 3 <= x < RES-3 and 3 <= y % (RES//2) < RES//2-3 else 0.
        base.extend((round(255*srgb),round(247*srgb),round(240*srgb),round(255*alpha)))
    return base, normal


def build():
    import unreal as ue
    lib = ue.EditorAssetLibrary
    mel = ue.MaterialEditingLibrary
    tools = ue.AssetToolsHelpers.get_asset_tools()
    saved = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_saved_dir())) / 'WLG_Tracks'
    saved.mkdir(parents=True, exist_ok=True)
    if not lib.does_directory_exist(DEST):
        lib.make_directory(DEST)
    if any(lib.does_asset_exist(DEST+'/'+name) for name in ('T_WLG_Boot','T_WLG_Boot_N','M_WLG_Boot')):
        raise RuntimeError('Build boot assets in a fresh staging copy. Existing assets left unchanged.')

    def texture(name, pixels, is_normal):
        path = saved / (name + '.tga')
        header = struct.pack('<BBBHHBHHHHBB',0,0,2,0,0,0,0,0,RES,RES,32,40)
        path.write_bytes(header + pixels)
        task = ue.AssetImportTask()
        for key,value in dict(filename=str(path), destination_path=DEST, automated=True,
                              replace_existing=False, save=False).items():
            task.set_editor_property(key, value)
        tools.import_asset_tasks([task])
        tex = lib.load_asset(DEST+'/'+name)
        if not isinstance(tex,ue.Texture2D):
            raise RuntimeError('No boot decal texture: '+name)
        tex.set_editor_property('compression_settings', ue.TextureCompressionSettings.TC_NORMALMAP
                                if is_normal else ue.TextureCompressionSettings.TC_DEFAULT)
        tex.set_editor_property('srgb',not is_normal)
        tex.set_editor_property('address_x',ue.TextureAddress.TA_CLAMP)
        tex.set_editor_property('address_y',ue.TextureAddress.TA_CLAMP)
        if not lib.save_loaded_asset(tex,False):
            raise RuntimeError('Could not save boot texture')
        return tex

    color,normal = atlas()
    sole = texture('T_WLG_Boot',color,False)
    relief_map = texture('T_WLG_Boot_N',normal,True)
    path = DEST+'/M_WLG_Boot'
    material = tools.create_asset('M_WLG_Boot',DEST,ue.Material,ue.MaterialFactoryNew())
    if not material:
        raise RuntimeError('Could not create '+path)
    material.set_editor_property('material_domain', ue.MaterialDomain.MD_DEFERRED_DECAL)
    material.set_editor_property('blend_mode', ue.BlendMode.BLEND_TRANSLUCENT)

    def node(cls,x,y,**kwargs):
        expr = mel.create_material_expression(material, cls, x, y)
        for key,value in kwargs.items():
            expr.set_editor_property(key, value)
        return expr

    def link(src, pin, dst, slot):
        if not mel.connect_material_expressions(src,pin,dst,slot):
            raise RuntimeError('Could not wire decal '+pin+' -> '+slot)

    def output(expr, pin, prop):
        if not mel.connect_material_property(expr,pin,prop):
            raise RuntimeError('Could not wire boot material '+str(prop))

    # Decal color RG = atlas offset, A = accumulated infill. No per-step MIDs.
    tint = node(ue.MaterialExpressionDecalColor,-1220,165)
    shift = node(ue.MaterialExpressionComponentMask,-990,145,r=True,g=True,b=False,a=False)
    link(tint,'RGB',shift,'')
    uv = node(ue.MaterialExpressionTextureCoordinate,-1000,-100,u_tiling=1.,v_tiling=.5)
    add = node(ue.MaterialExpressionAdd,-760,25)
    link(uv,'',add,'A')
    link(shift,'',add,'B')
    rgba = node(ue.MaterialExpressionTextureSample,-510,-220,texture=sole)
    n = node(ue.MaterialExpressionTextureSample,-510,285,texture=relief_map,
             sampler_type=ue.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    link(add,'',rgba,'UVs')
    link(add,'',n,'UVs')
    opacity = node(ue.MaterialExpressionMultiply,-235,80)
    link(rgba,'A',opacity,'A')
    link(tint,'A',opacity,'B')
    output(rgba,'RGB',ue.MaterialProperty.MP_BASE_COLOR)
    output(opacity,'',ue.MaterialProperty.MP_OPACITY)
    output(n,'',ue.MaterialProperty.MP_NORMAL)
    mel.recompile_material(material)
    if not lib.save_loaded_asset(material,False):
        raise RuntimeError('Could not save '+path)
    ue.log('WLG: boot relief atlas saved '+path)
    return material
