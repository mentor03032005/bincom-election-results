from flask import Flask, render_template, jsonify, request
import mysql.connector

app = Flask(__name__)


def get_db_connection():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="",
        database="bincom_test"
    )


@app.route("/")
def home():
    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    cursor.execute("SELECT * FROM states")
    states = cursor.fetchall()

    cursor.close()
    connection.close()

    return render_template("index.html", states=states)


@app.route("/get-lgas/<state_id>")
def get_lgas(state_id):
    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    cursor.execute(
        "SELECT lga_id, lga_name FROM lga WHERE state_id = %s",
        (state_id,)
    )

    lgas = cursor.fetchall()

    cursor.close()
    connection.close()

    return jsonify(lgas)
@app.route("/get-polling-units/<lga_id>")
def get_polling_units(lga_id):
    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    cursor.execute(
        """
        SELECT uniqueid, polling_unit_name, polling_unit_number
        FROM polling_unit
        WHERE lga_id = %s
        """,
        (lga_id,)
    )

    polling_units = cursor.fetchall()

    cursor.close()
    connection.close()

    return jsonify(polling_units)
@app.route("/get-results/<polling_unit_id>")
def get_results(polling_unit_id):
    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    cursor.execute(
        """
        SELECT party_abbreviation, party_score
        FROM announced_pu_results
        WHERE polling_unit_uniqueid = %s
        """,
        (polling_unit_id,)
    )

    results = cursor.fetchall()

    cursor.close()
    connection.close()

    return jsonify(results)
@app.route("/get-lga-results/<lga_id>")
def get_lga_results(lga_id):
    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    cursor.execute(
        """
        SELECT
            r.party_abbreviation,
            SUM(r.party_score) AS total_score
        FROM announced_pu_results r
        JOIN polling_unit p
            ON r.polling_unit_uniqueid = p.uniqueid
        WHERE p.lga_id = %s
        GROUP BY r.party_abbreviation
        ORDER BY r.party_abbreviation
        """,
        (lga_id,)
    )

    results = cursor.fetchall()

    cursor.close()
    connection.close()

    return jsonify(results)
@app.route("/get-wards/<lga_id>")
def get_wards(lga_id):
    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    cursor.execute(
        "SELECT ward_id, ward_name FROM ward WHERE lga_id = %s",
        (lga_id,)
    )

    wards = cursor.fetchall()

    cursor.close()
    connection.close()

    return jsonify(wards)
@app.route("/get-parties")
def get_parties():
    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    cursor.execute(
        """
        SELECT LEFT(partyid, 4) AS party_abbreviation, partyname
        FROM party
        """
    )

    parties = cursor.fetchall()

    cursor.close()
    connection.close()

    return jsonify(parties)
@app.route("/save-results", methods=["POST"])
def save_results():
    data = request.get_json()

    pu_name = data.get("pu_name")
    lga_id = data.get("lga_id")
    ward_id = data.get("ward_id")
    scores = data.get("scores", {})

    if not pu_name or not lga_id or not ward_id:
        return jsonify({"error": "Please complete all fields."}), 400

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        # Confirm that the selected ward belongs to the selected LGA
        cursor.execute(
            "SELECT ward_id FROM ward WHERE ward_id = %s AND lga_id = %s LIMIT 1",
            (ward_id, lga_id)
        )

        if not cursor.fetchone():
            return jsonify({"error": "Invalid ward selected."}), 400

        # Get the next polling unit ID
        cursor.execute(
            "SELECT COALESCE(MAX(polling_unit_id), 0) + 1 AS next_id FROM polling_unit"
        )
        next_id = cursor.fetchone()["next_id"]

        # Create the new polling unit
        cursor.execute(
            """
            INSERT INTO polling_unit
            (polling_unit_id, ward_id, lga_id, polling_unit_name)
            VALUES (%s, %s, %s, %s)
            """,
            (next_id, ward_id, lga_id, pu_name)
        )

        new_pu_id = cursor.lastrowid

        # Get all political parties
        cursor.execute(
            "SELECT LEFT(partyid, 4) AS abbreviation FROM party"
        )
        parties = cursor.fetchall()

        # Save each party's score
        for party in parties:
            abbreviation = party["abbreviation"]
            score = int(scores.get(abbreviation, 0))

            if score < 0:
                raise ValueError("Vote scores cannot be negative.")

            cursor.execute(
                """
                INSERT INTO announced_pu_results
                (polling_unit_uniqueid, party_abbreviation,
                 party_score, entered_by_user, date_entered, user_ip_address)
                VALUES (%s, %s, %s, %s, NOW(), %s)
                """,
                (
                    new_pu_id,
                    abbreviation,
                    score,
                    "Web Form",
                    request.remote_addr or "Unknown"
                )
            )

        connection.commit()

        return jsonify({
            "message": "Polling unit and election results saved successfully!"
        })

    except Exception as error:
        connection.rollback()
        return jsonify({"error": str(error)}), 500

    finally:
        cursor.close()
        connection.close()


if __name__ == "__main__":
    app.run(debug=True)