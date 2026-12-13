pragma ComponentBehavior: Bound

import QtQuick

Item {
    id: root

    property var values: []
    property color primaryColor: "white"
    property color secondaryColor: "white"
    property real rounding: 100
    property real spacing: 2
    property int animationDuration: 250
    property bool settled: true

    property var displayValues: []

    onValuesChanged: {
        const vals = values ?? [];
        const next = displayValues.slice(0, vals.length);
        while (next.length < vals.length)
            next.push(0.0);
        displayValues = next;
        if (settled)
            settled = false;
    }

    function advance(dt: real): void {
        const vals = values ?? [];
        if (vals.length === 0 || settled)
            return;

        const dtMs = dt * 1000.0;
        const tau = Math.max(1.0, animationDuration / 3.0);
        const alpha = 1.0 - Math.exp(-dtMs / tau);

        const next = displayValues.slice(0, vals.length);
        while (next.length < vals.length)
            next.push(0.0);

        let allSettled = true;
        for (let i = 0; i < vals.length; i++) {
            const target = vals[i] ?? 0.0;
            const diff = target - next[i];
            if (Math.abs(diff) > 0.001) {
                next[i] += diff * alpha;
                allSettled = false;
            } else {
                next[i] = target;
            }
        }

        displayValues = next;
        if (allSettled && !settled)
            settled = true;
    }

    Repeater {
        model: root.displayValues.length

        Rectangle {
            required property int index

            readonly property int count: Math.max(1, root.displayValues.length)
            readonly property real slotWidth: root.width / count
            readonly property real barW: Math.max(1, slotWidth - root.spacing)
            readonly property real val: Math.max(0.0, Math.min(1.0, root.displayValues[index] ?? 0.0))
            readonly property real barHalfH: val * root.height * 0.4

            x: index * slotWidth
            anchors.verticalCenter: parent.verticalCenter
            width: barW
            height: barHalfH * 2.0
            visible: height > 0.5
            radius: Math.min(root.rounding, barW / 2.0, barHalfH)

            gradient: Gradient {
                GradientStop { position: 0.0; color: root.primaryColor }
                GradientStop { position: 0.5; color: root.secondaryColor }
                GradientStop { position: 1.0; color: root.primaryColor }
            }
        }
    }
}
