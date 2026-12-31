"""Install the TSR bridge only into an isolated copy of the Native project."""
from pathlib import Path
import tempfile

HERE = Path(__file__).resolve().parent
LENS = HERE / "WLGTemporalLens.h"
WINTER = HERE.parents[2] / "Gameplay/Winter"
WINTER_HEADERS = ("WLGWords.h", "WLGSoundMix.h", "WLGRecordings.h", "WLGStormMusic.h", "WLGForestAudio.h", "WLGSettings.h", "WLGCursor.h", "WLGTitleScene.h", "WLGMenu.h",
                  "WLGGait.h", "WLGWalkView.h", "WLGContact.h", "WLGFootprints.h", "WLGWeather.h", "WLGWhiteout.h", "WLGLastDoor.h",
                  "WLGMillLock.h", "WLGPickView.h", "WLGPickAudio.h", "WLGPickShot.h", "WLGPickScene.h",
                  "WLGRaidBeat.h", "WLGRaidAudio.h", "WLGCitrus.h", "WLGRaidCast.h", "WLGRaid.h",
                  "WLGMill.h", "WLGEntrySet.h", "WLGPortalView.h", "WLGPrologue.h",
                  "WLGChatFilm.h", "WLGFireFilm.h", "WLGTelevision.h", "WLGStream.h", "WLGInspectFlour.h", "WLGFlourBag.h", "WLGLoft.h", "WLGCabinFire.h", "WLGCabin.h", "WLGCabinDoor.h", "WLGComputer.h", "WLGRetro.h", "WLGKnock.h", "WLGJuiceScene.h", "WLGJuiceAudio.h", "WLGLaundry.h", "WLGHands.h", "WLGFoley.h",
                  "WLGGlove.h", "WLGFlyingMitten.h", "WLGJarLabel.h", "WLGForestLimits.h", "WLGForestStops.h", "WLGFieldKit.h", "WLGFieldHUD.h", "WLGPlayerBody.h", "WLGRangerPose.h", "WLGRanger.h", "WLGCast.h",
                  "WLGHunt.h", "WLGHuntPanel.h", "WLGHuntScene.h", "WLGDuckFlock.h", "WLGRangerVoice.h",
                  "WLGDuckCall.h", "WLGDuckFriend.h",
                  "WLGDuckProp.h", "WLGDuckShot.h", "WLGSwarmCarry.h", "WLGIceHole.h", "WLGSledRun.h", "WLGSledScene.h",
                  "WLGBlizzard.h", "WLGIceRim.h", "WLGFrozenKey.h", "WLGKeyHelpers.h",
                  "WLGStormWalk.h", "WLGStormWalker.h", "WLGStormShot.h",
                  "WLGWaltz.h", "WLGHomeGuests.h", "WLGFirewood.h", "WLGHomeFinale.h",
                  "WLGTea.h", "WLGPets.h", "WLGLastLook.h", "WLGHoliday.h",
                  "WLGEntrance.h", "WLGRadioCheck.h", "WLGCabinLights.h", "WLGNoticeAd.h", "WLGSwarm.h", "WLGTrailShot.h", "WLGSnowDrift.h", "WLGSnowAngel.h", "WLGWinter.h")


def edit(text, before, after):
    if text.count(before) != 1:
        raise ValueError(f"Unexpected UE/NVIDIA sources at {before[:76]}")
    return text.replace(before, after)


