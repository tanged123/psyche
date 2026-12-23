import QtQuick

Item {
  id: face
  required property date now
  required property var locale
  width: 640
  height: 210
  opacity: 0.57

  component Label: Text {
    textFormat: Text.PlainText
    font.family: "FiraCode Nerd Font"
    font.pixelSize: 14
    font.letterSpacing: 1.65
    color: "#c3d2e3"
  }

  Item {
    id: tape
    anchors.horizontalCenter: parent.horizontalCenter
    width: 448
    height: 47

    Repeater {
      model: 41
      delegate: Item {
        id: tick
        required property int index
        readonly property int offset: index - 20
        readonly property int minute: (face.now.getMinutes() + offset + 60) % 60
        readonly property bool major: minute % 5 === 0
        x: tape.width / 2 + offset * 11
        opacity: Math.max(0, 1 - Math.pow(Math.abs(offset) / 20, 1.8))

        Rectangle {
          anchors.horizontalCenter: parent.horizontalCenter
          y: 20
          width: tick.major ? 1.5 : 1
          height: tick.major ? 11 : 5
          color: "#bdcee1"
          opacity: tick.major ? 1 : 0.65
        }
        Label {
          visible: tick.major
          anchors.horizontalCenter: parent.horizontalCenter
          font.pixelSize: 12
          font.letterSpacing: 0.8
          text: String(tick.minute).padStart(2, "0")
        }
      }
    }
    Canvas {
      anchors.horizontalCenter: parent.horizontalCenter
      y: 33
      width: 12
      height: 9
      onPaint: {
        const ctx = getContext("2d")
        ctx.reset()
        ctx.fillStyle = "#8cc6f5"
        ctx.beginPath()
        ctx.moveTo(6, 0)
        ctx.lineTo(11, 8)
        ctx.lineTo(1, 8)
        ctx.fill()
      }
    }
  }

  Repeater {
    model: 2
    delegate: Item {
      required property int index
      width: 134
      height: 11
      x: index === 0 ? 26 : face.width - 26 - width
      y: 111
      transform: Scale { origin.x: 67; xScale: index === 0 ? 1 : -1 }
      Rectangle {
        width: parent.width
        height: 1.5
        gradient: Gradient {
          orientation: Gradient.Horizontal
          GradientStop { position: 0; color: "#00b1c8de" }
          GradientStop { position: 1; color: "#b1c8de" }
        }
      }
      Rectangle { anchors.right: parent.right; width: 1.5; height: 10; color: "#b1c8de" }
    }
  }

  Text {
    anchors.centerIn: parent
    anchors.verticalCenterOffset: 2
    textFormat: Text.PlainText
    text: face.now.toLocaleString(face.locale, "HH:mm")
    font.family: "Fira Sans"
    font.weight: Font.ExtraLight
    font.features: ({ "tnum": 1 })
    font.pixelSize: 102
    font.letterSpacing: -2
    color: "#d9e1eb"
  }

  Row {
    anchors.horizontalCenter: parent.horizontalCenter
    y: 181
    spacing: 18
    Label { text: face.now.toLocaleString(face.locale, "ddd  dd MMM").toUpperCase() }
    Rectangle { width: 1; height: 12; anchors.verticalCenter: parent.verticalCenter; color: "#9aaec3" }
    Label {
      text: face.now.toISOString().slice(11, 16).replace(":", "") + "Z"
      color: "#a6d1f6"
    }
  }
}
