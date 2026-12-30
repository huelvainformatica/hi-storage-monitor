pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import QtQuick.Controls as C

Item {
    id: card
    objectName: "card-" + r.key
    required property var dataRow
    required property bool expanded
    required property bool motion
    required property bool online
    readonly property var r: dataRow
    readonly property bool cloud: !!r.remote
    readonly property bool locked: r.status === "locked"
    readonly property bool fresh: online && !r.stale && r.status === "ok"
    readonly property bool narrow: width < 345
    readonly property color ink: !fresh || r.percent == null ? "#8998A7" :
        r.percent >= 95 ? "#FF5252" : r.percent >= 85 ? "#FF943D" :
        r.percent >= 70 ? "#FFD044" : "#59D9A5"
    readonly property string statusText: !online ? "Motor desconectado" : cloud ? r.label :
        ({ok:"Montada",locked:"Bloqueada",unmounted:"Sin montar",virtual:"Virtual",
            reposo:"En reposo",error:"Sin lectura"})[r.status] || "Sin información"
    readonly property string stamp: r.last ? Qt.formatTime(new Date(r.last), cloud ? "HH:mm" : "HH:mm:ss") : "Sin lectura"
    implicitHeight: Math.max(cloud ? 69 : locked ? 58 : 64, content.implicitHeight + (expanded ? 19 : cloud ? 10 : 14))
    function size(n) {
        if (n == null || n === undefined) return "—"
        const i = Math.min(5, Math.floor(Math.log10(Math.max(1,n)) / 3))
        return Number(n / Math.pow(1000,i)).toLocaleString(Qt.locale("es_ES"), "f", 1)
            + " " + ["B","kB","MB","GB","TB","PB"][i]
    }
    function capacity() {
        if (locked || (!cloud && r.used == null))
            return statusText + (r.physical ? "  ·  " + size(r.physical) + (r.status === "virtual" ? " lógicos" : " físicos") : "")
        if (r.used == null) return "Cuota no disponible"
        if (r.total == null) return size(r.used) + " usados · Sin límite definido"
        return size(r.available) + " libres de " + size(r.total)
    }
    function details() {
        let lines = []
        if (!cloud) {
            lines.push([r.model,r.medium,r.encrypted ? "LUKS" : "",r.filesystem === "crypto_LUKS" ? "" : r.filesystem].filter(Boolean).join("  ·  "))
            if (r.physical && r.used != null) lines.push("Disco " + size(r.physical) + "  ·  Usado " + size(r.used))
            if (r.used != null) lines.push(statusText + "  ·  " + stamp)
        }
        if (cloud && r.used != null) lines.push((r.medium === "Google Drive" ? "Uso global " : "Ocupado ") + size(r.used))
        if (r.medium === "Google Drive") {
            lines.push("Drive " + size(r.drive) + "  ·  Papelera " + size(r.trash))
            lines.push("La cuota de Google puede ser compartida.")
        }
        return lines.filter(Boolean).join("\n")
    }
    Accessible.role: Accessible.Button
    Accessible.name: [r.name, capacity(), statusText, r.percent == null ? "" : r.percent+" %"].join(". ")
    HoverHandler { id: hover }
    C.ToolTip.visible: hover.hovered && (title.truncated || card.r.stale || card.cloud)
    C.ToolTip.delay: 550
    C.ToolTip.text: card.r.name.replace(/</g, "&lt;") + " · " + card.statusText
    Rectangle {
        anchors.fill: parent
        anchors.topMargin: 3
        anchors.bottomMargin: -2
        color: "#59000000"
        radius: 11
    }
    Rectangle {
        anchors.fill: parent
        radius: 11
        gradient: Gradient {
            GradientStop { position: 0; color: "#536575" }
            GradientStop { position: .12; color: "#2C3A46" }
            GradientStop { position: 1; color: "#23303B" }
        }
        Rectangle {
            anchors.fill: parent
            anchors.margins: 1
            radius: 10
            gradient: Gradient {
                GradientStop { position: 0; color: "#23313D" }
                GradientStop { position: .45; color: "#151E26" }
                GradientStop { position: 1; color: "#101820" }
            }
        }
        Rectangle {
            anchors.fill: parent
            radius: 11
            color: "#0DFFD34D"
            border.color: "#BADFAF40"
            opacity: hover.hovered ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: card.motion ? 180 : 0 } }
        }
    }
    RowLayout {
        anchors.fill: parent
        anchors.leftMargin: card.narrow ? 8 : 12
        anchors.rightMargin: card.narrow ? 9 : 13
        spacing: card.narrow ? 7 : 13
        Item {
            Layout.preferredWidth: card.narrow ? (card.cloud ? 46 : 32) : (card.cloud ? 63 : 44)
            Layout.preferredHeight: 40
            Rectangle {
                visible: card.cloud
                anchors.left: parent.left
                anchors.leftMargin: card.narrow ? 0 : 2
                anchors.verticalCenter: parent.verticalCenter
                width: 9; height: 9; radius: 5
                color: card.fresh ? "#59D9A5" : card.r.status === "updating" ? "#FFD044" : "#8998A7"
                Rectangle { anchors.fill: parent; anchors.margins: -2; radius: 7; color: parent.color; opacity: .08 }
            }
            DriveIcon {
                anchors.centerIn: parent
                anchors.horizontalCenterOffset: card.cloud ? (card.narrow ? 7 : 10) : 2
                width: card.narrow ? 29 : (card.cloud && card.r.medium !== "Google Drive" ? 31 : 35)
                height: width
                kind: card.r.medium
                external: !!card.r.external
                locked: card.locked
            }
        }
        MetalLine { vertical: true; Layout.preferredHeight: card.cloud ? 49 : 42 }
        ColumnLayout {
            id: content
            Layout.fillWidth: true
            Layout.minimumWidth: 0
            spacing: card.cloud ? 0 : 3
            Text {
                id: title
                Layout.fillWidth: true
                Layout.minimumWidth: 0
                font.pixelSize: card.narrow ? 13 : 16
                font.letterSpacing: -.36
                fontSizeMode: Text.HorizontalFit
                minimumPixelSize: card.narrow ? 12 : 14
                font.weight: Font.Bold
                color: "#F5F7FA"
                textFormat: Text.PlainText
                elide: Text.ElideRight
                text: card.r.name
            }
            Text {
                Layout.fillWidth: true
                Layout.minimumWidth: 0
                text: card.capacity()
                font.letterSpacing: -.15
                font.pixelSize: card.narrow ? 13 : 14
                color: "#D0D6DC"
                wrapMode: Text.Wrap
            }
            Text {
                visible: card.cloud
                Layout.fillWidth: true
                Layout.minimumWidth: 0
                font.pixelSize: card.narrow ? 12 : 14
                color: "#C6CFD9"
                wrapMode: Text.Wrap
                text: (card.r.medium === "Hetzner Storage Box" ? "Hetzner" : card.r.medium) + "  ·  " + card.stamp
            }
            Text {
                Layout.fillWidth: true
                Layout.minimumWidth: 0
                visible: (!card.fresh && (card.cloud || card.r.used != null || !card.online))
                font.pixelSize: 13
                wrapMode: Text.Wrap
                color: "#F6CE76"
                text: card.statusText + (card.r.last ? " · Dato anterior" : "")
            }
            Text {
                Layout.fillWidth: true
                Layout.minimumWidth: 0
                visible: card.expanded && text.length > 0
                textFormat: Text.PlainText
                text: card.expanded ? card.details() : ""
                wrapMode: Text.Wrap
                font.pixelSize: 13
                lineHeight: 1.24
                color: "#C6CFD9"
            }
        }
        Item {
            Layout.preferredWidth: card.narrow ? 50 : 54
            Layout.preferredHeight: width
            Gauge { objectName: "gauge-" + card.r.key; anchors.fill: parent; percent: card.r.percent; tint: card.ink; visible: !card.locked; motion: card.motion }
            Image {
                visible: card.locked
                source: "../images/lock.svg"
                anchors.centerIn: parent
                width: 35; height: 35
                sourceSize: Qt.size(100,100)
                mipmap: true
            }
        }
    }
}
