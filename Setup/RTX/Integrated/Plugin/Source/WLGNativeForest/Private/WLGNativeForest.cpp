#include "WLGPlatform.h"
#include "WLGProjection.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GlobalShader.h"
#include "Interfaces/IPluginManager.h"
#include "Math/Float16Color.h"
#include "Misc/CommandLine.h"
#include "Misc/ConfigCacheIni.h"
#include "Misc/CoreDelegates.h"
#include "Misc/Paths.h"
#include "Modules/ModuleManager.h"
#include "PixelShaderUtils.h"
#include "RenderGraphBuilder.h"
#include "RenderGraphUtils.h"
#include "RenderingThread.h"
#include "RHIStaticStates.h"
#include "RHIGPUReadback.h"
#include "SceneInterface.h"
#include "SceneView.h"
#include "UObject/Package.h"
#include "SceneViewExtension.h"
#include "ShaderCore.h"
#include "ShaderParameterStruct.h"
#include <atomic>

#ifndef WLG_FOREST_VIEW_HOOK
#error WLGNativeForest requires the WLG UE 5.9 source build. Run Build-Native.cmd.
#endif
DEFINE_LOG_CATEGORY(LogWLGForest);

class FWLGResolvePS : public FGlobalShader
{
    DECLARE_GLOBAL_SHADER(FWLGResolvePS);
    SHADER_USE_PARAMETER_STRUCT(FWLGResolvePS, FGlobalShader);
    BEGIN_SHADER_PARAMETER_STRUCT(FParameters, )
        SHADER_PARAMETER_STRUCT_REF(FViewUniformShaderParameters, View)
        SHADER_PARAMETER_RDG_TEXTURE(Texture2D, WLGHits)
        SHADER_PARAMETER(FVector4f, WLGRect)
        SHADER_PARAMETER(FVector4f, WLGLens)
        SHADER_PARAMETER(float, WLGExposure)
        RENDER_TARGET_BINDING_SLOTS()
    END_SHADER_PARAMETER_STRUCT()
};
IMPLEMENT_GLOBAL_SHADER(FWLGResolvePS, "/WLGNativeForest/WLGResolve.usf", "MainPS", SF_Pixel);

static TAutoConsoleVariable<float> CWLGExposure(TEXT("wlg.Forest.Exposure"), 1.f,
    TEXT("Scale native linear tree radiance before UE exposure and fog."), ECVF_RenderThreadSafe);

class FWLGForestView final : public FSceneViewExtensionBase
{
public:
    explicit FWLGForestView(const FAutoRegister& Register) : FSceneViewExtensionBase(Register)
    {
        const TCHAR* Section = TEXT("WLGNativeForest");
        FString Relative;
        if (GConfig->GetString(Section, TEXT("Map"), Map, GGameIni) &&
            GConfig->GetString(Section, TEXT("Scene"), Relative, GGameIni) &&
            GConfig->GetFloat(Section, TEXT("TerrainMinimum"), Floor, GGameIni) &&
            GConfig->GetInt(Section, TEXT("Trees"), Expected, GGameIni) && Expected > 0 &&
            FPaths::IsRelative(Relative) && !Relative.Contains(TEXT("..")))
        {
            Scene = FPaths::ConvertRelativePathToFull(FPaths::ProjectDir() / Relative);
        }
    }

    bool IsActiveThisFrame_Internal(const FSceneViewExtensionContext& Context) const override
    {
        UWorld* World = Context.GetWorld();
        return !Failed.load() && !Scene.IsEmpty() && World && World->IsGameWorld() &&
            World->GetPackage()->GetName() == Map;
    }

    void SetupView(FSceneViewFamily& Family, FSceneView& View) override
    {
        if (!Family.Scene || !Supported(View)) return;
        UWorld* World = Family.Scene->GetWorld();
        if (!World || !World->HasBegunPlay() || World->GetPackage()->GetName() != Map) return;
        if (Scanned.Get() != World)
        {
            Restore();
            Trees.Reset();
            int32 Count = 0;
            for (TActorIterator<AActor> It(World); It; ++It)
            {
                TInlineComponentArray<UStaticMeshComponent*> Components;
                It->GetComponents(Components);
                for (UStaticMeshComponent* C : Components)
                {
                    if (!C || !C->IsRegistered() || !C->GetStaticMesh()) continue;
                    const FString Key = C->GetStaticMesh()->GetName();
                    const bool Tips = Key.EndsWith(TEXT("Tips"));
                    const FString Species = Tips ? Key.LeftChop(4) : Key;
                    if (Species != TEXT("TaigaPine") && Species != TEXT("TaigaFir") &&
                        Species != TEXT("TaigaYoung")) continue;
                    if (!C->GetPrimitiveSceneId().IsValid()) continue;
                    if (!Tips)
                    {
                        const auto* Instances = Cast<UInstancedStaticMeshComponent>(C);
                        Count += Instances ? Instances->GetInstanceCount() : 1;
                    }
                    Trees.Add(FTree{C, bool(C->bRenderInMainPass), bool(C->bRenderInDepthPass)});
                }
            }
            if (Count != Expected)
            {
                UE_LOG(LogWLGForest, Error, TEXT("WLG_FALLBACK map=%s UE=%d renderer=%d"), *Map, Count, Expected);
                Failed.store(true);
                return;
            }
            Scanned = World;
            Target.store(Family.Scene);
            UE_LOG(LogWLGForest, Display, TEXT("WLG_MAP %s trees=%d"), *Map, Count);
        }
    }

