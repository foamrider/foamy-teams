// Accounts are supplied by the user's widget settings, never public defaults.
function text(value) { return typeof value === "string" ? value : "" }
// Folds Wayland line breaks to spaces and strips control characters in one linear pass.
function singleLine(value) {
  return text(value).replace(/[\r\n\t\v\f\u0085\u2028\u2029]+/g, " ").replace(/[\x00-\x1f\x7f-\x9f]+/g, "").replace(/ {2,}/g, " ").trim()
}
function titleState(title) {
  var raw = singleLine(title)
  var count = raw.match(/^\(([0-9]+)\)\s*/)
  // Sign-in pages use a page label on either side of the Teams brand.
  var signIn = /^(?:(?:sign[ -]?in|log[ -]?in)(?: to your account)?\s*[|-]\s*Microsoft Teams|Microsoft Teams\s*[|-]\s*(?:sign[ -]?in|log[ -]?in)(?: to your account)?)$/i
  var known = /Microsoft Teams/i.test(raw) && !signIn.test(raw)
  var unread = count && known ? Number(count[1]) : known ? 0 : null
  if (unread !== null && (!isFinite(unread) || unread > 9007199254740991)) unread = null
  // raw is trimmed and the result is trimmed again, so the suffix pattern
  // needs no \s* around it; a leading \s* backtracks quadratically on a long
  // run of spaces in a page-controlled title.
  return { unread: unread, context: raw.replace(/^\([0-9]+\)\s*/, "").replace(/\|\s*Microsoft Teams$/i, "").trim() }
}
function accountsForWindows(definitions, windows) {
  return definitions.filter(function(d) { return d.enabled }).map(function(d) {
    var matches = windows.filter(function(w) { return text(w.appId).toLowerCase() === d.appId.toLowerCase() })
    var focused = matches.find(function(w) { return w.activated }) || matches[0]
    var counts = matches.map(function(w) { return titleState(w.title).unread }).filter(function(n) { return n !== null })
    // Multiple windows can repeat one account's count; adding them would double count.
    var unread = counts.length ? Math.max.apply(null, counts) : null
    return { id:d.id, name:d.name, definition:d, running:matches.length > 0, active:matches.some(function(w) { return w.activated }), unread:unread,
      context:focused ? titleState(focused.title).context : "", toplevel:focused ? focused.toplevel : null }
  })
}
function summary(accounts) {
  return accounts.reduce(function(s,a) {
    if (a.running) s.runningCount++
    if (a.unread === null) s.unknownCount++
    else s.totalUnread += a.unread
    return s
  }, {totalUnread:0,runningCount:0,unknownCount:0,accountCount:accounts.length})
}
// A sorted copy in which equal items keep their order. The QML engine's
// Array.prototype.sort is not stable, so the index breaks ties.
function stableSort(items, compare) {
  return items.map(function(item, index) { return { item:item, index:index } })
    .sort(function(a,b) { return compare(a.item, b.item) || a.index-b.index })
    .map(function(entry) { return entry.item })
}
function primaryAccount(accounts, preferred) {
  var chosen = accounts.find(function(a) { return a.id === preferred })
  if (chosen) return chosen
  return stableSort(accounts, function(a,b) {
    return (b.unread || 0) - (a.unread || 0) || Number(b.active)-Number(a.active) || Number(b.running)-Number(a.running)
  })[0] || null
}
function displayedAccounts(accounts, showClosed, unreadFirst) {
  var result=accounts.filter(function(a) { return showClosed || a.running })
  // Keep configured order for equal counts, including unknown counts.
  if (unreadFirst) result=stableSort(result, function(a,b) { return (b.unread || 0)-(a.unread || 0) })
  return result
}
function validAppId(id) {
  return typeof id === "string" && id.trim() !== "" && id.length <= 512 && !/[\x00-\x1f\x7f]/.test(id)
}
function candidates(windows) {
  var seen=Object.create(null)
  return (windows || []).filter(function(w) {
    var id=text(w && w.appId), key=id.toLowerCase()
    if (!validAppId(id) || (!/teams/i.test(id) && !/Microsoft Teams/i.test(text(w.title))) || seen[key]) return false
    seen[key]=true
    return true
  }).map(function(w) { return {value:w.appId,label:w.appId} })
}
function accountSignature(definition) {
  return definition ? JSON.stringify([definition.id, definition.name, text(definition.appId).toLowerCase(), definition.enabled === true, definition.browser, definition.profile, definition.url, definition.command]) : ""
}
// Lower-case application IDs of the enabled accounts: the only windows whose
// titles the widget reads.
function trackedAppIds(definitions) {
  var seen=Object.create(null)
  return (definitions || []).filter(function(d) { return d && d.enabled && text(d.appId) }).map(function(d) { return d.appId.toLowerCase() })
    .filter(function(id) { if (seen[id]) return false; seen[id]=true; return true }).sort()
}
function tracked(appIds, appId) { return (appIds || []).indexOf(text(appId).toLowerCase()) >= 0 }
// Comparable form of a window snapshot (identity is compared separately).
function signature(windows) {
  return JSON.stringify((windows || []).map(function(w) { return [text(w.appId), text(w.title), w.activated === true] }))
}
// The avatar letter: the name's first code point, upper-cased, so a name that
// starts with an emoji (a surrogate pair) never shows half of it.
function initial(name) {
  var first = text(name).codePointAt(0)
  return first === undefined ? "" : String.fromCodePoint(first).toUpperCase()
}
function launchArguments(account) {
  if (account.command.length) return account.command.slice()
  var args=account.browser === "omarchy-launch-webapp" ? [account.browser,account.url] : [account.browser,"--app="+account.url]
  if (account.profile) args.push("--profile-directory="+account.profile)
  return args
}
// The launch argv runs without a shell parsing it: sh only checks that the
// executable resolves (exit 127 otherwise, so the panel can report it), and
// setsid -f starts it in its own session with no inherited input or output, so
// the client outlives the popup and the shell.
var LAUNCH_SCRIPT = 'command -v -- "$1" >/dev/null 2>&1 || exit 127; exec setsid -f -- "$@" </dev/null >/dev/null 2>&1'
function launchCommand(args) {
  if (!Array.isArray(args) || !args.length || typeof args[0] !== "string" || !args[0].trim()) return null
  for (var i = 0; i < args.length; i++) if (typeof args[i] !== "string" || args[i].indexOf("\0") !== -1) return null
  return ["sh", "-c", LAUNCH_SCRIPT, "foamy-teams"].concat(args)
}
if (typeof module !== "undefined") module.exports={titleState:titleState,accountsForWindows:accountsForWindows,summary:summary,primaryAccount:primaryAccount,displayedAccounts:displayedAccounts,candidates:candidates,accountSignature:accountSignature,trackedAppIds:trackedAppIds,tracked:tracked,signature:signature,initial:initial,launchArguments:launchArguments,launchCommand:launchCommand}
