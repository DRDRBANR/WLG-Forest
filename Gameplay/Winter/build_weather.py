"""Build the small, texture-free flake material in a staging copy of UE."""
import unreal as ue


def build():
    folder = "/Game/WLG_Story/Materials"
    name = "M_WLGSnowfall"
    path = folder + "/" + name
    library = ue.EditorAssetLibrary
    editor = ue.MaterialEditingLibrary
    if library.does_asset_exist(path):
        raise RuntimeError("Weather material already exists in staging: " + path)
    if not library.does_directory_exist(folder):
        library.make_directory(folder)
    mat = ue.AssetToolsHelpers.get_asset_tools().create_asset(
        name, folder, ue.Material, ue.MaterialFactoryNew())
    if not mat:
        raise RuntimeError("Cannot create " + path)

    mat.set_editor_property("blend_mode", ue.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    # Keep UE's default After DOF pass. It receives both the forest and the
    # UE depth buffer before TSR. After Motion Blur would lose depth testing.
    mat.set_editor_property("disable_depth_test", False)
    mat.set_editor_property("use_translucency_vertex_fog", True)
    editor.set_base_material_usage(mat, ue.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES, True)

    def node(cls, x, y, **props):
        out = editor.create_material_expression(mat, cls, x, y)
        for key, value in props.items():
            out.set_editor_property(key, value)
        return out

    def link(src, dst, port):
        if not editor.connect_material_expressions(src, "", dst, port):
            raise RuntimeError("Cannot connect snow material input " + port)

    uv = node(ue.MaterialExpressionTextureCoordinate, -970, 130)
    center = node(ue.MaterialExpressionConstant2Vector, -970, 300, r=.5, g=.5)
    disc = node(ue.MaterialExpressionSphereMask, -690, 130, attenuation_radius=.495, hardness_percent=16.)
    link(uv, disc, "A")
    link(center, disc, "B")
    # Snow softens in the final 6 cm before meeting a branch, roof or bank.
    contact = node(ue.MaterialExpressionDepthFade, -690, 420,
                   opacity_default=.72, fade_distance_default=6.)
    opacity = node(ue.MaterialExpressionMultiply, -375, 130)
    link(disc, opacity, "A")
    link(contact, opacity, "B")
    color = node(ue.MaterialExpressionConstant3Vector, -375, -150,
                 constant=ue.LinearColor(.61, .74, .93, 1.))
    for expr, prop in ((color, ue.MaterialProperty.MP_EMISSIVE_COLOR),
                       (opacity, ue.MaterialProperty.MP_OPACITY)):
        if not editor.connect_material_property(expr, "", prop):
            raise RuntimeError("Cannot connect snow material property " + str(prop))
    editor.recompile_material(mat)
    if not library.save_loaded_asset(mat, False):
        raise RuntimeError("Cannot save " + path)
    ue.log("WLG snow material saved " + path)
    return mat


if __name__ == "__main__":
    build()
