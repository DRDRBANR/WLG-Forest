#pragma once
#include "WLGForestABI.h"
#include <cmath>
#include <glm/glm.hpp>

namespace wlg_host {
// WLGProjection has already remapped centimetres and axes. Reject a bad
// basis before it reaches CameraManipulator's view matrix or a GPU dispatch.
template<class Camera>
bool cameraPose(const WLGFrame& f, Camera& cam, double minFov, double maxFov)
{
  const auto vector = [](const float* v) { return glm::dvec3(v[0], v[1], v[2]); };
  const auto finite = [](const glm::dvec3& v) {
    return std::isfinite(v.x) && std::isfinite(v.y) && std::isfinite(v.z);
  };
  const auto eye = vector(f.eye);
  const auto front = vector(f.forward);
  const auto up = vector(f.up);
  if(!finite(eye) || !finite(front) || !finite(up)
     || !(f.fovY >= minFov && f.fovY <= maxFov)
     || glm::length(glm::cross(front, up)) < 1e-5)
    return false;
  cam.eye = eye;
  cam.ctr = eye + glm::normalize(front);
  cam.up = glm::normalize(up);
  cam.fov = f.fovY;
  return true;
}
}
