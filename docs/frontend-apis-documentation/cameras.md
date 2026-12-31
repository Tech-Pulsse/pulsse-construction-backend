# Cameras

**Base URL:** `http://localhost:8000/api/organizations/<organization_id>`  
**Every call:** `Authorization: Bearer <access token>`, JSON body, and a trailing slash.  
**Errors, paging and formats:** [basics.md](basics.md)

| API | Permission |
|---|---|
| `GET /cameras/` | `camera::List` |
| `POST /cameras/` | `camera::Create` |
| `GET /cameras/<uuid>/` | `camera::Read` |
| `PATCH /cameras/<uuid>/` | `camera::Update` |
| `DELETE /cameras/<uuid>/` | `camera::Delete` |
| `POST /cameras/bulk-delete/` `{ "ids": [uuid, ...] }` | `camera::Delete` |
| `POST /cameras/<uuid>/stream-token/` `{ "expires_in_minutes"?: 1-1440 }` | `camera::Read` |
| `POST /cameras/<uuid>/rotate-stream-token/` (no body) | `camera::Update` |

Filters: `?branch=<uuid>`, `?section=<uuid>`, `?is_active=true|false`, `?status=active|inactive|off`,
`?stream_status=active|inactive|connecting|disconnected|error|stopped|paused`.
Search: camera name, branch name, section name, added-by email. Ordering: `name`, `created_at`, `stream_status`.

| Field | Type | Notes |
|---|---|---|
| `uuid` | uuid | Read-only |
| `name` | text, max 255 | **Required.** Unique in its branch (letter case ignored) |
| `branch` | uuid | **Required** |
| `branch_name` | text | Read-only |
| `section` | uuid or null | Must be a section of that branch |
| `section_name` | text or null | Read-only |
| `stream_url` | text | **Write-only**, never returned (it may hold a password). Must start with `rtsp://` or `rtsps://`. Send `""` to clear |
| `has_stream_url` | bool | Read-only: whether a stream URL is set |
| `stream_address` | string or null | Read-only: host and port of the stream URL, e.g. `10.0.0.21:554`. Never the username, password or path |
| `is_main_entrance` | bool | Gate camera, used for people in / out counts |
| `is_active` | bool | Default `true`. `false` = camera turned off |
| `status` | text | Read-only. Simple badge: `active` (on, video running), `inactive` (on, video not running), `off` (turned off) |
| `meta` | object | Free extra details, e.g. `{ "model": "...", "ip": "..." }`. Default `{}` |
| `zone_count` | number | Read-only |
| `stream_id` | uuid | Read-only. The camera's id on the streaming server (not its `uuid`) |
| `stream_status` | text | Read-only. `inactive` (default), `connecting`, `active`, `disconnected`, `error`, `stopped`, `paused`. Set by the AI box |
| `stream_status_at` | datetime or null | Read-only. When the AI box last reported the status |
| `stream_token_version`, `stream_token_rotated_at` | number, datetime or null | Read-only |
| `added_by` | user id or null | Read-only |
| `added_by_name` | text or null | Read-only: full name, or email when no name |
| `created_at`, `updated_at` | datetime | Read-only |

- To move a camera to another branch, send the new `branch` together with `section: null` (or a section of the new branch).
- Deleting a camera deletes its zones.
- **Bulk delete** answers `{ "deleted_count", "deleted_ids", "not_found_ids" }`. Up to 100 ids. Ids that are not
  this organization's cameras go in `not_found_ids` (no error).
- **Stream token** (for live video) answers:

  ```json
  { "stream_id": "...", "access_token": "eyJ...", "expires_in": 3600, "token_version": 1,
    "playback_url": "https://.../index.m3u8 or null" }
  ```
  Give `access_token` to the video player for the streaming server. `409` if the camera is off or has no
  stream URL. `playback_url` is `null` until the server's player address is set.
- **Rotate stream token** makes every stream token given out for that camera stop working.
