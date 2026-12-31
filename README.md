# Pulsse for Construction: Backend

The API behind Pulsse for Construction, a safety system for building sites. AI boxes on each site watch
the cameras and send alerts and people counts here. The web app reads them from this API.

**What it does**

- Keeps each contractor's data separate: organization, brands, branches (sites), sections, cameras and zones.
- Receives alerts with photos: no hard hat or vest, danger zone, near a machine, under a crane, after hours,
  fire or smoke, camera tamper and midday heat.
- Lets staff mark an alert as fixed or a false alarm, then make a final decision on it.
- Counts people in and out at the gates.
- Runs a pilot and shadow mode, so a new site can be tested before its alerts go live.
- Controls access with six roles, plus a super admin.

## Tech stack

| Part | Used |
|---|---|
| Language | Python 3.12 |
| Framework | Django 6.0, Django REST Framework 3.16 |
| Sign-in | JWT access token and an `HttpOnly` refresh cookie (SimpleJWT) |
| Database | PostgreSQL |
| API reference | drf-spectacular (OpenAPI) |
| Code checks | flake8, isort |

## Setup (once)

You need Python 3.12, PostgreSQL and `make`.

```bash
# 1. Packages and settings
make venv install-dev
cp .env.example .env
```

Fill in `SECRET_KEY` and `DB_PASSWORD` in `.env`. Then open PostgreSQL with `sudo -u postgres psql` and
create the database, with the same password as `DB_PASSWORD`:

```sql
CREATE ROLE construction_user WITH LOGIN PASSWORD '<your DB_PASSWORD>' CREATEDB;
CREATE DATABASE construction_db OWNER construction_user;
```

`.env.example` mentions `scripts/create_local_db.sql`. That file holds a password, so it is not in git: use the
SQL above.

```bash
# 2. Tables, permissions and default roles, then your first user
make migrate
make seed
make superuser

# 3. Start the API
make run
```

- API: `http://localhost:8000/api/`
- Health check: `http://localhost:8000/health/`
- Admin page: `http://localhost:8000/admin/`

## Settings

All settings live in `.env`. `.env.example` lists them with their safe defaults. Never commit `.env`.

| Group | Names |
|---|---|
| Django | `SECRET_KEY` (required), `DEBUG`, `ALLOWED_HOSTS`, `LOG_LEVEL`, `DEFAULT_TIME_ZONE`, `MEDIA_ROOT` |
| Database | `DB_NAME`, `DB_USER`, `DB_PASSWORD` (required), `DB_HOST`, `DB_PORT` |
| Tokens | `JWT_ACCESS_TOKEN_MINUTES`, `JWT_REFRESH_TOKEN_DAYS`, `JWT_REMEMBER_ME_REFRESH_TOKEN_DAYS`, `REFRESH_COOKIE_SAMESITE` |
| Rate limits | `LOGIN_RATE_LIMIT`, `PASSWORD_FORGOT_RATE_LIMIT` |
| AI boxes | `PUBLIC_API_BASE_URL` |
| Live video | `STREAM_TOKEN_SIGNING_KEY`, `STREAM_TOKEN_MINUTES`, `STREAM_PLAYBACK_URL_TEMPLATE` |
| Password reset | `FRONTEND_URL`, `PASSWORD_RESET_PATH`, `PASSWORD_RESET_TOKEN_MINUTES` |
| Email | `EMAIL_BACKEND`, `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS`, `DEFAULT_FROM_EMAIL` |
| Web app access | `CORS_ALLOWED_ORIGINS`, `CSRF_TRUSTED_ORIGINS`, `SECURE_SSL_REDIRECT` |

## Main commands

| Command | Does |
|---|---|
| `make run` | Start the API on port 8000 |
| `make migrate` | Update the database tables |
| `make makemigrations` | Create migrations after a model change |
| `make seed` | Load permissions and default roles (safe to run again) |
| `make superuser` | Create a super admin |
| `make test` | Run all tests |
| `make lint` | Check the code with flake8 |
| `make check-style` | Check the import order (`make fix-style` fixes it) |
| `make schema` | Check that the API reference builds with no warnings |
| `make help` | List every command |

