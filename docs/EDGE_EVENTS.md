# AI box events API

How the AI box sends alerts, people counts and photos. Built from the box team's
"Events and alerts API" spec (26 Dec 2026); differences are listed at the end.
Same login as the config API: `Authorization: Bearer box_...`.

## 1. Events: `POST /api/edge/events/`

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

### Checks on each event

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

### People count (`people_count`)

```json
"data": { "period_s": 60, "inside": 1, "zones": [],
          "gates": [ { "gate_id": "c424e7bf-...", "in": 1, "out": 1 } ] }
```

- `gate_id` must be a **count-line zone** of that camera; `in` / `out` whole numbers ≥ 0; `period_s` 1–3600.
- One row per gate. `time` is the end of the period.
- `inside` and `zones` are not stored: the backend works out "inside now" itself.

### What the backend adds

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

## 2. Photo: `POST /api/edge/events/<event_id>/photo/`

Multipart, one field `photo`, JPEG, at most 2 MB.

| Status | Meaning |
|---|---|
| `200` `{"event_id": "..."}` | Saved. Sending again replaces it (one file) |
| `404` | Alert not saved yet, or not this site's. Try again in a few seconds |
| `400` | Missing field or not a JPEG |
| `413` | Larger than 2 MB |

Stored at `media/alerts/<organization_id>/<branch_uuid>/<yyyy>/<mm>/<event_id>.jpg`, never as a public link.
Alerts and photos are kept until the alert is deleted; its photo file is deleted with it.

## Differences from the spec

| Spec | Built | Why |
|---|---|---|
| Inactive box → `401` | `403` `box_inactive` | Same as the config API; the box stops on both |
| `?since=` on the event time | On the **arrival** time (`received_at`) | A late batch has older event times and would be missed |
| — | Camera, zone and gate names are copied onto each row | Alerts still read well after a camera or zone is deleted |
