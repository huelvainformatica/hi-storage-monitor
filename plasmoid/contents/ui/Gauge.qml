import QtQuick


Item {
    id: gauge
    required property var percent
    required property color tint
    required property bool motion
    readonly property bool known: typeof percent === "number" && isFinite(percent)
    readonly property real fraction: known ? Math.max(0, Math.min(1, percent / 100)) : 0
    property real progress: 0
    property color ink: tint
    Behavior on ink { ColorAnimation { duration: gauge.motion ? 210 : 0 } }
    Behavior on progress {
        enabled: gauge.motion && gauge.known
        NumberAnimation { duration: 560; easing.type: Easing.OutCubic }
    }
    Component.onCompleted: progress = Qt.binding(() => fraction)
    readonly property real line: width * .078
    Rectangle {
        anchors.fill: parent
        color: "#0B131C"
        radius: width/2
        border.color: "#364047"
        border.width: gauge.line
    }
    Canvas {
        id: arc
        anchors.centerIn: parent
        width: (gauge.width+6)*2
        height: width
        scale: .5
        antialiasing: true
        smooth: true
        visible: gauge.known
        property real amount: gauge.progress
        property color color: gauge.ink
        onAmountChanged: requestPaint()
        onColorChanged: requestPaint()
        onVisibleChanged: if (visible) requestPaint()
        onPaint: {
            const c = getContext("2d")
            c.reset()
            if (amount <= 0) return
            c.lineCap = "round"
            c.beginPath()
            c.arc(width/2,height/2,gauge.width-gauge.line,-Math.PI/2,amount*2*Math.PI-Math.PI/2,false)
            c.strokeStyle = Qt.alpha(color,.12)
            c.lineWidth = gauge.line*2+8
            c.stroke()
            c.strokeStyle = color
            c.lineWidth = gauge.line*2
            c.stroke()
        }
    }
    Text {
        anchors.centerIn: parent
        width: gauge.width - gauge.line*2 - 2
        horizontalAlignment: Text.AlignHCenter
        font.pixelSize: gauge.width*.26
        font.weight: Font.Bold
        font.letterSpacing: -.45
        fontSizeMode: Text.HorizontalFit
        minimumPixelSize: 8
        color: gauge.known ? "#F5F7FA" : "#BCC5CF"
        text: gauge.known ? Number(gauge.percent).toLocaleString(Qt.locale("es_ES"), "f", 1) + "%" : "—"
    }
}
