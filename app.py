from datetime import datetime
import os
from flask import Flask, flash, redirect, render_template, request, session, url_for
from mysql.connector import Error
from werkzeug.security import check_password_hash
from db import get_connection, init_database, test_connection

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "hostelhub-dev-secret-key")

DURATION_OPTIONS = [
    {"label": "120 Days (Full Semester)", "days": 120, "stay_type": "Regular Student"},
    {"label": "45 Days (Sandwich)", "days": 45, "stay_type": "Sandwich Student"},
    {"label": "16 Days (Weekend Block)", "days": 16, "stay_type": "Weekend Student"},
]

PAYMENT_OPTIONS = [
    "MTN Mobile Money",
    "Telecel Cash",
    "Card",
    "Bank Transfer",
]


def _load_all_data():
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("SELECT * FROM settings WHERE id = 1")
    settings = cursor.fetchone() or {
        "total_rooms": 120,
        "available_rooms": 42,
        "booked_rooms": 78,
        "payment_methods": "MTN MoMo, Telecel, Card, Bank",
    }

    cursor.execute("SELECT * FROM rooms ORDER BY id ASC")
    rooms = cursor.fetchall()
    for r in rooms:
        r["code"] = f"Room {r['room_no']} ({r['room_type']})"
        r["price_int"] = int(float(r["price"]))

    cursor.execute("SELECT * FROM bookings ORDER BY id DESC")
    bookings = cursor.fetchall()
    for b in bookings:
        b["price_int"] = int(float(b["price"]))

    cursor.execute("SELECT * FROM rules ORDER BY id ASC")
    rules = cursor.fetchall()

    cursor.execute("SELECT * FROM payments ORDER BY id DESC")
    payments = cursor.fetchall()
    for p in payments:
        p["amount_int"] = int(float(p["amount"]))

    cursor.execute("SELECT * FROM sms_logs ORDER BY id DESC")
    sms_logs = cursor.fetchall()

    cursor.close()
    conn.close()

    stats = {
        "total_rooms": settings["total_rooms"],
        "available_rooms": settings["available_rooms"],
        "booked_rooms": settings["booked_rooms"],
        "rules_count": f"{len(rules)} General Rules",
        "payment_methods": settings["payment_methods"],
    }
    return stats, rooms, bookings, rules, payments, sms_logs


@app.route("/", methods=["GET"])
def index():
    active_tab = request.args.get("tab", "dashboard")
    try:
        stats, rooms, bookings, rules, payments, sms_logs = _load_all_data()
        db_ok = True
        db_msg = "MySQL Connected"
    except Error as exc:
        db_ok = False
        db_msg = f"Database Error: {exc}"
        stats = {
            "total_rooms": 0,
            "available_rooms": 0,
            "booked_rooms": 0,
            "rules_count": "0 Rules",
            "payment_methods": "Offline",
        }
        rooms, bookings, rules, payments, sms_logs = [], [], [], [], []

    return render_template(
        "index.html",
        active_tab=active_tab,
        db_ok=db_ok,
        db_msg=db_msg,
        is_admin=bool(session.get("admin_user")),
        admin_user=session.get("admin_user", ""),
        stats=stats,
        rooms=rooms,
        bookings=bookings,
        rules=rules,
        payments=payments,
        sms_logs=sms_logs,
        durations=DURATION_OPTIONS,
        payment_options=PAYMENT_OPTIONS,
        current_year=datetime.now().year,
    )


# ----------------- STUDENT / CUSTOMER ACTIONS -----------------

