import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

ColumnLayout {
    id: pane
    required property var downloads
    spacing: 12

    Label {
        text: "Downloads"
        color: "#f8edf1"
        font.pixelSize: 23
        font.weight: Font.DemiBold
    }
    ListView {
        id: queue
        objectName: "wallhavenQueue"
        Layout.fillWidth: true
        Layout.fillHeight: true
        model: pane.downloads.queueModel
        clip: true
        spacing: 7
        ScrollBar.vertical: ScrollBar {}

        delegate: Rectangle {
            id: entry
            required property var job
            width: queue.width - 10
            height: 82
            radius: 10
            color: "#22171e"
            border.color: "#573843"
            RowLayout {
                anchors.fill: parent
                anchors.margins: 10
                ColumnLayout {
                    Layout.fillWidth: true
                    Label {
                        Layout.fillWidth: true
                        text: "wallhaven-" + entry.job.id + "  ·  " + entry.job.status
                        color: "#f8edf1"
                        font.weight: Font.DemiBold
                    }
                    Label {
                        Layout.fillWidth: true
                        text: entry.job.detail || entry.job.path || entry.job.folder
                        color: "#c6adb7"
                        elide: Text.ElideMiddle
                    }
                    ProgressBar {
                        Layout.fillWidth: true
                        visible: entry.job.status === "Downloading"
                        indeterminate: !entry.job.total
                        value: entry.job.total ? Math.min(1, entry.job.received / entry.job.total) : 0
                    }
                }
                Button {
                    visible: entry.job.status === "Queued" || entry.job.status === "Downloading"
                    text: "Cancel"
                    onClicked: pane.downloads.cancel(entry.job.number)
                }
                Button {
                    visible: entry.job.status === "Cancelled" || entry.job.status === "Failed"
                    text: "Retry"
                    onClicked: pane.downloads.retry(entry.job.number)
                }
            }
        }
        Label {
            anchors.centerIn: parent
            visible: queue.count === 0
            text: "No downloads yet. Queue wallpapers from Discover."
            color: "#c6adb7"
        }
    }
}
