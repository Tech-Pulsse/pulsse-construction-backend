# Work hours

Work hours decide when a site is open. When it is closed, the AI box sends an **After hours** alert if it sees a
person or a moving car.

**Base URL:** `http://localhost:8000/api/organizations/<organization_id>`  
**Every call:** `Authorization: Bearer <access token>`, JSON body, and a trailing slash.  
**Errors and formats:** [basics.md](basics.md)

## Which hours a site uses

The first one that is set is used:

1. The site's own hours
2. The company's hours
3. The default: Saturday to Thursday 07:00–18:00, Friday off

**Example:** the company sets 08:00–17:00. All its sites use it, except one site that has its own 06:00–14:00.

## APIs

| Job | API | Permission | Roles by default |
|---|---|---|---|
| Read company hours | `GET /` | Signed in | All |
| Set, change or remove company hours | `PATCH /` | `organization::Update` | Owner, Admin |
| Read site hours | `GET /branches/<uuid>/` | `site::Read` | All |
| Set or change site hours | `PATCH /branches/<uuid>/` | `site::Update` | Owner, Admin, Manager |
| List every time zone | `GET /time-zone/` | `site::Read` | All |
| Find the time zone of a location | `GET /time-zone/detect/?latitude=&longitude=` | `site::Read` | All |

`GET /branches/` (the list) returns the same fields for every site.

## Fields

| Field | On | Type | Notes |
|---|---|---|---|
| `opening_hours` | Company, site | object or null | Hours per weekday. `null` = not set, use the next one in the order above |
| `effective_opening_hours` | Site | object | **Read-only.** The weekly hours the site really uses. Show this one |
| `holiday_schedule` | Site | object | Dates closed all day. Default `{}` |
| `special_hours` | Site | list | Other hours for some dates, e.g. Ramadan. Default `[]` |
| `time_zone` | Company, site | text | e.g. `Asia/Riyadh`. Blank on a site = use the company's |
| `effective_time_zone` | Site | text | **Read-only.** The time zone the site really uses |
| `local_time`, `utc_offset` | Site | text | **Read-only.** The time at the site now, and its offset, e.g. `+03:00` |
| `is_open_now` | Site | bool | **Read-only.** `true` while the site is inside its work hours |

Holidays and special hours are set per site only, not for the company.

## 1. Company hours

```http
PATCH /api/organizations/1/
```
```json
{
  "opening_hours": {
    "saturday":  { "open": "08:00", "close": "17:00" },
    "sunday":    { "open": "08:00", "close": "17:00" },
    "monday":    { "open": "08:00", "close": "17:00" },
    "tuesday":   { "open": "08:00", "close": "17:00" },
    "wednesday": { "open": "08:00", "close": "17:00" },
    "thursday":  { "open": "08:00", "close": "17:00" },
    "friday":    "closed"
  }
}
```

Answer: `200` with the whole company. To remove the company hours, send `{ "opening_hours": null }`.

## 2. Site hours

```http
PATCH /api/organizations/1/branches/<uuid>/
```
```json
{
  "opening_hours": {
    "saturday":  { "open": "06:00", "close": "14:00" },
    "sunday":    { "open": "06:00", "close": "14:00" },
    "monday":    { "open": "06:00", "close": "14:00" },
    "tuesday":   { "open": "06:00", "close": "14:00" },
    "wednesday": { "open": "06:00", "close": "14:00" },
    "thursday":  { "open": "06:00", "close": "14:00" },
    "friday":    "closed"
  }
}
```

Answer: `200` with the whole site. To go back to the company's hours, send `{ "opening_hours": null }`.

A site that uses the company's hours answers like this (other fields and days left out):

```json
{
  "opening_hours": null,
  "effective_opening_hours": { "sunday": { "open": "08:00", "close": "17:00" }, "friday": "closed" },
  "holiday_schedule": {},
  "special_hours": [],
  "effective_time_zone": "Asia/Riyadh"
}
```

## 3. Holidays

Same call as site hours. The key is the date, the value is the name.

```json
{ "holiday_schedule": { "2027-02-22": "Founding Day", "2027-09-23": "National Day" } }
```