def story_floor(source, *, legacy=False, old_room=False, old_speed=False, old_input=False, old_reset=False):
    """Keep the tagged finale inside the loft. Reproduce earlier guards for migration."""
    guard = b"if (bReset || At.Z < -300.0 ||"
    if source.count(guard) != 1:
        raise ValueError("Unexpected walk controller. Check the outdoor fall guard.")
    newline = b"\r\n" if b"\r\n" in source else b"\n"
    bounds = (
        b'        FMath::Abs(At.X) < 400.0 && FMath::Abs(At.Y) < 400.0 &&',
        b'        At.Z >= -6000.0 && At.Z <= -5680.0;',
    ) if old_room else (
        b'        At.X >= -500.0 && At.X <= 565.0 && FMath::Abs(At.Y) <= 450.0 &&',
        b'        At.Z >= -6000.0 && At.Z <= -5500.0;',
    )
    room = newline.join([
        b'const bool bStoryRoom = Walker->ActorHasTag(TEXT("WLG_FinaleRoom")) &&',
        *bounds,
        b'    if (bReset || (At.Z < -300.0 && !bStoryRoom) ||',
    ])
    updated = source.replace(guard, room)
    if not (legacy or old_room or old_speed):
        updated = updated.replace(b"constexpr float BriskSpeed = 300.0f;",
                                  b"constexpr float BriskSpeed = 380.0f;")
    if not (old_input or legacy or old_room):
        updated = updated.replace(
            b'if (WasInputKeyJustPressed(EKeys::Escape))',
            b'if (WasInputKeyJustPressed(EKeys::Escape) && !GetWorld()->GetMapName().EndsWith(TEXT("L_Story")))')
        updated = updated.replace(b'View.Yaw = FRotator::NormalizeAxis(View.Yaw + DX * 1.75);', newline.join((
            b'static auto* Speed = IConsoleManager::Get().FindConsoleVariable(TEXT("wlg.Look.Speed"));',
            b'        static auto* Flip = IConsoleManager::Get().FindConsoleVariable(TEXT("wlg.Look.Invert"));',
            b'        const double Scale = 1.75 * (Speed ? Speed->GetFloat() : 1.f);',
            b'        View.Yaw = FRotator::NormalizeAxis(View.Yaw + DX * Scale);')))
        updated = updated.replace(b'View.Pitch + DY * 1.75', b'View.Pitch + DY * Scale * (Flip && Flip->GetInt() ? -1. : 1.)')
    reset = b"const bool bReset = WasInputKeyJustPressed(EKeys::R);"
    if legacy or reset not in updated:
        return updated
    if not (old_reset or old_input or old_speed or old_room):
        # R belongs to inventory decisions only. Keep automatic fall recovery.
        return updated.replace(reset, b'constexpr bool bReset = false;')
    return updated.replace(reset, b'const bool bReset = !Walker->ActorHasTag(TEXT("WLG_Decision")) && '
                                  b'WasInputKeyJustPressed(EKeys::R);')


def _plugin(text):
    text = edit(text, '#include "SceneView.h"', '#include "SceneView.h"\n#include "SceneUtils.h"')
    text = edit(text, '        SHADER_PARAMETER(float, WLGExposure)',
                '        SHADER_PARAMETER(FVector2f, WLGShift)\n        SHADER_PARAMETER(float, WLGExposure)')
    text = edit(text, '        if (FMath::Abs(P.M[2][0]) > 1.e-5 || FMath::Abs(P.M[2][1]) > 1.e-5 ||',
                '''        const FVector2D Jitter = View.ViewMatrices.GetTemporalAAJitter();
        if (View.AntiAliasingMethod != AAM_TSR ||
            !WLGTemporal::SetLens(Frame.lens, Frame.width, Frame.height, P.M[0][0], P.M[1][1],
                                  P.M[2][0], P.M[2][1], Jitter.X, Jitter.Y) ||''')
    text = edit(text, "Unmatched projection. Use the native profile with FXAA",
                "Temporal forest requires TSR and a symmetric camera")
    text = edit(text, '    bool Started = false;', '    bool LoggedJitter = false;\n    bool Started = false;')
    return edit(text, '        Args->WLGHits = Hits;', '''        Args->WLGHits = Hits;
        Args->WLGShift = FVector2f(Frame.lens.shiftX, Frame.lens.shiftY);
        if (!LoggedJitter && (Frame.lens.shiftX != 0.f || Frame.lens.shiftY != 0.f))
        {
            UE_LOG(LogWLGForest, Display, TEXT("WLG_TEMPORAL abi=3 TSR=1 shiftNDC=%.9g,%.9g"),
                   Frame.lens.shiftX, Frame.lens.shiftY);
            LoggedJitter = true;
        }''')


