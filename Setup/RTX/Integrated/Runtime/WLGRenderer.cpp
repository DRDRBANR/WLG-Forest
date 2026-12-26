// Offscreen host for NVIDIA dx12_forest_ray_tracing revision 86e32b7.
// The application, its swap chain, GUI, input and frame generator are never started.
#include "app_ui.hpp"
#include "WLGForestABI.h"
#include "WLGCamera.hpp"
#include "WLGHostPaths.hpp"
#include <algorithm>
#include <chrono>
#include <cmath>
#include <memory>
#include <stdexcept>
#include <string>
#include <type_traits>
#include <nvutils/camera_manipulator.hpp>
#include <nvdx12/check_error.hpp>
#include "app_config.hpp"
#include "forest_element.hpp"
#include "dx12/dx12_commands.hpp"

extern std::shared_ptr<nvutils::CameraManipulator> g_cameraManip;

namespace {
namespace fs = std::filesystem;
using Clock = std::chrono::steady_clock;
using Texture = dx12::ComPtr<ID3D12Resource>;

void require(bool valid, const char* message)
{
  if(!valid) throw std::runtime_error(message);
}
void check(HRESULT hr)
{
  if(FAILED(hr)) throw std::runtime_error(dx12::hresultToString(hr));
}

// Locate this DLL even when loaded by absolute path in a different working directory.
fs::path location()
{
  static wchar_t moduleAnchor;
  HMODULE module = nullptr;
  require(GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
                             &moduleAnchor, &module) != 0, "Cannot identify WLGRenderer module");
  std::wstring path(32768, L'\0');
  DWORD size = GetModuleFileNameW(module, path.data(), DWORD(path.size()));
  require(size && size < path.size(), "Invalid WLGRenderer module path");
  path.resize(size);
  return fs::path(path).parent_path();
}

// nvdx12 enumerates in DXGI high-performance order. Specify the UE adapter
// even on multi-GPU systems. Never enable preview features on a live UE device.
int32_t adapterIndex(ID3D12Device* device)
{
  const auto luid = device->GetAdapterLuid();
  dx12::ComPtr<IDXGIFactory6> factory;
  check(CreateDXGIFactory2(0, IID_PPV_ARGS(&factory)));
  for(UINT i = 0;; ++i)
  {
    dx12::ComPtr<IDXGIAdapter4> adapter;
    const HRESULT hr = factory->EnumAdapterByGpuPreference(i, DXGI_GPU_PREFERENCE_HIGH_PERFORMANCE,
                                                           IID_PPV_ARGS(&adapter));
    if(hr == DXGI_ERROR_NOT_FOUND) throw std::runtime_error("UE DXGI adapter unavailable");
    check(hr);
    DXGI_ADAPTER_DESC1 desc{};
    check(adapter->GetDesc1(&desc));
    if(luid.HighPart == desc.AdapterLuid.HighPart && luid.LowPart == desc.AdapterLuid.LowPart)
    {
      require(desc.VendorId == 0x10de, "UE is not using the NVIDIA adapter");
      return int32_t(i);
    }
  }
}

