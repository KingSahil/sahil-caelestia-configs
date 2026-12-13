pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import Caelestia.Config
import Caelestia.I18n
import qs.components.controls
import qs.modules.nexus.common
import qs.services

PageBase {
    id: root

    title: qsTr("Notch")
    isSubPage: true

    readonly property list<string> expandModeValues: ["hover", "click", "none"]
    readonly property list<MenuItem> expandModeItems: [
        MenuItem { text: qsTr("Hover to expand") },
        MenuItem { text: qsTr("Click to expand") },
        MenuItem { text: qsTr("Disabled") }
    ]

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
            text: Tr.trCtx("Enabled", "toggle label")
            subtext: qsTr("Show a dynamic notch pill for media and clock")
            checked: NotchConfig.enabled
            onToggled: {
                NotchConfig.enabled = checked;
                NotchConfig.save();
            }
        }

        // Standing notch
        SectionHeader {
            text: qsTr("Standing notch")
        }

        ToggleRow {
            first: true
            text: qsTr("Show on empty workspace")
            subtext: qsTr("Keep the notch visible while no tiled windows are open")
            checked: NotchConfig.showOnEmptyWorkspace
            onToggled: {
                NotchConfig.showOnEmptyWorkspace = checked;
                NotchConfig.save();
            }
        }

        ToggleRow {
            text: qsTr("Show on workspaces with windows")
            subtext: qsTr("Keep the notch visible on workspaces that have windows too")
            checked: NotchConfig.showWithWindows
            onToggled: {
                NotchConfig.showWithWindows = checked;
                NotchConfig.save();
            }
        }

        ToggleRow {
            text: qsTr("Always compact")
            subtext: qsTr("Always use smaller dimensions even when no windows are open")
            checked: NotchConfig.alwaysCompact
            onToggled: {
                NotchConfig.alwaysCompact = checked;
                NotchConfig.save();
            }
        }

        ToggleRow {
            text: qsTr("Compact when windows are open")
            subtext: qsTr("Use smaller dimensions when windows are open to preserve screen space")
            checked: NotchConfig.compactWithWindows
            enabled: !NotchConfig.alwaysCompact
            onToggled: {
                NotchConfig.compactWithWindows = checked;
                NotchConfig.save();
            }
        }

        ToggleRow {
            text: qsTr("Show clock")
            subtext: qsTr("Show the time and date in the notch")
            checked: NotchConfig.showClock
            onToggled: {
                NotchConfig.showClock = checked;
                NotchConfig.save();
            }
        }

        ToggleRow {
            last: true
            text: qsTr("Show music")
            subtext: qsTr("Show the playing track and album art in the notch")
            checked: NotchConfig.showMusic
            onToggled: {
                NotchConfig.showMusic = checked;
                NotchConfig.save();
            }
        }

        // Quick controls
        SectionHeader {
            text: qsTr("Quick controls")
        }

        SelectRow {
            first: true
            label: qsTr("Expand controls")
            subtext: qsTr("How quick controls are revealed from the notch")
            menuItems: root.expandModeItems
            active: root.expandModeItems[root.expandModeValues.indexOf(NotchConfig.expandMode)] ?? root.expandModeItems[0]
            onSelected: item => {
                const index = root.expandModeItems.indexOf(item);
                if (index !== -1) {
                    NotchConfig.expandMode = root.expandModeValues[index];
                    NotchConfig.save();
                }
            }
        }

        ToggleRow {
            last: true
            text: qsTr("Show media controls")
            subtext: qsTr("Show previous, play/pause, and next track buttons when expanded")
            checked: NotchConfig.showMediaControls
            enabled: NotchConfig.expandMode !== "none"
            onToggled: {
                NotchConfig.showMediaControls = checked;
                NotchConfig.save();
            }
        }

        // Behaviour
        SectionHeader {
            text: Tr.tr("Behaviour")
        }

        StepperRow {
            first: true
            last: true
            label: qsTr("Show duration")
            subtext: qsTr("How long the transient pill stays up after track change (ms)")
            value: NotchConfig.showDuration
            from: 1000
            to: 10000
            stepSize: 500
            onMoved: v => {
                NotchConfig.showDuration = Math.round(v);
                NotchConfig.save();
            }
        }

        // Content
        SectionHeader {
            text: qsTr("Content")
        }

        ToggleRow {
            first: true
            text: qsTr("Show artist")
            subtext: qsTr("Include the artist name alongside the track title")
            checked: NotchConfig.showArtist
            onToggled: {
                NotchConfig.showArtist = checked;
                NotchConfig.save();
            }
        }

        ToggleRow {
            text: qsTr("Artist first")
            subtext: qsTr("\"Artist - Title\" instead of \"Title - Artist\"")
            checked: NotchConfig.artistFirst
            enabled: NotchConfig.showArtist
            onToggled: {
                NotchConfig.artistFirst = checked;
                NotchConfig.save();
            }
        }

        StepperRow {
            last: true
            label: qsTr("Max title width")
            subtext: qsTr("How wide the title can grow before eliding (px)")
            value: NotchConfig.maxTitleWidth
            from: 100
            to: 600
            stepSize: 20
            onMoved: v => {
                NotchConfig.maxTitleWidth = Math.round(v);
                NotchConfig.save();
            }
        }
    }
}