def _play_in_editor(text):
    # Editor worlds and thumbnails stay in Nanite. Only one playing world
    # owns the offscreen renderer. Never hide actors in the edit world.
    text = edit(text, '#include "SceneUtils.h"',
                '#include "SceneUtils.h"\n#include "ProfilingDebugging/CpuProfilerTrace.h"')
    text = edit(text, 'class FWLGForestView final', '''static TAutoConsoleVariable<int32> CWLGEnabled(TEXT("wlg.Forest.Enabled"), 1,
    TEXT("Show NVIDIA trees during play (1) or return to UE Nanite (0)."));

class FWLGForestView final''')
    text = edit(text, '    bool Suppressed = false;', '''    bool Suppressed = false;
    std::atomic<bool> Drawing{true};''')
    text = edit(text, '        const bool UseNative = Verified.load() && !Failed.load() && Scanned.IsValid();',
                '''        const bool Requested = CWLGEnabled.GetValueOnGameThread() != 0;
        if (Drawing.exchange(Requested) != Requested)
            UE_LOG(LogWLGForest, Display, TEXT("WLG_DRAW enabled=%d"), int32(Requested));
        const bool UseNative = Requested && Verified.load() && !Failed.load() && Scanned.IsValid();''')
    text = edit(text, 'if (Failed.load() || !Supported(View)', 'if (!Drawing.load() || Failed.load() || !Supported(View)')
    text = edit(text, '        FTextureRHIRef Image = Platform.Render(Frame);',
                '''        FTextureRHIRef Image;
        {
            TRACE_CPUPROFILER_EVENT_SCOPE(WLG_NvidiaSubmitAndWait);
            Image = Platform.Render(Frame);
        }''')
    text = edit(text, '    bool IsActiveThisFrame_Internal(', '''    bool Matches(const UWorld* World) const
    {
        if (!World) return false;
        const FString Name = World->GetPackage()->GetName();
#if WITH_EDITOR
        if (World->WorldType == EWorldType::PIE)
            return World->GetNetMode() == NM_Standalone && UWorld::RemovePIEPrefix(Name) == Map;
#endif
        return World->WorldType == EWorldType::Game && Name == Map;
    }

    bool IsActiveThisFrame_Internal(''')
    text = edit(text, '''World && World->IsGameWorld() &&
            World->GetPackage()->GetName() == Map;''', 'Matches(World);')
    text = edit(text, 'if (!World || !World->HasBegunPlay() || World->GetPackage()->GetName() != Map) return;',
                '''if (!Matches(World) || !World->HasBegunPlay()) return;
        if (Scanned.IsValid() && Scanned.Get() != World) return;''')
    text = edit(text, '            Restore();\n            Trees.Reset();',
                '            Restore();\n            Trees.Reset();\n            Scanned = World;')
    text = edit(text, '            Scanned = World;\n            Target.store(Family.Scene);',
                '            Target.store(Family.Scene);')
    text = edit(text, '    void Shutdown()\n    {', '''    void CleanupWorld(UWorld* World, bool, bool)
    {
        if (!World || (Scanned.Get() != World && (!World->Scene || Target.load() != World->Scene))) return;
        // Shutdown drains outstanding commands and joins any bootstrap worker.
        // Reset render-thread state only after that fence, before the next PIE.
        Shutdown();
        Scanned.Reset();
        Trees.Reset();
        Verified.store(false);
        Frames = Composites = 0;
        Started = LoggedJitter = false;
        Failed.store(false);
        UE_LOG(LogWLGForest, Display, TEXT("WLG_SESSION_END"));
    }

    void Shutdown()
    {
        Target.store(nullptr);''')
    text = edit(text, '        FCoreDelegates::OnBeginFrame.AddRaw(',
                '''        FWorldDelegates::OnWorldCleanup.AddRaw(Extension.Get(), &FWLGForestView::CleanupWorld);
        FCoreDelegates::OnBeginFrame.AddRaw(''')
    return edit(text, '            FCoreDelegates::OnBeginFrame.RemoveAll(Extension.Get());',
                '''            FWorldDelegates::OnWorldCleanup.RemoveAll(Extension.Get());
            FCoreDelegates::OnBeginFrame.RemoveAll(Extension.Get());''')