To remove all holidays, send `{ "holiday_schedule": {} }`.

## 4. Special hours

Same call as site hours. All five keys are required in each item.

```json
{
  "special_hours": [
    { "name": "Ramadan", "from": "2027-02-08", "to": "2027-03-09", "open": "09:00", "close": "15:00" }
  ]
}
```

To remove all special hours, send `{ "special_hours": [] }`.

## 5. Time zone

Work hours always use the **site's** clock, not the clock of the person looking at the page. At 14:59 in Riyadh it is
16:59 in Pakistan, and a site open until 16:00 Riyadh time is still open.

**Detect it from the location:**

```http
GET /api/organizations/1/time-zone/detect/?latitude=24.7136&longitude=46.6753
```
```json
{ "time_zone": "Asia/Riyadh", "utc_offset": "+03:00", "local_time": "2026-12-29T14:59:00+03:00" }
```

This is only a suggestion. **Nothing is saved.** Use the site's location, not the location of the user's browser.

**Choose any time zone:** `GET /time-zone/` returns a plain list (not paged) of items in the same shape. Use it for a
dropdown with search.

**Save it:** for one site use `PATCH /branches/<uuid>/`, for the whole company use `PATCH /`:

```json
{ "time_zone": "Asia/Riyadh" }
```

- To make a site use the company's time zone again, send `{ "time_zone": "" }`.
- Changing the time zone does not change the hours: 07:00 stays 07:00, but on the new clock.
- `local_time` and `is_open_now` are correct when the answer is made. Load the site again every minute to keep them fresh.

| `400` on detect | When |
|---|---|
| `errors.latitude`, `errors.longitude` | Missing, not a number, or out of range |
| `errors.location` | No time zone there, e.g. in the sea. Let the user choose one |

## Rules

- **Send only the fields that change.** Fields you leave out stay as they are.
- **Each field you send replaces the old value.** To add one holiday, send all the holidays with the new one added.
- Weekdays are lowercase, `monday` to `sunday`. A weekday that is not listed is a day off, so send all seven.
- Times are 24-hour `HH:MM`. Dates are `YYYY-MM-DD`.
- Open and close cannot be the same. A close time before the open time means the work ends the next morning.
- In special hours, `to` cannot be before `from`, and two ranges cannot share a date.

## How to show the hours for one date

Use the date in the site's `effective_time_zone`, and stop at the first match:

1. The date is in `holiday_schedule` → **Holiday**, closed all day.
2. The weekday is `"closed"` or missing in `effective_opening_hours` → **Day off**.
3. The date is inside a `special_hours` range → show the special hours.
4. Otherwise → show that weekday's hours from `effective_opening_hours`.

Days off stay closed during special hours. With Friday off and the Ramadan hours above:

| Date | Show |
|---|---|
| Friday 2027-02-12 | Day off |
| Sunday 2027-02-14 | 09:00–15:00 (Ramadan) |
| Monday 2027-02-22 | Holiday: Founding Day |
| Sunday 2027-03-14 | The normal hours |

## Errors

| Status | When | What to do |
|---|---|---|
| `400` | Wrong day, time, date or range | Show `errors` under the field |
| `403` | The role lacks the permission | Hide the edit button |
| `404` | Not found, or belongs to another company | Show "not found" |

```json
{ "message": "...", "detail": "...", "code": "invalid",
  "errors": { "opening_hours": ["Monday: open and close cannot be the same time."] } }
```

## Web to-do

| # | Page | Change |
|---|---|---|
| 1 | Company | Add work hours: open, close and closed for each weekday |
| 2 | Site edit | Add "Use company hours". When it is on, send `opening_hours: null` |
| 3 | Site edit | Add a holidays list: date and name |
| 4 | Site edit | Add a special hours list: name, from, to, open, close |
| 5 | In / Out | Read `effective_opening_hours`, not `opening_hours`, and follow the order above |
| 6 | Company, site edit | Add a time zone dropdown with search, and a "Detect from location" button on the site |
| 7 | Site pages | Show `local_time` with the time zone, and use `is_open_now` for the open / closed badge |

The AI box picks up every saved change by itself.
