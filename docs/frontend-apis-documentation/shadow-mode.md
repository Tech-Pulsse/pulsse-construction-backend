# Pilot, shadow mode and who sees which alert

**Base URL:** `http://localhost:8000/api/organizations/<organization_id>`  
**Every call:** `Authorization: Bearer <access token>`, JSON body, and a trailing slash.  
**Errors, paging and formats:** [basics.md](basics.md)

## What is new

| # | Change | Section |
|---|---|---|
| 1 | Alerts are shown by role: setup, shadow or live | [Who sees which alert](#who-sees-which-alert) |
| 2 | New field `setup` and filter `?setup=` on alerts | [2. Show the alerts](#2-show-the-alerts) |
| 3 | New role **Supervisor** (`supervisor`): sees and marks alerts | [Who can do what](#who-can-do-what) |
| 4 | New step: the **final decision** on a marked alert | [4. Make the final decision](#4-make-the-final-decision) |
| 5 | "Stop now" in a pilot no longer clears the shadow mode dates | [1. Set the dates](#1-set-the-pilot-and-shadow-mode-dates) |
| 6 | **Fix:** "Cancel plan", "Stop now" and "Remove" must ask first and offer "Undo" | [Turn off safely](#turn-off-safely-fix-needed) |

The AI box needs no change. It sends every alert as before, and the backend decides who sees it.

## What it is

- **Pilot:** the first trial on a client's site, about 14 weeks.
- **Shadow mode:** a test period for one branch (site). Alerts are saved, but only the site team sees them. The supervisor
  marks each alert, then the site manager or safety officer makes the final decision.

Both start and end by themselves on the dates the super admin sets.

**Example:** a flag at the gate looks like a person every night. The supervisor marks these alerts as false alarms, the
safety officer confirms "No issue", and the camera setup is corrected. When shadow mode ends, new alerts are live and the
flag is no longer a problem.

## What to build

| # | Page | Change |
|---|---|---|
| 1 | Branch edit | **Super admin only:** start and end dates for the pilot and for shadow mode, and a "Stop now" button |
| 2 | Branch list and details | A "Pilot" badge when `pilot_mode` is `true`, and a "Shadow mode" badge when `shadow_mode` is `true`, with the end date |
| 3 | Branch list and details | Start date, current week and stage, e.g. "Started 3 Jan 2027 · Week 6 of 14 · Shadow mode, week 2 of 4" |
| 4 | Alerts | A Live / Shadow switch, only for users with `alert::ReadShadow`. A "Setup" badge when `setup` is `true` |
| 5 | Alerts | Two tabs: **Open** and **Reviewed** |
| 6 | Alert details | Show who reviewed it: name, role, time and note |
| 7 | Alert details | On `404`, show "Alert not found" and a link back to the list |
| 8 | Alert details | "No issue" and "Still a problem" buttons with a note, for users with `alert::Decide` |
| 9 | Alerts, Reviewed tab | A filter "Waiting for decision", and the decision on each row |
| 10 | Alerts, empty list | Without `alert::ReadSetup`, when the branch has `pilot_stage: "setup"`, show "This site is being set up. Alerts will appear later." |
| 11 | Add Organization | Add the roles **Supervisor** (`supervisor`) and **Safety officer** (`safety_officer`) to the role dropdown |
| 12 | Branch edit | **Fix:** ask before "Cancel plan", "Stop now" and "Remove", then offer "Undo". See [Turn off safely](#turn-off-safely-fix-needed) |

## Who can do what

| Action | Permission to check | Roles by default |
|---|---|---|
| Set the pilot and shadow mode dates | `alert::Shadow` | Super admin only |
| See live alerts | `alert::List`, `alert::Read` | All |
| See shadow alerts | `alert::ReadShadow` | Super admin, Site manager, Supervisor, Safety officer |
| See setup alerts | `alert::ReadSetup` | Super admin only |
| Mark an alert as fixed or false alarm | `alert::Resolve` | Super admin, Owner, Admin, Site manager, Supervisor, Safety officer |
| Make the final decision | `alert::Decide` | Super admin, Site manager, Safety officer |

Show or hide buttons with `user.permissions` from login or `GET /api/auth/me/`, not with the role name.

The Supervisor and Safety officer see alerts and sites only. Calls for cameras, brands, cranes and In / Out answer `403`
for these roles, so hide those pages and the camera filter on the Alerts page.

## Who sees which alert

Each alert gets its kind when it arrives and **keeps it forever**, also after the site goes live.

| Kind | When the alert came | Fields | Who sees it |
|---|---|---|---|
| Setup | Pilot on, before shadow mode starts | `setup: true` | Super admin only |
| Shadow | Shadow mode on | `shadow: true` | Super admin, Site manager, Supervisor, Safety officer |
| Live | After shadow mode, or no pilot and no shadow mode | both `false` | Everyone |

- The backend does the hiding. Alerts a user may not see are missing from lists and totals, and answer `404`.
- `setup` and `shadow` are never `true` together.
- A pilot **without shadow mode dates** stays in setup until the pilot ends.
- Alerts saved before this rule was added keep their old kind.

**Example:** shadow mode runs from 26 January to 22 February.

| "No helmet" alert on | Kind | Who sees it |
|---|---|---|
| 5 January | Setup | Super admin |
| 10 February | Shadow | Super admin, Site manager, Supervisor, Safety officer |
| 1 March | Live | Everyone |

## 1. Set the pilot and shadow mode dates

In a pilot, shadow mode is usually weeks 5 to 8. It can also be used without a pilot.

`PATCH /branches/<uuid>/`

```json
{
  "pilot_from":   "2027-01-03T00:00:00+03:00",
  "pilot_until":  "2027-04-11T00:00:00+03:00",
  "shadow_from":  "2027-01-31T00:00:00+03:00",
  "shadow_until": "2027-02-28T00:00:00+03:00"
}
```

| Job | Send |
|---|---|
| Set or change any date | Only the dates that change |
| Start shadow mode now (no pilot, or from week 5) | `{ "shadow_from": null, "shadow_until": "2027-02-28T00:00:00+03:00" }` |
| Stop shadow mode now, or cancel a planned one | `{ "shadow_until": null }` |
| Remove the pilot dates | `{ "pilot_from": null }` (also clears `pilot_until`) |

What `{ "shadow_until": null }` does:

- **Shadow mode already started, pilot set:** it ends now and alerts go live. `shadow_from` stays, and `shadow_until` comes
  back as the time it stopped.
- **Planned only, or no pilot:** both dates become `null`. With a pilot, the site stays in setup.

Use `shadow_mode` and `pilot_stage` to know the state, not whether a date is `null`.

Send each date **with the time and the offset of the site**. The site's offset is in `utc_offset`. The mode ends exactly
at the end time, so `2027-02-28T00:00` means the last full day is 27 February.

Answer: `200` with the whole branch. Times come back in UTC.
This is the answer on 10 February 2027:

```json
{ "uuid": "fd18ad8d-...", "name": "North Site",
  "pilot_from": "2027-01-02T21:00:00Z", "pilot_until": "2027-04-10T21:00:00Z",
  "pilot_mode": true, "pilot_week": 6, "pilot_total_weeks": 14, "pilot_stage": "shadow",
  "shadow_from": "2027-01-30T21:00:00Z", "shadow_until": "2027-02-27T21:00:00Z",
  "shadow_mode": true, "shadow_week": 2, "shadow_total_weeks": 4,
  "effective_time_zone": "Asia/Riyadh", "utc_offset": "+03:00" }
```

| Field | Notes |
|---|---|
| `pilot_from`, `pilot_until` | When the pilot starts and ends. `pilot_until` can be `null`: no end yet |
| `pilot_mode` | **Read-only.** `true` while the pilot is on |
| `shadow_from` | When shadow mode starts. If you send only `shadow_until`, the backend sets this to now |
| `shadow_until` | When shadow mode ends. `null` = no shadow mode |
| `shadow_mode` | **Read-only.** `true` while shadow mode is on. Use this one for the badge |
| `pilot_week`, `shadow_week` | **Read-only.** The week now, from 1. `null` while that mode is off |
| `pilot_total_weeks`, `shadow_total_weeks` | **Read-only.** All the weeks, e.g. `14`. A part of a week counts as one. `null` when a date is missing |
| `pilot_stage` | **Read-only.** See below. `null` when `pilot_from` is not set |

| `pilot_stage` | Meaning | Show as |
|---|---|---|
| `not_started` | `pilot_from` is in the future | Pilot starts ... |
| `setup` | The pilot is on, shadow mode has not started. Only super admins see the alerts | Setup |
| `shadow` | Shadow mode is on | Shadow mode |
| `live` | The pilot is on and alerts are live | Live alerts |
| `finished` | The pilot has ended | Pilot finished |

Weeks are counted from the start date, not from Sunday or Monday: a pilot that starts on a Wednesday changes week every
Wednesday. If `pilot_total_weeks` is `null`, show only "Week 6".

What to show for shadow mode:

| When | Show |
|---|---|
| `shadow_mode` is `true` | "Shadow mode until ..." |
| `shadow_mode` is `false` and `shadow_from` is in the future | "Shadow mode starts ..." |
| Otherwise | Nothing. Use `pilot_stage` to know if alerts are live |

- **With a pilot, alerts before `shadow_from` are setup alerts:** only super admins see them. Without a pilot they are live.
- `GET /branches/` and `GET /branches/<uuid>/` return these fields to everyone who can see branches.
- Other users can still save the rest of the branch form. Leave the four dates out of their request.

Date rules (`400` when broken):

- The end must be after the start.
- `pilot_until` needs a `pilot_from`, and `shadow_from` needs a `shadow_until`.
- **With a pilot, shadow mode can start only from week 5:** 4 weeks after `pilot_from`, or later. It must end by
  `pilot_until`. "Start now" is refused before week 5 too, so disable that button until then.
- **Without a pilot, shadow mode can start at any time.**
- Moving `pilot_from` later is refused when shadow mode would then fall before week 5. Send the new shadow mode dates in
  the same request.

```json
{ "errors": { "shadow_from": ["With a pilot, shadow mode can start only from week 5 (31 Jan 2027)."] } }
```

### Turn off safely (fix needed)

**Problem:** on the Branch edit page, "Cancel plan", "Stop now" and "Remove" send the request on the first click. There is
no question and no way back, so one wrong click clears the dates and the super admin must type them again.

**File:** `src/components/shadowMode/TrialDatesSection.jsx`. The API does not change.

**1. Ask first.** Open a dialog, like the crane lift switch does. Send the request only after the user confirms.

| Button | Shown when | Dialog text | Confirm button | Send |
|---|---|---|---|---|
| Cancel plan | Shadow mode is planned | "Cancel shadow mode from 26 Jan to 22 Feb 2027? The dates will be cleared." | Cancel shadow mode | `{ "shadow_until": null }` |
| Stop now | `shadow_mode` is `true` | "Stop shadow mode now? New alerts will be live, and everyone will see them." | Stop shadow mode | `{ "shadow_until": null }` |
| Remove | `pilot_from` is set | "Remove the pilot dates?" and the line for the case below | Remove pilot | `{ "pilot_from": null }` |

The second button in each dialog is "Keep dates". It closes the dialog and sends nothing.

Add this line to the dialog when it fits:

| Button | When | Line to add |
|---|---|---|
| Cancel plan | The pilot is on (`pilot_mode` is `true`) | "The site stays in setup. Only super admins will see new alerts." |
| Remove | `pilot_stage` is `setup` | "New alerts will be live, and everyone will see them." |
| Remove | Shadow mode is on or planned | "The shadow mode dates stay." |

**2. Offer "Undo".** Keep the old dates before sending. After `200`, show a message with an "Undo" button for about
10 seconds, e.g. "Shadow mode cancelled. Undo". Undo sends the old dates back, exactly as the API gave them:

| After | Undo sends |
|---|---|
| Cancel plan, Stop now | `{ "shadow_from": "<old>", "shadow_until": "<old>" }` |
| Remove | `{ "pilot_from": "<old>", "pilot_until": "<old>" }` |

- Send both dates. With only `shadow_until`, shadow mode would start now instead of on the old date.
- Alerts that came between "Stop now" and "Undo" stay live. Only new alerts are shadow again.
- If Undo gets a `400`, show `errors` under the dates as usual.

**Done when:**

- One click on any of the three buttons never changes a date.
- "Keep dates" leaves everything as it was.
- "Undo" brings back the same dates, and the week line shows them again.

## 2. Show the alerts

`GET /alerts/`

| List | Query |
|---|---|
| Live, open | `?status=open` |
| Live, reviewed | `?status=reviewed` |
| Shadow, open | `?status=open&shadow=true` |
| Shadow, reviewed | `?status=reviewed&shadow=true` |
| Shadow, waiting for the final decision | `?decision=waiting&shadow=true` |
| Live and shadow together | `?shadow=all` |

- Without `shadow`, only live alerts are returned. Super admins also get setup alerts: use `?setup=false` to leave them
  out, or `?setup=true` for only those.
- Without `alert::ReadShadow`, `?shadow=true` gives an empty list.
- `reviewed` = `resolved` (Fixed) and `false_alarm` together.
- Each alert has `shadow: true` or `false`. Show a "Shadow" badge when it is `true`.
- Each alert also has `setup: true` or `false`. Show a "Setup" badge when it is `true`.
- `shadow` and `setup` take `true`, `false` or `all`.
- All other filters work with these, e.g. `&branch=<uuid>`.

**Tab numbers:** `GET /alerts/summary/` returns `open`, `reviewed` and `waiting_decision` for **live alerts only** (for super admins, setup alerts too). For the shadow tabs, use
`count` from the list, e.g. `GET /alerts/?status=open&shadow=true&page_size=1`.

## 3. Mark an alert

Live and shadow alerts are marked in the same way:

`POST /alerts/<uuid>/resolve/`

```json
{ "status": "false_alarm", "note": "Flag at the gate" }
```

`status` is `resolved` (Fixed) or `false_alarm`. `note` is optional, at most 2000 characters. Answer: `200` with the
alert, which now belongs in the Reviewed tab:

```json
{ "uuid": "7f3c1a52-...", "number": 1043, "status": "false_alarm", "shadow": true, "setup": false,
  "note": "Flag at the gate",
  "resolved_by": 7, "resolved_by_name": "Omar Ali", "resolved_by_role": "Supervisor",
  "resolved_at": "2027-02-10T06:15:00Z" }
```

These are only some of the fields. The full list is in [alerts.md](alerts.md). `resolved_by_role` can be `null`.
An alert can be marked only once: it cannot be opened again.

## 4. Make the final decision

After an alert is marked, the site manager or safety officer decides:

`POST /alerts/<uuid>/decide/`

```json
{ "decision": "no_issue", "note": "Ignore area added over the flag" }
```

| `decision` | Show as |
|---|---|
| `no_issue` | No issue |
| `problem` | Still a problem |

`note` is optional, at most 2000 characters. Answer: `200` with the alert. The first mark is kept:

```json
{ "uuid": "7f3c1a52-...", "status": "false_alarm", "note": "Flag at the gate",
  "resolved_by": 7, "resolved_by_name": "Omar Ali", "resolved_by_role": "Supervisor",
  "resolved_at": "2027-02-10T06:15:00Z",
  "decision": "no_issue", "decision_note": "Ignore area added over the flag",
  "decided_by": 9, "decided_by_name": "Sara Ali", "decided_by_role": "Safety officer",
  "decided_at": "2027-02-10T09:40:00Z" }
```

- `decision` is `null` until someone decides.
- Sending it again **replaces** the decision, note, name and time. Only the latest one is kept.
- It works for live and shadow alerts.

## Errors

| Status | When | What to do |
|---|---|---|
| `400` | A date was changed by someone who is not a super admin, or breaks a date rule | Show `errors` under each date |
| `400` | `status`, `decision`, `shadow` or `setup` has a wrong value | Fix the request |
| `403` | The role cannot see, mark or decide alerts | Hide the page or the button |
| `404` | Not found, belongs to another company, or this user may not see it | Show "not found" |
| `409` | Someone already marked this alert, or it is still open and cannot be decided yet | Show `message` and load the alert again |

```json
{ "message": "Shadow until: Only a super admin can change shadow mode.",
  "detail": "Shadow until: Only a super admin can change shadow mode.",
  "code": "invalid",
  "errors": { "shadow_until": ["Only a super admin can change shadow mode."] } }
```