    // HiddenPrimitives also culls a tree from UE's shadow maps. Leave the
    // components registered and suppress only the main and camera depth draws.
    // Apply this before the world ticks, never while a view is being drawn.
    void UpdateGameThread()
    {
        const bool UseNative = Verified.load() && !Failed.load() && Scanned.IsValid();
        if (UseNative == Suppressed) return;
        if (!UseNative) { Restore(); return; }
        for (const FTree& T : Trees)
        {
            if (auto* C = T.Component.Get())
            {
                C->SetRenderInDepthPass(false);
                C->SetRenderInMainPass(false);
            }
        }
        Suppressed = true;
        UE_LOG(LogWLGForest, Display, TEXT("WLG_SWITCH native trees=%d"), Expected);
    }

    void WLGRenderForest_RenderThread(FRDGBuilder& Graph, const FSceneView& View, FIntRect Rect,
        FRDGTextureRef Color, FRDGTextureRef Depth) override
    {
        if (Failed.load() || !Supported(View) || !View.Family || !View.Family->Scene ||
            Target.load() != View.Family->Scene) return;
        if (!Color || !Depth || Rect.Width() < 1 || Rect.Height() < 1 ||
            View.Family->Views.Num() != 1 || Color->Desc.NumSamples != 1 || Depth->Desc.NumSamples != 1)
        {
            Fail(TEXT("Unsupported viewport"));
            return;
        }

        const FMatrix& P = View.ViewMatrices.GetViewToClip();
        WLGFrame Frame{};
        Frame.width = uint32(Rect.Width());
        Frame.height = uint32(Rect.Height());
        if (FMath::Abs(P.M[2][0]) > 1.e-5 || FMath::Abs(P.M[2][1]) > 1.e-5 ||
            !WLGProjection::Camera(Frame, View.ViewMatrices.GetViewOrigin(), View.GetViewDirection(),
                View.GetViewUp(), Floor, P.M[0][0], P.M[1][1]))
        {
            Fail(TEXT("Unmatched projection. Use the native profile with FXAA"));
            return;
        }
        if (!Started)
        {
            UE_LOG(LogWLGForest, Display, TEXT("WLG_START Initializing NVIDIA renderer inside Unreal"));
            if (!Platform.Start(Scene))
            {
                Fail(TEXT("NVIDIA initialization rejected"));
                return;
            }
            Started = true;
        }
        if (Platform.Pending()) return;
        FTextureRHIRef Image = Platform.Render(Frame);
        if (!Image.IsValid()) { Fail(TEXT("No valid PTLAS/OMM/CLAS frame")); return; }
        FRDGTextureRef Hits = Graph.RegisterExternalTexture(CreateRenderTarget(Image, TEXT("WLG.RayHits")));
        ++Frames;
        if (Probe && Probe->IsReady())
        {
            int32 Pitch = 0, Rows = 0;
            const auto* Data = static_cast<const FFloat16Color*>(Probe->Lock(Pitch, &Rows));
            int32 Valid = 0;
            if (Data && Pitch >= ProbeSize.X && Rows >= ProbeSize.Y)
            {
                for (int32 Y = 0; Y < ProbeSize.Y; Y += 4)
                for (int32 X = 0; X < ProbeSize.X; X += 4)
                {
                    const auto& Pixel = Data[Y * Pitch + X];
                    if (float(Pixel.A) > 0 && float(Pixel.A) < 65000 &&
                        FMath::IsFinite(float(Pixel.R) + float(Pixel.G) + float(Pixel.B))) ++Valid;
                }
            }
            if (Data) Probe->Unlock();
            Probe.Reset();
            if (Valid > 0)
            {
                Verified.store(true);
                UE_LOG(LogWLGForest, Display,
                    TEXT("WLG_GPU PTLAS=1 OMM=1 CLAS=1 hitSamples=%d frame=%u"), Valid, Frames);
            }
        }
        if (!Verified.load())
        {
            // Keep the original trees for shader warmup, a blank output, or
            // when the camera is initially pointed away from the trees.
            if (!Probe && (Frames == 1 || Frames % 15 == 0))
            {
                Probe = MakeUnique<FRHIGPUTextureReadback>(FName(TEXT("WLG.Coverage")));
                ProbeSize = Rect.Size();
                AddEnqueueCopyPass(Graph, Probe.Get(), Hits);
            }
            if (Frames >= 300) Fail(TEXT("No positive tree depth from GPU"));
            return;
        }

        auto* Args = Graph.AllocParameters<FWLGResolvePS::FParameters>();
        Args->View = View.ViewUniformBuffer;
        Args->WLGHits = Hits;
        Args->WLGRect = FVector4f(float(Rect.Min.X), float(Rect.Min.Y), 1.f / Frame.width, 1.f / Frame.height);
        Args->WLGLens = FVector4f(float(1./P.M[0][0]), float(1./P.M[1][1]), float(P.M[2][2]), float(P.M[3][2]));
        Args->WLGExposure = FMath::Clamp(CWLGExposure.GetValueOnRenderThread(), .001f, 64.f);
        Args->RenderTargets[0] = FRenderTargetBinding(Color, ERenderTargetLoadAction::ELoad);
        Args->RenderTargets.DepthStencil = FDepthStencilBinding(Depth, ERenderTargetLoadAction::ELoad,
            ERenderTargetLoadAction::ELoad, FExclusiveDepthStencil::DepthWrite_StencilNop);
        const auto* Shaders = GetGlobalShaderMap(View.GetFeatureLevel());
        TShaderMapRef<FWLGResolvePS> PixelShader(Shaders);
        FPixelShaderUtils::AddFullscreenPass(Graph, Shaders, RDG_EVENT_NAME("WLG PTLAS Forest"),
            PixelShader, Args, Rect, TStaticBlendState<CW_RGB>::GetRHI(), nullptr,
            TStaticDepthStencilState<true, CF_DepthNearOrEqual>::GetRHI());
        if (++Composites == 3 || Composites % 600 == 0)
            UE_LOG(LogWLGForest, Display, TEXT("WLG_RESOLVE passes=%u size=%ux%u"), Composites, Frame.width, Frame.height);
    }

