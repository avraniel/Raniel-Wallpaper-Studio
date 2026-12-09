import QtQuick

Item {
    id: tile
    required property var deck
    required property int position
    property bool hex: false
    property bool activePreview: true
    property bool reflection: false
    property real focusAmount: position === deck.target ? 1 : 0
    property alias hovered: hover.hovered
    property real effects: 1

    function choose(apply) {
        deck.forceActiveFocus()
        deck.move(position - deck.target)
        if (apply)
            deck.applyRequested()
    }

    Image {
        id: preview
        visible: false
        asynchronous: true
        retainWhileLoading: true
        source: tile.activePreview && tile.deck.studio.catalogVersion >= 0 ? (tile.width > 370 ? tile.deck.studio.preview(tile.position) : tile.deck.studio.thumbnail(tile.position)) : ""
    }

    ShaderEffect {
        id: face
        anchors.fill: parent
        anchors.margins: -21
        property var wallpaper: preview
        property size canvasSize: Qt.size(width, height)
        property size cardSize: Qt.size(Math.max(1, tile.width), Math.max(1, tile.height))
        property size imageSize: Qt.size(Math.max(1, preview.sourceSize.width), Math.max(1, preview.sourceSize.height))
        property real skew: 0
        property real hexagon: tile.hex ? 1 : 0
        property real inactiveBrightness: tile.deck.mode === "grid" || tile.deck.mode === "hex" ? .82 : .64
        property real frosted: 0
        property color accentColor: tile.deck.accent
        property color glowColor: tile.deck.glowTint
        property real radius: tile.deck.studio.options.radius
        property real borderSize: tile.deck.studio.options.border
        property real emphasis: tile.focusAmount
        property real shadowStrength: tile.deck.studio.options.shadow * tile.effects
        property real glowStrength: tile.deck.studio.options.glow * tile.effects
        property real ready: preview.status === Image.Ready ? 1 : 0
        fragmentShader: "slice.frag.qsb"
    }

    Image {
        anchors.top: parent.bottom
        anchors.topMargin: 3
        width: tile.width
        height: tile.height * .30
        source: tile.reflection ? preview.source : ""
        visible: tile.reflection
        opacity: .14
        asynchronous: true
        fillMode: Image.PreserveAspectCrop
        transform: Scale { origin.y: tile.height * .15; yScale: -1 }
    }

    HoverHandler { id: hover; cursorShape: Qt.PointingHandCursor }
    TapHandler {
        onTapped: tile.choose(tile.deck.studio.options.singleClick)
        onDoubleTapped: if (!tile.deck.studio.options.singleClick) tile.choose(true)
    }
}
