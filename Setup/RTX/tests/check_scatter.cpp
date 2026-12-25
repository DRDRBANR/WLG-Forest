// CPU test of the actual sidecar reader, with only the fields it consumes.
// No D3D12 SDK, external renderer or third-party headers are needed.
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <locale>
#include <sstream>
#include <string>
#include <vector>

namespace glm { struct vec2 { float x, y; }; }
enum PlantType { eSmall, eLarge };
struct Plant { PlantType type; };
struct Forest { std::vector<Plant> uniquePlants; glm::vec2 size; };
struct ForestCreateInfo { std::vector<std::string> plantFilenames; };

#include "../wlg_scatter.inl"

int main(int argc, char** argv)
{
  if(argc < 2)
    return 2;
  if(wlgCellCount(384.f) != 24 || wlgCellCount(320.f) != 20)
    return 3;
  for(uint32_t value = 0; value < 65536; ++value)
  {
    const auto gpu = wlgSnapCoordinate(uint16_t(value)) >> 8;
    if(std::abs(float(gpu) / 255.f - float(value) / 65535.f) * 16.f > 0.032f)
      return 4;
  }
  Forest forest{{{eLarge}, {eLarge}, {eSmall}}, {384.f, 320.f}};
  ForestCreateInfo info;
  const auto folder = std::filesystem::path(argv[1]) / "WLG-Plants";
  for(const char* name : {"TaigaYoung_small.xml", "TaigaFir.xml", "TaigaPine.xml"})
    info.plantFilenames.push_back((folder / name).string());
  if(argc == 3)
    forest.uniquePlants.pop_back();
  std::vector<WlgPlacement> positions;
  if(!readWlgPositions(info, forest, positions))
    return 1;
  std::cout.precision(9);
  for(const auto& p : positions)
    std::cout << p.index << ' ' << p.xz.x << ' ' << p.xz.y << '\n';
  return 0;
}
