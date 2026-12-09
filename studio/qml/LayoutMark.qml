import QtQuick

Item {
    id: mark
    required property string mode
    required property color accent
    readonly property bool matrix: ["grid", "hex", "edge"].indexOf(mode) >= 0

    Repeater {
        model: mark.matrix ? (mark.mode === "edge" ? 3 : 8) : mark.mode === "island" ? 1 : 5
        Rectangle {
            required property int index
            readonly property bool selected: index === (mark.matrix ? 1 : mark.mode === "island" ? 0 : 2)
            color: selected ? mark.accent : Qt.darker(mark.accent, 2.55)
            radius: mark.mode === "island" ? 10 : mark.mode === "hex" ? 5 : 2
            width: mark.mode === "edge" ? 12 : mark.matrix ? 14 : mark.mode === "island" ? 40 :
                selected ? (mark.mode === "slice" || mark.mode === "accordion" || mark.mode === "expanding" ? 27 : 20) : 9
            height: mark.mode === "edge" ? 6 : mark.matrix ? 8 : mark.mode === "island" ? 13 :
                selected ? 20 : mark.mode === "cover" || mark.mode === "dock" || mark.mode === "floating" ? 10 : 16
            x: mark.mode === "edge" ? 11 : mark.matrix ? 5 + (index % 4) * 16 +
                (mark.mode === "hex" && index >= 4 ? 5 : 0) : mark.mode === "island" ? 18 :
                selected ? (mark.width - width) / 2 : index < 2 ? 5 + index * 10 : 52 + (index - 3) * 10
            y: mark.mode === "edge" ? 1 + index * 8 : mark.matrix ? 3 + Math.floor(index / 4) * 10 :
                ["cinema", "cinematic"].includes(mark.mode) && !selected ? 16 :
                (mark.height - height) / 2 + (mark.mode === "radial" ? Math.abs(index - 2) * 3 : 0)
            rotation: mark.mode === "radial" ? (index - 2) * 18 : 0
            transform: Matrix4x4 {
                matrix: Qt.matrix4x4(1, ["slice", "expanding"].includes(mark.mode) ? -.27 : 0, 0, 0,
                                    0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1)
            }
        }
    }
}
