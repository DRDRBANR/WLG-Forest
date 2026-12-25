"""Rebuild WLG's three Nanite crown assets in a disposable UE 5.9 preview.

Run through Execute Python Script. Never edit the standard project's meshes.
Copy the resulting packages via ue_clas.pack only after verifying the map.
"""
import json
from pathlib import Path
import unreal as ue


def require(ok, why):
    if not ok:
        raise RuntimeError("WLG Nanite: " + why)


def bake():
    root = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()
    require((root/".wlg-local-first-person").is_file() and (root/".wlg-bake-crowns").is_file(),
            "Use the dedicated staging project.")
    require(ue.SystemLibrary.get_console_variable_int_value("r.Nanite.ProjectEnabled") == 1,
            "Enable Nanite and restart before baking.")
    api, lib = ue.MaterialEditingLibrary, ue.EditorAssetLibrary
    meshes = ue.get_editor_subsystem(ue.StaticMeshEditorSubsystem)
    usage = ue.MaterialUsage.MATUSAGE_NANITE
    names = ("TaigaFir", "TaigaPine", "TaigaYoung")
    mats = []
    for layer in ("Bark", "Needle", "Snow"):
        mat = lib.load_asset("/Game/WLG_Dusk/Materials/M_Taiga" + layer)
        require(mat, "Missing " + layer)
        api.set_base_material_usage(mat, usage, True)
        require(api.has_material_usage(mat, usage), "Cannot enable Nanite on " + layer)
        require(lib.save_loaded_asset(mat, True), "Cannot save " + layer)
        mats.append(mat)
    require(mats[1].get_editor_property("blend_mode") == ue.BlendMode.BLEND_MASKED and
            mats[1].get_editor_property("two_sided"), "Needle alpha mask or back faces missing.")
    # Stock building and lamp geometry was authored with Nanite support too.
    # Their override materials need the same usage bit to avoid checkerboards.
    for rel in ("WLG_Dusk/Materials/M_Window", "WLG_Dusk/Materials/M_Lantern",
                "WLG_Dusk/Materials/M_Bulb", "WLG_Prototype/Common/M_WarmGlass"):
        mat = lib.load_asset("/Game/" + rel)
        require(mat, "Missing " + rel)
        api.set_base_material_usage(mat, usage, True)
        require(api.has_material_usage(mat, usage), "Cannot enable Nanite on " + rel)
        require(lib.save_loaded_asset(mat, False), "Cannot save " + rel)
    results = {}
    for key in names:
        mesh = lib.load_asset(f"/Game/WLG_Dusk/Imports/{key}/{key}/StaticMeshes/{key}")
        require(mesh and meshes.get_lod_count(mesh) == 2, "Unexpected source " + key)
        for i, mat in enumerate(mats):
            require(mesh.get_material(i) == mat and meshes.is_section_visible_in_ray_tracing_enabled(mesh, 0, i)
                    and meshes.is_section_cast_shadow_enabled(mesh, 0, i), f"Material or RT section {key}/{i}")
        require(not meshes.is_section_force_opaque_enabled(mesh, 0, 1), "Needle cutout forced opaque.")
        settings = meshes.get_nanite_settings(mesh)
        settings.set_editor_property("enabled", True)
        settings.set_editor_property("shape_preservation", ue.NaniteShapePreservation.PRESERVE_AREA)
        settings.set_editor_property("keep_percent_triangles", 1.0)
        settings.set_editor_property("trim_relative_error", 0.0)
        settings.set_editor_property("fallback_target", ue.NaniteFallbackTarget.PERCENT_TRIANGLES)
        settings.set_editor_property("fallback_percent_triangles", 1.0)
        mesh.set_editor_property("support_ray_tracing", True)
        meshes.set_nanite_settings(mesh, settings, True)
        require(lib.save_loaded_asset(mesh, False), "Cannot save " + key)
        count = mesh.get_num_nanite_triangles()
        require(count > 1000 and mesh.get_editor_property("support_ray_tracing"), "No RT geometry " + key)
        results[key] = count
        ue.log(f"WLG Nanite {key}: {count} triangles")
    (root/"WLG-Crowns.json").write_text(json.dumps(results, indent=2)+"\n", encoding="utf-8")


if __name__ == "__main__":
    bake()
