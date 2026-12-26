"""Generate the private WLG DXR scene and patch a disposable NVIDIA source copy.

The sample bakes opacity by tracing the actual geometry of the detailed LOD.
Do not pass textured cards to this bake: its reference rays see the whole quad.
"""
import contextlib
import hashlib
import io
import json
import math
from pathlib import Path
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
import nvidia_forest as standalone
import nvforest
import wlg_biome
import wlg_scatter

MARKER = "WLG_NATIVE_PLANTS_V2"


def placements(world, folder, y0):
    """Match Unreal/BuildBoreal.py. WLG metres (x,y,z) become (x,z-y0,y)."""
    if not math.isfinite(y0):
        raise ValueError("Invalid WLG vertical datum")
    terrain = nvforest.terrain_code()
    width, depth = world.get("size", (terrain.W * 2, terrain.H * 2))
    rows = []
    for obj in world["objects"]:
        key = obj["mesh"]
        if key.startswith("Fir"):
            species = 0
        elif key.startswith("Pine"):
            species = 1
        elif key == "YoungFir":
            species = 2
        else:
            continue
        x, y, z = obj["p"]
        sx, sy, sz = obj["s"]
        yaw = math.radians(obj["yaw"])
        parts = (x, y, z-y0, sx, sy, sz, yaw)
        if (not all(math.isfinite(v) for v in parts) or abs(x) >= width/2 or abs(y) >= depth/2
                or min(sx, sy, sz) <= 0 or max(sx, sy, sz) > 16 or abs(z-y0) >= 1e4):
            raise ValueError(f"Invalid transform for {key} at {obj['p']}")
        rows.append(f"{species}," + ",".join(format(v, ".12g") for v in parts) + "\n")
    if not 0 < len(rows) <= 1_000_000:
        raise ValueError("Missing or excessive instance count")
    (folder/wlg_scatter.FILENAME).write_bytes((f"{MARKER},{len(rows)}\n" + "".join(rows)).encode("ascii"))
    return len(rows)


def export(base: Path, budget: int) -> Path:
    """Cache per revision, map, terrain, geometry, material and PTLAS budget."""
    if type(budget) is not int or not 1 <= budget <= 100:
        raise ValueError("PTLAS budget must be a percentage in 1..100")
    base = Path(base)
    layout, *land = nvforest.layout_files()
    if not land:
        raise ValueError("Integrated mode requires a Boreal map")
    world = json.loads(layout.read_text(encoding="utf-8-sig"))
    key = hashlib.sha256(f"{standalone.REV}/{budget}/{MARKER}".encode())
    for item in [Path(__file__), *standalone.source_paths()]:
        key.update(item.name.encode())
        key.update(hashlib.sha256(item.read_bytes()).digest())
    dest = base/(world["level"]+"-"+key.hexdigest()[:20])
    if not dest.exists():
        base.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=base) as tmp:
            out = Path(tmp)/"stage"
            views = []
            with contextlib.redirect_stdout(io.StringIO()):
                scene = nvforest.generate(out, bench_views=views)
            data = json.loads(scene.read_text(encoding="utf-8"))
            ice = next(v for v in views if v["name"] == "BlueIce")
            y0 = ice["pos"][2] - data["camera"]["eye"][1]
            n = placements(world, out, y0)
            triangles = wlg_biome.export(standalone.MESHES, out/"WLG-Plants")
            data.update({
                "biome": "WLG-Plants",
                "forestPtlasMaxInstanceCountPercentage": budget,
                "maxPlantsPerHectareMedium": 0, "maxPlantsPerHectareGroundCover": 0,
                "hdr": False, "hdrCompositing": False,
                "environment": {"dayOfYear": 359, "timeOfDay": 16.25,
                                "cloudCover": 0.32, "skyBrightness": 0.82, "useSkylight": True},
                "lights": {"enabled": False}
            })
            standalone.write_json(scene, data)
            standalone.write_json(out/"WLG-Bridge.json", {
                "level": world["level"], "y0": y0, "trees": n, "budget": budget, "triangles": triangles,
                "source": key.hexdigest(), "format": MARKER,
                "digests": {p.relative_to(out).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                            for p in out.rglob("*") if p.is_file()}
            })
            out.rename(dest)
    meta = json.loads((dest/"WLG-Bridge.json").read_text(encoding="utf-8"))
    expected = {"WLG.nvforest", "Height.exr", "Zones.png", "Canopy.png", "Snow.png",
                wlg_scatter.FILENAME, *("WLG-Plants/"+k for k in wlg_biome.output_names())}
    if (meta["source"] != key.hexdigest() or meta["format"] != MARKER
            or not math.isfinite(meta["y0"]) or meta["budget"] != budget
            or set(meta["digests"]) != expected or any(
                hashlib.sha256((dest/name).read_bytes()).hexdigest() != meta["digests"][name]
                for name in expected)):
        raise ValueError(f"Damaged WLG native scene. Move {dest} aside and rebuild")
    return dest/"WLG.nvforest"


