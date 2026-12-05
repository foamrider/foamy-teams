# Foamy Teams

Microsoft Teams account switching and unread status.

![Foamy Teams panel: three demo accounts, one with 3 unread messages and one closed](preview.png)

## Install

Requires Omarchy 4.5 or 4.6 with Quickshell's Wayland
toplevel support and a browser or client that opens Teams in separate account
windows. No Microsoft API credentials are required. Python 3 is used only by the
development tests.

```sh
omarchy plugin add https://github.com/foamrider/foamy-teams.git --enable
```

Remove the previous Teams widget from the bar when replacing it.

## Use

1. Open Teams in a separate browser profile for each account.
2. Left-click the widget, open the cog, and choose **Add account**.
3. Select the open Teams window, give the account a name, and set its browser profile.
4. Select an account in the panel to focus its window or launch it.

Unread counts appear in red badges beside the account name. Markers in the
theme's green identify running accounts, which show a window icon (**Focus**);
closed accounts have a dimmed name and a play icon (**Launch**). The verb shows
on the row under the cursor. If the launcher can't be started, or no matching
window appears within 15 seconds, the panel shows an error. One account
launches at a time on all monitors: while it starts, the other closed accounts
are shown as unavailable. Right-click the
widget to open settings.
Middle-click opens your selected default account, or the account with the most
unread messages, preferring focused and running accounts when counts are equal.

In the panel, use the arrow keys or H/J/K/L to move the cursor, Enter or Space
to open the selected account, S for settings, Tab or Shift+Tab to switch to the
neighbouring bar panel, and Escape to close. In Settings, Tab moves between
fields and Escape goes back.

IPC (`omarchy-shell foamy.teams <fn>` on 4.5, `qs ipc call foamy.teams <fn>`):
`open`, `close`, `toggle`, `settings`.

### Settings

Rename, reorder, disable, or remove accounts in the cog menu. Configure the bar
count, visibility when all accounts are closed, window context, closed-account
rows, unread-first sorting, and the middle-click account.

**When all accounts are closed** offers **Dim** (the default) or **Hide**, like
Train's outside-schedule options. Dim keeps the icon clickable for launching
Teams or opening settings. Any open window belonging to an enabled account
restores the normal icon, even when that window is not focused. Hide keeps
setup, invalid configuration, and an already open panel reachable.
Existing `hideWhenClosed` settings are preserved (`false` = Dim, `true` = Hide).

**Show window context** is off by default. When on, each running account shows
the chat or person name from its window title, which anyone watching a shared
screen can read while the panel is open.
Settings are saved on the `foamy.teams` widget entry in Omarchy's `shell.json`.
No accounts or machine-specific profiles are included in the plugin defaults.
If a hand edit of `shell.json` leaves an account invalid, Settings names the
problem and blocks account changes until the file is fixed, so a save can't
replace the other stored accounts. The other settings still save.

The window picker copies the application's ID. It cannot discover Microsoft
account identities or infer which browser profile launches a window. Each
account needs a distinct application ID; you can also enter it manually.
Removing an account removes only its plugin configuration, not its browser profile.

The default launcher is `omarchy-launch-webapp`. Other browser executables must
support Chromium's `--app=URL` and `--profile-directory` arguments. A blank
profile uses the browser's default. For another client, enter **Advanced launch
arguments** as a JSON array, such as `["example-client", "--profile", "work"]`.
This overrides the browser, profile, and URL fields. Arguments are passed
directly, without a shell. The plugin does not create profiles or sign in.

### Unread counts

Counts come from a leading `(N)` in matched window titles. A recognized Microsoft
Teams title without this prefix is treated as zero. Closed windows, sign-in
pages, and unrecognized titles have an unknown count. This uses window titles,
not the Microsoft message API; title changes can make counts unavailable or
incomplete. The displayed window context is not a preview of the unread message.

Multiple windows for an account use the highest reported count to avoid double
counting. Opening the panel does not mark messages read. Window changes update
reactively, without polling or background Teams requests.

To find your accounts' windows, the widget reads the application ID of every
open window. It reads the title and focus state only of windows whose
application ID belongs to an enabled account. The one exception is the
Settings window picker: while Settings is open, it also reads every window's
title, only to offer the windows whose application ID contains "teams" or whose
title contains "Microsoft Teams", and it lists their application IDs, not their
titles. It drops that list when Settings closes. Window titles stay in memory
and are never saved; the picker saves only the application ID you choose, with
the account. Title changes are coalesced for 250 ms, and one tracker serves
every monitor's bar.

## Development

`kit/` holds shared components copied from [foamy-kit](https://github.com/foamrider/foamy-kit); edit them there, not here.

Run every check (linters, formatters, kit checks and the tests in
`tests/suite.sh`) with:

```sh
mise install                # once: the pinned tools
tests/validate.sh           # everything; needs foamy-kit (FOAMY_KIT, default ~/GitHub/Personal/foamy-kit)
tests/validate.sh --ci      # node tests and host-free checks only
tests/validate.sh --fast    # skips the offscreen Quickshell tests
```

The suite runs `node tests/model.test.js`, `node tests/i18n.test.cjs`,
`node tests/launch.test.js`, foamy-kit's `preview/i18n_runtime.py .` and
`python3 tests/runtime.py` (offscreen, two bars).

The tests target Omarchy 4.5: the installed `/usr/share/omarchy/shell`, or
another shell tree in `FOAMY_HOST_45`.

Shared components (popup, header, settings page, icons, i18n) come from
[foamy-kit](https://github.com/foamrider/foamy-kit) as stamped copies in `kit/`;
don't edit them here. `preview/Preview.qml` renders mock states with the kit's
preview harness; the screenshot uses demo accounts.

## Remove

```sh
omarchy plugin remove foamy.teams
```

Browser profiles, Teams accounts, open windows, and sign-in sessions remain
unchanged. Removing the widget does not sign out or delete browser data.

Omarchy manages the plugin entry in `shell.json`. Packages and data outside
the plugin directory are retained unless you remove them separately.

## License

Licensed under [MIT](LICENSE), with [Omarchy](LICENSE-OMARCHY) and
[Lucide](LICENSE-LUCIDE) notices.

Provided **as is**, without warranty or guaranteed support. Use at your own risk.

Language follows **Omarchy → Setup → Language**. Plugin language overrides are no longer used. Missing translations fall back to English.

Translation checks: foamy-kit's `preview/i18n_runtime.py .` checks live language switching on the installed shell. Set `FOAMY_HOST_45` to check another Omarchy shell tree.
