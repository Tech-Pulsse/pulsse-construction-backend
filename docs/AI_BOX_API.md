# AI box API guide

Everything the AI box needs to talk to the backend, in one file.

| Part | API | What to do |
|---|---|---|
| 1 | `POST /api/edge/cameras/<camera_id>/status/` | **New work:** report whether each camera's video is working |
| 2 | `GET /api/edge/config/` | Reference: get cameras, zones and work hours |
| 3 | `POST /api/edge/events/` and `POST /api/edge/events/<event_id>/photo/` | Reference: send alerts, people counts and photos |

Every call uses the box token: `Authorization: Bearer box_...`. The backend finds the site from the token.
You get the token and the backend address separately; they are not in this file.

## Part 1. Camera status (new: please build this)

How the AI box tells the backend whether each camera's video is working. The backend endpoint is
ready; the box needs to call it.

Without these calls a camera shows as **inactive** in the web app, even when the box is reading its video.

### Request

```http
POST /api/edge/cameras/<camera_id>/status/
Authorization: Bearer box_...
Content-Type: application/json

{ "stream_status": "active" }
```

- `camera_id`: the camera's `camera_id` from `GET /api/edge/config/`.
- Token and base address: the same as for the config and events APIs.
- One camera per call. Keep the slash at the end of the address.

Answer (`200`):

```json
{ "stream_status": "active" }
```

### When to send each status

| `stream_status` | Send when | Web app shows |
|---|---|---|
| `connecting` | The box starts opening the stream | Inactive |
| `active` | The first video frame is decoded, not only when the connection opens | **Active** |
| `disconnected` | Video was working, then stopped. The box is trying again | Inactive |
| `error` | The stream cannot be opened: wrong password, wrong address, unsupported video | Inactive |
| `stopped` | The box stops reading on purpose, for example when it shuts down | Inactive |
| `paused` | The box pauses reading for a short time and will continue | Inactive |
| `inactive` | The camera is not being read, for example `is_active: false` in the config | Off if the camera is turned off, otherwise Inactive |

Values are lowercase. Any other value gets `400`.

### Rules for the box

1. **Send on change.** One call each time a camera's status changes.
2. **Send all cameras again after a box restart.** The backend keeps the last status it received.
3. **Repeat the current status every 60 seconds** (suggested). This corrects any call that was lost.
   The backend saves the time of each call.
4. **When the config changes a camera's `stream_url`,** close the old stream, send `connecting`, open the
   new one, then send `active` or `error`.
5. **Avoid flicker.** Wait about 10 seconds without frames (suggested) before sending `disconnected`.
6. **Never let this call block video or alerts.** Use a short timeout (suggested: 5 seconds). If it fails,
   send only the newest status later, not a list of old ones.
7. **Never write `stream_url` to a log.** It holds the camera password.

If the box loses power, it cannot send `disconnected`. The backend has no automatic timeout today, so the
camera keeps its last status until the box reports again.

### Errors

| Status | Meaning | Box does |
|---|---|---|
| `400` | `stream_status` is missing or not in the table | Fix the value; do not retry the same call |
| `401` | Wrong or missing token | Stop and log it |
| `403` `box_inactive` | Box, site or organization is turned off | Stop, as with the config API |
| `404` | Not a camera of this box's site, or it was deleted | Load the config again |
| `5xx` / timeout | Server or network problem | Try again later with the newest status |

### Example

```bash
curl -X POST "$BACKEND_URL/api/edge/cameras/$CAMERA_ID/status/" \
  -H "Authorization: Bearer $BOX_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"stream_status": "active"}'
```

### Done when

- [ ] Start the box with a working camera: the web app shows it as Active.
- [ ] Unplug the camera: it changes to Inactive.
- [ ] Plug it in again: it returns to Active without a box restart.
- [ ] Set a wrong camera password: the box sends `error`, and other cameras keep working.
- [ ] Change the camera address in the web app: the box opens the new stream without a restart.
- [ ] Stop the backend for 2 minutes: video and alerts continue, and the right status arrives afterwards.

## Part 2. Config: cameras, zones and work hours (reference)

What the backend serves to the AI box. Built from the box team's proposal (26 Dec 2026); the differences
are listed at the end of this part.

### Request

```http
GET /api/edge/config/?version=42
Authorization: Bearer box_...
```

The backend finds the site from the token, never from the request: a box only ever reads its own site.

| Answer | When |
|---|---|
| `200 {"changed": false, "version": 42}` | `version` is the site's current version |
| `200` full config (below) | `version` is missing, different or not a number (first start) |
| `401` `box_token_invalid` | Missing or wrong token. Keep the last config, retry |
| `403` `box_inactive` | Box, site or organization turned off. Stop sending alerts |

