import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

ScrollView {
    id: pane
    required property var downloads
    contentWidth: availableWidth
    clip: true
    property var dailyKeywords: downloads.preferences.keywords.split("\n").filter(value => value.trim())

    function addKeyword() {
        const value = newKeyword.text.trim()
        if (!value || dailyKeywords.length >= 12 ||
                dailyKeywords.some(keyword => keyword.toLowerCase() === value.toLowerCase()))
            return
        dailyKeywords = dailyKeywords.concat([value])
        newKeyword.clear()
    }

    ColumnLayout {
        width: parent.width
        spacing: 11
        Label { text: "Download settings"; color: "#f8edf1"; font.pixelSize: 23; font.weight: Font.DemiBold }
        RowLayout {
            Layout.fillWidth: true
            Label {
                Layout.fillWidth: true
                text: pane.downloads.preferences.folder
                color: "#c6adb7"
                wrapMode: Text.WrapAnywhere
            }
            Button { text: "Choose folder"; onClicked: pane.downloads.chooseFolder() }
        }
        CheckBox { id: daily; text: "Download new wallpapers daily"; checked: pane.downloads.preferences.daily }
        Label {
            Layout.fillWidth: true
            text: "Studio checks once per local day while running. Daily searches use SFW results."
            color: "#c6adb7"
            wrapMode: Text.Wrap
        }
        GridLayout {
            columns: 2
            rowSpacing: 8
            Label { text: "Daily quota"; color: "#f8edf1" }
            SpinBox { id: quota; from: 1; to: 30; value: pane.downloads.preferences.quota; editable: true }
            Label { text: "Max wallpapers per batch"; color: "#f8edf1" }
            SpinBox { id: batch; from: 1; to: 48; value: pane.downloads.preferences.batch; editable: true }
            Label { text: "Max MB per file"; color: "#f8edf1" }
            SpinBox { id: size; from: 1; to: 200; value: pane.downloads.preferences.megabytes; editable: true }
        }
        Label { text: "Daily keywords"; color: "#f8edf1" }
        RowLayout {
            Layout.fillWidth: true
            TextField {
                id: newKeyword
                Layout.fillWidth: true
                placeholderText: "Add a search keyword"
                maximumLength: 120
                onAccepted: pane.addKeyword()
            }
            Button {
                text: "Add"
                enabled: pane.dailyKeywords.length < 12 && !!newKeyword.text.trim()
                onClicked: pane.addKeyword()
            }
        }
        Repeater {
            model: pane.dailyKeywords
            RowLayout {
                required property int index
                required property string modelData
                Layout.fillWidth: true
                Label {
                    Layout.fillWidth: true
                    text: parent.modelData
                    color: "#f8edf1"
                    wrapMode: Text.Wrap
                }
                Button {
                    Accessible.name: "Remove " + parent.modelData
                    text: "Remove"
                    onClicked: {
                        const position = parent.index
                        pane.dailyKeywords = pane.dailyKeywords.filter((_, index) => index !== position)
                    }
                }
            }
        }
        Button {
            text: "Save download settings and keywords"
            onClicked: pane.downloads.savePreferences(daily.checked, quota.value, batch.value, size.value,
                                                     pane.dailyKeywords.join("\n"))
        }
        Label {
            text: pane.downloads.preferences.hasKey ? "Wallhaven API key saved" : "Wallhaven API key (optional)"
            color: "#f8edf1"
        }
        RowLayout {
            Layout.fillWidth: true
            TextField {
                id: key
                Layout.fillWidth: true
                echoMode: TextInput.Password
                maximumLength: 128
                placeholderText: pane.downloads.preferences.hasKey ? "Enter a replacement key" : "Paste Wallhaven API key"
            }
            Button {
                text: "Save key"
                enabled: key.text.length > 0
                onClicked: { pane.downloads.setKey(key.text); key.clear() }
            }
            Button {
                text: "Remove key"
                enabled: pane.downloads.preferences.hasKey
                onClicked: pane.downloads.setKey("")
            }
        }
        Label {
            Layout.fillWidth: true
            color: "#fc748e"
            text: pane.downloads.status
            wrapMode: Text.Wrap
        }
    }
}
