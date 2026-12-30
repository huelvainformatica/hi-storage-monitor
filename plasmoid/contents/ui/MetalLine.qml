import QtQuick
Rectangle {
    id: rule
    property bool vertical: false
    implicitWidth: vertical ? 1 : 36
    implicitHeight: vertical ? 30 : 1
    gradient: Gradient {
        orientation: rule.vertical ? Gradient.Vertical : Gradient.Horizontal
        GradientStop { position: 0; color: "#7B89939D" }
        GradientStop { position: 0.42; color: "#ACB2BAC2" }
        GradientStop { position: 1; color: "#627E8C99" }
    }
}
