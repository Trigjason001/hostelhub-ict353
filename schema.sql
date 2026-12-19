CREATE DATABASE IF NOT EXISTS hostelhub_db;
USE hostelhub_db;

CREATE TABLE IF NOT EXISTS rooms (
    id INT AUTO_INCREMENT PRIMARY KEY,
    room_no VARCHAR(20) UNIQUE NOT NULL,
    room_type VARCHAR(50) NOT NULL,
    price DECIMAL(10, 2) NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'Available',
    duration_label VARCHAR(50) NOT NULL DEFAULT '12 Days continuing'
);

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
);

INSERT IGNORE INTO rooms (room_no, room_type, price, status, duration_label) VALUES
    ('A101', '2-in-a-Room', 2500.00, 'Available', '12 Days continuing'),
    ('B201', '4-in-a-Room', 1500.00, 'Available', 'Booked'),
    ('B202', '2-in-a-Room', 2500.00, 'Available', '16 Days confirming');

INSERT IGNORE INTO bookings (id, name, student_id, phone, room_no, price, stay_type, days, payment, status) VALUES
    (1, 'Ama Mensah', '5240100999', '+233 24 000 0000', 'A101', 2500.00, 'Regular Student', '120 Days', 'MoMo', 'Confirmed'),
    (2, 'Kwame Osei', '5240100812', '+233 20 111 2222', 'B201', 1500.00, 'Sandwich Student', '45 Days', 'Card', 'Confirmed'),
    (3, 'Efua Bedu', '524010315', '+233 50 333 4444', 'B202', 2500.00, 'Weekend Student', '16 Days', 'Telecel', 'Confirmed');