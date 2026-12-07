import QtQuick
import Lomiri.Components

// Stage 4.6: one game's settings (GameSettings, its utdeck-env file), for a Steam game (a long press
// on its card) or one of the user's own (from its page). Changes apply at the game's next start.
// Also the game's last run: its summary in words and its log.
Page {
    id: page

    property string appId
    property string title
    property var s: gameSettings.load(appId)
    property var run: ({})
    property bool showLog: false
    property string saved: ""
    property bool confirmUninstall: false
    // Stage 4.7: the game's Steam Cloud state (Steam's files, read when the page opens) and how the game
    // uses Steam Cloud ("auto", "api", "", or undefined while the library list loads).
    property var cloud: library.isOwn(appId) ? ({}) : steamGames.cloudState(appId)
    readonly property var cloudKind: {
        for (const g of steamGames.games)
            if (g.appId === page.appId)
                return g.cloud
        return undefined
    }

    function sizeText(kb) {
        return kb >= 1024 ? i18n.tr("%1 MB").arg((kb / 1024).toFixed(1)) : i18n.tr("%1 KB").arg(kb)
    }

    // The resolutions (stage 6.7): native, then Wine's screen-shaped modes for this screen (patch 0008);
    // a stored size not among them is added in apply(), so it is not lost.
    property var resolutions: gameSettings.resolutionChoices()
    // The performance overlay (stage 5.1): "" is the level set for all games in Settings.
    readonly property var overlayLevels: ["", "off", "fps", "frametime", "full"]
    readonly property var overlayNames: ({off: i18n.tr("Off"), fps: i18n.tr("Frame rate"),
                                          frametime: i18n.tr("Frame rate and frame time"), full: i18n.tr("Full")})
    // How a smaller picture is scaled (stage 4.10): "" is the choice set for all games in Settings.
    readonly property var scales: ["", "fit", "stretch", "center"]
    readonly property var scaleNames: ({fit: i18n.tr("Fit"), stretch: i18n.tr("Stretch"), center: i18n.tr("Centered (1:1)")})
    // The frame rate limit (stage 5.2): "" is the limit set for all games in Settings. Stage 6.7: the
    // limits from the display service's modes where the phone has it (uneven ones marked), the old list
    // elsewhere; a stored limit not among them is added in apply().
    readonly property var fpsInfo: gameSettings.fpsLimitChoices()
    // Stage 6.9: the game's measured recommendation (game-defaults.env) where the port offers clock
    // profiles: "" is then the recommended cap, and "settings" the one in Settings.
    readonly property var rec: page.s.recommended || ({})
    readonly property bool recFps: !!page.rec.fpsLimit
    property var fpsLimits: (page.recFps ? ["", "settings"] : [""]).concat(["off"])
                            .concat(fpsInfo.caps.map(function(c) { return c.value }))
    function fpsLimitName(limit) {
        if (limit === "off")
            return i18n.tr("Off")
        if (limit === "settings")
            return i18n.tr("As in Settings (%1)").arg(page.fpsLimitName(gameSettings.loadGlobal().fpsLimit))
        const cap = page.fpsInfo.caps.filter(function(c) { return c.value === limit })[0]
        return page.fpsInfo.service && (!cap || !cap.even) ? i18n.tr("%1 fps (uneven on this screen)").arg(limit)
                                                          : i18n.tr("%1 fps").arg(limit)
    }
    // The clock profile (stage 6.9): "" is the recommendation's (or none), "auto" Balanced, "off" Full
    // speed, "custom" the text below. Shown only where the port offers clock profiles.
    readonly property var perfValues: page.rec.clocks ? ["", "auto", "off", "custom"] : ["", "auto", "custom"]
    readonly property string perfChoice: page.perfValues[performanceSelector.selectedIndex] || ""
    // Whether the game will run under a clock profile (then the CPU boost is off, game-run.sh).
    readonly property bool profileActive: !!page.s.performanceService
        && (page.perfChoice === "" ? !!page.rec.clocks && page.rec.clocks !== "off"
            : page.perfChoice === "custom" ? clocksField.text.trim() !== "" && clocksField.text.trim() !== "off"
            : page.perfChoice === "auto")
    // A profile in words: auto, then its roles and devices (big:70 -> the big core at 70 %).
    function clocksName(clocks) {
        const roles = {big: i18n.tr("the big core"), mid: i18n.tr("the middle cores"), other: i18n.tr("the other cores"),
                       little: i18n.tr("the small cores"), gpu: i18n.tr("the GPU")}
        const parts = []
        for (const p of clocks.split(",")) {
            const kv = p.split(":")
            if (p === "auto")
                parts.unshift(i18n.tr("balanced clocks"))
            else if (kv.length === 2 && roles[kv[0]] && Number(kv[1]) <= 100)
                parts.push(i18n.tr("%1 at %2 %").arg(roles[kv[0]]).arg(kv[1]))
            else if (kv.length === 2)
                parts.push(i18n.tr("%1 at %2 MHz").arg(kv[0]).arg(Math.round(Number(kv[1]) / 1000)))
        }
        return parts.join(", ")
    }
    // Stage 7.5 step 6: a Linux game (Steam runs it with utdeck-linux, under FEX): no Wine, so the Wine
    // base, the resolution, the picture scaling, the 32-bit translator and filling the screen are hidden
    // (their lines stay in the file as they were), and the graphics driver choice is shown.
    readonly property bool linuxGame: !!page.s.linux
    // FEX's thunks (stage 7.5, L13): off is the emulated x86-64 drivers, the default.
    readonly property var thunkValues: ["off", "gl", "vk", "glvk"]
    // Stage 7.4: the build a Steam game runs, where it has a Windows build and a Linux one UTDeck can run
    // (x86-64 or x86, under FEX): auto (the maintainer's order), windows or linux
    readonly property var buildValues: ["auto", "windows", "linux"]
    readonly property var gameBuilds: page.s.builds || []
    readonly property bool buildChoice: !library.isOwn(page.appId)
                                        && gameBuilds.some(function(b) { return b.indexOf("windows-") === 0 })
                                        && gameBuilds.some(function(b) { return b === "linux-64" || b === "linux-32" })
    readonly property var switchRows: [
        {id: "boost", title: i18n.tr("CPU boost"), subtitle: i18n.tr("Higher CPU clocks for the game: a few frames per second more, a little warmer.")},
        {id: "pause", title: i18n.tr("Pause when not in front"), subtitle: i18n.tr("Freezes the game while the phone is locked or another app is in front.")},
        {id: "awake", title: i18n.tr("Keep the screen on"), subtitle: i18n.tr("While the game is in front, the screen does not turn off by itself (when played with a controller).")},
        {id: "x87", title: i18n.tr("Fast x87 maths"), subtitle: i18n.tr("64-bit precision for old x86 maths: much faster; turn it off if the game draws wrongly.")},
        {id: "fill", title: i18n.tr("Fill the screen"), subtitle: i18n.tr("A game window smaller than the screen is stretched to fill it.")},
        {id: "fexStats", title: i18n.tr("FEX statistics on the overlay"), subtitle: i18n.tr("How hard FEX, which translates the game's x86 code, is working: for a game that runs slowly. Shown only with the performance overlay on.")},
        {id: "touch", title: i18n.tr("Touch controls"), subtitle: i18n.tr("An on-screen gamepad over the game. It steps aside while a controller is connected; the in-game menu (the = button) turns it on or off during the game.")},
        {id: "trackpad", title: i18n.tr("Touch as a trackpad"), subtitle: i18n.tr("A finger moves the mouse like a laptop's touchpad instead of jumping to where it touches: for games that turn the camera with the mouse. Tap to click, two fingers to right-click or scroll. Its speed is in the in-game menu.")}
    ]
    // The rows shown: the CPU boost's is left out while a clock profile is set (it is off then), and
    // filling the screen and the trackpad for a Linux game (Wine settings; its touch controls are sorted by the
    // port's Xwayland, stage 8, L16).
    // Their states stay in switches, so nothing is lost when a row comes back.
    function shownRows() {
        return page.switchRows.filter(function(r) {
            return (r.id !== "boost" || !page.profileActive) &&
                   ((r.id !== "fill" && r.id !== "trackpad") || !page.linuxGame)
        })
    }

    function collect() {
        return {
            runtime: runtimeSelector.selectedIndex === 1 ? "proton" : "utdeck",
            args: argsField.text,
            resolution: page.resolutions[resolutionSelector.selectedIndex],
            translator: ["auto", "box64", "fex"][translatorSelector.selectedIndex],
            overlay: page.overlayLevels[overlaySelector.selectedIndex],
            fpsLimit: page.fpsLimits[fpsLimitSelector.selectedIndex],
            scale: page.scales[scaleSelector.selectedIndex],
            performance: page.perfChoice,
            clocks: clocksField.text,
            boost: switches.boost,
            boostValue: page.s.boostValue,
            pause: switches.pause,
            awake: switches.awake,
            x87: switches.x87,
            fill: switches.fill,
            fexStats: switches.fexStats,
            touch: switches.touch,
            trackpad: switches.trackpad,
            thunks: page.thunkValues[thunkSelector.selectedIndex] || "off",
            build: page.buildValues[buildSelector.selectedIndex] || "auto",
            advanced: advancedArea.text
        }
    }

    // Lomiri's OptionSelector resets its index when its model is set (the Dolphin port's stage 3.5):
    // the indexes are assigned once the page is complete.
    function apply(settings) {
        page.s = settings
        runtimeSelector.selectedIndex = settings.runtime === "proton" ? 1 : 0
        if (settings.resolution && page.resolutions.indexOf(settings.resolution) < 0)
            page.resolutions = page.resolutions.concat([settings.resolution])
        if (settings.fpsLimit && page.fpsLimits.indexOf(settings.fpsLimit) < 0)
            page.fpsLimits = page.fpsLimits.concat([settings.fpsLimit])
        resolutionSelector.selectedIndex = Math.max(0, page.resolutions.indexOf(settings.resolution))
        translatorSelector.selectedIndex = Math.max(0, ["auto", "box64", "fex"].indexOf(settings.translator))
        overlaySelector.selectedIndex = Math.max(0, page.overlayLevels.indexOf(settings.overlay || ""))
        fpsLimitSelector.selectedIndex = Math.max(0, page.fpsLimits.indexOf(settings.fpsLimit || ""))
        scaleSelector.selectedIndex = Math.max(0, page.scales.indexOf(settings.scale || ""))
        performanceSelector.selectedIndex = Math.max(0, page.perfValues.indexOf(settings.performance || ""))
        clocksField.text = settings.clocks || ""
        switches.boost = !!settings.boost
        switches.pause = !!settings.pause
        switches.awake = !!settings.awake
        switches.x87 = !!settings.x87
        switches.fill = !!settings.fill
        switches.fexStats = !!settings.fexStats
        switches.touch = !!settings.touch
        switches.trackpad = !!settings.trackpad
        thunkSelector.selectedIndex = Math.max(0, page.thunkValues.indexOf(settings.thunks || "off"))
        buildSelector.selectedIndex = Math.max(0, page.buildValues.indexOf(settings.build || "auto"))
        argsField.text = settings.args || ""
        advancedArea.text = settings.advanced || ""
        // The switch rows made again: a tapped switch no longer follows its binding.
        switchRepeater.model = []
        switchRepeater.model = Qt.binding(page.shownRows)
    }

    Component.onCompleted: {
        apply(page.s)
        if (!library.isOwn(page.appId) && steamGames.games.length === 0)
            steamGames.refresh()
    }

    header: PageHeader {
        id: pageHeader

        title: i18n.tr("Settings: %1").arg(page.title)
    }

    Flickable {
        anchors {
            top: pageHeader.bottom
            left: parent.left
            right: parent.right
            bottom: parent.bottom
        }
        clip: true
        contentHeight: column.height + units.gu(4)

        Column {
            id: column

            x: units.gu(2)
            y: units.gu(2)
            width: parent.width - units.gu(4)
            spacing: units.gu(1.5)

            Label {
                width: parent.width
                visible: library.runningGame === page.appId
                wrapMode: Text.Wrap
                color: theme.palette.normal.backgroundSecondaryText
                text: i18n.tr("The game is running: changes apply at its next start.")
            }

            // --- The Wine base ---
            OptionSelector {
                id: runtimeSelector

                visible: !page.linuxGame
                text: i18n.tr("Wine base")
                model: [i18n.tr("Default (Wine 11.16)"), i18n.tr("Proton 11")]
            }

            Label {
                width: parent.width
                visible: !page.linuxGame
                wrapMode: Text.Wrap
                color: theme.palette.normal.backgroundSecondaryText
                text: i18n.tr("Proton 11's Wine helps some games the default does not. Each base keeps its own Windows folder for the game, so saved games stay with the base they were made in. The first start on the other base prepares that folder, and Steam may run the game's install step there again: a few minutes.")
            }

            Row {
                spacing: units.gu(1.5)
                visible: !page.linuxGame && runtimeSelector.selectedIndex === 1 && !gameSettings.protonInstalled()

                Button {
                    text: i18n.tr("Download Proton 11")
                    enabled: !gameSettings.downloading
                    onClicked: gameSettings.downloadProton()
                }

                ActivityIndicator {
                    anchors.verticalCenter: parent.verticalCenter
                    running: gameSettings.downloading
                    visible: running
                }
            }

            Label {
                width: parent.width
                // Stage 6.8: the same download also updates the default base (Settings); only Proton's shows here.
                readonly property bool protonResult: gameSettings.downloadKind === "proton" && gameSettings.downloadResult !== ""
                visible: !page.linuxGame && runtimeSelector.selectedIndex === 1 && (!gameSettings.protonInstalled() || protonResult)
                wrapMode: Text.Wrap
                text: protonResult ? gameSettings.downloadResult
                      : gameSettings.downloading && gameSettings.downloadKind === "proton" ? i18n.tr("Downloading (about 1.1 GB once unpacked)...")
                      : i18n.tr("Proton 11 is not on this phone yet: download it before the game's next start (about 1.1 GB once unpacked).")
            }

            // --- Launch options ---
            Label {
                text: i18n.tr("Launch options")
            }

            TextField {
                id: argsField

                width: parent.width
                placeholderText: i18n.tr("for example -force-vulkan")
                inputMethodHints: Qt.ImhNoAutoUppercase | Qt.ImhNoPredictiveText
            }

            // --- The build (stage 7.4): Windows or Linux, for a game that has both ---
            OptionSelector {
                id: buildSelector

                width: parent.width
                visible: page.buildChoice
                text: i18n.tr("Build")
                model: [i18n.tr("Automatic (UTDeck's order: a Linux build before a Windows one on the same processor)"),
                        i18n.tr("Windows"),
                        i18n.tr("Linux (x86, through FEX)")]
            }

            Label {
                width: parent.width
                visible: page.buildChoice
                wrapMode: Text.Wrap
                color: theme.palette.normal.backgroundSecondaryText
                text: (page.linuxGame ? i18n.tr("It runs its Linux build now.") : i18n.tr("It runs its Windows build now."))
                      + " " + i18n.tr("A change restarts Steam for a moment when saved; Steam then downloads the other build's files (often only a small part: games share most of them), and the game runs it from its next start. A Linux build needs the x86 system (Settings, under Wine).")
            }

            // A Linux game without the x86 system on the phone (stage 7.5, L6): it cannot start; the system is
            // a download in Settings (utdeck-linux logs it missing).
            Label {
                width: parent.width
                visible: page.linuxGame && !gameSettings.runtimes.some(function(r) { return r.kind === "x86" && r.installed !== "" })
                wrapMode: Text.Wrap
                color: theme.palette.normal.negative
                text: i18n.tr("This Linux game needs the x86 system, which is not on this phone yet: download it in Settings, under Wine.")
            }

            // --- The graphics driver of a Linux game (stage 7.5 step 6; FEX's thunks, L13) ---
            OptionSelector {
                id: thunkSelector

                visible: page.linuxGame
                text: i18n.tr("Graphics driver")
                model: [i18n.tr("Translated with the game (the default)"), i18n.tr("Native for OpenGL"),
                        i18n.tr("Native for Vulkan"), i18n.tr("Native for OpenGL and Vulkan")]
            }

            Label {
                width: parent.width
                visible: page.linuxGame
                wrapMode: Text.Wrap
                color: theme.palette.normal.backgroundSecondaryText
                text: i18n.tr("A Linux game's graphics driver is x86 code, translated by FEX together with the game. Native hands the game's OpenGL or Vulkan to the phone's own driver instead: a faster start, often more frames or a cooler phone (Goat Simulator: 43 to 45-50 fps with OpenGL; Aperture Desk Job: as fast, 6 % less power with Vulkan). Choose the one the game draws with; if the game does not start or draws wrongly, go back to the default.")
            }

            // --- Resolution ---
            OptionSelector {
                id: resolutionSelector

                visible: !page.linuxGame
                text: i18n.tr("Resolution")
                model: [i18n.tr("Native (the game's own choice)")].concat(page.resolutions.slice(1))
            }

            Label {
                width: parent.width
                visible: !page.linuxGame
                wrapMode: Text.Wrap
                color: theme.palette.normal.backgroundSecondaryText
                text: i18n.tr("Most games set their own resolution, in their options or their launcher, and this changes nothing for them. It is for a game that only takes the desktop's size: Wine then scales the smaller picture to the screen.")
            }

            // --- Picture scaling (stage 4.10; Wine patch 0006) ---
            OptionSelector {
                id: scaleSelector

                visible: !page.linuxGame
                text: i18n.tr("Picture scaling")
                model: [i18n.tr("As in Settings (%1)").arg(page.scaleNames[gameSettings.loadGlobal().scale]),
                        page.scaleNames.fit, page.scaleNames.stretch, page.scaleNames.center]
            }

            Label {
                width: parent.width
                visible: !page.linuxGame
                wrapMode: Text.Wrap
                color: theme.palette.normal.backgroundSecondaryText
                text: i18n.tr("For a game whose picture is smaller than the screen (a lower resolution): Fit makes it as large as possible and keeps its shape, Stretch fills the whole screen, Centered shows it pixel for pixel. Only on the default Wine base.")
            }

            // --- 32-bit code ---
            OptionSelector {
                id: translatorSelector

                visible: !page.linuxGame
                text: i18n.tr("32-bit code")
                model: [i18n.tr("Automatic (FEX)"), i18n.tr("Box64"), i18n.tr("FEX")]
            }

            Label {
                width: parent.width
                visible: !page.linuxGame
                wrapMode: Text.Wrap
                color: theme.palette.normal.backgroundSecondaryText
                text: i18n.tr("Only for 32-bit games and programs. Automatic uses FEX, which ran every 32-bit game we tested at least as fast as Box64. Box64 can be tried for a game, but some games hang on it before their menu.")
            }

            // --- The performance overlay (stage 5.1) ---
            OptionSelector {
                id: overlaySelector

                text: i18n.tr("Performance overlay")
                model: [i18n.tr("As in Settings (%1)").arg(page.overlayNames[gameSettings.loadGlobal().overlay]),
                        page.overlayNames.off, page.overlayNames.fps, page.overlayNames.frametime, page.overlayNames.full]
            }

            Label {
                width: parent.width
                wrapMode: Text.Wrap
                color: theme.palette.normal.backgroundSecondaryText
                text: i18n.tr("Numbers over the game's picture: its frame rate, and in Full also the CPU and GPU load, clocks and temperatures, memory and the battery. Showing them costs a little speed (about 0.5 ms for each picture at Frame rate); Off costs nothing.")
            }

            // --- The frame rate limit (stage 5.2) ---
            OptionSelector {
                id: fpsLimitSelector

                text: i18n.tr("Frame rate limit")
                model: [page.recFps ? i18n.tr("Recommended (%1)").arg(page.fpsLimitName(page.rec.fpsLimit))
                                    : i18n.tr("As in Settings (%1)").arg(page.fpsLimitName(gameSettings.loadGlobal().fpsLimit))]
                       .concat(page.fpsLimits.slice(1).map(page.fpsLimitName))
            }

            Label {
                width: parent.width
                wrapMode: Text.Wrap
                color: theme.palette.normal.backgroundSecondaryText
                text: page.fpsInfo.service
                      ? i18n.tr("The game draws no more pictures a second than this: steadier frame times, a cooler phone, a longer battery. While it runs, the screen switches to a refresh rate the limit divides (45 on 90 Hz), so every picture stays on the screen equally long. A limit marked uneven fits none of this screen's rates.")
                      : i18n.tr("The game draws no more pictures a second than this: steadier frame times, a cooler phone, a longer battery. 30 and 60 match the screen's 60 Hz exactly.")
            }

            Label {
                width: parent.width
                visible: page.recFps
                wrapMode: Text.Wrap
                color: theme.palette.normal.backgroundSecondaryText
                text: i18n.tr("Recommended: measured for this game on phones like this one, so that it holds its frame rate without the phone throttling. It replaces the limit in Settings for this game.")
            }

            // --- The clock profile (stage 6.9) ---
            OptionSelector {
                id: performanceSelector

                visible: !!page.s.performanceService
                text: i18n.tr("Performance")
                model: (page.rec.clocks ? [i18n.tr("Recommended (%1)").arg(page.clocksName(page.rec.clocks))]
                                        : [i18n.tr("Full speed (the default)")])
                       .concat([i18n.tr("Balanced")])
                       .concat(page.rec.clocks ? [i18n.tr("Full speed")] : [])
                       .concat([i18n.tr("Custom")])
            }

            Label {
                width: parent.width
                visible: !!page.s.performanceService
                wrapMode: Text.Wrap
                color: theme.palette.normal.backgroundSecondaryText
                text: i18n.tr("How fast the CPU and GPU may run. Balanced keeps the big core and the middle cores at a middle clock, the small cores and the GPU lower: with a frame rate limit the phone then stays cool instead of running at its top and slowing down when hot. Full speed lets every part run at its top until the phone's temperature limits step in. The CPU boost is off under a profile.")
            }

            TextField {
                id: clocksField

                width: parent.width
                visible: !!page.s.performanceService && page.perfChoice === "custom"
                placeholderText: i18n.tr("for example auto,big:70 or auto,gpu:680000")
                inputMethodHints: Qt.ImhNoAutoUppercase | Qt.ImhNoPredictiveText
            }

            Label {
                width: parent.width
                visible: clocksField.visible
                wrapMode: Text.Wrap
                color: theme.palette.normal.backgroundSecondaryText
                text: i18n.tr("auto is Balanced; after it, a role at a share of its top clock (big, mid, other, little or gpu, 1-100) or a device at a clock in kHz, separated by commas.")
            }

            // --- Switches ---
            Repeater {
                id: switchRepeater

                model: page.shownRows()

                delegate: ListItem {
                    required property var modelData

                    width: column.width
                    height: switchLayout.height
                    divider.visible: false

                    ListItemLayout {
                        id: switchLayout

                        title.text: modelData.title
                        subtitle.text: modelData.subtitle
                        subtitle.maximumLineCount: 3
                        subtitle.wrapMode: Text.Wrap

                        Switch {
                            SlotsLayout.position: SlotsLayout.Trailing
                            checked: switches[modelData.id]
                            onCheckedChanged: switches[modelData.id] = checked
                        }
                    }
                }
            }

            // --- Advanced ---
            Label {
                text: i18n.tr("Advanced")
            }

            Label {
                width: parent.width
                wrapMode: Text.Wrap
                color: theme.palette.normal.backgroundSecondaryText
                text: page.linuxGame
                      ? i18n.tr("More settings, one NAME=value per line (for example UTDECK_LINUX_WINDOW=wayland or UTDECK_LINUX_ENV=NAME=value).")
                      : i18n.tr("More settings, one NAME=value per line (for example GAME_OVERRIDES=d3dx9_43=n or WINEDEBUG_GAME=+loaddll).")
            }

            TextArea {
                id: advancedArea

                width: parent.width
                height: units.gu(12)
                inputMethodHints: Qt.ImhNoAutoUppercase | Qt.ImhNoPredictiveText
            }

            Label {
                width: parent.width
                visible: page.saved !== ""
                wrapMode: Text.Wrap
                text: page.saved
            }

            Row {
                spacing: units.gu(1.5)

                Button {
                    text: i18n.tr("Save")
                    color: theme.palette.normal.positive
                    onClicked: {
                        if (gameSettings.save(page.appId, page.collect())) {
                            page.apply(gameSettings.load(page.appId))
                            page.saved = i18n.tr("Saved: it applies at the game's next start.")
                        } else {
                            page.saved = i18n.tr("The settings could not be saved.")
                        }
                    }
                }

                Button {
                    text: i18n.tr("Reset to the defaults")
                    onClicked: {
                        if (gameSettings.reset(page.appId)) {
                            page.apply(gameSettings.load(page.appId))
                            page.saved = i18n.tr("Back to the defaults (the Advanced lines too).")
                        }
                    }
                }
            }

            // --- Steam Cloud (stage 4.7) ---
            Label {
                visible: !library.isOwn(page.appId)
                text: i18n.tr("Steam Cloud")
                textSize: Label.Large
            }

            Label {
                width: parent.width
                visible: !library.isOwn(page.appId)
                wrapMode: Text.Wrap
                text: {
                    const c = page.cloud
                    if (c.known) {
                        let t = i18n.tr("%1 files in Steam Cloud (%2), last synced %3.").arg(c.files).arg(page.sizeText(c.sizeKb)).arg(c.lastSync)
                        if (c.inSync < c.files)
                            t += " " + i18n.tr("%1 of them wait for the next sync.").arg(c.files - c.inSync)
                        return t + " " + i18n.tr("Steam brings them before the game starts and saves the game's changes after it ends.")
                    }
                    if (page.cloudKind === undefined)
                        return i18n.tr("Reading Steam's data...")
                    if (page.cloudKind === "")
                        return page.linuxGame ? i18n.tr("This game does not use Steam Cloud: its saves stay on the phone.")
                                              : i18n.tr("This game does not use Steam Cloud: its saves stay on the phone, in its Windows folder.")
                    return i18n.tr("Steam has not synced this game yet: it brings its cloud saves at the game's first start.")
                }
            }

            Label {
                width: parent.width
                visible: !library.isOwn(page.appId) && page.cloud.problem !== undefined && page.cloud.problem !== ""
                wrapMode: Text.Wrap
                color: theme.palette.normal.negative
                text: page.cloud.problem === "conflict"
                      ? i18n.tr("The last sync found saves that differ on the phone and in the cloud: Steam asks which to keep at the game's next start, on the \"Steam is asking\" page.")
                      : page.cloud.problem === "path"
                        ? i18n.tr("At the last sync Steam could not find the game's save folder, so its saves did not sync.")
                        : i18n.tr("The last sync failed (%1): Steam tries again at the game's next start (no network?).").arg(page.cloud.result)
            }

            Label {
                width: parent.width
                visible: !library.isOwn(page.appId) && page.cloud.backups !== undefined && page.cloud.backups.length > 0
                wrapMode: Text.Wrap
                color: theme.palette.normal.backgroundSecondaryText
                text: i18n.tr("Copies of saves made on the phone were set aside on %1, when the cloud's came first (folder utdeck-saves-DATE in Steam/steamapps/compatdata/%2).").arg(page.cloud.backups ? page.cloud.backups.join(", ") : "").arg(page.appId)
            }

            // --- Checking the game's files (stage 4.7) ---
            Label {
                visible: !library.isOwn(page.appId)
                text: i18n.tr("The game's files")
                textSize: Label.Large
            }

            Label {
                width: parent.width
                visible: !library.isOwn(page.appId)
                wrapMode: Text.Wrap
                color: theme.palette.normal.backgroundSecondaryText
                text: i18n.tr("If the game crashes or will not start, Steam can compare its files with its own copy and download again what is missing or damaged. Saves and settings are not touched.")
            }

            Button {
                visible: !library.isOwn(page.appId)
                text: i18n.tr("Check the game's files")
                enabled: library.runningGame !== page.appId && steamGames.task.appId === undefined
                onClicked: {
                    if (steamGames.verify(page.appId, page.title))
                        page.pageStack.push(Qt.resolvedUrl("DownloadsPage.qml"))
                }
            }

            // --- Uninstalling a Steam game (stage 4.7) ---
            Label {
                visible: !library.isOwn(page.appId)
                text: i18n.tr("Uninstall")
                textSize: Label.Large
            }

            Label {
                width: parent.width
                visible: !library.isOwn(page.appId)
                wrapMode: Text.Wrap
                color: theme.palette.normal.backgroundSecondaryText
                text: i18n.tr("%1 MB on the phone. It stays in your Steam library, to install again later.").arg(steamGames.installedMb(page.appId))
            }

            Button {
                visible: !library.isOwn(page.appId) && !page.confirmUninstall
                text: i18n.tr("Uninstall...")
                color: theme.palette.normal.negative
                enabled: library.runningGame !== page.appId && steamGames.task.appId === undefined
                onClicked: page.confirmUninstall = true
            }

            Column {
                width: parent.width
                spacing: units.gu(1.5)
                visible: page.confirmUninstall

                Row {
                    spacing: units.gu(1.5)

                    CheckBox {
                        id: deleteData
                    }

                    Label {
                        width: column.width - units.gu(5)
                        anchors.verticalCenter: parent.verticalCenter
                        wrapMode: Text.Wrap
                        text: page.linuxGame
                              ? i18n.tr("Also delete its folder in Steam's compatdata (UTDeck's settings for it, and a Windows folder if it once ran as a Windows game) and the files the game left in its install folder (Steam keeps both otherwise)")
                              : i18n.tr("Also delete its Windows folder, with any saved games not in Steam Cloud, and the files the game left in its install folder (Steam keeps both otherwise)")
                    }
                }

                Label {
                    width: parent.width
                    wrapMode: Text.Wrap
                    text: i18n.tr("Steam then asks once more, on the \"Steam is asking\" page: tap Uninstall there.")
                }

                Row {
                    spacing: units.gu(1.5)

                    Button {
                        text: i18n.tr("Uninstall")
                        color: theme.palette.normal.negative
                        onClicked: {
                            // On to the Downloads page, which follows the uninstall (Steam's question
                            // comes over it).
                            if (steamGames.uninstall(page.appId, page.title, deleteData.checked)) {
                                const stack = page.pageStack
                                stack.pop()
                                stack.push(Qt.resolvedUrl("DownloadsPage.qml"))
                            }
                        }
                    }

                    Button {
                        text: i18n.tr("Cancel")
                        onClicked: {
                            deleteData.checked = false
                            page.confirmUninstall = false
                        }
                    }
                }
            }

            // --- The last run ---
            Label {
                text: i18n.tr("The last run")
                textSize: Label.Large
            }

            Button {
                text: page.showLog ? i18n.tr("Hide the log") : i18n.tr("Show the last run")
                onClicked: {
                    page.run = gameSettings.lastRun(page.appId)
                    page.showLog = !page.showLog
                }
            }

            Label {
                width: parent.width
                visible: page.showLog
                wrapMode: Text.Wrap
                text: page.run.summary ? page.run.summary : i18n.tr("The game has not run yet.")
            }

            TextArea {
                width: parent.width
                height: units.gu(40)
                visible: page.showLog && !!page.run.log
                readOnly: true
                text: page.run.log || ""
                font.family: "Ubuntu Mono"
                font.pixelSize: units.gu(1.4)
            }

            Label {
                visible: page.showLog && !!page.run.compat
                text: i18n.tr("Steam's start of the game (%1)").arg(page.run.compatName || "utdeck-compat.log")
            }

            TextArea {
                width: parent.width
                height: units.gu(25)
                visible: page.showLog && !!page.run.compat
                readOnly: true
                text: page.run.compat || ""
                font.family: "Ubuntu Mono"
                font.pixelSize: units.gu(1.4)
            }
        }
    }

    // The switches' states, kept apart from the delegates (a Repeater's items are not addressable by
    // id); set by apply().
    QtObject {
        id: switches

        property bool boost
        property bool pause
        property bool awake
        property bool x87
        property bool fill
        property bool fexStats
        property bool touch
        property bool trackpad
    }
}
