// WLG FT-95 | Unreal Material Custom expression body
// Output CMOT Float3. Colors in linear space. MaskUV = TexCoord[1].
// Set FlipMaskV to 1 only when the importer inverts the second UV axis.
float top = saturate(MaskUV.x);
float low = saturate(lerp(MaskUV.y, 1.0 - MaskUV.y, saturate(FlipMaskV)));
float speckle = saturate(FrostNoise);
float cap = saturate(SnowAmount) * top * lerp(0.52, 1.0, speckle);
float rime = saturate(RimeAmount) * low * smoothstep(0.24, 0.84, speckle);
float coverage = 1.0 - (1.0 - cap) * (1.0 - rime);
return lerp(BaseColor.rgb, SnowColor.rgb, coverage);
