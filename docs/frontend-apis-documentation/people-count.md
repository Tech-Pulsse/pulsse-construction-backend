# People count (In / Out page)

**Base URL:** `http://localhost:8000/api/organizations/<organization_id>`  
**Every call:** `Authorization: Bearer <access token>`, JSON body, and a trailing slash.  
**Errors, paging and formats:** [basics.md](basics.md)  
**Scope:** answers are for one organization. `summary` and `gates` can combine all its sites; `timeline` and `daily` need one site.

AI boxes send the counts every minute. All times are UTC: show them in the branch's `effective_time_zone`.

All need `count::List`. `?date=YYYY-MM-DD` defaults to today **in each branch's time zone**; a day is
00:00–24:00 there. `summary` and `gates` take an optional `?branch=<uuid>`: **leave it out for all sites**.
`timeline` and `daily` need `?branch=`.

| API | Answer |
|---|---|
| `GET /people-count/summary/?branch=&date=` | `{ "in": 237, "out": 124, "inside_now": 113, "updated_at": "...", "stale": false }` |
| `GET /people-count/gates/?branch=&date=` | `{ "updated_at", "summary": { "in": 237, "out": 124, "inside_now": 113, "stale": false }, "gates": [ {gate row} ] }` (see below) |
| `GET /people-count/timeline/?branch=&date=&bucket=hour\|15m&gate=` | `{ "date", "bucket", "rows": [{ "start": "...Z", "in": 61, "out": 3 }] }`: every bucket of the day, zeros included |
| `GET /people-count/daily/?branch=&from=&to=` | `{ "rows": [{ "date": "2026-12-25", "in": 412, "out": 409 }] }`: default the last 7 days, at most 366 |

Gate row:

```json
{ "gate_uuid": "c424e7bf-…", "gate": "Main gate", "camera": "Entrance Gate",
  "branch_uuid": "fd18ad8d-…", "location": "Riyadh North Site / Gate",
  "date": "2026-12-26", "in": 237, "out": 124, "in_minus_out": 113 }
```

The In / Out page needs only `gates`: one call fills the cards and the table (poll it every 60 s; remove the
"Sample data" badge). Use `summary/` where only the cards are shown, for example on the main dashboard.

| On the page | From |
|---|---|
| In today / Out today / Inside now cards | `gates/` → `summary.in`, `summary.out`, `summary.inside_now` |
| "last update" | `gates/` → `updated_at` (show a warning when `summary.stale` is true) |
| Per gate table: Gate (big text) | `gates[].gate` |
| Gate (small text) | `camera` · `gate` |
| Location | `location` |
| In / Out / In minus out | `in` / `out` / `in_minus_out` |

- `inside_now` = in − out for that day, never below 0 (per site), back to 0 at midnight.
- `stale: true` = no count for 3 minutes today (box or camera down): show a warning.
- Gates are the camera **count-line zones**. A gate with no counts yet shows 0. A deleted gate still shows its
  counts, with `camera: null`.