## Folder guide

| Folder | Holds |
|---|---|
| `config/` | Settings and root URLs |
| `core/` | Shared code: errors, sign-in, permission checks, paging, enums |
| `apps/accounts/` | Users, roles, permissions and sign-in |
| `apps/organizations/` | Organizations, brands, branches, sections, work hours, pilot and shadow mode dates |
| `apps/cameras/` | Cameras, zones, crane lift switch and the organization map |
| `apps/edge/` | AI boxes, their tokens, and the site config they read |
| `apps/events/` | Alerts, alert photos and people counts |
| `docs/` | API guides for the web and AI box teams |
| `logs/` | Log files (not in git) |

## API documents

| Document | For |
|---|---|
| [Frontend API guide](docs/frontend-apis-documentation/README.md) | Web team, one file per module |
| [AI box API](docs/AI_BOX_API.md) | AI box team, all calls in one file |
| [AI box config](docs/EDGE_CONFIG.md), [events](docs/EDGE_EVENTS.md), [camera status](docs/EDGE_CAMERA_STATUS.md) | AI box team, one call each |
| [Roles and rules](docs/ROLES.md) | Everyone: who can do what |

Live reference: `http://localhost:8000/api/docs/` (staff only; sign in at `/admin/` first).

## How the tokens work

| Token | Lives | Used for |
|---|---|---|
| Access | 15 min | `Authorization: Bearer <access>` on every API call |
| Refresh | 1 day, or **30 days with "Remember me"** | Getting a new pair when the access token expires. Only in the `HttpOnly` cookie `pcw_refresh`, never in a response body |

- Each refresh token works **once**. `/token/refresh/` gives back a new access token and sets a new refresh cookie.
- "Remember me" is kept across refreshes.
- Changing a password signs out every device.
- Login allows 10 attempts per minute per IP; forgot-password allows 5 per hour per IP.

All lifetimes and limits are set in `.env`.

## Auth endpoints

| API | Send | Get back |
|---|---|---|
| `POST /api/auth/login/` | `{ email, password, remember }` | `{ access, user, ... }` + refresh cookie |
| `POST /api/auth/logout/` | (cookie) | `200`, the refresh token is blacklisted, cookie deleted |
| `POST /api/auth/password/forgot/` | `{ email }` | always `200`, never reveals which emails exist |
| `POST /api/auth/token/refresh/` | (cookie) | a new `{ access, ... }` + new refresh cookie |
| `GET /api/auth/me/` | `Authorization: Bearer <access>` | `user` |

### `user`
```json
{
  "id": 1, "email": "user@site.com", "name": "Ali Khan",
  "role": "admin", "roleLabel": "Admin",
  "roleDescription": "Runs the daily work: ...", "date_joined": "2026-12-28T07:25:50Z",
  "organization": { "id": 1, "name": "Acme Builders" },
  "permissions": ["alert::List", "alert::Read", "..."]
}
```
- `name` is the full name, or the email when no name is set.
- `role` is the stable key to check in code; `roleLabel` is the text to show. Both are `null` for a user with no role, and `"superuser"` / `"Super admin"` for a superuser with no role.
- `organization` is `null` for platform administrators.

### Login response
```json
{
  "access": "...",
  "access_expires_at": "2026-12-21T14:15:00+00:00",
  "refresh_expires_at": "2027-01-20T14:00:00+00:00",
  "remember": true,
  "user": { ... }
}
```
`/token/refresh/` returns the same fields without `user`.

### Errors
Every endpoint answers every error in one shape (see `core/exceptions.py`):
```json
{ "message": "Invalid email or password.", "detail": "Invalid email or password.", "code": "invalid_credentials" }
```
Show `message` to the user. Field errors (400) also include `errors`, for example `{"email": ["Enter a valid email address."]}`.

