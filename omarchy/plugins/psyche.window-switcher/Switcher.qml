import QtQuick
import Quickshell
import Quickshell.Hyprland
import Quickshell.Wayland
import qs.Commons
import qs.Commons as Commons
import qs.Ui

// Draws the Alt+Tab walk that hypr/psyche.lua runs. Hyprland owns the order, the
// selection and the switch; it reports each step as a custom event:
//   psyche-switcher show <index> <address>...
//   psyche-switcher hide
Item {
  id: root

  property var windows: []
  property int selected: 0
  property bool walking: false
  property bool opened: false

  function step(words) {
    var byAddress = {}
    Hyprland.toplevels.values.forEach(function(toplevel) { byAddress[toplevel.address] = toplevel })
    if (!walking) {
      windows = words.slice(1).map(function(address) { return byAddress[address.replace(/^0x/, "")] || null })
      walking = true
      openDelay.restart()
    }
    selected = Number(words[0])
  }

  function hide() {
    openDelay.stop()
    walking = false
    opened = false
  }

  Connections {
    target: Hyprland
    function onRawEvent(event) {
      if (event.name !== "custom") return
      var words = event.data.split(" ")
      if (words[0] !== "psyche-switcher") return
      if (words[1] === "show") root.step(words.slice(2))
      else root.hide()
    }
  }

  // A quick tap switches without flashing the previews.
  Timer {
    id: openDelay
    interval: 120
    onTriggered: root.opened = true
  }

  OverlayWindow {
    id: overlay
    shown: root.opened
    shownKeyboardFocus: WlrKeyboardFocus.None
    WlrLayershell.namespace: "psyche-window-switcher"
    mask: Region {}

    BorderSurface {
      id: card
      readonly property int pad: Style.space(16)
      readonly property int maxInner: Math.round(overlay.width * 0.86)
      anchors.centerIn: parent
      width: tiles.width + pad * 2
      height: tiles.height + pad * 2
      color: Util.alpha(Commons.Color.background, 0.97)
      borderSpec: Border.surfaceSpec("popups", "border", Commons.Color.popups.border, Math.max(1, Style.space(2)))
      radius: Style.cornerRadius

      Grid {
        id: tiles
        readonly property int tileWidth: Style.space(300)
        anchors.centerIn: parent
        spacing: Style.space(10)
        columns: Math.max(1, Math.min(root.windows.length, Math.floor((card.maxInner + spacing) / (tileWidth + spacing))))

        Repeater {
          model: root.opened ? root.windows : []

          Rectangle {
            id: tile
            required property var modelData
            required property int index
            readonly property var toplevel: modelData ? modelData.wayland : null
            readonly property string appId: toplevel ? toplevel.appId : ""
            readonly property var entry: appId ? DesktopEntries.heuristicLookup(appId) : null
            readonly property string icon: Quickshell.iconPath(entry ? entry.icon : appId, true)
              || Quickshell.iconPath("application-x-executable", true)
            readonly property int inset: Style.space(10)

            width: tiles.tileWidth
            height: Style.space(230)
            radius: Style.cornerRadius
            color: index === root.selected ? Util.alpha(Commons.Color.accent, 0.25) : Util.alpha(Commons.Color.popups.text, 0.06)
            border.width: Math.max(1, Style.space(2))
            border.color: index === root.selected ? Commons.Color.accent : "transparent"

            Image {
              id: appIcon
              x: tile.inset
              y: tile.inset
              width: Style.space(20)
              height: width
              sourceSize: Qt.size(width * 2, height * 2)
              source: tile.icon
            }

            Text {
              textFormat: Text.PlainText
              anchors.left: appIcon.right
              anchors.leftMargin: Style.space(8)
              anchors.right: parent.right
              anchors.rightMargin: tile.inset
              anchors.verticalCenter: appIcon.verticalCenter
              text: tile.toplevel ? (tile.toplevel.title || tile.appId) : ""
              elide: Text.ElideRight
              maximumLineCount: 1
              color: Commons.Color.popups.text
              font.family: Style.font.family
              font.pixelSize: Style.font.body
            }

            Item {
              id: previewArea
              anchors.fill: parent
              anchors.margins: tile.inset
              anchors.topMargin: tile.inset * 2 + appIcon.height

              ScreencopyView {
                id: preview
                anchors.centerIn: parent
                captureSource: tile.toplevel
                constraintSize: Qt.size(previewArea.width, previewArea.height)
              }

              Image {
                anchors.centerIn: parent
                visible: !preview.hasContent
                width: Style.space(64)
                height: width
                sourceSize: Qt.size(width * 2, height * 2)
                source: tile.icon
              }
            }
          }
        }
      }
    }
  }
}
