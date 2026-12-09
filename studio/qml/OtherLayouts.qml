import QtQuick
import QtQuick.Controls.Basic

Item {
    id: layouts
    required property var deck
    readonly property var studio: deck.studio
    readonly property string mode: deck.mode
    readonly property int rowStep: mode === "grid" && presentation.item ? presentation.item.columns : 1
    readonly property alias presentationItem: presentation.item
    property bool islandOpen: false
    readonly property bool compact: deck.Window.window.configuring
    readonly property color panel: deck.Window.window.glass

    onModeChanged: islandOpen = false
    Connections {
        target: deck.Window.window
        function onVisibleChanged() {
            if (!target.visible)
                layouts.islandOpen = false
            else if (layouts.mode === "edge" && presentation.item)
                presentation.item.enter()
        }
    }

    Loader {
        id: presentation
        anchors.fill: parent
        sourceComponent: {
            switch (layouts.mode) {
            case "grid": return spotlight
            case "edge": return edge
            case "hex": return honeycomb
            case "cinema": return cinema
            case "radial": return radial
            case "floating":
            case "cinematic": return animated
            case "island": return island
            default: return rail
            }
        }
    }

    component Panel: Rectangle {
        color: layouts.panel
        radius: layouts.deck.Window.window.cyberpunk ? 9 : 24
        border.color: Qt.tint("#42303e", Qt.rgba(layouts.deck.accent.r, layouts.deck.accent.g, layouts.deck.accent.b, .22))
        FrostedPanel { anchors.fill: parent; anchors.margins: 1; deck: layouts.deck }
    }

    Component {
        id: rail
        Item {
            id: strip
            readonly property bool cover: layouts.mode === "cover"
            readonly property bool dock: layouts.mode === "dock"
            readonly property int capacity: 17
            readonly property int sides: (studio.options.visibleCount - 1) / 2
            readonly property real cardWidth: Math.max(12, cover ? Math.min(width * .36, 490, height * .90) :
                Math.min(width / (2 * sides + 1) - 13, dock ? 124 : 190, height * .46))
            readonly property real cardHeight: cardWidth * .60

            Panel {
                visible: !strip.cover
                width: Math.min(strip.width - 18, (strip.cardWidth + 12) * (strip.sides * 2 + 1) + 35)
                height: strip.cardHeight + (strip.dock ? 38 : 32)
                anchors.centerIn: parent
            }

            Repeater {
                model: studio.count > 1 ? strip.capacity : (studio.count ? 1 : 0)
                WallpaperTile {
                    id: railTile
                    required property int index
                    deck: layouts.deck
                    position: index + strip.capacity * Math.floor((deck.cursorPosition - index) / strip.capacity + .5)
                    readonly property real offset: position - deck.cursorPosition
                    readonly property real distance: Math.abs(offset)
                    readonly property real lift: strip.dock && hovered ? 1.32 : strip.dock ? 1 + .19 * focusAmount : 1
                    width: strip.cardWidth
                    height: strip.cardHeight
                    focusAmount: Math.max(0, 1 - distance)
                    reflection: strip.dock && studio.options.reflections
                    scale: strip.cover ? Math.pow(.79, Math.min(distance, 7)) : lift
                    x: strip.width / 2 - width / 2 + (strip.cover ?
                        Math.sign(offset) * width * (.55 * Math.min(distance, 1) + .29 * Math.max(0, distance - 1)) :
                        offset * (width + 12))
                    y: strip.height / 2 - height / 2 - (scale - 1) * height * .45
                    z: strip.dock && hovered ? 30 : 20 - distance
                    visible: distance < strip.sides + 1
                    opacity: Math.max(0, Math.min(1, strip.sides + 1 - distance))
                    transform: Rotation {
                        origin.x: railTile.width / 2
                        origin.y: railTile.height / 2
                        axis.y: 1
                        axis.z: 0
                        angle: strip.cover && studio.options.perspective ? -Math.max(-1, Math.min(1, railTile.offset)) * 52 : 0
                    }
                    Behavior on scale {
                        enabled: strip.dock && !studio.options.reduced
                        NumberAnimation { duration: 155; easing.type: Easing.OutCubic }
                    }
                }
            }
        }
    }

    Component {
        id: radial
        RadialFan { deck: layouts.deck }
    }

    Component {
        id: animated
        Item {
            id: stage
            readonly property bool cinema: layouts.mode === "cinematic"
            readonly property int capacity: Math.min(17, studio.count)
            readonly property real sides: Math.min((capacity - 1) / 2, (studio.options.visibleCount - 1) / 2)
            readonly property real entrance: layouts.deck.Window.window.visible ? 1 : 0
            readonly property real thumbWidth: Math.min(112, (width - 20) / Math.max(3, studio.options.visibleCount + 5))
            clip: cinema

            Panel {
                anchors.fill: parent
                anchors.margins: stage.cinema ? 0 : 14
                visible: stage.cinema
            }

            Repeater {
                model: stage.capacity
                WallpaperTile {
                    id: card
                    required property int index
                    deck: layouts.deck
                    position: index + stage.capacity * Math.floor((deck.cursorPosition - index) / stage.capacity + .5)
                    readonly property real offset: position - deck.cursorPosition
                    readonly property real distance: Math.abs(offset)
                    readonly property real expansion: focusAmount * phase
                    property real phase: stage.entrance
                    focusAmount: Math.max(0, 1 - distance)
                    activePreview: visible || distance <= stage.sides + 2
                    width: stage.cinema ? stage.thumbWidth + (stage.width - stage.thumbWidth) * expansion :
                        Math.min(stage.width * .34, stage.height * 1.10)
                    height: stage.cinema ? stage.thumbWidth * .6 + (stage.height - stage.thumbWidth * .6) * expansion :
                        width * .59
                    scale: stage.cinema ? 1 : Math.max(.54, 1 - .13 * distance)
                    x: stage.width / 2 - width / 2 + phase * (stage.cinema ? offset * (stage.thumbWidth + 10) : offset * width * .57)
                    y: stage.cinema ? (1 - expansion) * (stage.height - stage.thumbWidth * .6 - 20) :
                        (stage.height - height) / 2 + Math.min(distance, 5) * 11 + (1 - phase) * 22
                    z: stage.cinema ? (focusAmount > .99 ? 0 : 1 + focusAmount) : 20 - distance
                    visible: distance < stage.sides + .85
                    opacity: phase * Math.max(0, Math.min(1, (stage.sides + .85 - distance) / .85)) *
                        (stage.cinema ? 1 : Math.max(.45, 1 - distance * .15))
                    transform: Rotation {
                        origin.x: card.width / 2
                        origin.y: card.height / 2
                        axis.y: 1
                        axis.z: 0
                        angle: !stage.cinema && studio.options.perspective ?
                            -Math.max(-1, Math.min(1, card.offset)) * 29 : 0
                    }
                    Behavior on phase {
                        enabled: !studio.options.reduced
                        NumberAnimation { duration: studio.options.duration; easing.type: Easing.OutCubic }
                    }
                }
            }
        }
    }

    Component {
        id: honeycomb
        Item {
            id: hive
            readonly property int rows: height > 280 ? 3 : 2
            readonly property int columns: Math.min(5, Math.max(3, studio.options.visibleCount - 2))
            readonly property real cell: Math.min(width / (columns + .5), height / (rows * .68 + .2), 170)
            readonly property int capacity: rows * columns
            readonly property int middle: Math.floor(capacity / 2)
            Repeater {
                model: Math.min(studio.count, hive.capacity)
                WallpaperTile {
                    required property int index
                    deck: layouts.deck
                    hex: true
                    position: deck.target + index - Math.min(hive.middle, Math.floor((studio.count - 1) / 2))
                    readonly property int column: index % hive.columns
                    readonly property int row: Math.floor(index / hive.columns)
                    x: (hive.width - (hive.columns + .5) * hive.cell) / 2 + (column + (row % 2) * .5) * hive.cell
                    y: (hive.height - (hive.rows * .68 + .2) * hive.cell) / 2 + row * hive.cell * .68
                    width: hive.cell * .97
                    height: hive.cell * .87
                    z: position === deck.target ? 2 : 1
                }
            }
        }
    }

    Component {
        id: spotlight
        Panel {
            id: gallery
            anchors.centerIn: parent
            width: Math.min(parent.width - 30, 1040)
            height: parent.height - 18
            readonly property int columns: Math.max(2, Math.floor(width / 190))
            GridView {
                id: grid
                anchors.fill: parent
                anchors.margins: 12
                clip: true
                model: studio.count
                cellWidth: width / gallery.columns
                cellHeight: cellWidth * .64
                currentIndex: studio.ordinal - 1
                onCurrentIndexChanged: if (currentIndex >= 0) positionViewAtIndex(currentIndex, GridView.Contain)
                cacheBuffer: 150
                ScrollBar.vertical: ScrollBar {}
                delegate: WallpaperTile {
                    required property int index
                    deck: layouts.deck
                    position: deck.target - (studio.ordinal - 1) + index
                    width: grid.cellWidth - 14
                    height: grid.cellHeight - 14
                }
            }
            Text {
                anchors.centerIn: parent
                visible: !studio.count
                text: "No wallpapers match the current filters."
                color: "#e5dce7"
            }
        }
    }

    Component {
        id: edge
        Panel {
            id: drawer
            width: Math.min(parent.width - 10, 372)
            height: parent.height - 12
            x: layouts.compact ? (parent.width - width) / 2 : studio.options.edgeRight ? parent.width - width - 5 : 5
            y: 6
            property real slideOffset: 0
            transform: Translate { x: drawer.slideOffset }
            function enter() {
                if (!studio.options.reduced && !layouts.compact) {
                    slide.from = studio.options.edgeRight ? width : -width
                    slide.restart()
                }
            }
            Component.onCompleted: enter()
            NumberAnimation {
                id: slide
                target: drawer
                property: "slideOffset"
                to: 0
                duration: studio.options.duration
                easing.type: Easing.OutCubic
            }
            ListView {
                id: edgeList
                anchors.fill: parent
                anchors.margins: 16
                clip: true
                spacing: 13
                model: studio.count
                currentIndex: studio.ordinal - 1
                onCurrentIndexChanged: if (currentIndex >= 0) positionViewAtIndex(currentIndex, ListView.Contain)
                ScrollBar.vertical: ScrollBar {}
                delegate: WallpaperTile {
                    required property int index
                    deck: layouts.deck
                    position: deck.target - (studio.ordinal - 1) + index
                    width: edgeList.width - 12
                    height: width * .54
                }
            }
            Text {
                anchors.centerIn: parent
                visible: !studio.count
                text: "No wallpapers to display."
                color: "#e5dce7"
            }
        }
    }

    Component {
        id: cinema
        Item {
            Rectangle { anchors.fill: parent; color: "#100d14" }
            Image {
                anchors.fill: parent
                source: studio.catalogVersion >= 0 && studio.count ? studio.preview(deck.target) : ""
                asynchronous: true
                retainWhileLoading: true
                fillMode: Image.PreserveAspectCrop
            }
            Rectangle {
                anchors.fill: parent
                gradient: Gradient {
                    GradientStop { position: .55; color: "transparent" }
                    GradientStop { position: 1; color: "#ec0c0811" }
                }
            }
            Row {
                anchors.horizontalCenter: parent.horizontalCenter
                anchors.bottom: parent.bottom
                anchors.bottomMargin: 19
                spacing: 11
                Repeater {
                    model: Math.min(studio.options.visibleCount, studio.count)
                    WallpaperTile {
                        required property int index
                        deck: layouts.deck
                        position: deck.target + index - Math.floor((Math.min(studio.options.visibleCount, studio.count) - 1) / 2)
                        width: Math.min(116, (layouts.width - 60) / Math.max(1, studio.options.visibleCount) - 12)
                        height: width * .56
                    }
                }
            }
        }
    }

    Component {
        id: island
        Item {
            Panel {
                id: pill
                readonly property bool draggable: studio.options.islandDrag && !layouts.compact
                property bool expanded: layouts.islandOpen || layouts.compact
                width: expanded ? Math.min(parent.width - 20, 690) : 248
                height: expanded ? Math.min(parent.height - 16, 189) : 51
                anchors.centerIn: parent
                radius: expanded ? 25 : 31
                clip: true
                Behavior on width {
                    enabled: !studio.options.reduced
                    NumberAnimation { duration: studio.options.duration; easing.type: Easing.OutBack; easing.overshoot: .45 }
                }
                Behavior on height {
                    enabled: !studio.options.reduced
                    NumberAnimation { duration: studio.options.duration; easing.type: Easing.OutBack; easing.overshoot: .45 }
                }
                Button {
                    id: islandToggle
                    objectName: "islandToggle"
                    width: parent.width - (pill.draggable ? 64 : 22)
                    anchors.top: parent.top
                    anchors.topMargin: 7
                    anchors.left: parent.left
                    anchors.leftMargin: 11
                    text: pill.expanded ? "Collapse wallpaper picker" : "Choose wallpaper"
                    enabled: !layouts.compact
                    palette.buttonText: "#f7eaf1"
                    background: Rectangle { radius: 18; color: islandToggle.hovered ? "#463145" : "transparent" }
                    onClicked: layouts.islandOpen = !layouts.islandOpen
                }
                Rectangle {
                    id: grip
                    objectName: "islandGrip"
                    visible: pill.draggable
                    anchors.right: parent.right
                    anchors.rightMargin: 10
                    anchors.top: parent.top
                    anchors.topMargin: 9
                    width: 40
                    height: 33
                    radius: 11
                    color: drag.pressed || drag.containsMouse ? "#463145" : "transparent"
                    Accessible.name: "Drag Dynamic Island"
                    ToolTip.visible: drag.containsMouse && !drag.pressed
                    ToolTip.text: "Drag Dynamic Island"
                    Text {
                        anchors.centerIn: parent
                        text: "\u283f"
                        color: layouts.deck.accent
                        font.pixelSize: 20
                    }
                    MouseArea {
                        id: drag
                        anchors.fill: parent
                        hoverEnabled: true
                        preventStealing: true
                        cursorShape: pressed ? Qt.ClosedHandCursor : Qt.OpenHandCursor
                        onPressed: function(mouse) { studio.beginIslandDrag(mapToGlobal(mouse.x, mouse.y)) }
                        onPositionChanged: function(mouse) {
                            if (pressed) studio.dragIsland(mapToGlobal(mouse.x, mouse.y))
                        }
                        onReleased: studio.endIslandDrag()
                        onCanceled: studio.endIslandDrag()
                    }
                }
                Row {
                    anchors.horizontalCenter: parent.horizontalCenter
                    anchors.bottom: parent.bottom
                    anchors.bottomMargin: 18
                    spacing: 9
                    visible: pill.expanded
                    Repeater {
                        model: pill.expanded ? Math.min(5, studio.count) : 0
                        WallpaperTile {
                            required property int index
                            deck: layouts.deck
                            position: deck.target + index - Math.floor((Math.min(5, studio.count) - 1) / 2)
                            width: Math.min(116, (pill.width - 54) / 5)
                            height: width * .62
                        }
                    }
                }
            }
        }
    }
}