def _replace(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"NVIDIA source anchor mismatch: {old[:75]}")
    return text.replace(old, new)


def _body(text, signature, code):
    """Replace a whole top-level function body in the pinned NVIDIA sources."""
    start = text.index(signature)
    begin = text.index("\n{\n", start) + 3
    return text[:begin] + code.strip("\n") + text[text.index("\n}", begin):]


def _generator(text):
    # Reuse the pinned scene-reader anchors, retaining the upstream PTLAS
    # cell assignment, asset cache, sorting, geometry bake and LOD pipeline.
    for old, new in wlg_scatter._edits():
        text = _replace(text, old, new)
    text = text.replace("WLGPTLAS_POSITION_V1", MARKER)
    text = _replace(text, "if(!readWlgPositions(info, *forest, wlgPositions))",
                    "if(!readWlgPositions(info, *forest, wlgPositions) || wlgPositions.empty())")
    text = _replace(text, "  glm::vec2 xz;\n};", """  glm::vec2 xz;
  float elevation, sx, sy, sz, yaw;
};""")
    text = _replace(text, "    char first = 0, second = 0;", """    char first = 0, second = 0, c, d, e, f, g;""")
    text = _replace(text, ">> second >> p.xz.y) ||", """>> second >> p.xz.y >> c >> p.elevation
                                   >> d >> p.sx >> e >> p.sy >> f >> p.sz >> g >> p.yaw) ||
       c != ',' || d != ',' || e != ',' || f != ',' || g != ',' ||
       !(std::abs(p.elevation) < 1.e4f) || !std::isfinite(p.yaw) ||
       !(p.sx > 0 && p.sy > 0 && p.sz > 0 && p.sx <= 16 && p.sy <= 16 && p.sz <= 16) ||""")
    text = _replace(text, "      auto& encoded = forest->plants.back();", """      auto& encoded = forest->plants.back();
      encoded.wlgX = p.xz.x;
      encoded.wlgY = p.xz.y;
      encoded.wlgZ = p.elevation;
      encoded.wlgYaw = p.yaw;
      encoded.wlgSx = p.sx;
      encoded.wlgSy = p.sy;
      encoded.wlgSz = p.sz;""")
    text = text.replace("(species and XZ)", "(full world transforms)")
    text = _body(text, "glm::vec2 getPlantWorldPositionXZ(const PlantInstance& plant, const Forest& forest)",
                 "  return glm::vec2(plant.wlgX, plant.wlgY);")
    # CPU group OMM baking applies the SpeedTree axis swap separately. The
    # positive UE yaw around +Z maps to a negative GLM rotation about +Y.
    return _body(text, "glm::mat4 reconstructPlantTransform(const PlantInstance&       plant,", """
  glm::mat4 t = glm::translate(glm::mat4(1.f), glm::vec3(plant.wlgX, plant.wlgZ, plant.wlgY));
  t = glm::rotate(t, -plant.wlgYaw, glm::vec3(0.f, 1.f, 0.f));
  return glm::scale(t, glm::vec3(plant.wlgSx, plant.wlgSz, plant.wlgSy));""")


