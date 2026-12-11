import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

RowLayout {
    id: root

    property var backend
    property bool showModifiers: false
    property bool showBattery: false

    spacing: Kirigami.Units.smallSpacing
    Accessible.name: "KeyBeacon: " + (root.backend ? root.backend.compactLayerName : "—")

    Rectangle {
        Layout.alignment: Qt.AlignVCenter
        implicitWidth: 6
        implicitHeight: 6
        radius: 3
        color: root.backend && root.backend.online
            ? Kirigami.Theme.positiveTextColor
            : Kirigami.Theme.disabledTextColor
    }

    Text {
        Layout.alignment: Qt.AlignVCenter
        Layout.maximumWidth: 70
        text: root.backend ? root.backend.compactLayerName : "—"
        color: Kirigami.Theme.textColor
        font.bold: true
        elide: Text.ElideRight
    }

    Row {
        Layout.alignment: Qt.AlignVCenter
        visible: root.showModifiers
        spacing: 1

        Text {
            text: "⇧"
            color: root.backend && root.backend.shift ? Kirigami.Theme.highlightColor : Kirigami.Theme.disabledTextColor
        }
        Text {
            text: "⌃"
            color: root.backend && root.backend.ctrl ? Kirigami.Theme.highlightColor : Kirigami.Theme.disabledTextColor
        }
        Text {
            text: "⌥"
            color: root.backend && root.backend.alt ? Kirigami.Theme.highlightColor : Kirigami.Theme.disabledTextColor
        }
        Text {
            text: "⌘"
            color: root.backend && root.backend.gui ? Kirigami.Theme.highlightColor : Kirigami.Theme.disabledTextColor
        }
    }

    Text {
        Layout.alignment: Qt.AlignVCenter
        visible: root.showBattery
        text: {
            if (!root.backend || root.backend.batteryLeft < 0)
                return "—";
            return "L" + root.backend.batteryLeft + " R" + (root.backend.batteryRight < 0 ? "?" : root.backend.batteryRight);
        }
        font.pointSize: Kirigami.Theme.smallFont.pointSize
        color: Kirigami.Theme.textColor
    }
}
