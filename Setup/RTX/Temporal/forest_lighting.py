"""Install WLG direct lighting in the staged Temporal renderer, never the source tree."""
from pathlib import Path
import tempfile

from temporal_patch import edit

SHADER = Path(__file__).with_name("WLGForestLighting.hlsli")

# FrameInfo is addressed through the existing per-frame GPU buffer. Keep the
# original prefix (and the DXR root signature) intact. Arrays have vec4 stride.
_FIELDS = """
  vec4 wlgMoon;
  vec4 wlgMoonColor;
  vec4 wlgSky;
  vec4 wlgLamp[8];
  vec4 wlgLampColor[8];"""

_UPLOAD = """
  const auto& wlgLight = wlg_host::lighting;
  const auto wlgVector = [](const float* v) { return glm::vec4(v[0], v[1], v[2], v[3]); };
  m_finfo.wlgMoon      = wlgVector(wlgLight.moon);
  m_finfo.wlgMoonColor = wlgVector(wlgLight.moonColor);
  m_finfo.wlgSky       = wlgVector(wlgLight.sky);
  for(uint32_t i = 0; i < 8; ++i)
  {
    m_finfo.wlgLamp[i]      = wlgVector(wlgLight.lamp[i]);
    m_finfo.wlgLampColor[i] = wlgVector(wlgLight.lampColor[i]);
  }"""

# wlg_biome.material exports TaigaSnow as the sole untextured, cool-tinted
# single-sided slot. SpeedTree maps all single-sided slots to eMaterialBark.
# Label this one before upload, preserving bark flags for the legacy path.
# This works on a warm forest cache too, without changing its on-disk schema.
# GLM can expose only XYZW in the Win64 host. RGB maps to XYZ in that order.
_TAG = """
      {
        const auto& tint = material.material.pbrBaseColorFactor;
        if(material.material.pbrBaseColorTexture.index < 0 && tint.z > tint.y && tint.y > tint.x)
          flags |= scene_shaderio::MATERIAL_FLAG_WLG_SNOW;
      }"""

_SHADE = """  // Only WLG's primary forest pass. Leave stock path tracing and mode 0 intact.
  if(isPrimaryHit && (pc.lightingFlags & LIGHTING_FLAG_PRIMARY_ONLY_NO_SHADOWS) != 0u
     && FRAME_INFO.wlgMoon.w > 0.5f && (hit.surfaceFlags & HIT_FLAG_TERRAIN) == 0u)
  {
    Scene wlgScene = SHIO_FIELD_LOAD(SceneBuffer, pc.scene);
    // OMM lookup can return ~0u on missing sparse records. Do not classify
    // those hits using material slot zero or shade them with the sample sky.
    uint32_t wlgFlags = sceneMaterialIndexValid(wlgScene, hit.materialIndex)
                      ? loadSceneMaterialFlagsSafe(wlgScene, hit.materialIndex) : 0u;
    bool wlgFoliage = wlgFlags == 0u || (wlgFlags & (MATERIAL_FLAG_LEAF | MATERIAL_FLAG_NEEDLE)) != 0u;
    bool wlgSnow = (wlgFlags & MATERIAL_FLAG_WLG_SNOW) != 0u;
    vec3 wlgAlbedo = wlgFlags == 0u ? vec3(0.048f, 0.087f, 0.057f) : vec3(mat.baseColor);
    return wlgForestLighting(P, V, Ns, vec3(hit.nrm), wlgAlbedo,
                             hit.hitT * rtPixelAngle(), wlgFoliage, wlgSnow);
  }
"""

_ATMOSPHERE = """
  // UE already applies aerial perspective and fog to the composited depth.
  // Keep the guide state and hit distance, but do not add a second sky here.
  if(primaryOnlyNoShadows && FRAME_INFO.wlgMoon.w > 0.5f && wlgDistance > 0.0f)
    return clamp(radiance, vec3(0.0f, 0.0f, 0.0f), vec3(12.0f, 12.0f, 12.0f));"""


