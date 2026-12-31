# AI box config API

What the backend serves to the AI box. Built from the box team's proposal (26 Dec 2026); the differences
are listed at the end.

## Request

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

## Full config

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

## When the version goes up

Raised by 1 automatically (`apps/edge/signals.py`), whatever made the change (web, admin, bulk save):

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

## Differences from the proposal

| Proposal | Built | Why |
|---|---|---|
| `crane.changed_by: "supervisor"` | Role key, e.g. `"manager"` | Supervisors are the Site manager role |
| — | Zones with `is_active: false` are left out | The box should not run them |

## Still open

- Picture for the zone setup screen (box upload or a frame from the live stream).
- `stream_url` encryption at rest.
