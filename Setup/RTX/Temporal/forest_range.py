"""Stabilize the staged DXR forest without growing the PTLAS or changing the UE ABI."""
from pathlib import Path
import tempfile


_SESSION = """
  uint32_t rangeFrame = 0, rangeDrops = 0;
  bool rangeWarned = false;

  void configureRange()
  {
    // Called after the scene config (including the mode 9 lighting preset).
    const char* setting = std::getenv("WLG_FOREST_RANGE");
    const std::string mode = setting ? setting : "";
    const bool stable = mode != "0";
    const bool extended = mode == "1";
    const char* profile = extended ? "extended" : (stable ? "balanced" : "legacy");
    const bool invalid = !mode.empty() && stable && !extended;
    auto& info = renderer.m_forestInstanceWriteInfo;
    const auto& forest = renderer.m_forest;
    uint64_t coarseNodes = 0;
    bool complete = true;
    for(const auto& plant : forest.plants)
    {
      const auto count = forest.uniquePlants.at(plant.uniquePlantIndex).lods.back().elementIndices.size();
      complete = complete && count != 0;
      coarseNodes += count;
    }
    // The last LOD count cannot bound the cost of the intermediate levels.
    // Keep baked groups and the configured offscreen bias unless explicitly
    // opting into extended range. Both stable modes use LOD hysteresis.
    const bool individual = extended && complete && coarseNodes <= 12500u
        && coarseNodes <= forest.estimatedMaxInstanceCount / 8u;
    info.wlgRangeFlags = (stable ? 1u : 0u) | (individual ? 2u : 0u);
    if(extended)
      info.outOfFrustumDistanceMultiplier = std::min(info.outOfFrustumDistanceMultiplier, 3.f);
    log(("WLG_RANGE stable=" + std::to_string(int(stable)) + " individual=" + std::to_string(int(individual))
        + " profile=" + profile + (invalid ? " invalidSetting=1" : "")
        + " coarseNodes=" + std::to_string(coarseNodes) + " capacity=" + std::to_string(forest.estimatedMaxInstanceCount)
        + " offscreen=" + std::to_string(info.outOfFrustumDistanceMultiplier)).c_str());
  }

  void reportRange()
  {
    // Use the sample's existing delayed counters. No extra GPU synchronization.
    const auto& trees = renderer.m_forestDx12;
    const bool dropped = trees.instanceBudgetExceeded();
    ++rangeFrame;
    if(dropped) ++rangeDrops;
    if(rangeFrame == 8u || rangeFrame % 300u == 0u || (dropped && !rangeWarned))
    {
      log(("WLG_RANGE frame=" + std::to_string(rangeFrame)
          + " instances=" + std::to_string(trees.getCurrentInstanceCount())
          + " occupancy=" + std::to_string(trees.getItemOccupancy())
          + " throttle=" + std::to_string(trees.getLodBudgetThrottle())
          + " budgetExceededFrames=" + std::to_string(rangeDrops)).c_str());
      rangeWarned = rangeWarned || dropped;
      rangeDrops = 0;
    }
  }
"""

_GROUP_DISTANCE = """    // For merged cells, scatter their switch points
    // and keep the current representation while crossing back over the edge.
    float wlgGroupStart = group.startDistance;
    if((GET_PARAMS().wlgRangeFlags & 3u) == 1u)
    {
      float variation = float((groupIndex * 2654435761u) >> 16u) / 65535.f;
      float band = oldState == GROUP_STATE_GEOMETRY ? 0.96f : 1.04f;
      wlgGroupStart *= (0.95f + 0.10f * variation) * band;
    }
"""

_GROUP = """  // Keep the existing group records and PTLAS partitions. In extended mode on small maps
  // leave the last per-tree LOD in place instead of replacing a whole cell at once.
  if((GET_PARAMS().wlgRangeFlags & 2u) != 0u)
    useGroup = false;

"""

