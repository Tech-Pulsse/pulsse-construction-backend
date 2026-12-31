"""
Organization, brand, branch (site) and section endpoints.

    GET, POST           /api/organizations/                        (signed in*, organization::Create)
    GET, PATCH, DELETE  /api/organizations/<id>/                   (signed in*, organization::Update, ::Delete)
      * platform admins see every organization, everyone else only their own.

    GET, POST           /api/organizations/<id>/brands/            (brand::List, brand::Create)
    GET, PATCH, DELETE  /api/organizations/<id>/brands/<uuid>/     (brand::Read, brand::Update, brand::Delete)
    GET, POST           /api/organizations/<id>/branches/          (site::List, site::Create)
    GET, PATCH, DELETE  /api/organizations/<id>/branches/<uuid>/   (site::Read, site::Update, site::Delete)
    GET, POST           /api/organizations/<id>/sections/          (site::List, site::Update)
    GET, PATCH, DELETE  /api/organizations/<id>/sections/<uuid>/   (site::Read, site::Update, site::Update)
    GET                 /api/organizations/<id>/time-zone/         (site::Read) every time zone, not paged
    GET                 /api/organizations/<id>/time-zone/detect/  (site::Read) ?latitude= and ?longitude=

Lists are paged (?page, ?page_size) and take ?search= and ?ordering=.
Branches also take ?brand=<uuid> and ?is_active=true|false; sections take ?branch=<uuid>.
"""

from .branch_detail import BranchDetailView
from .branch_list_create import BranchListCreateView
from .brand_detail import BrandDetailView
from .brand_list_create import BrandListCreateView
from .organization_detail import OrganizationDetailView
from .organization_list_create import OrganizationListCreateView
from .section_detail import SectionDetailView
from .section_list_create import SectionListCreateView
from .time_zone import TimeZoneDetectView, TimeZoneListView

__all__ = [
    'BranchDetailView', 'BranchListCreateView', 'BrandDetailView', 'BrandListCreateView',
    'OrganizationDetailView', 'OrganizationListCreateView',
    'SectionDetailView', 'SectionListCreateView', 'TimeZoneDetectView', 'TimeZoneListView',
]