def patch(plugin, vendor):
    plugin, vendor = Path(plugin).resolve(strict=True), Path(vendor).resolve(strict=True)
    project = vendor.parents[1]
    if (project.name != "TemporalForest" or vendor != project / "External/NVIDIA"
            or plugin != project / "Plugins/WLGNativeForest"
            or (vendor / ".git").exists() or not (vendor / ".wlg-native-source").is_file()):
        raise ValueError("Forest lighting requires the staged TemporalForest renderer")

    outputs = {}

    def change(name, *edits):
        path = vendor / name
        if path.resolve(strict=True) != path:
            raise ValueError(f"Unexpected linked renderer input {path}")
        body = path.read_text(encoding="utf-8")
        for before, after in edits:
            body = edit(body, before, after)
        outputs[path] = body

    def append(anchor, suffix):
        return anchor, anchor + suffix

    change("src/WLGHostPaths.hpp",
           append('#include "WLGTemporalLens.h"', '\n#include "WLGForestLight.h"'),
           append("inline thread_local WLGTemporalLens lens{};", "\ninline thread_local WLGForestLight lighting{};"))
    change("src/WLGRenderer.cpp",
           append("    wlg_host::lens = view.lens;", "\n    wlg_host::lighting = view.lighting;"))
    change("src/renderer/renderer.cpp",
           append("  m_finfo.deltaTimeMs = animationAdvances() ? static_cast<float>(m_deltaTimeMs) : 0.0f;", _UPLOAD))
    change("shaders/renderer/render_shaderio.h",
           append("  float deltaTimeMs;", _FIELDS),
           ("static_assert(sizeof(FrameInfo) == 496,", """static_assert(offsetof(FrameInfo, wlgMoon) == 496 && offsetof(FrameInfo, wlgLampColor) == 672,
              "WLG FrameInfo lighting offsets");
static_assert(sizeof(FrameInfo) == 800,"""))
    change("tests/shaders/headers_shared.comp.hlsl", ("sizeof(FrameInfo) == 496", "sizeof(FrameInfo) == 800"))
    change("tests/dx12_backend_test.cpp", ("sizeof(render_shaderio::FrameInfo) == 496",
                                         "sizeof(render_shaderio::FrameInfo) == 800"))
    change("shaders/scene/scene_shaderio.h",
           append("static const uint32_t MATERIAL_FLAG_BARK   = 0x1u << 2;",
                  "\nstatic const uint32_t MATERIAL_FLAG_WLG_SNOW = 0x1u << 3;"))
    change("src/forest/forest_dx12_init.cpp",
           append("      flags |= scene_shaderio::MATERIAL_FLAG_BARK;", _TAG))
    # NVIDIA's CMake validation target tracks shader includes ending in .h.
    header = vendor / "shaders/renderer" / SHADER.with_suffix(".h").name
    if header.resolve() != header or header.exists() or header.is_symlink():
        raise ValueError(f"Unexpected existing or redirected shader {header}")
    outputs[header] = SHADER.read_text(encoding="utf-8")
    mark = "// Computes direct lighting using next event estimation (NEE)."
    start = "  bool       twoSidedFoliage = isTwoSidedFoliageMaterial(hit.materialIndex);"
    change("shaders/renderer/raytrace_beauty_gi.rgen.hlsl",
           (mark, f'#include "renderer/{header.name}"\n\n' + mark), (start, _SHADE + start),
           append("  g_primaryAtmosphereDistance = primaryHitDistance;", _ATMOSPHERE))

    # Validate all anchors before replacing any staged file. Replace rather than
    # editing in place, so accidental hard links cannot modify the clean sample.
    for path, body in outputs.items():
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as out:
            staged = Path(out.name)
            out.write(body.encode("utf-8"))
        try:
            staged.replace(path)
        finally:
            staged.unlink(missing_ok=True)
