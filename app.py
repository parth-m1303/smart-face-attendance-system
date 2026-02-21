import os
from flask import Flask, request, jsonify, render_template, session, redirect, url_for, render_template_string
from flask_sqlalchemy import SQLAlchemy
from flask_cors import CORS
import face_recognition
import cv2
import numpy as np
from PIL import Image
import base64
import io
import bcrypt
from datetime import datetime, timedelta
import json
import logging
from dotenv import load_dotenv
import threading
import time

# Load environment variables
load_dotenv('config.env')

app = Flask(__name__)

# Configuration from environment variables
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'your-secret-key-change-in-production')
app.config['SQLALCHEMY_DATABASE_URI'] = os.getenv('DATABASE_URL', 'sqlite:///attendance.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.config['SESSION_COOKIE_SECURE'] = os.getenv('SESSION_COOKIE_SECURE', 'False').lower() == 'true'
app.permanent_session_lifetime = timedelta(hours=int(os.getenv('SESSION_LIFETIME_HOURS', '8')))

# Face recognition configuration
FACE_RECOGNITION_TOLERANCE = float(os.getenv('FACE_RECOGNITION_TOLERANCE', '0.7'))  # Increased tolerance
FACE_RECOGNITION_MODEL = os.getenv('FACE_RECOGNITION_MODEL', 'hog')
PIN_ONLY_MODE = os.getenv('PIN_ONLY_MODE', 'False').lower() == 'true'  # Bypass face recognition for testing

# Admin configuration
ADMIN_USERNAME = os.getenv('ADMIN_USERNAME', 'admin')
ADMIN_PASSWORD = os.getenv('ADMIN_PASSWORD', 'admin123')

# Employee section access credentials (separate from admin if provided)
EMPLOYEE_SECTION_USERNAME = os.getenv('EMPLOYEE_SECTION_USERNAME', ADMIN_USERNAME)
EMPLOYEE_SECTION_PASSWORD = os.getenv('EMPLOYEE_SECTION_PASSWORD', ADMIN_PASSWORD)

# Server configuration
PORT = int(os.getenv('PORT', '5001'))
HOST = os.getenv('HOST', '0.0.0.0')

db = SQLAlchemy(app)
CORS(app)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('attendance.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Backup configuration
BACKUP_ENABLED = os.getenv('BACKUP_ENABLED', 'True').lower() == 'true'
BACKUP_INTERVAL_HOURS = int(os.getenv('BACKUP_INTERVAL_HOURS', '24'))

def create_backup():
    """Create a database backup"""
    try:
        import shutil
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_filename = f"attendance_backup_{timestamp}.db"
        backup_dir = 'backups'
        
        if not os.path.exists(backup_dir):
            os.makedirs(backup_dir)
        
        backup_path = os.path.join(backup_dir, backup_filename)
        shutil.copy2('instance/attendance.db', backup_path)
        
        logger.info(f"Automatic backup created: {backup_filename}")
        return True
    except Exception as e:
        logger.error(f"Error creating backup: {e}")
        return False

def backup_scheduler():
    """Background thread for automatic backups"""
    while True:
        try:
            time.sleep(BACKUP_INTERVAL_HOURS * 3600)  # Convert hours to seconds
            if BACKUP_ENABLED:
                create_backup()
        except Exception as e:
            logger.error(f"Backup scheduler error: {e}")

# Database Models
class Employee(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    phone = db.Column(db.String(20), nullable=False)
    hashed_pin = db.Column(db.String(255), nullable=False)
    original_pin = db.Column(db.String(4), nullable=False)  # Store original PIN for admin view
    face_embedding = db.Column(db.Text, nullable=False)  # JSON string of face encoding
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)  # When employee was added
    
    def __repr__(self):
        return f'<Employee {self.name}>'

class AttendanceLog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    employee_id = db.Column(db.Integer, db.ForeignKey('employee.id'), nullable=False)
    timestamp = db.Column(db.DateTime, nullable=False, default=datetime.now)
    status = db.Column(db.String(20), nullable=False)  # PRESENT, ABSENT, ERROR
    
    def __repr__(self):
        return f'<AttendanceLog {self.employee_id} - {self.status}>'

class EmployeeLog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    employee_name = db.Column(db.String(100), nullable=False)
    employee_pin = db.Column(db.String(4), nullable=False)
    action = db.Column(db.String(20), nullable=False)  # ADDED, DELETED
    timestamp = db.Column(db.DateTime, nullable=False, default=datetime.now)
    
    def __repr__(self):
        return f'<EmployeeLog {self.employee_name} - {self.action}>'

# Helper Functions
def hash_pin(pin):
    """Hash a 4-digit PIN"""
    return bcrypt.hashpw(pin.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')

def verify_pin(pin, hashed_pin):
    """Verify a 4-digit PIN against its hash"""
    return bcrypt.checkpw(pin.encode('utf-8'), hashed_pin.encode('utf-8'))

def encode_face_from_base64(image_base64):
    """Convert base64 image to face encoding with quality validation"""
    try:
        # Remove data URL prefix if present
        if ',' in image_base64:
            image_base64 = image_base64.split(',')[1]
        
        # Decode base64 to image
        image_data = base64.b64decode(image_base64)
        image = Image.open(io.BytesIO(image_data))
        
        # Validate image size
        if image.size[0] < 100 or image.size[1] < 100:
            logger.warning("Image too small for face recognition")
            return None, "Image too small. Please ensure your face fills the camera view."
        
        # Convert PIL image to RGB numpy array
        rgb_image = np.array(image.convert('RGB'))
        
        # Find face locations first with multiple attempts
        face_locations = face_recognition.face_locations(rgb_image, model=FACE_RECOGNITION_MODEL)
        
        # If no faces found with HOG, try with CNN model (more accurate but slower)
        if len(face_locations) == 0:
            logger.info("No face found with HOG model, trying CNN model...")
            face_locations = face_recognition.face_locations(rgb_image, model='cnn')
        
        if len(face_locations) == 0:
            logger.warning("No face detected in image")
            return None, "No face detected. Please ensure your face is visible and well-lit."
        
        if len(face_locations) > 1:
            logger.info(f"Multiple faces detected ({len(face_locations)}), using largest")
            # Find the largest face
            largest_face = max(face_locations, key=lambda face: (face[2] - face[0]) * (face[1] - face[3]))
            face_locations = [largest_face]
        
        # Get face encodings for detected faces
        face_encodings = face_recognition.face_encodings(rgb_image, face_locations)
        
        if len(face_encodings) > 0:
            # Validate face quality
            face_location = face_locations[0]
            face_width = face_location[1] - face_location[3]
            face_height = face_location[2] - face_location[0]
            
            if face_width < 50 or face_height < 50:
                logger.warning("Face too small in image")
                return None, "Face too small. Please move closer to the camera."
            
            logger.info(f"Face encoding successful: {face_width}x{face_height}")
            return face_encodings[0], None
        else:
            logger.warning("Failed to encode face")
            return None, "Failed to process face. Please try again."
            
    except Exception as e:
        logger.error(f"Error encoding face: {e}")
        return None, "Error processing image. Please try again."

def compare_faces(encoding1, encoding2, tolerance=None):
    """Compare two face encodings with improved debugging"""
    if tolerance is None:
        tolerance = FACE_RECOGNITION_TOLERANCE
    
    try:
        if encoding1 is None or encoding2 is None:
            logger.warning("One or both face encodings are None")
            return False
        
        # Convert JSON string back to numpy array if needed
        if isinstance(encoding1, str):
            encoding1 = np.array(json.loads(encoding1))
        if isinstance(encoding2, str):
            encoding2 = np.array(json.loads(encoding2))
            
        distance = face_recognition.face_distance([encoding1], encoding2)[0]
        match = distance <= tolerance
        
        logger.info(f"Face comparison: distance={distance:.4f}, tolerance={tolerance}, match={match}")
        
        # Additional debugging for failed matches
        if not match:
            logger.warning(f"Face verification failed: distance {distance:.4f} exceeds tolerance {tolerance}")
            logger.info(f"Try: better lighting, look directly at camera, remove glasses/hats")
        
        return match
    except Exception as e:
        logger.error(f"Error comparing faces: {e}")
        return False

# Routes
@app.route('/test-login')
def test_login():
    return render_template_string('''
<!DOCTYPE html>
<html>
<head>
    <title>Login Test</title>
</head>
<body>
    <h2>Test Employee Section Login</h2>
    <form method="POST" action="/login">
        <input type="hidden" name="login_type" value="employee">
        <p>
            <label>Username:</label><br>
            <input type="text" name="username" value="admin" required>
        </p>
        <p>
            <label>Password:</label><br>
            <input type="password" name="password" value="admin123" required>
        </p>
        <p>
            <button type="submit">Login to Employee Section</button>
        </p>
    </form>
    
    <h3>Debug Info:</h3>
    <p>This form should redirect to /employee after successful login.</p>
    <p>If you see an error message, check the browser console (F12).</p>
</body>
</html>
    ''')

@app.route('/')
def index():
    return render_template('login.html')

@app.route('/login', methods=['POST'])
def login():
    login_type = request.form.get('login_type')
    
    if login_type == 'admin':
        username = request.form.get('username')
        password = request.form.get('password')
        
        # Admin authentication using environment variables
        if username == ADMIN_USERNAME and password == ADMIN_PASSWORD:
            session['admin'] = True
            logger.info(f"Admin login successful: {username}")
            return redirect(url_for('admin_dashboard'))
        else:
            logger.warning(f"Failed admin login attempt: {username}")
            return render_template('login.html', error='Invalid admin credentials')
    
    elif login_type == 'employee':
        # Employee section credentials (separate from admin)
        username = request.form.get('employee_username')
        password = request.form.get('employee_password')
        
        if username == EMPLOYEE_SECTION_USERNAME and password == EMPLOYEE_SECTION_PASSWORD:
            session['employee_section_access'] = True
            logger.info(f"Employee section access granted: {username}")
            return redirect(url_for('employee_dashboard'))
        else:
            logger.warning(f"Failed employee section access attempt: {username}")
            return render_template('login.html', error='Invalid credentials for employee section')
    
    return render_template('login.html', error='Invalid login type')

@app.route('/employee')
def employee_dashboard():
    # Check if admin has granted access to employee section
    if not session.get('employee_section_access'):
        return redirect(url_for('index'))
    return render_template('employee.html')

@app.route('/admin')
def admin_dashboard():
    if not session.get('admin'):
        return redirect(url_for('index'))
    
    today = datetime.now().date()
    
    # Get all employees
    employees = Employee.query.all()
    
    # Get today's attendance
    attendance_today = {}
    for employee in employees:
        log = AttendanceLog.query.filter_by(
            employee_id=employee.id,
            status='PRESENT'
        ).filter(
            db.func.date(AttendanceLog.timestamp) == today
        ).first()
        
        attendance_today[employee.id] = {
            'id': employee.id,
            'name': employee.name,
            'present': log is not None,
            'timestamp': log.timestamp if log else None
        }
    
    present_employees = [emp for emp in attendance_today.values() if emp['present']]
    absent_employees = [emp for emp in attendance_today.values() if not emp['present']]
    
    return render_template('admin.html', 
                         present_employees=present_employees,
                         absent_employees=absent_employees)

@app.route('/manage-employees')
def manage_employees():
    if not session.get('admin'):
        return redirect(url_for('index'))
    
    employees = Employee.query.all()
    return render_template('manage_employees.html', employees=employees)

@app.route('/employee-logs')
def employee_logs():
    if not session.get('admin'):
        return redirect(url_for('index'))
    
    # Get all employee logs, ordered by most recent first
    logs = EmployeeLog.query.order_by(EmployeeLog.timestamp.desc()).all()
    return render_template('employee_logs.html', logs=logs)

@app.route('/attendance-analytics')
def attendance_analytics():
    if not session.get('admin'):
        return redirect(url_for('index'))
    
    return render_template('attendance_analytics.html')

@app.route('/api/clock-in', methods=['POST'])
def clock_in():
    try:
        data = request.get_json()
        image_data = data.get('image_data')
        pin = data.get('pin')
        
        if not image_data or not pin:
            return jsonify({'status': 'failure', 'message': 'Missing image or PIN'})
        
        # Find employee by PIN using proper verification
        employees = Employee.query.all()
        employee = None
        for emp in employees:
            if verify_pin(pin, emp.hashed_pin):
                employee = emp
                break
        
        if not employee:
            return jsonify({'status': 'failure', 'message': 'Invalid PIN'})
        
        # Check if PIN-only mode is enabled (for testing)
        if PIN_ONLY_MODE:
            logger.info(f"PIN-only mode enabled - bypassing face recognition for {employee.name}")
            # Mark attendance without face verification
            today = datetime.now().date()
            
            # Check if already marked today
            existing_log = AttendanceLog.query.filter_by(
                employee_id=employee.id,
                status='PRESENT'
            ).filter(
                db.func.date(AttendanceLog.timestamp) == today
            ).first()
            
            if not existing_log:
                attendance_log = AttendanceLog(
                    employee_id=employee.id,
                    status='PRESENT',
                    timestamp=datetime.now()
                )
                db.session.add(attendance_log)
                db.session.commit()
            
            return jsonify({'status': 'success', 'message': 'Attendance marked successfully (PIN-only mode)'})
        
        # Encode face from submitted image
        submitted_encoding, error_message = encode_face_from_base64(image_data)
        if submitted_encoding is None:
            return jsonify({'status': 'failure', 'message': error_message or 'No face detected in image'})
        
        # Get stored face encoding
        stored_encoding = json.loads(employee.face_embedding)
        
        # Compare faces
        if compare_faces(stored_encoding, submitted_encoding):
            # Face matches - mark attendance
            today = datetime.now().date()
            
            # Check if already marked today
            existing_log = AttendanceLog.query.filter_by(
                employee_id=employee.id,
                status='PRESENT'
            ).filter(
                db.func.date(AttendanceLog.timestamp) == today
            ).first()
            
            if not existing_log:
                attendance_log = AttendanceLog(
                    employee_id=employee.id,
                    status='PRESENT',
                    timestamp=datetime.now()
                )
                db.session.add(attendance_log)
                db.session.commit()
            
            return jsonify({'status': 'success', 'message': 'Attendance marked successfully'})
        else:
            # Try with more lenient tolerance as fallback
            logger.info("Trying with more lenient tolerance (0.8)...")
            if compare_faces(stored_encoding, submitted_encoding, tolerance=0.8):
                # Face matches with lenient tolerance - mark attendance
                today = datetime.now().date()
                
                # Check if already marked today
                existing_log = AttendanceLog.query.filter_by(
                    employee_id=employee.id,
                    status='PRESENT'
                ).filter(
                    db.func.date(AttendanceLog.timestamp) == today
                ).first()
                
                if not existing_log:
                    attendance_log = AttendanceLog(
                        employee_id=employee.id,
                        status='PRESENT',
                        timestamp=datetime.now()
                    )
                    db.session.add(attendance_log)
                    db.session.commit()
                
                return jsonify({'status': 'success', 'message': 'Attendance marked successfully (lenient match)'})
            else:
                # Face doesn't match even with lenient tolerance
                attendance_log = AttendanceLog(
                    employee_id=employee.id,
                    status='ERROR',
                    timestamp=datetime.now()
                )
                db.session.add(attendance_log)
                db.session.commit()
                
                return jsonify({'status': 'failure', 'message': 'Face verification failed. Please try again with better lighting and look directly at the camera.'})
    
    except Exception as e:
        print(f"Error in clock-in: {e}")
        return jsonify({'status': 'failure', 'message': 'Server error'})

@app.route('/api/add-employee', methods=['POST'])
def add_employee():
    try:
        data = request.get_json()
        name = data.get('name')
        pin = data.get('pin')
        phone = data.get('phone')
        image_data = data.get('image_data')
        
        if not all([name, pin, phone, image_data]):
            return jsonify({'status': 'failure', 'message': 'Missing required fields'})
        
        if len(pin) != 4 or not pin.isdigit():
            return jsonify({'status': 'failure', 'message': 'PIN must be 4 digits'})
        
        # Check if PIN already exists by verifying against all employees
        employees = Employee.query.all()
        pin_exists = False
        for emp in employees:
            if verify_pin(pin, emp.hashed_pin):
                pin_exists = True
                break
        
        if pin_exists:
            return jsonify({'status': 'failure', 'message': 'PIN already exists'})
        
        # Encode face
        face_encoding, error_message = encode_face_from_base64(image_data)
        if face_encoding is None:
            return jsonify({'status': 'failure', 'message': error_message or 'No face detected in image'})
        
        # Create new employee
        employee = Employee(
            name=name,
            phone=phone,
            hashed_pin=hash_pin(pin),
            original_pin=pin,  # Store original PIN for admin view
            face_embedding=json.dumps(face_encoding.tolist()),
            created_at=datetime.now()  # Set creation date
        )
        
        db.session.add(employee)
        db.session.commit()
        
        # Log employee addition
        employee_log = EmployeeLog(
            employee_name=name,
            employee_pin=pin,
            action='ADDED',
            timestamp=datetime.now()
        )
        db.session.add(employee_log)
        db.session.commit()
        
        return jsonify({'status': 'success', 'message': 'Employee added successfully'})
    
    except Exception as e:
        print(f"Error adding employee: {e}")
        return jsonify({'status': 'failure', 'message': 'Server error'})

@app.route('/api/delete-employee', methods=['POST'])
def delete_employee():
    try:
        data = request.get_json()
        pin = data.get('pin')
        
        if not pin:
            return jsonify({'status': 'failure', 'message': 'PIN required'})
        
        # Find employee by PIN using proper verification
        employees = Employee.query.all()
        employee = None
        for emp in employees:
            if verify_pin(pin, emp.hashed_pin):
                employee = emp
                break
        
        if not employee:
            return jsonify({'status': 'failure', 'message': 'Employee not found'})
        
        # Log employee deletion before deleting
        employee_log = EmployeeLog(
            employee_name=employee.name,
            employee_pin=employee.original_pin,
            action='DELETED',
            timestamp=datetime.now()
        )
        db.session.add(employee_log)
        
        # Delete attendance logs
        AttendanceLog.query.filter_by(employee_id=employee.id).delete()
        
        # Delete employee
        db.session.delete(employee)
        db.session.commit()
        
        return jsonify({'status': 'success', 'message': 'Employee deleted successfully'})
    
    except Exception as e:
        print(f"Error deleting employee: {e}")
        return jsonify({'status': 'failure', 'message': 'Server error'})

@app.route('/api/toggle-attendance', methods=['POST'])
def toggle_attendance():
    try:
        data = request.get_json()
        employee_name = data.get('employee_name')
        employee_id = data.get('employee_id')
        new_status = data.get('status')  # 'PRESENT' or 'ABSENT'
        target_date_str = data.get('date')  # Get the target date
        
        if not new_status or new_status not in ['PRESENT', 'ABSENT']:
            return jsonify({'status': 'failure', 'message': 'Invalid status'})
        
        # Find employee by name or ID
        employee = None
        if employee_id:
            employee = Employee.query.get(employee_id)
        elif employee_name:
            employee = Employee.query.filter_by(name=employee_name).first()
        
        if not employee:
            logger.warning(f"Employee not found: name={employee_name}, id={employee_id}")
            return jsonify({'status': 'failure', 'message': 'Employee not found'})
        
        # Use target date if provided, otherwise use today
        if target_date_str:
            try:
                target_date = datetime.strptime(target_date_str, '%Y-%m-%d').date()
            except ValueError:
                target_date = datetime.now().date()
        else:
            target_date = datetime.now().date()
        
        if new_status == 'PRESENT':
            # Check if already marked present on target date
            existing_log = AttendanceLog.query.filter_by(
                employee_id=employee.id,
                status='PRESENT'
            ).filter(
                db.func.date(AttendanceLog.timestamp) == target_date
            ).first()
            
            if not existing_log:
                # Use current time when marking attendance
                attendance_log = AttendanceLog(
                    employee_id=employee.id,
                    status='PRESENT',
                    timestamp=datetime.now()
                )
                db.session.add(attendance_log)
        else:  # ABSENT
            # Remove any present logs for target date
            AttendanceLog.query.filter_by(
                employee_id=employee.id,
                status='PRESENT'
            ).filter(
                db.func.date(AttendanceLog.timestamp) == target_date
            ).delete()
        
        db.session.commit()
        logger.info(f"Attendance toggled: {employee.name} -> {new_status} on {target_date}")
        return jsonify({'status': 'success', 'message': f'{employee.name} marked as {new_status} on {target_date}'})
    
    except Exception as e:
        print(f"Error toggling attendance: {e}")
        return jsonify({'status': 'failure', 'message': 'Server error'})

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

@app.route('/api/attendance-by-date', methods=['GET'])
def get_attendance_by_date():
    """Get attendance data for a specific date (admin only)"""
    if not session.get('admin'):
        return jsonify({'status': 'failure', 'message': 'Unauthorized'})
    
    try:
        date_str = request.args.get('date')
        if not date_str:
            return jsonify({'status': 'failure', 'message': 'Date parameter required'})
        
        # Parse the date
        try:
            selected_date = datetime.strptime(date_str, '%Y-%m-%d').date()
        except ValueError:
            return jsonify({'status': 'failure', 'message': 'Invalid date format'})
        
        # Get all employees
        employees = Employee.query.all()
        
        # Get attendance for the selected date
        attendance_data = {}
        for employee in employees:
            log = AttendanceLog.query.filter_by(
                employee_id=employee.id,
                status='PRESENT'
            ).filter(
                db.func.date(AttendanceLog.timestamp) == selected_date
            ).first()
            
            attendance_data[employee.id] = {
                'id': employee.id,
                'name': employee.name,
                'present': log is not None,
                'timestamp': log.timestamp if log else None
            }
        
        present_employees = [emp for emp in attendance_data.values() if emp['present']]
        absent_employees = [emp for emp in attendance_data.values() if not emp['present']]
        
        logger.info(f"Retrieved attendance for {selected_date}: {len(present_employees)} present, {len(absent_employees)} absent")
        
        return jsonify({
            'status': 'success',
            'data': {
                'date': date_str,
                'present_employees': present_employees,
                'absent_employees': absent_employees,
                'total_present': len(present_employees),
                'total_absent': len(absent_employees),
                'total_employees': len(employees)
            }
        })
        
    except Exception as e:
        logger.error(f"Error getting attendance by date: {e}")
        return jsonify({'status': 'failure', 'message': 'Error retrieving attendance data'})

@app.route('/api/system-status')
def system_status():
    """Get system status information (admin only)"""
    if not session.get('admin'):
        return jsonify({'status': 'failure', 'message': 'Unauthorized'})
    
    try:
        # Get database statistics
        total_employees = Employee.query.count()
        total_attendance_logs = AttendanceLog.query.count()
        
        # Get today's attendance
        today = datetime.now().date()
        today_attendance = AttendanceLog.query.filter(
            db.func.date(AttendanceLog.timestamp) == today
        ).count()
        
        # Get recent activity (last 24 hours)
        yesterday = datetime.now() - timedelta(days=1)
        recent_activity = AttendanceLog.query.filter(
            AttendanceLog.timestamp >= yesterday
        ).count()
        
        # Check backup status
        backup_dir = 'backups'
        backup_count = 0
        if os.path.exists(backup_dir):
            backup_count = len([f for f in os.listdir(backup_dir) if f.startswith('attendance_backup_')])
        
        return jsonify({
            'status': 'success',
            'data': {
                'total_employees': total_employees,
                'total_attendance_logs': total_attendance_logs,
                'today_attendance': today_attendance,
                'recent_activity_24h': recent_activity,
                'backup_count': backup_count,
                'face_recognition_tolerance': FACE_RECOGNITION_TOLERANCE,
                'backup_enabled': BACKUP_ENABLED,
                'server_time': datetime.now().isoformat()
            }
        })
    except Exception as e:
        logger.error(f"System status error: {e}")
        return jsonify({'status': 'failure', 'message': 'Error retrieving system status'})

@app.route('/api/backup', methods=['POST'])
def manual_backup():
    """Create a manual backup (admin only)"""
    if not session.get('admin'):
        return jsonify({'status': 'failure', 'message': 'Unauthorized'})
    
    try:
        if create_backup():
            return jsonify({'status': 'success', 'message': 'Backup created successfully'})
        else:
            return jsonify({'status': 'failure', 'message': 'Failed to create backup'})
    except Exception as e:
        logger.error(f"Manual backup error: {e}")
        return jsonify({'status': 'failure', 'message': 'Backup error'})

@app.route('/api/employee-attendance', methods=['POST'])
def get_employee_attendance():
    """Get attendance data for a specific employee and date range (admin only)"""
    if not session.get('admin'):
        return jsonify({'status': 'failure', 'message': 'Unauthorized'})
    
    try:
        data = request.get_json()
        pin = data.get('pin')
        start_date_str = data.get('start_date')
        end_date_str = data.get('end_date')
        
        if not pin or not start_date_str or not end_date_str:
            return jsonify({'status': 'failure', 'message': 'Missing required fields'})
        
        # Find employee by PIN
        employees = Employee.query.all()
        employee = None
        for emp in employees:
            if verify_pin(pin, emp.hashed_pin):
                employee = emp
                break
        
        if not employee:
            return jsonify({'status': 'failure', 'message': 'Employee not found with this PIN'})
        
        # Parse dates
        try:
            start_date = datetime.strptime(start_date_str, '%Y-%m-%d').date()
            end_date = datetime.strptime(end_date_str, '%Y-%m-%d').date()
        except ValueError:
            return jsonify({'status': 'failure', 'message': 'Invalid date format'})
        
        # Get attendance logs for the date range
        attendance_logs = AttendanceLog.query.filter_by(
            employee_id=employee.id,
            status='PRESENT'
        ).filter(
            db.func.date(AttendanceLog.timestamp) >= start_date,
            db.func.date(AttendanceLog.timestamp) <= end_date
        ).order_by(AttendanceLog.timestamp.desc()).all()
        
        # Calculate statistics
        total_days = (end_date - start_date).days + 1
        present_days = len(attendance_logs)
        absent_days = total_days - present_days
        attendance_percentage = (present_days / total_days * 100) if total_days > 0 else 0
        
        # Format attendance data
        attendance_data = []
        for log in attendance_logs:
            attendance_data.append({
                'date': log.timestamp.date().strftime('%Y-%m-%d'),
                'time': log.timestamp.strftime('%H:%M:%S'),
                'timestamp': log.timestamp.isoformat()
            })
        
        return jsonify({
            'status': 'success',
            'data': {
                'employee_name': employee.name,
                'employee_pin': pin,
                'start_date': start_date_str,
                'end_date': end_date_str,
                'total_days': total_days,
                'present_days': present_days,
                'absent_days': absent_days,
                'attendance_percentage': round(attendance_percentage, 2),
                'attendance_records': attendance_data
            }
        })
        
    except Exception as e:
        logger.error(f"Error getting employee attendance: {e}")
        return jsonify({'status': 'failure', 'message': 'Error retrieving attendance data'})

@app.route('/api/delete-employee-log', methods=['POST'])
def delete_employee_log():
    """Delete a specific employee log (admin only)"""
    if not session.get('admin'):
        return jsonify({'status': 'failure', 'message': 'Unauthorized'})
    
    try:
        data = request.get_json()
        log_id = data.get('log_id')
        
        if not log_id:
            return jsonify({'status': 'failure', 'message': 'Log ID required'})
        
        # Find the log
        log = EmployeeLog.query.get(log_id)
        if not log:
            return jsonify({'status': 'failure', 'message': 'Log not found'})
        
        # Store log info for response
        log_info = {
            'employee_name': log.employee_name,
            'employee_pin': log.employee_pin,
            'action': log.action,
            'timestamp': log.timestamp.strftime('%Y-%m-%d %H:%M:%S')
        }
        
        # Delete the log
        db.session.delete(log)
        db.session.commit()
        
        logger.info(f"Employee log deleted: {log_info['employee_name']} - {log_info['action']} at {log_info['timestamp']}")
        
        return jsonify({
            'status': 'success', 
            'message': f'Log deleted successfully: {log_info["employee_name"]} - {log_info["action"]} at {log_info["timestamp"]}'
        })
        
    except Exception as e:
        logger.error(f"Error deleting employee log: {e}")
        return jsonify({'status': 'failure', 'message': 'Error deleting log'})

@app.route('/admin-settings', methods=['GET', 'POST'])
def admin_settings():
    if not session.get('admin'):
        return redirect(url_for('index'))
    message = None
    error = None
    if request.method == 'POST':
        form_type = request.form.get('form_type')

        def update_config(path, updates, keys_order):
            existing = {}
            lines = []
            if os.path.exists(path):
                with open(path, 'r') as f:
                    lines = f.read().splitlines()
                for line in lines:
                    if '=' in line and not line.strip().startswith('#'):
                        k, v = line.split('=', 1)
                        existing[k.strip()] = v
            existing.update(updates)
            out_lines = []
            seen = set()
            for line in lines:
                if '=' in line and not line.strip().startswith('#'):
                    k, _ = line.split('=', 1)
                    k = k.strip()
                    if k in existing and k in keys_order:
                        out_lines.append(f"{k}={existing[k]}")
                        seen.add(k)
                    else:
                        out_lines.append(line)
                else:
                    out_lines.append(line)
            for k in keys_order:
                if k not in seen:
                    out_lines.append(f"{k}={existing.get(k, '')}")
            with open(path, 'w') as f:
                f.write('\n'.join(out_lines) + ('\n' if out_lines else ''))

        try:
            global ADMIN_USERNAME, ADMIN_PASSWORD, EMPLOYEE_SECTION_USERNAME, EMPLOYEE_SECTION_PASSWORD
            if form_type == 'admin':
                current_pw = request.form.get('admin_current_password', '').strip()
                new_username = request.form.get('admin_username', '').strip()
                new_password = request.form.get('admin_new_password', '').strip()
                confirm_password = request.form.get('admin_confirm_password', '').strip()
                if not new_username:
                    error = 'Admin username is required'
                elif not current_pw or current_pw != ADMIN_PASSWORD:
                    error = 'Current admin password is incorrect'
                elif not new_password:
                    error = 'New admin password is required'
                elif new_password != confirm_password:
                    error = 'Admin passwords do not match'
                else:
                    update_config('config.env', {
                        'ADMIN_USERNAME': new_username,
                        'ADMIN_PASSWORD': new_password
                    }, ['ADMIN_USERNAME', 'ADMIN_PASSWORD'])
                    ADMIN_USERNAME = new_username
                    ADMIN_PASSWORD = new_password
                    message = 'Admin credentials updated successfully'
            elif form_type == 'employee':
                current_pw = request.form.get('employee_current_password', '').strip()
                new_username = request.form.get('employee_username', '').strip()
                new_password = request.form.get('employee_new_password', '').strip()
                confirm_password = request.form.get('employee_confirm_password', '').strip()
                if not new_username:
                    error = 'Employee section username is required'
                elif not current_pw or current_pw != EMPLOYEE_SECTION_PASSWORD:
                    error = 'Current employee section password is incorrect'
                elif not new_password:
                    error = 'New employee section password is required'
                elif new_password != confirm_password:
                    error = 'Employee section passwords do not match'
                else:
                    update_config('config.env', {
                        'EMPLOYEE_SECTION_USERNAME': new_username,
                        'EMPLOYEE_SECTION_PASSWORD': new_password
                    }, ['EMPLOYEE_SECTION_USERNAME', 'EMPLOYEE_SECTION_PASSWORD'])
                    EMPLOYEE_SECTION_USERNAME = new_username
                    EMPLOYEE_SECTION_PASSWORD = new_password
                    message = 'Employee section credentials updated successfully'
            else:
                error = 'Invalid form submission'
        except Exception as e:
            logger.error(f"Error updating credentials: {e}")
            error = 'Failed to update credentials'

    return render_template(
        'admin_settings.html', 
        message=message, 
        error=error, 
        current_username=ADMIN_USERNAME,
        current_employee_username=EMPLOYEE_SECTION_USERNAME
    )

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        
        # Create default admin user (in production, use proper user management)
        admin_employee = Employee.query.filter_by(name='admin').first()
        if not admin_employee:
            # Create a dummy admin employee for the system
            admin_employee = Employee(
                name='admin',
                phone='0000000000',
                hashed_pin=hash_pin('0000'),
                original_pin='0000',  # Store original PIN for admin view
                face_embedding=json.dumps([0] * 128),  # Dummy encoding
                created_at=datetime.now()  # Set creation date
            )
            db.session.add(admin_employee)
            db.session.commit()
    
    # Start backup scheduler in background thread
    if BACKUP_ENABLED:
        backup_thread = threading.Thread(target=backup_scheduler, daemon=True)
        backup_thread.start()
        logger.info("Backup scheduler started")
    
    logger.info(f"Starting Smart Attendance System on {HOST}:{PORT}")
    app.run(debug=True, host=HOST, port=PORT)
