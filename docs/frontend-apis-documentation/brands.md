# Brands

**Base URL:** `http://localhost:8000/api/organizations/<organization_id>`  
**Every call:** `Authorization: Bearer <access token>`, JSON body, and a trailing slash.  
**Errors, paging and formats:** [basics.md](basics.md)

| API | Permission |
|---|---|
| `GET /brands/` | `brand::List` |
| `POST /brands/` | `brand::Create` |
| `GET /brands/<uuid>/` | `brand::Read` |
| `PATCH /brands/<uuid>/` | `brand::Update` |
| `DELETE /brands/<uuid>/` | `brand::Delete` |

Search: `name`. Ordering: `name`, `created_at`.

| Field | Type | Notes |
|---|---|---|
| `uuid` | uuid | Read-only |
| `name` | text, max 255 | **Required.** Unique in the organization (letter case ignored) |
| `code` | text, max 50 | e.g. `BRD-001` |
| `description` | text | |
| `is_active` | bool | Default `true` |
| `contact_name` | text, max 255 | Franchisee: person or company |
| `contact_email` | email | |
| `contact_phone` | text, max 30 | |
| `territory` | text, max 255 | e.g. `Central Region` |
| `contract_start_date` | date `YYYY-MM-DD` or null | |
| `contract_end_date` | date or null | Not before the start date |
| `royalty_percentage` | decimal string or null | 0 to 100, 2 decimals |
| `branch_count` | number | Read-only |
| `created_at`, `updated_at` | datetime | Read-only |

- Deleting a brand that still has branches answers `409 conflict`. Move or delete its branches first.
