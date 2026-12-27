"""Build the separate blue-hour level with UE 5.9 Editor Python.
Run from File > Execute Python Script. Never replaces an existing level.
"""
import math
import json
import runpy
from pathlib import Path
from collections import defaultdict
import unreal as ue

ROOT = Path(__file__).resolve().parent
SRC = ROOT.parent / "Data"
SH = runpy.run_path(str(ROOT / "BuildForest.py"), run_name="wlg_shared")
spawn, populate, vec = (SH[x] for x in ("spawn", "populate", "vec"))
LIB, MEL = ue.EditorAssetLibrary, ue.MaterialEditingLibrary
SAVE = ue.EditorLoadingAndSavingUtils
ACTORS = ue.get_editor_subsystem(ue.EditorActorSubsystem)
DEST = "/Game/WLG_Dusk"
LEVEL = DEST + "/Maps/L_BlueHour"
ASSETS = ue.AssetToolsHelpers.get_asset_tools()
DUSK = SRC / "Dusk"
PROFILE = json.loads((DUSK / "Light.json").read_text(encoding="utf-8"))
C = ue.LinearColor

def note(message):
    ue.log("WLG dusk: " + message)


def asset(path, cls):
    name = path.stem
    folder = DEST + "/Imports/" + name
    if not LIB.does_directory_exist(folder) or not LIB.list_assets(folder, True, False):
        task = ue.AssetImportTask()
        for k, v in dict(filename=str(path), destination_path=folder, automated=True,
                         replace_existing=False, save=True).items():
            task.set_editor_property(k, v)
        ASSETS.import_asset_tasks([task])
    loaded = [LIB.load_asset(p) for p in LIB.list_assets(folder, True, False)]
    selected = [a for a in loaded if isinstance(a, cls)]
    if len(selected) != 1:
        raise RuntimeError(f"Expected one {cls} in {folder}, got {len(selected)}")
    a = selected[0]
    note("import " + a.get_path_name())
    return a


def node(mat, cls, x, y, **props):
    expr = MEL.create_material_expression(mat, cls, x, y)
    for k, v in props.items():
        expr.set_editor_property(k, v)
    return expr


def connect(expr, prop, channel=""):
    if not MEL.connect_material_property(expr, channel, prop):
        raise RuntimeError("Cannot connect " + str(prop))


def link(a, output, b, port):
    if not MEL.connect_material_expressions(a, output, b, port):
        raise RuntimeError("Cannot connect " + str(port))


def new_material(name, unlit=False):
    folder = DEST + "/Materials"
    path = folder + "/" + name
    if LIB.does_asset_exist(path):
        material = LIB.load_asset(path)
        MEL.delete_all_material_expressions(material)
    else:
        material = ASSETS.create_asset(name,folder,ue.Material,ue.MaterialFactoryNew())
    if not material:
        raise RuntimeError("Could not create " + name)
    if unlit:
        material.set_editor_property("shading_model",ue.MaterialShadingModel.MSM_UNLIT)
    return material


def save_material(m):
    MEL.recompile_material(m)
    if not LIB.save_loaded_asset(m,False):
        raise RuntimeError("Cannot save " + m.get_name())
    return m


def emit(name, rgb):
    mat = new_material(name, True)
    e = node(mat,ue.MaterialExpressionConstant3Vector,-330,0,constant=C(*rgb,1))
    connect(e,ue.MaterialProperty.MP_EMISSIVE_COLOR)
    return save_material(mat)