def _normals(text):
    # The sample perturbs even a static surface using hashed hit positions
    # and pc.timeMs. For a stable TSR input retain the source mesh normal.
    start = '  // Coarse plant LODs get the normal-distribution correction below.'
    end = '  meshState.N     = f16vec3(hit.nrm);'
    if text.count(start) != 1:
        raise ValueError("Unexpected coarse foliage shader")
    a = text.index(start)
    b = text.index(end, a)
    if 'if(isCoarseFoliage)' not in text[a:b] or 'mod(pc.timeMs' not in text[a:b]:
        raise ValueError("Unexpected time-dependent normal correction")
    return text[:a] + '  // WLG TSR: retain the hit normal at every LOD.\n' + text[b:]


def _raster_range(text):
    # PIE comparison only. Keep close "Tips" culling, and avoid growing the
    # raster workload during DXR initialization or in a non-playing viewport.
    text = edit(text, 'class FWLGForestView final', '''static TAutoConsoleVariable<int32> CWLGFullRaster(TEXT("wlg.Forest.FullRaster"), 1,
    TEXT("In the PIE raster comparison keep distant crowns, retaining needle-tip culling."));

class FWLGForestView final''')
    text = edit(text, '                    Trees.Add(FTree{C, bool(C->bRenderInMainPass), bool(C->bRenderInDepthPass)});',
                '''                    FTree Tree{C, bool(C->bRenderInMainPass), bool(C->bRenderInDepthPass)};
                    if (!Tips)
                        if (auto* I = Cast<UInstancedStaticMeshComponent>(C))
                            I->GetCullDistances(Tree.StartCm, Tree.EndCm);
                    Trees.Add(Tree);''')
    text = edit(text, '        bool Main, Depth;', '''        bool Main, Depth;
        int32 StartCm = 0, EndCm = 0;''')
    text = edit(text, '    TArray<FTree> Trees;', '''    TArray<FTree> Trees;
    bool Extended = false;
    void SetFullRaster(bool Enable)
    {
        if (Extended == Enable) return;
        for (const FTree& T : Trees)
        {
            if (T.EndCm <= 0) continue;
            if (auto* I = Cast<UInstancedStaticMeshComponent>(T.Component.Get()))
                I->SetCullDistances(Enable ? 0 : T.StartCm, Enable ? 0 : T.EndCm);
        }
        Extended = Enable;
    }''')
    text = edit(text, '        if (UseNative == Suppressed) return;',
                '''        SetFullRaster(!Requested && Scanned.IsValid() && CWLGFullRaster.GetValueOnGameThread() != 0);
        if (UseNative == Suppressed) return;''')
    return edit(text, '        Lighting.Reset();', '        SetFullRaster(false);\n        Lighting.Reset();')


