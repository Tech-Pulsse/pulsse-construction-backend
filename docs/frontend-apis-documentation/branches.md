# Branches (sites)

**Base URL:** `http://localhost:8000/api/organizations/<organization_id>`  
**Every call:** `Authorization: Bearer <access token>`, JSON body, and a trailing slash.  
**Errors, paging and formats:** [basics.md](basics.md)

| API | Permission |
|---|---|
| `GET /branches/` | `site::List` |
| `POST /branches/` | `site::Create` |
| `GET /branches/<uuid>/` | `site::Read` |
| `PATCH /branches/<uuid>/` | `site::Update` |
| `DELETE /branches/<uuid>/` | `site::Delete` |

Filters: `?brand=<uuid>`, `?is_active=true|false`. Search: `name`, `code`, `city`. Ordering: `name`, `city`, `created_at`.

| Field | Type | Notes |
|---|---|---|
| `uuid` | uuid | Read-only. Also the AI box's `LOCATION_ID` |
| `name` | text, max 255 | **Required.** Unique in the organization (letter case ignored) |
| `code` | text, max 50 | e.g. `RUH-01` |
| `branch_type` | text, max 50 | e.g. `residential`, `road` |
| `brand` | uuid or null | A brand of the same organization |
| `brand_name` | text or null | Read-only |
| `manager` | user id or null | An active user of the same organization |
| `manager_name` | text or null | Read-only |
| `is_active` | bool | Default `true` |
| `address` | text, max 500 | |
| `city`, `state` | text, max 100 | |
| `zip_code` | text, max 20 | |
| `latitude` | decimal string or null | −90 to 90, 8 decimals |
| `longitude` | decimal string or null | −180 to 180, 8 decimals |
| `time_zone` | text | Any IANA name (`Asia/Riyadh`). Blank = use the organization's. To list or detect one: [work-hours.md](work-hours.md#5-time-zone) |
| `effective_time_zone` | text | Read-only: `time_zone`, else the organization's |
| `local_time`, `utc_offset` | text | Read-only: the time at the site now (`2026-12-29T14:59:00+03:00`) and its offset (`+03:00`) |
| `is_open_now` | bool | Read-only: `true` while the site is inside its work hours |
| `opening_hours` | object or null | The site's own work hours, see below. `null` = use the organization's |
| `effective_opening_hours` | object | Read-only: the hours really used. `opening_hours`, else the organization's, else the default |
| `holiday_schedule` | object | Full days off, see below. Default `{}` |
| `shifts` | list | See below. Default `[]` |
| `services_available` | list of text | e.g. `["first aid", "canteen"]` |
| `capacity` | decimal string or null | Site area in m² |
| `number_of_employees` | number or null | Planned workers |
| `key_roles` | list | See below |
| `special_hours` | list | Date ranges with other hours (e.g. Ramadan). Default `[]`. See below |
| `pilot_from`, `pilot_until` | datetime or null | When the pilot starts and ends. Super admin only. See [shadow-mode.md](shadow-mode.md) |
| `pilot_mode` | bool | Read-only: `true` while the pilot is on |
| `pilot_week`, `pilot_total_weeks` | number or null | Read-only: the pilot week now, and how many weeks it has |
| `pilot_stage` | text or null | Read-only: `not_started`, `setup`, `shadow`, `live` or `finished` |
| `shadow_week`, `shadow_total_weeks` | number or null | Read-only: the same for shadow mode |
| `shadow_from`, `shadow_until` | datetime or null | When shadow mode (alerts saved, not shown live) starts and ends. Without a start it begins at once. Super admin only (`alert::Shadow`), others get `400` |
| `shadow_mode` | bool | Read-only: `true` while shadow mode is on |
| `config_version` | number | Read-only: goes up whenever the site's AI box config changes |
| `created_at`, `updated_at` | datetime | Read-only |

JSON field shapes:

```json
"opening_hours": {
  "saturday": { "open": "07:00", "close": "18:00" },
  "sunday":   { "open": "07:00", "close": "18:00" },
  "friday":   "closed"
},
"holiday_schedule": { "2027-03-20": "Eid al-Fitr" },
"shifts":    [ { "name": "Night", "start": "18:00", "end": "06:00" } ],
"special_hours": [ { "name": "Ramadan", "from": "2027-02-08", "to": "2027-03-09", "open": "09:00", "close": "15:00" } ],
"key_roles": [ { "name": "Safety officer", "person": "Omar Ali" } ]
```

- Weekdays: `monday` … `sunday`, lowercase. A day not listed is a day off.
- Times are 24-hour `HH:MM`. A close time before the open time means the hours run past midnight.
- Open and close cannot be the same. Shift names must be different.
- `special_hours` replace the normal hours on work days in their dates. Days off stay closed (weekday `closed` or missing, or a holiday). `to` cannot be before `from`; ranges cannot overlap.
- A branch with `opening_hours: null` uses the organization's `opening_hours` ([organizations.md](organizations.md)).
  If that is also `null`: Saturday to Thursday 07:00–18:00, Friday off.
- Deleting a branch that still has cameras or AI boxes answers `409 conflict`. Its sections are deleted with it.
