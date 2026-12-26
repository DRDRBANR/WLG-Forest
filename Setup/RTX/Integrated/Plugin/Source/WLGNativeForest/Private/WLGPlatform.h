#pragma once
#include "CoreMinimal.h"
#include "RHI.h"
#include "Async/Future.h"
#include "WLGForestABI.h"

DECLARE_LOG_CATEGORY_EXTERN(LogWLGForest, Log, All);

// Bootstrap on a worker, then hand ownership to the render thread. No pointer to a
// device, command list or descriptor survives a stopped Unreal renderer.
class FWLGPlatform
{
public:
    bool Start(const FString& Scene);
    bool Pending() const { return Bootstrap.IsValid() && !Bootstrap.IsReady(); }
    FTextureRHIRef Render(const WLGFrame& Frame);
    void Stop();
private:
    TFuture<bool> Bootstrap;
    void* Library = nullptr;
    WLGRenderFunc RenderFn = nullptr;
    WLGStopFunc StopFn = nullptr;
    bool Started = false;
};
