// Window context (the chat or person name from a Teams title) is off by default:
// it is readable by anyone watching a shared screen while the popup is open.
var defaults={accounts:[],showCount:true,hideWhenClosed:false,showContext:false,showClosed:true,unreadFirst:false,defaultAccount:""}
// foamy-kit FoamyPrefs schema (FoamyPrefsQueue saves and reads through it).
var fields=[
  {key:"accounts",type:"array",maxItems:32,defaultValue:[],validate:function(v) { var e=accountError(v); return e==="" ? true : e }},
  {key:"showCount",type:"boolean",defaultValue:true},
  {key:"hideWhenClosed",type:"boolean",defaultValue:false},
  {key:"showContext",type:"boolean",defaultValue:false},
  {key:"showClosed",type:"boolean",defaultValue:true},
  {key:"unreadFirst",type:"boolean",defaultValue:false},
  {key:"defaultAccount",type:"string",maxLength:80,defaultValue:""}
]
function accountText(value, maxLength) {
  return typeof value === "string" && value.length <= maxLength && !/[\x00-\x1f\x7f]/.test(value)
}

function launchError(account) {
  if (!accountText(account.profile, 256)) return "Enter a valid browser profile."
  if (!accountText(account.browser, 256) || !account.browser || /\s/.test(account.browser)) return "Enter a browser executable without arguments."
  if (!accountText(account.url, 2048) || !/^https:\/\/[^\s/?#]+(?:[/?#][^\s]*)?$/.test(account.url)) return "Enter an HTTPS Teams URL."
  var args = account.command
  if (!Array.isArray(args) || args.length > 64 || args.some(function(v) {
    return typeof v !== "string" || v.length > 4096 || v.indexOf("\x00") >= 0
  }) || (args.length && !args[0].trim())) return "Enter a JSON array of command arguments, or []."
  return ""
}

function accountError(accounts) {
  if (!Array.isArray(accounts) || accounts.length > 32) return "Use at most 32 accounts."
  var ids = new Set(), appIds = new Set()
  for (var account of accounts) {
    if (!account || typeof account !== "object" || Array.isArray(account)) return "Invalid account."
    if (typeof account.id !== "string" || !/^[a-zA-Z0-9_-]{1,80}$/.test(account.id) || ids.has(account.id)) return "Account IDs must be unique."
    ids.add(account.id)
    if (!accountText(account.name, 120) || !account.name.trim()) return "Enter an account name."
    if (!accountText(account.appId, 512) || !account.appId.trim()) return "Choose a window or enter its application ID."
    var appId = account.appId.toLowerCase()
    if (appIds.has(appId)) return "This application ID is already assigned to an account."
    appIds.add(appId)
    if (typeof account.enabled !== "boolean") return "Invalid account."
    var error = launchError(account)
    if (error) return error
  }
  return ""
}
// A missing or null list is no list, as the kit's FoamyPrefs.storedProblem reads it.
function configurationError(settings) { return settings && settings.accounts!==undefined && settings.accounts!==null ? accountError(settings.accounts) : "" }
if (typeof module!=="undefined") module.exports={defaults:defaults,fields:fields,accountError:accountError,configurationError:configurationError}
