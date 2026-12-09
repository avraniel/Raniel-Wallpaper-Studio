"""Picker layout and theme identities, plus portable preset validation."""
import math

from PySide6.QtGui import QColor

from studio.geometry import DEFAULTS as GEOMETRY_DEFAULTS, GEOMETRY

LAYOUTS = {
    "slice": "Parallelogram Slice",
    "accordion": "Straight Accordion",
    "cover": "Cinematic Cover Flow",
    "glass": "Floating Glass Bar",
    "dock": "Wallpaper Dock",
    "hex": "Hexagonal Honeycomb",
    "grid": "Spotlight Grid",
    "edge": "Vertical Edge Picker",
    "cinema": "Fullscreen Cinematic",
    "island": "Dynamic Island Picker",
    "radial": "Radial Fan",
    "expanding": "Expanding Accordion",
    "floating": "Floating Carousel",
    "cinematic": "Cinematic Fullscreen",
}
THEMES = {
    "obsidian": ("Obsidian Red Glass", "#fc748e", "#c82949"),
    "adaptive": ("Cinematic Adaptive Glass", "#96b8ff", "#456dc9"),
    "cyberpunk": ("Cyberpunk Crimson", "#ff466a", "#e12252"),
}
DEFAULTS = dict(GEOMETRY_DEFAULTS, layout="slice", theme="obsidian", accent="",
                solid=False, blur=False, reflections=False, edgeRight=False, purple=True, perspective=True,
                singleClick=False, hoverExpand=False, islandDrag=True, appliedNotice=True,
                videoPauseBattery=True, videoPauseFullscreen=True,
                wallpaperTransition=0, wallpaperTransitionDuration=500)
RANGES = {key: (minimum, maximum) for key, _, minimum, maximum, _, _ in GEOMETRY}
RANGES.update(wallpaperTransition=(0, 5), wallpaperTransitionDuration=(100, 3000))


def option_value(key, value):
    default = DEFAULTS[key]
    if key in RANGES:
        low, high = RANGES[key]
        numeric = float(value)
        if not math.isfinite(numeric):
            raise ValueError(f"{key} must be finite")
        numeric = max(low, min(high, numeric))
        if key == "visibleCount":
            return 3 + round((numeric - 3) / 2) * 2
        return type(default)(numeric)
    if type(value) is not type(default):
        raise ValueError(f"Invalid value for {key}")
    if key == "layout" and value not in LAYOUTS or key == "theme" and value not in THEMES:
        raise ValueError(f"Unknown {key}")
    if key == "accent" and value:
        color = QColor(value)
        if not color.isValid():
            raise ValueError("Enter a color such as #fc748e")
        return color.name()
    return value


def preset_options(record):
    if not isinstance(record, dict) or record.get("version") != 1 or not isinstance(record.get("options"), dict):
        raise ValueError("Invalid picker preset")
    return {key: option_value(key, record["options"].get(key, default))
            for key, default in DEFAULTS.items()}

