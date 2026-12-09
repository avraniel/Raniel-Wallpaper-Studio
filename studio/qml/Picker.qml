import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Window {
    id: picker
    required property var studio
    color: "transparent"
    title: "Raniel Wallpaper Studio"
    flags: Qt.FramelessWindowHint | Qt.Tool | Qt.WindowStaysOnTopHint
    onClosing: function(event) { event.accepted = false; hide() }

    function recycleButtonCenter(): point {
        return recycleButton.mapToItem(null, recycleButton.width / 2, recycleButton.height / 2)
    }
    readonly property QtObject recyclePrompt: recycleDialog
    property bool configuring: false
    property bool filtering: false
    property bool islandRoomy: false
    readonly property bool islandNeedsRoom: deck.mode === "island" &&
        (!deck.collapsedIsland || filtering || !studio.count || studio.message.length > 0)

    onIslandNeedsRoomChanged: {
        if (islandNeedsRoom) {
            islandShrink.stop()
            islandRoomy = true
            studio.resizePicker()
        } else {
            islandShrink.restart()
        }
    }

    Timer {
        id: islandShrink
        interval: studio.options.reduced ? 1 : studio.options.duration
        onTriggered: {
            picker.islandRoomy = false
            if (deck.mode === "island") studio.resizePicker()
        }
    }
    readonly property bool compact: width < 690
    readonly property bool cyberpunk: studio.options.theme === "cyberpunk"
    readonly property bool filtersVisible: filterBar.visible
    readonly property color ink: "#fff3f5"
    readonly property color muted: "#dccedc"
    property color accent: studio.accent
    property color glowTint: studio.glowColor
    readonly property color edge: Qt.tint("#493643", Qt.rgba(accent.r, accent.g, accent.b, .35))
    readonly property color surface: cyberpunk && studio.options.purple ? "#1c1228" :
        Qt.tint("#180f19", Qt.rgba(accent.r, accent.g, accent.b, .055))
    readonly property color glass: Qt.rgba(surface.r, surface.g, surface.b, studio.options.solid ? 1 : studio.options.glass)
    onConfiguringChanged: studio.resizePicker()
    Behavior on accent {
        enabled: !studio.options.reduced
        ColorAnimation { duration: 230 }
    }
    Behavior on glowTint {
        enabled: !studio.options.reduced
        ColorAnimation { duration: 230 }
    }

    component Action: Button {
        id: action
        font.pixelSize: 13
        padding: 9
        horizontalPadding: 13
        contentItem: Text {
            text: action.text
            color: action.enabled ? picker.ink : picker.muted
            font: action.font
            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
        }
        background: Rectangle {
            radius: picker.cyberpunk ? 3 : 8
            color: action.down ? Qt.darker(picker.accent, 3.2) : action.hovered ? Qt.lighter(picker.surface, 2.4) : Qt.lighter(picker.surface, 1.6)
            border.color: action.activeFocus ? picker.accent : picker.edge
        }
    }

    component Option: Action {
        id: option
        required property string description
        property bool selected: false
        Layout.preferredWidth: 34
        Layout.preferredHeight: 34
        padding: 3
        font.pixelSize: 17
        Accessible.name: description
        ToolTip.text: description
        ToolTip.visible: hovered
        ToolTip.delay: 450
        background: Rectangle {
            radius: picker.cyberpunk ? 3 : 7
            color: option.selected ? Qt.darker(picker.accent, 3.6) :
                option.hovered ? Qt.lighter(picker.surface, 2.4) : Qt.lighter(picker.surface, 1.5)
            border.color: option.selected || option.activeFocus ? picker.accent : picker.edge
        }
    }

    AppliedToast {
        objectName: "wallpaperAppliedToast"
        studio: picker.studio
        accent: picker.accent
        surface: picker.surface
        ink: picker.ink
    }

    onVisibleChanged: {
        if (visible) deck.forceActiveFocus()
        else { configuring = false; recycleDialog.close() }
    }

    Shortcut { sequence: "Escape"; enabled: !recycleDialog.visible; onActivated: picker.configuring ? picker.configuring = false : picker.hide() }
    Shortcut { sequence: "F2"; onActivated: picker.configuring = !picker.configuring }
    Shortcut { sequence: "Ctrl+L"; onActivated: studio.openLibrary() }
    Shortcut {
        sequence: "Ctrl+F"
        enabled: !picker.configuring
        onActivated: { picker.filtering = true; search.forceActiveFocus() }
    }

    SliceDeck {
        id: deck
        objectName: "sliceDeck"
        studio: picker.studio
        anchors.fill: parent
        anchors.topMargin: ["cinema", "radial"].includes(deck.mode) && !picker.configuring ? 0 :
            picker.configuring || (!deck.accordion && deck.mode !== "island") || picker.filtersVisible ?
            (picker.filtersVisible ? filterBar.y + filterBar.height + 5 : bar.visible ? bar.y + bar.height + 5 : 6) : 20
        anchors.bottomMargin: picker.configuring ? settings.height + 15 : 0
        accent: picker.accent
        glowTint: picker.glowTint
        focus: true
        Keys.onLeftPressed: move(-1)
        Keys.onRightPressed: move(1)
        Keys.onUpPressed: move(-rowStep)
        Keys.onDownPressed: move(rowStep)
        Keys.onReturnPressed: if (!picker.configuring) requestApply()
        Keys.onEnterPressed: if (!picker.configuring) requestApply()
        Keys.onPressed: function(event) {
            switch (event.key) {
            case Qt.Key_R: move(studio.randomOffset()); break
            case Qt.Key_F: studio.toggleFavorite(); break
            case Qt.Key_F2: picker.configuring = !picker.configuring; break
            case Qt.Key_Escape: if (picker.configuring) picker.configuring = false; else picker.hide(); break
            default: return
            }
            event.accepted = true
        }
        onSelectionMoved: function(position) { studio.select(position) }
        onApplyRequested: if (!picker.configuring) studio.apply(target)
    }

    component MediaFilter: ComboBox {
        Accessible.name: "Wallpaper type"
        Layout.preferredWidth: 105
        model: ["All types", "Static", "Video"]
        currentIndex: ["", "static", "videos"].indexOf(studio.mediaFilter)
        onActivated: {
            studio.setMediaFilter(["", "static", "videos"][currentIndex])
            deck.forceActiveFocus()
        }
        palette.buttonText: picker.ink
    }

    Rectangle {
        id: bar
        visible: picker.configuring || (!deck.collapsedIsland && studio.options.toolbar) ||
            (!studio.count && !studio.query && !studio.favoritesOnly) || studio.message.length > 0
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.top: parent.top
        anchors.topMargin: 11
        width: Math.min(parent.width - 22, 790)
        height: 58
        radius: picker.cyberpunk ? 6 : 18
        color: picker.glass
        border.color: picker.edge

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 15
            anchors.rightMargin: 12
            spacing: 8

            Rectangle { width: 3; height: 29; radius: 2; color: picker.accent }
            ColumnLayout {
                Layout.fillWidth: true
                Layout.minimumWidth: 0
                spacing: 3
                Text {
                    Layout.fillWidth: true
                    text: studio.count ? studio.title : "Wallpaper Studio"
                    font.pixelSize: 16
                    font.weight: Font.DemiBold
                    color: picker.ink
                    elide: Text.ElideRight
                }
                Text {
                    Layout.fillWidth: true
                    text: studio.message || (studio.count ? (studio.selectedVideo ? "Video · " : "") + studio.ordinal + " / " + studio.count : (studio.library.folders.length ? "No wallpapers match the current filters" : "Import a wallpaper folder"))
                    font.pixelSize: 11
                    color: studio.message ? picker.accent : picker.muted
                    elide: Text.ElideRight
                }
            }

            RowLayout {
                visible: !picker.compact
                spacing: 3
                Option { text: "‹"; description: "Previous wallpaper"; onClicked: { deck.move(-1); deck.forceActiveFocus() } }
                Option { text: "›"; description: "Next wallpaper"; onClicked: { deck.move(1); deck.forceActiveFocus() } }
                Option { text: "⤨"; description: "Random wallpaper (R)"; onClicked: { deck.move(studio.randomOffset()); deck.forceActiveFocus() } }
            }
            Rectangle { visible: !picker.compact; width: 1; height: 22; color: picker.edge }
            RowLayout {
                spacing: 3
                Option {
                    visible: !picker.compact
                    text: studio.favorite ? "★" : "☆"
                    description: studio.favorite ? "Remove favorite (F)" : "Add favorite (F)"
                    selected: studio.favorite
                    enabled: studio.count > 0
                    onClicked: { studio.toggleFavorite(); deck.forceActiveFocus() }
                }
                Option {
                    visible: !picker.compact || picker.width >= 375
                    text: "⌕"
                    description: "Search and filter (Ctrl+F)"
                    selected: picker.filtersVisible || !!studio.query || studio.favoritesOnly ||
                        studio.colorFilter >= 0 || !!studio.collectionFilter || !!studio.recentFilter || !!studio.mediaFilter
                    onClicked: {
                        picker.filtering = !picker.filtering
                        if (picker.filtering) search.forceActiveFocus()
                        else deck.forceActiveFocus()
                    }
                }
                Option { visible: !picker.compact || !studio.count; text: "▤"; description: "Wallpaper Library (Ctrl+L)"; onClicked: studio.openLibrary() }
            }
            Option {
                id: recycleButton
                text: "\u232b"
                description: "Move wallpaper to Recycle Bin"
                enabled: studio.count > 0 && !studio.library.recycling && !picker.configuring
                onClicked: {
                    recycleDialog.path = studio.selectedPath
                    recycleDialog.wallpaperName = studio.title
                    recycleDialog.open()
                }
            }
            MediaFilter { objectName: "pickerMediaFilter"; visible: !picker.compact }
            ComboBox {
                id: monitors
                Layout.preferredWidth: 140
                Layout.preferredHeight: 36
                visible: !picker.compact
                Accessible.name: "Wallpaper display"
                contentItem: Text {
                    leftPadding: 10
                    rightPadding: 23
                    text: monitors.displayText
                    color: picker.ink
                    font.pixelSize: 12
                    elide: Text.ElideRight
                    verticalAlignment: Text.AlignVCenter
                }
                indicator: Text {
                    x: monitors.width - width - 9
                    anchors.verticalCenter: parent.verticalCenter
                    text: "⌄"
                    color: picker.muted
                }
                background: Rectangle {
                    radius: 8
                    color: monitors.down ? "#3d2630" : "#251b22"
                    border.color: "#51353f"
                }
                model: studio.monitorLabels
                currentIndex: studio.monitorIndex
                onActivated: { studio.setMonitor(currentIndex); deck.forceActiveFocus() }
                palette.base: "#231820"
                palette.button: "#251b22"
                palette.text: picker.ink
                palette.buttonText: picker.ink
                palette.highlight: "#6d2e43"
            }
            Option {
                text: "⚙"
                description: "Picker Studio (F2)"
                selected: picker.configuring
                onClicked: picker.configuring = !picker.configuring
            }
            Action {
                text: "Apply"
                enabled: studio.count > 0 && !picker.configuring
                background: Rectangle {
                    radius: picker.cyberpunk ? 4 : 8
                    color: Qt.darker(picker.glowTint, parent.down ? 1.75 : 1.4)
                    border.color: picker.accent
                }
                onClicked: { deck.requestApply(); deck.forceActiveFocus() }
            }
        }
    }

    Dialog {
        id: recycleDialog
        objectName: "pickerRecycleDialog"
        property string path: ""
        property string wallpaperName: ""
        anchors.centerIn: Overlay.overlay
        width: Math.min(picker.width - 22, 370)
        title: "Move wallpaper to Recycle Bin?"
        modal: true
        focus: true
        palette.window: picker.surface
        palette.windowText: picker.ink
        palette.text: picker.ink
        palette.button: picker.surface
        palette.buttonText: picker.ink
        standardButtons: Dialog.Ok | Dialog.Cancel
        Component.onCompleted: standardButton(Dialog.Ok).text = "Move to Recycle Bin"
        contentItem: Text {
            text: recycleDialog.wallpaperName
            wrapMode: Text.Wrap
            color: picker.ink
        }
        onAccepted: studio.recycleFromPicker(path)
        onClosed: deck.forceActiveFocus()
    }

    Rectangle {
        id: filterBar
        visible: picker.filtering || studio.options.layout === "grid"
        anchors.horizontalCenter: parent.horizontalCenter
        y: bar.visible ? bar.y + bar.height + 6 : 12
        width: Math.min(parent.width - 22, 764)
        height: 42
        color: picker.glass
        border.color: picker.edge
        radius: 12
        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 9
            anchors.rightMargin: 9
            TextField {
                id: search
                Layout.fillWidth: true
                color: picker.ink
                placeholderText: "Search wallpapers"
                placeholderTextColor: picker.muted
                text: studio.query
                selectByMouse: true
                background: Rectangle { color: picker.surface; radius: 7; border.color: picker.edge }
                onTextEdited: studio.setQuery(text)
                onAccepted: deck.forceActiveFocus()
            }
            Action {
                text: studio.favoritesOnly ? "Show all" : "Favorites"
                onClicked: { studio.setFavoritesOnly(!studio.favoritesOnly); deck.forceActiveFocus() }
            }
            MediaFilter { visible: picker.compact || !bar.visible }
            Action { text: "Refine"; onClicked: libraryFilters.open() }
            Action {
                text: studio.favorite ? "★" : "☆"
                Accessible.name: studio.favorite ? "Remove favorite" : "Add favorite"
                enabled: studio.count > 0
                onClicked: { studio.toggleFavorite(); deck.forceActiveFocus() }
            }
        }
    }

    Popup {
        id: libraryFilters
        focus: true
        x: Math.max(8, (picker.width - width) / 2)
        y: filterBar.y + filterBar.height + 5
        width: Math.min(345, picker.width - 16)
        background: Rectangle { radius: 11; color: picker.surface; border.color: picker.edge }
        palette.base: picker.surface
        palette.button: Qt.lighter(picker.surface, 1.5)
        palette.text: picker.ink
        palette.highlight: Qt.darker(picker.accent, 3)
        ColumnLayout {
            anchors.fill: parent
            ComboBox {
                Layout.fillWidth: true
                Accessible.name: "Collection filter"
                model: ["Any collection"].concat(studio.library.collections)
                currentIndex: studio.library.collections.indexOf(studio.collectionFilter) + 1
                onActivated: studio.setLibraryFilters(currentIndex ? currentText : "", studio.colorFilter, studio.recentFilter)
                palette.buttonText: picker.ink
            }
            Text {
                text: "Dominant color"
                color: picker.muted
                font.pixelSize: 12
            }
            RowLayout {
                Layout.fillWidth: true
                spacing: 3
                Repeater {
                    model: ["Any color"].concat(studio.library.colors)
                    Button {
                        id: swatch
                        required property int index
                        required property string modelData
                        Layout.fillWidth: true
                        Layout.preferredHeight: 25
                        readonly property int hue: index - 1
                        Accessible.name: modelData
                        ToolTip.text: modelData
                        ToolTip.visible: hovered
                        ToolTip.delay: 350
                        background: Rectangle {
                            anchors.fill: parent
                            anchors.margins: 2
                            radius: 3
                            color: swatch.hue < 0 ? picker.surface : swatch.hue === 12 ? "#87818b" :
                                Qt.hsla(swatch.hue / 12, .68, .47, 1)
                            border.color: studio.colorFilter === swatch.hue || swatch.activeFocus ? picker.ink : picker.edge
                            border.width: studio.colorFilter === swatch.hue ? 2 : 1
                            transform: Matrix4x4 {
                                matrix: Qt.matrix4x4(1, -.15, 0, 1.5, 0, 1, 0, 0,
                                                    0, 0, 1, 0, 0, 0, 0, 1)
                            }
                        }
                        contentItem: Text {
                            text: swatch.hue < 0 ? "×" : ""
                            color: picker.ink
                            horizontalAlignment: Text.AlignHCenter
                            verticalAlignment: Text.AlignVCenter
                        }
                        onClicked: studio.setLibraryFilters(studio.collectionFilter, hue, studio.recentFilter)
                    }
                }
            }
            ComboBox {
                Layout.fillWidth: true
                Accessible.name: "Recent wallpapers filter"
                model: ["Any date", "Recently added", "Recently used"]
                currentIndex: ["", "added", "applied"].indexOf(studio.recentFilter)
                onActivated: studio.setLibraryFilters(studio.collectionFilter, studio.colorFilter, ["", "added", "applied"][currentIndex])
                palette.buttonText: picker.ink
            }
            Action { text: "Clear filters"; onClicked: { studio.setLibraryFilters("", -1, ""); studio.setMediaFilter(""); libraryFilters.close() } }
        }
        onClosed: deck.forceActiveFocus()
    }

    PickerStudio {
        id: settings
        objectName: "geometrySettings"
        studio: picker.studio
        accent: picker.accent
        surface: Qt.lighter(picker.surface, 1.13)
        visible: picker.configuring
        x: (picker.width - width) / 2
        y: picker.height - height - 10
        width: Math.min(965, picker.width - 20)
        height: Math.min(362, Math.max(230, picker.height * .58))
        onClosed: {
            picker.configuring = false
            deck.forceActiveFocus()
        }
    }
}
