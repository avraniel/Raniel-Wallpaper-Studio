import QtQuick

Window {
    id: surface
    required property url before
    required property url after
    required property int effectMode
    required property int duration
    required property real displayAspect
    property bool running: false
    property bool complete: false
    property bool presented: presentedFrames > 0
    property int presentedFrames: 0
    readonly property bool ready: oldImage.status === Image.Ready && newImage.status === Image.Ready
    readonly property bool failed: oldImage.status === Image.Error || newImage.status === Image.Error ||
        effect.status === ShaderEffect.Error
    property real progress: 0
    color: "transparent"
    transientParent: null
    flags: Qt.FramelessWindowHint | Qt.Tool | Qt.WindowDoesNotAcceptFocus | Qt.WindowTransparentForInput
    onFrameSwapped: presentedFrames += 1

    onRunningChanged: if (running) animation.start()

    NumberAnimation {
        id: animation
        target: surface
        property: "progress"
        from: 0
        to: 1
        duration: surface.duration
        easing.type: Easing.InOutCubic
        onFinished: surface.complete = true
    }

    Image {
        id: oldImage
        visible: false
        asynchronous: true
        cache: false
        fillMode: Image.PreserveAspectFit
        autoTransform: true
        sourceSize: Qt.size(2560, 1440)
        source: surface.before
    }
    Image {
        id: newImage
        visible: false
        asynchronous: true
        cache: false
        fillMode: Image.PreserveAspectFit
        autoTransform: true
        sourceSize: Qt.size(2560, 1440)
        source: surface.after
    }

    ShaderEffect {
        id: effect
        anchors.fill: parent
        visible: surface.ready && !surface.failed
        property var oldTexture: oldImage
        property var newTexture: newImage
        property real progress: surface.progress
        property real effectMode: surface.effectMode
        property real displayAspect: surface.displayAspect
        property real oldAspect: Math.max(1, oldImage.implicitWidth) / Math.max(1, oldImage.implicitHeight)
        property real newAspect: Math.max(1, newImage.implicitWidth) / Math.max(1, newImage.implicitHeight)
        fragmentShader: "transition.frag.qsb"
    }
}
