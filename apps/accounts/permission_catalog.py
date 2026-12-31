"""
The permission codes this app knows, and what each default role gets.

To add a permission: add it to PERMISSIONS (and to a role below if a default role
should have it), then run `manage.py seed_roles`. Codes are 'area::Action'.

The default roles nest: every Viewer permission is a Manager's, every Manager
permission an Admin's, and the Owner holds every permission that is not
super-admin-only. The Supervisor and Safety officer stand apart: alerts and sites only.
'alert::Decide' (Site manager, Safety officer) and 'alert::ReadShadow' (those two and the
Supervisor) also stand apart: the Owner and Admin do not get them.
"""

from .models import FULL_ACCESS

# (code, name, category, description, is_super_admin_only)
PERMISSIONS = [
    # Organizations (customer companies). Members always see their own.
    ('organization::Update', 'Edit organization', 'organizations',
     "Change the organization's name, contact details and time zone.", False),
    ('organization::Create', 'Create organizations', 'organizations', 'Add customer organizations.', True),
    ('organization::Delete', 'Delete organizations', 'organizations', 'Remove customer organizations.', True),
    # Users
    ('user::List', 'List users', 'users', 'See the list of users.', False),
    ('user::Read', 'View user', 'users', "See one user's details.", False),
    ('user::Create', 'Create users', 'users', 'Add new users.', False),
    ('user::Update', 'Edit users', 'users', "Change a user's details, role or status.", False),
    ('user::Delete', 'Delete users', 'users', 'Remove users.', False),
    # Roles
    ('role::List', 'List roles', 'roles', 'See the list of roles and permissions.', False),
    ('role::Read', 'View role', 'roles', "See one role's permissions.", False),
    ('role::Create', 'Create roles', 'roles', 'Define new roles.', False),
    ('role::Update', 'Edit roles', 'roles', "Change a role's permissions.", False),
    ('role::Delete', 'Delete roles', 'roles', 'Remove roles.', False),
    # Brands (franchises): group sites
    ('brand::List', 'List brands', 'brands', 'See the list of brands.', False),
    ('brand::Read', 'View brand', 'brands', "See one brand's details.", False),
    ('brand::Create', 'Create brands', 'brands', 'Add new brands.', False),
    ('brand::Update', 'Edit brands', 'brands', "Change a brand's details.", False),
    ('brand::Delete', 'Delete brands', 'brands', 'Remove brands.', False),
    # Sites (branches)
    ('site::List', 'List sites', 'sites', 'See the list of construction sites.', False),
    ('site::Read', 'View site', 'sites', "See one site's details.", False),
    ('site::Create', 'Create sites', 'sites', 'Add new sites.', False),
    ('site::Update', 'Edit sites', 'sites', 'Change site details, zones and work hours.', False),
    ('site::Delete', 'Delete sites', 'sites', 'Remove sites.', False),
    # Cameras
    ('camera::List', 'List cameras', 'cameras', 'See the list of cameras.', False),
    ('camera::Read', 'View camera', 'cameras', "See one camera and its live view.", False),
    ('camera::Create', 'Add cameras', 'cameras', 'Add new cameras.', False),
    ('camera::Update', 'Edit cameras', 'cameras', 'Change camera settings and zones.', False),
    ('camera::Delete', 'Delete cameras', 'cameras', 'Remove cameras.', False),
    ('crane::Switch', 'Crane lift switch', 'cameras', "Turn a crane zone's lift switch on or off.", False),
    # Alerts
    ('alert::List', 'List alerts', 'alerts', 'See the list of safety alerts.', False),
    ('alert::Read', 'View alert', 'alerts', 'See one alert and its photo.', False),
    ('alert::Resolve', 'Resolve alerts', 'alerts', 'Mark an alert as a false alarm or as fixed.', False),
    ('alert::Decide', 'Final decision on alerts', 'alerts',
     'Decide if a reviewed alert is no issue or still a problem.', False),
    ('alert::ReadShadow', 'See shadow alerts', 'alerts', 'See alerts saved during shadow mode.', False),
    ('alert::ReadSetup', 'See setup alerts', 'alerts',
     'See alerts saved during the pilot, before shadow mode starts.', True),
    ('alert::Settings', 'Alert settings', 'alerts', 'Change alert rules.', False),
    ('alert::Shadow', 'Shadow mode', 'alerts', 'Change the shadow mode and pilot dates of a site.', True),
    ('count::List', 'View people counts', 'alerts', 'See people in / out counts per gate.', False),
    # Dashboard and reports
    ('dashboard::Read', 'View dashboard', 'dashboard', 'See the dashboard.', False),
    ('report::Read', 'View reports', 'reports', 'See reports.', False),
    ('report::Export', 'Export reports', 'reports', 'Download reports.', False),
    # System
    (FULL_ACCESS, 'Full access', 'system', 'Passes every permission check.', True),
]

VIEWER = [
    'dashboard::Read',
    'alert::List', 'alert::Read',
    'count::List',
    'brand::List', 'brand::Read',
    'site::List', 'site::Read',
    'camera::List', 'camera::Read',
    'report::Read',
    'user::List', 'user::Read',
    'role::List', 'role::Read',
]
SUPERVISOR = [
    'alert::List', 'alert::Read', 'alert::ReadShadow', 'alert::Resolve',
    'site::List', 'site::Read',
]
SAFETY_OFFICER = SUPERVISOR + ['alert::Decide']
MANAGER = VIEWER + [
    'alert::Resolve',
    'crane::Switch',
    'brand::Create', 'brand::Update',
    'site::Create', 'site::Update',
    'camera::Create', 'camera::Update',
]
ADMIN = MANAGER + [
    'organization::Update',
    'user::Create', 'user::Update', 'user::Delete',
    'brand::Delete',
    'site::Delete',
    'camera::Delete',
    'alert::Settings',
    'report::Export',
]
SITE_TEAM_ONLY = ['alert::ReadShadow', 'alert::Decide']
OWNER = [code for code, *_, super_admin_only in PERMISSIONS if not super_admin_only and code not in SITE_TEAM_ONLY]

# key -> (label, description, permission codes)
DEFAULT_ROLES = {
    'owner': ('Owner', 'Company owner: full access except platform administration.', OWNER),
    'admin': ('Admin', 'Runs the daily work: users, brands, sites, cameras and alert settings.', ADMIN),
    'manager': ('Site manager', 'Runs the site: handles alerts, adds and edits brands, sites and cameras.',
                MANAGER + SITE_TEAM_ONLY),
    'supervisor': ('Supervisor', 'Sees alerts and marks them as fixed or false alarm.', SUPERVISOR),
    'safety_officer': ('Safety officer', 'Marks alerts and makes the final decision on them.', SAFETY_OFFICER),
    'viewer': ('Viewer', 'Only looks: dashboard, alerts, sites, cameras, reports, users and roles.', VIEWER),
}
