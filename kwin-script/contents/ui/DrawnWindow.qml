// What keeps a window drawn though nobody sees it: a thumbnail of it, in a window of KyprX's own
// that is never shown and goes by itself a moment later. `draw` in main.qml makes one for the
// window the engine is about to give a size on a desktop no screen shows (`sendUnseen` in
// engine.mjs).
//
// The compositor asks a window it does not draw for no frames, and some applications take a new
// size only with one; it draws a hidden window while something shows a thumbnail of it. The window
// that holds the thumbnail need not be shown for that: measured in a nested KWin 6.8.4, the hidden
// window took its size within 28 ms (docs/integrations/kde-plasma-kwin-scripting.md).
//
// QtQuick.Window has a name of its own here because `org.kde.kwin` has a `Window` too, one that
// cannot be made: beside that import, a bare `Window` does not load (measured in a nested KWin
// 6.8.4).
import QtQuick
import QtQuick.Window as QtWindow
import org.kde.kwin

QtWindow.Window {
    id: drawn

    // The window kept drawn.
    property alias client: thumbnail.client

    // Said as it goes.
    signal over()

    // Asked for again: it stays for a whole turn more.
    function keep() {
        moment.restart();
    }

    visible: false
    width: 16
    height: 16

    WindowThumbnail {
        id: thumbnail
        anchors.fill: parent
    }

    // How long the window is kept drawn after the last time it was asked for. The size comes much
    // sooner; the rest is for an application that is slow to answer, an estimate and not a
    // measurement. Not for good: a hidden video player would go on drawing every frame.
    Timer {
        id: moment
        interval: 1000
        repeat: false
        running: true
        onTriggered: {
            drawn.over();
            drawn.destroy();
        }
    }
}
