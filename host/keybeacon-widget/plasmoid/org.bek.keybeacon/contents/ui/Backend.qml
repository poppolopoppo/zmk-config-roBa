import QtQuick
import "../../../../org/bek/desktop" as Desktop

QtObject {
    // Presentation preferences and layer history belong to each applet.
    property bool ignoreAutoMouse: true
    property string lastMeaningfulLayer: "—"
    readonly property bool online: Desktop.KeyBeacon.online
    readonly property int layerIndex: Desktop.KeyBeacon.layerIndex
    readonly property string layerName: !online ? "—" :
        (Desktop.KeyBeacon.rawLayerName || (layerIndex >= 0 ? "L" + layerIndex : "—"))
    onLayerNameChanged: if (online && Desktop.KeyBeacon.layerIndex !== 4) lastMeaningfulLayer = layerName
    readonly property string compactLayerName: (online && ignoreAutoMouse && layerIndex === 4) ? lastMeaningfulLayer : layerName
    readonly property bool shift: Desktop.KeyBeacon.shift
    readonly property bool ctrl: Desktop.KeyBeacon.ctrl
    readonly property bool alt: Desktop.KeyBeacon.alt
    readonly property bool gui: Desktop.KeyBeacon.gui
    readonly property int batteryLeft: Desktop.KeyBeacon.batteryLeft
    readonly property int batteryRight: Desktop.KeyBeacon.batteryRight
    readonly property string linkContext: Desktop.KeyBeacon.linkContext
    readonly property int profile: Desktop.KeyBeacon.profile
    readonly property int profileMax: Desktop.KeyBeacon.profileMax
    readonly property bool profileOpen: Desktop.KeyBeacon.profileOpen
    readonly property string output: Desktop.KeyBeacon.output
    readonly property bool splitLeft: Desktop.KeyBeacon.splitLeft
    readonly property bool splitRight: Desktop.KeyBeacon.splitRight
    readonly property bool chargingLeft: Desktop.KeyBeacon.chargingLeft
    readonly property bool chargingRight: Desktop.KeyBeacon.chargingRight
    readonly property string deviceName: Desktop.KeyBeacon.deviceName || "Keyboard"
}
