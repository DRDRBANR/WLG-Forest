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
    assets=[lib.load_asset(name) for name in lib.list_assets(folder,True,False)]
    textures=[a for a in assets if isinstance(a,ue.Texture2D)]
    if len(textures)!=3:
        raise RuntimeError('Brick, grain or dusk textures missing')
    for texture in textures:
        texture.set_editor_property('power_of_two_mode',ue.TexturePowerOfTwoSetting.STRETCH_TO_POWER_OF_TWO)
        if not lib.save_loaded_asset(texture, False):
            raise RuntimeError('Failed to save '+texture.get_name())
    ue.log('WLG_LOFT '+mesh.get_path_name()+' assets='+str(len(assets))+' textures='+str([t.get_name() for t in textures]))

if __name__=='__main__': build()

