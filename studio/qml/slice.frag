#version 440
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;
layout(std140, binding = 0) uniform Parameters {
    mat4 qt_Matrix;
    float qt_Opacity;
    vec2 canvasSize;
    vec2 cardSize;
    vec2 imageSize;
    float skew;
    float radius;
    float borderSize;
    float emphasis;
    float shadowStrength;
    float glowStrength;
    float ready;
    float hexagon;
    float inactiveBrightness;
    float frosted;
    vec4 accentColor;
    vec4 glowColor;
};
layout(binding = 1) uniform sampler2D wallpaper;

void main() {
    vec2 point = (qt_TexCoord0 - 0.5) * canvasSize;
    float slope = skew / cardSize.y;
    float normal = inversesqrt(1.0 + slope * slope);
    float rounding = min(radius, min(cardSize.x, cardSize.y) * 0.3);
    vec2 inner = vec2(cardSize.x * 0.5 * normal, cardSize.y * 0.5) - rounding;
    vec2 distances = abs(vec2((point.x - point.y * slope) * normal, point.y)) - inner;
    float distanceToCard = length(max(distances, 0.0))
        + min(max(distances.x, distances.y), 0.0) - rounding;
    if (hexagon > 0.5) {
        float diagonal = cardSize.x / (2.0 * cardSize.y);
        distanceToCard = max(abs(point.y) - cardSize.y * 0.5,
            (abs(point.x) + abs(point.y) * diagonal - cardSize.x * 0.5) * inversesqrt(1.0 + diagonal * diagonal));
    }
    float aa = max(fwidth(distanceToCard), 0.65);
    float coverage = 1.0 - smoothstep(-aa, aa, distanceToCard);
    float outside = max(distanceToCard, 0.0);
    float shadow = exp(-outside * 0.19) * shadowStrength * 0.58;
    float glow = exp(-outside * 0.13) * glowStrength * emphasis * 0.62;
    float fade = 1.0 - smoothstep(13.0, 20.0, outside);
    float halo = max(shadow, glow) * fade;

    // Cover the complete bounding box, then mask it. Wallpaper coordinates are unskewed.
    vec2 bounds = cardSize + vec2(abs(skew), 0.0);
    float cover = max(bounds.x / imageSize.x, bounds.y / imageSize.y);
    vec2 imageUV = point / (imageSize * cover) + 0.5;
    vec3 sampleColor = texture(wallpaper, imageUV).rgb;
    if (frosted > 0.5) {
        sampleColor *= .2;
        for (int i = 0; i < 8; ++i) {
            float angle = float(i) * .785398;
            vec2 shift = vec2(cos(angle), sin(angle)) * .055;
            sampleColor += .1 * texture(wallpaper, clamp(imageUV + shift, 0.0, 1.0)).rgb;
        }
        sampleColor = mix(vec3(.085, .057, .083), sampleColor, .45);
    }
    vec3 image = mix(vec3(0.13, 0.09, 0.11), sampleColor, ready);
    image *= mix(inactiveBrightness, 1.0, emphasis);
    vec3 border = mix(vec3(0.35, 0.27, 0.30), accentColor.rgb, emphasis);
    float stroke = smoothstep(-borderSize - aa, -borderSize + aa, distanceToCard)
                 * step(0.01, borderSize);
    vec3 color = mix(image, border, stroke);
    vec3 haloColor = glowColor.rgb * glow / max(shadow + glow, 0.001);
    fragColor = vec4(color * coverage + haloColor * halo * (1.0 - coverage),
                     coverage + halo * (1.0 - coverage)) * qt_Opacity;
}
