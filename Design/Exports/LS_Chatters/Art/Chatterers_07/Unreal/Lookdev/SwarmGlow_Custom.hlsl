// UE Material Custom node body. Output CMOT Float4.
// Power and Kind are scalar VertexInterpolator outputs (ISM data 0 and 1).
// NormalWS = PixelNormalWS, ToEyeWS = CameraVectorWS.
// RGB -> Emissive Color, A -> Opacity. Additive, Unlit, one-sided.
float role = floor(Kind + 0.5);
float3 tint = float3(1.0, 0.49, 0.105);
if (role == 1.0) tint = float3(1.0, 0.62, 0.23);
if (role == 2.0) tint = float3(1.0, 0.80, 0.46);
if (role == 3.0) tint = float3(1.0, 0.88, 0.61);
if (role == 4.0) tint = float3(1.0, 0.55, 0.14);
float facing = saturate(dot(normalize(NormalWS), normalize(ToEyeWS)));
float rim = facing * facing;
float core = rim * rim * rim;
float gain = (role == 3.0) ? 4.2 : ((role == 4.0) ? 1.55 : 2.0);
return float4(tint * max(Power, 0.0) * gain, lerp(rim, core, 0.72));