@app.route("/book", methods=["POST"])
def create_booking():
    name = request.form.get("student_name", "").strip()
    student_id = request.form.get("student_id", "").strip()
    phone = request.form.get("phone", "").strip()
    duration_label = request.form.get("duration", "120 Days (Full Semester)")
    selected_room = request.form.get("selected_room", "").strip()
    payment_method = request.form.get("payment_method", "MTN Mobile Money")

    if not name or not student_id or not phone or not selected_room:
        flash("Please fill in Student Name, Student ID, Phone, and Room.", "error")
        return redirect(url_for("index", tab="dashboard"))

    matched_duration = next(
        (d for d in DURATION_OPTIONS if d["label"] == duration_label),
        DURATION_OPTIONS[0],
    )
    payment_short = {
        "MTN Mobile Money": "MoMo",
        "Telecel Cash": "Telecel",
        "Card": "Card",
        "Bank Transfer": "Bank",
    }.get(payment_method, payment_method)

    try:
        conn = get_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute("SELECT price FROM rooms WHERE room_no = %s", (selected_room,))
        room = cursor.fetchone()
        price = float(room["price"]) if room else 2500.00

        cursor.execute(
            """
            INSERT INTO bookings (name, student_id, phone, room_no, price, stay_type, days, payment, status)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 'Confirmed')
            """,
            (name, student_id, phone, selected_room, price, matched_duration["stay_type"], f"{matched_duration['days']} Days", payment_short),
        )
        booking_id = cursor.lastrowid

        cursor.execute(
            """
            INSERT INTO payments (booking_id, student_name, student_id, method, amount, status)
            VALUES (%s, %s, %s, %s, %s, 'Paid')
            """,
            (booking_id, name, student_id, payment_method, price),
        )

        sms_text = f"HostelHub: Booking confirmed for {name} (ID: {student_id}) in Room {selected_room}. Paid GHS {int(price):,} via {payment_short}."
        cursor.execute(
            "INSERT INTO sms_logs (phone, message, status) VALUES (%s, %s, 'Delivered')",
            (phone, sms_text),
        )

        cursor.execute(
            """
            UPDATE settings
            SET available_rooms = GREATEST(0, available_rooms - 1),
                booked_rooms = booked_rooms + 1
            WHERE id = 1
            """
        )

        conn.commit()
        cursor.close()
        conn.close()
        flash(f"Booking confirmed for {name} in Room {selected_room}. Payment & SMS receipt recorded.", "success")
    except Error as exc:
        flash(f"Database error: {exc}", "error")

    return redirect(url_for("index", tab="bookings"))


@app.route("/cancel/<int:booking_id>", methods=["POST"])
def cancel_booking(booking_id: int):
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM bookings WHERE id = %s", (booking_id,))
        cursor.execute(
            """
            UPDATE settings
            SET available_rooms = available_rooms + 1,
                booked_rooms = GREATEST(0, booked_rooms - 1)
            WHERE id = 1
            """
        )
        conn.commit()
        cursor.close()
        conn.close()
        flash(f"Booking #{booking_id} cancelled.", "success")
    except Error as exc:
        flash(f"Could not cancel booking: {exc}", "error")

    return redirect(url_for("index", tab=request.form.get("next_tab", "bookings")))


# ----------------- ADMIN AUTHENTICATION -----------------

@app.route("/admin/login", methods=["POST"])
def admin_login():
    username = request.form.get("username", "").strip()
    password = request.form.get("password", "").strip()
    try:
        conn = get_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM admins WHERE username = %s", (username,))
        admin = cursor.fetchone()
        cursor.close()
        conn.close()
        if admin and check_password_hash(admin["password_hash"], password):
            session["admin_user"] = admin["username"]
            flash("Logged in to Admin Portal.", "success")
        else:
            flash("Invalid admin username or password.", "error")
    except Error as exc:
        flash(f"Login error: {exc}", "error")

    return redirect(url_for("index", tab="admin"))


@app.route("/admin/logout", methods=["POST"])
def admin_logout():
    session.pop("admin_user", None)
    flash("Logged out of Admin Portal.", "success")
    return redirect(url_for("index", tab="dashboard"))


def _require_admin():
    if not session.get("admin_user"):
        flash("Please sign in as Admin first.", "error")
        return False
    return True


# ----------------- ADMIN BACKEND CRUD -----------------

