# Production Deployment Guide - Smart Attendance System

## 🚀 Production Setup

### Prerequisites
- Python 3.7+ with pip
- PostgreSQL (recommended) or SQLite
- Web server (Nginx/Apache) for reverse proxy
- SSL certificate for HTTPS
- Domain name (optional)

### 1. Environment Configuration

Create a production environment file:

```bash
# Copy the example config
cp config.env .env.production

# Edit with production values
nano .env.production
```

**Production Environment Variables:**
```env
# Server Configuration
FLASK_ENV=production
FLASK_DEBUG=False
PORT=5001
HOST=0.0.0.0

# Database Configuration (PostgreSQL recommended)
DATABASE_URL=postgresql://username:password@localhost/attendance_db

# Security Configuration
SECRET_KEY=your-super-secure-random-key-here-change-this

# Face Recognition Configuration
FACE_RECOGNITION_TOLERANCE=0.5
FACE_RECOGNITION_MODEL=hog

# Admin Configuration
ADMIN_USERNAME=admin
ADMIN_PASSWORD=your-secure-admin-password

# Logging Configuration
LOG_LEVEL=WARNING
LOG_FILE=/var/log/attendance/attendance.log

# Backup Configuration
BACKUP_ENABLED=True
BACKUP_INTERVAL_HOURS=6
BACKUP_RETENTION_DAYS=30
```

### 2. Database Setup (PostgreSQL)

```bash
# Install PostgreSQL
sudo apt-get install postgresql postgresql-contrib

# Create database and user
sudo -u postgres psql
CREATE DATABASE attendance_db;
CREATE USER attendance_user WITH PASSWORD 'secure_password';
GRANT ALL PRIVILEGES ON DATABASE attendance_db TO attendance_user;
\q

# Install Python PostgreSQL adapter
pip install psycopg2-binary
```

### 3. Application Deployment

```bash
# Clone/upload your application
cd /opt/attendance-system

# Install dependencies
pip install -r requirements.txt

# Set up logging directory
sudo mkdir -p /var/log/attendance
sudo chown $USER:$USER /var/log/attendance

# Create backup directory
mkdir -p backups

# Set up environment
export FLASK_ENV=production
export DATABASE_URL=postgresql://attendance_user:secure_password@localhost/attendance_db
```

### 4. Process Management (Systemd)

Create a systemd service file:

```bash
sudo nano /etc/systemd/system/attendance-system.service
```

**Service Configuration:**
```ini
[Unit]
Description=Smart Attendance System
After=network.target postgresql.service

[Service]
Type=simple
User=www-data
Group=www-data
WorkingDirectory=/opt/attendance-system
Environment=PATH=/opt/attendance-system/venv/bin
Environment=FLASK_ENV=production
Environment=DATABASE_URL=postgresql://attendance_user:secure_password@localhost/attendance_db
ExecStart=/opt/attendance-system/venv/bin/python app.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

**Enable and start the service:**
```bash
sudo systemctl daemon-reload
sudo systemctl enable attendance-system
sudo systemctl start attendance-system
sudo systemctl status attendance-system
```

### 5. Web Server Configuration (Nginx)

```bash
# Install Nginx
sudo apt-get install nginx

# Create site configuration
sudo nano /etc/nginx/sites-available/attendance-system
```

**Nginx Configuration:**
```nginx
server {
    listen 80;
    server_name your-domain.com;

    # Redirect HTTP to HTTPS
    return 301 https://$server_name$request_uri;
}

server {
    listen 443 ssl http2;
    server_name your-domain.com;

    # SSL Configuration
    ssl_certificate /path/to/your/certificate.crt;
    ssl_certificate_key /path/to/your/private.key;
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers ECDHE-RSA-AES256-GCM-SHA512:DHE-RSA-AES256-GCM-SHA512;

    # Security headers
    add_header X-Frame-Options DENY;
    add_header X-Content-Type-Options nosniff;
    add_header X-XSS-Protection "1; mode=block";

    location / {
        proxy_pass http://127.0.0.1:5001;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        
        # WebSocket support (if needed)
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
    }

    # Static files
    location /static {
        alias /opt/attendance-system/static;
        expires 1y;
        add_header Cache-Control "public, immutable";
    }
}
```

**Enable the site:**
```bash
sudo ln -s /etc/nginx/sites-available/attendance-system /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl reload nginx
```

### 6. SSL Certificate (Let's Encrypt)

```bash
# Install Certbot
sudo apt-get install certbot python3-certbot-nginx

# Get SSL certificate
sudo certbot --nginx -d your-domain.com

# Auto-renewal
sudo crontab -e
# Add: 0 12 * * * /usr/bin/certbot renew --quiet
```

### 7. Backup Strategy

**Automated Database Backups:**
```bash
# Create backup script
sudo nano /opt/attendance-system/backup-production.sh
```

```bash
#!/bin/bash
BACKUP_DIR="/opt/attendance-system/backups"
DATE=$(date +%Y%m%d_%H%M%S)
BACKUP_FILE="attendance_backup_${DATE}.sql"

