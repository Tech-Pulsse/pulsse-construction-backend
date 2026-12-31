# AI boxes

**Base URL:** `http://localhost:8000/api/organizations/<organization_id>`  
**Every call:** `Authorization: Bearer <access token>`, JSON body, and a trailing slash.  
**Errors, paging and formats:** [basics.md](basics.md)

Each site has one or more AI boxes. A box calls the API with its own token.

| API | Permission |
|---|---|
| `GET /edge-boxes/` (`?branch=<uuid>`) | `site::List` |
| `POST /edge-boxes/` `{ name, branch, is_active? }` | `site::Update` |
| `GET /edge-boxes/<uuid>/` | `site::Read` |
| `PATCH /edge-boxes/<uuid>/` | `site::Update` |
| `DELETE /edge-boxes/<uuid>/` | `site::Update` |
| `POST /edge-boxes/<uuid>/rotate-token/` (no body) | `site::Update` |

| Field | Type | Notes |
|---|---|---|
| `uuid` | uuid | Read-only |
| `name` | text, max 255 | **Required.** Unique in its branch |
| `branch` | uuid | **Required.** The site; its uuid is the box's `LOCATION_ID` |
| `branch_name` | text | Read-only |
| `is_active` | bool | `false` blocks the box's token at once |
| `token_prefix` | text | Read-only: start of the token, to tell boxes apart |
| `token_rotated_at`, `last_seen_at` | datetime or null | Read-only. `last_seen_at` = last call from the box (updated at most once a minute) |
| `created_by` | user id or null | Read-only |

- **Create** and **rotate-token** answer the box plus `token` and `box_env`. **This is the only time the token is shown**:
  show it with a copy button and a warning. Lists and details never include it.

  ```json
  "token": "box_...",
  "box_env": { "API_BASE_URL": "https://api.example.com", "ORGANIZATION_ID": "1",
               "LOCATION_ID": "fd18ad8d-...", "API_TOKEN": "box_..." }
  ```
- Rotating makes the old token stop working immediately: the box needs the new one.
- A site with AI boxes cannot be deleted (`409`).
- The box itself calls (with its token, not for the frontend): `GET /api/edge/config/?version=` (its whole site
  config every 3 s; see [EDGE_CONFIG.md](../EDGE_CONFIG.md)), `GET /api/edge/me/`, `GET /api/edge/cameras/`,
  `POST /api/edge/cameras/<uuid>/status/` `{ "stream_status": "active" }`.
