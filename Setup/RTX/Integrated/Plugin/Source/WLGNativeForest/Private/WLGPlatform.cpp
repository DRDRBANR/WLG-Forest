#include "WLGPlatform.h"

#include "ID3D12DynamicRHI.h"
#include "HAL/PlatformProcess.h"
#include "Async/Async.h"
#include "Misc/Paths.h"
#include "Windows/WindowsHWrapper.h"

namespace
{
    void LogRuntime(const char* Line)
    {
        if (Line) UE_LOG(LogWLGForest, Display, TEXT("WLG_RUNTIME %s"), UTF8_TO_TCHAR(Line));
    }
}

bool FWLGPlatform::Start(const FString& Scene)
{
    check(IsInRenderingThread());
    if (!IsRHID3D12() || !FPaths::FileExists(Scene)) return false;
    using FCheckPreview = uint32 (*)();
    auto CheckPreview = reinterpret_cast<FCheckPreview>(
        FPlatformProcess::GetDllExport(::GetModuleHandleW(nullptr), TEXT("WLGNativeForestPreviewReady")));
    if (!CheckPreview || CheckPreview() != 722)
    {
        UE_LOG(LogWLGForest, Error, TEXT("WLG_ENGINE_PREVIEW_MISSING Check source build, Agility SDK and Developer Mode"));
        return false;
    }
    const FString Root = FPaths::ConvertRelativePathToFull(FPaths::ProjectDir() / TEXT("External/NVIDIA"));
    const FString Bin = Root / TEXT("_bin/RelWithDebInfo");
    const FString Path = Bin / TEXT("WLGRenderer.dll");
    if (!FPaths::FileExists(Path) || !FPaths::FileExists(Bin / TEXT("dxcompiler.dll")) ||
        !FPaths::FileExists(Bin / TEXT("dxil.dll"))) return false;
    Library = FPlatformProcess::GetDllHandle(*Path);
    if (!Library) return false;
    auto StartFn = reinterpret_cast<WLGStartFunc>(FPlatformProcess::GetDllExport(Library, TEXT("WLGStart")));
    RenderFn = reinterpret_cast<WLGRenderFunc>(FPlatformProcess::GetDllExport(Library, TEXT("WLGRender")));
    StopFn = reinterpret_cast<WLGStopFunc>(FPlatformProcess::GetDllExport(Library, TEXT("WLGStop")));
    if (!StartFn || !RenderFn || !StopFn) return false;
    ID3D12Device* Device = GetID3D12DynamicRHI()->RHIGetDevice(0);
    if (!Device) return false;
    // Shader compilation and OMM generation can take minutes on the first run.
    // Keep UE responsive on its original forest until the worker has finished.
    TRefCountPtr<ID3D12Device> KeepDevice(Device);
    Bootstrap = Async(EAsyncExecution::Thread, [StartFn, KeepDevice, Scene, Root]() {
        const WLGInit Init{WLG_ABI, KeepDevice.GetReference(), *Scene, *Root, &LogRuntime};
        return StartFn(&Init) == 1;
    });
    Started = true; // Stop also handles partial initialization.
    return Bootstrap.IsValid();
}

FTextureRHIRef FWLGPlatform::Render(const WLGFrame& Frame)
{
    check(IsInRenderingThread());
    if (Bootstrap.IsValid())
    {
        const bool Ok = Bootstrap.Get();
        Bootstrap = TFuture<bool>();
        if (!Ok) return {};
    }
    WLGResult Result{};
    const int Ok = RenderFn(&Frame, &Result);
    TRefCountPtr<ID3D12Resource> Resource(static_cast<ID3D12Resource*>(Result.texture), false);
    constexpr uint32 Required = WLG_PTLAS | WLG_OMM | WLG_CLAS;
    if (!Ok || !Resource || (Result.flags & Required) != Required)
    {
        UE_LOG(LogWLGForest, Error, TEXT("WLG_REJECTED_FRAME flags=%u"), Result.flags);
        return {};
    }
    const D3D12_RESOURCE_DESC Desc = Resource->GetDesc();
    if (Desc.Dimension != D3D12_RESOURCE_DIMENSION_TEXTURE2D ||
        Desc.Format != DXGI_FORMAT_R16G16B16A16_FLOAT || Desc.DepthOrArraySize != 1 ||
        Desc.Width != Frame.width || Desc.Height != Frame.height ||
        Desc.MipLevels != 1 || Desc.SampleDesc.Count != 1 || Desc.Flags != D3D12_RESOURCE_FLAG_NONE) return {};
    // The DLL signalled its private queue's fence before releasing this frame.
    // The external texture wrapper takes its own reference until UE retires it.
    return GetID3D12DynamicRHI()->RHICreateTexture2DFromResource(
        PF_FloatRGBA, ETextureCreateFlags::ShaderResource, FClearValueBinding::None, Resource.GetReference());
}

void FWLGPlatform::Stop()
{
    check(IsInRenderingThread());
    if (Bootstrap.IsValid()) { Bootstrap.Wait(); Bootstrap = TFuture<bool>(); }
    if (Started) StopFn();
    Started = false;
    RenderFn = nullptr;
    StopFn = nullptr;
    if (Library) FPlatformProcess::FreeDllHandle(Library);
    Library = nullptr;
}
