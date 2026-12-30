import QtQuick
import QtQuick.Controls as C

C.AbstractButton {
    id: button
    required property string symbol
    required property string hint
    property bool motion: true
    property bool outlined: false
    property bool spinning: false
    property int glyph: 22
    implicitWidth: 34
    implicitHeight: 34
    Accessible.name: hint
    C.ToolTip.visible: hovered || visualFocus
    C.ToolTip.delay: 450
    C.ToolTip.text: hint
    hoverEnabled: true
    scale: down ? 0.91 : 1
    Behavior on scale { NumberAnimation { duration: button.motion ? 110 : 0 } }
    background: Rectangle {
        radius: 9
        color: button.hovered || button.visualFocus ? "#354352" : button.outlined ? "#111A21" : "transparent"
        border.width: button.outlined || button.visualFocus ? 1 : 0
        border.color: button.visualFocus ? "#FFD34D" : "#B39455"
        Behavior on color { ColorAnimation { duration: button.motion ? 180 : 0 } }
    }
    contentItem: Item {
        Image {
            id: graphic
            anchors.centerIn: parent
            width: button.glyph
            height: width
            sourceSize: Qt.size(60, 60)
            source: "../images/" + button.symbol + ".svg"
            smooth: true
            mipmap: true
            NumberAnimation on rotation {
                running: button.spinning && button.motion && button.visible
                duration: 900
                from: 0
                to: 360
                loops: Animation.Infinite
                onStopped: graphic.rotation = 0
            }
        }
    }
}
