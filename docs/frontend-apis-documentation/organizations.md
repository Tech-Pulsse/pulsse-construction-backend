# Organizations

**Base URL:** `http://localhost:8000`  
**Every call:** `Authorization: Bearer <access token>`, JSON body, and a trailing slash.  
**Errors, paging and formats:** [basics.md](basics.md)

| API | Who |
|---|---|
| `GET /api/organizations/` | Signed in. Platform admins get every organization, everyone else only their own |
| `POST /api/organizations/` | `organization::Create` (platform admin only) |
| `GET /api/organizations/<id>/` | Signed in. Another organization answers `404` |
| `PATCH /api/organizations/<id>/` | `organization::Update` (Owner by default) |
| `DELETE /api/organizations/<id>/` | `organization::Delete` (platform admin only) |

Search: `name`, `country`. Ordering: `name`, `created_at`.

| Field | Type | Notes |
|---|---|---|
| `id` | number | Read-only. Used in every `/api/organizations/<id>/` URL |
| `name` | text, max 255 | **Required.** Unique (letter case ignored) |
| `address` | text | |
| `phone` | text, max 30 | |
| `country` | text, max 100 | |
| `time_zone` | text | IANA name. Default `Asia/Riyadh` |
| `opening_hours` | object or null | Company work hours, used by every site without its own. `null` = use the default. See below |
| `is_active` | bool | Only a platform admin can change it. `false` signs out all its users and blocks its AI boxes |
| `user_count`, `branch_count` | number | Read-only |
| `created_at`, `updated_at` | datetime | Read-only |

- **Company work hours.** Same format as a site's `opening_hours` ([branches.md](branches.md)):

  ```json
  PATCH /api/organizations/1/
  { "opening_hours": {
      "saturday":  { "open": "08:00", "close": "17:00" },
      "sunday":    { "open": "08:00", "close": "17:00" },
      "monday":    { "open": "08:00", "close": "17:00" },
      "tuesday":   { "open": "08:00", "close": "17:00" },
      "wednesday": { "open": "08:00", "close": "17:00" },
      "thursday":  { "open": "08:00", "close": "17:00" },
      "friday":    "closed" } }
  ```
  Hours used by a site: its own, else the company's, else Saturday to Thursday 07:00–18:00 with Friday off.
  The value sent replaces the old one. A day not listed is a day off. `null` removes the company hours.
- Deleting an organization that still has users, brands or branches answers `409 conflict`.
- **First user (optional, on create only).** Add `first_user` to the POST body to create the organization's first
  login in the same step. If anything in it is wrong, nothing is saved (no organization either).

  ```json
  { "name": "New Co", "country": "Saudi Arabia",
    "first_user": { "email": "boss@newco.com", "password": "Strong-pass-123",
                    "first_name": "Sara", "last_name": "Ali", "role": "owner" } }
  ```
  `role` is a dropdown: `owner` (Owner, **default**), `admin` (Admin), `manager` (Site manager),
  `supervisor` (Supervisor), `safety_officer` (Safety officer), `viewer` (Viewer). The answer includes `first_user: { id, email, first_name, last_name, role, role_label }`
  (never the password). The email must not be used by another user; the password must pass the password rules.
