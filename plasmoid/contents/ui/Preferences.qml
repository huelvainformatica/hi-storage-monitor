pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import QtQuick.Controls as C

Flickable {
    id: view
    required property var panelObject
    property var localRows: []
    Component.onCompleted: localRows = panelObject.snapshot.rows.filter(r=>!r.remote)
    boundsBehavior: Flickable.StopAtBounds
    clip: true
    contentWidth: width
    contentHeight: body.implicitHeight
    C.ScrollBar.vertical: C.ScrollBar { width: 7 }
    component Caption: Text {
        color: "#BCC5CF"
        textFormat: Text.PlainText
        font.pixelSize: 14
        wrapMode: Text.Wrap
        Layout.fillWidth: true
    }
    component Field: C.TextField {
        color: "#F5F7FA"
        placeholderTextColor: "#94A6B8"
        font.pixelSize: 14
        padding: 8
        implicitHeight: 36
        background: Rectangle { radius: 7; color: "#0D1721"; border.color: parent.activeFocus ? "#FFD34D" : "#475869" }
    }
    component Check: C.CheckBox {
        id: check
        padding: 0
        spacing: 8
        indicator: Rectangle {
            implicitWidth: 18; implicitHeight: 18; radius: 5
            anchors.verticalCenter: parent.verticalCenter
            color: "#0B141E"; border.color: check.checked || check.visualFocus ? "#FFD34D" : "#67798C"
            Image { anchors.fill: parent; visible: check.checked; source: "../images/save.svg" }
        }
        contentItem: Text { leftPadding: 26; text: check.text; color: "#F5F7FA"; font.pixelSize: 14; verticalAlignment: Text.AlignVCenter }
    }
    ColumnLayout {
        id: body
        width: view.width-10
        spacing: 12
        ColumnLayout {
            visible: view.panelObject.about
            Layout.fillWidth: true
            spacing: 12
            Item {
                Layout.preferredWidth: 78; Layout.preferredHeight: 78; Layout.alignment: Qt.AlignHCenter
                Image { anchors.fill: parent; anchors.margins: -6; source: "../images/halo.svg" }
                Image { anchors.fill: parent; source: "../images/hi.png"; fillMode: Image.PreserveAspectFit; mipmap: true }
            }
            Caption { text: "HI Storage Monitor"; font.bold: true; color: "#FFD34D"; font.pixelSize: 18; horizontalAlignment: Text.AlignHCenter }
            Caption { text: "Versión 0.5.0"; horizontalAlignment: Text.AlignHCenter; Layout.topMargin: -7 }
            MetalLine { Layout.fillWidth: true }
            Caption { text: "Creado por Huelva Informática\nDirección artística y técnica de Azul\nResponsable del proyecto: Gonzalo\nDesarrollo: Codex"; lineHeight: 1.45; horizontalAlignment: Text.AlignHCenter }
            Caption { text: "Google Drive es una marca de Google. Identificador de Hetzner, fuente Hetzner Online GmbH."; font.pixelSize: 13; horizontalAlignment: Text.AlignHCenter }
            C.AbstractButton {
                objectName: "aboutLink"
                Layout.alignment: Qt.AlignHCenter
                text: "huelvainformatica.com"
                contentItem: Text { text: "huelvainformatica.com"; font.underline: true; color: "#FFD34D" }
                onClicked: Qt.openUrlExternally("https://huelvainformatica.com/")
            }
        }
        ColumnLayout {
            Layout.fillWidth: true
            visible: !view.panelObject.about
            spacing: 11
            RowLayout {
                Caption { text: "APARIENCIA"; font.letterSpacing: 1.6; color: "#FFD34D"; font.bold: true }
                IconAction { symbol: "info"; hint: "Acerca de"; motion: view.panelObject.motion; onClicked: view.panelObject.about=true }
            }
            RowLayout {
                Caption { text: "Opacidad" }
                C.Slider {
                    id: slider
                    objectName: "opacity"
                    Layout.fillWidth: true
                    Layout.minimumWidth: 90
                    from: 55; to: 100; stepSize: 1
                    value: view.panelObject.glass
                    Accessible.name: "Opacidad del fondo"
                    background: Rectangle {
                        x: slider.leftPadding; y: slider.height/2-2
                        width: slider.availableWidth; height: 4; radius: 2; color: "#415465"
                        Rectangle { width: parent.width*slider.visualPosition; height: 4; radius: 2; color: "#D7B200" }
                    }
                    handle: Rectangle {
                        x: slider.leftPadding+slider.visualPosition*(slider.availableWidth-width)
                        y: slider.height/2-height/2
                        implicitWidth: 15; implicitHeight: 15; radius: 8; color: "#FFD34D"
                    }
                    onMoved: {
                        view.panelObject.glass=value
                        if (view.panelObject.preferences) view.panelObject.preferences.glassOpacity=value
                    }
                }
                Caption { text: view.panelObject.glass + " %"; Layout.fillWidth: false }
            }
            Check {
                objectName: "reduce"
                text: "Reducir movimiento"
                checked: view.panelObject.reduced
                onToggled: {
                    view.panelObject.reduced=checked
                    if (view.panelObject.preferences) view.panelObject.preferences.reduceMotion=checked
                }
            }
            MetalLine { Layout.fillWidth: true }
            C.AbstractButton {
                objectName: "monitoring"
                id: monitorButton
                Layout.fillWidth: true
                implicitHeight: 36
                text: "Monitorización e historial de alertas  ›"
                contentItem: Text {
                    text: monitorButton.text; color: "#FFD34D"; font.pixelSize: 14
                    horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
                }
                background: Rectangle { radius: 8; color: "#14212D"; border.color: "#586574" }
                onClicked: view.panelObject.client.request("Analyze", [""])
            }
            Caption { text: "UNIDADES LOCALES"; color: "#FFD34D"; font.bold: true; font.letterSpacing: 1.5 }
            Caption { text: "El orden menor aparece primero. Guarda los cambios de cada unidad por separado." }
            Repeater {
                model: view.localRows
                delegate: Rectangle {
                    id: item
                    required property var modelData
                    Layout.fillWidth: true
                    implicitHeight: options.implicitHeight+22
                    color: "#14212D"; radius: 12; border.color: "#354B60"
                    ColumnLayout {
                        id: options
                        anchors { left: parent.left; right: parent.right; top: parent.top; margins: 11 }
                        spacing: 8
                        RowLayout {
                            DriveIcon { kind: item.modelData.medium; Layout.preferredWidth: 26; Layout.preferredHeight: 26 }
                            Caption { text: item.modelData.name; color: "#F5F7FA"; font.bold: true }
                        }
                        Field {
                            id: aliasInput
                            Layout.fillWidth: true
                            Layout.minimumWidth: 0
                            maximumLength: 64
                            text: item.modelData.alias
                            placeholderText: "Nombre automático"
                            Accessible.name: "Nombre personalizado"
                        }
                        RowLayout {
                            Check { id: hide; text: "Ocultar"; checked: item.modelData.hidden }
                            Item { Layout.fillWidth: true }
                            Caption { text: "Orden"; Layout.fillWidth: false }
                            Field {
                                id: rank
                                Layout.preferredWidth: 58
                                text: String(item.modelData.order)
                                validator: IntValidator { bottom: 0; top: 9999 }
                                Accessible.name: "Orden"
                            }
                            IconAction {
                                objectName: "save-" + item.modelData.key
                                hint: "Guardar preferencias de la unidad"
                                symbol: "save"; outlined: true
                                enabled: rank.acceptableInput
                                motion: view.panelObject.motion
                                onClicked: view.panelObject.client.request("Configure",[JSON.stringify({
                                    key:item.modelData.key, alias:aliasInput.text.trim(),
                                    order:Number(rank.text),hidden:hide.checked})])
                            }
                        }
                    }
                }
            }
        }
    }
}
