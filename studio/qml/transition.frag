#version 440
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;

layout(std140, binding = 0) uniform Parameters {
    mat4 qt_Matrix;
    float qt_Opacity;
    float progress;
    float effectMode;
    float displayAspect;
    float oldAspect;
    float newAspect;
};

layout(binding = 1) uniform sampler2D oldTexture;
layout(binding = 2) uniform sampler2D newTexture;

vec2 cover(vec2 uv, float aspect) {
    vec2 scale = vec2(min(1.0, displayAspect / aspect), min(1.0, aspect / displayAspect));
    return (uv - 0.5) * scale + 0.5;
}

void main() {
    vec2 uv = qt_TexCoord0;
    float p = clamp(progress, 0.0, 1.0);
    vec2 from = uv;
    vec2 to = uv;
    float mask = p;
    if (effectMode == 2.0) {
        from.x += p;
        to.x -= 1.0 - p;
        mask = step(1.0 - p, uv.x);
    } else if (effectMode == 3.0) {
        float position = dot(uv, vec2(0.65, 0.35));
        mask = 1.0 - smoothstep(p - 0.018, p + 0.018, position);
    } else if (effectMode == 4.0) {
        vec2 radius = vec2(displayAspect, 1.0);
        float distanceFromCenter = length((uv - 0.5) * radius) / length(radius * 0.5);
        mask = 1.0 - smoothstep(p - 0.022, p + 0.022, distanceFromCenter);
    } else if (effectMode == 5.0) {
        from = 0.5 + (uv - 0.5) / (1.0 + 0.08 * p);
        to = 0.5 + (uv - 0.5) / (1.0 + 0.24 * (1.0 - p));
        mask = smoothstep(0.12, 0.94, p);
    }
    if (p <= 0.0) mask = 0.0;
    if (p >= 1.0) mask = 1.0;
    vec3 previous = texture(oldTexture, clamp(cover(from, oldAspect), 0.0, 1.0)).rgb;
    vec3 next = texture(newTexture, clamp(cover(to, newAspect), 0.0, 1.0)).rgb;
    fragColor = vec4(mix(previous, next, mask), 1.0) * qt_Opacity;
}