def _lighting_view(text):
    text = edit(text, 'DEFINE_LOG_CATEGORY(LogWLGForest);',
                'DEFINE_LOG_CATEGORY(LogWLGForest);\n#include "WLGLightingView.h"')
    text = edit(text, '    FWLGPlatform Platform;', '    FWLGWorldLighting Lighting;\n    FWLGPlatform Platform;')
    text = edit(text, '    }\n\n    // HiddenPrimitives', '''        Lighting.Capture(World, View.ViewMatrices.GetViewOrigin(), Floor);
    }

    // HiddenPrimitives''')
    text = edit(text, '        if (UseNative == Suppressed) return;',
                '        Lighting.UpdateFog(UseNative);\n        if (UseNative == Suppressed) return;')
    text = edit(text, '        Target.store(nullptr);', '        Target.store(nullptr);\n        Lighting.Reset();')
    text = edit(text, '        Frame.width = uint32(Rect.Width());',
                '        Frame.lighting = Lighting.Read();\n        Frame.width = uint32(Rect.Width());')
    text = edit(text, '        SHADER_PARAMETER(float, WLGExposure)',
                '        SHADER_PARAMETER(float, WLGStability)\n        SHADER_PARAMETER(float, WLGExposure)')
    text = edit(text, 'static TAutoConsoleVariable<float> CWLGExposure(',
                '''static TAutoConsoleVariable<float> CWLGStability(TEXT("wlg.Forest.Stability"), .32f,
    TEXT("Pre-TSR filtering of nearby tree hits, 0 to 1."), ECVF_RenderThreadSafe);
static TAutoConsoleVariable<float> CWLGExposure(''')
    return edit(text, '        Args->WLGHits = Hits;', '''        Args->WLGHits = Hits;
        Args->WLGStability = FMath::Clamp(CWLGStability.GetValueOnRenderThread(), 0.f, 1.f);''')


def _diagnostics(text):
    # Passive, rate-limited counters. Keep the scene view extension inactive in
    # the editor world: there is no NVIDIA render or extra sky capture here.
    text = edit(text, '#include "SceneUtils.h"', '''#include "SceneUtils.h"
#if WITH_EDITOR
#include "AssetCompilingManager.h"
#endif''')
    text = edit(text, '    void UpdateGameThread()\n    {', '''#if WITH_EDITOR
    double NextEditorReport = 0;
    int32 LastRemaining = -1;
#endif
    void UpdateGameThread()
    {
#if WITH_EDITOR
        if (GIsEditor && !Scanned.IsValid() && FPlatformTime::Seconds() >= NextEditorReport)
        {
            NextEditorReport = FPlatformTime::Seconds() + 2.0;
            const int32 Remaining = FAssetCompilingManager::Get().GetNumRemainingAssets();
            if (Remaining != LastRemaining)
                UE_LOG(LogWLGForest, Display, TEXT("WLG_EDITOR remainingCompilations=%d"), Remaining);
            LastRemaining = Remaining;
        }
#endif''')
    return edit(text, '''        if (++Composites == 3 || Composites % 600 == 0)
            UE_LOG(LogWLGForest, Display, TEXT("WLG_RESOLVE passes=%u size=%ux%u"), Composites, Frame.width, Frame.height);''',
                '''        if (++Composites == 3 || Composites % 300 == 0)
        {
            UE_LOG(LogWLGForest, Display, TEXT("WLG_RESOLVE passes=%u size=%ux%u"), Composites, Frame.width, Frame.height);
            UE_LOG(LogWLGForest, Display,
                TEXT("WLG_VIEW manual=%d bias=%.2f fill=%.2f snow=%.2f needleSaturation=%.2f forestExposure=%.2f"),
                int32(View.FinalPostProcessSettings.AutoExposureMethod == AEM_Manual),
                View.FinalPostProcessSettings.AutoExposureBias, Frame.lighting.moonColor[3], Frame.lighting.sky[3],
                1.f - Frame.lighting.lampColor[0][3], Args->WLGExposure);
        }''')


