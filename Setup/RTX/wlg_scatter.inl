// Injected in the anonymous namespace of forest_generator.cpp for the WLG build.
// Positions are metres in the centred terrain plane. Runtime height, size and
// rotation still come from NVIDIA's terrain and compact per-plant encoding.
struct WlgPlacement
{
  uint32_t  index;
  glm::vec2 xz;
};

// NVIDIA keeps the upper byte of the 16-bit layout coordinate on the GPU.
// With 16 m cells, snapping to the nearest byte limits drift to 3.2 cm/axis.
uint32_t wlgCellCount(float metres)
{
  return std::max(1u, uint32_t(std::ceil(metres / 16.f)));
}

uint16_t wlgSnapCoordinate(uint16_t coordinate)
{
  return uint16_t(((uint32_t(coordinate) + 128u) / 257u) * 257u);
}

// No sidecar means the original renderer and its procedural layout cache.
// The XML loader sorts its files and appends exactly one plant per usable XML.
// Reject failed imports rather than indexing a different species by mistake.
bool readWlgPositions(const ForestCreateInfo& info, const Forest& forest, std::vector<WlgPlacement>& out)
{
  if(info.plantFilenames.empty())
    return true;
  const auto folder = std::filesystem::path(info.plantFilenames.front()).parent_path();
  if(folder.filename() != "WLG-Plants")
    return true;
  const auto source = folder.parent_path() / "WLG-Positions.csv";
  std::error_code ec;
  if(!std::filesystem::exists(source, ec))
    return !ec;

  constexpr std::array<const char*, 3> models = {"TaigaFir.xml", "TaigaPine.xml", "TaigaYoung_small.xml"};
  if(info.plantFilenames.size() != models.size() || forest.uniquePlants.size() != models.size())
    return false;
  auto files = info.plantFilenames;
  std::sort(files.begin(), files.end());
  for(size_t i = 0; i < models.size(); ++i)
  {
    const auto path = std::filesystem::path(files[i]);
    if(path.parent_path() != folder || path.filename() != models[i] ||
       forest.uniquePlants[i].type != (i == 2 ? eSmall : eLarge))
      return false;
  }

  std::ifstream input(source);
  std::string line;
  if(!std::getline(input, line))
    return false;
  std::istringstream header(line);
  header.imbue(std::locale::classic());
  std::string version;
  uint32_t count = 0;
  if(!std::getline(header, version, ',') || version != "WLGPTLAS_POSITION_V1" ||
     !(header >> count) || count == 0 || count > 1000000u || !(header >> std::ws).eof())
    return false;

  out.reserve(count);
  while(std::getline(input, line))
  {
    std::istringstream row(line);
    row.imbue(std::locale::classic());
    WlgPlacement p{};
    char first = 0, second = 0;
    if(out.size() >= count || !(row >> p.index >> first >> p.xz.x >> second >> p.xz.y) ||
       first != ',' || second != ',' || !(row >> std::ws).eof() || p.index >= models.size() ||
       !std::isfinite(p.xz.x) || !std::isfinite(p.xz.y) ||
       !(std::abs(p.xz.x) < forest.size.x * 0.5f && std::abs(p.xz.y) < forest.size.y * 0.5f))
      return false;
    out.push_back(p);
  }
  return input.eof() && !input.bad() && out.size() == count;
}
