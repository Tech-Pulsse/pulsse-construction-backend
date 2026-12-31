# Sections

**Base URL:** `http://localhost:8000/api/organizations/<organization_id>`  
**Every call:** `Authorization: Bearer <access token>`, JSON body, and a trailing slash.  
**Errors, paging and formats:** [basics.md](basics.md)

| API | Permission |
|---|---|
| `GET /sections/` | `site::List` |
| `POST /sections/` | `site::Update` |
| `GET /sections/<uuid>/` | `site::Read` |
| `PATCH /sections/<uuid>/` | `site::Update` |
| `DELETE /sections/<uuid>/` | `site::Update` |

Filter: `?branch=<uuid>`. Search: `name`, `code`. Ordering: `name`, `created_at`.

| Field | Type | Notes |
|---|---|---|
| `uuid` | uuid | Read-only |
| `name` | text, max 255 | **Required.** Unique in its branch (letter case ignored) |
| `branch` | uuid | **Required on create.** Cannot change afterwards |
| `branch_name` | text | Read-only |
| `code` | text, max 50 | |
| `description` | text | |
| `is_active` | bool | Default `true` |
| `camera_count` | number | Read-only |
| `created_at`, `updated_at` | datetime | Read-only |

- Deleting a section keeps its cameras: they stay on the branch with `section: null`.
