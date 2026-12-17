import QtQuick
import QtQuick.Layouts
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.plasmoid
import org.kde.plasma.components 3.0 as PlasmaComponents3
import "../../../../org/bek/desktop" as Desktop
import org.kde.kirigami as Kirigami

PlasmoidItem {
    id: root

    Plasmoid.backgroundHints: PlasmaCore.Types.DefaultBackground
    Plasmoid.title: "Easy Effects Profile"
    preferredRepresentation: Plasmoid.formFactor === PlasmaCore.Types.Planar ? fullRepresentation : compactRepresentation

    readonly property string currentOutput: Desktop.EasyEffects.outputPreset
    readonly property string currentInput: Desktop.EasyEffects.inputPreset

    property var outputKeys: [
        "music", "game", "movie", "night", "comm", "reference",
        "music-spk-wall", "game-hp", "positional", "competitive",
        "surround", "cinema", "immersive", "comm-hp"
    ]
    property var outputNames: [
        "Music (auto)", "Gaming (auto)", "Movies (auto)", "Night (auto)",
        "Communication (auto)", "Reference / transparent",
        "Music - speakers near wall", "Gaming - Nahimic HRTF",
        "Gaming - positional (SBX 67)", "Gaming - competitive (dry)",
        "Movie - surround (DTS)", "Movie - cinema (FLORA)",
        "Movie - immersive (AQUILA)", "Communication - headphones"
    ]
    property var inputKeys: ["mic", "mic-jabra", "micnoise", "micbroadcast"]
    property var inputNames: ["Microphone (auto)", "Jabra mic (clean)", "Camera mic - noise only", "Camera mic - broadcast"]

    property var quickProfiles: [
        { key: "music", label: "Music", icon: "audio-x-generic" },
        { key: "game", label: "Gaming", icon: "applications-games" },
        { key: "movie", label: "Movies", icon: "video-x-generic" },
        { key: "night", label: "Night", icon: "weather-night" },
        { key: "comm", label: "Comm", icon: "audio-input-microphone" },
        { key: "reference", label: "Reference", icon: "audio-speakers" }
    ]

    function shortName(name) {
        return name && name !== "…" ? name.replace(/^Profile /, "") : "—";
    }

    compactRepresentation: MouseArea {
        implicitWidth: compactRow.implicitWidth + Kirigami.Units.smallSpacing * 2
        implicitHeight: compactRow.implicitHeight + Kirigami.Units.smallSpacing * 2
        onClicked: root.expanded = !root.expanded

        RowLayout {
            id: compactRow
            anchors.centerIn: parent
            spacing: Kirigami.Units.smallSpacing

            Kirigami.Icon {
                source: "audio-speakers"
                implicitWidth: Kirigami.Units.iconSizes.small
                implicitHeight: Kirigami.Units.iconSizes.small
            }

            PlasmaComponents3.Label {
                text: root.shortName(root.currentOutput)
                elide: Text.ElideRight
                Layout.maximumWidth: Kirigami.Units.gridUnit * 10
            }
        }
    }

    fullRepresentation: ColumnLayout {
        id: full
        Layout.preferredWidth: Kirigami.Units.gridUnit * 20
        spacing: Kirigami.Units.smallSpacing

        RowLayout {
            Layout.fillWidth: true

            Kirigami.Icon {
                source: "audio-speakers"
                implicitWidth: Kirigami.Units.iconSizes.medium
                implicitHeight: Kirigami.Units.iconSizes.medium
            }

            PlasmaComponents3.Label {
                text: "Easy Effects"
                font.bold: true
                Layout.fillWidth: true
            }

            PlasmaComponents3.ToolButton {
                icon.name: "view-refresh"
                onClicked: Desktop.EasyEffects.refresh()
            }
        }

        PlasmaComponents3.Label {
            Layout.fillWidth: true
            text: "Output: " + root.shortName(root.currentOutput)
            elide: Text.ElideRight
        }

        PlasmaComponents3.Label {
            Layout.fillWidth: true
            text: "Input: " + root.shortName(root.currentInput)
            elide: Text.ElideRight
        }

        GridLayout {
            Layout.fillWidth: true
            columns: 2
            columnSpacing: Kirigami.Units.smallSpacing
            rowSpacing: Kirigami.Units.smallSpacing

            Repeater {
                model: root.quickProfiles

                PlasmaComponents3.Button {
                    Layout.fillWidth: true
                    text: modelData.label
                    icon.name: modelData.icon
                    onClicked: {
                        Desktop.EasyEffects.selectPreset(modelData.key);
                        if (Plasmoid.formFactor !== PlasmaCore.Types.Planar) {
                            root.expanded = false;
                        }
                    }
                }
            }
        }

        PlasmaComponents3.Button {
            id: outputButton
            Layout.fillWidth: true
            text: "All output profiles…"
            icon.name: "audio-speakers"
            onClicked: outputMenu.open()
        }

        PlasmaComponents3.Menu {
            id: outputMenu
            parent: outputButton
            y: outputButton.height
            width: outputButton.width

            Repeater {
                model: root.outputNames

                PlasmaComponents3.MenuItem {
                    text: modelData
                    onClicked: Desktop.EasyEffects.selectPreset(root.outputKeys[index])
                }
            }
        }

        PlasmaComponents3.Button {
            id: inputButton
            Layout.fillWidth: true
            text: "Microphone…"
            icon.name: "audio-input-microphone"
            onClicked: inputMenu.open()
        }

        PlasmaComponents3.Menu {
            id: inputMenu
            parent: inputButton
            y: inputButton.height
            width: inputButton.width

            Repeater {
                model: root.inputNames

                PlasmaComponents3.MenuItem {
                    text: modelData
                    onClicked: Desktop.EasyEffects.selectPreset(root.inputKeys[index])
                }
            }
        }

        PlasmaComponents3.Button {
            Layout.fillWidth: true
            text: "Open Easy Effects"
            icon.name: "configure"
            onClicked: Desktop.EasyEffects.openApp()
        }
    }
}