def snow(albedo=None, name="M_DriftingSnow"):
    albedo = albedo or asset(DUSK/"T_Drift.png", ue.Texture2D)
    n = asset(DUSK/"T_Sastrugi_N.png", ue.Texture2D)
    n.set_editor_property("compression_settings", ue.TextureCompressionSettings.TC_NORMALMAP)
    n.set_editor_property("srgb",False)
    LIB.save_loaded_asset(n,False)
    mat = new_material(name)
    base = node(mat,ue.MaterialExpressionTextureSample,-510,-180,texture=albedo)
    connect(base,ue.MaterialProperty.MP_BASE_COLOR)
    uv = node(mat,ue.MaterialExpressionTextureCoordinate,-890,140,u_tiling=44.,v_tiling=37.)
    ns = node(mat,ue.MaterialExpressionTextureSample,-510,140,texture=n,
              sampler_type=ue.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    link(uv,"",ns,"UVs")
    if name == "M_WindSnow_Story":
        # A second mip-filtered sample at 0.8 m. Add XY slopes only so that
        # grazing silhouettes stay still and distant snow does not glitter.
        fine = node(mat,ue.MaterialExpressionTextureSample,-1020,490,texture=n,
                    sampler_type=ue.MaterialSamplerType.SAMPLERTYPE_NORMAL)
        tile = node(mat,ue.MaterialExpressionTextureCoordinate,-1390,490,u_tiling=480.,v_tiling=400.)
        weight = node(mat,ue.MaterialExpressionConstant3Vector,-1010,830,constant=C(.42,.42,0.,1.))
        amp = node(mat,ue.MaterialExpressionMultiply,-710,490)
        mix = node(mat,ue.MaterialExpressionAdd,-460,480)
        unit = node(mat,ue.MaterialExpressionNormalize,-250,480)
        link(tile,"",fine,"UVs")
        link(fine,"",amp,"A")
        link(weight,"",amp,"B")
        link(ns,"",mix,"A")
        link(amp,"",mix,"B")
        link(mix,"",unit,"")
        ns = unit
    connect(ns,ue.MaterialProperty.MP_NORMAL)
    rough = node(mat,ue.MaterialExpressionConstant,-320,35,r=.91)
    connect(rough,ue.MaterialProperty.MP_ROUGHNESS)
    return save_material(mat)


def sky(tex=None, name="M_BlueHour", brightness=None):
    tex = tex or asset(DUSK/"T_BlueHour.png", ue.Texture2D)
    mat = new_material(name, True)
    mat.set_editor_property("two_sided",True)
    mat.set_editor_property("is_sky",True)
    t = node(mat,ue.MaterialExpressionTextureSample,-650,-20,texture=tex)
    gain = node(mat,ue.MaterialExpressionMultiply,-320,-20,const_b=float(PROFILE["sky_gain"] if brightness is None else brightness))
    link(t,"",gain,"A")
    connect(gain,ue.MaterialProperty.MP_EMISSIVE_COLOR)
    return save_material(mat)


def prepare_surfaces(ground, dome):
    editor = ue.get_editor_subsystem(ue.StaticMeshEditorSubsystem)
    # Interchange can wrap the entire playable world in a single convex hull.
    # Remove it from the mesh too, in case the component profile is ever reset.
    if editor.get_convex_collision_count(dome) or editor.get_simple_collision_count(dome):
        if not editor.remove_collisions(dome) or not LIB.save_loaded_asset(dome, False):
            raise RuntimeError("Could not remove the sky collider")
    # This map uses the original height grid for walking. The automatically
    # simplified fallback mesh put the porch floor ~15 cm above that grid.
    settings = editor.get_nanite_settings(ground)
    if settings.get_editor_property("enabled"):
        settings.set_editor_property("enabled", False)
        editor.set_nanite_settings(ground, settings)
        if not LIB.save_loaded_asset(ground, False):
            raise RuntimeError("Could not save the terrain grid")
    SH["ground_collision"](ground, True)


def add_limits():
    # Invisible walls end the first-person walk 4 m inside the 384 x 320 m
    # terrain, at the same limits used by the optional C++ walker.
    cube = LIB.load_asset("/Engine/BasicShapes/Cube.Cube")
    if not cube:
        raise RuntimeError("Map edge needs the engine's unit cube")
    for label, x, y, sx, sy in (
        ("West", -18900, 0, 2, 320), ("East", 18900, 0, 2, 320),
        ("South", 0, -15700, 384, 2), ("North", 0, 15700, 384, 2),
    ):
        wall = populate("Edge" + label, cube, [
            (ue.Vector(x, y, 2000), ue.Rotator(), ue.Vector(sx, sy, 60))])
        wall.set_visibility(False, True)
        wall.set_hidden_in_game(True)
        wall.set_cast_shadow(False)
        wall.set_collision_profile_name("InvisibleWall")


def load():
    groups=defaultdict(list)
    for name in ("placements","details","festive"):
        data=json.loads((SRC/(name+".json")).read_text(encoding="utf-8-sig"))
        if name=="placements":
            start, yaw = vec(data["start"],100), data["start_yaw"]
        for item in data["objects"]:
            groups[item["mesh"]].append((vec(item["p"],100), ue.Rotator(yaw=item["yaw"]), vec(item["s"])))
    trees = {k for k in groups if k.startswith(("Pine","Fir"))}
    assert len(trees)==6 and sum(len(groups[k]) for k in trees)==2520
    meshes = {k:SH["get_mesh"](k) for k in groups if k not in trees and k not in ("Ground","Marker","D_Sapling")}
    for k in sorted(trees):
        meshes[k]=asset(SRC/"Meshes"/("Tw_"+k+".glb"),ue.StaticMesh)
    meshes["Marker"]=asset(DUSK/"Tw_Marker.glb",ue.StaticMesh)
    # Smaller, wider crowns for the second generation growing near the path.
    meshes["D_Sapling"]=meshes["FirDistant"]
    groups["D_Sapling"]=[(p,rot,ue.Vector(sc.x*.217,sc.y*.217,sc.z*.133))
                             for p,rot,sc in groups["D_Sapling"]]
    ground=asset(DUSK/"Tw_Ground.glb",ue.StaticMesh)
    extent=ground.get_bounds().box_extent
    if abs(extent.x-19200)>30 or abs(extent.y-16000)>30:
        raise RuntimeError(f"Terrain in wrong units: {extent}")
    meshes["Ground"]=ground
    dome=asset(DUSK/"Tw_Dome.glb",ue.StaticMesh)
    prepare_surfaces(ground, dome)
    return groups,meshes,dome,start,yaw


def point(name,p,power,radius,clr):
    obj=spawn(ue.PointLight,name,p)
    light=obj.get_component_by_class(ue.PointLightComponent)
    light.set_mobility(ue.ComponentMobility.MOVABLE)
    light.set_intensity_units(ue.LightUnits.CANDELAS)
    light.set_intensity(float(power))
    light.set_light_color(C(*clr,1))
    light.set_cast_shadows(False)
    # Tiny bright reflected light discs alias and pop on distant snow and glass.
    light.set_specular_scale(0.0)
    light.set_attenuation_radius(float(radius))
    light.set_editor_property("source_radius",19.)
    light.set_editor_property("soft_source_radius",24.)
    light.set_editor_property("max_draw_distance",9200.)
    light.set_editor_property("max_distance_fade_range",4200.)
    light.set_volumetric_scattering_intensity(.16)


def setup_post(profile):
    volume=spawn(ue.PostProcessVolume,"DuskExposure")
    volume.set_editor_property("unbound",True)
    volume.set_editor_property("priority",10.)
    ps=volume.get_editor_property("settings")
    for prop, val in {
        "auto_exposure_method":ue.AutoExposureMethod.AEM_MANUAL,
        "auto_exposure_apply_physical_camera_exposure":False,
        "auto_exposure_bias":float(profile["exposure_ev"]),
        "bloom_intensity":.095, "bloom_threshold":.9,
        "vignette_intensity":.21, "motion_blur_amount":0.,
        "ambient_occlusion_intensity":.77,
        "ambient_occlusion_radius":62.,
        "screen_space_reflection_intensity":0., "lens_flare_intensity":0.
    }.items():
        ps.set_editor_property("override_"+prop,True)
        ps.set_editor_property(prop,val)
    volume.set_editor_property("settings",ps)
    note("fixed exposure " + str(ps.get_editor_property("auto_exposure_bias")))


def lights(groups, layout=None):
    profile=layout["lights"] if layout else PROFILE
    setup_post(profile)
    sun=spawn(ue.DirectionalLight,"BlueMoon",ue.Vector(0,0,3600),ue.Rotator(pitch=-19.2,yaw=-164.5))
    d=sun.get_component_by_class(ue.DirectionalLightComponent)
    d.set_mobility(ue.ComponentMobility.MOVABLE)
    d.set_light_color(C(.49,.666,1,1))
    d.set_intensity(float(profile["moon_lux"]))
    d.set_specular_scale(.32)
    d.set_editor_property("cascade_transition_fraction",.26)
    d.set_editor_property("shadow_distance_fadeout_fraction",.30)
    d.set_editor_property("cascade_distribution_exponent",2.4)
    d.set_editor_property("atmosphere_sun_light",False)
    d.set_editor_property("light_source_angle",2.3)
    d.set_editor_property("dynamic_shadow_distance_movable_light",8500.)
    d.set_editor_property("dynamic_shadow_cascades",4)
    fog=spawn(ue.ExponentialHeightFog,"BlueHaze",ue.Vector(0,0,360))
    fc=fog.get_component_by_class(ue.ExponentialHeightFogComponent)
    fc.set_fog_density(.069)
    fc.set_fog_height_falloff(.122)
    fc.set_start_distance(560.)
    fc.set_fog_max_opacity(.87)
    # Boreal maps have a 500 m diagonal and an 1800 m sky dome. The cutoff
    # removes fog entirely beyond it, including on distant DXR tree hits.
    fc.set_fog_cutoff_distance(100000. if layout else 30100.)
    fc.set_fog_inscattering_color(C(.101,.158,.264,1.))
    fc.set_directional_inscattering_color(C(.084,.082,.14,1.))
    fc.set_volumetric_fog(False)
    for i,(p,_,_) in enumerate(groups["Marker"]):
        point("Path_%02d"%(i+1),ue.Vector(p.x,p.y,p.z+216),profile["trail_cd"],532,(1.,.419,.136))
    # All local lights follow the building's transform, including a rotated facade.
    def local(key,x,y,z):
        p,rot,_=groups[key][0]
        a=math.radians(rot.yaw)
        return ue.Vector(p.x+x*math.cos(a)-y*math.sin(a),p.y+x*math.sin(a)+y*math.cos(a),p.z+z)
    warm=(1.,.39,.122)
    point("Porch",local("Cabin",587,0,241),profile["porch_cd"],550,warm)
    point("Star",local("Cabin",695,-316,200),profile["star_cd"],350,warm)
    point("MillYard",local("Mill",880,0,300),profile["mill_cd"],620,warm)
    for i,side in enumerate((-1,1)):
        point("WarmSill"+str(i),local("Cabin",527,side*235,168),1.95,284,(1.,.48,.19))
    sky_light=spawn(ue.SkyLight,"Twilight",ue.Vector(0,0,3000))
    sc=sky_light.get_component_by_class(ue.SkyLightComponent)
    sc.set_mobility(ue.ComponentMobility.MOVABLE)
    sc.set_editor_property("sky_distance_threshold",29000.)
    sc.set_intensity(float(profile["ambient_gain"]))
    if hasattr(sc,"recapture_sky"):
        sc.recapture_sky()


def build():
    if Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()!=ROOT:
        raise RuntimeError("Use the matching Unreal project.")
    if LIB.does_asset_exist(LEVEL) or (ROOT/"Content/WLG_Dusk/Maps/L_BlueHour.umap").exists():
        raise RuntimeError("Dusk map already exists. Open L_BlueHour instead.")
    if SAVE.get_dirty_map_packages():
        raise RuntimeError("Save the current level before assembling the dusk map.")
    note("building v0.3")
    groups,meshes,dome,start,yaw=load()
    mat_sky=sky()
    mat_ground=snow()
    m={k:emit("M_"+k,val) for k,val in PROFILE["emissive"].items()}
    note("materials prepared")
    world=SAVE.new_blank_map(False)
    if not world:
        raise RuntimeError("Could not create the dusk map")
    sky_comp=populate("SkyDome",dome,[(ue.Vector(0,0,0),ue.Rotator(),ue.Vector(1,1,1))])
    sky_comp.set_material(0,mat_sky)
    sky_comp.set_cast_shadow(False)
    add_limits()
    changed=0
    for key,group in groups.items():
        comp=populate(key,meshes[key],group)
        if key=="Ground":
            comp.set_material(0,mat_ground)
        if key.startswith(("Fir","Pine")):
            comp.set_cull_distances(16300,20400)
        for i,slot in enumerate(comp.get_material_slot_names()):
            material=comp.get_material(i)
            if "lamp" in (str(slot)+(material.get_name() if material else "")).lower():
                emitter="Lantern" if key=="Marker" else "Window" if key in ("Cabin","Mill") else "Bulb"
                comp.set_material(i,m[emitter])
                changed+=1
    if changed<6:
        raise RuntimeError("Expected 6 light slots, got "+str(changed))
    SH["trunks"](groups)
    spawn(ue.PlayerStart,"Start",start,ue.Rotator(yaw=yaw))
    lights(groups)
    ACTORS.set_selected_level_actors([])
    ue.get_editor_subsystem(ue.UnrealEditorSubsystem).set_level_viewport_camera_info(
        ue.Vector(-7993,-3710,383),ue.Rotator(pitch=5,yaw=-147))
    LIB.make_directory(DEST+"/Maps")
    if not SAVE.save_map(world,LEVEL):
        raise RuntimeError("Saving L_BlueHour failed")
    LIB.save_directory(DEST, True, True)
    note("SAVED "+LEVEL+" | "+str(sum(map(len,groups.values())))+" placements, "+str(changed)+" warm slots")


if __name__ != "wlg_dusk_shared":
    build()
