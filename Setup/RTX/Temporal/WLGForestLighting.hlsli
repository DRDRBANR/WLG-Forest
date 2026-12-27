#ifndef WLG_FOREST_LIGHTING
#define WLG_FOREST_LIGHTING

// The WLG primary-only pass returns linear scene radiance. Unreal applies
// fog, exposure, temporal reconstruction and the display transform later.
// World space is the forest renderer's Y-up frame, in metres.
float3 wlgSafeNormal(float3 n, float3 fallback)
{
  float len2 = dot(n, n);
  return len2 > 1e-8f && len2 < 1e8f ? n * rsqrt(len2) : fallback;
}

float3 wlgForestLighting(float3 pos, float3 V, float3 shading, float3 vertexNormal,
                         float3 base, float pixelMeters, bool foliage, bool snow)
{
  const float4 moon = FRAME_INFO.wlgMoon;
  if(moon.w > 1.5f)
    return snow ? float3(1.0f, 0.035f, 0.35f) : float3(0.018f, 0.018f, 0.018f);

  const float4 moonColor = FRAME_INFO.wlgMoonColor;
  const float4 sky = FRAME_INFO.wlgSky;
  const float3 up = float3(0.0f, 1.0f, 0.0f);
  const float invPi = 0.318309886f;
  float3 N = wlgSafeNormal(shading, up);
  float3 smoothN = wlgSafeNormal(vertexNormal, N);
  if(dot(N, smoothN) < 0.0f)
    smoothN = -smoothN;

  // Fade normal-map and cuticle detail before a pixel covers several needles.
  // Keep the smooth branch shape when the micro-normal ceases to be resolved.
  float coarse = smoothstep(0.004f, 0.042f, pixelMeters);
  N = wlgSafeNormal(lerp(N, smoothN, (foliage ? 0.72f : 0.28f) * coarse), smoothN);
  float3 albedo = saturate(base);
  // The spare scalar is independent of lamp count. Neutralize the pigment
  // before frost and illumination so sunset/lantern colors stay in the scene.
  float neutral = foliage && !snow ? saturate(FRAME_INFO.wlgLampColor[0].w) : 0.0f;
  if(snow)
  {
    // The SpeedTree loader folds both opaque slots into "bark". Use clean
    // powder albedo instead of the bark/ground tint, even underneath a bough.
    N = wlgSafeNormal(lerp(N, smoothN, 0.75f) + up * 0.26f, smoothN);
    // Soft drifts in world space. Project a shallow slope onto the cap
    // tangent plane and fade it as the footprint spreads at grazing angles.
    float surfaceMeters = pixelMeters / max(0.10f, abs(dot(V, N)));
    float relief = 0.055f * (1.0f - smoothstep(0.025f, 0.12f, surfaceMeters));
    float3 slope = float3(sin(dot(pos, float3(12.1f, 7.5f, -5.2f))), 0.0f,
                          sin(dot(pos, float3(6.7f, -8.4f, 15.1f))));
    N = wlgSafeNormal(N + relief * (slope - N * dot(N, slope)), N);
    albedo = float3(0.69f, 0.77f, 0.84f) * sky.w;
  }
  else if(foliage)
  {
    float luminance = dot(albedo, float3(0.2126f, 0.7152f, 0.0722f));
    albedo = lerp(albedo, float3(luminance, luminance, luminance), neutral);
    // A broad, world-locked breakup avoids screen-door snow or random sparkle.
    // The deposited layer is always weaker than the actual cap geometry.
    float clump = 0.5f + 0.5f * sin(dot(pos, float3(3.43f, 6.7f, -2.57f)))
                               * sin(dot(pos, float3(-5.3f, 1.8f, 4.92f)));
    float frost = smoothstep(0.24f, 0.91f, smoothN.y) * (0.055f + 0.10f * clump);
    albedo = lerp(albedo, float3(0.57f, 0.66f, 0.76f), saturate(frost * sky.w));
  }

  // Diffuse sky above, softer light returned by the surrounding snow below.
  float hemisphere = saturate(0.5f + 0.5f * N.y);
  float3 indirect = lerp(sky.xyz * float3(0.52f, 0.55f, 0.60f), sky.xyz, hemisphere);
  float3 L = wlgSafeNormal(moon.xyz, up);
  float3 moonDiffuse = moonColor.xyz * invPi;
  indirect += moonDiffuse * (0.22f * saturate(L.y) * (1.0f - hemisphere));
  // The snow field fills vertical trunks and the underside of branches.
  // Keep the zenith response and local lamp colour unchanged. This broad
  // lobe uses the same scene sky and moon, with no secondary ray.
  float bank = (1.0f - hemisphere) * (0.32f + 0.46f * (1.0f - abs(N.y)));
  indirect += (sky.xyz + 0.14f * moonDiffuse * saturate(L.y))
            * float3(0.79f, 0.88f, 0.97f) * bank * saturate(sky.w);
  float3 light = indirect * moonColor.w;

  // Approximate scattering through fine translucent sprays. Soften contrast
  // on distant needles without flattening the trunk or the snow silhouette.
  float ndl = dot(N, L);
  float wrap = foliage ? 0.27f + 0.28f * coarse : (snow ? 0.17f : 0.05f);
  float facing = saturate((ndl + wrap) / (1.0f + wrap));
  if(foliage)
  {
    float back = saturate(-dot(V, L));
    float through = saturate(-ndl) * (0.16f + 0.36f * back * back);
    float3 transmission = lerp(float3(0.78f, 1.08f, 0.69f), float3(1.0f, 1.0f, 1.0f), neutral);
    light += moonDiffuse * transmission * through;
    facing *= 0.83f;
  }
  light += moonDiffuse * facing;
  if(snow)
  {
    // Rough, broad moon sheen. Regularize the half vector when view and
    // light oppose each other; no per-crystal highlights or temporal seeds.
    float3 H = L + V;
    float nh = saturate(dot(N, H) * rsqrt(dot(H, H) + 0.08f));
    float nh4 = nh * nh * nh * nh;
    light += moonDiffuse * (0.095f * nh4 * nh4 * facing * (1.0f - 0.65f * coarse));
  }

  // UE point lights, already in linear RGB * candela. Cull before evaluating
  // the lobe. The quartic window reaches zero with zero slope at the edge.
  // 19 cm is the soft source radius authored for the trail lamps.
  [unroll]
  for(int i = 0; i < 8; ++i)
  {
    float4 lamp = FRAME_INFO.wlgLamp[i];
    float3 delta = lamp.xyz - pos;
    float d2 = dot(delta, delta);
    float radius2 = lamp.w * lamp.w;
    if(lamp.w > 0.0f && d2 < radius2)
    {
      float r2 = d2 / radius2;
      float window = 1.0f - r2 * r2;
      float influence = (invPi * window * window) / (d2 + 0.0361f);
      float cosine = dot(N, delta) * rsqrt(max(d2, 1e-6f));
      float lobe = saturate((cosine + wrap) / (1.0f + wrap));
      if(foliage)
        lobe += 0.22f * saturate(-cosine);
      light += FRAME_INFO.wlgLampColor[i].xyz * (influence * lobe);
    }
  }
  return albedo * light;
}
#endif
