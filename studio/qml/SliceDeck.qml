import QtQuick

Item {
    id: deck
    required property var studio
    property int target: 0
    required property color accent
    required property color glowTint
    readonly property string mode: studio.options.layout
    readonly property bool accordion: mode === "slice" || mode === "accordion" || mode === "expanding"
    readonly property int rowStep: alternatives.item ? alternatives.item.rowStep : 1
    readonly property bool collapsedIsland: mode === "island" && alternatives.item && !alternatives.item.islandOpen
    property real cursorPosition: target
    readonly property int capacity: 25
    readonly property real sideCount: (studio.options.visibleCount - 1) / 2
    readonly property real expanded: studio.options.expandedWidth * studio.options.selectedScale
    readonly property real collapsed: studio.options.sliceWidth
    readonly property real gap: Math.max(-collapsed * 0.55, studio.options.spacing - studio.options.overlap)
    readonly property real cardHeight: studio.options.cardHeight
    readonly property real slope: (mode === "slice" || mode === "expanding") ? Math.tan(studio.options.angle * Math.PI / 180) : 0
    readonly property real scaling: Math.min(1,
        Math.max(0.15, (width - 48) / (expanded + sideCount * 2 * (collapsed + gap) + Math.abs(slope * cardHeight) * 1.25)),
        Math.max(0.15, (height - 76) / (cardHeight * Math.max(1, studio.options.selectedScale))))
    property real wheelRemainder: 0
    signal applyRequested()
    signal selectionMoved(int position)

    function requestApply() {
        if (mode === "radial" && alternatives.item)
            alternatives.item.presentationItem.beginApply()
        else
            applyRequested()
    }

    function move(step) {
        if (studio.count < 2 || step === 0 ||
            (mode === "radial" && alternatives.item && alternatives.item.presentationItem.applying))
            return
        target += step
        selectionMoved(target)
    }

    Behavior on cursorPosition {
        enabled: !deck.studio.options.reduced
        NumberAnimation {
            duration: deck.studio.options.duration
            easing.type: deck.studio.options.spring ? Easing.OutBack : Easing.OutCubic
            easing.overshoot: 0.46
        }
    }

    Timer {
        id: wheelReset
        interval: 180
        onTriggered: deck.wheelRemainder = 0
    }

    WheelHandler {
        enabled: deck.mode !== "grid" && deck.mode !== "edge"
        onWheel: function(event) {
            const delta = event.angleDelta.y || event.angleDelta.x
            deck.wheelRemainder -= delta
            const steps = Math.trunc(deck.wheelRemainder / 120)
            deck.wheelRemainder -= steps * 120
            deck.move(steps)
            wheelReset.restart()
            event.accepted = true
        }
    }

    Connections {
        target: deck.studio
        function onCatalogChanged() { deck.target = deck.studio.position }
    }

    Loader {
        id: alternatives
        anchors.fill: parent
        active: !deck.accordion
        sourceComponent: OtherLayouts { deck: alternatives.parent }
    }

    Rectangle {
        anchors.centerIn: parent
        width: Math.min(deck.width - 12, 34 + deck.scaling * (deck.expanded +
            2 * deck.sideCount * (deck.collapsed + deck.gap) + Math.abs(deck.slope * deck.cardHeight)))
        height: 28 + deck.scaling * deck.cardHeight * Math.max(1, deck.studio.options.selectedScale)
        radius: 24
        z: -40
        visible: deck.accordion && deck.studio.count > 0 && opacity > 0
        color: deck.Window.window.surface
        opacity: deck.studio.options.solid ? 1 :
            deck.studio.options.blur ? Math.max(.74, deck.studio.options.backdrop) : deck.studio.options.backdrop
        FrostedPanel { anchors.fill: parent; deck: parent.parent }
    }

    Repeater {
        model: deck.accordion && deck.studio.count ? (deck.studio.count === 1 ? 1 : deck.capacity) : 0
        delegate: Item {
            id: tile
            required property int index
            readonly property int occurrence: index + deck.capacity *
                Math.floor((deck.cursorPosition - index) / deck.capacity + 0.5)
            readonly property real offset: occurrence - deck.cursorPosition
            readonly property real distance: Math.abs(offset)
            readonly property real focusAmount: Math.max(0, 1 - distance)
            readonly property real compression: deck.mode === "expanding" ? 1 - .30 * Math.max(0, 1 - Math.abs(distance - 1)) : 1
            readonly property real faceWidth: (deck.collapsed * compression * (1 - focusAmount) + deck.expanded * focusAmount) * deck.scaling
            readonly property real faceHeight: deck.cardHeight * (0.90 +
                (deck.studio.options.selectedScale - 0.90) * focusAmount) * deck.scaling
            readonly property real slant: deck.slope * faceHeight
            readonly property real travel: (Math.min(distance, 1) * (deck.expanded / 2 +
                deck.collapsed / 2 + deck.gap) + Math.max(0, distance - 1) *
                (deck.collapsed + deck.gap)) * deck.scaling

            x: deck.width / 2 + Math.sign(offset) * travel - width / 2
            y: deck.height / 2 - height / 2 + (deck.mode === "expanding" ? Math.min(distance, deck.sideCount) * 5 : 0)
            width: faceWidth + Math.abs(slant) + 40
            height: faceHeight + 40
            opacity: Math.max(0, Math.min(1, (deck.sideCount + 0.72 - distance) / 0.72))
            visible: opacity > 0
            z: focusAmount * 20 - distance

            Image {
                id: preview
                visible: false
                asynchronous: true
                retainWhileLoading: false
                source: deck.studio.catalogVersion >= 0 && tile.distance <= deck.sideCount + 3 ? deck.studio.preview(tile.occurrence) : ""
            }

            ShaderEffect {
                anchors.fill: parent
                property var wallpaper: preview
                property size canvasSize: Qt.size(width, height)
                property size cardSize: Qt.size(tile.faceWidth, tile.faceHeight)
                property size imageSize: Qt.size(Math.max(1, preview.sourceSize.width), Math.max(1, preview.sourceSize.height))
                property real skew: tile.slant
                property real hexagon: 0
                property real inactiveBrightness: .52
                property real frosted: 0
                property color accentColor: deck.accent
                property color glowColor: deck.glowTint
                property real radius: deck.studio.options.radius * deck.scaling
                property real borderSize: deck.studio.options.border * deck.scaling
                property real emphasis: tile.focusAmount
                property real shadowStrength: deck.studio.options.shadow
                property real glowStrength: deck.studio.options.glow
                property real ready: preview.status === Image.Ready ? 1 : 0
                fragmentShader: "slice.frag.qsb"
            }

            HoverHandler {
                cursorShape: Qt.PointingHandCursor
                onHoveredChanged: if (hovered && deck.studio.options.hoverExpand && Math.abs(tile.occurrence - deck.target) === 1)
                    deck.move(tile.occurrence - deck.target)
            }

            TapHandler {
                enabled: tile.distance <= deck.sideCount + 0.5
                onTapped: function(point) {
                    deck.forceActiveFocus()
                    const localX = point.position.x - tile.width / 2
                    const localY = point.position.y - tile.height / 2
                    if (Math.abs(localY) <= tile.faceHeight / 2 &&
                        Math.abs(localX - localY * deck.slope) <= tile.faceWidth / 2) {
                        deck.move(tile.occurrence - deck.target)
                        if (deck.studio.options.singleClick) deck.applyRequested()
                    }
                }
                onDoubleTapped: if (!deck.studio.options.singleClick && tile.occurrence === deck.target) deck.applyRequested()
            }
        }
    }
}
