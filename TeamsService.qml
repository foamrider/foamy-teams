pragma Singleton
pragma ComponentBehavior: Bound
import QtQuick
import Quickshell.Io
import Quickshell.Wayland
import "Model.js" as Model

// One window tracker per shell (4.5 draws a bar per monitor; a plugin
// singleton is shared by all of them). Only toplevels whose application ID
// belongs to a configured account are read: their titles and focus state are
// watched, everything else is ignored, so a terminal running `watch` or a
// media player's changing title never touches the account model.
//
//   trackedAppIds     lower-case IDs of the enabled accounts (set by the leader)
//   windows           [{appId, title, activated, toplevel}] for tracked windows
//   candidatesWanted  a Settings page is open: also list every window's ID
//   candidates        selectable Teams IDs in picker order, only while wanted
//   launchingId       the account being launched, "" when none (every bar
//                     shows it; one launch at a time per shell)
//   launchError       English message of the last failed launch, "" when none
QtObject {
  id: root

  property var trackedAppIds: []
  property bool candidatesWanted: false
  property var windows: []
  property var candidates: []
  readonly property var openAppIds: candidatesWanted ? toplevelList().map(function (w) {
    return String(w.appId || "").toLowerCase()
  }) : []
  property string launchingId: ""
  property string launchError: ""
  // The launching account's lower-case application ID, its definition
  // signature, and the bar that asked: a failed launch opens that bar's popup
  // to show the error, and editing/disabling/removing the account cancels it.
  property string launchingAppId: ""
  property string launchingSignature: ""
  property QtObject launchOwner: null
  // Monotonic launch generation; activeLaunchGeneration is 0 once settled so
  // late exits, runningChanged or timers cannot settle twice or hit a new launch.
  property int launchGeneration: 0
  property int activeLaunchGeneration: 0
  property int launcherGeneration: 0
  property int spawnedGeneration: 0
  signal launchFailed(QtObject owner)

  // Tracked toplevel objects, and the published snapshot's comparable form.
  property var matched: []
  property string publishedSignature: ""
  // Title/focus changes inside this window are coalesced into one update.
  readonly property int settleMs: 250
  // The compositor's windows. A test puts its own model of windows here
  // (offscreen there are none): the list, its changes and each window's
  // application ID are all read from this model.
  property var toplevelModel: ToplevelManager.toplevels

  function toplevelList() {
    return toplevelModel ? toplevelModel.values : []
  }

  function snapshot(list) {
    return list.map(function (w) {
      return {
        appId: String(w.appId || ""),
        title: String(w.title || ""),
        activated: w.activated === true,
        toplevel: w
      }
    })
  }

  // The set of tracked windows changed (opened, closed, re-identified or the
  // configuration changed): publish now, identity included.
  function rematch() {
    var ids = root.trackedAppIds
    var next = ids.length ? toplevelList().filter(function (w) {
      return Model.tracked(ids, w.appId)
    }) : []
    matched = next
    settle.stop()
    var published = snapshot(next)
    publishedSignature = Model.signature(published)
    windows = published
    if (candidatesWanted)
      refreshCandidates()
  }

  // A tracked window's title or focus changed: publish after a short settle,
  // and only if the visible result differs. The window starts at the first
  // change and is not extended by later ones, so a title that keeps changing
  // still publishes every settleMs instead of never.
  function scheduleUpdate() {
    if (!settle.running)
      settle.start()
  }

  function publishSettled() {
    var published = snapshot(matched)
    var signature = Model.signature(published)
    if (signature === publishedSignature)
      return
    publishedSignature = signature
    windows = published
  }

  function refreshCandidates() {
    candidateSettle.stop()
    var next = candidatesWanted ? Model.candidates(toplevelList()) : []
    if (next.length !== candidates.length || next.some(function (row, index) {
      return row.value !== root.candidates[index].value
    }))
      candidates = next
  }

  // Starts `command` for account `id` unless a launch is already running on
  // any bar. It ends when a window with `appId` appears, the launcher fails
  // to start or exits non-zero, the account changes, or after 15 s.
  function launch(id, appId, command, owner, signature) {
    if (launchingId !== "" || launcher.running)
      return false
    var gen = ++launchGeneration
    activeLaunchGeneration = gen
    launcherGeneration = gen
    launchingId = id
    launchingAppId = String(appId).toLowerCase()
    launchingSignature = signature === undefined ? "" : String(signature)
    launchOwner = owner || null
    launchTimeout.restart()
    launcher.command = command
    launcher.running = true
    if (!launcher.running && activeLaunchGeneration === gen && spawnedGeneration !== gen)
      finishLaunch(gen, "Could not launch the account. Check its browser or launch arguments.")
    return true
  }
  function finishLaunch(gen, error, stopLauncher) {
    if (gen === 0 || gen !== activeLaunchGeneration)
      return
    activeLaunchGeneration = 0
    var owner = launchOwner
    launchingId = ""
    launchingAppId = ""
    launchingSignature = ""
    launchOwner = null
    launchTimeout.stop()
    if (stopLauncher !== false && launcher.running)
      launcher.running = false
    if (error) {
      launchError = error
      launchFailed(owner)
    }
  }
  function endLaunch(error) {
    finishLaunch(activeLaunchGeneration, error, true)
  }
  function reconcileLaunch(accounts) {
    if (activeLaunchGeneration === 0)
      return
    var match = (accounts || []).find(function (a) {
      return a && a.id === root.launchingId
    })
    if (!match || String(match.definition && match.definition.appId || "").toLowerCase() !== launchingAppId || (launchingSignature !== "" && Model.accountSignature(match.definition) !== launchingSignature))
      finishLaunch(activeLaunchGeneration, "", true)
    else if (match.running)
      finishLaunch(activeLaunchGeneration, "", false)
  }

  onWindowsChanged: if (activeLaunchGeneration !== 0 && launchingAppId !== "" && windows.some(function (w) {
    return w.appId.toLowerCase() === root.launchingAppId
  }))
    finishLaunch(activeLaunchGeneration, "", false)
  onTrackedAppIdsChanged: rematch()
  onCandidatesWantedChanged: refreshCandidates()
  Component.onCompleted: rematch()
  Component.onDestruction: {
    settle.stop()
    launchTimeout.stop()
    if (launcher.running)
      launcher.running = false
    activeLaunchGeneration = 0
  }

  property Timer settle: Timer {
    interval: root.settleMs
    onTriggered: root.publishSettled()
  }

  property Timer candidateSettle: Timer {
    interval: root.settleMs
    onTriggered: root.refreshCandidates()
  }

  property Process launcher: Process {
    onExited: function (code, status) {
      var gen = root.launcherGeneration
      if (code === 0 && status === 0)
        root.spawnedGeneration = gen
      else
        root.finishLaunch(gen, "Could not launch the account. Check its browser or launch arguments.")
    }
    // Quickshell emits no exited() when a process cannot start, only
    // running -> false; after exited(0, 0) spawnedGeneration matches gen.
    onRunningChanged: {
      if (running)
        return
      var gen = root.launcherGeneration
      if (root.spawnedGeneration !== gen)
        root.finishLaunch(gen, "Could not launch the account. Check its browser or launch arguments.")
    }
  }

  property Timer launchTimeout: Timer {
    interval: 15000
    onTriggered: root.finishLaunch(root.activeLaunchGeneration, "No matching window appeared. Check the account application ID or sign in to Teams.")
  }

  property Connections listWatcher: Connections {
    target: root.toplevelModel
    function onValuesChanged() {
      root.rematch()
    }
  }

  // Every window: only its application ID (rarely changes after mapping) and,
  // while Settings is open, its title for the window picker.
  property Instantiator identityWatchers: Instantiator {
    model: root.toplevelModel
    delegate: QtObject {
      id: watcher
      required property var modelData
      property Connections identity: Connections {
        target: watcher.modelData
        function onAppIdChanged() {
          root.rematch()
        }
      }
      property Connections pickerTitle: Connections {
        target: watcher.modelData
        enabled: root.candidatesWanted
        function onTitleChanged() {
          if (!root.candidateSettle.running)
            root.candidateSettle.start()
        }
      }
    }
  }

  // Tracked windows only: title (unread count, context) and focus.
  property Instantiator trackedWatchers: Instantiator {
    model: root.matched
    delegate: Connections {
      required property var modelData
      target: modelData
      function onTitleChanged() {
        root.scheduleUpdate()
      }
      function onActivatedChanged() {
        root.scheduleUpdate()
      }
    }
  }
}