### Full config

```json
{
  "changed": true,
  "version": 43,
  "updated_at": "2026-12-26T08:15:00Z",
  "box": { "box_uuid": "...", "box_name": "AI box 1", "organization_id": "1",
           "location_id": "fd18ad8d-...", "location_name": "Riyadh North Site" },
  "shadow_mode": { "enabled": true, "until": "2027-01-02T00:00:00+03:00" },
  "work_hours": {
    "time_zone": "Asia/Riyadh",
    "source": "branch",
    "opening_hours": { "saturday": { "open": "07:00", "close": "18:00" }, "friday": "closed" },
    "holidays": { "2027-02-22": "Founding Day" },
    "special_hours": [ { "name": "Ramadan", "from": "2027-02-08", "to": "2027-03-09",
                         "open": "09:00", "close": "15:00" } ]
  },
  "cameras": [
    { "camera_id": "...", "name": "Main gate", "section": "Gate",
      "stream_url": "rtsps://user:pass@10.0.0.21:322/stream1",
      "is_active": true, "is_main_entrance": true,
      "zones": [
        { "zone_id": "...", "name": "Gate work area", "zone_type": "work",
          "points": [[0.10, 0.40], [0.90, 0.40], [0.95, 0.98], [0.05, 0.98]],
          "services": ["ppe", "after_hours", "fire_smoke"], "is_outdoor": true },
        { "zone_id": "...", "name": "Main gate line", "zone_type": "count_line",
          "points": [[0.02, 0.93], [0.98, 0.93]], "in_side": "right",
          "services": ["people_count"], "is_outdoor": true },
        { "zone_id": "...", "name": "Crane drop area", "zone_type": "crane",
          "points": [[0.20, 0.30], [0.50, 0.30], [0.50, 0.70], [0.20, 0.70]],
          "services": ["ppe"], "is_outdoor": true,
          "crane": { "name": "Tower crane 1", "lift_on": false,
                     "changed_at": "2026-12-26T08:10:12Z", "changed_by": "manager" } }
      ] }
  ]
}
```

| Field | Notes |
|---|---|
| `updated_at` | UTC. When the version last went up |
| `shadow_mode.until` | Site time, or `null`. Switch to live at this time even if the next pull is late |
| `work_hours.source` | `branch` (the site's own hours), `organization` (the company's hours) or `default` (Sat–Thu 07:00–18:00, Friday off) |
| `special_hours` | Replace `opening_hours` on work days in their dates. Days off stay closed (weekday `closed` or missing, or a holiday). Never overlap |
| `cameras` | Every camera of the site, **including** `is_active: false` (stop reading those) |
| `zones` | Active zones only. `in_side` only on count lines; `crane` only on crane zones |
| `points` | 0 to 1 from the top-left corner. Areas: 3–50 points, edges never cross. Lines: 2 points |
| `crane.changed_by` | Role key of the person who switched it (`manager`, `admin`, `owner`), or `null` |
| `stream_url` | Holds camera passwords: HTTPS only, keep it in memory, never in logs |

`services` per zone type: `ppe` danger/work/crane · `intrusion` danger · `vehicle_proximity` work/danger ·
`occupancy` work/danger/muster · `people_count` count_line · `fire_smoke`, `after_hours`, `dwell_time`, `fall`
any area · `midday_heat` any area with `is_outdoor: true`.

### When the version goes up

Raised by 1 automatically, whatever made the change (web, admin, bulk save):

| Change | Raises |
|---|---|
| Camera added, deleted, or any field changed (a move raises both sites) | Yes |
| Zone added, deleted or changed, including the crane lift switch | Yes |
| Section renamed or deleted | Yes |
| Site name, time zone, opening hours, holidays, special hours, shadow mode, active | Yes |
| Organization time zone or opening hours (for sites without their own) | Yes |
| Box renamed | Yes |
| Box's own stream status reports, `last_seen_at`, stream token rotation | No |
| Site address, manager, capacity and other details | No |

### Differences from the proposal

| Proposal | Built | Why |
|---|---|---|
| `crane.changed_by: "supervisor"` | Role key, e.g. `"manager"` | Supervisors are the Site manager role |
| — | Zones with `is_active: false` are left out | The box should not run them |

## Part 3. Events, people counts and photos (reference)

How the AI box sends alerts, people counts and photos. Built from the box team's
"Events and alerts API" spec (26 Dec 2026); differences are listed at the end of this part.
Same login as the config API: `Authorization: Bearer box_...`.

### 1. Events: `POST /api/edge/events/`