# 8 bytes of NVIDIA group/index data then eight scalar floats. Using scalars
# keeps the ByteAddressBuffer and native records aligned on both compilers.
_FIELDS = ("wlgX", "wlgY", "wlgZ", "wlgYaw", "wlgSx", "wlgSy", "wlgSz", "wlgPad")
_RECORD = "  float " + ", ".join(_FIELDS) + ";\n"


def _host(text):
    text = _replace(text, "#define FOREST_ASSET_CACHE_VERSION 53", "#define FOREST_ASSET_CACHE_VERSION 5302")
    text = _replace(text, "#define FOREST_LAYOUT_CACHE_VERSION 10", "#define FOREST_LAYOUT_CACHE_VERSION 1002")
    text = _replace(text, "  // The asset cache stores Forest::plants", _RECORD +
                    "  // The asset cache stores Forest::plants")
    text = _replace(text, 'sizeof(PlantInstance) == 8, "PlantInstance must stay 8 bytes on disk"',
                    'sizeof(PlantInstance) == 40, "WLG plant record mismatch"')
    text = _replace(text, "    ar(groupId, uniquePlantIndex, localCoordX, localCoordZ);",
                    "    ar(groupId, uniquePlantIndex, localCoordX, localCoordZ, "+", ".join(_FIELDS)+");")
    return _body(text, "inline glm::vec2 getPlantWorldPositionXZ(const PlantInstance& plant, const Group& group)",
                 "  return glm::vec2(plant.wlgX, plant.wlgY);")


def _upload(text):
    # UE draws the ground. Keep far trees as PTLAS group geometry, never
    # flatten young trees into the hidden NVIDIA terrain height map.
    text = _replace(text, "    if(group.numPlants > forest_shaderio::MAX_HEIGHTMAP_BAKE_GROUP_PLANTS)",
                    """    group.flags |= forest_shaderio::GROUP_FLAG_DISABLE_HEIGHTMAP;
    if(group.numPlants > forest_shaderio::MAX_HEIGHTMAP_BAKE_GROUP_PLANTS)""")
    anchor = "    setPlantUniqueIndex(ctx.plants[i], plantUniqueIndex);"
    return _replace(text, anchor, anchor + "\n" + "\n".join(
        f"    ctx.plants[i].{key} = m_forest->plants[i].{key};" for key in _FIELDS[:-1])
        + "\n    ctx.plants[i].wlgPad = 0.f;")


def _plant(text):
    anchor = "  uint32_t singleInstanceIndex_uniquePlantIndex;\n"
    text = _replace(text, anchor, anchor + _RECORD)
    text = _replace(text, 'sizeof(Plant) == 8, "Plant layout");',
                    'sizeof(Plant) == 40 && offsetof(Plant, wlgX) == 8 && offsetof(Plant, wlgSz) == 32, "Plant layout");')
    text = _body(text, "vec3 getWorldspacePlantPosition(Plant t, uint32_t plantIndex)",
                 "  return vec3(t.wlgX, t.wlgZ, t.wlgY);")
    text = _body(text, "mat3x4 getPlantTransform(Plant t, uint32_t plantIndex)", """
  float c = cos(t.wlgYaw);
  float s = sin(t.wlgYaw);
  return mat3x4Cols(vec4(c * t.wlgSx, -s * t.wlgSy, 0, t.wlgX),
                    vec4(0, 0, t.wlgSz, t.wlgZ),
                    vec4(s * t.wlgSx, c * t.wlgSy, 0, t.wlgY));""")
    for kind, sign in (("Min", "-"), ("Max", "+")):
        text = _body(text, f"vec3 getPlantAabb{kind}(Plant t, uint32_t plantIndex)", """
  UniquePlant source = SHIO_LOAD(UniquePlantBuffer, GET_PARAMS().uniquePlants, getPlantUniqueIndex(t));
  vec3 center = 0.5f * (source.aabbMax + source.aabbMin);
  vec3 extent = 0.5f * (source.aabbMax - source.aabbMin);
  mat3x4 m = getPlantTransform(t, plantIndex);
  vec4 v = vec4(center, 1.0f);
  vec3 p = vec3(dot(m.c[0], v), dot(m.c[1], v), dot(m.c[2], v));
  vec3 r = vec3(dot(abs(m.c[0].xyz), extent), dot(abs(m.c[1].xyz), extent), dot(abs(m.c[2].xyz), extent));
  return p """ + sign + " r;")
    return text


