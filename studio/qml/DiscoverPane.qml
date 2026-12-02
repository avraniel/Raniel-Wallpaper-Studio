import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

ColumnLayout {
    id: view
    required property var downloads
    property var selected: ({})
    readonly property var ids: Object.keys(selected)
    readonly property color ink: "#f8edf1"
    readonly property color muted: "#c6adb7"
    readonly property color accent: "#fc748e"
    spacing: 10

    function submit() {
        downloads.search(keyword.text, category.currentValue, purity.currentValue,
                         resolution.currentValue, aspect.currentValue, sort.currentValue,
                         order.currentIndex === 0 ? "desc" : "asc")
    }

    Connections {
        target: view.downloads
        function onResultsChanged() { view.selected = ({}) }
    }

    component Action: Button {
        id: action
        property bool prominent: false
        implicitHeight: 34
        leftPadding: 13
        rightPadding: 13
        contentItem: Label {
            text: action.text
            color: action.enabled ? view.ink : view.muted
            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
        }
        background: Rectangle {
            radius: 7
            color: action.enabled && action.prominent ? "#8f2f4d" : action.hovered ? "#3d2732" : "#291d25"
            border.color: action.activeFocus ? view.accent : "#573843"
        }
    }

    component Filter: ComboBox {
        id: control
        Layout.fillWidth: true
        implicitHeight: 35
        textRole: "label"
        valueRole: "value"
        indicator: Label {
            anchors.right: parent.right
            anchors.rightMargin: 10
            anchors.verticalCenter: parent.verticalCenter
            text: "⌄"
            color: view.muted
        }
        background: Rectangle {
            radius: 7
            color: control.hovered ? "#3d2732" : "#291d25"
            border.color: control.activeFocus ? view.accent : "#573843"
        }
    }

    RowLayout {
        Layout.fillWidth: true
        Label {
            text: "Discover"
            color: view.ink
            font.pixelSize: 23
            font.weight: Font.DemiBold
        }
        Item { Layout.fillWidth: true }
        Action {
            text: "Select page"
            enabled: downloads.results.length > 0
            onClicked: {
                const next = {}
                const limit = downloads.preferences.batch
                for (const result of downloads.results.slice(0, limit))
                    next[result.id] = true
                view.selected = next
            }
        }
        Action {
            prominent: true
            text: view.ids.length ? "Queue selected (" + view.ids.length + ")" : "Queue selected"
            enabled: view.ids.length > 0
            onClicked: downloads.enqueue(view.ids)
        }
    }

    RowLayout {
        Layout.fillWidth: true
        TextField {
            id: keyword
            Layout.fillWidth: true
            placeholderText: "Search Wallhaven"
            placeholderTextColor: view.muted
            background: Rectangle { radius: 7; color: "#291d25"; border.color: keyword.activeFocus ? view.accent : "#573843" }
            maximumLength: 240
            selectByMouse: true
            onAccepted: view.submit()
        }
        Action { prominent: true; text: downloads.searching ? "Searching…" : "Search"; enabled: !downloads.searching; onClicked: view.submit() }
    }

    RowLayout {
        Layout.fillWidth: true
        Filter {
            id: category
            Accessible.name: "Category"
            model: [
                {label: "All categories", value: "111"}, {label: "General", value: "100"},
                {label: "Anime", value: "010"}, {label: "People", value: "001"},
                {label: "General + anime", value: "110"}, {label: "General + people", value: "101"},
                {label: "Anime + people", value: "011"}
            ]
        }
        Filter {
            id: resolution
            Accessible.name: "Minimum resolution"
            model: [
                {label: "Any resolution", value: ""}, {label: "1080p or higher", value: "1920x1080"},
                {label: "1440p or higher", value: "2560x1440"}, {label: "4K or higher", value: "3840x2160"}
            ]
        }
        Filter {
            id: aspect
            Accessible.name: "Aspect ratio"
            model: [{label: "Any ratio", value: ""}, {label: "16:9", value: "16x9"},
                    {label: "16:10", value: "16x10"}, {label: "21:9", value: "21x9"},
                    {label: "4:3", value: "4x3"}, {label: "9:16", value: "9x16"},
                    {label: "1:1", value: "1x1"}]
        }
    }

    RowLayout {
        Layout.fillWidth: true
        Filter {
            id: purity
            Accessible.name: "Purity"
            model: [
                {label: "SFW only", value: "100"}, {label: "SFW + sketchy", value: "110"},
                {label: "All purities (API key)", value: "111"}
            ]
        }
        Filter {
            id: sort
            Accessible.name: "Sort by"
            model: [{label: "Relevance", value: "relevance"}, {label: "Date added", value: "date_added"},
                    {label: "Views", value: "views"}, {label: "Favorites", value: "favorites"},
                    {label: "Top list", value: "toplist"}, {label: "Random", value: "random"}]
        }
        Filter {
            id: order
            Accessible.name: "Sort direction"
            model: [{label: "Descending", value: "desc"}, {label: "Ascending", value: "asc"}]
        }
    }

    Label {
        Layout.fillWidth: true
        text: downloads.status
        color: view.accent
        elide: Text.ElideRight
        visible: text.length > 0
    }

    GridView {
        id: results
        objectName: "wallhavenResults"
        Layout.fillWidth: true
        Layout.fillHeight: true
        clip: true
        cellWidth: width / Math.max(2, Math.floor(width / 230))
        cellHeight: cellWidth * .76
        model: downloads.results
        ScrollBar.vertical: ScrollBar {}

        delegate: Rectangle {
            id: card
            required property var modelData
            width: results.cellWidth - 10
            height: results.cellHeight - 10
            radius: 11
            color: "#22171e"
            border.color: view.selected[modelData.id] ? view.accent : "#583541"

            Image {
                anchors.fill: parent
                anchors.margins: 7
                anchors.bottomMargin: 43
                source: card.modelData.thumbnail
                asynchronous: true
                fillMode: Image.PreserveAspectCrop
                clip: true
            }

            CheckBox {
                x: 8
                y: 7
                checked: !!view.selected[card.modelData.id]
                Accessible.name: "Select wallpaper " + card.modelData.id
                background: Rectangle { radius: 6; color: "#ec100d13" }
                onToggled: {
                    const next = Object.assign({}, view.selected)
                    if (checked) next[card.modelData.id] = true
                    else delete next[card.modelData.id]
                    view.selected = next
                }
            }

            RowLayout {
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.bottom: parent.bottom
                anchors.margins: 7
                Label {
                    Layout.fillWidth: true
                    text: card.modelData.resolution || card.modelData.id
                    color: view.ink
                    elide: Text.ElideRight
                }
                Action {
                    text: "Download"
                    onClicked: view.downloads.enqueue([card.modelData.id])
                }
            }
        }
        Label {
            anchors.centerIn: parent
            visible: !results.count && !downloads.searching
            color: view.muted
            text: downloads.status ? "" : "Search by keyword or browse with your filters."
        }
        BusyIndicator { anchors.centerIn: parent; running: downloads.searching; visible: running }
    }

    RowLayout {
        Layout.alignment: Qt.AlignHCenter
        visible: downloads.lastPage > 1
        Action { text: "Previous"; enabled: downloads.page > 1 && !downloads.searching
                 onClicked: downloads.searchPage(downloads.page - 1) }
        Label { text: downloads.page + " / " + downloads.lastPage; color: view.muted }
        Action { text: "Next"; enabled: downloads.page < downloads.lastPage && !downloads.searching
                 onClicked: downloads.searchPage(downloads.page + 1) }
    }
}
