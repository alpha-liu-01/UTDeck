// UTDeck stage 8.3, check 1: how many fingers a Wayland window gets at once from Lomiri (Mir's wl_touch, the
// same events Wine's Wayland driver gets). Each finger shows as a dot with its id; the top line counts the
// fingers down now and the most seen at once. Logged too (console.log), one line per change.
//   DISPLAY=:0 QT_QPA_PLATFORM=xcb QT_QUICK_BACKEND=software qmlscene touchtest.qml (through Xwayland, a
//   Wayland client of Mir like Wine; the phone's Qt has no Wayland plugin)
import QtQuick 2.12
import QtQuick.Window 2.12

Window {
    visible: true
    visibility: Window.FullScreen
    color: "#101418"
    property int most: 0

    Text {
        id: info
        anchors.top: parent.top
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.topMargin: 60
        color: "white"
        font.pixelSize: 56
        text: "fingers down: 0, most at once: 0"
    }

    MultiPointTouchArea {
        id: area
        anchors.fill: parent
        maximumTouchPoints: 10
        touchPoints: [
            TouchPoint { id: p0 }, TouchPoint { id: p1 }, TouchPoint { id: p2 }, TouchPoint { id: p3 },
            TouchPoint { id: p4 }, TouchPoint { id: p5 }, TouchPoint { id: p6 }, TouchPoint { id: p7 },
            TouchPoint { id: p8 }, TouchPoint { id: p9 }
        ]
        function update() {
            var n = 0, ids = []
            for (var i = 0; i < touchPoints.length; i++)
                if (touchPoints[i].pressed) { n++; ids.push(touchPoints[i].pointId) }
            if (n > most) most = n
            info.text = "fingers down: " + n + ", most at once: " + most
            console.log("touchtest: " + n + " down, ids " + ids.join(" ") + ", most " + most)
        }
        onPressed: update()
        onReleased: update()
    }

    Rectangle {
        visible: p0.pressed
        width: 160; height: 160; radius: 80
        x: p0.x - 80; y: p0.y - 80
        color: Qt.hsla(0 / 10, 0.8, 0.55, 0.8)
        Text { anchors.centerIn: parent; color: "white"; font.pixelSize: 48; text: p0.pointId }
    }
    Rectangle {
        visible: p1.pressed
        width: 160; height: 160; radius: 80
        x: p1.x - 80; y: p1.y - 80
        color: Qt.hsla(1 / 10, 0.8, 0.55, 0.8)
        Text { anchors.centerIn: parent; color: "white"; font.pixelSize: 48; text: p1.pointId }
    }
    Rectangle {
        visible: p2.pressed
        width: 160; height: 160; radius: 80
        x: p2.x - 80; y: p2.y - 80
        color: Qt.hsla(2 / 10, 0.8, 0.55, 0.8)
        Text { anchors.centerIn: parent; color: "white"; font.pixelSize: 48; text: p2.pointId }
    }
    Rectangle {
        visible: p3.pressed
        width: 160; height: 160; radius: 80
        x: p3.x - 80; y: p3.y - 80
        color: Qt.hsla(3 / 10, 0.8, 0.55, 0.8)
        Text { anchors.centerIn: parent; color: "white"; font.pixelSize: 48; text: p3.pointId }
    }
    Rectangle {
        visible: p4.pressed
        width: 160; height: 160; radius: 80
        x: p4.x - 80; y: p4.y - 80
        color: Qt.hsla(4 / 10, 0.8, 0.55, 0.8)
        Text { anchors.centerIn: parent; color: "white"; font.pixelSize: 48; text: p4.pointId }
    }
    Rectangle {
        visible: p5.pressed
        width: 160; height: 160; radius: 80
        x: p5.x - 80; y: p5.y - 80
        color: Qt.hsla(5 / 10, 0.8, 0.55, 0.8)
        Text { anchors.centerIn: parent; color: "white"; font.pixelSize: 48; text: p5.pointId }
    }
    Rectangle {
        visible: p6.pressed
        width: 160; height: 160; radius: 80
        x: p6.x - 80; y: p6.y - 80
        color: Qt.hsla(6 / 10, 0.8, 0.55, 0.8)
        Text { anchors.centerIn: parent; color: "white"; font.pixelSize: 48; text: p6.pointId }
    }
    Rectangle {
        visible: p7.pressed
        width: 160; height: 160; radius: 80
        x: p7.x - 80; y: p7.y - 80
        color: Qt.hsla(7 / 10, 0.8, 0.55, 0.8)
        Text { anchors.centerIn: parent; color: "white"; font.pixelSize: 48; text: p7.pointId }
    }
    Rectangle {
        visible: p8.pressed
        width: 160; height: 160; radius: 80
        x: p8.x - 80; y: p8.y - 80
        color: Qt.hsla(8 / 10, 0.8, 0.55, 0.8)
        Text { anchors.centerIn: parent; color: "white"; font.pixelSize: 48; text: p8.pointId }
    }
    Rectangle {
        visible: p9.pressed
        width: 160; height: 160; radius: 80
        x: p9.x - 80; y: p9.y - 80
        color: Qt.hsla(9 / 10, 0.8, 0.55, 0.8)
        Text { anchors.centerIn: parent; color: "white"; font.pixelSize: 48; text: p9.pointId }
    }
}
