# 🏸 Ladminton

A small badminton score tracker: record doubles results between the Curtain and Door sides, then browse or edit the history.

Flask + SQLite, served by gunicorn in Docker.

## Running

```bash
docker compose up -d --build
```

The app is at http://localhost:5000. Scores are stored in SQLite on the `ladminton-data` volume.

For development, with the source mounted and Flask's auto-reload:

```bash
docker compose -f docker-compose.dev.yaml up --build
```

## Configuration

| Variable        | Default         | Purpose                                                                 |
| --------------- | --------------- | ----------------------------------------------------------------------- |
| `APP_PASSWORD`  | unset           | Password for the whole site. If unset, there is no login                |
| `COOKIE_SECURE` | `false`         | Set to `true` once served over HTTPS so the login cookie is HTTPS-only   |
| `DB_PATH`       | `/data/app.db`  | SQLite database file                                                    |
| `APP_TIMEZONE`  | `Europe/London` | Defines "today" and the day boundaries for `?date=`                     |
| `SECRET_KEY`    | generated       | Cookie-signing key. By default one is created once and kept next to the database |

Secrets stay out of the repo:

- **Local `docker compose`:** copy `.env.example` to `.env` (git-ignored) and set `APP_PASSWORD`.
- **Portainer:** set `APP_PASSWORD` in the stack's *Environment variables*.

## Login

With `APP_PASSWORD` set, every page and API call needs the password. After logging in, the browser keeps a signed cookie for 400 days (the most browsers allow), so the password is rarely needed again. Changing `APP_PASSWORD` logs everyone out. Deleting `secret_key` from the data volume does the same.

Wrong passwords are slowed down by a second each. Still, if the site is reachable from the internet, use a long password and serve it over HTTPS.

## Pages

- `/`: add a match and see today's scores
- `/history`: all matches, filterable by date
- `/history/edit`: edit, delete or backfill matches

## API

| Method   | Path               | Notes                                                                            |
| -------- | ------------------ | -------------------------------------------------------------------------------- |
| `GET`    | `/api/scores`      | Today's scores by default. Filters: `date=YYYY-MM-DD`, `all=true`, or `start_timestamp` / `end_timestamp` (Unix seconds) |
| `POST`   | `/api/scores`      | Add a score. `timestamp` is optional and defaults to now. Returns the new `id`     |
| `PUT`    | `/api/scores/<id>` | Replace a score (`timestamp` is required)                                        |
| `DELETE` | `/api/scores/<id>` | Delete a score                                                                   |

Score body:

```json
{
  "curtain_players": "JP/JH",
  "door_players": "DJ/JS",
  "curtain_score": 21,
  "door_score": 17,
  "timestamp": 1766347200,
  "notes": "optional"
}
```

Scores must be non-negative whole numbers and can't be tied, and a player can't be on both sides. Results come back newest match first.

## Tests

```bash
uv venv && uv pip install -r requirements-dev.txt
.venv/bin/python -m pytest
```
