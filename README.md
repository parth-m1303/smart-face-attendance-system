# Smart Attendance System

Web-based attendance management with face recognition and PIN verification. Flask backend, SQLite/PostgreSQL, Bootstrap UI.

---

## Project Structure

```
MFS_3/
├── app.py                    # Main Flask application
├── backup.py                 # Database backup CLI
├── create_demo_data.py       # Create demo employees
├── delete_demo_data.py       # Remove demo data
├── migrate_database.py       # DB migration utility
├── recapture_face.py         # Re-capture employee face
├── debug_face_recognition.py # Face recognition debug tool
├── start.sh                  # Startup script
├── requirements.txt
├── config.env.example        # Config template (copy to config.env)
├── .gitignore
├── README.md
│
├── docs/
│   ├── IMPROVEMENTS_SUMMARY.md
│   ├── PRODUCTION_DEPLOYMENT.md
│   └── STRUCTURAL_AUDIT.md
│
├── templates/                # Jinja2 HTML templates
│   ├── admin.html
│   ├── admin_settings.html
│   ├── attendance_analytics.html
│   ├── employee.html
│   ├── employee_logs.html
│   ├── login.html
│   └── manage_employees.html
│
├── static/
│   └── css/
│       └── style.css
│
├── instance/                 # Flask instance (DB created here)
└── backups/                  # Database backups
```

---

## Quick Start

### 1. Clone & Install

```bash
git clone <repo-url>
cd MFS_3
pip install -r requirements.txt
```

### 2. Environment Setup

Copy the config template and customize:

```bash
cp config.env.example config.env
```

Edit `config.env` and adjust (minimal):

- `SECRET_KEY` — Random string for session signing
- `ADMIN_USERNAME` / `ADMIN_PASSWORD` — Admin login
- `PIN_ONLY_MODE` — Set to `True` to bypass face recognition for testing

See `config.env.example` for all options (DB, face recognition, backups, etc.).

### 3. Run

```bash
./start.sh
# or
python app.py
```

Open `http://localhost:5001`.

### 4. Demo Data (Optional)

```bash
python create_demo_data.py
```

Creates 3 demo employees with PINs: `1234`, `5678`, `9999`.

---

## Default Credentials

| Role    | Username | Password |
|---------|----------|----------|
| Admin   | `admin`  | `admin123` |

Employee access uses the same credentials (configurable via Admin Settings). Change these in production.

---

## Usage

- **Employee**: Log in → Employee Section → Enter PIN → Mark Attendance → Face capture
- **Admin**: Log in → Admin → Dashboard, Manage Employees, Employee Logs, Analytics, Settings

See `docs/PRODUCTION_DEPLOYMENT.md` for production deployment.

---

## Tech Stack

- **Backend**: Flask, SQLAlchemy
- **Database**: SQLite (default), PostgreSQL
- **Auth**: bcrypt (PIN), Flask sessions
- **Face**: `face_recognition`, OpenCV
- **Frontend**: Bootstrap 5, Vanilla JS

---

## License

MIT.
