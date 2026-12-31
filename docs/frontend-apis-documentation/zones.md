# Zones

**Base URL:** `http://localhost:8000/api/organizations/<organization_id>`  
**Every call:** `Authorization: Bearer <access token>`, JSON body, and a trailing slash.  
**Errors, paging and formats:** [basics.md](basics.md)

Zones belong to one camera, so their URLs include it:

| API | Permission |
|---|---|
| `GET /cameras/<camera_uuid>/zones/` | `camera::Read` |
| `POST /cameras/<camera_uuid>/zones/` | `camera::Update` |
| `GET /cameras/<camera_uuid>/zones/<uuid>/` | `camera::Read` |
| `PATCH /cameras/<camera_uuid>/zones/<uuid>/` | `camera::Update` |
| `DELETE /cameras/<camera_uuid>/zones/<uuid>/` | `camera::Update` |
| `POST /cameras/<camera_uuid>/zones/bulk-save/` `{ "zones": [...] }` | `camera::Update` |
| `GET /zones/` (every zone in the organization) | `camera::List` |

A camera's zone list is **not paged**: it returns a plain array. `GET /zones/` is paged.

| Field | Type | Notes |
|---|---|---|
| `uuid` | uuid | Read-only |
| `name` | text, max 255 | **Required.** Unique on its camera (letter case ignored) |
| `zone_type` | text | **Required.** `danger`, `work`, `crane`, `muster` or `count_line` |
| `points` | list of `[x, y]` | **Required.** See below |
| `in_side` | `"left"`, `"right"` or `""` | Count lines only, and required for them |
| `services` | list of text | AI checks run in the zone. Default `[]`. See below |
| `is_outdoor` | bool | Default `false`. Needed for `midday_heat` |
| `is_active` | bool | Default `true`. Inactive zones are not sent to the AI box |
| `crane_name` | text | Crane zones only, e.g. `Tower crane 1` |
| `lift_on`, `lift_changed_at`, `lift_changed_by` | bool, datetime, user id | Read-only. Change only with the lift switch in [crane.md](crane.md) |
| `created_at`, `updated_at` | datetime | Read-only |

`services` (show as checkboxes; repeats are dropped):

| Value | Label | Allowed zone types |
|---|---|---|
| `ppe` | PPE check (helmet, vest) | danger, work, crane |
| `intrusion` | No-entry alert | danger |
| `vehicle_proximity` | Person near a machine or vehicle | work, danger |
| `occupancy` | People in the area | work, danger, muster |
| `people_count` | People in / out count | count_line |
| `fire_smoke` | Fire and smoke | any area |
| `after_hours` | Person on site after work hours | any area |
| `midday_heat` | Outdoor work in the midday heat | any area with `is_outdoor: true` |
| `dwell_time` | Time spent in the area | any area (the AI box ignores it for now) |
| `fall` | Fall detection | any area (the AI box ignores it for now) |

A service that does not fit answers `400`. Changing the type or `is_outdoor` without sending `services` drops the
ones that no longer fit. Only show the checkboxes allowed for the chosen type.

**Cranes:** the crane list, status and lift switch are in [crane.md](crane.md). Changing a crane zone to another type
clears its `crane_name` and turns the lift off.

Drawing rules:

- `x` and `y` go from 0 to 1, as a share of the picture's width and height: `x = clickX / imageWidth`,
  `y = clickY / imageHeight`, from the top-left corner. Zones then fit any picture size. Values are rounded to 6 decimals.
- `danger`, `work`, `crane`, `muster` are **areas**: 3 to 50 points that enclose some area (not all on one line),
  clicked in order around it: edges may not cross (no bow-tie shapes).
- `count_line` is a **line**: exactly 2 different points. `in_side` says which side counts as "in",
  looking from the first point towards the second.
- Changing a count line into an area clears its `in_side` automatically.

```json
{ "name": "Excavation pit", "zone_type": "danger",
  "points": [[0.1, 0.1], [0.5, 0.1], [0.5, 0.5], [0.1, 0.5]] }

{ "name": "Gate line", "zone_type": "count_line",
  "points": [[0.1, 0.5], [0.9, 0.5]], "in_side": "left", "services": ["people_count"] }
```

**Bulk save** (the "Save" button of the drawing screen): send every zone the camera should have.

```json
{ "zones": [
  { "uuid": "3f2a...", "name": "Excavation pit", "zone_type": "danger", "points": [...], "services": ["ppe"] },
  { "name": "New area", "zone_type": "work", "points": [...] }
] }
```
- With `uuid`: that zone is updated. Without: a new zone is created. The camera's zones **not in the list are
  deleted** (an empty list deletes all). At most 50.
- All or nothing: if one zone is wrong, nothing is saved. Errors name each bad zone by its position (from 0):
  `"errors": { "zones": { "1": { "points": ["..."] } } }`.
- Names must be unique within the list; two zones may swap names in one save.
- Answers `{ "created", "updated", "deleted", "zones": [...] }`.

**All zones** `GET /zones/`: each zone also has `camera`, `camera_name`, `branch`, `branch_name`, `section`,
`section_name`. Filters: `?branch=`, `?section=`, `?camera=` (uuids), `?zone_type=`, `?service=`, `?is_active=`.
Search: zone or camera name. Ordering: `name`, `created_at`, `zone_type`.
