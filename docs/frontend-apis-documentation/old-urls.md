# Old frontend services to update

Some services in `pulsse-construction-web/src/services/` still call the old retail URLs. Replace them:

| Old call | New call |
|---|---|
| `GET /organizations/{id}/franchises/` | `GET /organizations/{id}/brands/` |
| `POST /organizations/{id}/franchises/register/` | `POST /organizations/{id}/brands/` |
| `PATCH /organizations/{id}/franchises/{uuid}/update/` | `PATCH /organizations/{id}/brands/{uuid}/` |
| `DELETE /organizations/{id}/franchises/{uuid}/delete/` | `DELETE /organizations/{id}/brands/{uuid}/` |
| `GET /organizations/{id}/locations?type=branch` | `GET /organizations/{id}/branches/` |
| `POST /organizations/{id}/locations/create/` (type branch) | `POST /organizations/{id}/branches/` |
| `PATCH /organizations/{id}/locations/{uuid}/update/` | `PATCH /organizations/{id}/branches/{uuid}/` |
| `DELETE /organizations/{id}/locations/{uuid}/delete/` | `DELETE /organizations/{id}/branches/{uuid}/` |
| Sections via `/locations/...` | `/organizations/{id}/sections/...` |
| `GET /organizations/{id}/cameras/list` | `GET /organizations/{id}/cameras/` |

Also: no `type` field in bodies, and no `organization` field either (the URL sets it).
