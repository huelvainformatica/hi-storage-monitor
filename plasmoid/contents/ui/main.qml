import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore

PlasmoidItem {
    id: root
    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground
    preferredRepresentation: fullRepresentation
    fullRepresentation: Dashboard {
        Layout.minimumWidth: 320
        Layout.minimumHeight: 280
        Layout.preferredWidth: 412
        Layout.preferredHeight: implicitHeight
        preferences: Plasmoid.configuration
    }
}
