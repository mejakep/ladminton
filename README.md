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

| Variable       | Default          | Purpose                                             |
| -------------- | ---------------- | --------------------------------------------------- |
| `DB_PATH`      | `/data/app.db`   | SQLite database file                                |
| `APP_TIMEZONE` | `Europe/London`  | Defines "today" and the day boundaries for `?date=` |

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
