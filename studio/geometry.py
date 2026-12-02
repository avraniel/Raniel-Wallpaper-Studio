"""Shared settings and reference geometry for the slice layout."""
# key, control label, minimum, maximum, increment, default
GEOMETRY = [
    ("angle", "Card angle", -30, 30, 1, -14),
    ("sliceWidth", "Slice width", 28, 180, 1, 76),
    ("expandedWidth", "Expanded width", 320, 1200, 1, 714),
    ("cardHeight", "Card height", 140, 600, 1, 338),
    ("spacing", "Spacing", 0, 40, 1, 10),
    ("overlap", "Overlap", 0, 24, 1, 0),
    ("radius", "Corner radius", 0, 24, 1, 10),
    ("border", "Border thickness", 0, 4, .25, 1.25),
    ("selectedScale", "Selected scale", .75, 1.25, .01, 1.04),
    ("visibleCount", "Visible cards", 3, 11, 2, 7),
    ("glass", "Toolbar opacity", .35, 1, .01, .86),
    ("backdrop", "Backdrop opacity", 0, .9, .01, 0.0),
    ("shadow", "Shadow intensity", 0, 1, .01, .58),
    ("glow", "Selected glow", 0, 1, .01, .44),
    ("position", "Screen position", 0, 1, .01, .63),
    ("duration", "Animation duration", 80, 650, 10, 260),
]
DEFAULTS = {key: default for key, _, _, _, _, default in GEOMETRY}
DEFAULTS.update(toolbar=True, reduced=False, spring=False)


def cyclic_index(position, count):
    return position % count if count else -1

