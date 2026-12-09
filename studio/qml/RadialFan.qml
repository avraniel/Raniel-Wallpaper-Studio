import QtQuick

Item {
    id: fan
    objectName: "radialFan"
    required property var deck
    readonly property var studio: deck.studio
    clip: true
    readonly property int capacity: 17
    readonly property real halfTurn: Math.PI / 2
    readonly property real selectedArc: (.47 + Math.abs(studio.options.angle) * .012)
    readonly property real sideArc: Math.max(.19, .27 + studio.options.spacing * .003)
    property real reveal: 0
    readonly property bool applying: expansion.running

    function boundary(offset) {
        const distance = Math.abs(offset)
        return Math.sign(offset) * (Math.min(.5, distance) * selectedArc +
            Math.max(0, distance - .5) * sideArc)
    }

    function positionAt(point) {
        const angle = Math.atan2(point.y - height / 2, width - point.x)
        const distance = Math.abs(angle)
        const offset = distance <= selectedArc / 2 ? distance / selectedArc :
            .5 + (distance - selectedArc / 2) / sideArc
        return Math.round(deck.cursorPosition + Math.sign(angle) * offset)
    }

    function beginApply() {
        if (applying || !studio.count)
            return
        if (studio.options.reduced || studio.count === 1 || studio.selectedVideo)
            deck.applyRequested()
        else
            expansion.start()
    }

    NumberAnimation {
        id: expansion
        target: fan
        property: "reveal"
        from: 0
        to: 1
        duration: Math.min(650, studio.options.duration)
        easing.type: Easing.InOutCubic
        onFinished: {
            fan.deck.applyRequested()
            fan.reveal = 0
        }
    }

    Connections {
        target: fan.deck.Window.window
        function onVisibleChanged() {
            if (!target.visible) {
                expansion.stop()
                fan.reveal = 0
            }
        }
    }

    Rectangle {
        anchors.fill: parent
        color: fan.deck.Window.window.surface
    }

    Repeater {
        model: studio.count > 1 ? fan.capacity : studio.count
        Item {
            id: wedge
            required property int index
            readonly property int position: index + fan.capacity *
                Math.floor((fan.deck.cursorPosition - index) / fan.capacity + .5)
            readonly property real offset: position - fan.deck.cursorPosition
            readonly property real startAngle: studio.count === 1 ? -fan.halfTurn : fan.boundary(offset - .5)
            readonly property real endAngle: studio.count === 1 ? fan.halfTurn : fan.boundary(offset + .5)
            readonly property bool expanding: position === fan.deck.target && fan.reveal > 0
            readonly property real focusAmount: Math.max(0, 1 - Math.abs(offset))
            anchors.fill: parent
            z: expanding ? 1 : 0
            visible: expanding || (startAngle < fan.halfTurn && endAngle > -fan.halfTurn)

            Image {
                id: texture
                visible: false
                source: studio.catalogVersion >= 0 && (wedge.visible || Math.abs(wedge.offset) < 7) ? studio.preview(wedge.position) : ""
                asynchronous: true
                retainWhileLoading: false
            }

            ShaderEffect {
                anchors.fill: parent
                property var wallpaper: texture
                property size viewport: Qt.size(width, height)
                property size imageSize: Qt.size(Math.max(1, texture.sourceSize.width), Math.max(1, texture.sourceSize.height))
                property real angleStart: wedge.expanding ? wedge.startAngle +
                    (-fan.halfTurn - wedge.startAngle) * fan.reveal : wedge.startAngle
                property real angleEnd: wedge.expanding ? wedge.endAngle +
                    (fan.halfTurn - wedge.endAngle) * fan.reveal : wedge.endAngle
                property real emphasis: wedge.expanding ? 1 : wedge.focusAmount
                property real ready: texture.status === Image.Ready ? 1 : 0
                property color seam: fan.deck.accent
                fragmentShader: "radial.frag.qsb"
            }
        }
    }

    Item {
        id: dial
        objectName: "radialCounter"
        readonly property real radius: Math.max(34, Math.min(92, fan.height * .069))
        readonly property color accent: fan.deck.accent
        readonly property string indexLabel: String(studio.ordinal).padStart(2, "0")
        readonly property string filterLabel: studio.mediaFilter === "videos" ? "VIDEOS" :
            studio.mediaFilter === "static" ? "STATIC" : "ALL WALLPAPERS"
        x: fan.width - radius
        y: fan.height / 2 - radius
        width: radius * 2
        height: width
        z: 2
        opacity: 1 - fan.reveal
        visible: studio.count > 0 && opacity > 0

        Rectangle {
            anchors.fill: parent
            anchors.margins: 2
            radius: width / 2
            color: Qt.tint(fan.deck.Window.window.surface, Qt.rgba(dial.accent.r, dial.accent.g, dial.accent.b, .12))
            border.color: Qt.darker(dial.accent, 2.8)
        }

        Repeater {
            model: 33
            Rectangle {
                required property int index
                readonly property real angle: Math.PI / 2 + index * Math.PI / 32
                width: index % 4 === 0 ? 2 : 1
                height: width
                radius: width / 2
                x: dial.radius + Math.cos(angle) * dial.radius - width / 2
                y: dial.radius + Math.sin(angle) * dial.radius - height / 2
                color: Qt.darker(dial.accent, index % 4 === 0 ? 1.7 : 2.7)
            }
        }

        Rectangle {
            readonly property real angle: Math.PI + Math.max(-.45, Math.min(.45,
                (fan.deck.target - fan.deck.cursorPosition) * fan.selectedArc))
            width: 5
            height: width
            radius: width / 2
            x: dial.radius + Math.cos(angle) * dial.radius - width / 2
            y: dial.radius + Math.sin(angle) * dial.radius - height / 2
            color: dial.accent
        }

        Column {
            x: dial.radius * .09
            width: dial.radius * .88
            anchors.verticalCenter: parent.verticalCenter
            spacing: 2

            Text {
                width: parent.width
                text: dial.indexLabel
                horizontalAlignment: Text.AlignHCenter
                color: fan.deck.Window.window.ink
                font.pixelSize: dial.radius * .37
                font.weight: Font.Bold
                minimumPixelSize: 10
                fontSizeMode: Text.HorizontalFit
            }
            Text {
                width: parent.width
                text: dial.filterLabel
                horizontalAlignment: Text.AlignHCenter
                color: fan.deck.Window.window.muted
                font.pixelSize: dial.radius * .10
                font.weight: Font.DemiBold
            }
            Text {
                width: parent.width
                text: "/ " + studio.count
                horizontalAlignment: Text.AlignHCenter
                color: dial.accent
                font.pixelSize: dial.radius * .12
            }
        }
    }

    TapHandler {
        enabled: studio.count > 0 && !fan.applying
        onTapped: function(point) {
            fan.deck.forceActiveFocus()
            if (studio.count > 1)
                fan.deck.move(fan.positionAt(point.position) - fan.deck.target)
            if (studio.options.singleClick)
                fan.beginApply()
        }
        onDoubleTapped: if (!studio.options.singleClick) fan.beginApply()
    }
}
