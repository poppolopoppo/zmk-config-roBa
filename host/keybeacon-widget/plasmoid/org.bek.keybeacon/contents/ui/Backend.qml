import QtQuick
import org.kde.plasma.workspace.dbus as DBus

QtObject {
    id: backend

    // A plain object copy, reassigned on every PropertiesChanged. Binding
    // directly to remote.properties is not reliably reactive in QML.
    property var values: ({})
    property var remote: DBus.Properties {
        busType: DBus.BusType.Session
        service: "org.bek.KeyBeacon"
        path: "/org/bek/KeyBeacon"
        iface: "org.bek.KeyBeacon"
        onPropertiesChanged: backend.refresh()
        onPropertyMapChanged: backend.refresh()
    }

    function refresh() {
        backend.values = Object.assign({}, backend.remote.properties);
    }

    Component.onCompleted: refresh()

    readonly property var p: values
    readonly property bool online: p["Connected"] === true
    readonly property int layerIndex: p["LayerIndex"] !== undefined ? p["LayerIndex"] : -1
    readonly property string rawLayerName: p["LayerName"] !== undefined ? p["LayerName"] : ""
    readonly property string layerName: {
        if (!online)
            return "—";
        if (rawLayerName !== "")
            return rawLayerName;
        return layerIndex >= 0 ? "L" + layerIndex : "—";
    }

    property bool ignoreAutoMouse: true
    property string lastMeaningfulLayer: "—"
    onLayerNameChanged: if (online && layerIndex !== 4) lastMeaningfulLayer = layerName
    readonly property string compactLayerName: (online && ignoreAutoMouse && layerIndex === 4) ? lastMeaningfulLayer : layerName

    readonly property bool shift: p["Shift"] === true
    readonly property bool ctrl: p["Ctrl"] === true
    readonly property bool alt: p["Alt"] === true
    readonly property bool gui: p["Gui"] === true
    readonly property int batteryLeft: p["BatteryLeft"] !== undefined ? p["BatteryLeft"] : -1
    readonly property int batteryRight: p["BatteryRight"] !== undefined ? p["BatteryRight"] : -1
    readonly property string linkContext: p["LinkContext"] !== undefined ? p["LinkContext"] : "unknown"
    readonly property int profile: p["Profile"] !== undefined ? p["Profile"] : 0
    readonly property int profileMax: p["ProfileMax"] !== undefined ? p["ProfileMax"] : 0
    readonly property bool profileOpen: p["ProfileOpen"] === true
    readonly property string output: p["Output"] !== undefined ? p["Output"] : "unknown"
    readonly property bool splitLeft: p["SplitLeftOnline"] === true
    readonly property bool splitRight: p["SplitRightOnline"] === true
    readonly property bool chargingLeft: p["ChargingLeft"] === true
    readonly property bool chargingRight: p["ChargingRight"] === true
    readonly property string deviceName: p["DeviceName"] !== undefined && p["DeviceName"] !== "" ? p["DeviceName"] : "Keyboard"

    // Safety net if a PropertiesChanged burst is missed: the daemon also
    // emits StateChanged, which forces a full property refresh.
    property var watcher: DBus.SignalWatcher {
        busType: DBus.BusType.Session
        service: "org.bek.KeyBeacon"
        path: "/org/bek/KeyBeacon"
        iface: "org.bek.KeyBeacon"
        function dbusStateChanged() {
            backend.remote.updateAll();
            backend.refresh();
        }
    }
}
