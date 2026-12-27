"""Use the playing UE view's near plane before NVIDIA chooses the first hit."""
from pathlib import Path
import tempfile


_UE = """        // Reversed Z: 1 = P22 + P32 / forwardCm, including finite far projections.
        if (!(P.M[2][2] <= 0.0 && P.M[3][2] > 0.0))
        {
            Fail(TEXT("Expected a reversed-Z perspective camera"));
            return;
        }
        Frame.nearClipM = float(0.01 * P.M[3][2] / (1.0 - P.M[2][2]));
        if (!FMath::IsFinite(Frame.nearClipM) || Frame.nearClipM <= 0.f)
        {
            Fail(TEXT("Invalid forest camera near plane"));
            return;
        }
        if (!Started)
        {
            UE_LOG(LogWLGForest, Display, TEXT("WLG_NEAR UE near plane %.4f cm"), Frame.nearClipM * 100.f);
        }"""


_DXR = """    // makeCameraRay derives each ray's TMin from the inverse projection.
    // Clip BEFORE first hit: discarding a branch in WLGResolve loses every
    // tree behind it. Leave one FP16 ulp for rounding the hit distance.
    const float nearM = view.nearClipM * (1.f + 1.f / 1024.f);
    // Keep the sample's 100 km far plane unless a very small custom near
    // plane would round farH.w to zero in the FP32 inverse projection.
    const float farM = std::min(100000.f, nearM * 4194304.f);
    require(std::isfinite(nearM) && nearM > 0.f && nearM < farM, "Invalid UE clip planes");
    const auto clip = g_cameraManip->getClipPlanes();
    if(float(clip.x) != nearM || float(clip.y) != farM)
      g_cameraManip->setClipPlanes(glm::vec2(nearM, farM));"""


def patch(plugin, vendor):
    plugin, vendor = Path(plugin).resolve(strict=True), Path(vendor).resolve(strict=True)
    project = plugin.parents[1]
    if (project.name != "TemporalForest" or plugin != project / "Plugins/WLGNativeForest"
            or vendor != project / "External/NVIDIA" or (vendor / ".git").exists()
            or not (vendor / ".wlg-native-source").is_file()):
        raise ValueError("Camera patch requires a staged TemporalForest")
    edits = (
        (plugin / "Source/WLGNativeForest/Private/WLGNativeForest.cpp",
         "        Frame.height = uint32(Rect.Height());", _UE),
        (vendor / "src/WLGRenderer.cpp",
         "    g_cameraManip->setCamera(camera, true);", _DXR),
    )
    pending = {}
    for path, anchor, addition in edits:
        if path.resolve(strict=True) != path:
            raise ValueError(f"Redirected camera input {path}")
        source = path.read_text(encoding="utf-8")
        if source.count(anchor) != 1 or ".nearClipM" in source:
            raise ValueError(f"Unexpected or already patched camera input {path}")
        pending[path] = source.replace(anchor, anchor + "\n" + addition)
    for path, source in pending.items():
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as out:
            staged = Path(out.name)
            out.write(source.encode("utf-8"))
        try:
            staged.replace(path)
        finally:
            staged.unlink(missing_ok=True)