@app.route("/admin/settings", methods=["POST"])
def admin_update_settings():
    if not _require_admin():
        return redirect(url_for("index", tab="admin"))
    try:
        total_rooms = int(request.form.get("total_rooms", 120))
        available_rooms = int(request.form.get("available_rooms", 42))
        booked_rooms = int(request.form.get("booked_rooms", 78))
        payment_methods = request.form.get("payment_methods", "").strip() or "MTN MoMo, Telecel, Card, Bank"

        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            UPDATE settings
            SET total_rooms = %s, available_rooms = %s, booked_rooms = %s, payment_methods = %s
            WHERE id = 1
            """,
            (total_rooms, available_rooms, booked_rooms, payment_methods),
        )
        conn.commit()
        cursor.close()
        conn.close()
        flash("Portal KPI counts & payment methods updated.", "success")
    except (ValueError, Error) as exc:
        flash(f"Update failed: {exc}", "error")

    return redirect(url_for("index", tab="admin"))


@app.route("/admin/room/add", methods=["POST"])
def admin_add_room():
    if not _require_admin():
        return redirect(url_for("index", tab="admin"))
    room_no = request.form.get("room_no", "").strip()
    room_type = request.form.get("room_type", "").strip()
    price = request.form.get("price", "0").strip()
    status = request.form.get("status", "Available").strip()
    duration_label = request.form.get("duration_label", "120 Days (Full Semester)").strip()

    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO rooms (room_no, room_type, price, status, duration_label)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (room_no, room_type, float(price), status, duration_label),
        )
        conn.commit()
        cursor.close()
        conn.close()
        flash(f"Added Room {room_no}.", "success")
    except (ValueError, Error) as exc:
        flash(f"Could not add room: {exc}", "error")

    return redirect(url_for("index", tab="admin"))


@app.route("/admin/room/update/<int:room_id>", methods=["POST"])
def admin_update_room(room_id: int):
    if not _require_admin():
        return redirect(url_for("index", tab="admin"))
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            UPDATE rooms
            SET room_type = %s, price = %s, status = %s, duration_label = %s
            WHERE id = %s
            """,
            (
                request.form.get("room_type", "").strip(),
                float(request.form.get("price", 0)),
                request.form.get("status", "Available").strip(),
                request.form.get("duration_label", "").strip(),
                room_id,
            ),
        )
        conn.commit()
        cursor.close()
        conn.close()
        flash("Room updated.", "success")
    except (ValueError, Error) as exc:
        flash(f"Could not update room: {exc}", "error")

    return redirect(url_for("index", tab="admin"))


@app.route("/admin/room/delete/<int:room_id>", methods=["POST"])
def admin_delete_room(room_id: int):
    if not _require_admin():
        return redirect(url_for("index", tab="admin"))
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM rooms WHERE id = %s", (room_id,))
        conn.commit()
        cursor.close()
        conn.close()
        flash("Room deleted.", "success")
    except Error as exc:
        flash(f"Could not delete room: {exc}", "error")

    return redirect(url_for("index", tab="admin"))


@app.route("/admin/rule/add", methods=["POST"])
def admin_add_rule():
    if not _require_admin():
        return redirect(url_for("index", tab="admin"))
    rule_text = request.form.get("rule_text", "").strip()
    if rule_text:
        try:
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute("INSERT INTO rules (rule_text) VALUES (%s)", (rule_text,))
            conn.commit()
            cursor.close()
            conn.close()
            flash("Hostel rule added.", "success")
        except Error as exc:
            flash(f"Could not add rule: {exc}", "error")
    return redirect(url_for("index", tab="admin"))


@app.route("/admin/rule/update/<int:rule_id>", methods=["POST"])
def admin_update_rule(rule_id: int):
    if not _require_admin():
        return redirect(url_for("index", tab="admin"))
    rule_text = request.form.get("rule_text", "").strip()
    if rule_text:
        try:
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute(
                "UPDATE rules SET rule_text = %s WHERE id = %s",
                (rule_text, rule_id),
            )
            conn.commit()
            cursor.close()
            conn.close()
            flash("Hostel rule updated.", "success")
        except Error as exc:
            flash(f"Could not update rule: {exc}", "error")
    else:
        flash("Rule text cannot be empty.", "error")
    return redirect(url_for("index", tab="admin"))


@app.route("/admin/rule/delete/<int:rule_id>", methods=["POST"])
def admin_delete_rule(rule_id: int):
    if not _require_admin():
        return redirect(url_for("index", tab="admin"))
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM rules WHERE id = %s", (rule_id,))
        conn.commit()
        cursor.close()
        conn.close()
        flash("Hostel rule removed.", "success")
    except Error as exc:
        flash(f"Could not delete rule: {exc}", "error")
    return redirect(url_for("index", tab="admin"))


if __name__ == "__main__":
    ok, msg = test_connection()
    print(f"[STARTUP]: {msg}")
    app.run(host="127.0.0.1", port=5000, debug=True)