# Create PostgreSQL backup
pg_dump -h localhost -U attendance_user attendance_db > "${BACKUP_DIR}/${BACKUP_FILE}"

# Compress backup
gzip "${BACKUP_DIR}/${BACKUP_FILE}"

# Remove backups older than 30 days
find ${BACKUP_DIR} -name "attendance_backup_*.sql.gz" -mtime +30 -delete

echo "Backup completed: ${BACKUP_FILE}.gz"
```

**Schedule backups:**
```bash
chmod +x /opt/attendance-system/backup-production.sh
crontab -e
# Add: 0 2 * * * /opt/attendance-system/backup-production.sh
```

### 8. Monitoring and Logging

**Log Rotation:**
```bash
sudo nano /etc/logrotate.d/attendance-system
```

```
/var/log/attendance/*.log {
    daily
    missingok
    rotate 30
    compress
    delaycompress
    notifempty
    create 644 www-data www-data
    postrotate
        systemctl reload attendance-system
    endscript
}
```

**Monitoring Script:**
```bash
nano /opt/attendance-system/monitor.sh
```

```bash
#!/bin/bash
# Check if service is running
if ! systemctl is-active --quiet attendance-system; then
    echo "Attendance system is down! Restarting..."
    systemctl restart attendance-system
    # Send notification (email, Slack, etc.)
fi

# Check disk space
DISK_USAGE=$(df /opt/attendance-system | tail -1 | awk '{print $5}' | sed 's/%//')
if [ $DISK_USAGE -gt 80 ]; then
    echo "Disk usage is high: ${DISK_USAGE}%"
    # Send alert
fi
```

### 9. Security Hardening

**Firewall Configuration:**
```bash
sudo ufw enable
sudo ufw allow ssh
sudo ufw allow 'Nginx Full'
sudo ufw deny 5001  # Block direct access to Flask app
```

**File Permissions:**
```bash
sudo chown -R www-data:www-data /opt/attendance-system
sudo chmod -R 755 /opt/attendance-system
sudo chmod 600 /opt/attendance-system/.env.production
```

### 10. Performance Optimization

**Database Optimization:**
```sql
-- Add indexes for better performance
CREATE INDEX idx_attendance_log_employee_id ON attendance_log(employee_id);
CREATE INDEX idx_attendance_log_timestamp ON attendance_log(timestamp);
CREATE INDEX idx_attendance_log_status ON attendance_log(status);
```

**Application Optimization:**
- Use Gunicorn instead of Flask dev server
- Enable database connection pooling
- Implement Redis for session storage
- Add CDN for static assets

### 11. Maintenance Tasks

**Regular Maintenance:**
```bash
# Update system packages
sudo apt update && sudo apt upgrade

# Clean old logs
sudo journalctl --vacuum-time=30d

# Monitor system resources
htop
df -h
free -h
```

**Database Maintenance:**
```sql
-- Analyze database performance
ANALYZE;

-- Vacuum database
VACUUM ANALYZE;
```

### 12. Troubleshooting

**Common Issues:**

1. **Service won't start:**
   ```bash
   sudo journalctl -u attendance-system -f
   ```

2. **Database connection issues:**
   ```bash
   sudo -u postgres psql -c "SELECT * FROM pg_stat_activity;"
   ```

3. **Face recognition not working:**
   - Check camera permissions
   - Verify face_recognition library installation
   - Test with sample images

4. **Backup failures:**
   ```bash
   tail -f /var/log/attendance/backup.log
   ```

### 13. Updates and Upgrades

**Application Updates:**
```bash
# Backup current version
cp -r /opt/attendance-system /opt/attendance-system-backup-$(date +%Y%m%d)

# Update application
cd /opt/attendance-system
git pull origin main  # or upload new files

# Update dependencies
pip install -r requirements.txt

# Restart service
sudo systemctl restart attendance-system
```

---

## 📋 Production Checklist

- [ ] Environment variables configured
- [ ] PostgreSQL database set up
- [ ] SSL certificate installed
- [ ] Nginx configured and tested
- [ ] Systemd service created and enabled
- [ ] Backup strategy implemented
- [ ] Log rotation configured
- [ ] Firewall rules applied
- [ ] File permissions set correctly
- [ ] Monitoring in place
- [ ] Documentation updated

## 🔒 Security Considerations

1. **Change default admin credentials**
2. **Use strong, unique passwords**
3. **Enable HTTPS only**
4. **Regular security updates**
5. **Database access restrictions**
6. **File permission hardening**
7. **Network security (firewall)**
8. **Regular backup testing**

## 📞 Support

For production issues:
1. Check logs: `/var/log/attendance/attendance.log`
2. Monitor system resources
3. Verify service status: `systemctl status attendance-system`
4. Test database connectivity
5. Check Nginx configuration: `nginx -t`
