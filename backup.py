#!/usr/bin/env python3
"""
Database Backup Script for Smart Attendance System
This script creates automated backups of the SQLite database.
"""

import os
import shutil
import sqlite3
from datetime import datetime, timedelta
import logging
from dotenv import load_dotenv

# Load environment variables
load_dotenv('config.env')

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('backup.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class DatabaseBackup:
    def __init__(self):
        self.backup_enabled = os.getenv('BACKUP_ENABLED', 'True').lower() == 'true'
        self.backup_interval_hours = int(os.getenv('BACKUP_INTERVAL_HOURS', '24'))
        self.backup_retention_days = int(os.getenv('BACKUP_RETENTION_DAYS', '30'))
        self.db_path = 'instance/attendance.db'
        self.backup_dir = 'backups'
        
        # Create backup directory if it doesn't exist
        if not os.path.exists(self.backup_dir):
            os.makedirs(self.backup_dir)
            logger.info(f"Created backup directory: {self.backup_dir}")
    
    def create_backup(self):
        """Create a backup of the database"""
        if not self.backup_enabled:
            logger.info("Backup is disabled")
            return None
        
        if not os.path.exists(self.db_path):
            logger.error(f"Database file not found: {self.db_path}")
            return None
        
        try:
            # Generate backup filename with timestamp
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_filename = f"attendance_backup_{timestamp}.db"
            backup_path = os.path.join(self.backup_dir, backup_filename)
            
            # Create backup
            shutil.copy2(self.db_path, backup_path)
            
            # Verify backup integrity
            if self.verify_backup(backup_path):
                logger.info(f"Backup created successfully: {backup_filename}")
                self.cleanup_old_backups()
                return backup_path
            else:
                logger.error(f"Backup verification failed: {backup_filename}")
                os.remove(backup_path)
                return None
                
        except Exception as e:
            logger.error(f"Error creating backup: {e}")
            return None
    
    def verify_backup(self, backup_path):
        """Verify the integrity of a backup file"""
        try:
            conn = sqlite3.connect(backup_path)
            cursor = conn.cursor()
            
            # Check if required tables exist
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
            tables = [row[0] for row in cursor.fetchall()]
            
            required_tables = ['employee', 'attendance_log']
            if all(table in tables for table in required_tables):
                logger.info("Backup verification successful")
                conn.close()
                return True
            else:
                logger.error("Backup verification failed: Missing required tables")
                conn.close()
                return False
                
        except Exception as e:
            logger.error(f"Error verifying backup: {e}")
            return False
    
    def cleanup_old_backups(self):
        """Remove backups older than retention period"""
        try:
            cutoff_date = datetime.now() - timedelta(days=self.backup_retention_days)
            
            for filename in os.listdir(self.backup_dir):
                if filename.startswith('attendance_backup_') and filename.endswith('.db'):
                    file_path = os.path.join(self.backup_dir, filename)
                    file_time = datetime.fromtimestamp(os.path.getmtime(file_path))
                    
                    if file_time < cutoff_date:
                        os.remove(file_path)
                        logger.info(f"Removed old backup: {filename}")
                        
        except Exception as e:
            logger.error(f"Error cleaning up old backups: {e}")
    
    def restore_backup(self, backup_filename):
        """Restore database from a backup file"""
        try:
            backup_path = os.path.join(self.backup_dir, backup_filename)
            
            if not os.path.exists(backup_path):
                logger.error(f"Backup file not found: {backup_filename}")
                return False
            
            # Verify backup before restoring
            if not self.verify_backup(backup_path):
                logger.error("Cannot restore: Backup verification failed")
                return False
            
            # Create backup of current database
            current_backup = f"current_db_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db"
            shutil.copy2(self.db_path, os.path.join(self.backup_dir, current_backup))
            
            # Restore from backup
            shutil.copy2(backup_path, self.db_path)
            
            logger.info(f"Database restored from backup: {backup_filename}")
            return True
            
        except Exception as e:
            logger.error(f"Error restoring backup: {e}")
            return False
    
    def list_backups(self):
        """List all available backups"""
        backups = []
        try:
            for filename in os.listdir(self.backup_dir):
                if filename.startswith('attendance_backup_') and filename.endswith('.db'):
                    file_path = os.path.join(self.backup_dir, filename)
                    file_time = datetime.fromtimestamp(os.path.getmtime(file_path))
                    file_size = os.path.getsize(file_path)
                    
                    backups.append({
                        'filename': filename,
                        'created': file_time.strftime('%Y-%m-%d %H:%M:%S'),
                        'size': f"{file_size / 1024:.1f} KB"
                    })
            
            # Sort by creation time (newest first)
            backups.sort(key=lambda x: x['created'], reverse=True)
            return backups
            
        except Exception as e:
            logger.error(f"Error listing backups: {e}")
            return []

def main():
    """Main function for command-line usage"""
    backup_manager = DatabaseBackup()
    
    if len(os.sys.argv) > 1:
        command = os.sys.argv[1]
        
        if command == 'create':
            backup_manager.create_backup()
        elif command == 'list':
            backups = backup_manager.list_backups()
            print("\nAvailable Backups:")
            print("=" * 50)
            for backup in backups:
                print(f"File: {backup['filename']}")
                print(f"Created: {backup['created']}")
                print(f"Size: {backup['size']}")
                print("-" * 30)
        elif command == 'restore' and len(os.sys.argv) > 2:
            backup_filename = os.sys.argv[2]
            backup_manager.restore_backup(backup_filename)
        else:
            print("Usage:")
            print("  python backup.py create     - Create a new backup")
            print("  python backup.py list       - List available backups")
            print("  python backup.py restore <filename> - Restore from backup")
    else:
        # Default: create backup
        backup_manager.create_backup()

if __name__ == '__main__':
    main()
