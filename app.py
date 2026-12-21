from flask import Flask, request, jsonify, render_template, current_app
import sqlite3
import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import os

DEFAULT_DB_PATH = "/data/app.db"
DEFAULT_TIMEZONE = "Europe/London"


def get_db():
    conn = sqlite3.connect(current_app.config["DB_PATH"])
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS scores (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp INTEGER NOT NULL,
            curtain_players TEXT NOT NULL,
            door_players TEXT NOT NULL,
            curtain_score INTEGER NOT NULL,
            door_score INTEGER NOT NULL,
            notes TEXT
        )
    """)

    conn.commit()
    conn.close()


def is_int(value):
    # bool is a subclass of int, but true/false is never a valid score
    return isinstance(value, int) and not isinstance(value, bool)


def parse_score(data, require_timestamp):
    """Validate a score payload. Returns (values, None) or (None, error message)."""
    if not isinstance(data, dict):
        return None, "Request body must be a JSON object"

    curtain_players = data.get("curtain_players")
    door_players = data.get("door_players")
    if not isinstance(curtain_players, str) or not isinstance(door_players, str):
        return None, "Players are required for both sides"

    curtain_players = curtain_players.strip()
    door_players = door_players.strip()
    if not curtain_players or not door_players:
        return None, "Players are required for both sides"

    curtain_set = {p.strip() for p in curtain_players.split("/")}
    door_set = {p.strip() for p in door_players.split("/")}
    if curtain_set & door_set:
        return None, "A player cannot be on both sides"

    curtain_score = data.get("curtain_score")
    door_score = data.get("door_score")
    if not is_int(curtain_score) or not is_int(door_score):
        return None, "Scores must be whole numbers"
    if curtain_score < 0 or door_score < 0:
        return None, "Scores cannot be negative"
    if curtain_score == door_score:
        return None, "Scores cannot be tied"

    if "timestamp" in data or require_timestamp:
        timestamp = data.get("timestamp")
        if not is_int(timestamp):
            return None, "Timestamp must be an integer"
        if timestamp < 0:
            return None, "Timestamp must be non-negative"
    else:
        timestamp = int(time.time())

    notes = data.get("notes")
    if notes is not None and not isinstance(notes, str):
        return None, "Notes must be text"
    notes = notes.strip() if notes else None
    notes = notes or None

    return {
        "timestamp": timestamp,
        "curtain_players": curtain_players,
        "door_players": door_players,
        "curtain_score": curtain_score,
        "door_score": door_score,
        "notes": notes,
    }, None


def create_app(config=None):
    app = Flask(__name__)
    app.config["DB_PATH"] = os.environ.get("DB_PATH", DEFAULT_DB_PATH)
    app.config["TIMEZONE"] = os.environ.get("APP_TIMEZONE", DEFAULT_TIMEZONE)
    if config:
        app.config.update(config)

    tz = ZoneInfo(app.config["TIMEZONE"])

    with app.app_context():
        init_db()

    # Static Pages

    @app.route("/")
    def index():
        return render_template("index.html")

    @app.route("/history")
    def history():
        return render_template("historical_scores.html")

    @app.route("/history/edit")
    def edit_history():
        return render_template("edit_historical_scores.html")

    # REST API

    @app.route("/api/scores", methods=["GET"])
    def get_scores():
        date_filter = request.args.get("date")
        all_filter = request.args.get("all")
        start_filter = request.args.get("start_timestamp")
        end_filter = request.args.get("end_timestamp")

        if all_filter is not None:
            if all_filter.lower() not in ["true", "false"]:
                return jsonify({"error": "all must be true or false"}), 400
            all_filter = all_filter.lower() == "true"

        if date_filter and (all_filter or start_filter or end_filter):
            return jsonify({"error": "date cannot be combined with another filter"}), 400

        if all_filter and (start_filter or end_filter):
            return jsonify({"error": "all cannot be combined with timestamp filters"}), 400

        if date_filter:
            try:
                selected_date = datetime.strptime(date_filter, "%Y-%m-%d").replace(tzinfo=tz)
            except ValueError:
                return jsonify({"error": "date must use YYYY-MM-DD format"}), 400

            # Aware datetime arithmetic is wall-clock, so this is local midnight
            # to local midnight even on 23/25 hour clock-change days.
            start_timestamp = int(selected_date.timestamp())
            end_timestamp = int((selected_date + timedelta(days=1)).timestamp())
            timestamp_clause = "timestamp >= ? AND timestamp < ?"
            timestamp_values = (start_timestamp, end_timestamp)
        elif start_filter or end_filter:
            try:
                start_timestamp = int(start_filter) if start_filter else 0
                end_timestamp = int(end_filter) if end_filter else int(time.time()) + 1
            except ValueError:
                return jsonify({"error": "timestamps must be integers"}), 400

            if start_timestamp < 0 or end_timestamp <= start_timestamp:
                return jsonify({"error": "end_timestamp must be greater than start_timestamp"}), 400

            timestamp_clause = "timestamp >= ? AND timestamp < ?"
            timestamp_values = (start_timestamp, end_timestamp)
        elif all_filter:
            timestamp_clause = "1 = 1"
            timestamp_values = ()
        else:
            today = datetime.now(tz).replace(hour=0, minute=0, second=0, microsecond=0)
            start_timestamp = int(today.timestamp())
            timestamp_clause = "timestamp >= ?"
            timestamp_values = (start_timestamp,)

        conn = get_db()

        rows = conn.execute(
            f"""
            SELECT *
            FROM scores
            WHERE {timestamp_clause}
            ORDER BY timestamp DESC, id DESC
            """,
            timestamp_values
        ).fetchall()

        conn.close()

        scores = [dict(row) for row in rows]

        return jsonify(scores)

    @app.route("/api/scores", methods=["POST"])
    def add_score():
        values, error = parse_score(request.get_json(silent=True), require_timestamp=False)
        if error:
            return jsonify({"error": error}), 400

        conn = get_db()
        cursor = conn.execute(
            """
            INSERT INTO scores (timestamp, curtain_players, door_players, curtain_score, door_score, notes)
            VALUES (:timestamp, :curtain_players, :door_players, :curtain_score, :door_score, :notes)
            """,
            values
        )
        conn.commit()
        conn.close()

        return jsonify({"success": True, "id": cursor.lastrowid}), 201

    @app.route("/api/scores/<int:score_id>", methods=["PUT"])
    def update_score(score_id):
        values, error = parse_score(request.get_json(silent=True), require_timestamp=True)
        if error:
            return jsonify({"error": error}), 400

        conn = get_db()
        cursor = conn.execute(
            """
            UPDATE scores
            SET timestamp = :timestamp, curtain_players = :curtain_players, door_players = :door_players,
                curtain_score = :curtain_score, door_score = :door_score, notes = :notes
            WHERE id = :id
            """,
            {**values, "id": score_id}
        )
        conn.commit()
        conn.close()

        if cursor.rowcount == 0:
            return jsonify({"error": "Score not found"}), 404

        return jsonify({"success": True, "id": score_id})

    @app.route("/api/scores/<int:score_id>", methods=["DELETE"])
    def delete_score(score_id):
        conn = get_db()
        cursor = conn.execute("DELETE FROM scores WHERE id = ?", (score_id,))
        conn.commit()
        conn.close()

        if cursor.rowcount == 0:
            return jsonify({"error": "Score not found"}), 404

        return jsonify({"success": True})

    return app


app = create_app()
