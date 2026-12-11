import QtQuick
import org.kde.plasma.workspace.dbus as DBus

QtObject {
    id: backend

    // Snapshot of the remote properties, refreshed on every PropertiesChanged.
    // The QML D-Bus map wraps 'u'/'s' values in type objects, so reads go
    // through the unwrap helpers below.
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

    function unwrap(value) {
        if (value !== null && typeof value === "object" && value.value !== undefined)
            return value.value;
        return value;
    }
    function flag(key) {
        return backend.unwrap(backend.values[key]) === true;
    }
    function num(key, fallback) {
        const value = backend.unwrap(backend.values[key]);
        return typeof value === "number" ? value : fallback;
    }
    function str(key, fallback) {
        const value = backend.unwrap(backend.values[key]);
        return typeof value === "string" ? value : fallback;
    }

    Component.onCompleted: {
        backend.remote.updateAll();
        backend.initialRefresh.start();
    }

    // updateAll() is asynchronous and does not emit PropertiesChanged when the
    // state is unchanged, so take one snapshot after it has completed.
    property var initialRefresh: Timer {
        interval: 800
        repeat: false
        onTriggered: backend.refresh()
    }

    // While offline (daemon stopped or started after the applet), retry.
    property var retry: Timer {
        interval: 2500
        running: !backend.online
        repeat: true
        onTriggered: {
            backend.remote.updateAll();
            backend.refresh();
        }
    }

    readonly property bool online: backend.flag("Connected")
    readonly property int layerIndex: backend.num("LayerIndex", -1)
    readonly property string rawLayerName: backend.str("LayerName", "")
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

    readonly property bool shift: backend.flag("Shift")
    readonly property bool ctrl: backend.flag("Ctrl")
    readonly property bool alt: backend.flag("Alt")
    readonly property bool gui: backend.flag("Gui")
    readonly property int batteryLeft: backend.num("BatteryLeft", -1)
    readonly property int batteryRight: backend.num("BatteryRight", -1)
    readonly property string linkContext: backend.str("LinkContext", "unknown")
    readonly property int profile: backend.num("Profile", 0)
    readonly property int profileMax: backend.num("ProfileMax", 0)
    readonly property bool profileOpen: backend.flag("ProfileOpen")
    readonly property string output: backend.str("Output", "unknown")
    readonly property bool splitLeft: backend.flag("SplitLeftOnline")
    readonly property bool splitRight: backend.flag("SplitRightOnline")
    readonly property bool chargingLeft: backend.flag("ChargingLeft")
    readonly property bool chargingRight: backend.flag("ChargingRight")
    readonly property string deviceName: backend.str("DeviceName", "") !== "" ? backend.str("DeviceName", "") : "Keyboard"

    // Safety net: the daemon also emits StateChanged after each update.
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
