# Basics: read this first

| | |
|---|---|
| Base URL (local) | `http://localhost:8000/api` |
| Format | JSON in, JSON out (`Content-Type: application/json`). Form data is refused (`415`) |
| Auth | `Authorization: Bearer <access token>` on every call except login, refresh, logout and forgot-password |
| Trailing slash | **Required** on every URL (`/brands/`, not `/brands`) |
| Edit | `PATCH` with only the fields that change. `PUT` is not supported (`405`) |
| Delete | `DELETE` answers `204` with no body |
| Ids | The organization uses its number `id`. Everything else uses its `uuid` |
| Times | `created_at` / `updated_at` are UTC, ISO 8601 (`2026-12-26T07:10:05.664Z`) |
| Decimals | Sent and returned as strings: `"24.71360000"`, `"7.50"` |
| JSON objects | Key order is not kept (e.g. weekdays in `opening_hours`); do not rely on it |

## Where the organization id comes from

Login and `GET /api/auth/me/` return `user.organization.id`. Use it in every URL below:
`/api/organizations/<organization_id>/...`

A platform admin (superuser) has `organization: null` and may use any organization id:
get them from `GET /api/organizations/` ([organizations.md](organizations.md)).

## Errors: one shape everywhere

```json
{ "message": "Name: A brand with this name already exists here.",
  "detail":  "Name: A brand with this name already exists here.",
  "code":    "invalid",
  "errors":  { "name": ["A brand with this name already exists here."] } }
```

- Show `message` to the user. `errors` (field → list of messages) only comes with `400`: use it to mark form fields.
- `message` and `detail` are always the same text.

| Status | `code` | Meaning | What to do |
|---|---|---|---|
| 400 | `invalid` | A field is missing or wrong | Show `errors` under the fields |
| 400 | `parse_error` | Body is not valid JSON | Bug in the request |
| 401 | `not_authenticated`, `token_not_valid` | No / expired access token, or the company was deactivated | Refresh once, retry; if that fails, go to login |
| 401 | `session_expired` | Refresh token expired, used or logged out | Clear the session, go to login |
| 403 | `permission_denied` | The user's role lacks the permission | Hide the action (see [auth.md](auth.md)) |
| 404 | `not_found` | Not there, or belongs to another organization | Show "not found" |
| 405 | `method_not_allowed` | e.g. `PUT` | Use `PATCH` |
| 409 | `conflict` | Still in use (e.g. a brand with branches) | Show `message` |
| 415 | `unsupported_media_type` | Body is not JSON | Send JSON |
| 429 | `throttled` | Too many tries; `retry_after` = seconds | Wait, then retry |

## Lists

Lists (except zones, roles, permissions and the people-count answers) are paged:

```json
{ "count": 3, "next": "http://.../?page=2&page_size=1", "previous": null, "results": [ ... ] }
```

| Query | Meaning |
|---|---|
| `?page=2` | Page number, from 1 |
| `?page_size=50` | Items per page: default 20, max 100 |
| `?search=riyadh` | Text search (fields listed per resource) |
| `?ordering=name` / `?ordering=-created_at` | Sort; `-` = newest first |

## How the data is organised

```
Organization (the contractor company)
└─ Brand            optional group of sites
   └─ Branch        one construction site; the AI box knows it by its uuid
      └─ Section    optional part of a site, e.g. "Tower A"
         └─ Camera  always on a branch, optionally in one of its sections
            └─ Zone a shape drawn on that camera's picture
```
