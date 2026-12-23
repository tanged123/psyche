import QtQuick
import Quickshell
import Quickshell.Wayland
import Quickshell.Hyprland
import qs.Commons as Commons

Item {
  Variants {
    model: Quickshell.screens

    PanelWindow {
      id: panel
      required property var modelData
      screen: modelData
      readonly property var monitor: Hyprland.monitorFor(modelData)
      readonly property var workspace: monitor ? monitor.activeWorkspace : null
      visible: !!workspace && workspace.id > 0 && workspace.toplevels.values.length === 0
      WlrLayershell.namespace: "flight-clock"
      WlrLayershell.layer: WlrLayer.Bottom
      WlrLayershell.keyboardFocus: WlrKeyboardFocus.None
      exclusionMode: ExclusionMode.Ignore
      mask: Region {}
      color: "transparent"
      readonly property real unit: Math.min(1.4, screen.height / 1260, screen.width / 820)
      implicitWidth: Math.round(720 * unit)
      implicitHeight: Math.round(260 * unit)
      property date now: new Date()
      onVisibleChanged: if (visible) now = new Date()

      Timer {
        running: panel.visible
        repeat: true
        interval: 60000 - panel.now.getTime() % 60000
        onTriggered: panel.now = new Date()
      }

      Instrument {
        anchors.centerIn: parent
        scale: panel.unit
        now: panel.now
        locale: Qt.locale(Commons.I18n.formatLocale)
      }
    }
  }
}
