"""Load the real Panel.qml twice (two monitors) in an isolated offscreen shell
on the selected Omarchy shell and run named scenarios through it: IPC through `qs ipc`, the
lazy popup body, the Settings page and its account editor, the keys after the
editor closes on a focused field and after the popup closes on Settings and
opens again (real Esc), saves (inline and a failed `omarchy bar set`
with Retry), a failed paste in the editor and the error of a Save or Remove
after it, with Retry only beside a failed save (in Norwegian), the closed
modes, settings dropdown picks the queue refuses (no bar entry), the status
heading, clicks and keys, launches (failed, refused, timed
out), the window tracker (a title that keeps changing; only the windows of
configured accounts are read, from a test model of windows), the bar count,
the account order at equal counts, plain-text rendering of page-controlled
text, status colours (the launch error, the unread count and the running
marker read at 4.5:1 on what they are drawn on, at rest and under the
cursor, in a dark theme with a dim red and a light theme) and
preview/Preview.qml's editor state, walked as the kit's render harness does.

  python3 tests/runtime.py

The kit selects the configured test shell or the installed release.

Uses foamy-kit's preview harness (FOAMY_KIT, default ~/GitHub/Personal/foamy-kit):
temp HOME/XDG dirs, no Wayland/Hyprland variables, no host scripts run. The
status colours scenario switches themes by writing the theme file in that
temp HOME (it refuses any other path) and writes the saved text back. The
`omarchy` and `omarchy-shell` CLIs are stubs that log their arguments and fail
one call when a scenario asks for it; the Teams client is a stub that logs its
arguments; a paste reads the kit's wl-paste stand-in (hostenv.clipboard_fakes).
"""

import os
import sys
from pathlib import Path

plugin = Path(__file__).resolve().parents[1]
kit = Path(os.environ.get("FOAMY_KIT", Path.home() / "GitHub/Personal/foamy-kit"))
sys.path.insert(0, str(kit / "preview"))
import harness  # noqa: E402

