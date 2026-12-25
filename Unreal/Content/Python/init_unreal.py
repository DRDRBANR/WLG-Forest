"""One-time local assembly in the new WLG Forest project on first editor launch."""
from pathlib import Path
import runpy
import traceback
import unreal as ue

def _launch_assembly():
    root = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()
    if not (root / "WLGForest.uproject").is_file() or not (root / "BuildForest.py").is_file():
        return
    if (root / "Content/WLG_Prototype/Maps/L_WinterForest.umap").exists():
        return
    trigger = root / "Saved" / "AssembleForest.once"
    if not trigger.exists():
        return
    time_s = 0.0
    def ready(delta):
        nonlocal time_s
        time_s += delta
        if time_s < 2.5 or ue.AssetRegistryHelpers.get_asset_registry().is_loading_assets():
            return
        ue.unregister_slate_post_tick_callback(handle)
        if not trigger.is_file():
            return
        trigger.unlink()
        try:
            runpy.run_path(str(root / "BuildForest.py"), run_name="__main__")
        except Exception:
            ue.log_error("WLG assembly stopped: " + traceback.format_exc())
    handle = ue.register_slate_post_tick_callback(ready)
    ue.log("WLG: waiting for asset discovery")
_launch_assembly()
