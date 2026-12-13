pragma Singleton

import QtQuick
import Quickshell
import Quickshell.Io
import qs.utils

Singleton {
    id: root

    property bool enabled: true
    property bool confirmDangerous: true
    property bool statusChips: true
    // "rim" | "minimal" | "halo"
    property string dialStyle: "rim"
    // "void" | "sessionGif"
    property string emblemMode: "void"
    property bool _ignoreNextChange: false

    function save(): void {
        const payload = {
            enabled: root.enabled,
            confirmDangerous: root.confirmDangerous,
            statusChips: root.statusChips,
            dialStyle: root.dialStyle,
            emblemMode: root.emblemMode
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
            if (typeof cfg.confirmDangerous === "boolean")
                confirmDangerous = cfg.confirmDangerous;
            if (typeof cfg.statusChips === "boolean")
                statusChips = cfg.statusChips;
            if (cfg.dialStyle === "rim" || cfg.dialStyle === "minimal" || cfg.dialStyle === "halo")
                dialStyle = cfg.dialStyle;
            if (cfg.emblemMode === "void" || cfg.emblemMode === "sessionGif")
                emblemMode = cfg.emblemMode;
        } catch (e) {
            console.warn("PowerHubConfig: failed to parse powerhub.json:", e);
        }
    }

    readonly property FileView configFile: FileView {
        path: `${Paths.config}/powerhub.json`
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