def _resolve(text):
    text = edit(text, 'float WLGExposure;', 'float WLGExposure;\nfloat WLGStability;')
    return edit(text, '    Color = float4(max(hit.rgb, 0.0) * (View.PreExposure * WLGExposure), 1.0);',
                '''    // Stabilize fine radiance changes inside a crown. Preserve the centre
    // sample's exact depth and silhouette. Never pull in a miss or the sky.
    float3 radiance = max(hit.rgb, 0.0);
    [branch] if (WLGStability > 0.0 && hit.a > 1.5)
    {
        const int2 offsets[4] = {int2(-1,0), int2(1,0), int2(0,-1), int2(0,1)};
        float3 total = radiance;
        float weight = 1.0;
        float rangeM = clamp(hit.a * 0.006, 0.03, 0.45);
        [unroll] for (int i = 0; i < 4; ++i)
        {
            int2 q = int2(pixel) + offsets[i];
            if (all(q >= 0) && all((float2(q) + 0.5) * WLGRect.zw < 1.0))
            {
                float4 other = WLGHits.Load(int3(q, 0));
                if (other.a > 0.0 && all(isfinite(other)))
                {
                    float w = saturate(1.0 - abs(other.a - hit.a) / rangeM);
                    total += max(other.rgb, 0.0) * w;
                    weight += w;
                }
            }
        }
        radiance = lerp(radiance, total / weight, WLGStability * smoothstep(1.5, 6.0, hit.a));
    }
    Color = float4(radiance * (View.PreExposure * WLGExposure), 1.0);''')


