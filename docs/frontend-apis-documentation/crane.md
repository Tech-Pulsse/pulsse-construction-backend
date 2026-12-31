# Cranes

**Base URL:** `http://localhost:8000/api/organizations/<organization_id>`  
**Every call:** `Authorization: Bearer <access token>`, JSON body, and a trailing slash.  
**Errors and formats:** [basics.md](basics.md)

A crane is a zone with `zone_type: "crane"`, drawn on a camera. To add, edit or delete one, see [zones.md](zones.md).

| API | Use it to | Permission |
|---|---|---|
| `GET /cranes/` | Get every crane with its status | `camera::List` |
| `POST /cameras/<camera_uuid>/zones/<uuid>/lift/` | Turn a lift on or off | `crane::Switch` |

## Get all cranes

`GET /cranes/` returns every crane zone in one answer (not paged).

| Query | Meaning |
|---|---|
| `?branch=<uuid>` | One branch. The totals follow it too |
| `?lift_on=true` / `false` | Only cranes with the lift on / off. The totals do not change |
| `?status=unprotected` | Only cranes with this status. The totals do not change |

```json
{ "total": 1, "lift_on": 1, "lift_off": 0, "unprotected": 1,
  "cranes": [{
    "uuid": "0b0c...", "name": "under crane", "crane_name": "Tower crane 1", "is_active": true,
    "status": "unprotected", "problem": "camera_not_working",
    "problem_message": "The camera is not sending video.",
    "lift_on": true, "lift_changed_at": "2026-12-29T10:30:00Z",
    "lift_changed_by": 7, "lift_changed_by_name": "Site Manager",
    "camera": "5d1e...", "camera_name": "Crane Camera", "camera_status": "inactive",
    "stream_status": "disconnected", "stream_status_at": "2026-12-29T10:29:00Z",
    "branch": "9a7f...", "branch_name": "North Site", "section": "c3d2...", "section_name": "Crane Zone" }] }
```

| `status` | Lift | Camera and zone | Show as |
|---|---|---|---|
| `lifting` | On | Working | Lifting |
| `idle` | Off | Working | Not lifting |
| `unprotected` | On | Not working | **Red warning:** lifting, but the AI cannot watch |
| `offline` | Off | Not working | Camera not working |

`problem` is `zone_off`, `camera_off`, `camera_not_working` or `null`. Show `problem_message` to the user.
`crane_name` is the zone name when no crane name was typed. `section`, `lift_changed_at` and `lift_changed_by` can be `null`.

## Turn a lift on or off

`POST /cameras/<camera_uuid>/zones/<uuid>/lift/`

```json
{ "lift_on": true }
```

- Use `true` for on and `false` for off.
- In the URL, `<camera_uuid>` is the crane's `camera` and `<uuid>` is the crane's `uuid`, both from `GET /cranes/`.
- It answers `200` with the zone, not the crane status. Load `GET /cranes/` again to get the new status.
- The AI box gets the change within about 3 seconds.
- Hide or disable the switch for users without `crane::Switch`.

## Errors

| Error | `/cranes/` | Lift switch |
|---|---|---|
| `400` | `branch`, `lift_on` or `status` is not a valid value | `lift_on` is missing or not true / false |
| `401` | Not signed in | Not signed in |
| `403` | No `camera::List` | No `crane::Switch` |
| `404` | Organization or branch not found | Camera or zone not found |
| `409` | | The zone is not a crane zone |

Show the `message` from the answer to the user:

```json
{ "message": "Lift on: Must be a valid boolean.", "detail": "Lift on: Must be a valid boolean.",
  "code": "invalid", "errors": { "lift_on": ["Must be a valid boolean."] } }
```
