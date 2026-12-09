#version 440
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;
layout(std140, binding = 0) uniform Parameters {
    mat4 qt_Matrix;
    float qt_Opacity;
    vec2 viewport;
    vec2 imageSize;
    float angleStart;
    float angleEnd;
    float emphasis;
    float ready;
    vec4 seam;
};
layout(binding = 1) uniform sampler2D wallpaper;

void main() {
    vec2 pixel = qt_TexCoord0 * viewport;
    vec2 ray = vec2(viewport.x - pixel.x, pixel.y - viewport.y * 0.5);
    float angle = atan(ray.y, max(ray.x, 0.001));
    if (angle < angleStart || angle >= angleEnd)
        discard;

    float cover = max(viewport.x / imageSize.x, viewport.y / imageSize.y);
    vec2 uv = (pixel - viewport * 0.5) / (imageSize * cover) + 0.5;
    vec3 artwork = mix(vec3(0.10, 0.075, 0.10), texture(wallpaper, uv).rgb, ready);
    artwork *= mix(0.55, 1.0, emphasis);
    float distanceToSeam = min(angle - angleStart, angleEnd - angle) * length(ray);
    float line = 1.0 - smoothstep(0.20, 1.25, distanceToSeam);
    fragColor = vec4(mix(artwork, seam.rgb, line * mix(0.23, 0.55, emphasis)), 1.0) * qt_Opacity;
}