SHELL = r"""import QtQuick
import QtTest
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import qs.Commons
import qs.Commons as Commons
import qs.Ui
import "harness"
import "plugin" as Plugin
import "plugin/kit" as Kit

ShellRoot {
  id: shell
  property int step: 0
  property string scenario: ""
  property var calls: []
  property bool inline: true
  function fail(message) { console.log("FOAMY FAIL " + (scenario ? scenario + ": " : "") + message); Qt.quit() }
  // The objectNames of the items under `item` that draw the keys' cursor
  // (FoamyCursor.byKeys): a cursor surface with its 1 px accent border, a kit
  // action (the band's Settings: "settings") with its border.
  function keysBorders(item) {
    var found = []
    ;(function walk(node) {
      var surface = node.borderSpec !== undefined && node.byKeys && node.borderTop > 0 && Qt.colorEqual(node.borderSpec.color, node.accent)
      var action = node.cursorByKeys !== undefined && node.border !== undefined && node.border.width > 0
      if (node.hasCursor !== undefined && node.visible && node.hasCursor && (surface || action))
        found.push(node.objectName || (node.settings === true ? "settings" : "?"))
      for (var i = 0; i < node.children.length; i++) walk(node.children[i])
    })(item)
    return found
  }
  function check(condition, message) { if (!condition) fail(message); return condition }

  FloatingWindow {
    id: window
    implicitWidth: 1920; implicitHeight: 1080
    ScreenSim { id: sim }
    Plugin.Panel { id: one; x: 1400; y: 4; width: 30; height: 26 }
    Plugin.Panel { id: two; x: 1440; y: 4; width: 30; height: 26 }
  }
  Component { id: barPanel; Plugin.Panel { } }
  // Two handlers on one target on purpose: run() requires Quickshell's
  // conflict warning for them, so a reworded warning fails the run instead
  // of hiding a second foamy.teams handler.
  IpcHandler { target: "foamy-teams-probe"; function ping(): void {} }
  IpcHandler { target: "foamy-teams-probe"; function ping(): void {} }

  // preview/Preview.qml's own bar, so its open popup never takes one of the panels' places.
  MockBar { id: previewBar }
  property var preview: null

  MockBar {
    id: bar
    shell: QtObject {
      function updateEntryInline(id, settings) {
        shell.calls = shell.calls.concat([{ id: id, settings: JSON.parse(JSON.stringify(settings)) }])
        return shell.inline
      }
    }
  }

  readonly property var work: ({ id: "work", name: "Work", appId: "teams-work", enabled: true, browser: "omarchy-launch-webapp", profile: "", url: "https://teams.microsoft.com", command: [] })
  readonly property var home: ({ id: "home", name: "Home", appId: "teams-home", enabled: true, browser: "omarchy-launch-webapp", profile: "", url: "https://teams.microsoft.com", command: [] })
  readonly property var accounts: [work]
  function account(base, changes) { return Object.assign({}, base, changes || {}) }
  // Windows of the "equal counts" accounts tie0..tie7: one unread each, two
  // for the account at index `higher`; activating one records its account in
  // `picked`.
  property string picked: ""
  function tieToplevel(id) { return { activate: function() { shell.picked = id } } }
  function tieWindows(higher) {
    var windows = []
    for (var i = 0; i < 8; i++)
      windows.push(teamsWindow("teams-tie" + i, "(" + (i === higher ? 2 : 1) + ") Chat | Microsoft Teams", tieToplevel("tie" + i)))
    return windows
  }
  function teamsWindow(appId, title, toplevel) { return { appId: appId, title: title, activated: false, toplevel: toplevel || null } }

  Component.onCompleted: {
    for (var p of [one, two]) { p.bar = bar; p.moduleName = "foamy.teams"; p.settings = { accounts: shell.accounts, showCount: true } }
    shell.next()
  }

  FoamyWait { id: wait }
  // Keys as a user types them, to the window that has the keys.
  TestEvent { id: ev }

  // Each step acts, then waits for the state it expects instead of a fixed
  // tick, so a loaded machine only makes the run slower, never wrong.
  function next() {
    var run = shell.steps[shell.step++]
    if (run) Qt.callLater(run)
  }
  // Waits up to `ms` for `condition`; on timeout fails with `message` plus detail().
  function expect(condition, ms, message, detail) {
    wait.waitFor(condition, ms, function(ok) {
      if (shell.check(ok, message + (detail ? ": " + detail() : ""))) shell.next()
    })
  }

  // Every scenario starts here, so none depends on what an earlier one left.
  // The mock host never writes a save back to the panel, so saved values stay
  // pending in the queue: showing the panel what was saved settles them
  // before the scenario's own settings replace everything. Window lists are
  // assigned after every settings change, because a new account list makes
  // the leader read the real (empty, offscreen) window list again.
  function reset(name, settings) {
    scenario = name
    calls = []
    inline = true
    bar.position = "top"
    Plugin.TeamsService.toplevelModel = ToplevelManager.toplevels
    Plugin.TeamsService.matched = []
    Plugin.TeamsService.launchError = ""
    Plugin.TeamsService.launchTimeout.interval = 15000
    if (!check(Plugin.TeamsService.launchingId === "" && !one.saving && !two.saving, "the scenario before left a launch or a save running")) return false
    for (var p of [one, two]) {
      p.closeSettings()
      p.close()
      p.settings = Object.assign({}, p.prefs.storedSettings, p.prefs.pending)
      p.settings = JSON.parse(JSON.stringify(settings))
    }
    Plugin.TeamsService.windows = []
    for (var w of [fakeWindow, fakeHome]) { w.activations = 0; w.activated = false; w.title = "(1) Chat | Microsoft Teams" }
    published = 0
    publishedDuringChurn = -1
    launchFailures = 0
    clientBase = clientLog().length
    cliBase = cliLog().length
    return true
  }
  property int launchFailures: 0
  Connections {
    target: Plugin.TeamsService
    function onLaunchFailed() { shell.launchFailures++ }
  }
  // Play the host: show the panel the entry its last save wrote.
  function reflect(panel) { panel.settings = shell.calls[shell.calls.length - 1].settings }
  function page() { return find(one.popup.bodyItem, "teamsSettings") }
  function savedIds() { return shell.calls[shell.calls.length - 1].settings.accounts.map(function(a) { return a.id }) }

  // `qs ipc call foamy.teams <fn>` against this shell, as a user or a key
  // binding would call it.
  property int ipcExit: -1
  property var ipcBar: null
  Process { id: ipc; onExited: function(code) { shell.ipcExit = code } }
  function ipcCall(fn) {
    shell.ipcExit = -1
    ipc.command = ["qs", "ipc", "-i", Quickshell.instanceId, "call", "foamy.teams", fn]
    ipc.running = true
  }
  function ipcStep(fn, condition, message) {
    return function() {
      ipcCall(fn)
      wait.waitFor(function() { return shell.ipcExit !== -1 && (shell.ipcExit !== 0 || condition()) }, 10000, function(ok) {
        if (check(ok && shell.ipcExit === 0, message + ": exit " + shell.ipcExit + ", opened " + [one.opened, two.opened] + ", on Settings " + [one.editingSettings, two.editingSettings])) next()
      })
    }
  }

  readonly property var steps: [
    // --- start: the first open; must run first ---------------------------
    function() {
      if (!reset("start", { accounts: shell.accounts, showCount: true })) return
      if (!check(JSON.stringify(Plugin.TeamsService.trackedAppIds) === '["teams-work"]', "tracker follows configured ids: " + JSON.stringify(Plugin.TeamsService.trackedAppIds))) return
      if (!check(one.popup && one.popup.bodyItem === null, "body not built before first open")) return
      if (!check(Plugin.TeamsService.candidatesWanted === false, "no picker list while closed")) return
      if (!check(one.visible && shell.find(one, "teamsButton").dimmed, "closed accounts default to a clickable dim icon")) return
      shell.find(one, "teamsButton").triggerPress(Qt.LeftButton)
      expect(function() { return one.popup.bodyItem !== null && one.opened }, 5000, "a left click opens the popup and builds its body")
    },

    // --- ipc: one leader answers the documented functions ----------------
    function() {
      if (!reset("ipc", { accounts: shell.accounts })) return
      next()
    },
    ipcStep("open", function() { return one.opened !== two.opened }, "open opens exactly one bar's popup"),
    function() {
      shell.ipcBar = one.opened ? one : two
      if (!check(!shell.ipcBar.editingSettings, "open shows the account list, not Settings")) return
      next()
    },
    ipcStep("settings", function() { return shell.ipcBar.opened && shell.ipcBar.editingSettings && one.opened !== two.opened }, "settings turns the same popup to Settings"),
    ipcStep("close", function() { return !one.opened && !two.opened }, "close closes the popup"),
    ipcStep("settings", function() { return one.opened !== two.opened && (one.opened ? one : two).editingSettings }, "settings opens one closed popup on Settings"),
    ipcStep("toggle", function() { return !one.opened && !two.opened }, "toggle closes the open popup"),

    // --- settings page: dropdowns and the window picker -------------------
    function() {
      if (!reset("settings page", { accounts: shell.accounts, showCount: true })) return
      one.open()
      one.openSettings()
      expect(function() { return Plugin.TeamsService.candidatesWanted && one.editingSettings && shell.find(one.popup.bodyItem, "defaultAccount") !== null }, 5000, "picker list while Settings is open")
    },
    function() {
      // Dropdowns stay bound after a pick (kit 0.2.0 no longer assigns value).
      // select() picks as the dropdown's list does.
      var pick = shell.find(one.popup.bodyItem, "defaultAccount")
      if (!check(pick.compact, "middle-click account uses the settings row form")) return
      pick.select("work")
      if (!check(pick.value === "work", "middle-click dropdown follows the saved value, got " + pick.value)) return
      if (!check(shell.calls.length === 1 && shell.calls[0].settings.defaultAccount === "work", "the pick saves the middle-click account: " + JSON.stringify(shell.calls))) return
      one.popup.bodyItem.editAccount(shell.work)
      expect(function() { return shell.find(one.popup.bodyItem, "appIdPicker").visible }, 5000, "the account editor opens")
    },
    function() {
      var picker = shell.find(one.popup.bodyItem, "appIdPicker")
      picker.select("teams-other")
      if (!check(picker.value === "teams-other", "picker shows the chosen window, got " + picker.value)) return
      one.popup.bodyItem.editAccount(shell.work)   // reopen the editor: draft resets
      if (!check(picker.value === "teams-work", "picker follows the draft after reopening, got " + picker.value)) return
      page().leaveEditor()
      next()
    },

    function() {
      Plugin.TeamsService.toplevelModel = toplevels
      toplevels.values = [fakeOther]
      shell.pickerPublications = 0
      fakeOther.title = "unrelated title"
      fakeOther.title = "another unrelated title"
      fakeOther.title = "Chat | Microsoft Teams"
      expect(function() { return shell.pickerPublications > 0 }, 2000, "a window becoming a Teams chat updates the picker")
    },
    function() {
      if (!check(shell.pickerPublications === 1, "only the changed picker options were published: " + shell.pickerPublications)) return
      next()
    },

    // --- saves: two quick inline saves while the entry is stale -----------
    function() {
      if (!reset("saves", { accounts: shell.accounts, showCount: true })) return
      // The shell entry does not update yet; the second save must carry the first.
      one.savePreference("showCount", false)
      one.savePreference("showContext", true)
      if (!check(shell.calls.length === 2, "two inline saves, got " + shell.calls.length)) return
      if (!check(shell.calls[1].settings.showCount === false && shell.calls[1].settings.showContext === true, "second inline save keeps the first: " + JSON.stringify(shell.calls[1].settings))) return
      if (!check(shell.calls[1].settings.accounts.length === 1, "inline save keeps accounts")) return
      next()
    },

    // --- failed save: the CLI fails once, Settings offers Retry -----------
    function() {
      if (!reset("failed save", { accounts: shell.accounts, showCount: true })) return
      one.open()
      one.openSettings()
      expect(function() { return one.editingSettings && shell.page() !== null }, 5000, "Settings opens")
    },
    function() {
      shell.inline = false
      // The stub fails the next CLI call, then removes the marker.
      shell.failNextCli()
      one.savePreference("showCount", false)
      if (!check(one.saving, "the save runs through the CLI")) return
      expect(function() { return !one.saving }, 18000, "the failed CLI save ends")
    },
    function() {
      var page = shell.page()
      if (!check(page.error === one.tr("Couldn't save the setting.") && page.retryable === true, "Settings shows the failed save with Retry: " + JSON.stringify([page.error, page.retryable]))) return
      if (!check(one.preference("showCount") === true, "the stored value shows again after the failure")) return
      page.retry()
      expect(function() { return !one.saving && page.error === "" }, 18000, "Retry saves", function() { return JSON.stringify([one.saving, page.error]) })
    },
    function() {
      if (!check(one.preference("showCount") === false, "the retried value shows")) return
      var lines = shell.cliLog().slice(shell.cliBase)
      if (!check(lines.length === 2, "the save ran twice through the CLI: " + JSON.stringify(lines))) return
      shell.inline = true
      next()
    },

    // --- failed account save: Retry after another monitor saved a rename ---
    function() {
      if (!reset("account retry conflict", { accounts: [shell.work, shell.home] })) return
      one.openSettings()
      expect(function() { return one.editingSettings && shell.page() !== null }, 5000, "Settings opens")
    },
    function() {
      var page = shell.page()
      // Monitor two sees the saved reorder before monitor one gets the update.
      page.move(0, 1)
      shell.reflect(two)
      page.edit(one.definitions[0])
      shell.inline = false
      shell.failNextCli()
      shell.findButton(page, one.tr("Remove")).clicked()
      expect(function() { return !one.saving && shell.findButton(page, one.tr("Retry")) !== null }, 18000, "failed removal offers Retry")
    },
    function() {
      shell.inline = true
      two.savePreference("accounts", [two.definitions[0], shell.account(two.definitions[1], { name: "Work elsewhere" })])
      shell.reflect(two)
      shell.reflect(one)
      var writes = shell.calls.length, page = shell.page()
      if (!check(one.definitions.find(function(a) { return a.id === "work" }).name === "Work elsewhere",
                 "the reopened editor can read the other monitor's rename before Retry")) return
      shell.findButton(page, one.tr("Retry")).clicked()
      if (!check(shell.calls.length === writes, "Retry must not write the old list over the second monitor's rename")) return
      if (!check(page.error === one.tr("Settings changed elsewhere. Reopen the account editor.") && !page.retryable,
                 "the stale removal explains how to recover and cannot be retried again")) return
      page.leaveEditor()
      page.edit(one.definitions[0])
      shell.findButton(page, one.tr("Remove")).clicked()
      if (!check(shell.calls.length === writes + 1 && JSON.stringify(shell.savedIds()) === '["work"]' &&
                 shell.calls[writes].settings.accounts[0].name === "Work elsewhere", "reopening permits removal and keeps the other monitor's rename")) return
      next()
    },

    // A reflection of our reorder followed by another monitor's reversal
    // can return to the original stored list before the failed save rolls back.
    function() {
      if (!reset("account retry after reorder reversal", { accounts: [shell.work, shell.home] })) return
      one.openSettings()
      expect(function() { return one.editingSettings && shell.page() !== null }, 5000, "Settings opens")
    },
    function() {
      var page = shell.page()
      page.move(0, 1)
      var reordered = shell.calls[shell.calls.length - 1].settings
      two.settings = reordered
      page.edit(one.definitions[0])
      shell.inline = false
      shell.failNextCli()
      shell.findButton(page, one.tr("Remove")).clicked()
      one.settings = reordered
      shell.inline = true
      two.savePreference("accounts", [shell.work, shell.home])
      shell.reflect(one)
      shell.reflect(two)
      expect(function() { return !one.saving && shell.findButton(page, one.tr("Retry")) !== null }, 18000, "failed removal settles after the second reorder")
    },
    function() {
      var writes = shell.calls.length, page = shell.page()
      page.leaveEditor()
      page.edit(one.definitions.find(function(account) { return account.id === "work" }))
      page.change("name", "Work updated")
      page.saveAccount()
      if (!check(shell.calls.length === writes + 1 && JSON.stringify(shell.savedIds()) === '["work","home"]'
                 && shell.calls[writes].settings.accounts[0].name === "Work updated",
                 "a reopened editor preserves the other monitor's order after rollback")) return
      next()
    },

    // A successful preference save can clear Retry while the account rollback is still visible.
    function() {
      if (!reset("account rollback after unrelated save", { accounts: [shell.work, shell.home] })) return
      one.openSettings()
      expect(function() { return one.editingSettings && shell.page() !== null }, 5000, "Settings opens")
    },
    function() {
      var page = shell.page()
      page.move(0, 1)
      shell.reflect(two)
      page.edit(one.definitions[0])
      shell.inline = false
      shell.failNextCli()
      shell.findButton(page, one.tr("Remove")).clicked()
      expect(function() { return !one.saving && page.retryable }, 18000, "account removal fails")
    },
    function() {
      var page = shell.page()
      shell.inline = true
      one.savePreference("showContext", true)
      two.savePreference("accounts", [shell.home, shell.account(shell.work, { name: "Work elsewhere" })])
      shell.reflect(one)
      page.leaveEditor()
      page.edit(one.definitions.find(function(account) { return account.id === "home" }))
      page.change("name", "Home updated")
      page.saveAccount()
      var list = shell.calls[shell.calls.length - 1].settings.accounts
      if (!check(list[0].name === "Home updated" && list[1].name === "Work elsewhere",
                 "an unrelated save before a later host rename keeps both account edits")) return
      next()
    },

    // --- closed mode: Dim and Hide ----------------------------------------
    function() {
      if (!reset("closed mode", { accounts: shell.accounts, showCount: true })) return
      one.open()
      one.openSettings()
      expect(function() { return one.editingSettings && shell.find(one.popup.bodyItem, "closedMode") !== null }, 5000, "Settings opens")
    },
    function() {
      var mode = shell.find(one.popup.bodyItem, "closedMode")
      if (!check(mode.visible && mode.value === "mute", "closed mode defaults to Dim")) return
      mode.select("hide")
      if (!check(mode.value === "hide" && one.preference("hideWhenClosed"), "Hide saves the existing preference")) return
      shell.reflect(one)
      if (!check(one.visible, "open settings stay reachable in Hide mode")) return
      one.closeSettings(); one.close()
      expect(function() { return !one.visible }, 5000, "Hide removes the closed widget")
    },
    function() {
      // A running but unfocused window must restore the icon in either mode.
      Plugin.TeamsService.windows = [shell.teamsWindow("teams-work", "(3) Chat | Microsoft Teams")]
      var button = shell.find(one, "teamsButton"), count = shell.find(one, "unreadCount")
      expect(function() { return one.visible && !button.dimmed && button.active && count.visible && count.text === "3" }, 5000, "unfocused running account restores the normal unread icon",
             function() { return JSON.stringify([one.visible, button.dimmed, button.active, count.visible, count.text]) })
    },
    function() {
      Plugin.TeamsService.windows = []
      expect(function() { return !one.visible && shell.find(one, "teamsButton").dimmed && one.summary.totalUnread === 0 }, 5000, "closing the last window clears unread and hides")
    },
    function() {
      one.openSettings()
      expect(function() { return one.visible && one.editingSettings }, 5000, "hidden widget remains reachable through settings")
    },
    function() {
      var mode = shell.find(one.popup.bodyItem, "closedMode")
      mode.select("mute")
      if (!check(mode.value === "mute" && !one.preference("hideWhenClosed"), "Dim selection stays bound to saved preference")) return
      shell.reflect(one)
      one.closeSettings(); one.close()
      expect(function() { return !one.opened && one.visible && shell.find(one, "teamsButton").dimmed }, 5000, "Dim keeps closed widget visible")
    },
    function() {
      // Invalid stored configuration must not hide the only repair path.
      two.settings = { accounts: [null], hideWhenClosed: true }
      if (!check(two.visible && two.configurationError !== "", "invalid configuration remains reachable")) return
      two.settings = { accounts: [], hideWhenClosed: true }
      if (!check(two.visible, "initial setup remains reachable")) return
      next()
    },

    // --- refused picks: a dropdown shows the saved choice again at once ---
    function() {
      if (!reset("refused picks", { accounts: [shell.work, shell.home], defaultAccount: "work" })) return
      one.open()
      one.openSettings()
      expect(function() { return one.editingSettings && shell.find(one.popup.bodyItem, "closedMode") !== null }, 5000, "Settings opens")
    },
    function() {
      // The host's moduleName is "" while the widget's bar entry is gone,
      // and the queue then refuses every save at once. Each settings
      // dropdown must show the saved choice beside the error, not the
      // refused pick for its 10 s pick hold.
      var page = shell.page()
      one.moduleName = ""
      for (var row of [["closedMode", "hide", "mute"], ["defaultAccount", "home", "work"]]) {
        var choice = shell.find(one.popup.bodyItem, row[0])
        choice.select(row[1])
        if (!check(choice.shownValue === row[2] && page.error === one.tr("Settings can't be saved: this widget has no bar entry.") && shell.calls.length === 0,
                   row[0] + ": a refused pick of " + row[1] + " shows the saved " + row[2] + " again at once: " + JSON.stringify([choice.shownValue, page.error, shell.calls.length]))) return
      }
      // With the entry back, the next pick saves and the error goes.
      one.moduleName = "foamy.teams"
      var mode = shell.find(one.popup.bodyItem, "closedMode")
      mode.select("hide")
      if (!check(mode.shownValue === "hide" && page.error === "" && shell.calls.length === 1, "with the bar entry back, the pick saves: " + JSON.stringify([mode.shownValue, page.error, shell.calls.length]))) return
      next()
    },

    // --- status: the heading, the tooltip and the empty states ------------
    function() {
      if (!reset("status", { accounts: [] })) return
      one.open()
      expect(function() { return one.opened && one.popup.bodyItem !== null }, 5000, "the popup opens")
    },
    function() {
      var off = shell.account(shell.work, { enabled: false })
      var rows = [
        [{ accounts: [] }, [], "No accounts configured"],
        [{ accounts: [off] }, [], "All accounts are disabled"],
        [{ accounts: [shell.work] }, [], "Teams is not running"],
        [{ accounts: [shell.work] }, [shell.teamsWindow("teams-work", "(3) Chat | Microsoft Teams")], "3 unread messages"],
        [{ accounts: [shell.work] }, [shell.teamsWindow("teams-work", "(1) Chat | Microsoft Teams")], "1 unread message"],
        [{ accounts: [shell.work] }, [shell.teamsWindow("teams-work", "Chat | Microsoft Teams")], "All read"],
        [{ accounts: [shell.work] }, [shell.teamsWindow("teams-work", "Sign in | Microsoft Teams")], "Microsoft Teams"],
        [{ accounts: [shell.work, shell.home] }, [shell.teamsWindow("teams-work", "Chat | Microsoft Teams")], "All read"]
      ]
      for (var row of rows) {
        one.settings = row[0]
        Plugin.TeamsService.windows = row[1]
        if (!check(one.heading === row[2], "heading for " + JSON.stringify([row[0].accounts.map(function(a) { return a.id + (a.enabled ? "" : " off") }), row[1].map(function(w) { return w.title })]) + ": " + one.heading)) return
      }
      var tooltip = shell.find(one, "teamsButton").tooltipText
      if (!check(tooltip === "Microsoft Teams · All read", "the bar tooltip carries the heading: " + tooltip)) return
      var body = one.popup.bodyItem
      one.settings = { accounts: [] }
      Plugin.TeamsService.windows = []
      if (!check(shell.findText(body, "Add your Teams accounts in Settings") !== null, "no accounts: the popup points at Settings")) return
      one.settings = { accounts: [off] }
      Plugin.TeamsService.windows = []
      if (!check(shell.findText(body, "Enable an account in Settings") !== null, "all disabled: the popup says how to enable one")) return
      one.settings = { accounts: [shell.work], showClosed: false }
      Plugin.TeamsService.windows = []
      if (!check(shell.findText(body, "No visible accounts\nShow closed accounts in Settings") !== null, "closed rows hidden: the popup says why it is empty")) return
      next()
    },

    // --- focus, clicks and keys -------------------------------------------
    function() {
      if (!reset("focus, clicks and keys", { accounts: [shell.work, shell.home], defaultAccount: "home" })) return
      Plugin.TeamsService.windows = [shell.teamsWindow("teams-work", "Chat | Microsoft Teams", fakeWindow), shell.teamsWindow("teams-home", "Chat | Microsoft Teams", fakeHome)]
      one.open()
      expect(function() { return one.opened && one.accounts[0].running && shell.find(one.popup.bodyItem, "account:work") !== null }, 5000, "the popup opens on a running account")
    },
    function() {
      // A click on a running account's row focuses its window; nothing launches.
      shell.find(one.popup.bodyItem, "account:work").clicked()
      if (!check(fakeWindow.activations === 1 && fakeHome.activations === 0 && !one.opened && one.launchingId === "" && one.launchError === "", "a row click activates the window and closes the popup: " + JSON.stringify([fakeWindow.activations, fakeHome.activations, one.opened, one.launchingId]))) return
      shell.find(one, "teamsButton").triggerPress(Qt.MiddleButton)
      if (!check(fakeHome.activations === 1 && fakeWindow.activations === 1 && !one.opened, "middle-click focuses the default account and opens no popup: " + JSON.stringify([fakeWindow.activations, fakeHome.activations, one.opened]))) return
      shell.find(one, "teamsButton").triggerPress(Qt.RightButton)
      expect(function() { return one.opened && one.editingSettings }, 5000, "right-click opens Settings")
    },
    function() {
      one.closeSettings(); one.close()
      one.open()
      expect(function() { return one.opened && one.popup.bodyItem !== null }, 5000, "the popup opens again")
    },
    function() {
      var view = one.popup.bodyItem
      // A key puts the keys' border on the row with the cursor only, and the
      // pointer takes it away.
      view.moveRequested(0, 1)
      if (!check(shell.keysBorders(view).join() === "account:work", "↓: the keys' border on the first account (" + shell.keysBorders(view) + ")")) return
      var home = shell.find(view, "account:home")
      ev.mouseMove(home, home.width / 2, home.height / 2, -1, Qt.NoButton, Qt.NoModifier)
      if (!check(home.hasCursor && shell.keysBorders(view).length === 0, "the pointer on the second account: the cursor there, no keys' border (" + shell.keysBorders(view) + ")")) return
      // The pointer off the rows, the cursor back on the first by the keys.
      ev.mouseMove(view, 4, 4, -1, Qt.NoButton, Qt.NoModifier)
      view.moveRequested(0, -1)
      view.moveRequested(0, 1)
      if (!check(shell.keysBorders(view).join() === "account:home", "↓ again: the keys' border on the second account (" + shell.keysBorders(view) + ")")) return
      // On to the band's Settings: its button has the keys' border; back on the account.
      view.moveRequested(0, 1)
      if (!check(shell.keysBorders(view).join() === "settings", "↓ onto Settings: the keys' border on the band's button (" + shell.keysBorders(view) + ")")) return
      view.moveRequested(0, -1)
      view.forceActiveFocus()
      ev.keyClick(Qt.Key_Return, Qt.NoModifier, -1)
      if (!check(fakeHome.activations === 2 && fakeWindow.activations === 1 && !one.opened, "the keys move to the second account and focus it: " + JSON.stringify([fakeWindow.activations, fakeHome.activations, one.opened]))) return
      one.open()
      expect(function() { return one.opened }, 5000, "the popup opens again after Enter")
    },
    function() {
      var view = one.popup.bodyItem
      // Closed by Enter with the keys' border on an account: opened again, none.
      if (!check(shell.keysBorders(view).length === 0, "opened again: no keys' border (" + shell.keysBorders(view) + ")")) return
      // The keys come back to the row the pointer rests in: a move inside it takes the cursor back.
      var home = shell.find(view, "account:home")
      ev.mouseMove(home, home.width / 2, home.height / 2, -1, Qt.NoButton, Qt.NoModifier)
      view.moveRequested(0, -1)
      view.moveRequested(0, 1)
      if (!check(shell.keysBorders(view).join() === "account:home", "the keys back on the account under the pointer: their border (" + shell.keysBorders(view) + ")")) return
      ev.mouseMove(home, home.width / 2 + 3, home.height / 2, -1, Qt.NoButton, Qt.NoModifier)
      if (!check(home.hasCursor && shell.keysBorders(view).length === 0, "a pointer move inside the account: no keys' border (" + shell.keysBorders(view) + ")")) return
      // The keys to the other account, then a click where the pointer rests: the cursor follows the click.
      view.moveRequested(0, -1)
      ev.mouseClick(home, home.width / 2 + 3, home.height / 2, Qt.LeftButton, Qt.NoModifier, -1)
      // The body lives on while closed: the rows keep what they draw.
      if (!check(home.hasCursor && !home.byKeys && fakeHome.activations === 3 && !one.opened,
                 "a click without a move: the cursor on the clicked account, the pointer's (" + JSON.stringify([home.hasCursor, home.byKeys, fakeHome.activations, one.opened]) + ")")) return
      ev.mouseMove(view, 4, 4, -1, Qt.NoButton, Qt.NoModifier)
      one.open()
      expect(function() { return one.opened }, 5000, "the popup opens for the shortcut keys")
    },
    function() {
      var view = one.popup.bodyItem
      view.textKey("s", Qt.ControlModifier)
      if (!check(!one.editingSettings, "Ctrl+S is not the Settings shortcut")) return
      view.textKey("s", Qt.NoModifier)
      if (!check(one.editingSettings, "S opens Settings")) return
      one.closeSettings()
      view.closeRequested()
      if (!check(!one.opened, "Escape on the account list closes the popup")) return
      next()
    },

    // --- launch: failure, refused launches, the window ends it ------------
    function() {
      // A launcher that cannot start the client reports it (exit 127), never success.
      if (!reset("launch", { accounts: [shell.account(shell.work, { command: ["foamy-teams-no-such-client"] })] })) return
      two.openAccount(two.accounts[0])
      if (!check(two.launchingId === "work", "launch starts, got " + two.launchingId)) return
      // Up to 9 s: the exit-127 error, well before the 15 s no-window timeout.
      expect(function() { return two.launchingId === "" }, 9000, "failed launch ends before the no-window timeout")
    },
    function() {
      if (!check(two.launchError === two.tr("Could not launch the account. Check its browser or launch arguments.") && two.opened && !one.opened, "failed launch opens its own bar's popup with the error: " + JSON.stringify([two.launchError, two.opened, one.opened]))) return
      two.close()
      // Launch state is once per shell: a launch from one bar shows on the
      // other, and no bar starts a second client while it runs.
      var work = shell.account(shell.work, { command: ["foamy-teams-fake-client", "work"] })
      var home = shell.account(shell.home, { command: ["foamy-teams-fake-client", "home"] })
      for (var p of [one, two]) p.settings = { accounts: [work, home] }
      Plugin.TeamsService.windows = []
      two.openAccount(two.accounts[0])
      if (!check(two.launchError === "", "the next launch clears the error")) return
      expect(function() { return shell.clientRuns().length === 1 }, 9000, "the fake client starts", function() { return JSON.stringify(shell.clientRuns()) })
    },
    function() {
      if (!check(one.launchingId === "work" && two.launchingId === "work", "both bars show the launch: " + JSON.stringify([one.launchingId, two.launchingId]))) return
      one.openAccount(one.accounts[0])
      one.openAccount(one.accounts[1])
      two.openAccount(two.accounts[1])
      shell.find(one, "teamsButton").triggerPress(Qt.MiddleButton)
      one.open()
      expect(function() { return one.popup.bodyItem !== null && shell.find(one.popup.bodyItem, "account:home") !== null }, 5000, "the other bar's popup lists the accounts")
    },
    function() {
      var other = shell.find(one.popup.bodyItem, "account:home"), busy = shell.find(one.popup.bodyItem, "account:work")
      if (!check(busy.launching && busy.actionText === one.tr("Launching…") && other.blocked === true && !other.enabled, "another closed account shows as unavailable while one launches: " + JSON.stringify([busy.launching, busy.actionText, other.blocked, other.enabled]))) return
      // The window appears: the launch ends on every bar.
      Plugin.TeamsService.windows = [shell.teamsWindow("teams-work", "Chat | Microsoft Teams")]
      expect(function() { return one.launchingId === "" && two.launchingId === "" && !other.blocked && one.launchError === "" }, 5000, "the launch ends when its window appears")
    },
    function() {
      // An allowed launch now starts. A refused attempt that had started a
      // client would have logged its line before this one.
      one.openAccount(one.accounts[1])
      expect(function() { return shell.clientRuns().length >= 2 }, 9000, "the next launch starts its client", function() { return JSON.stringify(shell.clientRuns()) })
    },
    function() {
      if (!check(JSON.stringify(shell.clientRuns()) === '["work","home"]', "no client started while a launch ran: " + JSON.stringify(shell.clientRuns()))) return
      Plugin.TeamsService.windows = [shell.teamsWindow("teams-work", "Chat | Microsoft Teams"), shell.teamsWindow("teams-home", "Chat | Microsoft Teams")]
      expect(function() { return one.launchingId === "" && two.launchingId === "" }, 5000, "the second launch ends when its window appears")
    },

    // --- launch timeout: no window ever appears ---------------------------
    function() {
      if (!reset("launch timeout", { accounts: [shell.account(shell.work, { command: ["foamy-teams-fake-client", "work"] })] })) return
      Plugin.TeamsService.launchTimeout.interval = 200
      two.openAccount(two.accounts[0])
      if (!check(two.launchingId === "work", "launch starts, got " + two.launchingId)) return
      expect(function() { return two.launchingId === "" && two.opened && !Plugin.TeamsService.launcher.running }, 9000, "a launch without a window ends",
             function() { return JSON.stringify([two.launchingId, two.opened, Plugin.TeamsService.launcher.running, two.launchError]) })
    },
    function() {
      if (!check(two.launchError === two.tr("No matching window appeared. Check the account application ID or sign in to Teams.") && !one.opened, "the timed-out launch shows its error on its own bar: " + JSON.stringify([two.launchError, one.opened]))) return
      Plugin.TeamsService.launchTimeout.interval = 15000
      two.openAccount(two.accounts[0])
      if (!check(two.launchingId === "work" && two.launchError === "", "the launch can start again: " + JSON.stringify([two.launchingId, two.launchError]))) return
      Plugin.TeamsService.windows = [shell.teamsWindow("teams-work", "Chat | Microsoft Teams")]
      expect(function() { return one.launchingId === "" && two.launchingId === "" && two.launchError === "" && JSON.stringify(shell.clientRuns()) === '["work","work"]' }, 5000, "the second launch ends when its window appears",
             function() { return JSON.stringify([one.launchingId, two.launchingId, two.launchError, shell.clientRuns()]) })
    },

    // --- launch lifecycle: failed start, hung launcher, edited/removed account
    function() {
      // Quickshell emits no exited() when argv0 cannot be spawned, only
      // running -> false; it must settle at once with the launch error, not
      // wait 15 s for launchTimeout.
      if (!reset("launch lifecycle", { accounts: [shell.work, shell.home] })) return
      Plugin.TeamsService.launchTimeout.interval = 8000
      Plugin.TeamsService.launch("work", "teams-work", ["/nonexistent/foamy-teams-missing-sh"], two)
      expect(function() { return two.launchingId === "" && !Plugin.TeamsService.launcher.running }, 2500, "a failed spawn ends without waiting for launchTimeout",
             function() { return JSON.stringify([two.launchingId, Plugin.TeamsService.launcher.running, two.launchError]) })
    },
    function() {
      if (!check(two.launchError === two.tr("Could not launch the account. Check its browser or launch arguments.") && two.opened && !one.opened && !Plugin.TeamsService.launchTimeout.running && shell.launchFailures === 1,
                 "a failed spawn reports the launch error once and stops the timeout: " + JSON.stringify([two.launchError, two.opened, one.opened, Plugin.TeamsService.launchTimeout.running, shell.launchFailures]))) return
      two.close()
      // A hung launcher stops when launchTimeout settles, and its signal exit
      // does not settle a second time or overwrite the timeout error.
      shell.launchFailures = 0
      Plugin.TeamsService.launchError = ""
      Plugin.TeamsService.launchTimeout.interval = 200
      Plugin.TeamsService.launch("work", "teams-work", ["sleep", "30"], two)
      expect(function() { return two.launchingId === "" && !Plugin.TeamsService.launcher.running }, 3000, "a timed-out launch stops its launcher process",
             function() { return JSON.stringify([two.launchingId, Plugin.TeamsService.launcher.running, two.launchError, shell.launchFailures]) })
    },
    function() {
      if (!check(two.launchError === two.tr("No matching window appeared. Check the account application ID or sign in to Teams.") && shell.launchFailures === 1,
                 "stopping the hung launcher does not emit a second launch failure: " + JSON.stringify([two.launchError, shell.launchFailures]))) return
      two.close()
      // Editing, disabling or removing the launching account during the 15 s
      // window wait cancels launchingId without reporting a failure, while
      // changes to another account or option keep the launch running.
      var work = shell.account(shell.work, { command: ["foamy-teams-fake-client", "work"] })
      var home = shell.account(shell.home, { command: ["foamy-teams-fake-client", "home"] })
      for (var p of [one, two]) p.settings = { accounts: [work, home] }
      Plugin.TeamsService.windows = []
      Plugin.TeamsService.launchTimeout.interval = 15000
      shell.launchFailures = 0
      two.openAccount(two.accounts[0])
      expect(function() { return shell.clientRuns().length === 1 && two.launchingId === "work" }, 5000, "work starts launching")
    },
    function() {
      two.savePreference("showCount", false)
      two.savePreference("accounts", [two.definitions[0], shell.account(two.definitions[1], { name: "Home 2" })])
      if (!check(two.launchingId === "work", "unrelated option or other-account edits keep the launch active: " + two.launchingId)) return
      two.savePreference("accounts", [shell.account(two.definitions[0], { appId: "teams-work-edited" }), two.definitions[1]])
      if (!check(two.launchingId === "" && two.launchError === "" && !Plugin.TeamsService.launchTimeout.running && shell.launchFailures === 0,
                 "editing the launching account cancels launchingId cleanly: " + JSON.stringify([two.launchingId, two.launchError, Plugin.TeamsService.launchTimeout.running, shell.launchFailures]))) return
      two.openAccount(two.accounts[0])
      expect(function() { return shell.clientRuns().length === 2 && two.launchingId === "work" }, 5000, "edited work launches again")
    },
    function() {
      two.savePreference("accounts", [shell.account(two.definitions[0], { enabled: false }), two.definitions[1]])
      if (!check(two.launchingId === "" && two.launchError === "" && shell.launchFailures === 0,
                 "disabling the launching account cancels launchingId cleanly: " + JSON.stringify([two.launchingId, two.launchError, shell.launchFailures]))) return
      two.openAccount(two.accounts[0])
      expect(function() { return shell.clientRuns().length === 3 && two.launchingId === "home" }, 5000, "remaining account launches immediately")
    },
    function() {
      one.savePreference("accounts", [])
      if (!check(two.launchingId === "" && two.launchError === "" && !Plugin.TeamsService.launchTimeout.running && shell.launchFailures === 0,
                 "removing the launching account cancels launchingId cleanly across bars: " + JSON.stringify([two.launchingId, two.launchError, Plugin.TeamsService.launchTimeout.running, shell.launchFailures]))) return
      next()
    },

    // --- tracker: a title that keeps changing -----------------------------
    function() {
      if (!reset("tracker", { accounts: shell.accounts })) return
      // A title that keeps changing faster than the settle window must still
      // publish while it changes, not only after it stops, and not on every change.
      Plugin.TeamsService.matched = [fakeWindow]
      shell.churnStarted = Date.now()
      churn.start()
      expect(function() { return !churn.running }, 10000, "the title churn ends")
    },
    function() {
      // A settle timer may fire up to 5 % early (coarse timers); 0.8 leaves
      // margin while one publish per change (30) still fails.
      var bound = Math.floor(shell.churnElapsed / (Plugin.TeamsService.settleMs * 0.8)) + 1
      if (!check(shell.publishedDuringChurn > 0 && shell.publishedDuringChurn <= bound, "settled updates publish during constant title changes, at most " + bound + " in " + shell.churnElapsed + " ms, got " + shell.publishedDuringChurn)) return
      Plugin.TeamsService.matched = []
      next()
    },

    // --- window filter: only the windows of configured accounts are read ---
    function() {
      if (!reset("window filter", { accounts: shell.accounts })) return
      // The compositor's windows, as a model the tracker reads: a terminal
      // whose title names a private file, and the work and home accounts'.
      Plugin.TeamsService.toplevelModel = toplevels
      toplevels.values = [fakeOther, fakeWindow, fakeHome]
      if (!check(shell.readWindows() === '[["teams-work","(1) Chat | Microsoft Teams"]]', "only the configured account's window is read: " + shell.readWindows())) return
      if (!check(one.accounts.length === 1 && one.accounts[0].running && one.accounts[0].unread === 1, "the work account shows its window's count: " + JSON.stringify(one.accounts))) return
      // Another account list: the windows read follow it.
      for (var p of [one, two]) p.settings = { accounts: [shell.home] }
      if (!check(shell.readWindows() === '[["teams-home","(1) Chat | Microsoft Teams"]]', "the windows read follow the configured accounts: " + shell.readWindows())) return
      // A window whose application ID changes away from the account is no longer read.
      fakeHome.appId = "chromium-other"
      if (!check(shell.readWindows() === "[]", "a window that leaves the account is no longer read: " + shell.readWindows())) return
      fakeHome.appId = "teams-home"
      toplevels.values = []
      next()
    },

    // --- invalid stored list: editing stays blocked -----------------------
    function() {
      // One invalid stored account (a hand edit) makes the list read as empty;
      // the editor must stay blocked so no save can replace the stored list.
      if (!reset("invalid stored list", { accounts: [shell.work, shell.account(shell.home, { url: "http://teams.example" })] })) return
      one.open()
      one.openSettings()
      expect(function() { return one.editingSettings && shell.find(one.popup.bodyItem, "addAccount") !== null }, 5000, "Settings opens on an invalid account list")
    },
    function() {
      var page = shell.page()
      var add = shell.find(one.popup.bodyItem, "addAccount")
      if (!check(one.definitions.length === 0 && !add.enabled, "Add is blocked while a stored account is invalid")) return
      var hint = one.tr("Fix or remove the invalid account in shell.json to edit the account list.")
      if (!check(page.error.indexOf(hint) >= 0 && page.error.indexOf(one.tr("Enter an HTTPS Teams URL.")) >= 0, "the page names the problem and the fix: " + page.error)) return
      // The setup hint would point at the wrong fix.
      if (!check(shell.findText(one.popup.bodyItem, one.tr("Open Teams in a separate browser profile, then select its window here.")) === null, "no setup hint while the stored list is invalid")) return
      // A direct call (keyboard, a stale button) is refused as well.
      page.edit(null)
      if (!check(!page.editing, "the account editor stays closed")) return
      // Other settings still save, and carry the stored accounts over verbatim.
      one.savePreference("showCount", false)
      if (!check(shell.calls.length === 1 && shell.calls[0].settings.accounts.length === 2 && shell.calls[0].settings.accounts[1].url === "http://teams.example", "the stored accounts survive another save: " + JSON.stringify(shell.calls))) return
      // Fixing shell.json unblocks the editor.
      one.settings = { accounts: shell.accounts }
      expect(function() { return add.enabled && page.error === "" }, 5000, "a fixed account list unblocks Add", function() { return add.enabled + " " + JSON.stringify(page.error) })
    },
    function() {
      // A hand-edited "accounts": null reads as no list, like a missing key:
      // the list is empty and editable, and no error is shown.
      var page = shell.page(), add = shell.find(one.popup.bodyItem, "addAccount")
      one.settings = { accounts: null }
      expect(function() { return one.definitions.length === 0 && add.enabled && page.error === "" }, 5000, "a null account list shows no error", function() { return add.enabled + " " + JSON.stringify(page.error) })
    },

    // --- account editor: add, edit, move and remove through the view ------
    function() {
      if (!reset("account editor", { accounts: shell.accounts })) return
      one.open()
      one.openSettings()
      expect(function() { return one.editingSettings && shell.find(one.popup.bodyItem, "addAccount") !== null }, 5000, "Settings opens")
    },
    function() {
      var page = shell.page()
      shell.find(one.popup.bodyItem, "addAccount").clicked()
      if (!check(page.editing && page.adding, "Add opens the editor on a new account")) return
      page.change("name", "Home")
      page.change("appId", "teams-home")
      page.saveAccount()
      if (!check(shell.calls.length === 1, "Save writes the list once: " + JSON.stringify(shell.calls) + " " + page.error)) return
      var saved = shell.calls[0].settings.accounts, added = saved[1]
      if (!check(saved.length === 2 && saved[0].id === "work" && added && added.name === "Home" && added.appId === "teams-home" && added.enabled === true && added.browser === "omarchy-launch-webapp" && added.profile === "" && added.url === "https://teams.microsoft.com" && JSON.stringify(added.command) === "[]" && /^account-\d+$/.test(added.id), "the new account is saved after the others with the defaults: " + JSON.stringify(saved))) return
      if (!check(!page.editing && page.error === "", "the editor closes after the save")) return
      shell.reflect(one)
      // An invalid draft is refused with its message, and nothing is written.
      page.edit(one.definitions[0])
      page.change("url", "http://x")
      page.saveAccount()
      if (!check(page.error === one.tr("Enter an HTTPS Teams URL.") && page.editing && shell.calls.length === 1, "an http URL is refused: " + JSON.stringify([page.error, page.editing, shell.calls.length]))) return
      page.change("url", "https://teams.microsoft.com")
      page.commandDraft = "not json"
      page.saveAccount()
      if (!check(page.error === one.tr("Enter a JSON array of command arguments, or [].") && shell.calls.length === 1, "launch arguments that are not JSON are refused: " + page.error)) return
      page.leaveEditor()
      // Edit keeps the ids and their order.
      page.edit(one.definitions[0])
      page.change("name", "Work 2")
      page.saveAccount()
      if (!check(shell.calls.length === 2 && JSON.stringify(shell.savedIds()) === JSON.stringify(["work", added.id]) && shell.calls[1].settings.accounts[0].name === "Work 2" && !page.editing, "Edit saves the changed account in place: " + JSON.stringify(shell.calls[shell.calls.length - 1]))) return
      shell.reflect(one)
      // Another monitor renamed the account being edited while the editor
      // was open: saving the changed draft would overwrite that rename.
      page.edit(one.definitions[0])
      page.change("name", "Work 3")
      var elsewhere = JSON.parse(JSON.stringify(one.settings))
      elsewhere.accounts[0].name = "Work elsewhere"
      one.settings = elsewhere
      page.saveAccount()
      if (!check(page.error === one.tr("Settings changed elsewhere. Reopen the account editor.") && shell.calls.length === 2, "a save over a list changed elsewhere is refused: " + JSON.stringify([page.error, shell.calls.length]))) return
      shell.findButton(page, one.tr("Cancel")).clicked()
      if (!check(!page.editing, "Cancel button leaves the editor")) return
      // Move, save and remove through the editor's form buttons.
      page.move(0, 1)
      if (!check(shell.calls.length === 3 && JSON.stringify(shell.savedIds()) === JSON.stringify([added.id, "work"]), "Move down writes the other order: " + JSON.stringify(shell.savedIds()))) return
      shell.reflect(one)
      page.edit(one.definitions[1])
      page.change("name", "Work 4")
      shell.findButton(page, one.tr("Save")).clicked()
      if (!check(shell.calls.length === 4 && shell.calls[3].settings.accounts[1].name === "Work 4" && !page.editing, "Save button saves the edited account")) return
      shell.reflect(one)
      page.edit(one.definitions[1])
      shell.findButton(page, one.tr("Remove")).clicked()
      if (!check(shell.calls.length === 5 && JSON.stringify(shell.savedIds()) === JSON.stringify([added.id]) && !page.editing, "Remove button writes the list without the account and closes the editor: " + JSON.stringify([shell.savedIds(), page.editing]))) return
      next()
    },

    // --- editor keys: the keys work after the editor closes on a field ----
    function() {
      if (!reset("editor keys", { accounts: shell.accounts })) return
      one.open()
      one.openSettings()
      expect(function() { return one.editingSettings && shell.find(one.popup.bodyItem, "addAccount") !== null }, 5000, "Settings opens")
    },
    function() {
      shell.find(one.popup.bodyItem, "addAccount").clicked()
      expect(function() { var name = shell.editorFields(shell.page())[0]; return name && name.inputActiveFocus }, 5000, "Add opens the editor with the keys in the name field")
    },
    function() {
      var page = shell.page()
      for (var c of "Home") ev.keyClickChar(c, Qt.NoModifier, -1)
      if (!check(page.draft.name === "Home", "typing goes to the name field: " + JSON.stringify(page.draft.name))) return
      page.change("appId", "teams-home")
      // Saved with the pointer: the name field still has the keys when the
      // editor closes and hides it.
      page.saveAccount()
      if (!check(shell.calls.length === 1 && !page.editing, "Save closes the editor: " + JSON.stringify([shell.calls.length, page.editing, page.error]))) return
      if (!check(page.backTarget.activeFocus, "the keys are on Back again, as when the page opens: " + shell.focusName())) return
      ev.keyClick(Qt.Key_Escape, Qt.NoModifier, -1)
      expect(function() { return one.opened && !one.editingSettings }, 5000, "Esc leaves Settings", shell.focusName)
    },
    function() {
      ev.keyClick(Qt.Key_Escape, Qt.NoModifier, -1)
      expect(function() { return !one.opened }, 5000, "Esc on the account list closes the popup", shell.focusName)
    },
    function() {
      // Settings again, with the keys on its Back, and the popup closes on
      // it. Opened again on the list, the first Esc must close it: were the
      // keys still on the hidden page, Esc would go to its Back instead.
      one.openSettings()
      expect(function() { return one.opened && one.editingSettings && shell.page().backTarget.activeFocus }, 5000, "Settings opens with the keys on Back", shell.focusName)
    },
    function() {
      one.close()
      expect(function() { return !one.opened && !one.editingSettings }, 5000, "the popup closes on Settings")
    },
    function() {
      one.open()
      expect(function() { return one.opened && !one.editingSettings }, 5000, "the popup opens again on the list")
    },
    function() {
      ev.keyClick(Qt.Key_Escape, Qt.NoModifier, -1)
      expect(function() { return !one.opened }, 5000, "Esc closes the popup that closed on Settings and opened again", shell.focusName)
    },

    // --- paste errors: a failed paste says why, in the page's language ----
    function() {
      if (!reset("paste errors", { accounts: shell.accounts })) return
      language.setText("no\n")
      one.open()
      one.openSettings()
      expect(function() { return Kit.FoamyI18n.language === "no" && one.editingSettings && shell.page() !== null }, 5000, "Settings opens in Norwegian")
    },
    function() {
      shell.page().edit(one.definitions[0])
      expect(function() { var name = shell.editorFields(shell.page())[0]; return name && name.text === "Work" && name.inputActiveFocus }, 5000, "the editor opens with the keys in the name field")
    },
    function() {
      // Ctrl+V with a clipboard text over the kit's 16 KiB limit (the kit's
      // wl-paste stand-in): the paste fails and the page says why.
      clipboardMode.setText("large")
      ev.keyClick(Qt.Key_V, Qt.ControlModifier, -1)
      var name = shell.editorFields(shell.page())[0]
      expect(function() { return shell.page().error === Kit.FoamyI18n.t("Clipboard text is too large or contains invalid characters.") }, 10000, "a paste over the limit shows why on the page",
             function() { return JSON.stringify([shell.page().error, name.pasteError, name.text]) })
    },
    function() {
      clipboardMode.setText("normal")
      var page = shell.page(), fields = shell.editorFields(page)
      if (!check(fields.length === 6 && fields[0].text === "Work" && page.draft.name === "Work", "the failed paste leaves the name as it was: " + JSON.stringify([fields.length, fields[0].text, page.draft.name]))) return
      // The next edit clears the message, as it clears the field's paste error.
      ev.keyClickChar("x", Qt.NoModifier, -1)
      if (!check(page.draft.name.length === 5 && page.error === "", "typing clears the paste error: " + JSON.stringify([page.draft.name, page.error]))) return
      // Each field's paste error, set as the kit sets it after a failed
      // paste, shows on the page in Norwegian.
      var messages = ["Clipboard paste timed out. Copy the text again.", "Clipboard text is too large or contains invalid characters.", "Could not paste clipboard text. Copy plain text and try again."]
      for (var i = 0; i < fields.length; i++) {
        for (var english of messages) {
          var shown = Kit.FoamyI18n.t(english)
          fields[i].pasteError = english
          if (!check(shown !== english && page.error === shown, "text field " + i + ": the paste error shows in Norwegian, got " + JSON.stringify(page.error) + " for " + JSON.stringify(english))) return
          fields[i].pasteError = ""
        }
      }
      // A paste error goes with the editor: the account list shows none.
      fields[2].pasteError = messages[0]
      page.leaveEditor()
      if (!check(page.error === "", "the closed editor leaves no paste error: " + JSON.stringify(page.error))) return
      // A new account with a name and no application ID.
      shell.find(one.popup.bodyItem, "addAccount").clicked()
      expect(function() { return page.adding && shell.editorFields(page)[0].inputActiveFocus }, 5000, "Add opens the editor with the keys in the name field")
    },
    function() {
      var page = shell.page(), appId = shell.editorFields(page)[1]
      for (var c of "Home") ev.keyClickChar(c, Qt.NoModifier, -1)
      // A paste into the application ID field fails (wl-paste fails).
      appId.focusInput()
      clipboardMode.setText("failure")
      ev.keyClick(Qt.Key_V, Qt.ControlModifier, -1)
      expect(function() { return page.error === Kit.FoamyI18n.t("Could not paste clipboard text. Copy plain text and try again.") }, 10000, "a failed paste in the application ID field shows why",
             function() { return JSON.stringify([page.error, page.draft.name, appId.pasteError]) })
    },
    function() {
      var page = shell.page(), saves = shell.calls.length
      // Save without touching the field: the save's own error shows, not
      // the older paste error.
      page.saveAccount()
      if (!check(page.editing && shell.calls.length === saves && page.error === Kit.FoamyI18n.t("Choose a window or enter its application ID."), "Save after a failed paste shows why the save failed: " + JSON.stringify(page.error))) return
      // A paste that fails after the save shows again: the newest message wins.
      ev.keyClick(Qt.Key_V, Qt.ControlModifier, -1)
      expect(function() { return page.error === Kit.FoamyI18n.t("Could not paste clipboard text. Copy plain text and try again.") }, 10000, "a paste that fails after the save shows why", function() { return JSON.stringify(page.error) })
    },
    function() {
      var page = shell.page()
      page.leaveEditor()
      page.edit(one.definitions[0])
      expect(function() { return !page.adding && shell.editorFields(page)[0].inputActiveFocus }, 5000, "the editor opens on the account with the keys in the name field")
    },
    function() {
      ev.keyClick(Qt.Key_V, Qt.ControlModifier, -1)
      var page = shell.page()
      expect(function() { return page.error === Kit.FoamyI18n.t("Could not paste clipboard text. Copy plain text and try again.") }, 10000, "a failed paste in the name field shows why", function() { return JSON.stringify(page.error) })
    },
    function() {
      // Remove, and its save fails (the CLI fails once): the failed save
      // shows with Retry, not the older paste error.
      shell.inline = false
      shell.failNextCli()
      var page = shell.page()
      page.remove(page.draft.id)
      expect(function() { return !one.saving }, 18000, "the failed CLI save ends")
    },
    function() {
      var page = shell.page(), name = shell.editorFields(page)[0]
      if (!check(page.error === Kit.FoamyI18n.t("Couldn't save the setting.") && page.retryable === true, "Remove after a failed paste shows the failed save with Retry: " + JSON.stringify([page.error, page.retryable]))) return
      // A paste that fails now replaces the message. Retry would run the
      // failed removal again, so it must not show beside the paste error.
      name.focusInput()
      if (!check(name.inputActiveFocus, "the name field takes the keys again")) return
      ev.keyClick(Qt.Key_V, Qt.ControlModifier, -1)
      expect(function() { return page.error === Kit.FoamyI18n.t("Could not paste clipboard text. Copy plain text and try again.") }, 10000, "a failed paste after the failed removal shows why", function() { return JSON.stringify(page.error) })
    },
    function() {
      var page = shell.page()
      if (!check(!page.retryable, "no Retry beside the paste error: it would run the failed removal again")) return
      // Typing clears the paste error: the failed save and its Retry show again.
      ev.keyClickChar("x", Qt.NoModifier, -1)
      if (!check(page.error === Kit.FoamyI18n.t("Couldn't save the setting.") && page.retryable === true, "the failed save and its Retry show again: " + JSON.stringify([page.error, page.retryable]))) return
      // The same for a Save the page refuses: its own error shows, with no Retry.
      page.change("name", "")
      page.saveAccount()
      if (!check(page.error === Kit.FoamyI18n.t("Enter an account name.") && !page.retryable, "no Retry beside the refused Save's error: " + JSON.stringify([page.error, page.retryable]))) return
      // Remove after a local Save error clears localError so a failed removal
      // save shows its own error and Retry.
      shell.failNextCli()
      page.remove(page.draft.id)
      expect(function() { return !one.saving }, 18000, "the failed removal after a local error ends")
    },
    function() {
      var page = shell.page()
      if (!check(page.error === Kit.FoamyI18n.t("Couldn't save the setting.") && page.retryable === true, "Remove after a refused Save clears localError and shows the failed save with Retry: " + JSON.stringify([page.error, page.retryable, page.localError]))) return
      // A change to a different setting on monitor two still permits Retry.
      shell.inline = true
      two.savePreference("showContext", true)
      shell.reflect(one)
      shell.inline = false
      shell.findButton(page, one.tr("Retry")).clicked()
      expect(function() { return !one.saving && page.error === "" && !page.editing }, 18000, "Retry saves the removal", function() { return JSON.stringify([one.saving, page.error, page.editing]) })
    },
    function() {
      if (!check(one.definitions.length === 0 && one.preference("showContext"), "Retry removes the account and preserves the second monitor's preference")) return
      shell.inline = true
      clipboardMode.setText("normal")
      language.setText("en\n")
      expect(function() { return Kit.FoamyI18n.language === "en" }, 5000, "the run goes on in English")
    },

    // --- bar count --------------------------------------------------------
    function() {
      if (!reset("bar count", { accounts: [shell.work, shell.home], showCount: true })) return
      // Unread totals above 2^31 must not wrap (the count would hide while
      // the icon stays in the unread state).
      Plugin.TeamsService.windows = [shell.teamsWindow("teams-work", "(2147483647) Chat | Microsoft Teams"), shell.teamsWindow("teams-home", "(1) Chat | Microsoft Teams")]
      var content = shell.find(one, "teamsBarContent")
      expect(function() { return content.unread === 2147483648 && shell.find(one, "unreadCount").visible }, 5000, "the bar shows an unread total above 2^31", function() { return content.unread })
    },
    function() {
      var count = shell.find(one, "unreadCount"), other = shell.find(two, "unreadCount")
      Plugin.TeamsService.windows = [shell.teamsWindow("teams-work", "Chat | Microsoft Teams")]
      if (!check(!count.visible, "no count at a total of 0")) return
      Plugin.TeamsService.windows = [shell.teamsWindow("teams-work", "(4) Chat | Microsoft Teams")]
      if (!check(count.visible && other.visible, "the count shows on both bars")) return
      two.savePreference("showCount", false)
      if (!check(!other.visible && count.visible, "turning the count off hides it on that bar only")) return
      bar.position = "left"
      if (!check(!count.visible, "a vertical bar shows no count")) return
      bar.position = "top"
      if (!check(count.visible, "the count shows again on a horizontal bar")) return
      next()
    },

    // --- equal counts: the configured order breaks ties --------------------
    function() {
      // The QML engine's sort is not stable, so this runs in the real engine:
      // equal counts must keep the configured order in the popup, and
      // middle-click must open the first of the equal accounts.
      var accounts = []
      for (var i = 0; i < 8; i++) accounts.push(shell.account(shell.work, { id: "tie" + i, name: "Tie " + i, appId: "teams-tie" + i }))
      if (!reset("equal counts", { accounts: accounts, unreadFirst: true })) return
      shell.picked = ""
      Plugin.TeamsService.windows = shell.tieWindows(-1)
      var order = one.displayed.map(function(a) { return a.id }).join(",")
      if (!check(order === "tie0,tie1,tie2,tie3,tie4,tie5,tie6,tie7", "equal counts keep the configured order: " + order)) return
      shell.find(one, "teamsButton").triggerPress(Qt.MiddleButton)
      if (!check(shell.picked === "tie0", "middle-click at equal counts opens the first account: " + shell.picked)) return
      Plugin.TeamsService.windows = shell.tieWindows(6)
      order = one.displayed.map(function(a) { return a.id }).join(",")
      if (!check(order === "tie6,tie0,tie1,tie2,tie3,tie4,tie5,tie7", "a higher count moves up, the rest keep their order: " + order)) return
      next()
    },

    // --- rendering: whole characters and plain text -----------------------
    function() {
      // An account name that starts with an emoji (a surrogate pair) shows
      // the whole character as its initial, never half of it.
      if (!reset("rendering", { accounts: [shell.account(shell.work, { name: "\u{1F600} Fun" })] })) return
      one.open()
      one.openSettings()
      expect(function() { return one.editingSettings && shell.find(one.popup.bodyItem, "accountInitial") !== null }, 5000, "Settings lists the account")
    },
    function() {
      var initial = shell.find(one.popup.bodyItem, "accountInitial").text
      if (!check(initial === "\u{1F600}", "the initial is the whole emoji: " + JSON.stringify(initial))) return
      one.closeSettings()
      // A web page sets the window title, and the user the account name:
      // neither may render as markup.
      one.settings = { accounts: [shell.account(shell.work, { name: "<i>Work</i>" }), shell.home], showContext: true }
      Plugin.TeamsService.windows = [shell.teamsWindow("teams-work", '(2) <b>Bold</b> <img src="x"> | Microsoft Teams')]
      expect(function() { return !one.editingSettings && shell.findText(one.popup.bodyItem, '<b>Bold</b> <img src="x">') !== null }, 5000, "the popup shows the window context")
    },
    function() {
      var body = one.popup.bodyItem
      var context = shell.findText(body, '<b>Bold</b> <img src="x">'), name = shell.findText(body, "<i>Work</i>")
      if (!check(context.textFormat === Text.PlainText && name && name.textFormat === Text.PlainText, "page-controlled text is plain text: " + JSON.stringify([context.textFormat, name && name.textFormat]))) return
      if (!check(shell.findText(body, one.tr("Not running")) !== null, "a closed account says it is not running")) return
      // Line breaks and control characters in a window title fold to one line,
      // and single-line row labels cap lineCount at 1 even if fed a newline.
      Plugin.TeamsService.windows = [shell.teamsWindow("teams-work", "(2) Chat\r\nSub\x07 | Microsoft Teams")]
      var folded = shell.innerText(body, "Chat Sub")
      if (!check(folded !== null && folded.lineCount === 1, "folded window context renders on one line: " + JSON.stringify([folded && folded.text, folded && folded.lineCount]))) return
      body.accounts = [Object.assign({}, one.accounts[0], { name: "First\nSecond", context: "Alpha\nBeta" })]
      var rawName = shell.innerText(body, "First\nSecond"), rawContext = shell.innerText(body, "Alpha\nBeta")
      var singleLine = rawName !== null && rawName.lineCount === 1 && rawContext !== null && rawContext.lineCount === 1
      body.accounts = Qt.binding(function() { return one.displayed })
      if (!check(singleLine, "row name and context labels stay on one line: " + JSON.stringify([rawName && rawName.lineCount, rawContext && rawContext.lineCount]))) return
      next()
    },

    // --- preview: the states the kit's render harness walks ----------------
    function() {
      if (!reset("preview", { accounts: shell.accounts })) return
      // As preview/render.py loads it: a bar and an anchor, then every state
      // in the order of previewStates.
      var component = Qt.createComponent(Qt.resolvedUrl("plugin/preview/Preview.qml"))
      shell.preview = component.createObject(sim.content, { bar: previewBar, anchorItem: sim.anchor })
      if (!check(shell.preview !== null, "the preview loads: " + component.errorString())) return
      expect(function() { return shell.preview.popup.bodyItem !== null }, 5000, "the preview's popup builds its body")
    },
    function() {
      var states = shell.preview.previewStates
      for (var i = 0; i < states.indexOf("editor"); i++) shell.preview.previewState = states[i]
      shell.preview.previewState = "editor"
      var page = shell.find(shell.preview.popup.bodyItem, "teamsSettings")
      expect(function() { return page.visible && page.editing && !page.adding && page.draft.id === "work" }, 5000, "the preview's editor state shows the account editor, not the settings list",
             function() { return JSON.stringify([page.visible, page.editing, page.accountsLocked, page.title]) })
    },
    function() {
      shell.preview.destroy()
      shell.preview = null
      next()
    },

    // --- status colours: they read on what they are drawn on --------------
    function() {
      if (!reset("status colours", { accounts: [shell.work] })) return
      // Only the run's own theme copy in its temporary HOME may be written.
      var home = Quickshell.env("HOME")
      if (!check(home === Quickshell.env("FOAMY_OUT").replace(/\/out$/, "/home") && themeFile.path.indexOf(home + "/") === 0,
                 "the theme file is in the run's temporary HOME (" + themeFile.path + ", HOME " + home + ")")) return
      themeFile.reload()
      shell.savedTheme = themeFile.text()
      shell.savedColours = shell.colours()
      if (!check(shell.savedTheme !== "" && dimRed.text() !== "" && lightToml.text() !== "",
                 "the theme files are read (" + themeFile.path + ", " + dimRed.path + ", " + lightToml.path + ")")) return
      shell.applyTheme(dimRed.text())
      Plugin.TeamsService.windows = [shell.teamsWindow("teams-work", "(3) Chat | Microsoft Teams", fakeWindow)]
      Plugin.TeamsService.launchError = "Could not launch the account. Check its browser or launch arguments."
      one.open()
      expect(function() {
        var body = one.popup.bodyItem
        return Kit.FoamyPalette.error.toString() === "#a54242" && Commons.Color.urgent.toString() === "#a54242" && one.opened
          && shell.findText(body, one.launchError) !== null && shell.findText(shell.find(body, "account:work"), "3") !== null
      }, 5000, "the popup shows the launch error and the unread badge in the dim red theme")
    },
    function() {
      var body = one.popup.bodyItem
      var card = one.popup.cardItem.color
      var row = shell.find(body, "account:work")
      var count = shell.findText(row, "3")
      if (!shell.readsOn("the launch error", shell.findText(body, one.launchError), card, Commons.Color.urgent)) return
      if (!check(!row.hasCursor, "the cursor is off the account's row")) return
      if (!shell.readsOn("the unread count at rest", count, Qt.tint(Qt.tint(card, row.color), count.parent.color), Commons.Color.urgent)) return
      shell.countAtRest = count.color
      body.moveRequested(0, 1)
      expect(function() { return row.hasCursor }, 5000, "the cursor is on the account's row")
    },
    function() {
      var card = one.popup.cardItem.color
      var row = shell.find(one.popup.bodyItem, "account:work")
      var count = shell.findText(row, "3")
      if (!shell.readsOn("the unread count under the cursor", count, Qt.tint(Qt.tint(card, row.color), count.parent.color), Commons.Color.urgent)) return
      if (!check(Qt.colorEqual(count.color, shell.countAtRest), "the unread count keeps its colour under the cursor (" + shell.countAtRest + ", then " + count.color + ")")) return
      // A light theme, whose green must darken.
      shell.applyTheme(lightToml.text())
      expect(function() { return Kit.FoamyPalette.lightTheme && Kit.FoamyPalette.success.toString() === "#40a02b" && Commons.Color.background.toString() === "#eff1f5" },
             5000, "the light theme was read")
    },
    function() {
      var card = one.popup.cardItem.color
      var row = shell.find(one.popup.bodyItem, "account:work")
      if (!check(row.hasCursor, "the cursor is still on the account's row")) return
      var marker = shell.find(row, "runningMarker")
      if (!shell.readsOn("the running marker under the cursor", marker, Qt.tint(card, row.color), Kit.FoamyPalette.onSurface(Kit.FoamyPalette.success))) return
      shell.markerUnderCursor = marker.color
      // To the Settings stop, the last one: the cursor leaves the row.
      one.popup.bodyItem.moveRequested(0, 1)
      expect(function() { return !row.hasCursor }, 5000, "the cursor is off the account's row")
    },
    function() {
      var card = one.popup.cardItem.color
      var row = shell.find(one.popup.bodyItem, "account:work")
      var marker = shell.find(row, "runningMarker")
      var drawn = Kit.FoamyPalette.contrastRatio(marker.color, Qt.tint(card, row.color))
      if (!check(Qt.colorEqual(marker.color, shell.markerUnderCursor), "the running marker keeps its colour off the cursor (" + shell.markerUnderCursor + ", then " + marker.color + ")")) return
      if (!check(drawn >= 4.5, "the running marker reads at rest (" + marker.color + " " + drawn.toFixed(2) + ":1 on " + Qt.tint(card, row.color) + ")")) return
      // Account editor form buttons in a light theme with a pastel accent:
      // raw Commons.Color.accent fails 4.5:1 on the card, while FoamyButton
      // surfaces ("destructive", "secondary", "primary") read at >= 4.5:1.
      shell.applyTheme(lightToml.text().replace(/#1e66f5/g, "#89dceb"))
      one.openSettings()
      expect(function() { return Commons.Color.accent.toString() === "#89dceb" && one.editingSettings && shell.page() !== null }, 5000, "Settings opens in the light pastel-accent theme")
    },
    function() {
      var page = shell.page()
      page.edit(one.definitions[0])
      expect(function() { return page.editing && shell.findButton(page, one.tr("Save")) !== null }, 5000, "the account editor opens on the account")
    },
    function() {
      var page = shell.page(), card = one.popup.cardItem.color
      if (!check(Kit.FoamyPalette.contrastRatio(Commons.Color.accent, card) < 4.5, "the light theme's raw accent fails 4.5:1 on the card")) return
      for (var spec of [["Remove", "destructive"], ["Cancel", "secondary"], ["Save", "primary"]]) {
        var btn = shell.findButton(page, one.tr(spec[0])), label = shell.innerText(btn, one.tr(spec[0]))
        if (!check(btn !== null && label !== null, spec[0] + " button shows")) return
        var surface = Qt.tint(card, btn.color)
        var ratio = Kit.FoamyPalette.contrastRatio(label.color, surface)
        if (!check(ratio >= 4.5, spec[0] + " button label reads at 4.5:1 (" + label.color + " " + ratio.toFixed(2) + ":1 on " + surface + ")")) return
        if (!check(btn.kind === spec[1] && btn.height === Kit.FoamyStyle.controlHeight,
                   spec[0] + " uses FoamyButton (" + spec[1] + "): " + JSON.stringify([btn.kind, btn.height]))) return
      }
      page.leaveEditor()
      one.closeSettings()
      one.close()
      shell.applyTheme(shell.savedTheme)
      expect(function() { return shell.colours() === shell.savedColours }, 5000, "the theme before the switch is read again",
             function() { return shell.colours() + "; before " + shell.savedColours })
    },
    function() {
      themeFile.reload()
      if (!check(themeFile.text() === shell.savedTheme, "the theme file is back as it was")) return
      next()
    },

    // --- createObject settings --------------------------------------------
    function() {
      if (!reset("createObject settings", { accounts: shell.accounts })) return
      // The bar hands settings over through createObject, where each list
      // is a QML sequence wrapper (not an Array). The account list must
      // still read as valid, and a save must carry it over.
      var three = barPanel.createObject(window.contentItem, { x: 1480, y: 4, width: 30, height: 26, bar: bar, moduleName: "foamy.teams", settings: { accounts: shell.accounts, showCount: true } })
      if (!check(!Array.isArray(three.settings.accounts), "createObject hands the account list over as a sequence wrapper")) return
      if (!check(three.definitions.length === 1 && three.accountsProblem === "", "a wrapped account list reads as valid: " + JSON.stringify([three.definitions, three.accountsProblem]))) return
      three.savePreference("showContext", true)
      if (!check(shell.calls.length === 1 && shell.calls[0].settings.accounts.length === 1 && shell.calls[0].settings.accounts[0].id === "work", "a save carries the wrapped accounts over: " + JSON.stringify(shell.calls))) return
      three.destroy()
      console.log("FOAMY DONE")
      Qt.quit()
    }
  ]
  function clientLog() {
    clientView.reload()
    var text = clientView.text().trim()
    return text ? text.split("\n") : []
  }
  // The client runs of the current scenario.
  property int clientBase: 0
  function clientRuns() { return clientLog().slice(clientBase) }
  FileView { id: clientView; path: Quickshell.env("FOAMY_CLIENT_LOG"); blockLoading: true; printErrors: false }
  property int pickerPublications: 0
  property int published: 0
  property int publishedDuringChurn: -1
  property double churnStarted: 0
  property double churnElapsed: 0
  QtObject {
    id: fakeWindow
    property string appId: "teams-work"
    property string title: "(1) Chat | Microsoft Teams"
    property bool activated: false
    property int activations: 0
    function activate() { activations++ }
  }
  QtObject {
    id: fakeHome
    property string appId: "teams-home"
    property string title: "(1) Chat | Microsoft Teams"
    property bool activated: false
    property int activations: 0
    function activate() { activations++ }
  }
  // A window of no account, and the compositor's windows as a test model
  // (TeamsService.toplevelModel; reset() puts the real one back).
  QtObject {
    id: fakeOther
    property string appId: "kitty"
    property string title: "watch cat ~/notes/private.txt"
    property bool activated: true
  }
  ScriptModel { id: toplevels; values: [] }
  // TeamsService's published windows as [appId, title] pairs.
  function readWindows() { return JSON.stringify(Plugin.TeamsService.windows.map(function(w) { return [w.appId, w.title] })) }
  Connections {
    target: Plugin.TeamsService
    function onCandidatesChanged() { shell.pickerPublications++ }
    function onWindowsChanged() { if (churn.running) shell.published++ }
  }
  // 30 title changes 50 ms apart (1.5 s), each well inside the 250 ms settle window.
  Timer {
    id: churn
    interval: 50; repeat: true
    property int n: 0
    onTriggered: {
      fakeWindow.title = "(" + (++n) + ") Chat | Microsoft Teams"
      if (n >= 30) { shell.churnElapsed = Date.now() - shell.churnStarted; shell.publishedDuringChurn = shell.published; stop() }
    }
  }
  function find(item, name) {
    if (!item) return null
    if (item.objectName === name) return item
    var kids = item.children || []
    for (var i = 0; i < kids.length; i++) { var hit = find(kids[i], name); if (hit) return hit }
    return null
  }
  // Where the keys are: the window's active focus item and its parent.
  function focusName() {
    var item = sim.Window.window ? sim.Window.window.activeFocusItem : null
    return item ? String(item) + " in " + String(item.parent) : "nothing"
  }
  // The account editor's text fields (kit SafeTextFields) in page order:
  // name, application ID, browser, profile, URL, launch arguments.
  function editorFields(page) {
    var found = []
    function walk(item) {
      if (!item) return
      if (item.pasteError !== undefined && item.editorItem !== undefined) { found.push(item); return }
      var kids = item.children || []
      for (var i = 0; i < kids.length; i++) walk(kids[i])
    }
    walk(page)
    return found
  }
  // The first visible item whose text is exactly `text`.
  function findText(item, text) {
    if (!item || !item.visible) return null
    if (item.text === text) return item
    var kids = item.children || []
    for (var i = 0; i < kids.length; i++) { var hit = findText(kids[i], text); if (hit) return hit }
    return null
  }
  function findButton(item, label) {
    if (!item || !item.visible) return null
    if (item.clicked !== undefined && (item.text === label || item.label === label)) return item
    var kids = item.children || []
    for (var i = 0; i < kids.length; i++) { var hit = findButton(kids[i], label); if (hit) return hit }
    return null
  }
  function innerText(item, label) {
    if (!item || !item.visible) return null
    if (item.lineCount !== undefined && item.text === label) return item
    var kids = item.children || []
    for (var i = 0; i < kids.length; i++) { var hit = innerText(kids[i], label); if (hit) return hit }
    return null
  }
  function cliLog() {
    cliView.reload()
    var text = cliView.text().trim()
    return text ? text.split("\n") : []
  }
  // The `omarchy` and `omarchy-shell` calls of the current scenario.
  property int cliBase: 0
  FileView { id: cliView; path: Quickshell.env("FOAMY_CLI_LOG"); blockLoading: true; printErrors: false }
  FileView { id: cliFail; path: Quickshell.env("FOAMY_CLI_FAIL"); blockWrites: true; printErrors: false }
  // Fails the next `omarchy` or `omarchy-shell` call. A FileView skips a
  // write of the text it holds, and the stub deletes the marker, so each
  // marker gets a new text.
  property int cliFailures: 0
  function failNextCli() { cliFail.setText(String(++cliFailures) + "\n") }
  // What the next paste reads (the kit's wl-paste stand-in), and Omarchy's language.
  FileView { id: clipboardMode; path: Quickshell.env("TEST_CLIPBOARD_STATE"); blockWrites: true; printErrors: false }
  FileView { id: language; path: Quickshell.env("OMARCHY_LANGUAGE_FILE"); blockWrites: true; printErrors: false }
  // The theme's colors.toml, and the themes the "status colours" scenario
  // switches to: the kit's dark theme with a dim red (2.70:1 on its
  // background) and its light theme.
  FileView { id: themeFile; path: Kit.FoamyPalette.themePath; blockAllReads: true; blockWrites: true; printErrors: false }
  FileView { id: dimRed; path: Quickshell.env("FOAMY_DIM_RED"); blockLoading: true; printErrors: false }
  FileView { id: lightToml; path: Quickshell.env("FOAMY_LIGHT"); blockLoading: true; printErrors: false }
  // The theme before the switch: the file's text and its colours.
  property string savedTheme: ""
  property string savedColours: ""
  // The unread count's colour with the cursor off its row, and the running
  // marker's with the cursor on it.
  property color countAtRest: "transparent"
  property color markerUnderCursor: "transparent"
  function colours() {
    return [Commons.Color.background, Commons.Color.foreground, Commons.Color.accent, Commons.Color.urgent,
            Kit.FoamyPalette.background, Kit.FoamyPalette.error, Kit.FoamyPalette.success, Kit.FoamyPalette.lightTheme].map(String).join()
  }
  // `item` (a text or a thin mark) shows, and reads at 4.5:1 on `surface`,
  // the opaque colour drawn under it; `old`, its colour before the change,
  // does not (else the theme proves nothing). Both colours are opaque:
  // contrastRatio does not see alpha.
  function readsOn(name, item, surface, old) {
    if (!check(item && item.visible, name + " shows")) return false
    if (!check(surface.a === 1 && item.color.a === 1, name + " and its surface are opaque (" + item.color + " on " + surface + ")")) return false
    var before = Kit.FoamyPalette.contrastRatio(old, surface)
    if (!check(before < 4.5, "the theme makes " + name + " fail in its old colour (" + old + " " + before.toFixed(2) + ":1 on " + surface + ")")) return false
    var drawn = Kit.FoamyPalette.contrastRatio(item.color, surface)
    return check(drawn >= 4.5, name + " reads at 4.5:1 on what it is drawn on (" + item.color + " " + drawn.toFixed(2) + ":1 on " + surface + ")")
  }
  // Switches the theme as the host's applyTheme does: its colours, then the
  // theme's file that FoamyPalette watches.
  function applyTheme(raw) {
    Commons.Color.loadColors(raw)
    themeFile.setText(raw)
  }
}
"""

