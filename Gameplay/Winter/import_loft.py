"""Import only the loft in an empty scratch project via UE's Python commandlet."""
from pathlib import Path
import runpy

HERE=Path(__file__).resolve().parent
REPO=HERE.parents[1]
SOURCE=REPO/'Blender/Loft/SM_WLG_Loft.glb'
STORY=runpy.run_path(str(HERE/'build_meshes.py'),run_name='loft_meshes')

def build():
    import unreal as ue
    project=Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()
    if project==REPO/'Unreal' or not (project/'LoftQA.uproject').is_file():
        raise RuntimeError('LoftQA.uproject in an isolated staging folder required')
    folder=STORY['DEST']+'/Loft'
    lib=ue.EditorAssetLibrary
    if lib.does_directory_exist(folder) and lib.list_assets(folder, True, False):
        raise RuntimeError('Use a clean scratch project to avoid overwriting existing assets')
    output=project/'Saved'/SOURCE.name
    args=STORY['flatten'](SOURCE,output)
    mesh=STORY['_import']({'Loft':(output,*args)})['Loft']
    # Check the imported material instances as well as the GLB. A lost
    # emissive-strength extension makes the neon look like painted plastic.
    doc,_=STORY['_read'](SOURCE)
    editor=ue.MaterialEditingLibrary
    for slot in ('M_Loft_Crimson','M_Loft_Opal'):
        mat=lib.load_asset(folder+'/SM_WLG_Loft/Materials/'+slot)
        spec,=[m for m in doc['materials'] if m['name']==slot]
        rgb=spec['emissiveFactor']
        strength=spec['extensions']['KHR_materials_emissive_strength']['emissiveStrength']
        color=editor.get_material_instance_vector_parameter_value(mat,'EmissiveFactor')
        power=editor.get_material_instance_scalar_parameter_value(mat,'EmissiveStrength')
        ue.log(f'WLG_NEON {slot} rgb={color} strength={power}')
        if any(abs(a*power-b*strength)>.001 for a,b in zip((color.r,color.g,color.b),rgb)):
            raise RuntimeError('Incorrect HDR emission for '+slot)
    assets=[lib.load_asset(name) for name in lib.list_assets(folder,True,False)]
    textures=[a for a in assets if isinstance(a,ue.Texture2D)]
    if {t.get_name() for t in textures}!={'T_Loft_'+name for name in ('Brick','Grain','Dusk','Flex','Peel','Peel_N','Wool')}:
        raise RuntimeError('Check loft brick, grain, dusk, neon, rug and both mandarin textures')
    slots={str(slot.material_slot_name) for slot in mesh.static_materials}
    for name in ('M_Loft_Coffee','M_Loft_Peel','M_Loft_Crema','M_Loft_Wool'):
        if name not in slots:
            raise RuntimeError('Missing kitchen slot '+name)
    usage=ue.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES
    for part in ('Amber','Black','Teal','Graphite','Coffee','Dusk'):
        name='M_Loft_'+part
        mat=lib.load_asset(folder+'/SM_WLG_Loft/Materials/'+name)
        if not isinstance(mat,ue.MaterialInstanceConstant):
            raise RuntimeError('Check loft material '+name)
        if not editor.has_material_usage(mat,usage):
            editor.set_material_usage_override(mat,usage,True,True)
            if not lib.save_loaded_asset(mat,False) or not editor.has_material_usage(mat,usage):
                raise RuntimeError('Check instancing for '+name)
    for texture in textures:
        texture.set_editor_property('power_of_two_mode',ue.TexturePowerOfTwoSetting.STRETCH_TO_POWER_OF_TWO)
        if not lib.save_loaded_asset(texture, False):
            raise RuntimeError('Failed to save '+texture.get_name())
    ue.log('WLG_LOFT '+mesh.get_path_name()+' assets='+str(len(assets))+' textures='+str([t.get_name() for t in textures]))

if __name__=='__main__': build()

