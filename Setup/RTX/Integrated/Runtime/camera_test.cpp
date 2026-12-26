#include "WLGCamera.hpp"
#include "WLGProjection.h"
#include <glm/ext/matrix_transform.hpp>
#include <glm/ext/matrix_clip_space.hpp>
#include <cassert>
#include <limits>

struct Vec { double X,Y,Z; };
struct Pose { glm::dvec3 eye,ctr,up; double fov; };

int main()
{
  WLGFrame f{};
  f.width = 1600;
  f.height = 900;
  Pose cam{};
  assert(WLGProjection::Camera(f, Vec{-10600,-3800,338}, Vec{1,0,0}, Vec{0,0,1}, -2., 1., 16./9.));
  assert(wlg_host::cameraPose(f, cam, 1., 175.));
  assert(glm::distance(cam.eye, glm::dvec3(-106., 5.38, -38.)) < 1e-5);
  auto view = glm::lookAtRH(cam.eye,cam.ctr,cam.up);
  auto proj = glm::perspectiveRH_ZO(glm::radians(cam.fov), 16./9., .01, 100000.);
  proj[1][1] *= -1.;
  // +Y in UE is right and +Z is up. A projection mismatch shows as a
  // mirrored tree or a vertical offset against the porch.
  auto p = proj * view * glm::dvec4(cam.eye + glm::dvec3(10.,2.,3.), 1.);
  assert(std::abs(p.x/p.w - .3) < 1e-5);
  assert(std::abs(p.y/p.w + .2 * 16./9.) < 1e-5);
  f.fovY = std::numeric_limits<float>::quiet_NaN();
  assert(!wlg_host::cameraPose(f, cam, 1., 175.));
  f.fovY = 60;
  f.forward[0] = 0;
  f.forward[1] = 1;
  assert(!wlg_host::cameraPose(f, cam, 1., 175.));
  f.forward[1] = 0;
  f.forward[2] = 1;
  assert(wlg_host::cameraPose(f, cam, 1., 175.));
  f.eye[2] = std::numeric_limits<float>::infinity();
  assert(!wlg_host::cameraPose(f, cam, 1., 175.));
}
