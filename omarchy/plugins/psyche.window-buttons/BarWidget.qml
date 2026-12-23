import QtQuick
import qs.Commons
import qs.Ui

BarWidget {
  id: root
  moduleName: "psyche.window-buttons"
  implicitWidth: buttons.implicitWidth
  implicitHeight: buttons.implicitHeight

  Translations { id: strings; directory: Qt.resolvedUrl("i18n") }

  Grid {
    id: buttons
    anchors.centerIn: parent
    columns: root.vertical ? 1 : 3

    WidgetButton {
      bar: root.bar
      text: "󰖰"
      centerFigures: false
      tooltipText: strings.t("minimize")
      onPressed: root.bar.run("omarchy-hyprland-window-minimize")
    }
    WidgetButton {
      bar: root.bar
      text: "󰖯"
      centerFigures: false
      tooltipText: strings.t("maximize")
      onPressed: root.bar.run("hyprctl dispatch 'hl.dsp.window.fullscreen({ mode = \"maximized\", action = \"toggle\" })'")
    }
    WidgetButton {
      bar: root.bar
      text: "󰖭"
      centerFigures: false
      tooltipText: strings.t("close")
      onPressed: root.bar.run("hyprctl dispatch 'hl.dsp.window.close()'")
    }
  }
}
