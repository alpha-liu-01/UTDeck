import QtQuick
import Lomiri.Components

// Stage 4.7: the games of the user's Steam library (SteamGames), to install one without Steam's
// interface. Every game is listed; one with no Windows build is marked as not playable yet. A tap shows
// the download's size against the free space and "Install": Steam's own Install window then comes on
// the "Steam is asking" page, and the download shows on the Downloads page.
Page {
    id: page

    property string chosen: ""

    Component.onCompleted: steamGames.refresh()

    // Stage 4.8, with a controller: the focus starts on the list (the search field would bring up the
    // on-screen keyboard); the list moves with the arrows itself (Lomiri's list rows).
    function focusFirst() {
        if (list.count === 0) {
            list.forceActiveFocus()
            return
        }
        list.currentIndex = Math.max(0, list.currentIndex)
        if (list.currentItem)
            list.currentItem.forceActiveFocus(controllers.controllerUsed ? Qt.TabFocusReason : Qt.OtherFocusReason)
    }

    // LB / RB: the first game of the previous or next first letter (the list is sorted by name).
    function letter(i) {
        const name = list.model[i].name
        return name.length > 0 ? name.charAt(0).toUpperCase() : ""
    }

    function jump(from, forward) {
        const n = list.model.length
        if (n === 0)
            return
        let i = Math.max(0, Math.min(n - 1, from))
        if (forward) {
            const l = letter(i)
            while (i < n - 1 && letter(i) === l)
                ++i
        } else {
            // To the start of this letter, or if already there, the start of the one before.
            if (i > 0 && letter(i - 1) === letter(i)) {
                while (i > 0 && letter(i - 1) === letter(i))
                    --i
            } else if (i > 0) {
                --i
                while (i > 0 && letter(i - 1) === letter(i))
                    --i
            }
        }
        page.chosen = ""
        list.positionViewAtIndex(i, ListView.Beginning)
        list.currentIndex = i
        if (list.currentItem)
            list.currentItem.forceActiveFocus(Qt.TabFocusReason)
    }

    header: PageHeader {
        id: pageHeader

        title: i18n.tr("Your Steam library")
    }

    Column {
        id: top

        anchors {
            top: pageHeader.bottom
            left: parent.left
            right: parent.right
            margins: units.gu(2)
        }
        spacing: units.gu(1)

        TextField {
            id: search

            width: parent.width
            placeholderText: i18n.tr("Search")
            inputMethodHints: Qt.ImhNoPredictiveText
        }

        Label {
            width: parent.width
            visible: steamGames.lastError !== ""
            wrapMode: Text.Wrap
            color: theme.palette.normal.negative
            text: steamGames.lastError
        }

        ActivityIndicator {
            running: steamGames.loading
            visible: running
        }
    }

    ListView {
        id: list

        anchors {
            top: top.bottom
            left: parent.left
            right: parent.right
            bottom: parent.bottom
            topMargin: units.gu(1)
        }
        clip: true
        model: steamGames.games.filter(function (g) {
            return search.text === "" || g.name.toLowerCase().indexOf(search.text.toLowerCase()) >= 0
        })

        delegate: ListItem {
            id: item

            required property var modelData
            required property int index
            readonly property bool open: page.chosen === modelData.appId

            width: ListView.view.width
            height: row.height + (open ? details.height : 0) + units.gu(2)
            onClicked: {
                page.chosen = open ? "" : modelData.appId
                // With a controller or a keyboard, on to the row's Install button.
                if (page.chosen !== "" && controllers.controllerUsed && installButton.visible && installButton.enabled)
                    Qt.callLater(() => installButton.forceActiveFocus(Qt.TabFocusReason))
            }
            // B on an open row closes it, back to the row.
            Keys.onEscapePressed: (event) => {
                if (!item.open) {
                    event.accepted = false
                    return
                }
                page.chosen = ""
                item.forceActiveFocus(Qt.TabFocusReason)
            }
            Keys.onPressed: (event) => {
                if (event.key === Qt.Key_PageUp || event.key === Qt.Key_PageDown) {
                    page.jump(index, event.key === Qt.Key_PageDown)
                    event.accepted = true
                }
            }

            Row {
                id: row

                x: units.gu(2)
                y: units.gu(1)
                spacing: units.gu(1.5)

                LomiriShape {
                    width: units.gu(5)
                    height: units.gu(7.5)
                    backgroundColor: theme.palette.normal.base
                    sourceFillMode: LomiriShape.PreserveAspectCrop
                    source: item.modelData.cover !== "" ? coverImage : null

                    Image {
                        id: coverImage

                        visible: false
                        source: item.modelData.cover
                        sourceSize.width: units.gu(5)
                        asynchronous: true
                    }
                }

                Column {
                    width: item.width - units.gu(10.5)
                    anchors.verticalCenter: parent.verticalCenter

                    Label {
                        width: parent.width
                        text: item.modelData.name
                        elide: Text.ElideRight
                    }

                    Label {
                        width: parent.width
                        textSize: Label.Small
                        color: item.modelData.installed ? theme.palette.normal.positive
                               : !item.modelData.playable ? theme.palette.normal.negative
                               : theme.palette.normal.backgroundSecondaryText
                        text: item.modelData.installed ? i18n.tr("Installed")
                              : !item.modelData.playable ? i18n.tr("No build UTDeck can run")
                              : item.modelData.sizeMb > 0 ? i18n.tr("%1 MB").arg(item.modelData.sizeMb) : ""
                    }
                }
            }

            Column {
                id: details

                anchors.top: row.bottom
                x: units.gu(2)
                width: item.width - units.gu(4)
                spacing: units.gu(1)
                visible: item.open && !item.modelData.installed

                Label {
                    width: parent.width
                    wrapMode: Text.Wrap
                    text: !item.modelData.playable
                          ? i18n.tr("This game has no build UTDeck can run (Windows, or Linux for x86).")
                          : (item.modelData.windows && item.modelData.sizeMb > 0
                             ? i18n.tr("Its Windows build: about %1 MB. ").arg(item.modelData.sizeMb) : "")
                            + i18n.tr("Free on the phone: %1 MB.").arg(steamGames.freeMb())
                            + (item.modelData.windows && item.modelData.systems.indexOf("linux") >= 0
                               ? " " + i18n.tr("It has a Windows and a Linux build: UTDeck installs one by its order (a Linux build first on the same processor, where the x86 system is on the phone; Steam restarts for a moment). The game's page can change it later.")
                               : !item.modelData.windows ? " " + i18n.tr("A Linux game: it runs under FEX and needs the x86 system (Settings, under Wine).") : "")
                }

                Button {
                    id: installButton

                    text: i18n.tr("Install")
                    color: theme.palette.normal.positive
                    enabled: item.modelData.playable && steamGames.task.appId === undefined
                    // On to the Downloads page, which follows it (Steam's Install window comes over it).
                    onClicked: {
                        if (steamGames.install(item.modelData.appId, item.modelData.name))
                            page.pageStack.push(Qt.resolvedUrl("DownloadsPage.qml"))
                    }
                }
            }
        }
    }
}