def apply(plugin, vendor):
    plugin, vendor = Path(plugin).resolve(strict=True), Path(vendor).resolve(strict=True)
    if plugin.parents[1] != vendor.parents[1] or plugin.parents[1].name != "TemporalForest":
        raise ValueError("Only a staged TemporalForest may receive this patch")
    ue = plugin / "Source/WLGNativeForest/Private"
    nv = vendor / "src"
    files = {}

    def read(base, name):
        path = base / name
        if path.resolve(strict=True) != path:
            raise ValueError(f"Unexpected linked input {path}")
        return path.read_text(encoding="utf-8")

    original = read(ue, "WLGForestABI.h")
    if original != read(nv, "WLGForestABI.h"):
        raise ValueError("UE and NVIDIA have different ABIs")
    abi = edit(original, '#include <stdint.h>', '#include <stdint.h>\n#include "WLGTemporalLens.h"')
    abi = edit(abi, '#include "WLGTemporalLens.h"', '#include "WLGTemporalLens.h"\n#include "WLGForestLight.h"')
    abi = edit(abi, 'WLG_ABI = 1,', 'WLG_ABI = 3,')
    abi = edit(abi, '    uint32_t width, height;', '''    uint32_t width, height;
    WLGTemporalLens lens;
    float nearClipM;
    WLGForestLight lighting;''')
    abi = edit(abi, 'sizeof(WLGFrame)==48', 'sizeof(WLGFrame)==372')
    for base in (ue, nv):
        files[base / "WLGForestABI.h"] = abi
        files[base / LENS.name] = LENS.read_text(encoding="utf-8")
        files[base / "WLGForestLight.h"] = read(HERE, "WLGForestLight.h")
    files[ue / "WLGLightingView.h"] = read(HERE, "WLGLightingView.h")
    files[ue / "WLGTestLocale.h"] = read(HERE, "WLGTestLocale.h")
    for header in WINTER_HEADERS:
        files[ue / header] = read(WINTER, header)
    rules = ue.parent / "WLGNativeForest.Build.cs"
    files[rules] = edit(read(ue.parent, rules.name), '"D3D12RHI"',
                        '"D3D12RHI", "LevelSequence", "MovieScene", "InputCore", "SlateCore", "MeshDescription", '
                        '"StaticMeshDescription", "ProceduralMeshComponent", "MediaAssets", "AudioMixer"')
    # This dependency belongs to the staged story plugin, including incremental
    # upgrades. Do not rewrite an editor-saved .uproject or the Native template.
    descriptor = "WLGNativeForest.uplugin"
    files[plugin / descriptor] = edit(read(plugin, descriptor), '  "Modules": [',
        '  "Plugins": [ { "Name": "ProceduralMeshComponent", "Enabled": true } ],\n  "Modules": [')
    cpp = _play_in_editor(_plugin(read(ue, "WLGNativeForest.cpp")))
    cpp = edit(cpp, '#include "WLGPlatform.h"', '#include "WLGPlatform.h"\n#include "WLGWinter.h"\n#include "WLGTestLocale.h"')
    cpp = edit(cpp, "    void StartupModule() override\n    {",
               "    FWLGWinter Winter;\n    FWLGTestLocale TestLocale;\n    void StartupModule() override\n    {\n        TestLocale.Start();\n        Winter.Start();")
    cpp = edit(cpp, "    void ShutdownModule() override\n    {",
               "    void ShutdownModule() override\n    {\n        Winter.Stop();\n        TestLocale.Stop();")
    if cpp.count("bool LoggedJitter = false;") != 1:
        raise ValueError("Missing temporal frame guard")
    files[ue / "WLGNativeForest.cpp"] = _diagnostics(_raster_range(_lighting_view(cpp)))
    shader = "Shaders/WLGResolve.usf"
    body = edit(read(plugin, shader), 'float WLGExposure;', 'float2 WLGShift;\nfloat WLGExposure;')
    # Pixel lookup is integer and unshifted. Only the ray direction changes.
    files[plugin / shader] = edit(_resolve(body), 'pixel * WLGRect.zw * 2.0 - 1.0)',
                                 'pixel * WLGRect.zw * 2.0 - 1.0 + WLGShift)')
    paths = read(nv, 'WLGHostPaths.hpp')
    files[nv / 'WLGHostPaths.hpp'] = edit(paths, 'namespace wlg_host {',
        '#include "WLGTemporalLens.h"\nnamespace wlg_host {\ninline thread_local WLGTemporalLens lens{};')
    files[nv / 'WLGRenderer.cpp'] = edit(read(nv, 'WLGRenderer.cpp'),
        '    if(view.width != width || view.height != height)', '''    require(WLGTemporal::Valid(view.lens, view.width, view.height), "Invalid TSR projection");
    wlg_host::lens = view.lens;
    if(view.width != width || view.height != height)''')
    # Only the ray generator's inverse projection gets jitter. Previous and
    # current camera matrices for culling/history stay unjittered.
    renderer = 'renderer/renderer.cpp'
    files[nv / renderer] = edit(read(nv, renderer), '  m_finfo.projInv   = glm::inverse(proj);',
        '''  const auto rayLens = wlg_host::lens;
  const auto rayProjection = rayLens.scaleX > 0.f ? WLGTemporal::RayProjection(proj, rayLens) : proj;
  m_finfo.projInv = glm::inverse(rayProjection);''')
    raygen = read(vendor, 'shaders/renderer/raytrace_beauty_gi.rgen.hlsl')
    if raygen.count('const vec2 jitteredPixel = pixelCenter;') != 1:
        raise ValueError("NVIDIA sample offsets must be off when UE drives temporal jitter")
    normal = 'shaders/forest/raytrace_forest_utils.h'
    files[vendor / normal] = _normals(read(vendor, normal))
    for path in files:
        if path.resolve() != path or (path.name in (LENS.name, "WLGForestLight.h", "WLGLightingView.h") and path.exists()):
            raise ValueError(f"Unexpected existing or redirected file {path}")
    for path, body in files.items():
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as out:
            staged = Path(out.name)
            out.write(body.encode("utf-8"))
        try:
            staged.replace(path)
        finally:
            staged.unlink(missing_ok=True)
    import near_camera
    import forest_lighting
    import forest_range
    import forest_shutdown
    near_camera.patch(plugin, vendor)
    forest_lighting.patch(plugin, vendor)
    forest_range.patch(plugin, vendor)
    forest_shutdown.patch(plugin, vendor)