// One committed, immutable snapshot per submitted frame. Unreal may retain it
// for several frames. No aliasing, CPU readback or reuse of the tracing UAV.
Texture snapshot(dx12::Device* device, dx12::CommandList list, dx12::Image& image, const WLGFrame& view)
{
  constexpr DXGI_FORMAT format = DXGI_FORMAT_R16G16B16A16_FLOAT;
  require(image.image && image.format == format, "Unexpected forest attachment");
  auto src = image.image->GetDesc();
  require(src.Width == view.width && src.Height == view.height && src.MipLevels == 1
              && src.DepthOrArraySize == 1 && src.SampleDesc.Count == 1, "Invalid snapshot extent");
  D3D12_HEAP_PROPERTIES heap{};
  heap.Type = D3D12_HEAP_TYPE_DEFAULT;
  heap.CreationNodeMask = heap.VisibleNodeMask = 1;
  D3D12_RESOURCE_DESC1 desc{};
  desc.Dimension = D3D12_RESOURCE_DIMENSION_TEXTURE2D;
  desc.Width = view.width;
  desc.Height = view.height;
  desc.MipLevels = desc.DepthOrArraySize = 1;
  desc.Format = format;
  desc.SampleDesc.Count = 1;
  desc.Layout = D3D12_TEXTURE_LAYOUT_UNKNOWN;
  desc.Flags = D3D12_RESOURCE_FLAG_NONE;
  Texture target;
  check(device->CreateCommittedResource3(&heap, D3D12_HEAP_FLAG_NONE, &desc, D3D12_BARRIER_LAYOUT_COPY_DEST,
                                         nullptr, nullptr, 0, nullptr, IID_PPV_ARGS(&target)));
  dx12::cmdImageBarrier(list, image, D3D12_BARRIER_LAYOUT_COPY_SOURCE);
  list->CopyResource(target.Get(), image.image.Get());
  dx12::cmdImageBarrier(list, image, D3D12_BARRIER_LAYOUT_UNORDERED_ACCESS);
  D3D12_TEXTURE_BARRIER barrier{};
  barrier.SyncBefore = D3D12_BARRIER_SYNC_COPY;
  barrier.SyncAfter = D3D12_BARRIER_SYNC_ALL_SHADING;
  barrier.AccessBefore = D3D12_BARRIER_ACCESS_COPY_DEST;
  barrier.AccessAfter = D3D12_BARRIER_ACCESS_SHADER_RESOURCE;
  barrier.LayoutBefore = D3D12_BARRIER_LAYOUT_COPY_DEST;
  barrier.LayoutAfter = D3D12_BARRIER_LAYOUT_SHADER_RESOURCE;
  barrier.pResource = target.Get();
  barrier.Subresources.IndexOrFirstMipLevel = D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES;
  D3D12_BARRIER_GROUP group{};
  group.Type = D3D12_BARRIER_TYPE_TEXTURE;
  group.NumBarriers = 1;
  group.pTextureBarriers = &barrier;
  list->Barrier(1, &group);
  return target;
}

struct Session
{
  dx12::Context context;
  dx12::DescriptorHeapManager heap;
  dx12::CommandContext commands;
  ForestElement element;
  Renderer& renderer = element.m_renderer;
  void (*logger)(const char*) = nullptr;
  bool hasContext = false, hasHeap = false;
  uint32_t width = 0, height = 0, flags = 0;
  Clock::time_point previous{};

  void log(const char* line) const
  {
    if(logger) logger(line);
  }

