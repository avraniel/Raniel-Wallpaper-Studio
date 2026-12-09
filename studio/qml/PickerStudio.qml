import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Popup {
    id: panel
    required property var studio
    required property color accent
    required property color surface
    readonly property color ink: "#f7edf7"
    readonly property color muted: "#cbbecc"
    padding: 14
    focus: true
    closePolicy: Popup.NoAutoClose

    background: Rectangle {
        color: panel.surface
        radius: 19
        border.color: Qt.tint("#554454", Qt.rgba(panel.accent.r, panel.accent.g, panel.accent.b, .35))
    }

    component StudioButton: Button {
        id: action
        font.pixelSize: 12
        palette.buttonText: panel.ink
        background: Rectangle {
            radius: 7
            color: action.down ? Qt.darker(panel.accent, 2.8) : action.hovered ? "#463548" : "#332633"
            border.color: action.activeFocus ? panel.accent : "#654e62"
        }
    }

    component Field: TextField {
        color: panel.ink
        placeholderTextColor: panel.muted
        selectByMouse: true
        font.pixelSize: 12
        background: Rectangle { radius: 7; color: "#241927"; border.color: "#654e62" }
    }

    component StudioSlider: Slider {
        id: slider
        implicitHeight: 34
        background: Rectangle {
            x: slider.leftPadding
            y: slider.topPadding + slider.availableHeight / 2 - height / 2
            width: slider.availableWidth
            height: 4
            radius: 2
            color: "#594659"
            Rectangle {
                width: slider.visualPosition * parent.width
                height: parent.height
                radius: 2
                color: panel.accent
            }
        }
        handle: Rectangle {
            x: slider.leftPadding + slider.visualPosition * (slider.availableWidth - width)
            y: slider.topPadding + slider.availableHeight / 2 - height / 2
            width: 14
            height: 14
            radius: 7
            color: slider.pressed ? panel.ink : panel.accent
            border.color: slider.activeFocus ? panel.ink : Qt.darker(panel.accent, 1.4)
        }
    }

    component StudioTab: TabButton {
        id: tab
        padding: 8
        font.pixelSize: 12
        contentItem: Text {
            text: tab.text
            color: panel.ink
            font: tab.font
            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
        }
        background: Rectangle {
            radius: 7
            color: tab.checked ? Qt.darker(panel.accent, 3.5) : tab.hovered ? "#463548" : "#332633"
            border.color: tab.checked ? panel.accent : "#654e62"
        }
    }

    component Toggle: CheckBox {
        palette.windowText: panel.ink
        palette.text: panel.ink
        palette.highlight: panel.accent
        font.pixelSize: 12
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 10

        RowLayout {
            Layout.fillWidth: true
            Text { text: "Picker Studio"; color: panel.ink; font.pixelSize: 20; font.weight: Font.DemiBold }
            Text {
                Layout.fillWidth: true
                color: panel.accent
                text: studio.message
                elide: Text.ElideRight
                leftPadding: 8
                font.pixelSize: 12
            }
            StudioButton { text: "Reset"; onClicked: studio.reset() }
            StudioButton { text: "Done"; onClicked: panel.close() }
        }

        RowLayout {
            Layout.fillHeight: true
            Layout.fillWidth: true
            spacing: 15

            ScrollView {
                Layout.fillHeight: true
                Layout.preferredWidth: Math.min(390, panel.availableWidth * .46)
                contentWidth: availableWidth
                clip: true
                GridLayout {
                    width: parent.width
                    columns: width < 265 ? 2 : 3
                    columnSpacing: 7
                    rowSpacing: 7
                    Repeater {
                        model: studio.layouts
                        delegate: Button {
                            id: choice
                            required property var modelData
                            readonly property bool chosen: studio.options.layout === modelData.key
                            Layout.fillWidth: true
                            Layout.preferredWidth: 105
                            Layout.preferredHeight: 60
                            Accessible.name: modelData.label
                            ToolTip.visible: hovered && width < 113
                            ToolTip.text: modelData.label
                            onClicked: studio.setOption("layout", modelData.key)
                            background: Rectangle {
                                radius: 9
                                color: choice.chosen ? Qt.darker(panel.accent, 3.8) : choice.hovered ? "#3d3040" : "#2a202e"
                                border.color: choice.chosen ? panel.accent : "#5c475e"
                            }
                            contentItem: Column {
                                spacing: 4
                                LayoutMark {
                                    anchors.horizontalCenter: parent.horizontalCenter
                                    width: 76
                                    height: 23
                                    mode: choice.modelData.key
                                    accent: panel.accent
                                }
                                Text {
                                    width: parent.width
                                    text: choice.modelData.label
                                    color: panel.ink
                                    elide: Text.ElideRight
                                    font.pixelSize: 10
                                    horizontalAlignment: Text.AlignHCenter
                                }
                            }
                        }
                    }
                }
            }

            Rectangle { Layout.fillHeight: true; width: 1; color: "#564353" }

            ColumnLayout {
                Layout.fillHeight: true
                Layout.fillWidth: true
                TabBar {
                    id: tabs
                    Layout.fillWidth: true
                    palette.buttonText: panel.ink
                    spacing: 5
                    background: Item {}
                    StudioTab { text: "Geometry" }
                    StudioTab { text: "Appearance" }
                    StudioTab { text: "Controls" }
                    StudioTab { text: "Presets" }
                }
                ScrollView {
                    Layout.fillHeight: true
                    Layout.fillWidth: true
                    contentWidth: availableWidth
                    clip: true

                    Loader {
                        width: parent.width
                        sourceComponent: [geometryTab, appearanceTab, controlsTab, presetsTab][tabs.currentIndex]
                    }
                }
            }
        }
    }

    Component {
        id: geometryTab
        ColumnLayout {
            Repeater {
                model: studio.geometry
                delegate: RowLayout {
                    required property var modelData
                    visible: ["glass", "backdrop", "glow", "shadow"].indexOf(modelData.key) < 0
                    Layout.fillWidth: true
                    Label {
                        Layout.preferredWidth: 112
                        text: modelData.label
                        color: panel.muted
                        font.pixelSize: 12
                    }
                    StudioSlider {
                        Layout.fillWidth: true
                        Accessible.name: modelData.label
                        from: modelData.minimum
                        to: modelData.maximum
                        stepSize: modelData.step
                        snapMode: Slider.SnapAlways
                        value: studio.options[modelData.key]
                        palette.highlight: panel.accent
                        onMoved: studio.setOption(modelData.key, value)
                    }
                    Label {
                        Layout.preferredWidth: 40
                        text: Number(studio.options[modelData.key]).toFixed(modelData.step < 1 ? 2 : 0)
                        color: panel.ink
                        horizontalAlignment: Text.AlignRight
                        font.pixelSize: 12
                    }
                }
            }
            Toggle {
                text: "Slide out from right edge"
                checked: studio.options.edgeRight
                onToggled: studio.setOption("edgeRight", checked)
            }
        }
    }

    Component {
        id: appearanceTab
        ColumnLayout {
            RowLayout {
                ComboBox {
                    Layout.fillWidth: true
                    Accessible.name: "Picker theme"
                    model: studio.themes
                    textRole: "label"
                    valueRole: "key"
                    currentIndex: indexOfValue(studio.options.theme)
                    onActivated: studio.setOption("theme", currentValue)
                    palette.buttonText: panel.ink
                }
                Rectangle { width: 22; height: 22; radius: 11; color: panel.accent }
            }
            RowLayout {
                Field {
                    id: accentField
                    Layout.fillWidth: true
                    placeholderText: "Custom accent, e.g. #fc748e"
                    text: studio.options.accent
                    onAccepted: studio.setOption("accent", text.trim())
                }
                StudioButton { text: "Set"; onClicked: studio.setOption("accent", accentField.text.trim()) }
                StudioButton { text: "Theme color"; onClicked: studio.setOption("accent", "") }
            }
            Repeater {
                model: studio.geometry
                delegate: RowLayout {
                    required property var modelData
                    visible: ["glass", "backdrop", "glow", "shadow"].indexOf(modelData.key) >= 0
                    Layout.fillWidth: true
                    Label { text: modelData.label; color: panel.muted; Layout.preferredWidth: 109 }
                    StudioSlider {
                        Layout.fillWidth: true
                        Accessible.name: modelData.label
                        from: modelData.minimum
                        to: modelData.maximum
                        stepSize: modelData.step
                        value: studio.options[modelData.key]
                        palette.highlight: panel.accent
                        onMoved: studio.setOption(modelData.key, value)
                    }
                }
            }
            Toggle { text: "Blur wallpaper behind glass"; checked: studio.options.blur; onToggled: studio.setOption("blur", checked) }
            Toggle { text: "Solid panels"; checked: studio.options.solid; onToggled: studio.setOption("solid", checked) }
            Toggle { text: "Purple Cyberpunk highlights"; checked: studio.options.purple; onToggled: studio.setOption("purple", checked) }
            Toggle { text: "Dock reflections"; checked: studio.options.reflections; onToggled: studio.setOption("reflections", checked) }
        }
    }

    Component {
        id: controlsTab
        ColumnLayout {
            Text { text: "Wallpaper transition"; color: panel.ink }
            ComboBox {
                Layout.fillWidth: true
                Accessible.name: "Wallpaper transition"
                model: studio.transitionLabels
                currentIndex: studio.options.wallpaperTransition
                onActivated: studio.setOption("wallpaperTransition", currentIndex)
                palette.buttonText: panel.ink
            }
            RowLayout {
                visible: studio.options.wallpaperTransition !== 0
                Layout.fillWidth: true
                Text { text: "Duration"; color: panel.muted }
                StudioSlider {
                    Layout.fillWidth: true
                    Accessible.name: "Wallpaper transition duration"
                    from: 100
                    to: 3000
                    stepSize: 50
                    value: studio.options.wallpaperTransitionDuration
                    onMoved: studio.setOption("wallpaperTransitionDuration", value)
                }
                Text { text: studio.options.wallpaperTransitionDuration + " ms"; color: panel.muted }
            }
            RowLayout {
                Field {
                    id: shortcutEntry
                    Layout.fillWidth: true
                    Accessible.name: "Global shortcut"
                    text: studio.shortcut
                    onAccepted: studio.setShortcut(text)
                }
                StudioButton { text: "Set hotkey"; onClicked: studio.setShortcut(shortcutEntry.text) }
            }
            ComboBox {
                Layout.fillWidth: true
                Accessible.name: "Wallpaper display"
                model: studio.monitorLabels
                currentIndex: studio.monitorIndex
                onActivated: studio.setMonitor(currentIndex)
                palette.buttonText: panel.ink
            }
            Toggle { text: "Show toolbar"; checked: studio.options.toolbar; onToggled: studio.setOption("toolbar", checked) }
            Toggle { text: "Reduced motion"; checked: studio.options.reduced; onToggled: studio.setOption("reduced", checked) }
            Toggle {
                text: "Show silent wallpaper confirmation"
                checked: studio.options.appliedNotice
                onToggled: studio.setOption("appliedNotice", checked)
            }
            Toggle {
                text: "Pause video wallpaper on battery"
                checked: studio.options.videoPauseBattery
                onToggled: studio.setOption("videoPauseBattery", checked)
            }
            Toggle {
                text: "Pause video wallpaper behind fullscreen apps"
                checked: studio.options.videoPauseFullscreen
                onToggled: studio.setOption("videoPauseFullscreen", checked)
            }
            Toggle { text: "Allow dragging Dynamic Island"; checked: studio.options.islandDrag; onToggled: studio.setOption("islandDrag", checked) }
            Toggle { text: "Cover Flow perspective"; checked: studio.options.perspective; onToggled: studio.setOption("perspective", checked) }
            Toggle { text: "Spring-style motion"; checked: studio.options.spring; onToggled: studio.setOption("spring", checked) }
            Toggle { text: "Single-click to apply"; checked: studio.options.singleClick; onToggled: studio.setOption("singleClick", checked) }
            Toggle { text: "Hover to expand slices"; checked: studio.options.hoverExpand; onToggled: studio.setOption("hoverExpand", checked) }
        }
    }

    Component {
        id: presetsTab
        ColumnLayout {
            RowLayout {
                Field { id: presetName; Layout.fillWidth: true; placeholderText: "Preset name"; maximumLength: 64 }
                StudioButton { text: "Save"; onClicked: studio.savePreset(presetName.text) }
            }
            RowLayout {
                ComboBox {
                    id: presets
                    Layout.fillWidth: true
                    model: studio.presetNames
                    Accessible.name: "Saved presets"
                    displayText: count ? currentText : "No saved presets"
                    palette.buttonText: panel.ink
                }
                StudioButton { text: "Load"; enabled: presets.count > 0; onClicked: studio.loadPreset(presets.currentText) }
            }
            RowLayout {
                StudioButton { text: "Import JSON"; onClicked: studio.importPreset() }
                StudioButton { text: "Export JSON"; onClicked: studio.exportPreset() }
            }
        }
    }
}