_LOD = """      // Spread transitions across nearby plants without frame noise. Use
      // the previous resident LOD as a Schmitt trigger near each boundary.
      // Keep the actual distance for wind, animation and frustum decisions.
      const bool wlgStable = (GET_PARAMS().wlgRangeFlags & 1u) != 0u;
      const float wlgSpread = wlgStable ? 0.95f + float((plantIndex * 2654435761u) >> 16u) * (0.10f / 65535.f) : 1.f;
      const bool wlgHistory = wlgStable && currentRenderLod < RENDER_PLANT_LOD_COUNT;
      while(selectedLod < RENDER_PLANT_LOD_COUNT - 1)
      {
        const float wlgBand = wlgHistory ? (selectedLod < currentRenderLod ? 0.96f : 1.04f) : 1.f;
        if(distance <= endDistance * wlgSpread * wlgBand)
          break;"""


def patch(plugin, vendor):
    plugin, vendor = Path(plugin).resolve(strict=True), Path(vendor).resolve(strict=True)
    project = vendor.parents[1]
    if (project.name != "TemporalForest" or vendor != project / "External/NVIDIA"
            or plugin != project / "Plugins/WLGNativeForest"
            or (vendor / ".git").exists() or not (vendor / ".wlg-native-source").is_file()):
        raise ValueError("Forest range requires the staged TemporalForest renderer")

    pending = {}

    def change(name, *edits):
        path = vendor / name
        if path.resolve(strict=True) != path:
            raise ValueError(f"Redirected range input {path}")
        source = path.read_text(encoding="utf-8")
        if "wlgRangeFlags" in source:
            raise ValueError(f"Already patched range input {path}")
        for before, after in edits:
            if source.count(before) != 1:
                raise ValueError(f"Unexpected range input {path}: {before[:76]}")
            source = source.replace(before, after)
        pending[path] = source

    def append(before, suffix):
        return before, before + suffix

    change("src/WLGRenderer.cpp",
           append("#include <cmath>", "\n#include <cstdlib>"),
           append("  Clock::time_point previous{};", "\n" + _SESSION),
           append("    config->applyPostInitSections(element);", "\n    configureRange();"),
           ("    const auto& accel = renderer.accelerationStructures();",
            "    reportRange();\n    const auto& accel = renderer.accelerationStructures();"))
    change("src/forest/forest_dx12.hpp",
           append("    float   outOfFrustumDistanceMultiplier{8.f};", "\n    uint32_t wlgRangeFlags = 0;"))
    # Reuse a 32-bit padding word in the shared scalar layout. No offsets change.
    change("shaders/forest/forest_shaderio.h",
           ("  float    outOfFrustumDistanceMultiplier;\n  uint32_t pad0;",
            "  float    outOfFrustumDistanceMultiplier;\n  uint32_t wlgRangeFlags;"))
    change("src/forest/forest_dx12_write_instances.cpp",
           append("  shaderParams.outOfFrustumDistanceMultiplier = info.outOfFrustumDistanceMultiplier;",
                  "\n  shaderParams.wlgRangeFlags = info.wlgRangeFlags;"))
    group = "  uint32_t newState = useStamp ? GROUP_STATE_HEIGHTMAP"
    mark = "    // Only use groups if there's baked group geometry."
    change("shaders/forest/forest_2_update_groups.comp.hlsl", (mark, _GROUP_DISTANCE + mark),
           ("(distance > group.startDistance)", "(distance > wlgGroupStart)"),
           ("(outOfFrustumDistance > group.startDistance)", "(outOfFrustumDistance > wlgGroupStart)"),
           (group, _GROUP + group))
    change("shaders/forest/forest_3_register_plants.comp.hlsl",
           ("      while(selectedLod < RENDER_PLANT_LOD_COUNT - 1 && distance > endDistance)\n      {", _LOD))
    for path, source in pending.items():
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as out:
            staged = Path(out.name)
            out.write(source.encode("utf-8"))
        try:
            staged.replace(path)
        finally:
            staged.unlink(missing_ok=True)
