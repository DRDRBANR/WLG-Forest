#pragma once
#include <filesystem>
#include <atomic>

// Set on the render thread before context initialization. The standalone
// example assumes paths relative to its .exe, which here would be Unreal.
namespace wlg_host {
inline std::filesystem::path source;
inline std::filesystem::path binary;
inline std::atomic<bool> linkedOmm{false};
}
