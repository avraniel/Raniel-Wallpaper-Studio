import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

ApplicationWindow {
    id: win
    required property var studio
    readonly property var library: studio.library
    readonly property var downloads: studio.downloads
    property string page: "all"
    readonly property bool libraryPage: ["home", "discover", "downloads", "settings"].indexOf(page) < 0
    property bool discoverOpened: false
    onPageChanged: if (page === "discover") discoverOpened = true
    property string selectedPath: ""
    property string currentCollection: ""
    readonly property var itemDetails: library.revision >= 0 ? library.details(selectedPath) : ({})
    readonly property bool haveSelection: !!itemDetails.path
    readonly property color ink: "#f8edf1"
    readonly property color muted: "#c6adb7"
    readonly property color accent: "#fc748e"
    readonly property color outline: "#573843"
    readonly property color panel: "#22171e"

    objectName: "wallpaperLibrary"
    title: "Raniel Wallpaper Studio"
    width: 1240
    height: 760
    minimumWidth: 850
    minimumHeight: 540
    color: "#100d13"
    palette.window: "#20161d"
    palette.windowText: win.ink
    palette.button: "#291d25"
    palette.buttonText: win.ink
    palette.base: "#291d25"
    palette.text: win.ink
    palette.placeholderText: win.muted
    palette.highlight: "#6b2b41"
    palette.highlightedText: win.ink

    function changePage(next) {
        page = next
        if (libraryPage) updateView()
        if (next === "storage") library.inspectCache()
    }

    function updateView() {
        library.setView(page, search.text, currentCollection, colorFilter.currentIndex - 1)
    }

    function fileSize(bytes) {
        if (bytes >= 1073741824) return (bytes / 1073741824).toFixed(2) + " GB"
        if (bytes >= 1048576) return (bytes / 1048576).toFixed(1) + " MB"
        if (bytes >= 1024) return (bytes / 1024).toFixed(1) + " KB"
        return bytes + " B"
    }

    component Action: Button {
        id: action
        property bool emphasized: false
        property bool selected: false
        font.pixelSize: 13
        padding: 9
        horizontalPadding: 13
        contentItem: Text {
            text: action.text
            color: action.enabled ? win.ink : win.muted
            font: action.font
            verticalAlignment: Text.AlignVCenter
            horizontalAlignment: Text.AlignHCenter
        }
        background: Rectangle {
            radius: 8
            color: action.selected ? "#562534" : action.emphasized ? "#8f2f4d" :
                action.hovered ? "#3d2732" : "#291d25"
            border.color: action.activeFocus || action.selected ? win.accent : win.outline
        }
    }

    component Field: TextField {
        color: win.ink
        placeholderTextColor: win.muted
        selectByMouse: true
        background: Rectangle { radius: 8; color: "#291d25"; border.color: win.outline }
    }

    component Copy: Label {
        color: win.muted
        wrapMode: Text.Wrap
        font.pixelSize: 13
    }

    component Surface: Rectangle {
        color: win.panel
        radius: 15
        border.color: win.outline
    }

    header: Pane {
        padding: 14
        background: Rectangle { color: "#20161d"; border.color: win.outline }
        RowLayout {
            anchors.fill: parent
            Label {
                text: "Wallpaper Studio"
                color: win.ink
                font.pixelSize: 23
                font.weight: Font.DemiBold
            }
            Copy { Layout.fillWidth: true; text: library.status; elide: Text.ElideRight; wrapMode: Text.NoWrap }
            Action { visible: studio.videoActive; text: "Stop video"; onClicked: studio.stopVideo() }
            Action { text: "Open picker"; onClicked: studio.show() }
            Action { visible: win.libraryPage || win.page === "home"; text: "Import folder"; emphasized: true; onClicked: library.chooseFolder() }
        }
    }

    footer: Pane {
        id: downloadActivity
        objectName: "downloadActivity"
        readonly property var transfer: win.downloads.activity
        visible: !!transfer.id || !!transfer.message
        padding: 10
        background: Rectangle { color: "#20161d"; border.color: win.outline }
        RowLayout {
            anchors.fill: parent
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 4
                Copy {
                    Layout.fillWidth: true
                    color: win.ink
                    text: !downloadActivity.transfer.id ? downloadActivity.transfer.message :
                        (downloadActivity.transfer.cancelling ? "Cancelling " : "Downloading ") +
                        "wallhaven-" + downloadActivity.transfer.id +
                        (downloadActivity.transfer.waiting ? " · " + downloadActivity.transfer.waiting + " queued" : "")
                    wrapMode: Text.NoWrap
                    elide: Text.ElideRight
                }
                ProgressBar {
                    id: globalProgress
                    objectName: "globalDownloadProgress"
                    readonly property var transfer: downloadActivity.transfer
                    Layout.fillWidth: true
                    visible: !!transfer.id
                    indeterminate: visible && !transfer.total
                    value: transfer.total ? Math.min(1, transfer.received / transfer.total) : 0
                    Accessible.name: "Wallpaper download progress"
                }
            }
            Copy {
                visible: !!downloadActivity.transfer.total
                text: Math.round(100 * globalProgress.value) + "%"
            }
            Action { text: "View downloads"; onClicked: win.changePage("downloads") }
            Action {
                visible: !downloadActivity.transfer.id
                text: "Dismiss"
                onClicked: win.downloads.dismissActivity()
            }
        }
    }

    RowLayout {
        anchors.fill: parent
        anchors.margins: 14
        spacing: 14

        Surface {
            Layout.preferredWidth: 170
            Layout.fillHeight: true

            ScrollView {
                anchors.fill: parent
                anchors.margins: 10
                contentWidth: availableWidth
                clip: true
                ColumnLayout {
                    width: parent.width
                    spacing: 6
                    Repeater {
                    model: [
                        { key: "home", label: "Home" }, { key: "discover", label: "Discover" },
                        { key: "all", label: "Library" }, { key: "static", label: "Static wallpapers" },
                        { key: "videos", label: "Video wallpapers" },
                        { key: "favorites", label: "Favorites" },
                        { key: "collections", label: "Collections" }, { key: "added", label: "Recently added" },
                        { key: "applied", label: "Recently used" }, { key: "duplicates", label: "Duplicates" },
                        { key: "missing", label: "Missing files" }, { key: "excluded", label: "Excluded" },
                        { key: "storage", label: "Storage" }, { key: "downloads", label: "Downloads" },
                        { key: "picker", label: "Picker Studio" }, { key: "settings", label: "Settings" }
                    ]
                    Action {
                        required property var modelData
                        Layout.fillWidth: true
                        text: modelData.label
                        selected: win.page === modelData.key
                        onClicked: {
                            if (modelData.key === "picker") {
                                studio.openStudio()
                            } else {
                                win.currentCollection = ""
                                win.changePage(modelData.key)
                            }
                        }
                    }
                }
                }
            }
        }

        ColumnLayout {
            visible: win.libraryPage
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 9

            RowLayout {
                visible: win.page !== "storage"
                Layout.fillWidth: true
                Field {
                    id: search
                    objectName: "librarySearch"
                    Layout.fillWidth: true
                    placeholderText: "Search names or tags"
                    onTextEdited: searchDelay.restart()
                    onAccepted: win.updateView()
                }
                ComboBox {
                    id: colorFilter
                    Accessible.name: "Dominant color"
                    Layout.preferredWidth: 123
                    model: ["Any color"].concat(library.colors)
                    onActivated: win.updateView()
                    palette.buttonText: win.ink
                }
                Action { text: "Clear filters"; onClicked: {
                    search.clear()
                    colorFilter.currentIndex = 0
                    win.currentCollection = ""
                    win.updateView()
                } }
            }
            Timer { id: searchDelay; interval: 190; onTriggered: win.updateView() }

            RowLayout {
                visible: win.page === "collections"
                Layout.fillWidth: true
                ComboBox {
                    id: collectionFilter
                    Accessible.name: "Filter collections"
                    Layout.fillWidth: true
                    model: ["All collections"].concat(library.collections)
                    currentIndex: library.collections.indexOf(win.currentCollection) + 1
                    onActivated: {
                        win.currentCollection = currentIndex > 0 ? currentText : ""
                        win.updateView()
                    }
                    palette.buttonText: win.ink
                }
                Field { id: collectionName; placeholderText: "New collection"; maximumLength: 64 }
                Action { text: "Create"; onClicked: {
                    library.createCollection(collectionName.text)
                    collectionName.clear()
                } }
                Action {
                    text: "Delete collection"
                    enabled: win.currentCollection !== ""
                    onClicked: { confirm.operation = "collection"; confirm.value = win.currentCollection; confirm.open() }
                }
            }

            GridView {
                id: gallery
                objectName: "libraryGallery"
                visible: win.page !== "storage"
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true
                model: library.wallpaperModel
                cellWidth: width / Math.max(2, Math.floor(width / 176))
                cellHeight: cellWidth * .72
                cacheBuffer: 150
                ScrollBar.vertical: ScrollBar {}
                delegate: Surface {
                    id: card
                    required property var model
                    width: gallery.cellWidth - 10
                    height: gallery.cellHeight - 10
                    border.color: win.selectedPath === model.path ? win.accent : win.outline

                    Image {
                        anchors.fill: parent
                        anchors.margins: 6
                        anchors.bottomMargin: 30
                        visible: !card.model.missing
                        source: !card.model.missing ? studio.libraryPreview(card.model.path) : ""
                        fillMode: Image.PreserveAspectCrop
                        asynchronous: true
                        clip: true
                    }
                    Copy {
                        anchors.centerIn: parent
                        visible: !!card.model.missing
                        text: "File missing"
                    }
                    RowLayout {
                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.bottom: parent.bottom
                        anchors.margins: 7
                        Text {
                            Layout.fillWidth: true
                            color: win.ink
                            text: card.model.name
                            elide: Text.ElideRight
                            font.pixelSize: 12
                        }
                        Text {
                            visible: !!card.model.favorite || !!card.model.hidden || card.model.copies > 1 || card.model.video
                            text: card.model.favorite ? "\u2605" : card.model.hidden ? "Excluded" : card.model.copies > 1 ? card.model.copies + " copies" : "Video"
                            color: win.accent
                            font.pixelSize: 11
                        }
                    }
                    TapHandler { onTapped: win.selectedPath = card.model.path }
                    HoverHandler { cursorShape: Qt.PointingHandCursor }
                }
                Copy {
                    anchors.centerIn: parent
                    visible: !gallery.count
                    text: library.folders.length ? "No wallpapers match this view." : "Import a wallpaper folder to begin."
                }
            }

            ScrollView {
                visible: win.page === "storage"
                Layout.fillWidth: true
                Layout.fillHeight: true
                contentWidth: availableWidth
                clip: true
                ColumnLayout {
                    width: parent.width
                    spacing: 12
                    Label { text: "Storage"; color: win.ink; font.pixelSize: 20 }
                    Copy { text: library.statistics.files + " files  |  " + win.fileSize(library.statistics.bytes) + " indexed" }
                    Copy { text: library.cacheSummary.count === undefined ? "Thumbnail cache size unavailable" : library.cacheSummary.count + " cached thumbnails  |  " + win.fileSize(library.cacheSummary.bytes) }
                    Copy { text: library.statistics.missing + " missing  |  " + library.statistics.duplicates + " in duplicate groups  |  " + library.statistics.hidden + " excluded" }
                    RowLayout {
                        Action { text: "Refresh library"; onClicked: library.refresh() }
                        Action { text: "Clear thumbnail cache"; onClicked: library.clearCache() }
                    }
                    Label { text: "Watched folders"; color: win.ink; font.pixelSize: 17 }
                    Repeater {
                        model: library.folders
                        RowLayout {
                            required property string modelData
                            Layout.fillWidth: true
                            Copy { Layout.fillWidth: true; text: modelData }
                            Action {
                                text: "Unwatch"
                                onClicked: { confirm.operation = "folder"; confirm.value = modelData; confirm.open() }
                            }
                        }
                    }
                }
            }
        }

        Loader {
            visible: win.page === "discover"
            active: win.discoverOpened
            Layout.fillWidth: true
            Layout.fillHeight: true
            sourceComponent: DiscoverPane { downloads: win.downloads }
        }

        Loader {
            visible: win.page === "downloads"
            active: visible
            Layout.fillWidth: true
            Layout.fillHeight: true
            sourceComponent: DownloadPane { downloads: win.downloads }
        }

        Loader {
            visible: win.page === "settings"
            active: visible
            Layout.fillWidth: true
            Layout.fillHeight: true
            sourceComponent: DownloadSettings { downloads: win.downloads }
        }

        ColumnLayout {
            visible: win.page === "home"
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 12
            Label { text: "Wallpaper Studio"; color: win.ink; font.pixelSize: 26; font.weight: Font.DemiBold }
            Copy { text: win.library.statistics.files + " wallpapers in your library" }
            RowLayout {
                Action { text: "Discover wallpapers"; emphasized: true; onClicked: win.changePage("discover") }
                Action { text: "Browse Library"; onClicked: win.changePage("all") }
                Action { text: "Downloads"; onClicked: win.changePage("downloads") }
            }
            Item { Layout.fillHeight: true }
        }

        Surface {
            visible: win.libraryPage && win.page !== "storage"
            Layout.preferredWidth: 262
            Layout.fillHeight: true

            ScrollView {
                anchors.fill: parent
                anchors.margins: 11
                contentWidth: availableWidth
                clip: true
                ColumnLayout {
                    width: parent.width
                    spacing: 8
                    Label {
                        Layout.fillWidth: true
                        color: win.ink
                        font.pixelSize: 17
                        font.weight: Font.DemiBold
                        wrapMode: Text.WrapAnywhere
                        text: win.haveSelection ? win.itemDetails.name : "Wallpaper details"
                    }
                    Copy { visible: !win.haveSelection; text: "Select a wallpaper to view its metadata." }
                    ColumnLayout {
                        visible: win.haveSelection
                        Layout.fillWidth: true
                        Copy {
                            Layout.fillWidth: true
                            text: win.haveSelection ? win.itemDetails.width + " × " + win.itemDetails.height +
                                " · " + win.fileSize(win.itemDetails.size) : ""
                        }
                        Copy {
                            visible: win.haveSelection && !!win.itemDetails.video
                            text: "Muted video loop"
                        }
                        Copy { text: win.haveSelection ? "Dominant color: " + library.colors[win.itemDetails.hue] : "" }
                        Copy {
                            visible: win.haveSelection && win.itemDetails.copies > 1
                            text: visible ? win.itemDetails.copies + " byte-identical copies · " + win.itemDetails.digest.slice(0, 8) : ""
                        }
                        Copy {
                            Layout.fillWidth: true
                            wrapMode: Text.WrapAnywhere
                            text: win.haveSelection ? win.itemDetails.path : ""
                        }
                        Copy { text: win.haveSelection && win.itemDetails.applied ? "Last used " + new Date(win.itemDetails.applied * 1000).toLocaleDateString() : "" }
                        RowLayout {
                            Action {
                                text: win.itemDetails.favorite ? "Unfavorite" : "Favorite"
                                onClicked: library.toggleFavorite(win.selectedPath)
                            }
                            Action {
                                text: "Apply"
                                emphasized: true
                                enabled: win.haveSelection && !win.itemDetails.missing
                                onClicked: studio.applyPath(win.selectedPath)
                            }
                        }
                        ComboBox {
                            Layout.fillWidth: true
                            Accessible.name: "Target display"
                            model: studio.monitorLabels
                            currentIndex: studio.monitorIndex
                            onActivated: studio.setMonitor(currentIndex)
                            palette.buttonText: win.ink
                        }
                        Label { text: "Tags"; color: win.ink }
                        Field {
                            id: tags
                            Layout.fillWidth: true
                            placeholderText: "Comma-separated tags"
                            text: win.haveSelection ? win.itemDetails.tags.join(", ") : ""
                            onAccepted: if (win.haveSelection) library.editWallpaper(win.selectedPath, text, win.itemDetails.collections)
                        }
                        Action {
                            text: "Save tags"
                            onClicked: if (win.haveSelection) library.editWallpaper(win.selectedPath, tags.text, win.itemDetails.collections)
                        }
                        Label { text: "Collections"; color: win.ink }
                        Repeater {
                            model: library.collections
                            CheckBox {
                                required property string modelData
                                text: modelData
                                checked: win.haveSelection && win.itemDetails.collections.indexOf(modelData) >= 0
                                palette.windowText: win.ink
                                onToggled: library.setMembership(win.selectedPath, modelData, checked)
                            }
                        }
                        Action {
                            text: win.itemDetails.hidden ? "Include in picker" : "Exclude from picker"
                            onClicked: library.toggleExcluded(win.selectedPath)
                        }
                        Copy {
                            Layout.fillWidth: true
                            visible: win.haveSelection && !!win.itemDetails.windowsWallpaper
                            text: "Windows wallpaper. Use Exclude from picker to hide this copy."
                        }
                        Action {
                            objectName: "recycleWallpaper"
                            text: "Move to Recycle Bin"
                            enabled: win.haveSelection && !win.itemDetails.missing &&
                                !win.itemDetails.windowsWallpaper && !library.recycling
                            onClicked: { confirm.operation = "wallpaper"; confirm.value = win.selectedPath; confirm.open() }
                        }
                    }
                }
            }
        }
    }

    Dialog {
        id: confirm
        objectName: "libraryConfirmation"
        property string operation
        property string value
        anchors.centerIn: parent
        modal: true
        title: operation === "wallpaper" ? "Move wallpaper to Recycle Bin?" :
            operation === "collection" ? "Delete this collection?" : "Stop watching this folder?"
        contentItem: Copy {
            text: confirm.value
            wrapMode: Text.WrapAnywhere
        }
        width: Math.min(470, win.width - 40)
        footer: DialogButtonBox {
            background: Item {}
            Action {
                text: "Cancel"
                DialogButtonBox.buttonRole: DialogButtonBox.RejectRole
            }
            Action {
                objectName: "confirmLibraryOperation"
                text: confirm.operation === "wallpaper" ? "Move to Recycle Bin" :
                    confirm.operation === "collection" ? "Delete collection" : "Unwatch folder"
                emphasized: true
                DialogButtonBox.buttonRole: DialogButtonBox.AcceptRole
            }
        }
        onAccepted: {
            if (operation === "wallpaper") library.recycle(value)
            else if (operation === "collection") {
                library.deleteCollection(value)
                win.currentCollection = ""
                win.updateView()
            } else library.removeFolder(value)
        }
    }
}
