# DevSync - US-69 (Recommend Missing Team Member) + US-70 (Give Feedback on a Match)

Working implementation of both stories: backend, bilingual (EN / AR, RTL) frontend, seed data and tests.
Pure Python 3 standard library + SQLite + vanilla JS. **Nothing to install.**

```bash
python3 server.py --reset          # http://127.0.0.1:8000  (seeds demo data)
python3 -I -m unittest discover -s tests -t tests    # 54 tests
```

Use the "Viewing as" dropdown to switch user (auth is a demo stub: `X-User-Id` header; replace with your real session).

| Try this | As |
|---|---|
| Find Missing Skills, project target, invite, feedback | Omar Hassan (Team Lead, team 1) |
| Full team -> disabled button | Rana Lotfy (team 2) |
| Non-lead member -> no button | Salma Ahmed |
| 1-member team can still use it | Tamer Wael (team 3) |
| Client suggestions + feedback per project | Nile Commerce / Cairo Fintech |
| "Not Interested" == negative feedback | Hana Mostafa (developer, "For Me") |
| Feedback totals (no comments) | Admin |

## Layout
```
server.py              HTTP server + static files
devsync/matching.py    score (fixed weights 60/20/10/10), eligible developers   <- fairness lives here
devsync/teams.py       US-69 analysis + stand-ins for US-19 invite, US-66 list, US-68 list
devsync/feedback.py    US-70 submit / replace / remove / undo / hidden / privacy / retention
devsync/api.py         routes, error mapping      devsync/errors.py  every message EN + AR
static/                index.html, styles.css, app.js
tests/                 test_us69.py (AC1-19), test_us70.py (AC1-18) + extras
```

## API
| Method / path | Story |
|---|---|
| `GET /api/teams/{id}`, `GET /api/teams/{id}/projects` | 69 |
| `POST /api/teams/{id}/analysis` `{target:{type:"project",project_id}\|{type:"skills",skill_ids:[..]}, page}` | 69 |
| `POST /api/teams/{id}/invitations` `{developer_id, source?}` (US-19 stand-in) | 69 |
| `PUT /api/feedback`, `DELETE /api/feedback/{id}`, `POST /api/feedback/{id}/undo`, `GET /api/feedback/hidden` | 70 |
| `POST /api/events` (implicit signals), `GET /api/admin/feedback-totals` | 70 |
| `GET /api/projects/{id}/suggestions` (US-66), `GET /api/recommendations/projects[?team_id=]` (US-68) | stand-ins |

## Decisions where the stories were silent (please confirm)
1. **Clicking the selected "Not a Good Match" again** removes the feedback and the item shows again (same as "Show Again").
2. **Budget reason** is not offered to a Team Lead rating a developer (he does not pay him). Server rejects it there with "Choose one of the listed reasons".
3. **Undo** is enforced on the server (10 s from the last save), not only in the UI. An expired undo returns the spec message "The action could not be undone...".
4. **Developers with a Pending invitation do not appear** (AC10) *and* the invite button is disabled with the "already pending" message (AC13): the second case happens when the invitation was sent after the list was drawn.
5. **Invalid requests do not consume the 60/hour limit**; only saved feedback counts. Removing/undoing does not count.
6. **Positive feedback replacing negative** (or the reverse) drops the old reason/comment.
7. **Retention**: comments older than 12 months (365 days from last update) are nulled on every feedback call and at startup. Account deletion nulls the user's comments and keeps the anonymous rows for totals.
8. **Scoring details** (the story gave weights only): availability 100% / 50% when at 3 projects / 0% unavailable; experience capped at 10 years; profile quality is a stored 0-100 value. Tie -> most recently updated profile -> lowest id.
9. A project chosen by API that the team already applied to / was rejected for returns "This project is no longer open".
10. Messages not in the stories (sign-in, forbidden, not found, disbanded team, cannot invite, server error) were written in EN + AR by me and live in `devsync/errors.py`.

## Not built (other stories)
US-10 profile editing, US-16 full profile, US-17/18 team management, US-19/20 invitation flow beyond a minimal create/list, US-35 search, US-61 abuse reports, US-66/68 full logic (simple skill-overlap stand-ins only so US-70 has lists to act on), real authentication.
Open items from the stories remain open: developers in several teams, free-text bias filter, using feedback to change ranking.
