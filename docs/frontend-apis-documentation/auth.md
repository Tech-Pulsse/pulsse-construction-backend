# Sign-in and permissions

**Base URL:** `http://localhost:8000`  
**Errors and formats:** [basics.md](basics.md)

## Sign-in

| API | Send | Get back |
|---|---|---|
| `POST /api/auth/login/` | `{ "email", "password", "remember": true }` | `{ access, access_expires_at, refresh_expires_at, remember, user }` + refresh cookie |
| `POST /api/auth/token/refresh/` | (cookie) | Same, without `user`, + new refresh cookie |
| `POST /api/auth/logout/` | (cookie) | `{ message }`, cookie deleted |
| `POST /api/auth/password/forgot/` | `{ "email" }` | `{ message }`, always `200` |
| `GET /api/auth/me/` | (token) | `user` |

`user`:

```json
{ "id": 2, "email": "owner@site.com", "name": "Sara Ali",
  "role": "owner", "roleLabel": "Owner",
  "roleDescription": "Company owner: full access except platform administration.",
  "date_joined": "2026-12-28T07:25:50Z",
  "organization": { "id": 1, "name": "Demo Construction Co." },
  "permissions": ["camera::Create", "site::List", "..."] }
```

- `roleLabel` is the role name to show. `roleDescription` is a short text about the role: show it under "Role & Permissions"
  in place of a fixed text. It is `""` when the user has no role.
- `date_joined` (UTC) is for "Member since".

Rules:

- The access token lasts 15 minutes. The refresh token lasts 1 day, or 30 days with `remember: true`.
- The refresh token is only in the `pcw_refresh` cookie. It is `HttpOnly`, so page code cannot read it, and it is never in a response body.
- Send login, refresh and logout with `credentials: 'include'`, or the browser drops the cookie.
- Keep the access token in memory only. After a page load, call refresh to get a new one.
- Without `remember`, the cookie is deleted when the browser closes.
- **Each refresh token works once.** The browser saves the new cookie by itself.
- Send only one refresh at a time, across all open tabs. Two parallel refreshes with the same cookie: one gets `401`.
- On `401` from any call: refresh once, then retry. If refresh answers `401`, clear the session and go to login.
- Refresh and logout answer `403` when `Origin` is not in `CORS_ALLOWED_ORIGINS`.
- The web app and the API must be on the same site (`localhost` and `127.0.0.1` are different sites). Otherwise set `REFRESH_COOKIE_SAMESITE=None` with HTTPS.
- Login errors: `401 invalid_credentials` (wrong email/password), `403 account_inactive`, `403 organization_inactive`.

## Permissions (show / hide actions)

`user.permissions` lists every code the user holds. Use it only to show or hide buttons;
the backend checks every call anyway.

| Screen | List | View | Add | Edit | Delete |
|---|---|---|---|---|---|
| Organization | (own: always) | (own: always) | `organization::Create` | `organization::Update` | `organization::Delete` |
| Brands | `brand::List` | `brand::Read` | `brand::Create` | `brand::Update` | `brand::Delete` |
| Branches (sites) | `site::List` | `site::Read` | `site::Create` | `site::Update` | `site::Delete` |
| Sections | `site::List` | `site::Read` | `site::Update` | `site::Update` | `site::Update` |
| Cameras | `camera::List` | `camera::Read` | `camera::Create` | `camera::Update` | `camera::Delete` |
| Zones | `camera::Read` | `camera::Read` | `camera::Update` | `camera::Update` | `camera::Update` |
| Crane lift switch | | | | `crane::Switch` | |
| Alerts | `alert::List` | `alert::Read` | (from AI boxes) | `alert::Resolve` (fix / false alarm) | |
| Shadow alerts, setup alerts | `alert::ReadShadow`, `alert::ReadSetup` (super admin only) | | | | |
| Final decision on a reviewed alert | | | | `alert::Decide` | |
| Pilot and shadow mode dates of a branch | | | | `alert::Shadow` (super admin only) | |
| People count (In / Out) | `count::List` | `count::List` | | | |
| AI boxes | `site::List` | `site::Read` | `site::Update` | `site::Update` | `site::Update` |

Default roles: **Viewer** sees everything; **Supervisor** sees alerts (also shadow alerts) and sites, and resolves alerts;
**Safety officer** = Supervisor + final decision on alerts;
**Site manager** = Viewer + resolve alerts + shadow alerts + final decision on alerts + crane lift switch + add and
edit brands, sites and cameras (sections, zones and AI boxes can also be deleted);
**Admin** = Manager (without shadow alerts and the final decision) + delete brands, sites and cameras, manage users, edit the organization, change alert
settings and export reports; **Owner** = Admin + create, edit and delete roles.
Only a platform admin creates or deletes organizations.

If `system::FullAccess` is in the list, treat every permission as granted.
