# app.py
# ติดตั้ง library ที่จำเป็นก่อนรัน: pip install Flask Flask-Cors

import sqlite3
from flask import Flask, jsonify, request, render_template
import os
from datetime import datetime

# --- การตั้งค่าพื้นฐาน ---
DATABASE = 'dormitory.db'
app = Flask(__name__, template_folder='templates')
from flask_cors import CORS
CORS(app) 

# --- ฟังก์ชันสำหรับเชื่อมต่อฐานข้อมูล ---
def get_db_connection():
    """สร้างการเชื่อมต่อกับฐานข้อมูล SQLite"""
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

# --- ฟังก์ชันสำหรับเตรียมฐานข้อมูล ---
def init_db():
    if os.path.exists(DATABASE):
        return

    print("กำลังสร้างและเตรียมฐานข้อมูล...")
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # --- สร้างตารางต่างๆ ---
    cursor.execute('CREATE TABLE buildings (id TEXT PRIMARY KEY, name TEXT NOT NULL)')
    cursor.execute('''
        CREATE TABLE rooms (
            id INTEGER PRIMARY KEY AUTOINCREMENT, building_id TEXT NOT NULL,
            room_number TEXT NOT NULL UNIQUE, status TEXT NOT NULL DEFAULT 'available',
            floor INTEGER NOT NULL, row INTEGER NOT NULL,
            FOREIGN KEY (building_id) REFERENCES buildings (id)
        )
    ''')
    cursor.execute('''
        CREATE TABLE bookings (
            id INTEGER PRIMARY KEY AUTOINCREMENT, room_number TEXT NOT NULL,
            tenant_name TEXT NOT NULL, phone TEXT, email TEXT,
            booking_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    cursor.execute('''
        CREATE TABLE users (
            id INTEGER PRIMARY KEY AUTOINCREMENT, email TEXT NOT NULL UNIQUE,
            password TEXT NOT NULL, name TEXT NOT NULL, phone TEXT,
            room_number TEXT 
        )
    ''')
    cursor.execute('''
        CREATE TABLE bills (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            room_number TEXT NOT NULL,
            bill_date TEXT NOT NULL,
            amount REAL NOT NULL,
            status TEXT NOT NULL DEFAULT 'unpaid',
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    ''')
    cursor.execute('''
        CREATE TABLE maintenance_requests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            room_number TEXT NOT NULL,
            issue_type TEXT NOT NULL,
            description TEXT,
            status TEXT NOT NULL DEFAULT 'sent_request', -- sent_request, approved, technician_assigned, completed
            request_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    ''')
    cursor.execute('''
        CREATE TABLE cleaning_requests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            room_number TEXT NOT NULL,
            cleaning_type TEXT NOT NULL,
            details TEXT,
            request_date TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending', -- pending, approved, completed
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    ''')
    
    # --- เพิ่มข้อมูลตัวอย่าง ---
    buildings_data = [
        ('A', 'ตึก A'), ('B', 'ตึก B'), ('C', 'ตึก C'), ('D', 'ตึก D'),
        ('G', 'ตึก G'), ('H', 'ตึก H'), ('I', 'ตึก I'), ('J', 'ตึก J'),
        ('K', 'ตึก K'), ('M', 'ตึก M'), ('N', 'ตึก N'), ('O', 'ตึก O')
    ]
    cursor.executemany("INSERT INTO buildings (id, name) VALUES (?, ?)", buildings_data)

    rooms_data = []
    for building_id, _ in buildings_data:
        for floor in range(1, 4): # ทุกตึกมี 3 ชั้น
            for room_num in range(1, 9): # แต่ละชั้นมี 8 ห้อง
                room_number_str = f"{building_id}{floor}{room_num:02d}"
                status = 'available' if room_num % 4 != 0 else 'unavailable'
                row = 1 if room_num <= 4 else 2
                rooms_data.append((building_id, room_number_str, status, floor, row))
    cursor.executemany("INSERT INTO rooms (building_id, room_number, status, floor, row) VALUES (?, ?, ?, ?, ?)", rooms_data)
    
    users_data = [
        (1, 'user1@test.com', 'pass123', 'สมชาย ใจดี', '0812345678', 'A101'),
        (2, 'user2@test.com', 'pass123', 'สมศรี มีสุข', '0898765432', 'B202')
    ]
    cursor.executemany("INSERT INTO users (id, email, password, name, phone, room_number) VALUES (?, ?, ?, ?, ?, ?)", users_data)

    maintenance_data = [
        (1, 'A101', 'น้ำรั่ว', 'ก๊อกน้ำในห้องน้ำรั่วซึม', 'completed'),
        (1, 'A101', 'ไฟฟ้า', 'หลอดไฟกระพริบ', 'technician_assigned'),
        (1, 'A101', 'แอร์', 'แอร์ไม่เย็น', 'approved'),
        (1, 'A101', 'อินเทอร์เน็ต', 'สัญญาณเน็ตหลุดบ่อย', 'sent_request')
    ]
    cursor.executemany("INSERT INTO maintenance_requests (user_id, room_number, issue_type, description, status) VALUES (?, ?, ?, ?, ?)", maintenance_data)

    bills_data = [
        (1, 'A101', '2025-08-01', 3500.00, 'paid'),
        (1, 'A101', '2025-09-01', 3550.50, 'unpaid')
    ]
    cursor.executemany("INSERT INTO bills (user_id, room_number, bill_date, amount, status) VALUES (?, ?, ?, ?, ?)", bills_data)


    conn.commit()
    conn.close()
    print("เตรียมฐานข้อมูลเรียบร้อยแล้ว")

# --- API Endpoints ---
@app.route('/api/buildings', methods=['GET'])
def get_buildings():
    conn = get_db_connection()
    buildings = conn.execute('SELECT * FROM buildings ORDER BY id').fetchall()
    conn.close()
    return jsonify([dict(row) for row in buildings])

@app.route('/api/rooms', methods=['GET'])
def get_rooms():
    building_id = request.args.get('building')
    if not building_id:
        return jsonify({"error": "จำเป็นต้องระบุรหัสตึก"}), 400
    conn = get_db_connection()
    rooms = conn.execute('SELECT * FROM rooms WHERE building_id = ? ORDER BY floor, row, room_number', (building_id,)).fetchall()
    conn.close()
    return jsonify([dict(row) for row in rooms])

@app.route('/api/book', methods=['POST'])
def book_room():
    data = request.get_json()
    room_number = data.get('roomNumber')
    tenant_name = data.get('tenantName')
    phone = data.get('phone')
    email = data.get('email')

    if not all([room_number, tenant_name, phone, email]):
        return jsonify({"error": "ข้อมูลการจองไม่ครบถ้วน"}), 400

    conn = get_db_connection()
    try:
        room = conn.execute('SELECT status FROM rooms WHERE room_number = ?', (room_number,)).fetchone()
        if room is None or room['status'] != 'available':
            conn.close()
            return jsonify({"error": "ห้องนี้ไม่ว่างสำหรับการจอง"}), 409

        conn.execute('INSERT INTO bookings (room_number, tenant_name, phone, email) VALUES (?, ?, ?, ?)', 
                     (room_number, tenant_name, phone, email))
        conn.execute("UPDATE rooms SET status = 'unavailable' WHERE room_number = ?", (room_number,))
        conn.commit()
    except Exception as e:
        conn.rollback()
        print(f"Error in book_room: {e}") 
        return jsonify({"error": "เกิดข้อผิดพลาดขึ้นในฝั่งเซิร์ฟเวอร์"}), 500
    finally:
        conn.close()
    
    return jsonify({"message": f"ห้อง {room_number} ถูกจองสำหรับคุณ {tenant_name} เรียบร้อยแล้ว"}), 201

@app.route('/api/register-tenant', methods=['POST'])
def register_tenant():
    data = request.get_json()
    name = data.get('name')
    email = data.get('email')
    password = data.get('password')
    phone = data.get('phone')

    if not all([name, email, password, phone]):
        return jsonify({"error": "ข้อมูลการลงทะเบียนไม่ครบถ้วน"}), 400

    conn = get_db_connection()
    try:
        user = conn.execute('SELECT id FROM users WHERE email = ?', (email,)).fetchone()
        if user:
            return jsonify({"error": "อีเมลนี้ถูกใช้งานแล้ว"}), 409

        conn.execute('INSERT INTO users (name, email, password, phone) VALUES (?, ?, ?, ?)', 
                     (name, email, password, phone))
        conn.commit()
    except Exception as e:
        conn.rollback()
        print(f"Error in register_tenant: {e}")
        return jsonify({"error": "เกิดข้อผิดพลาดในฝั่งเซิร์ฟเวอร์"}), 500
    finally:
        conn.close()
    
    return jsonify({"message": "ลงทะเบียนสำเร็จ!"}), 201

@app.route('/api/login', methods=['POST'])
def login():
    data = request.get_json()
    email = data.get('email')
    password = data.get('password')

    if not all([email, password]):
        return jsonify({"error": "กรุณากรอกอีเมลและรหัสผ่าน"}), 400
    
    conn = get_db_connection()
    user = conn.execute('SELECT * FROM users WHERE email = ? AND password = ?', (email, password)).fetchone()
    conn.close()

    if user:
        return jsonify({
            "message": "เข้าสู่ระบบสำเร็จ",
            "user": dict(user)
        }), 200
    else:
        return jsonify({"error": "อีเมลหรือรหัสผ่านไม่ถูกต้อง"}), 401

@app.route('/api/bills', methods=['GET'])
def get_bills():
    user_id = request.args.get('userId')
    if not user_id:
        return jsonify({"error": "จำเป็นต้องระบุ userId"}), 400
    conn = get_db_connection()
    bills = conn.execute('SELECT * FROM bills WHERE user_id = ? ORDER BY bill_date DESC', (user_id,)).fetchall()
    conn.close()
    return jsonify([dict(row) for row in bills])

@app.route('/api/maintenance-requests', methods=['POST'])
def create_maintenance_request():
    data = request.get_json()
    user_id = data.get('userId')
    room_number = data.get('roomNumber')
    issue_type = data.get('issueType')
    description = data.get('description')
    
    if not all([user_id, room_number, issue_type]):
        return jsonify({"error": "ข้อมูลไม่ครบถ้วน"}), 400
    
    conn = get_db_connection()
    try:
        conn.execute(
            'INSERT INTO maintenance_requests (user_id, room_number, issue_type, description) VALUES (?, ?, ?, ?)',
            (user_id, room_number, issue_type, description)
        )
        conn.commit()
        return jsonify({"message": "ส่งคำขอแจ้งซ่อมเรียบร้อยแล้ว"}), 201
    except Exception as e:
        conn.rollback()
        print(f"Error in create_maintenance_request: {e}")
        return jsonify({"error": "เกิดข้อผิดพลาดในฝั่งเซิร์ฟเวอร์"}), 500
    finally:
        conn.close()

@app.route('/api/my-maintenance-requests', methods=['GET'])
def get_my_maintenance_requests():
    user_id = request.args.get('userId')
    if not user_id:
        return jsonify({"error": "จำเป็นต้องระบุ userId"}), 400
    conn = get_db_connection()
    requests = conn.execute(
        'SELECT * FROM maintenance_requests WHERE user_id = ? ORDER BY request_date DESC', 
        (user_id,)
    ).fetchall()
    conn.close()
    return jsonify([dict(row) for row in requests])

@app.route('/api/cleaning-requests', methods=['POST'])
def create_cleaning_request():
    data = request.get_json()
    user_id = data.get('userId')
    room_number = data.get('roomNumber')
    cleaning_type = data.get('cleaningType')
    details = data.get('details')
    request_date = data.get('requestDate')

    if not all([user_id, room_number, cleaning_type, request_date]):
        return jsonify({"error": "ข้อมูลไม่ครบถ้วน"}), 400
    
    conn = get_db_connection()
    try:
        conn.execute(
            'INSERT INTO cleaning_requests (user_id, room_number, cleaning_type, details, request_date) VALUES (?, ?, ?, ?, ?)',
            (user_id, room_number, cleaning_type, details, request_date)
        )
        conn.commit()
        return jsonify({"message": "ส่งคำขอทำความสะอาดเรียบร้อยแล้ว"}), 201
    except Exception as e:
        conn.rollback()
        print(f"Error in create_cleaning_request: {e}")
        return jsonify({"error": "เกิดข้อผิดพลาดในฝั่งเซิร์ฟเวอร์"}), 500
    finally:
        conn.close()

# --- Web Page Routes ---
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/floor_selection')
def floor_selection_page():
    return render_template('floor_selection.html')

@app.route('/registration')
def registration_page():
    return render_template('registration.html')

@app.route('/confirmation')
def confirmation_page():
    return render_template('confirmation.html')

@app.route('/register')
def tenant_registration_page():
    return render_template('tenant_registration.html')

@app.route('/login')
def login_page():
    return render_template('login.html')

@app.route('/user_menu')
def user_menu_page():
    return render_template('user_menu.html')

@app.route('/bills')
def bills_page():
    return render_template('bills.html')

@app.route('/maintenance_request')
def maintenance_request_page():
    return render_template('maintenance_request.html')

@app.route('/maintenance_status')
def maintenance_status_page():
    return render_template('maintenance_status.html')

@app.route('/cleaning_request')
def cleaning_request_page():
    return render_template('cleaning_request.html')

if __name__ == '__main__':
    init_db()
    app.run(debug=True, port=5000)