def _raygen(text):
    # Bit 6 is reserved for WLG forest instances. Only the primary ray uses
    # this mask. Keep terrain in the scene for lighting, GI and shadows.
    text = _replace(text, "rtCullMaskPrimary(),          // cullMask", "0x40u,                        // WLG primary")
    text = _replace(text, "static float g_primaryHitDistance = 0.0;",
                    "static float g_primaryHitDistance = 0.0;\nstatic float wlgDistance = 0.0f;")
    text = _replace(text, "  writeMousePick(payload.hitState);", """  wlgDistance = (payload.hitState.instanceId == MISS_INSTANCE_ID) ? 0.0f : payload.hitState.hitT;
  writeMousePick(payload.hitState);""")
    text = _replace(text, "const vec2 jitteredPixel = pixelCenter + pixelOffset;",
                    "const vec2 jitteredPixel = pixelCenter;")
    return _replace(text, "vec4(result, alpha));",
                    "vec4(wlgDistance > 0.0f ? result : vec3(0,0,0), wlgDistance));")


def _mask(text):
    return _replace(text, "#define RT_INSTANCE_MASK_DEFAULT 0x7Fu", "#define RT_INSTANCE_MASK_DEFAULT 0x3Fu")


def _terrain(text):
    return _replace(text, "enabled ? 0xFFu : 0x0u;", "enabled ? 0xBFu : 0x0u;")


PATCHES = {
    "src/forest/forest_generator.hpp": (_host, "ef84dfe050a0637e2b236eac699f2d7cc5be55c051ccdcc29c5e6c36bf71d3a0"),
    "src/forest/forest_generator.cpp": (_generator, "b6732e90e15da25f89258bf9c4ada55641bc944a1be3a683c74db27f5db8e686"),
    "src/forest/forest_dx12_init.cpp": (_upload, "8f12c7f7d569889a552e2fbad5ed4b3b428deee11f0988cfdcbee0bd6ae3735c"),
    "shaders/forest/forest_shaderio.h": (_plant, "2f4b60dd382be5a5d03225274e183b5c697595a2c2aa96abaf43ca2d1f8512b9"),
    "shaders/renderer/raytrace_beauty_gi.rgen.hlsl": (_raygen, "38d2de0a4c3e9dbab77c9d00e47dd0ea3a8ebb4e5568193b01e6fed252b5a4ce"),
    "shaders/renderer/raytrace_cull_mask.h": (_mask, "6b9e55a5f5080173dfd866518642476f67eb806a8e143b1c5e2cdbee45b4f489"),
    "shaders/terrain/terrain_write_instances.comp.hlsl": (_terrain, "a3644e12a11ad79f19c61c8e69c77234affaf18d2f5c3dc208364b36b7c34cad"),
}


def patch(root: Path):
    root = Path(root).resolve(strict=True)
    if (root/".git").exists():
        raise ValueError("Use a disposable NVIDIA source copy, outside a Git working tree")
    ready = {}
    for rel, (edit, expected) in PATCHES.items():
        p = root/rel
        if p.resolve(strict=True) != p or not p.is_file():
            raise ValueError("Unexpected NVIDIA source path: " + rel)
        raw = p.read_bytes()
        lf = raw.replace(b"\r\n", b"\n")
        if hashlib.sha256(lf).hexdigest() != expected:
            raise ValueError("Mismatched NVIDIA source: " + rel)
        result = edit(lf.decode("utf8")).encode("utf8")
        ready[p] = result.replace(b"\n", b"\r\n") if raw != lf else result
    for p, data in ready.items():
        # A local build may use hard links to immutable vendor files.
        with tempfile.NamedTemporaryFile(dir=p.parent, delete=False) as out:
            path = Path(out.name)
            out.write(data)
        try:
            path.replace(p)
        finally:
            path.unlink(missing_ok=True)
