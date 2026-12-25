"""Reversible WLG importer for NVIDIA dx12_forest_ray_tracing 86e32b7.

The patch is applied only during the Windows build. The template is our own
code. The original source must match the pinned version, even on restore.
"""
import hashlib
import math
import mmap
import os
from pathlib import Path
import tempfile

_SOURCE = Path("src/forest/forest_generator.cpp")
_DIGEST = "b6732e90e15da25f89258bf9c4ada55641bc944a1be3a683c74db27f5db8e686"
_IMPL = Path(__file__).with_suffix(".inl")
_MARKER = "WLGPTLAS_POSITION_V1"
FILENAME = "WLG-Positions.csv"
# Sorted by the same XML filenames as readWlgPositions and the NVIDIA loader.
_INDEX = {"FirA": 0, "FirB": 0, "FirDistant": 0, "PineA": 1, "PineB": 1,
          "PineDistant": 1, "YoungFir": 2, "D_Sapling": 2}


def source_paths():
    return [Path(__file__), _IMPL]


def has_importer(exe):
    """Distinguish our importer from an unmodified renderer, not binary trust."""
    exe = Path(exe)
    if not exe.is_file() or not exe.stat().st_size:
        return False
    with exe.open("rb") as stream, mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ) as data:
        return data.find(_MARKER.encode("ascii")) >= 0


def export(world, scene_dir):
    """Emit positions in source order. The sample defers Y elevation to its own terrain."""
    width, depth = world.get("size", (384, 320))
    rows = []
    for tree in world["objects"]:
        species = _INDEX.get(tree["mesh"])
        if species is None:
            continue
        x, z, _ = tree["p"]
        if not (math.isfinite(x) and math.isfinite(z) and abs(x) < width/2 and abs(z) < depth/2):
            raise ValueError(f"WLG tree outside the terrain: {(x, z)}")
        rows.append(f"{species},{x:.9g},{z:.9g}\n")
    if not 0 < len(rows) <= 1_000_000:
        raise ValueError(f"Unexpected WLG tree count: {len(rows)}")
    data = f"{_MARKER},{len(rows)}\n" + "".join(rows)
    (Path(scene_dir)/FILENAME).write_bytes(data.encode("ascii"))
    return len(rows)


def _edits():
    # Keep NVIDIA's own group construction, sorting, OMM and PTLAS pipeline.
    # Neither read nor overwrite its *procedural* layout cache in sidecar mode.
    header = "#include <fstream>\n"
    step = "// ---- Step 3: layout cache miss / procedural scatter"
    targets = "  computeTargetPlantCounts(info, targetPlantCountPerType, totalPlantCount);"
    grid = "  glm::uvec2 groupGridResolution = info.plantGroupsPerAxis;"
    return [
        (header, header + "#include <locale>\n#include <sstream>\n"),
        (step, _IMPL.read_text(encoding="utf-8").rstrip() + "\n\n" + step),
        ("  if(info.enableCaching && loadForestLayoutCache(info, forest))",
         """  std::vector<WlgPlacement> wlgPositions;
  if(!readWlgPositions(info, *forest, wlgPositions))
  {
    LOGE("WLG: invalid WLG-Positions.csv or unexpected WLG biome. Re-export the scene.\\n");
    return false;
  }
  if(wlgPositions.empty() && info.enableCaching && loadForestLayoutCache(info, forest))"""),
        (targets, """  if(wlgPositions.empty())
  {
  """ + targets + """
  }
  else
  {
    totalPlantCount = uint32_t(wlgPositions.size());
    for(const auto& p : wlgPositions)
      ++targetPlantCountPerType[forest->uniquePlants[p.index].type];
  }"""),
        (grid, grid + """
  if(!wlgPositions.empty())
  {
    groupGridResolution = glm::uvec2(wlgCellCount(forest->size.x), wlgCellCount(forest->size.y));
    forest->createInfo.plantGroupsPerAxis = groupGridResolution;
  }"""),
        ("  const std::array<uint32_t, ePlantTypeCount> plantedCounts = runScatterLoop(ctx, totalPlantCount);",
         """  std::array<uint32_t, ePlantTypeCount> plantedCounts{};
  if(wlgPositions.empty())
    plantedCounts = runScatterLoop(ctx, totalPlantCount);
  else
  {
    for(const auto& p : wlgPositions)
    {
      commitPlantInstanceXZ(ctx, forest->uniquePlants[p.index].type, p.index, p.xz, plantedCounts);
      auto& encoded = forest->plants.back();
      encoded.localCoordX = wlgSnapCoordinate(encoded.localCoordX);
      encoded.localCoordZ = wlgSnapCoordinate(encoded.localCoordZ);
    }
    LOGI("WLGPTLAS_POSITION_V1: imported %zu WLG trees (species and XZ)\\n", wlgPositions.size());
  }"""),
        ("  if(info.enableCaching && info.terrain->cacheable && forest->cacheable && densityMapsRead)",
         "  if(wlgPositions.empty() && info.enableCaching && info.terrain->cacheable && forest->cacheable && densityMapsRead)"),
    ]


def _replace(source_root, enable):
    root = Path(source_root).resolve(strict=True)
    file = root/_SOURCE
    if file.resolve(strict=True) != file or file.is_symlink():
        raise ValueError("Unexpected NVIDIA generator path.")
    raw = file.read_bytes()
    newline = b"\r\n" if b"\r\n" in raw else b"\n"
    body = raw.replace(b"\r\n", b"\n")
    if body.replace(b"\n", newline) != raw:
        raise ValueError("Mixed line endings in NVIDIA generator.")
    text = body.decode("utf-8")
    edits = _edits()
    if _MARKER in text:
        for old, new in reversed(edits):
            if text.count(new) != 1:
                raise ValueError("Existing NVIDIA overlay has local edits. No file changed.")
            text = text.replace(new, old)
    if hashlib.sha256(text.encode("utf-8")).hexdigest() != _DIGEST:
        raise ValueError("NVIDIA generator differs from pinned 86e32b7. No file changed.")
    if enable:
        for old, new in edits:
            if text.count(old) != 1:
                raise ValueError("Missing or repeated NVIDIA source anchor.")
            text = text.replace(old, new)
    result = text.encode("utf-8").replace(b"\n", newline)
    if result == raw:
        return
    with tempfile.NamedTemporaryFile(dir=file.parent, delete=False) as f:
        temp = Path(f.name)
    try:
        temp.write_bytes(result)
        temp.chmod(file.stat().st_mode & 0o777)
        if file.read_bytes() != raw:
            raise ValueError("NVIDIA source changed during update. No file changed.")
        os.replace(temp, file)
    finally:
        temp.unlink(missing_ok=True)


def install(source_root):
    _replace(source_root, True)


def restore(source_root):
    _replace(source_root, False)