| Status | `code` | When |
|---|---|---|
| 400 | `invalid`, `parse_error` | A field is missing or wrong, or the body is not valid JSON |
| 401 | `invalid_credentials` | Login: wrong email or password |
| 401 | `session_expired` | Refresh token expired, already used, or logged out: go to login |
| 401 | `not_authenticated`, `token_not_valid` | Any signed-in endpoint without a valid access token, or the company account was deactivated: refresh, then retry |
| 403 | `permission_denied` | The user's role does not have the permission |
| 403 | `account_inactive` | Login: the account is deactivated |
| 403 | `organization_inactive` | Login: the company account is deactivated |
| 429 | `throttled` | Too many tries; `retry_after` gives the seconds to wait |

`403` is only returned when the password is correct, so it never reveals that an account exists.

### Password reset email
`/password/forgot/` emails a link to `{FRONTEND_URL}/reset-password?token=...` that works once and expires in 60 minutes.
Locally, emails are printed in the server terminal (`EMAIL_BACKEND=console`). The reset API itself (`/password/reset/`) comes later.

## Roles and permissions

A **permission** is one action, named `area::Action` (for example `alert::Resolve`).
A **role** is a set of permissions. Each user has one role.

| Role (`key` · label) | Can do |
|---|---|
| `viewer` · Viewer | See the dashboard, alerts, sites, cameras, reports, users and roles |
| `supervisor` · Supervisor | See alerts and sites, resolve alerts (false alarm / fixed) |
| `safety_officer` · Safety officer | Supervisor + final decision on alerts |
| `manager` · Site manager | Viewer + resolve alerts (false alarm / fixed), final decision on alerts, crane switch, add and edit brands, sites and cameras |
| `admin` · Admin | Manager + delete brands, sites and cameras; manage users; edit the organization; alert settings; export reports |
| `owner` · Owner | Admin + manage roles; no platform administration and no final decision on alerts |
| *Superuser* | Everything (an account flag, not a role) |

- All rules in one table: `docs/ROLES.md`.
- The full list of codes is in `apps/accounts/permission_catalog.py`. To add one, add it there and run `seed_roles`.
- Create organizations and custom roles, and assign them to users, in the admin page (`/admin/`).
- `seed_roles` never overwrites roles you edited. Run `seed_roles --reset` to put the six default roles back.
- A user with no role can sign in but can do nothing.

Protect an endpoint like this:

```python
from core.permissions import HasPermission

class AlertResolveView(APIView):
    permission_classes = [HasPermission.require('alert::Resolve')]
```

### `GET /api/roles/` (needs `role::List`)
Every role: `id`, `name`, `description`, `permissions` (codes), `user_count`.

### `GET /api/roles/permissions/` (needs `role::List`)
Every permission: `id`, `code`, `name`, `category`, `description`, `is_super_admin_only`.

Both return `403` (`permission_denied`) without the permission.

## Brands, branches, sections, cameras and zones

```
Organization
└─ Brand (optional group)
   └─ Branch = one construction site (the AI box knows it by its uuid)
      └─ Section (optional, e.g. "Tower A")
         └─ Camera (always on a branch, optionally in one of its sections)
            └─ Zone (a shape drawn on that camera's picture)
```

| API | Permission |
|---|---|
| `GET /api/organizations/<org_id>/brands/` | `brand::List` |
| `POST /api/organizations/<org_id>/brands/` `{ name, ... }` | `brand::Create` |
| `GET / PATCH / DELETE /api/organizations/<org_id>/brands/<uuid>/` | `brand::Read` / `Update` / `Delete` |
| `GET /api/organizations/<org_id>/branches/` | `site::List` |
| `POST /api/organizations/<org_id>/branches/` `{ name, ... }` | `site::Create` |
| `GET / PATCH / DELETE /api/organizations/<org_id>/branches/<uuid>/` | `site::Read` / `Update` / `Delete` |

- Lists are paged: `{ count, next, previous, results }`, with `?page=`, `?page_size=` (max 100), `?search=`, `?ordering=`.
  Branches also take `?brand=<uuid>` and `?is_active=true|false`.
