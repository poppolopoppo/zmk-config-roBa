import QtQuick
import org.kde.plasma.plasmoid

PlasmoidItem {
    id: root

    Plasmoid.title: "KeyBeacon"
    toolTipMainText: backend.deviceName
    toolTipSubText: {
        if (!backend.online)
            return i18n("Keyboard offline");
        let parts = [backend.layerName, backend.output];
        if (backend.linkContext === "here")
            parts.push(i18n("in use here"));
        else if (backend.linkContext === "elsewhere")
            parts.push(i18n("active elsewhere"));
        return parts.join(" · ");
    }

    compactRepresentation: Compact {
        backend: backend
        showModifiers: Plasmoid.configuration.showModifiersInCompact
        showBattery: Plasmoid.configuration.showBatteryInCompact
    }

    fullRepresentation: Full {
        backend: backend
    }

    Backend {
        id: backend
        ignoreAutoMouse: Plasmoid.configuration.ignoreAutoMouseLayer
    }
}
