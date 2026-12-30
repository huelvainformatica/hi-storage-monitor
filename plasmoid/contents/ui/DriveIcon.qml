import QtQuick

Image {
    id: icon
    required property string kind
    property bool external: false
    property bool locked: false
    readonly property string file: kind === "Google Drive" ? "drive.png" :
        kind === "Hetzner Storage Box" ? "hetzner.png" :
        kind === "USB" ? "usb.svg" : external ? "external.svg" :
        locked ? "encrypted.svg" : kind === "NVMe" ? "nvme.svg" :
        kind === "SSD" ? "ssd.svg" : "hdd.svg"
    source: "../images/" + file
    sourceSize: Qt.size(96, 96)
    fillMode: Image.PreserveAspectFit
    smooth: true
    mipmap: true
}
