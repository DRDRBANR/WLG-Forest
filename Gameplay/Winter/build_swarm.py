"""Depth-tested instanced materials for the flying lights and their softer trails."""
import unreal as ue


def make(trail, violet=False, storm=False):
    folder = "/Game/WLG_Story/Materials"
    name = "M_WLGSwarmTrail" if trail else "M_WLGSwarmGlow"
    if violet:
        name = "M_WLGVioletTrail" if trail else "M_WLGVioletGlow"
    if storm:
        name = "M_WLGStorm" + ("Violet" if violet else "Gold") + ("Trail" if trail else "Glow")
    path = folder + "/" + name
    lib = ue.EditorAssetLibrary
    mel = ue.MaterialEditingLibrary
    if lib.does_asset_exist(path):
        raise RuntimeError("Swarm material already exists in staging " + path)
    if not lib.does_directory_exist(folder):
        lib.make_directory(folder)
    mat = ue.AssetToolsHelpers.get_asset_tools().create_asset(
        name, folder, ue.Material, ue.MaterialFactoryNew())
    mat.set_editor_property("blend_mode", ue.BlendMode.BLEND_ADDITIVE)
    mat.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("disable_depth_test", False)
    mat.set_editor_property("use_translucency_vertex_fog", not storm)
    mel.set_base_material_usage(mat, ue.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES, True)

    def node(cls, x, y, **props):
        expr = mel.create_material_expression(mat, cls, x, y)
        for key, value in props.items():
            expr.set_editor_property(key, value)
        return expr

    def link(src, dst, port):
        if not mel.connect_material_expressions(src, "", dst, port):
            raise RuntimeError("Bad swarm material input " + port)

    # A tiny ivory core and a diffuse amber halo on the same sphere.
    normal = node(ue.MaterialExpressionPixelNormalWS, -1460, 0)
    view = node(ue.MaterialExpressionCameraVectorWS, -1460, 160)
    dot = node(ue.MaterialExpressionDotProduct, -1210, 0)
    link(normal, dot, "A")
    link(view, dot, "B")
    value = node(ue.MaterialExpressionSaturate, -1010, 0)
    link(dot, value, "")
    total = node(ue.MaterialExpressionAdd, -210, 0)
    # The streak is wider and much less luminous than the emitter.
    lobes = [(12., (.57, .29, .094)), (2., (.095, .041, .009))] if trail else [
        (68., (14., 9., 3.3)), (4., (.71, .255, .047))]
    if violet:
        # A lavender core in a saturated purple halo. The pale snow
        # already supplies blue, so keep green out of the trail.
        lobes = [(10., (.52, .058, 1.65)), (2., (.103, .009, .39))] if trail else [
            (60., (5.7, 1.86, 15.)), (3.4, (.79, .073, 2.45))]
    for y, (exponent, rgb), port in zip((-260,120),lobes,("A","B")):
        power = node(ue.MaterialExpressionPower, -810, y, const_exponent=exponent)
        link(value, power, "Base")
        tint = node(ue.MaterialExpressionConstant3Vector, -810, y+150, constant=ue.LinearColor(*rgb, 1.))
        colored = node(ue.MaterialExpressionMultiply, -480, y)
        link(tint, colored, "A")
        link(power, colored, "B")
        link(colored, total, port)
    if storm:
        # Keep the emissive cores readable through blowing snow. Ordinary
        # depth testing still occludes them behind trees and the door leaf.
        # The glow falls off smoothly to half power at 12 metres.
        depth = node(ue.MaterialExpressionPixelDepth, -520, 670)
        distance = node(ue.MaterialExpressionDivide, -320, 670, const_b=1200.)
        link(depth, distance, "A")
        square = node(ue.MaterialExpressionMultiply, -110, 670)
        link(distance, square, "A")
        link(distance, square, "B")
        attenuation = node(ue.MaterialExpressionAdd, 100, 670, const_b=1.)
        link(square, attenuation, "A")
        result = node(ue.MaterialExpressionDivide, 330, 160)
        link(total, result, "A")
        link(attenuation, result, "B")
        total = result
    if not mel.connect_material_property(total, "", ue.MaterialProperty.MP_EMISSIVE_COLOR):
        raise RuntimeError("Bad swarm output")
    mel.recompile_material(mat)
    if not lib.save_loaded_asset(mat, False):
        raise RuntimeError("Could not save " + path)
    ue.log("WLG_SWARM saved " + path)


def build():
    return tuple(make(trail, violet, storm) for storm in (False, True)
                 for violet in (False, True) for trail in (False, True))


if __name__ == "__main__":
    build()
