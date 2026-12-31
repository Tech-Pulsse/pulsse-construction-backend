# Test data (local database)

| Level | Record | Id |
|---|---|---|
| Organization | Demo Construction Co. | `1` |
| Brand | Demo Homes | `321369dd-6615-459f-ae51-d946f05871b5` |
| Branch | Riyadh North Site (`RUH-01`, Riyadh) | `fd18ad8d-3f27-49e8-bb8b-073c1c97da7f` |
| Section | Gate | `41be5d23-606b-4266-a2a5-fced13234e1c` |
| Section | Tower A | `9de4683e-41c6-44ea-8fe3-b230aa70e3fa` |
| Section | Machinery Yard | `b6deeb17-cd87-4a43-9fc4-fb66a935808a` |
| Camera | Entrance Gate (Riyadh North Site, section Gate, main entrance, fake IP `192.168.1.64`) | `68bd74c7-0b73-4808-9191-9c6ee94eb826` |

Also one AI box, "AI box 1", on Riyadh North Site; it sees the Entrance Gate camera and its "Main gate" count line. Ask the backend team for a login.

Example:

```bash
curl -s http://localhost:8000/api/organizations/1/sections/?branch=fd18ad8d-3f27-49e8-bb8b-073c1c97da7f \
  -H "Authorization: Bearer $ACCESS"
```
