import QtQuick

Window {
    id: notice
    required property var studio
    required property color accent
    required property color surface
    required property color ink
    property string wallpaper: ""
    color: "transparent"
    title: "Wallpaper changed"
    width: 310
    height: 62
    transientParent: null
    flags: Qt.FramelessWindowHint | Qt.Tool | Qt.WindowStaysOnTopHint |
           Qt.WindowDoesNotAcceptFocus | Qt.WindowTransparentForInput

    Connections {
        target: notice.studio
        function onWallpaperApplied(name) {
            const area = notice.studio.noticeArea()
            notice.wallpaper = name
            notice.x = area.x + Math.max(0, area.width - notice.width - 18)
            notice.y = area.y + Math.max(0, area.height - notice.height - 18)
            notice.show()
            dismissal.restart()
        }
    }

    Timer {
        id: dismissal
        interval: 2600
        onTriggered: notice.hide()
    }

    Rectangle {
        anchors.fill: parent
        color: notice.surface
        radius: 13
        border.color: Qt.darker(notice.accent, 1.8)
        Rectangle {
            x: 12
            anchors.verticalCenter: parent.verticalCenter
            width: 29
            height: width
            radius: 8
            color: Qt.darker(notice.accent, 3.3)
            Text { anchors.centerIn: parent; text: "\u2713"; color: notice.accent; font.pixelSize: 16 }
        }
        Column {
            anchors.left: parent.left
            anchors.leftMargin: 51
            anchors.right: parent.right
            anchors.rightMargin: 12
            anchors.verticalCenter: parent.verticalCenter
            spacing: 3
            Text { text: "Wallpaper changed"; color: notice.ink; font.pixelSize: 14; font.weight: Font.DemiBold }
            Text {
                width: parent.width
                text: notice.wallpaper
                color: notice.ink
                elide: Text.ElideRight
                opacity: .73
                font.pixelSize: 12
            }
        }
    }
}