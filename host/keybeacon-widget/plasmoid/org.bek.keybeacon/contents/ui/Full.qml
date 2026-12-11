import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

ColumnLayout {
    id: root

    property var backend

    implicitWidth: Kirigami.Units.gridUnit * 17
    spacing: Kirigami.Units.smallSpacing

    component ModChip: Rectangle {
        property string glyph
        property bool active

        implicitWidth: 24
        implicitHeight: 20
        radius: 4
        color: active ? Kirigami.Theme.highlightColor : "transparent"
        border.width: 1
        border.color: active ? Kirigami.Theme.highlightColor : Kirigami.Theme.disabledTextColor

        Text {
            anchors.centerIn: parent
            text: parent.glyph
            color: parent.active ? Kirigami.Theme.highlightedTextColor : Kirigami.Theme.disabledTextColor
        }
    }

    component BatteryRow: RowLayout {
        property string label
        property int value
        property bool charging

        Layout.fillWidth: true
        spacing: Kirigami.Units.smallSpacing

        Text {
            text: parent.label
            color: Kirigami.Theme.disabledTextColor
            Layout.preferredWidth: 34
        }
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 6
            radius: 3
            color: Kirigami.Theme.alternateBackgroundColor

            Rectangle {
                width: parent.width * Math.max(0, Math.min(100, parent.parent.value)) / 100
                height: parent.height
                radius: 3
                color: parent.parent.value < 0 ? "transparent" : Kirigami.Theme.highlightColor
            }
        }
        Text {
            text: parent.value < 0 ? "—" : parent.value + "%"
            Layout.preferredWidth: 42
            horizontalAlignment: Text.AlignRight
            color: Kirigami.Theme.textColor
        }
        Kirigami.Icon {
            visible: parent.charging
            source: "battery-charging"
            implicitWidth: 14
            implicitHeight: 14
        }
    }

    component InfoRow: RowLayout {
        property string label
        property string value

        Layout.fillWidth: true

        Text {
            text: parent.label
            color: Kirigami.Theme.disabledTextColor
        }
        Item { Layout.fillWidth: true }
        Text {
            text: parent.value
            color: Kirigami.Theme.textColor
        }
    }

    // Header
    RowLayout {
        Layout.fillWidth: true
        Layout.topMargin: Kirigami.Units.smallSpacing

        Rectangle {
            implicitWidth: 8
            implicitHeight: 8
            radius: 4
            color: root.backend && root.backend.online
                ? Kirigami.Theme.positiveTextColor
                : Kirigami.Theme.disabledTextColor
        }
        Text {
            Layout.fillWidth: true
            text: root.backend ? root.backend.deviceName : "Keyboard"
            font.bold: true
            elide: Text.ElideRight
            color: Kirigami.Theme.textColor
        }
        Text {
            text: {
                if (!root.backend || !root.backend.online)
                    return i18n("offline");
                if (root.backend.output === "usb")
                    return "USB";
                if (root.backend.output === "ble")
                    return "Bluetooth";
                return i18n("unknown");
            }
            font.pointSize: Kirigami.Theme.smallFont.pointSize
            color: Kirigami.Theme.disabledTextColor
        }
    }

    // Offline message
    Text {
        visible: !root.backend || !root.backend.online
        Layout.fillWidth: true
        Layout.topMargin: Kirigami.Units.smallSpacing
        wrapMode: Text.WordWrap
        horizontalAlignment: Text.AlignHCenter
        text: i18n("Keyboard offline — daemon stopped or keyboard disconnected")
        color: Kirigami.Theme.disabledTextColor
    }

    // Live state
    ColumnLayout {
        Layout.fillWidth: true
        spacing: Kirigami.Units.smallSpacing
        visible: root.backend ? root.backend.online : false

        RowLayout {
            Layout.topMargin: Kirigami.Units.smallSpacing

            Text {
                text: root.backend ? root.backend.layerName : "—"
                font.bold: true
                font.pointSize: Kirigami.Theme.defaultFont.pointSize * 1.8
                color: Kirigami.Theme.textColor
            }
            Text {
                Layout.alignment: Qt.AlignBottom
                text: root.backend && root.backend.layerIndex >= 0 ? "#" + root.backend.layerIndex : ""
                font.pointSize: Kirigami.Theme.smallFont.pointSize
                color: Kirigami.Theme.disabledTextColor
            }
            Item { Layout.fillWidth: true }
        }

        RowLayout {
            spacing: Kirigami.Units.smallSpacing

            ModChip { glyph: "⇧"; active: root.backend ? root.backend.shift : false }
            ModChip { glyph: "⌃"; active: root.backend ? root.backend.ctrl : false }
            ModChip { glyph: "⌥"; active: root.backend ? root.backend.alt : false }
            ModChip { glyph: "⌘"; active: root.backend ? root.backend.gui : false }
            Item { Layout.fillWidth: true }
        }

        BatteryRow {
            label: i18n("Left")
            value: root.backend ? root.backend.batteryLeft : -1
            charging: root.backend ? root.backend.chargingLeft : false
        }
        BatteryRow {
            label: i18n("Right")
            value: root.backend ? root.backend.batteryRight : -1
            charging: root.backend ? root.backend.chargingRight : false
        }

        InfoRow {
            label: i18n("Link")
            value: {
                if (!root.backend)
                    return i18n("unknown");
                if (root.backend.linkContext === "here")
                    return i18n("in use here");
                if (root.backend.linkContext === "elsewhere")
                    return i18n("active elsewhere (slot %1)", root.backend.profile);
                return i18n("link unknown");
            }
        }
        InfoRow {
            label: i18n("Profile")
            value: {
                if (!root.backend || root.backend.profileMax <= 0)
                    return "—";
                return root.backend.profile + "/" + root.backend.profileMax
                    + (root.backend.profileOpen ? " (" + i18n("open") + ")" : "");
            }
        }
        InfoRow {
            label: i18n("Split")
            value: {
                if (!root.backend)
                    return "—";
                return (root.backend.splitLeft ? "L ✓" : "L ✕") + "   " + (root.backend.splitRight ? "R ✓" : "R ✕");
            }
        }
    }
}
