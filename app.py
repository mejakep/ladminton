from flask import Flask, request, jsonify, render_template
import sqlite3
import time
from datetime import datetime, timedelta
import os

DB_PATH = os.environ.get("DB_PATH", "/data/app.db")


def get_db():
    conn = sqlite3.connect(DB_PATH)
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

def create_app():
    app = Flask(__name__)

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

        if date_filter and any([all_filter, start_filter, end_filter]):
            return jsonify({"error": "date cannot be combined with another filter"}), 400

        if all_filter and any([start_filter, end_filter]):
            return jsonify({"error": "all cannot be combined with timestamp filters"}), 400

        if all_filter is not None and all_filter.lower() not in ["true", "false"]:
            return jsonify({"error": "all must be true or false"}), 400

        if all_filter and all_filter.lower() == "false":
            all_filter = None

        if date_filter:
            try:
                selected_date = datetime.strptime(date_filter, "%Y-%m-%d")
            except ValueError:
                return jsonify({"error": "date must use YYYY-MM-DD format"}), 400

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
            today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
            start_timestamp = int(today.timestamp())
            timestamp_clause = "timestamp >= ?"
            timestamp_values = (start_timestamp,)

        conn = get_db()

        rows = conn.execute(
            f"""
            SELECT *
            FROM scores
            WHERE {timestamp_clause}
            ORDER BY id DESC
            """,
            timestamp_values
        ).fetchall()

        conn.close()

        scores = [dict(row) for row in rows]

        return jsonify(scores)


    @app.route("/api/scores", methods=["POST"])
    def add_score():
        data = request.json

        curtain_players = data.get("curtain_players")
        door_players = data.get("door_players")
        curtain_score = data.get("curtain_score")
        door_score = data.get("door_score")
        timestamp = data.get("timestamp", int(time.time()))
        notes = data.get("notes")

        if notes is not None:
            notes = notes.strip()

        if notes == "":
            notes = None

        if not all([curtain_players, door_players, curtain_score is not None, door_score is not None]):
            return jsonify({"error": "Missing at least one required input"}), 400

        try:
            timestamp = int(timestamp)
        except (TypeError, ValueError):
            return jsonify({"error": "Timestamp must be an integer"}), 400

        if timestamp < 0:
            return jsonify({"error": "Timestamp must be non-negative"}), 400

        conn = get_db()

        conn.execute(
            "INSERT INTO scores (timestamp, curtain_players, door_players, curtain_score, door_score, notes) VALUES (?, ?, ?, ?, ?, ?)",
            (timestamp, curtain_players, door_players, curtain_score, door_score, notes)
        )

        conn.commit()
        conn.close()

        return jsonify({"success": True})

    @app.route("/api/scores/<int:score_id>", methods=["PUT"])
    def update_score(score_id):
        data = request.json or {}

        curtain_players = str(data.get("curtain_players", "")).strip()
        door_players = str(data.get("door_players", "")).strip()
        notes = data.get("notes")
        notes = notes.strip() if isinstance(notes, str) else None
        if notes == "":
            notes = None

        try:
            curtain_score = int(data["curtain_score"])
            door_score = int(data["door_score"])
            timestamp = int(data["timestamp"])
        except (KeyError, TypeError, ValueError):
            return jsonify({"error": "Scores and timestamp must be integers"}), 400

        if not curtain_players or not door_players or curtain_score < 0 or door_score < 0 or timestamp < 0:
            return jsonify({"error": "Missing or invalid score input"}), 400

        conn = get_db()
        cursor = conn.execute(
            """
            UPDATE scores
            SET timestamp = ?, curtain_players = ?, door_players = ?,
                curtain_score = ?, door_score = ?, notes = ?
            WHERE id = ?
            """,
            (timestamp, curtain_players, door_players, curtain_score, door_score, notes, score_id)
        )
        conn.commit()
        conn.close()

        if cursor.rowcount == 0:
            return jsonify({"error": "Score not found"}), 404

        return jsonify({"success": True})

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


if __name__ == "__main__":
    init_db()
    #app.run(host="0.0.0.0", port=5000, debug=True)