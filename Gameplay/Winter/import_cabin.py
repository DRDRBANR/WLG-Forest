"""One-off UE 5.9 bake, with the regular BlueHour importer and a clean staging project."""
from pathlib import Path
import runpy

HERE=Path(__file__).resolve().parent
REPO=HERE.parents[1]
SOURCE=REPO/'Blender/Cabin/SM_WLG_Cabin.glb'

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
    if len(textures)!=3: raise RuntimeError('Check log and wood atlas')
    for tex in textures:
        tex.set_editor_property('power_of_two_mode',ue.TexturePowerOfTwoSetting.STRETCH_TO_POWER_OF_TWO)
        if not lib.save_loaded_asset(tex, False): raise RuntimeError(tex.get_name())
    # Both pieces use the exact same wood atlas, oak and hardware materials.
    # Publish only the leaf mesh from CabinDoor, not its temporary dependencies.
    shell,door=meshes['Cabin'],meshes['CabinDoor']
    mats={shell.get_material(i).get_name():shell.get_material(i)
          for i in range(len(shell.static_materials))}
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
