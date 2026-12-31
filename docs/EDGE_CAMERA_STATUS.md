# AI box camera status API

How the AI box tells the backend whether each camera's video is working. The backend endpoint is
ready; the box needs to call it.

Without these calls a camera shows as **inactive** in the web app, even when the box is reading its video.

## Request

```http
POST /api/edge/cameras/<camera_id>/status/
Authorization: Bearer box_...
Content-Type: application/json

{ "stream_status": "active" }
```

- `camera_id`: the camera's `camera_id` from `GET /api/edge/config/`.
- Token and base address: the same as for the config and events APIs.
- One camera per call. Keep the slash at the end of the address.

Answer (`200`):

```json
{ "stream_status": "active" }
```

## When to send each status

| `stream_status` | Send when | Web app shows |
|---|---|---|
| `connecting` | The box starts opening the stream | Inactive |
| `active` | The first video frame is decoded, not only when the connection opens | **Active** |
| `disconnected` | Video was working, then stopped. The box is trying again | Inactive |
| `error` | The stream cannot be opened: wrong password, wrong address, unsupported video | Inactive |
| `stopped` | The box stops reading on purpose, for example when it shuts down | Inactive |
| `paused` | The box pauses reading for a short time and will continue | Inactive |
| `inactive` | The camera is not being read, for example `is_active: false` in the config | Off if the camera is turned off, otherwise Inactive |

Values are lowercase. Any other value gets `400`.

## Rules for the box

1. **Send on change.** One call each time a camera's status changes.
2. **Send all cameras again after a box restart.** The backend keeps the last status it received.
3. **Repeat the current status every 60 seconds** (suggested). This corrects any call that was lost.
   The backend saves the time of each call.
4. **When the config changes a camera's `stream_url`,** close the old stream, send `connecting`, open the
   new one, then send `active` or `error`.
5. **Avoid flicker.** Wait about 10 seconds without frames (suggested) before sending `disconnected`.
6. **Never let this call block video or alerts.** Use a short timeout (suggested: 5 seconds). If it fails,
   send only the newest status later, not a list of old ones.
7. **Never write `stream_url` to a log.** It holds the camera password.

If the box loses power, it cannot send `disconnected`. The backend has no automatic timeout today, so the
camera keeps its last status until the box reports again.

## Errors

| Status | Meaning | Box does |
|---|---|---|
| `400` | `stream_status` is missing or not in the table | Fix the value; do not retry the same call |
| `401` | Wrong or missing token | Stop and log it |
| `403` `box_inactive` | Box, site or organization is turned off | Stop, as with the config API |
| `404` | Not a camera of this box's site, or it was deleted | Load the config again |
| `5xx` / timeout | Server or network problem | Try again later with the newest status |

## Example

```bash
curl -X POST "$BACKEND_URL/api/edge/cameras/$CAMERA_ID/status/" \
  -H "Authorization: Bearer $BOX_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"stream_status": "active"}'
```

## Done when

- [ ] Start the box with a working camera: the web app shows it as Active.
- [ ] Unplug the camera: it changes to Inactive.
- [ ] Plug it in again: it returns to Active without a box restart.
- [ ] Set a wrong camera password: the box sends `error`, and other cameras keep working.
- [ ] Change the camera address in the web app: the box opens the new stream without a restart.
- [ ] Stop the backend for 2 minutes: video and alerts continue, and the right status arrives afterwards.

## Related

- `EDGE_CONFIG.md`: where the box gets its cameras.
- `EDGE_EVENTS.md`: alerts, people counts and photos.
