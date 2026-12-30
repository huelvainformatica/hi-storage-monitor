import QtQuick
import org.kde.plasma.workspace.dbus as Bus

Item {
    id: client
    readonly property string serviceName: "es.huelvainformatica.StorageMonitor"
    readonly property string objectPath: "/es/huelvainformatica/StorageMonitor"
    property var snapshot: ({rows: [], updated: "", busy: false, error: ""})
    property bool online: false
    property string problem: ""
    function receive(payload) {
        if (!payload) return
        try {
            const decoded = JSON.parse(payload)
            if (!Array.isArray(decoded.rows)) throw Error()
            client.snapshot = decoded
            online = true
            problem = ""
            deadline.stop()
        } catch (e) {
            problem = "Datos inválidos"
        }
    }
    function request(method, args) {
        deadline.restart()
        Bus.SessionBus.asyncCall({service: serviceName, path: objectPath,
            iface: serviceName, member: method, arguments: args || []},
            reply => {
                if (method === "GetSnapshot") receive(reply.value)
                else deadline.stop()
            }, err => {
                deadline.stop()
                if (method === "Configure") problem = "No se pudo guardar"
                else online = false
            })
    }
    function sync() { request("GetSnapshot") }
    Bus.Properties {
        id: props
        busType: Bus.BusType.Session
        service: client.serviceName
        path: client.objectPath
        iface: client.serviceName
        onPropertiesChanged: (iface, changed, invalidated) => client.receive(changed.Snapshot)
        onRefreshed: client.receive(properties.Snapshot)
    }
    Bus.DBusServiceWatcher {
        busType: Bus.BusType.Session
        watchedService: client.serviceName
        onRegisteredChanged: {
            if (registered) client.sync()
            else client.online = false
        }
    }
    Timer { id: deadline; interval: 8000; onTriggered: client.online = false }
    Timer {
        interval: client.online ? 90000 : 15000
        running: true
        repeat: true
        onTriggered: client.sync()
    }
    Component.onCompleted: sync()
}
