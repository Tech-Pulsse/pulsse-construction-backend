# Roles and rules

Who can do what. Each user has one role. The code for these rules is `apps/accounts/permission_catalog.py`.

- **Super Admin:** controls the whole platform.
- **Owner:** boss of one organization.
- **Admin:** runs the daily work, including users.
- **Manager:** adds and edits sites and cameras, but cannot delete them.
- **Supervisor:** sees alerts and marks them as fixed or false alarm.
- **Safety officer:** like the Supervisor, and makes the final decision on marked alerts.
- **Viewer:** only looks.

## Working now

| Action | Super Admin | Owner | Admin | Manager | Supervisor | Safety officer | Viewer |
|---|---|---|---|---|---|---|---|
| Organizations they see | All | Own only | Own only | Own only | Own only | Own only | Own only |
| See live alerts and sites | Yes | Yes | Yes | Yes | Yes | Yes | Yes |
| See shadow alerts (came during shadow mode) | Yes | No | No | Yes | Yes | Yes | No |
| See setup alerts (came in the pilot, before shadow mode) | Yes | No | No | No | No | No | No |
| See In / Out, brands, cameras | Yes | Yes | Yes | Yes | No | No | Yes |
| See roles | Yes | Yes | Yes | Yes | No | No | Yes |
| Mark alerts as fixed or false alarm | Yes | Yes | Yes | Yes | Yes | Yes | No |
| Make the final decision on a marked alert | Yes | No | No | Yes | No | Yes | No |
| Use the crane lift switch | Yes | Yes | Yes | Yes | No | No | No |
| Add and edit brands, sites, cameras | Yes | Yes | Yes | Yes | No | No | No |
| Add, edit and delete sections, zones, AI boxes | Yes | Yes | Yes | Yes | No | No | No |
| Delete brands, sites, cameras | Yes | Yes | Yes | No | No | No | No |
| Edit organization details | Yes | Yes | Yes | No | No | No | No |
| Set the shadow mode and pilot dates | Yes | No | No | No | No | No | No |
| Add, turn on or off, and delete organizations | Yes | No | No | No | No | No | No |

An organization can be deleted only when it has no users, brands or sites.

## Permission given, feature not built yet

The role already has the permission. There is no API to use it yet.

| Action | Super Admin | Owner | Admin | Manager | Supervisor | Safety officer | Viewer |
|---|---|---|---|---|---|---|---|
| See the dashboard and reports | Yes | Yes | Yes | Yes | No | No | Yes |
| See users | Yes | Yes | Yes | Yes | No | No | Yes |
| Add, edit and delete users | Yes | Yes | Yes | No | No | No | No |
| Export reports | Yes | Yes | Yes | No | No | No | No |
| Create, edit and delete roles | Yes | Yes | No | No | No | No | No |

Until then, a Super Admin manages users and roles on the admin page (`/admin/`).

## Agreed, not built yet

| Rule | Who | Needed first |
|---|---|---|
| Give the Owner role | Super Admin, Owner | Users API |
| Change another Owner's email, password, status or role | Super Admin | Users API |
| Move a user to another organization | Super Admin | Users API |
| Create and edit roles safely | Super Admin, Owner | Roles per organization. Today all organizations share the same roles |
| Delete own organization | Owner | A decision: an organization with users cannot be deleted, and the owner is one |
| Limit a user to some sites | All roles except Super Admin | A list of allowed sites for each user |

## Not part of this project

Footfall (visitor count) export, visitor snapshots and the system settings permission come from the older project.

## Change a rule

1. Edit the role in `apps/accounts/permission_catalog.py`.
2. Run `.venv/bin/python manage.py seed_roles --reset`. This puts all six roles back to the rules in the code.
3. Update this file.