  void open(const WLGInit& input)
  {
    logger = input.log;
    wlg_host::linkedOmm.store(false);
    require(input.device && input.scene && input.root, "Missing UE device, scene or NVIDIA source directory");
    const fs::path scenePath(input.scene);
    wlg_host::source = input.root;
    wlg_host::binary = location();
    require(wlg_host::source.is_absolute() && scenePath.is_absolute()
            && fs::is_regular_file(wlg_host::source / "shaders/renderer/raytrace_beauty_gi.rgen.hlsl")
            && fs::is_regular_file(wlg_host::source / "libs/ommlod/shaders/ommlod_omm_bake.hlsl")
            && fs::is_regular_file(wlg_host::binary / "dxcompiler.dll")
            && fs::is_regular_file(wlg_host::binary / "dxil.dll"), "Missing WLG native shaders or DXC");
    auto config = std::make_shared<appconfig::Config>();
    require(config->loadFromFile(scenePath), "Cannot load WLG .nvforest");
    const auto& values = config->values();
    require(!values.paths.biome.empty() && values.terrain.useMapSpec && !values.paths.cachePath.empty(),
            "Use the WLG scene exporter to supply biome, height field and per-scene cache");
    scene::setAssetPathHashBase(config->basePath());
    forestgen::setForestAssetCachePath(values.paths.cachePath);
    terraingen::setTerrainAssetCachePath(values.paths.cachePath);

    // CheckError otherwise calls exit() on a failed HRESULT. Throw within the
    // synchronous host so the ABI boundary can roll back the failed stage.
    nvdx12::CheckError::getInstance().setCallbackFunction(check);
    auto* host = static_cast<ID3D12Device*>(input.device);
    dx12::ContextInitInfo setup{};
    setup.enableExperimentalFeatures = false;
    setup.enableDred = false;
    setup.forceGPU = adapterIndex(host);
    hasContext = context.init(setup);
    require(hasContext, "Cannot open the native DX12 context on UE's adapter");
    dx12::ComPtr<IUnknown> a, b;
    check(host->QueryInterface(IID_PPV_ARGS(&a)));
    check(context.device()->QueryInterface(IID_PPV_ARGS(&b)));
    require(a.Get() == b.Get(), "The NVIDIA and UE D3D12 devices are different");
    const auto& caps = context.features();
    require(caps.gpuUploadHeap, "GPU upload heap unavailable. Check Resizable BAR");
    require(caps.clustersAndPtlas && caps.shaderModel610 && caps.opacityMicromaps,
            "Missing CLAS, PTLAS, SM 6.10 or opacity micromaps. Verify UE startup and NVIDIA driver");
    check(heap.init(context.device()));
    hasHeap = true;
    heap.setRootSignature(context.globalRootSignature());
    context.setDescriptorHeap(&heap);
    check(commands.init(context, "WLG forest offscreen"));
    g_cameraManip = std::make_shared<nvutils::CameraManipulator>();
    renderer.setConfig(config);
    config->applyUiParameters(element);
    renderer.m_res.shaderFailureIsFatal = false;
    renderer.m_fixedDeltaTimeMs = 1000.0/60;
    renderer.m_sourceBiomeFolder = values.paths.biome;
    renderer.m_sourceTerrainFolder = values.terrain.sourceTerrainFolder;
    renderer.m_useTerrainMapSpec = values.terrain.useMapSpec;
    renderer.m_terrainMapSpec = values.terrain.mapSpec;
    renderer.m_terrainSizeOverride = values.terrain.sizeOverride;
    renderer.m_forceFinalResolution = false;
    renderer.m_useCustomResolution = false;
    renderer.m_useLinearUpscaling = false;
    renderer.m_showVegetation = true;
    renderer.m_fogEnabled = false;
    renderer.m_windSpeedOverlay = false;
    renderer.m_spp = 1;
    renderer.setRenderMode(MODE_BEAUTY_GI);
    renderer.setDlssBeautyMode(Dlss::eOff);
    renderer.accelerationStructures().setUseRegularTlas(false);

    Renderer::InitInfo init{};
    init.context = &context;
    init.viewportSize = {1280,720}; // actual G-buffer allocated on the first frame
    renderer.beginStagedInit(init);
    using Stage = Renderer::InitStage;
    for(uint32_t i = 0; i < uint32_t(Stage::kCount); ++i)
    {
      log(("NVIDIA init stage " + std::to_string(i + 1) + "/" + std::to_string(uint32_t(Stage::kCount))).c_str());
      renderer.runInitStage(Stage(i));
      require(!renderer.m_exitRequested.load() && !context.checkDeviceRemoved(), "NVIDIA stage failed");
      if(Stage(i) == Stage::kScene)
        require(renderer.m_forestEnabled && !renderer.m_forestInitFailed && !renderer.m_forest.plants.empty(),
                "WLG forest generation or GPU upload failed");
    }
    require(renderer.isInitialized(), "Incomplete NVIDIA initialization");
    config->applyPostInitSections(element);
    context.waitIdle();
    require(!context.checkDeviceRemoved(), "NVIDIA device lost during forest initialization");
    const auto& trees = renderer.m_forestDx12;
    if(trees.m_ommArray.gpuAddress && trees.m_ommArray.size && wlg_host::linkedOmm.load())
      flags |= WLG_OMM;
    if(trees.m_clusterBlasData.gpuAddress && trees.m_clusterBlasData.bufferSize) flags |= WLG_CLAS;
    require((flags & WLG_OMM) != 0, "No linked OMM geometry in this biome");
    require((flags & WLG_CLAS) != 0, "Forest has no cluster BLAS storage");
    log(("WLG forest loaded: " + std::to_string(renderer.m_forest.plants.size())
        + " plants, OMM bytes " + std::to_string(trees.m_ommArray.size)
        + ", cluster BLAS bytes " + std::to_string(trees.m_clusterBlasData.bufferSize)).c_str());
  }

