"""One-off UE 5.9 bake, with the regular BlueHour importer and a clean staging project."""
from pathlib import Path
import runpy

HERE=Path(__file__).resolve().parent
REPO=HERE.parents[1]
SOURCE=REPO/'Blender/Cabin/SM_WLG_Cabin.glb'

# WLGComputer and WLGCabinDoor attach these shell materials to ISM cubes,
# cylinders and spheres. A static shell alone will not request those shaders.
INSTANCED=('Oak','Walnut','Cream','Black','Graphite','Teal','Amber','Rafter','Brass')
TEXTURES={'T_Cabin_Timber','T_Loft_Grain','T_Cabin_Floor','T_Cabin_Oak','T_Cabin_Walnut'}


def prepare_instances(ue,mats,folder):
    usage=ue.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES
    editor,lib=ue.MaterialEditingLibrary,ue.EditorAssetLibrary
    for part in INSTANCED:
        key='M_Cabin_'+part
        mat=mats.get(key)
        if not isinstance(mat,ue.MaterialInstanceConstant) or not mat.get_path_name().startswith(folder+'/'):
            raise RuntimeError('Expected cabin-local material instance: '+key)
        if not editor.has_material_usage(mat,usage):
            # Persist the override on this instance only. Never edit the
            # Interchange parent shared with unrelated imports.
            editor.set_material_usage_override(mat,usage,True,True)
            if not lib.save_loaded_asset(mat,False):
                raise RuntimeError('Could not save usage: '+key)
        if not editor.has_material_usage(mat,usage):
            raise RuntimeError('InstancedStaticMeshes unavailable: '+key)
    ue.log('WLG_CABIN instanced materials verified: '+str(len(INSTANCED)))


def build():
    import unreal as ue
    story=runpy.run_path(str(HERE/'build_meshes.py'),run_name='cabin_meshes')
    project=Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()
    if project==REPO/'Unreal' or not ((project/'CabinQA.uproject').is_file() or
            ((project/'LoftQA.uproject').is_file() and project.parent==REPO/'Local' and project.name.startswith('WLG-Loft-'))):
        raise RuntimeError('Use an isolated CabinQA.uproject')
    lib=ue.EditorAssetLibrary
    jobs={}
    for name in ('Cabin','CabinDoor'):
        folder=story['DEST']+'/'+name
        if lib.does_directory_exist(folder) and lib.list_assets(folder, True, False):
            raise RuntimeError('Use a clean project to preserve local edits')
        source=SOURCE.with_name('SM_WLG_'+name+'.glb')
        output=project/'Saved'/source.name
        jobs[name]=(output,*story['flatten'](source,output))
    meshes=story['_import'](jobs)
    folder=story['DEST']+'/Cabin'
    assets=[lib.load_asset(name) for name in lib.list_assets(folder,True,False)]
    textures=[a for a in assets if isinstance(a,ue.Texture2D)]
    if {t.get_name() for t in textures}!=TEXTURES:
        raise RuntimeError('Check cabin grain, floor and single-species maps')
    for tex in textures:
        tex.set_editor_property('power_of_two_mode',ue.TexturePowerOfTwoSetting.STRETCH_TO_POWER_OF_TWO)
        if not lib.save_loaded_asset(tex, False): raise RuntimeError(tex.get_name())
    # Both pieces share the plank atlas, walnut and hardware materials.
    # Publish only the leaf mesh from CabinDoor, not its temporary dependencies.
    shell,door=meshes['Cabin'],meshes['CabinDoor']
    mats={shell.get_material(i).get_name():shell.get_material(i)
          for i in range(len(shell.static_materials))}
    prepare_instances(ue,mats,folder)
    slots={str(slot.material_slot_name) for slot in shell.static_materials}
    if not {'M_Cabin_'+key for key in INSTANCED}.issubset(slots):
        raise RuntimeError('Missing computer or door material slot')
    for i in range(len(door.static_materials)):
        key=door.get_material(i).get_name().replace('M_CabinDoor_', 'M_Cabin_')
        door.set_material(i,mats[key])
    if not lib.save_loaded_asset(door,False): raise RuntimeError('Saving door failed')
    for i in range(len(door.static_materials)):
        if not door.get_material(i).get_path_name().startswith(folder+'/'):
            raise RuntimeError('Unexpected door material')
    ue.log('WLG_CABIN '+shell.get_path_name()+' assets='+str(len(assets)))
    ue.log('WLG_CABIN_DOOR '+door.get_path_name()+' shared materials='+str(len(door.static_materials)))

if __name__=='__main__': build()