- Only `name` is required. Other fields:
  - **Brand:** `code`, `description`, `is_active`, and franchise details `contact_name`, `contact_email`,
    `contact_phone`, `territory`, `contract_start_date`, `contract_end_date` (not before the start), `royalty_percentage` (0–100).
  - **Branch:** `code`, `branch_type`, `brand`, `manager`, `is_active`, `address`, `city`, `state`, `zip_code`,
    `latitude`, `longitude`, `time_zone`, `opening_hours`, `holiday_schedule`, `shifts`, `services_available`,
    `capacity` (m²), `number_of_employees`, `key_roles`. Read-only: `brand_name`, `manager_name`, `effective_time_zone`.
- `brand` is the brand's `uuid`, `manager` a user `id`; both must be in the same organization (or `null`).
- Time zone: each organization has one (default `DEFAULT_TIME_ZONE`, `Asia/Riyadh`); a branch can set its own.
- JSON field shapes (see `apps/organizations/serializers/schedule.py`):
  ```json
  "opening_hours":    {"sunday": {"open": "07:00", "close": "18:00"}, "friday": "closed"},
  "holiday_schedule": {"2027-03-20": "Eid al-Fitr"},
  "shifts":           [{"name": "Night", "start": "18:00", "end": "06:00"}],
  "key_roles":        [{"name": "Safety officer", "person": "Omar Ali"}],
  "services_available": ["first aid", "canteen"]
  ```
  `opening_hours: null` means "use the default". A close time before the open time runs past midnight.
- Names are unique per organization, ignoring letter case.
- Deleting a brand that still has branches answers `409` (`conflict`).
- Another organization's id or row answers `404`. Superusers can use any organization.

### Organizations

| API | Who |
|---|---|
| `GET /api/organizations/` | Signed in: platform admins see all, others their own |
| `POST /api/organizations/` (optional `first_user: { email, password, role }`) | `organization::Create` (platform admin only) |
| `GET /api/organizations/<id>/` | Signed in, own organization (platform admins: any) |
| `PATCH /api/organizations/<id>/` | `organization::Update` (Owner); `is_active` only by a platform admin |
| `DELETE /api/organizations/<id>/` | `organization::Delete` (platform admin only); `409` while it has users, brands or branches |

### Sections, cameras and zones

| API | Permission |
|---|---|
| `GET, POST /api/organizations/<org_id>/sections/` (`?branch=<uuid>`) | `site::List` / `site::Update` |
| `GET, PATCH, DELETE /api/organizations/<org_id>/sections/<uuid>/` | `site::Read` / `site::Update` |
| `GET, POST /api/organizations/<org_id>/cameras/` (`?branch=`, `?section=`, `?is_active=`, `?status=`, `?stream_status=`) | `camera::List` / `camera::Create` |
| `POST /api/organizations/<org_id>/cameras/bulk-delete/` `{ "ids": [...] }` | `camera::Delete` |
| `GET, PATCH, DELETE /api/organizations/<org_id>/cameras/<uuid>/` | `camera::Read` / `Update` / `Delete` |
| `POST /api/organizations/<org_id>/cameras/<uuid>/stream-token/` | `camera::Read` |
| `POST /api/organizations/<org_id>/cameras/<uuid>/rotate-stream-token/` | `camera::Update` |
| `GET, POST /api/organizations/<org_id>/cameras/<camera_uuid>/zones/` | `camera::Read` / `camera::Update` |
| `GET, PATCH, DELETE /api/organizations/<org_id>/cameras/<camera_uuid>/zones/<uuid>/` | `camera::Read` / `camera::Update` |
| `POST /api/organizations/<org_id>/cameras/<camera_uuid>/zones/bulk-save/` `{ "zones": [...] }` | `camera::Update` |
| `GET /api/organizations/<org_id>/zones/` (`?branch=`, `?camera=`, `?zone_type=`, `?service=`) | `camera::List` |

