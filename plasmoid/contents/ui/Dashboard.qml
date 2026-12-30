pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import QtQuick.Controls as C
import org.kde.kirigami as K

Rectangle {
    id: panel
    property bool expanded: false
    property bool editing: false
    property bool about: false
    property var preferences: null
    property var sourceClient: null
    Loader { id: live; active: !panel.sourceClient; source: "Client.qml" }
    readonly property var client: sourceClient || live.item
    readonly property var snapshot: client ? client.snapshot : ({rows:[]})
    readonly property bool online: client ? client.online : false
    readonly property bool motion: !reduced && K.Units.longDuration > 0
    property int glass: preferences ? preferences.glassOpacity : 90
    property bool reduced: preferences ? preferences.reduceMotion : false
    readonly property bool narrow: width < 380
    readonly property var visibleRows: snapshot.rows.filter(r=>!r.hidden && !r.remote).concat(snapshot.rows.filter(r=>!r.hidden && r.remote))
    readonly property bool busy: !!snapshot.busy || snapshot.rows.some(r=>r.status === "updating")
    readonly property string problem: (client && client.problem) || snapshot.error || snapshot.accountError ||
        (online ? "" : "Esperando al motor…")
    readonly property int pad: narrow ? 12 : 15
    readonly property int naturalHeight: Math.ceil(header.implicitHeight + 2*pad + controls.implicitHeight +
        brand.implicitHeight + 58 + (problem ? warning.implicitHeight + 10 : 0) +
        (list.count ? list.contentHeight : 96))
    implicitWidth: 412
    implicitHeight: Math.max(265,Math.min(790,naturalHeight))
    color: "transparent"
    radius: 21
    function updateRows() {
        let group = ""
        for (let i=0; i<visibleRows.length; i++) {
            const row = visibleRows[i]
            const section = row.remote ? "NUBE" : "LOCAL"
            const headerText = group === section ? "" : section
            group = section
            let pos = i
            while (pos < entries.count && entries.get(pos).ident !== row.key) pos++
            const payload = JSON.stringify(row)
            if (pos === entries.count) entries.insert(i, {ident:row.key, payload:payload, sectionText:headerText})
            else {
                if (pos !== i) entries.move(pos,i,1)
                if (entries.get(i).payload !== payload) entries.setProperty(i,"payload",payload)
                if (entries.get(i).sectionText !== headerText) entries.setProperty(i,"sectionText",headerText)
            }
        }
        if (entries.count > visibleRows.length) entries.remove(visibleRows.length,entries.count-visibleRows.length)
    }
    ListModel { id: entries }
    onVisibleRowsChanged: Qt.callLater(updateRows)
    Component.onCompleted: updateRows()
    Rectangle {
        anchors.fill: parent
        radius: panel.radius
        opacity: panel.glass/100
        gradient: Gradient {
            GradientStop { position: 0; color: "#192530" }
            GradientStop { position: .09; color: "#0A1118" }
            GradientStop { position: .68; color: "#080F16" }
            GradientStop { position: 1; color: "#060C11" }
        }
        border.color: "#788897"
    }
    Rectangle {
        anchors.fill: parent
        anchors.margins: 2
        radius: panel.radius-2
        color: "transparent"
        border.color: "#17FFFFFF"
    }
    Rectangle {
        anchors.top: parent.top
        anchors.horizontalCenter: parent.horizontalCenter
        width: parent.width - 44
        height: 1
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0; color: "transparent" }
            GradientStop { position: 0.33; color: "#AEC4D6" }
            GradientStop { position: 1; color: "transparent" }
        }
    }
    MetalLine { anchors.top: parent.top; anchors.horizontalCenter: parent.horizontalCenter; width: parent.width*.84 }
    ColumnLayout {
        anchors.fill: parent
        anchors.margins: panel.pad
        spacing: 10
        RowLayout {
            id: header
            spacing: panel.narrow ? 1 : 2
            Layout.leftMargin: panel.narrow ? 0 : 5
            Item {
                Layout.preferredWidth: panel.narrow ? 33 : 47
                Layout.preferredHeight: panel.narrow ? 33 : 39
                Image { anchors.fill: parent; anchors.margins: -6; source: "../images/halo.svg"; mipmap: true }
                Image { anchors.centerIn: parent; width: parent.width; height: width; source: "../images/hi.png"; fillMode: Image.PreserveAspectFit; mipmap: true }
            }
            MetalLine { vertical: true; Layout.preferredHeight: 24; Layout.leftMargin: panel.narrow ? 1 : 9; Layout.rightMargin: panel.narrow ? 2 : 10 }
            Text {
                Layout.fillWidth: true
                Layout.minimumWidth: 0
                Layout.preferredHeight: 34
                text: panel.about ? "Acerca de" : panel.editing ? "Preferencias" : "HI Storage Monitor"
                color: "#F5F7FA"
                font.weight: Font.Bold
                font.pixelSize: 18
                font.letterSpacing: -.55
                fontSizeMode: Text.HorizontalFit
                minimumPixelSize: 12
                verticalAlignment: Text.AlignVCenter
                maximumLineCount: 1
            }
            IconAction {
                objectName: "refresh"
                visible: !panel.editing
                hint: "Actualizar almacenamientos"
                symbol: "refresh"
                motion: panel.motion
                spinning: panel.busy
                enabled: !panel.snapshot.busy || !panel.online
                onClicked: panel.client.request("Refresh")
            }
            MetalLine { visible: !panel.editing; vertical: true; Layout.preferredHeight: 21 }
            IconAction {
                objectName: "expand"
                visible: !panel.editing
                hint: panel.expanded ? "Vista compacta" : "Vista ampliada"
                symbol: panel.expanded ? "compact" : "expand"
                motion: panel.motion
                onClicked: panel.expanded = !panel.expanded
            }
            MetalLine { vertical: true; Layout.preferredHeight: 21 }
            IconAction {
                objectName: "settings"
                hint: panel.editing ? "Volver" : "Configuración"
                symbol: panel.editing ? "back" : "settings"
                motion: panel.motion
                onClicked: {
                    if (panel.about) panel.about = false
                    else panel.editing = !panel.editing
                }
            }
        }
        Text {
            id: warning
            visible: panel.problem.length > 0
            Layout.fillWidth: true
            color: "#FFD34D"
            text: panel.problem
            wrapMode: Text.Wrap
            font.pixelSize: 13
        }
        ListView {
            id: list
            objectName: "units"
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumHeight: 40
            visible: !panel.editing
            clip: true
            model: entries
            cacheBuffer: 980
            boundsBehavior: Flickable.StopAtBounds
            C.ScrollBar.vertical: C.ScrollBar { id: bar; width: 7 }
            Text {
                anchors.centerIn: parent
                visible: !list.count && panel.online
                color: "#BCC5CF"
                text: "Sin unidades visibles"
            }
            add: Transition {
                enabled: panel.motion
                NumberAnimation { property: "opacity"; from: 0; to: 1; duration: 280 }
            }
            remove: Transition {
                enabled: panel.motion
                NumberAnimation { property: "opacity"; to: 0; duration: 250 }
            }
            displaced: Transition {
                enabled: panel.motion
                NumberAnimation { property: "y"; duration: 280; easing.type: Easing.OutCubic }
            }
            delegate: Column {
                id: unit
                required property string payload
                required property string sectionText
                required property int index
                width: list.width - (list.contentHeight > list.height + 1 ? 10 : 0)
                Item { width: 1; height: unit.index === 0 ? 0 : 8 }
                RowLayout {
                    width: parent.width
                    height: unit.index === 0 ? 29 : 32
                    visible: !!unit.sectionText
                    spacing: 11
                    Text {
                        Layout.leftMargin: 6
                        Layout.bottomMargin: unit.index === 0 ? 6 : 1
                        text: unit.sectionText
                        font.letterSpacing: 4.5
                        font.pixelSize: 13
                        font.bold: true
                        color: "#F6C742"
                    }
                    MetalLine { Layout.fillWidth: true; Layout.bottomMargin: unit.index === 0 ? 6 : 1 }
                }
                StorageCard {
                    width: parent.width
                    dataRow: JSON.parse(unit.payload)
                    activeFocusOnTab: true
                    Accessible.role: Accessible.Button
                    function analyze() { panel.client.request("Analyze", [dataRow.key]) }
                    Accessible.onPressAction: analyze()
                    Keys.onReturnPressed: analyze()
                    TapHandler { onTapped: parent.analyze() }
                    expanded: panel.expanded
                    online: panel.online
                    motion: panel.motion && list.visible
                }
            }
        }
        Loader {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumHeight: 40
            visible: active
            active: panel.editing
            sourceComponent: Preferences { panelObject: panel }
        }
        RowLayout {
            id: controls
            Layout.topMargin: 14
            Layout.leftMargin: 2
            Layout.rightMargin: 2
            spacing: 10
            C.AbstractButton {
                id: addButton
                objectName: "add"
                Layout.fillWidth: true
                implicitHeight: 43
                hoverEnabled: true
                text: panel.editing ? "Almacenamientos" : "Añadir almacenamiento"
                Accessible.name: text
                C.ToolTip.visible: hovered
                C.ToolTip.delay: 600
                C.ToolTip.text: panel.editing ? "Gestionar cuentas y conexiones" : "Añadir Hetzner Storage Box o Google Drive"
                scale: down ? .98 : 1
                Behavior on scale { NumberAnimation { duration: panel.motion ? 110 : 0 } }
                contentItem: RowLayout {
                    spacing: 8
                    Item { Layout.fillWidth: true }
                    Image {
                        source: panel.editing ? "../images/cloud.svg" : "../images/plus.svg"
                        Layout.preferredWidth: 16; Layout.preferredHeight: 16
                        sourceSize: Qt.size(48,48)
                        mipmap: true
                    }
                    Text { text: addButton.text; color: "#FFD15A"; font.pixelSize: panel.narrow ? 13 : 16; font.letterSpacing: -.3; font.weight: Font.Bold }
                    Item { Layout.fillWidth: true }
                }
                background: Rectangle {
                    radius: 11
                    gradient: Gradient {
                        GradientStop { position: 0; color: "#D6B669" }
                        GradientStop { position: .7; color: "#8A6B33" }
                        GradientStop { position: 1; color: "#A78749" }
                    }
                    Rectangle {
                        anchors.fill: parent; anchors.margins: 1; radius: 10
                        gradient: Gradient {
                            GradientStop { position: 0; color: addButton.hovered || addButton.visualFocus ? "#383526" : "#1C2227" }
                            GradientStop { position: .6; color: "#0B131C" }
                            GradientStop { position: 1; color: "#141C22" }
                        }
                        Behavior on color { ColorAnimation { duration: panel.motion ? 180 : 0 } }
                    }
                }
                onClicked: panel.client.request("Manage", [panel.editing ? "list" : "add"])
            }
            IconAction {
                objectName: "manage"
                visible: !panel.about
                outlined: true
                implicitHeight: 43; implicitWidth: 48
                glyph: 23
                symbol: panel.editing ? "info" : "manage"
                hint: panel.editing ? "Acerca de" : "Gestionar almacenamientos"
                motion: panel.motion
                onClicked: {
                    if (panel.editing) panel.about = !panel.about
                    else panel.client.request("Manage", ["list"])
                }
            }
        }
        RowLayout {
            id: brand
            Layout.topMargin: 8
            Layout.bottomMargin: 6
            Layout.leftMargin: 6
            Layout.rightMargin: 6
            spacing: 15
            MetalLine { Layout.fillWidth: true }
            Row {
                spacing: 4
                Text { text: "Creado por"; color: "#BCC5CF"; font.pixelSize: 13 }
                C.AbstractButton {
                    id: company
                    objectName: "company"
                    Accessible.name: "Abrir la web de Huelva Informática"
                    hoverEnabled: true
                    C.ToolTip.visible: hovered
                    C.ToolTip.text: "Abrir huelvainformatica.com"
                    contentItem: Text { text: "Huelva Informática"; color: "#EDBF4E"; font.pixelSize: 13; font.letterSpacing: -.35; font.weight: Font.Bold; font.underline: company.hovered }
                    onClicked: Qt.openUrlExternally("https://huelvainformatica.com/")
                }
            }
            MetalLine { Layout.fillWidth: true }
        }
    }
}
