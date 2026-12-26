#pragma once
#include <stdint.h>

// Both sides are Win64. No UE, STL or COM-owned containers cross the DLL boundary.
// Serialize calls across the initialization worker and render thread. WLGStop must also tolerate a failed WLGStart.
enum : uint32_t { WLG_ABI = 1, WLG_PTLAS = 1, WLG_OMM = 2, WLG_CLAS = 4 };
struct WLGInit
{
    uint32_t abi;
    void* device;                    // borrowed ID3D12Device
    const wchar_t* scene;            // .nvforest
    const wchar_t* root;             // NVIDIA source tree
    void (*log)(const char*);
};
struct WLGFrame
{
    uint32_t width, height;
    float eye[3], forward[3], up[3], fovY; // metres, Y up, degrees
};
struct WLGResult
{
    // One owned ID3D12Resource ref, ready for shader reads, unique per frame.
    // RGBA16F linear radiance + positive hit distance (metres), 0 on miss.
    void* texture;
    uint32_t flags;
};
using WLGStartFunc = int (*)(const WLGInit*);
using WLGRenderFunc = int (*)(const WLGFrame*, WLGResult*);
using WLGStopFunc = void (*)();
static_assert(sizeof(WLGInit)==40 && sizeof(WLGFrame)==48 && sizeof(WLGResult)==16, "Win64 ABI mismatch");