- **Section** `{ name, branch, code?, description?, is_active? }`. `branch` is set once; names are unique per branch.
  Deleting a section keeps its cameras on the branch.
- **Camera** `{ name, branch, section?, stream_url?, is_main_entrance?, is_active?, meta? }`. The section must be in the branch.
  Read-only `status`: `active` (on, video running), `inactive` (on, not running), `off` (turned off).
  `stream_url` (rtsp:// or rtsps://) may hold a password, so it is **never returned**; `has_stream_url` says if one is set and
  `stream_address` gives its host and port only.
  Deleting a camera deletes its zones. A branch with cameras cannot be deleted (`409`).
- **Zone** `{ name, zone_type, points, in_side?, services?, is_active? }`. Not paged. Names are unique per camera.
  `services` = AI checks in the zone (`core.enums.ZoneService`): `people_count` on count lines, the rest on areas.
  Bulk save creates (no `uuid`), updates (with `uuid`) and deletes (missing) in one all-or-nothing call.
  - `zone_type`: `danger`, `work`, `crane`, `muster`, `ignore` (areas: 3 to 50 points) or `count_line` (exactly 2 points).
  - `points`: `[[x, y], ...]`, each from 0 to 1 (share of the picture's width and height), so zones fit any resolution.
  - `in_side`: count lines only, `left` or `right` of the line walking from its first point to its second: crossing into it counts as "in".

## AI boxes

Each box has its own token. Only a hash is stored: the token is shown once.

```bash
# Add a box to a branch and print its .env values
.venv/bin/python manage.py create_box_token <branch_uuid> --name "AI box 1"
```

Or through the API: `POST /api/organizations/<org_id>/edge-boxes/` (and `.../<uuid>/rotate-token/` for a new token).

The box's `.env`:

| Key | Value |
|---|---|
| `API_BASE_URL` | The backend address (`PUBLIC_API_BASE_URL` in `.env`; blank = taken from the request) |
| `ORGANIZATION_ID` | The organization's id |
| `LOCATION_ID` | The branch's uuid |
| `API_TOKEN` | The box's token: `Authorization: Bearer <API_TOKEN>` on every call |

`GET /api/edge/me/` with the token answers which box, organization and site it belongs to: use it to check a box's `.env`.
`GET /api/edge/config/?version=` is the box's main call: its whole site config, or `{"changed": false}`
when its version is current (see [docs/EDGE_CONFIG.md](docs/EDGE_CONFIG.md)).
`GET /api/edge/cameras/` gives the box its site's active cameras (with stream URL and active zones), and
`POST /api/edge/cameras/<uuid>/status/` `{ "stream_status": "active" }` reports a camera's stream state.

`POST /api/edge/events/` takes alerts and people counts (up to 200, safe to repeat) and
`POST /api/edge/events/<event_id>/photo/` the alert JPEG (see [docs/EDGE_EVENTS.md](docs/EDGE_EVENTS.md)).
The web reads them at `/api/organizations/<org_id>/alerts/...` and `/people-count/...` (`apps/events`).

**Live video.** `stream-token` returns a short-lived HS256 token (signed with `STREAM_TOKEN_SIGNING_KEY`) that the
streaming server checks; `rotate-stream-token` invalidates older ones. Set `STREAM_TOKEN_SIGNING_KEY` and
`STREAM_PLAYBACK_URL_TEMPLATE` in `.env` once a streaming server exists.
A box token works only on `/api/edge/...`; a user's token does not work there.

## Frontend flow

1. Login with `credentials: 'include'` → keep `access` in memory only, and store `user.permissions`. Show or hide buttons with `permissions.includes('alert::Resolve')`. The backend still checks every call.
   The browser keeps the refresh cookie. After a page load, call `/token/refresh/` to get a new access token.
2. Call APIs with the access token.
3. On a `401` → call `/token/refresh/` once → keep the new access token → retry the call.
4. If `/token/refresh/` returns `401` → clear the session → go to the login page.

Send only **one** refresh request at a time, across all open tabs, because each refresh token works only once.