  void submit()
  {
    check(commands.close());
    auto value = context.submit(commands.list.Get());
    require(value != 0, "NVIDIA queue submission failed");
    check(context.queueTimeline()->waitForValue(value));
    require(!context.checkDeviceRemoved() && context.completedValue() >= value, "Forest fence incomplete");
    context.releaseCompletedSlots();
  }

  void render(const WLGFrame& view, WLGResult& output)
  {
    require(view.width && view.height && view.width <= 16384 && view.height <= 16384, "Invalid viewport size");
    if(view.width != width || view.height != height)
    {
      check(commands.begin());
      element.onResize(commands.list.Get(), {view.width, view.height});
      submit();
      width = view.width;
      height = view.height;
    }
    auto camera = g_cameraManip->getCamera();
    require(wlg_host::cameraPose(view, camera, nvutils::CameraConstants::MIN_FOV, nvutils::CameraConstants::MAX_FOV),
            "Invalid UE camera basis or vertical FOV");
    g_cameraManip->setCamera(camera, true);
    const auto now = Clock::now();
    renderer.m_fixedDeltaTimeMs = previous == Clock::time_point{} ? 1000.0/60
        : std::clamp(std::chrono::duration<double, std::milli>(now - previous).count(), .1, 100.);
    previous = now;
    if(renderer.m_profilerTimeline) renderer.m_profilerTimeline->frameAdvance();
    check(commands.begin());
    auto* list = commands.list.Get();
    context.uploadRing().beginDeferral(list);
    renderer.m_frameRendered = false;
    renderer.render(list);
    require(renderer.m_frameRendered && !renderer.m_exitRequested.load(), "NVIDIA trace skipped");
    Texture image = snapshot(context.device(), list, renderer.gBuffer().main.getColorImage(GBuffer::eAOImage), view);
    submit();
    const auto& accel = renderer.accelerationStructures();
    require(accel.ptlasAvailable() && !accel.useRegularTlas() && accel.tlasAddress(),
            "PTLAS absent on submitted frame");
    output.texture = image.Detach();
    output.flags = flags | WLG_PTLAS;
  }

  ~Session()
  {
    // Cleanup is intentionally independent at each level after failed initialization.
    try { if(hasContext) context.waitIdle(); } catch(...) {}
    commands.deinit();
    try { if(renderer.m_context) renderer.deinit(); } catch(...) { log("NVIDIA renderer shutdown failed"); }
    try { if(hasContext) context.deinit(); } catch(...) { log("NVIDIA context shutdown failed"); }
    try { if(hasHeap) heap.deinit(); } catch(...) { log("NVIDIA descriptor release failed"); }
    g_cameraManip.reset();
  }
};

// Serialized by UE's render thread. Explicit stop avoids driver calls from DllMain.
Session* active = nullptr;
}

extern "C" __declspec(dllexport) int WLGStart(const WLGInit* input)
{
  if(!input || input->abi != WLG_ABI || active) return 0;
  try
  {
    auto owner = std::make_unique<Session>();
    owner->open(*input);
    active = owner.release();
    return 1;
  }
  catch(const std::exception& e) { if(input->log) input->log(e.what()); }
  catch(...) { if(input->log) input->log("NVIDIA initialization exception"); }
  return 0;
}

extern "C" __declspec(dllexport) void WLGStop()
{
  auto* old = active;
  active = nullptr;
  delete old;
}

extern "C" __declspec(dllexport) int WLGRender(const WLGFrame* frame, WLGResult* result)
{
  if(result) *result = {};
  if(!active || !frame || !result) return 0;
  try
  {
    active->render(*frame, *result);
    return 1;
  }
  catch(const std::exception& e) { active->log(e.what()); }
  catch(...) { active->log("NVIDIA frame exception"); }
  WLGStop();
  return 0;
}

static_assert(std::is_same_v<decltype(&WLGStart), WLGStartFunc>);
static_assert(std::is_same_v<decltype(&WLGRender), WLGRenderFunc>);
static_assert(std::is_same_v<decltype(&WLGStop), WLGStopFunc>);
