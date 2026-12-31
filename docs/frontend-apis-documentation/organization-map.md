# Organization map

**Base URL:** `http://localhost:8000/api/organizations/<organization_id>`  
**Every call:** `Authorization: Bearer <access token>` and a trailing slash.  
**Errors and formats:** [basics.md](basics.md)

| API | Permission |
|---|---|
| `GET /map/` | `site::List` and `camera::List` |

One read-only tree: organization → branches (sites) → sections → cameras → zones. Not paged, no filters.

```json
{
  "organization": { "id": 1, "name": "Demo Construction Co." },
  "branches": [
    { "id": 1, "uuid": "...", "name": "Riyadh North Site", "code": "RUH-01", "is_active": true,
      "brand": { "id": 1, "uuid": "...", "name": "Demo Homes" },
      "sections": [
        { "id": 5, "uuid": "...", "name": "Excavation Area", "code": "EXC", "is_active": true,
          "cameras": [
            { "id": 2, "uuid": "...", "name": "Excavation Camera", "status": "inactive",
              "is_active": true, "is_main_entrance": false,
              "zones": [
                { "id": 2, "uuid": "...", "name": "Excavation pit", "zone_type": "danger",
                  "points": [[0.1, 0.1], [0.5, 0.1], [0.5, 0.5]], "in_side": "",
                  "services": ["intrusion"], "is_outdoor": false, "is_active": true }
              ] }
          ] }
      ],
      "cameras_without_section": [] }
  ]
}
```

- Use `uuid`, not `id`, in the other URLs. Only the organization uses its `id`.
- `brand` is `null` when the branch has none. Empty levels are `[]`.
- `cameras_without_section` holds cameras in the same shape as `sections[].cameras`.
- Items that are turned off are included, with `is_active: false`.
- The camera stream address is never returned.
- Camera `status` is explained in [cameras.md](cameras.md), and zone fields in [zones.md](zones.md).
