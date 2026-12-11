import QtQuick
import org.kde.plasma.plasmoid

PlasmoidItem {
    id: root

    // Property-bound, not a child item: PlasmoidItem does not reliably
    // instantiate non-visual children, which left `backend` undefined.
    property var backend: Backend {
        ignoreAutoMouse: Plasmoid.configuration.ignoreAutoMouseLayer
    }

    Plasmoid.title: "KeyBeacon"
    toolTipMainText: backend ? backend.deviceName : "KeyBeacon"
    toolTipSubText: {
        if (!backend || !backend.online)
            return i18n("Keyboard offline");
        let parts = [backend.layerName, backend.output];
        if (backend.linkContext === "here")
            parts.push(i18n("in use here"));
        else if (backend.linkContext === "elsewhere")
            parts.push(i18n("active elsewhere"));
        return parts.join(" · ");
    }

    compactRepresentation: Compact {
        backend: root.backend
        showModifiers: Plasmoid.configuration.showModifiersInCompact
        showBattery: Plasmoid.configuration.showBatteryInCompact
    }

    fullRepresentation: Full {
        backend: root.backend
    }
}
