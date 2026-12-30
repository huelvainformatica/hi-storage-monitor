import QtQuick
import "../plasmoid/contents/ui"

Item {
    Client {
        id: client
        property int step: 0
        property string old: ""
        onOnlineChanged: {
            if (step === 2 && !online) {
                step = 3
                console.warn("HI LOST")
            }
        }
        onSnapshotChanged: {
            if (!snapshot || !snapshot.rows.length || snapshot.busy) return
            if (step === 0) {
                step = 1
                old = snapshot.updated
                request("Refresh")
            } else if (step === 1 && old !== snapshot.updated) {
                step = 2
                console.warn("HI SIGNAL")
            } else if (step === 3) {
                console.warn("HI RECONNECTED")
                Qt.quit()
            }
        }
    }
    Timer { running: true; interval: 22000; onTriggered: Qt.exit(1) }
}
