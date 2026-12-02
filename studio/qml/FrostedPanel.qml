import QtQuick

Loader {
    id: frost
    required property var deck
    active: deck.studio.options.blur && !deck.studio.options.solid && deck.studio.count > 0
    sourceComponent: ShaderEffect {
        property var wallpaper: preview
        property size canvasSize: Qt.size(width, height)
        property size cardSize: Qt.size(Math.max(1, width), Math.max(1, height))
        property size imageSize: Qt.size(Math.max(1, preview.sourceSize.width), Math.max(1, preview.sourceSize.height))
        property real skew: 0
        property real hexagon: 0
        property real inactiveBrightness: 1
        property real frosted: 1
        property color accentColor: frost.deck.accent
        property color glowColor: frost.deck.glowTint
        property real radius: Math.max(0, frost.parent.radius - 1)
        property real borderSize: 0
        property real emphasis: 1
        property real shadowStrength: 0
        property real glowStrength: 0
        property real ready: preview.status === Image.Ready ? 1 : 0
        opacity: .73
        fragmentShader: "slice.frag.qsb"

        Image {
            id: preview
            visible: false
            asynchronous: true
            retainWhileLoading: true
            source: frost.deck.studio.catalogVersion >= 0 ? frost.deck.studio.thumbnail(frost.deck.target) : ""
        }
    }
}
