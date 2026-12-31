# Not built yet

| Missing | Effect on the frontend |
|---|---|
| List of users | The branch `manager` field needs a user id, but there is no users endpoint yet |
| Password reset (set a new password) | `/password/forgot/` emails a link to `/reset-password?token=...`, but the API that accepts the new password comes later |
| Streaming server | Stream tokens work, but the server that plays the video is not set up yet, so `playback_url` is `null` |
| Camera snapshot | No picture to draw zones on yet (source still to agree with the AI box team) |
| Dashboard, reports | Not started |
| Live push for alerts | Poll `?since=` every 5 s for now |
| Trash / restore, clone | Not planned for now |