    void Shutdown()
    {
        Failed.store(true);
        Restore();
        ENQUEUE_RENDER_COMMAND(WLGTeardown)([this](FRHICommandListImmediate& RHICmdList)
        {
            if (Probe) RHICmdList.SubmitAndBlockUntilGPUIdle();
            Probe.Reset();
            Platform.Stop();
        });
        FlushRenderingCommands();
    }

private:
    static bool Supported(const FSceneView& V)
    {
        return V.bIsGameView && !V.bIsSceneCapture && !V.bIsReflectionCapture &&
               !V.bIsPlanarReflection && V.ViewMatrices.IsPerspectiveProjection();
    }

    void Fail(const TCHAR* Reason)
    {
        Failed.store(true);
        UE_LOG(LogWLGForest, Error, TEXT("WLG_FALLBACK %s"), Reason);
        Platform.Stop();
    }

    FString Scene, Map;
    float Floor = 0;
    int32 Expected = 0;
    TWeakObjectPtr<UWorld> Scanned;
    struct FTree
    {
        TWeakObjectPtr<UStaticMeshComponent> Component;
        bool Main, Depth;
    };
    TArray<FTree> Trees;
    bool Suppressed = false;
    void Restore()
    {
        if (!Suppressed) return;
        for (const FTree& T : Trees)
        {
            if (auto* C = T.Component.Get())
            {
                C->SetRenderInMainPass(T.Main);
                C->SetRenderInDepthPass(T.Depth);
            }
        }
        Suppressed = false;
    }
    std::atomic<const FSceneInterface*> Target{nullptr};
    std::atomic<bool> Verified{false}, Failed{false};
    FWLGPlatform Platform;
    TUniquePtr<FRHIGPUTextureReadback> Probe;
    FIntPoint ProbeSize{};
    uint32 Frames = 0, Composites = 0;
    bool Started = false;
};

class FWLGNativeForestModule final : public IModuleInterface
{
public:
    void StartupModule() override
    {
        const auto Plugin = IPluginManager::Get().FindPlugin(TEXT("WLGNativeForest"));
        check(Plugin.IsValid());
        AddShaderSourceDirectoryMapping(TEXT("/WLGNativeForest"), Plugin->GetBaseDir() / TEXT("Shaders"));
        if (!IsRunningCommandlet() && FParse::Param(FCommandLine::Get(), TEXT("WLGNativeForest")))
        {
            FCoreDelegates::GetOnPostEngineInit().AddRaw(this, &FWLGNativeForestModule::StartView);
            FCoreDelegates::OnEnginePreExit.AddRaw(this, &FWLGNativeForestModule::EndView);
        }
    }
    void ShutdownModule() override
    {
        FCoreDelegates::GetOnPostEngineInit().RemoveAll(this);
        FCoreDelegates::OnEnginePreExit.RemoveAll(this);
        EndView();
    }
private:
    void StartView()
    {
        Extension = FSceneViewExtensions::NewExtension<FWLGForestView>();
        FCoreDelegates::OnBeginFrame.AddRaw(Extension.Get(), &FWLGForestView::UpdateGameThread);
    }
    void EndView()
    {
        if (Extension)
        {
            FCoreDelegates::OnBeginFrame.RemoveAll(Extension.Get());
            Extension->Shutdown();
        }
        Extension.Reset();
    }
    TSharedPtr<FWLGForestView, ESPMode::ThreadSafe> Extension;
};
IMPLEMENT_MODULE(FWLGNativeForestModule, WLGNativeForest)