# The `omarchy` and `omarchy-shell` stubs: log their arguments and succeed
# (`omarchy-shell` answers "ok", as the shell's setBarWidget does; a list
# such as the accounts is saved that way), unless a scenario wrote the
# marker file: then this one call fails (a failed `omarchy bar set` or
# setBarWidget) and the marker is removed, so a retry succeeds.
OMARCHY_STUB = """#!/bin/sh
echo "$*" >> "$FOAMY_CLI_LOG"
if [ -f "$FOAMY_CLI_FAIL" ]; then
  rm -f "$FOAMY_CLI_FAIL"
  exit 1
fi
"""


def run():
    r = harness.Run(harness.test_host(), SHELL, plugin=plugin, prefix="foamy-teams-runtime-")
    stub = r.base / "bin"
    stub.mkdir()
    log = r.base / "cli.log"
    (stub / "omarchy").write_text(OMARCHY_STUB)
    (stub / "omarchy").chmod(0o755)
    (stub / "omarchy-shell").write_text(OMARCHY_STUB + "echo ok\n")
    (stub / "omarchy-shell").chmod(0o755)
    r.env["PATH"] = f"{stub}:{r.env['PATH']}"
    r.env["FOAMY_CLI_LOG"] = str(log)
    r.env["FOAMY_CLI_FAIL"] = str(r.base / "cli-fail")
    # The launch tests' client: records its arguments, never a real Teams.
    (stub / "foamy-teams-fake-client").write_text('#!/bin/sh\necho "$*" >> "$FOAMY_CLIENT_LOG"\n')
    (stub / "foamy-teams-fake-client").chmod(0o755)
    r.env["FOAMY_CLIENT_LOG"] = str(r.base / "client.log")
    r.env["FOAMY_DIM_RED"] = str(kit / "tests/fixtures/themes/dim-red.toml")
    r.env["FOAMY_LIGHT"] = str(kit / "preview/themes/light.toml")
    # Paste runs kit/clipboard.sh against the kit's wl-paste stand-in, never the real clipboard.
    r.env.update(harness.hostenv.clipboard_fakes(r.base / "clipboard", env=r.env))
    r.run(timeout=60)
    # Nothing may reach a real omarchy-* host command (the harness stubs log them).
    host = r.host_commands()
    # One IPC handler per shell: when every bar enables its handler, Quickshell
    # uses one of them and warns about the others, so `qs ipc` still works and
    # only this warning shows the second leader.
    conflict = "another handler is registered for target "
    ipc_control = conflict + "foamy-teams-probe" in r.log
    ipc_conflict = conflict + "foamy.teams" in r.log
    ok = r.ok and not host and ipc_control and not ipc_conflict
    if host:
        print("  host commands:", host)
    if not ipc_control:
        print("  the IPC conflict warning was not seen; the leader check cannot work")
    if ipc_conflict:
        print("  more than one bar enabled the foamy.teams IPC handler")
    expected = ("wl_display", "window masks", "foamy-teams-probe", "foamy-teams-missing-sh")
    for line in r.log.splitlines():
        if ("WARN" in line or "rror" in line) and not any(text in line for text in expected):
            print("  log:", line.strip())
    if not ok:
        print(r.log)
    print(f"foamy-teams runtime: {'pass' if ok else 'FAIL'}")
    r.cleanup()
    return ok


sys.exit(0 if run() else 1)
