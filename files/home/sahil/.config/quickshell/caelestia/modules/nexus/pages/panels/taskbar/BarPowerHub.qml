pragma ComponentBehavior: Bound

import QtQuick.Layouts
import Caelestia.Config
import Caelestia.I18n
import qs.components.controls
import qs.modules.nexus.common
import qs.services

PageBase {
    id: root

    readonly property bool hubEnabled: PowerHubConfig.enabled

    readonly property list<MenuItem> dialStyleItems: [
        MenuItem {
            property string value: "rim"
            text: qsTr("Rim wavy arc")
        },
        MenuItem {
            property string value: "minimal"
            text: qsTr("Clean")
        },
        MenuItem {
            property string value: "halo"
            text: qsTr("Emblem halo")
        }
    ]

    readonly property list<MenuItem> emblemModeItems: [
        MenuItem {
            property string value: "void"
            text: qsTr("Animated Void logo")
        },
        MenuItem {
            property string value: "sessionGif"
            text: qsTr("Session GIF / image")
        }
    ]

    title: qsTr("Power hub")
    isSubPage: true

    ColumnLayout {
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.top: parent.top
        width: root.cappedWidth
        spacing: Tokens.spacing.extraSmall / 2

        // General
        SectionHeader {
            first: true
            text: Tr.tr("General")
        }

        ToggleRow {
            first: true
            last: true
            text: qsTr("Enable Power hub")
            subtext: qsTr("Pin the power button to the bar corner and use the fullscreen radial hub instead of the side drawer")
            checked: root.hubEnabled
            onToggled: {
                PowerHubConfig.enabled = checked;
                PowerHubConfig.save();
            }
        }

        // Behaviour
        SectionHeader {
            text: Tr.tr("Behaviour")
        }

        ToggleRow {
            first: true
            enabled: root.hubEnabled
            text: qsTr("Confirm destructive actions")
            subtext: qsTr("Require a second click or Enter press for Poweroff and Reboot")
            checked: PowerHubConfig.confirmDangerous
            onToggled: {
                PowerHubConfig.confirmDangerous = checked;
                PowerHubConfig.save();
            }
        }

        ToggleRow {
            enabled: root.hubEnabled
            text: qsTr("Active status warnings")
            subtext: qsTr("Show warning pills when screen recording or Keep Awake is active")
            checked: PowerHubConfig.statusChips
            onToggled: {
                PowerHubConfig.statusChips = checked;
                PowerHubConfig.save();
            }
        }

        SelectRow {
            enabled: root.hubEnabled
            Layout.fillWidth: true
            label: qsTr("Dial track style")
            subtext: qsTr("Visual track inside the radial dial pocket")
            active: {
                const cur = PowerHubConfig.dialStyle || "rim";
                for (let i = 0; i < root.dialStyleItems.length; i++) {
                    if (root.dialStyleItems[i].value === cur)
                        return root.dialStyleItems[i];
                }
                return root.dialStyleItems[0];
            }
            menuItems: root.dialStyleItems
            onSelected: item => {
                PowerHubConfig.dialStyle = item.value;
                PowerHubConfig.save();
            }
        }

        SelectRow {
            last: true
            enabled: root.hubEnabled
            Layout.fillWidth: true
            label: qsTr("Center emblem")
            subtext: qsTr("Graphic shown in the dial center")
            active: {
                const cur = PowerHubConfig.emblemMode || "void";
                for (let i = 0; i < root.emblemModeItems.length; i++) {
                    if (root.emblemModeItems[i].value === cur)
                        return root.emblemModeItems[i];
                }
                return root.emblemModeItems[0];
            }
            menuItems: root.emblemModeItems
            onSelected: item => {
                PowerHubConfig.emblemMode = item.value;
                PowerHubConfig.save();
            }
        }
    }
}
