import os
from dotenv import load_dotenv
import mysql.connector
from mysql.connector import Error
from werkzeug.security import generate_password_hash

load_dotenv()

MYSQL_HOST = os.environ.get("MYSQL_HOST", "localhost")
MYSQL_PORT = int(os.environ.get("MYSQL_PORT", "3306"))
MYSQL_USER = os.environ.get("MYSQL_USER", "root")
MYSQL_PASSWORD = os.environ.get("MYSQL_PASSWORD", "")
MYSQL_DB = os.environ.get("MYSQL_DB", "hostelhub_db")


def get_server_connection():
    """Connect to MySQL server (uses utf8 to prevent Error 1115 on older MySQL)."""
    return mysql.connector.connect(
        host=MYSQL_HOST,
        port=MYSQL_PORT,
        user=MYSQL_USER,
        password=MYSQL_PASSWORD,
        charset="utf8",
        collation="utf8_general_ci",
        use_pure=True,
    )


def get_connection():
    """Connect directly to hostelhub_db."""
    return mysql.connector.connect(
        host=MYSQL_HOST,
        port=MYSQL_PORT,
        user=MYSQL_USER,
        password=MYSQL_PASSWORD,
        database=MYSQL_DB,
        charset="utf8",
        collation="utf8_general_ci",
        use_pure=True,
    )


def init_database():
    """Auto-create database, tables, and starter records."""
    server_conn = get_server_connection()
    server_cursor = server_conn.cursor()
    server_cursor.execute(f"CREATE DATABASE IF NOT EXISTS `{MYSQL_DB}`")
    server_conn.commit()
    server_cursor.close()
    server_conn.close()

    conn = get_connection()
    cursor = conn.cursor()

    # Admin users table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS admins (
            id INT AUTO_INCREMENT PRIMARY KEY,
            username VARCHAR(50) UNIQUE NOT NULL,
            password_hash VARCHAR(255) NOT NULL
        )
    """)

    # Editable KPI / portal settings table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS settings (
            id INT PRIMARY KEY,
            total_rooms INT NOT NULL DEFAULT 120,
            available_rooms INT NOT NULL DEFAULT 42,
            booked_rooms INT NOT NULL DEFAULT 78,
            payment_methods VARCHAR(255) NOT NULL DEFAULT 'MTN MoMo, Telecel, Card, Bank'
        )
    """)

    # Rooms table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS rooms (
            id INT AUTO_INCREMENT PRIMARY KEY,
            room_no VARCHAR(20) UNIQUE NOT NULL,
            room_type VARCHAR(50) NOT NULL,
            price DECIMAL(10, 2) NOT NULL,
            status VARCHAR(20) NOT NULL DEFAULT 'Available',
            duration_label VARCHAR(50) NOT NULL DEFAULT '120 Days (Full Semester)'
        )
    """)

    # Bookings table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS bookings (
            id INT AUTO_INCREMENT PRIMARY KEY,
            name VARCHAR(100) NOT NULL,
            student_id VARCHAR(50) NOT NULL,
            phone VARCHAR(30) NOT NULL,
            room_no VARCHAR(20) NOT NULL,
            price DECIMAL(10, 2) NOT NULL,
            stay_type VARCHAR(50) NOT NULL,
            days VARCHAR(30) NOT NULL,
            payment VARCHAR(30) NOT NULL,
            status VARCHAR(20) NOT NULL DEFAULT 'Confirmed',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Hostel Rules table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS rules (
            id INT AUTO_INCREMENT PRIMARY KEY,
            rule_text TEXT NOT NULL
        )
    """)

    # Payments log table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS payments (
            id INT AUTO_INCREMENT PRIMARY KEY,
            booking_id INT,
            student_name VARCHAR(100) NOT NULL,
            student_id VARCHAR(50) NOT NULL,
            method VARCHAR(40) NOT NULL,
            amount DECIMAL(10, 2) NOT NULL,
            status VARCHAR(20) NOT NULL DEFAULT 'Paid',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # SMS Gateway log table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS sms_logs (
            id INT AUTO_INCREMENT PRIMARY KEY,
            phone VARCHAR(30) NOT NULL,
            message TEXT NOT NULL,
            status VARCHAR(20) NOT NULL DEFAULT 'Delivered',
            sent_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Seed default admin account (admin / admin123)
    cursor.execute("SELECT COUNT(*) FROM admins")
    if cursor.fetchone()[0] == 0:
        cursor.execute(
            "INSERT INTO admins (username, password_hash) VALUES (%s, %s)",
            ("admin", generate_password_hash("admin123")),
        )

    # Seed settings row
    cursor.execute("SELECT COUNT(*) FROM settings")
    if cursor.fetchone()[0] == 0:
        cursor.execute(
            """
            INSERT INTO settings (id, total_rooms, available_rooms, booked_rooms, payment_methods)
            VALUES (1, 120, 42, 78, 'MTN MoMo, Telecel, Card, Bank')
            """
        )

    # Seed sample rooms
    cursor.execute("SELECT COUNT(*) FROM rooms")
    if cursor.fetchone()[0] == 0:
        cursor.executemany(
            """
            INSERT INTO rooms (room_no, room_type, price, status, duration_label)
            VALUES (%s, %s, %s, %s, %s)
            """,
            [
                ("A101", "2-in-a-Room", 2500.00, "Available", "120 Days (Full Semester)"),
                ("B201", "4-in-a-Room", 1500.00, "Available", "45 Days (Sandwich)"),
                ("B202", "2-in-a-Room", 2500.00, "Booked", "16 Days (Weekend)"),
            ],
        )

    # Seed sample rules
    cursor.execute("SELECT COUNT(*) FROM rules")
    if cursor.fetchone()[0] == 0:
        cursor.executemany(
            "INSERT INTO rules (rule_text) VALUES (%s)",
            [
                ("Check-in/out: Standard semester stay (e.g. 120 days for Regular, 45 days for Sandwich, weekend block).",),
                ("Curfew: Main gate locks at 10:00 PM. No unauthorized overnight guests.",),
                ("Conduct: Maintain quiet hours (10 PM - 6 AM). Zero tolerance for vandalism, smoking, or noise pollution.",),
                ("Cleanliness: Weekly room inspections; dispose of waste at designated dump sites.",),
            ],
        )

    # Seed sample bookings
    cursor.execute("SELECT COUNT(*) FROM bookings")
    if cursor.fetchone()[0] == 0:
        cursor.executemany(
            """
            INSERT INTO bookings (name, student_id, phone, room_no, price, stay_type, days, payment, status)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            [
                ("Ama Mensah", "5240100999", "+233 24 000 0000", "A101", 2500.00, "Regular Student", "120 Days", "MoMo", "Confirmed"),
                ("Kwame Osei", "5240100812", "+233 20 111 2222", "B201", 1500.00, "Sandwich Student", "45 Days", "Card", "Confirmed"),
                ("Efua Bedu", "524010315", "+233 50 333 4444", "B202", 2500.00, "Weekend Student", "16 Days", "Telecel", "Confirmed"),
            ],
        )

    conn.commit()
    cursor.close()
    conn.close()


def test_connection():
    """Initialize and verify MySQL connection."""
    try:
        init_database()
        return True, "MySQL Connected"
    except Error as exc:
        return False, f"MySQL Error: {exc}"