import QtQuick
import QtQuick.Controls as QQC2
import org.kde.kcmutils as KCM
import org.kde.kirigami as Kirigami

KCM.SimpleKCM {
    property alias cfg_showModifiersInCompact: modifiers.checked
    property alias cfg_ignoreAutoMouseLayer: autoMouse.checked
    property alias cfg_showBatteryInCompact: battery.checked

    Kirigami.FormLayout {
        QQC2.CheckBox {
            id: modifiers
            text: i18n("Show modifiers in the panel")
        }
        QQC2.CheckBox {
            id: autoMouse
            text: i18n("Ignore the auto-mouse layer (4)")
        }
        QQC2.CheckBox {
            id: battery
            text: i18n("Show battery in the panel")
        }
    }
}
