pragma Singleton

import QtQuick
import Quickshell
import Quickshell.Io
import qs.utils

Singleton {
    id: root

    property bool enabled: true
    // Duration (ms) the transient pill stays up on track change
    property int showDuration: 4000
    property int maxTitleWidth: 260
    property bool showArtist: true
    property bool artistFirst: true
    // Standing notch visibility
    property bool showOnEmptyWorkspace: true
    property bool showWithWindows: true
    property bool alwaysCompact: false
    property bool compactWithWindows: true
    // Standing notch sections
    property bool showClock: false
    property bool showMusic: true
    // Quick controls drawer ("hover", "click", "none")
    property string expandMode: "hover"
    property bool showMediaControls: true
    property bool _ignoreNextChange: false

    function save(): void {
        const payload = {
            enabled: root.enabled,
            showDuration: root.showDuration,
            maxTitleWidth: root.maxTitleWidth,
            showArtist: root.showArtist,
            artistFirst: root.artistFirst,
            showOnEmptyWorkspace: root.showOnEmptyWorkspace,
            showWithWindows: root.showWithWindows,
            alwaysCompact: root.alwaysCompact,
            compactWithWindows: root.compactWithWindows,
            showClock: root.showClock,
            showMusic: root.showMusic,
            expandMode: root.expandMode,
            showMediaControls: root.showMediaControls
        };
        _ignoreNextChange = true;
        configFile.setText(JSON.stringify(payload, null, 4) + "\n");
    }

    function loadFromJson(raw: string): void {
        if (!raw || !raw.trim())
            return;
        try {
            const cfg = JSON.parse(raw);
            if (typeof cfg !== "object" || cfg === null)
                return;

            if (typeof cfg.enabled === "boolean")
                enabled = cfg.enabled;
            if (typeof cfg.showDuration === "number")
                showDuration = Math.max(500, Math.round(cfg.showDuration));
            if (typeof cfg.maxTitleWidth === "number")
                maxTitleWidth = Math.max(80, Math.round(cfg.maxTitleWidth));
            if (typeof cfg.showArtist === "boolean")
                showArtist = cfg.showArtist;
            if (typeof cfg.artistFirst === "boolean")
                artistFirst = cfg.artistFirst;
            if (typeof cfg.showOnEmptyWorkspace === "boolean")
                showOnEmptyWorkspace = cfg.showOnEmptyWorkspace;
            if (typeof cfg.showWithWindows === "boolean")
                showWithWindows = cfg.showWithWindows;
            if (typeof cfg.alwaysCompact === "boolean")
                alwaysCompact = cfg.alwaysCompact;
            if (typeof cfg.compactWithWindows === "boolean")
                compactWithWindows = cfg.compactWithWindows;
            if (typeof cfg.showClock === "boolean")
                showClock = cfg.showClock;
            if (typeof cfg.showMusic === "boolean")
                showMusic = cfg.showMusic;
            if (cfg.expandMode === "hover" || cfg.expandMode === "click" || cfg.expandMode === "none")
                expandMode = cfg.expandMode;
            if (typeof cfg.showMediaControls === "boolean")
                showMediaControls = cfg.showMediaControls;
        } catch (e) {
            console.warn("NotchConfig: failed to parse notch.json:", e);
        }
    }

    readonly property FileView configFile: FileView {
        path: `${Paths.config}/notch.json`
        preload: true
        watchChanges: true
        printErrors: false

        onLoaded: root.loadFromJson(text())
        onFileChanged: {
            if (root._ignoreNextChange) {
                root._ignoreNextChange = false;
                return;
            }
            reload();
        }
    }
}
