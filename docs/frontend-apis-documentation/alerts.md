# Alerts

**Base URL:** `http://localhost:8000/api/organizations/<organization_id>`  
**Every call:** `Authorization: Bearer <access token>`, JSON body, and a trailing slash.  
**Errors, paging and formats:** [basics.md](basics.md)  
**Scope:** answers are for one organization. Leave out `?branch=` for all its sites combined, or send `?branch=<uuid>` for one site.

AI boxes send the alerts and photos. All times are UTC: show them in the branch's `effective_time_zone`.

| API | Permission |
|---|---|
| `GET /alerts/` | `alert::List` |
| `GET /alerts/summary/` | `alert::List` |
| `GET /alerts/<uuid>/` | `alert::Read` |
| `GET /alerts/<uuid>/photo/?token=...` | signed link (from `photo_url`) or `alert::Read` |
| `POST /alerts/<uuid>/resolve/` `{ "status": "resolved" \| "false_alarm", "note"? }` | `alert::Resolve` |
| `POST /alerts/<uuid>/decide/` `{ "decision": "no_issue" \| "problem", "note"? }` | `alert::Decide` |
| `POST /alerts/mark-read/` `{ "uuids": [...] }` or `{ "all": true }` → `{ "marked": 3 }` | `alert::List` |
| `POST /alerts/<uuid>/mark-unread/` → the alert | `alert::List` |

Filters (list and summary): `?status=open|resolved|false_alarm|reviewed` (`reviewed` = `resolved` and `false_alarm` together),
`?decision=waiting|no_issue|problem` (list only; `waiting` = reviewed, but no final decision yet),
`?type=no_ppe|danger_zone|near_machine|crane_zone|after_hours|fire_smoke|camera_tamper|midday_heat`,
`?severity=low|medium|high|critical`, `?branch=`, `?section=`, `?camera=`, `?zone=` (uuids),
`?from=`, `?to=` (date `2026-12-26` or UTC time, on when it happened), `?search=` (number `1043` or `ALR-1043`,
camera, zone, section), `?shadow=false|true|all` (default `false`: shadow-mode alerts are hidden), `?setup=false|true|all`
(default `all`; only super admins get setup alerts),
`?since=<time>` (received after). List only: `?read=false` (only new ones) or `?read=true`. Newest first, paged.

```json
{ "uuid": "7f3c1a52-...", "number": 1043, "type": "no_ppe", "type_label": "No PPE", "rule": "R1",
  "severity": "medium", "status": "open", "is_read": false,
  "created_at": "2026-12-26T10:15:30.250Z", "received_at": "2026-12-26T10:15:31.020Z",
  "camera_uuid": "68bd74c7-...", "camera_name": "Entrance Gate",
  "zone_uuid": null, "zone_name": null, "zone_type": null, "zone_points": null,
  "branch_uuid": "fd18ad8d-...", "branch_name": "Riyadh North Site", "section_name": "Gate",
  "confidence": 0.91, "detail": "No hard hat",
  "photo_url": "http://.../alerts/<uuid>/photo/?token=...", "shadow": false, "setup": false,
  "resolved_by": null, "resolved_by_name": null, "resolved_by_role": null, "resolved_at": null, "note": "",
  "decision": null, "decision_note": "", "decided_by": null, "decided_by_name": null, "decided_by_role": null,
  "decided_at": null }
```

- `created_at` = when it happened on site. `received_at` = when it reached the backend.
- Second line under the alert name: `ALR-{number} · {rule}`, e.g. `ALR-1041 · R4` (`rule` is `Extra` for
  `midday_heat`).
- Show the number as `ALR-` + `number`. `camera_name` / `zone_name` stay even if the camera or zone is deleted
  (then `camera_uuid` / `zone_uuid` are `null`).
- **Live alerts:** poll `GET /alerts/?since=<newest received_at you have>` every 5 s. Use `received_at`,
  not `created_at`: a late batch can carry older times.
- **Photo:** put `photo_url` straight into `<img src>`; it works for 10 minutes without the login header.
  Reload the alert for a fresh link. `null` until the photo arrives.
- **Detail** (`GET /alerts/<uuid>/`) adds `data` (the box's raw data), `track_id`, `box_name`.
- **Resolve** works only on `open` alerts (`409` otherwise) and records who and when.
  `resolved_by_role` is the label to show, e.g. `Safety officer` (the user's role now).
- **Final decision:** after an alert is marked, the site manager or safety officer decides `no_issue` or `problem`.
  See [shadow-mode.md](shadow-mode.md#4-make-the-final-decision).
- **Open and Reviewed tabs:** `?status=open` and `?status=reviewed`. A marked alert moves from Open to Reviewed.
- **Who sees what:** every list, total, detail and photo contains only the alerts the user may see. Shadow alerts need
  `alert::ReadShadow`, setup alerts need `alert::ReadSetup`. Others are left out of lists and answer `404`.
- **Shadow mode review:** add `?shadow=true` to see the alerts saved while a site is in shadow mode.
- **Summary** answers `{ "open", "critical_open", "resolved", "false_alarm", "reviewed", "waiting_decision", "unread", "by_type": { "no_ppe": 30, ... } }`.
  It ignores `?status` and never counts shadow alerts.
- **New / read (per user):** `is_read: false` = this user has not opened it yet. Opening it (`GET /alerts/<uuid>/`)
  marks it read **for that user only**: other users still see it as new. Show new rows in bold or with a dot.
  The bell number = `summary.unread`. "Mark all as read" = `POST /alerts/mark-read/` `{ "all": true }`.

| `type` | `type_label` | `rule` | Severity | Example `detail` | Box sends it now? |
|---|---|---|---|---|---|
| `no_ppe` | No PPE | R1 | medium | No hard hat / No vest / No hard hat or vest | Yes |
| `danger_zone` | Danger zone | R2 | high | In zone for 4 s | Not yet |
| `near_machine` | Near machine | R3 | critical | Near excavator | Not yet |
| `crane_zone` | Crane zone | R4 | critical | Under crane, lift on | Not yet |
| `after_hours` | After hours | R6 | medium | Person on site / Car on site | Yes (switched off for now) |
| `fire_smoke` | Fire or smoke | R7 | critical | Fire / Smoke (whole camera, no zone) | Yes |
| `camera_tamper` | Camera tamper | R8 | high | View blocked / Blurred / Camera moved | Not yet |
| `midday_heat` | Midday heat | Extra | low | Outdoor work at midday | Not yet |

People count (R5) is not an alert: it is on the In / Out page.