```json
{ "events": [
  { "event_id": "7f3c1a52-...", "event_type": "no_ppe", "box_id": "ai-box-1",
    "site_id": "fd18ad8d-...", "camera_id": "68bd74c7-...", "time": "2026-12-26T10:15:30.250Z",
    "data": { "zone_id": null, "missing": ["hard_hat"], "duration_s": 15.2 },
    "track_id": 12, "confidence": 0.912, "photo": "20261226T101530Z_t12_7f3c1a52.jpg",
    "status": "new", "shadow": false }
] }
```

1 to 200 events per call. Answer (`200`):

```json
{ "accepted": 198, "duplicates": 1,
  "rejected": [ { "event_id": "...", "error": "camera_id is not a camera of this site" } ] }
```

| Status | Meaning | Box does |
|---|---|---|
| `200` | Batch done. Rejected events are listed, the rest are saved | Move on; log the rejected ones |
| `400` | Not `{"events": [...]}`, empty, or over 200 | Log and skip the batch |
| `401` | Wrong or missing token | Stop; keep events in Kafka |
| `403` | Box, site or organization inactive | Stop; keep events in Kafka |
| `5xx` / timeout | Server problem | Send the **same batch again**: safe |

**Safe to repeat:** an `event_id` already saved (or repeated in the same batch) counts as a duplicate and is left alone.

**Same alert again:** an alert within 5 minutes of a saved one also counts as a duplicate and is not saved. "Same" means
the same camera, zone, type, detail text, `track_id` and shadow value. Its photo is accepted with `200` but not saved.
If the problem continues after 5 minutes, a new alert is saved.

#### Checks on each event

| Field | Rule |
|---|---|
| `event_id` | uuid |
| `event_type` | `no_ppe`, `danger_zone`, `near_machine`, `crane_zone`, `after_hours`, `fire_smoke`, `camera_tamper`, `midday_heat`, `people_count` |
| `site_id` | Must be the token's site |
| `camera_id` | A camera uuid of that site (any name like `cam-dev-01` is rejected) |
| `time` | ISO 8601 **with** time zone, e.g. `...Z` |
| `data` | Object. `data.zone_id`: `null` or a zone of that camera |
| `confidence` | `null` or 0 to 1 |
| `track_id` | `null` or a whole number |
| `shadow` | `true` = saved but hidden. Also hidden when the site itself is in shadow mode |

Never stored: `face_id`, `face_visitor_id`, `visitor_face_id`, `gender`, `name`, `person_name`,
`employee_id`, `visitor_type`. Dropped with a warning in the server log.

#### People count (`people_count`)

```json
"data": { "period_s": 60, "inside": 1, "zones": [],
          "gates": [ { "gate_id": "c424e7bf-...", "in": 1, "out": 1 } ] }
```

- `gate_id` must be a **count-line zone** of that camera; `in` / `out` whole numbers ≥ 0; `period_s` 1–3600.
- One row per gate. `time` is the end of the period.
- `inside` and `zones` are not stored: the backend works out "inside now" itself.

#### What the backend adds

| Alert type | Severity | Detail text |
|---|---|---|
| `no_ppe` | medium | "No hard hat", "No vest", "No hard hat or vest" |
| `danger_zone` | high | "In zone for 4 s" |
| `near_machine` | critical | "Near excavator" |
| `crane_zone` | critical | "Under crane, lift on" |
| `after_hours` | medium | "Person on site", "Car on site" |
| `fire_smoke` | critical | "Fire", "Smoke" |
| `camera_tamper` | high | "View blocked", "Blurred", "Camera moved" |
| `midday_heat` | low | "Outdoor work at midday" |

Each alert also gets a number per organization (ALR-1001, ALR-1002, ...) and status `open`.

### 2. Photo: `POST /api/edge/events/<event_id>/photo/`

Multipart, one field `photo`, JPEG, at most 2 MB.

| Status | Meaning |
|---|---|
| `200` `{"event_id": "..."}` | Saved. Sending again replaces it (one file) |
| `404` | Alert not saved yet, or not this site's. Try again in a few seconds |
| `400` | Missing field or not a JPEG |
| `413` | Larger than 2 MB |

Stored at `media/alerts/<organization_id>/<branch_uuid>/<yyyy>/<mm>/<event_id>.jpg`, never as a public link.
Alerts and photos are kept until the alert is deleted; its photo file is deleted with it.

### Differences from the spec

| Spec | Built | Why |
|---|---|---|
| Inactive box → `401` | `403` `box_inactive` | Same as the config API; the box stops on both |
| `?since=` on the event time | On the **arrival** time (`received_at`) | A late batch has older event times and would be missed |
| — | Camera, zone and gate names are copied onto each row | Alerts still read well after a camera or zone is deleted |
