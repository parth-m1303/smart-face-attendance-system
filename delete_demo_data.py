#!/usr/bin/env python3
"""
Delete Demo Data Script for Smart Attendance System
This script removes all demo employees and their attendance records.
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app import app, db, Employee, AttendanceLog
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def delete_demo_data():
    """Delete all demo employees and their attendance records"""
    
    with app.app_context():
        try:
            # Find all demo employees
            demo_employees = Employee.query.filter(Employee.name.like('Demo Employee%')).all()
            
            if not demo_employees:
                print("No demo employees found.")
                return
            
            print(f"Found {len(demo_employees)} demo employees to delete:")
            
            total_attendance_deleted = 0
            
            for employee in demo_employees:
                print(f"- {employee.name} (ID: {employee.id})")
                
                # Delete attendance logs for this employee
                attendance_count = AttendanceLog.query.filter_by(employee_id=employee.id).count()
                if attendance_count > 0:
                    AttendanceLog.query.filter_by(employee_id=employee.id).delete()
                    total_attendance_deleted += attendance_count
                    print(f"  Deleted {attendance_count} attendance records")
                
                # Delete the employee
                db.session.delete(employee)
            
            # Commit all changes
            db.session.commit()
            
            print(f"\n✅ Successfully deleted:")
            print(f"   - {len(demo_employees)} demo employees")
            print(f"   - {total_attendance_deleted} attendance records")
            
            # Show remaining employees
            remaining_employees = Employee.query.all()
            print(f"\n📊 Remaining employees: {len(remaining_employees)}")
            if remaining_employees:
                print("Remaining employees:")
                for emp in remaining_employees:
                    print(f"  - {emp.name} (ID: {emp.id})")
            
        except Exception as e:
            logger.error(f"Error deleting demo data: {e}")
            db.session.rollback()
            print(f"❌ Error: {e}")

if __name__ == '__main__':
    print("🗑️  Deleting Demo Data from Smart Attendance System")
    print("=" * 50)
    
    # Confirm deletion
    confirm = input("Are you sure you want to delete all demo data? (yes/no): ").lower().strip()
    
    if confirm in ['yes', 'y']:
        delete_demo_data()
    else:
        print("❌ Demo data deletion cancelled.")
