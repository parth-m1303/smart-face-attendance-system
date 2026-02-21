#!/usr/bin/env python3
"""
Database Migration Script
This script adds the original_pin field to existing employees.
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app import app, db, Employee
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def migrate_database():
    """Add original_pin field to existing employees"""
    
    with app.app_context():
        try:
            # Check if original_pin column exists
            from sqlalchemy import inspect
            inspector = inspect(db.engine)
            columns = [col['name'] for col in inspector.get_columns('employee')]
            
            if 'original_pin' not in columns:
                print("Adding original_pin column to employee table...")
                # Add the column using text() for raw SQL
                from sqlalchemy import text
                with db.engine.connect() as conn:
                    conn.execute(text('ALTER TABLE employee ADD COLUMN original_pin VARCHAR(4)'))
                    conn.commit()
                print("✅ Column added successfully")
            else:
                print("✅ original_pin column already exists")
            
            # Update existing employees with placeholder PINs
            employees = Employee.query.all()
            updated_count = 0
            
            for employee in employees:
                if not employee.original_pin:
                    # Set a placeholder PIN for existing employees
                    employee.original_pin = "0000"  # Default PIN
                    updated_count += 1
                    print(f"Updated {employee.name} with default PIN: 0000")
            
            if updated_count > 0:
                db.session.commit()
                print(f"✅ Updated {updated_count} employees with default PINs")
            else:
                print("✅ All employees already have PINs")
            
            # Show current employees
            print("\n📊 Current Employees:")
            for employee in employees:
                print(f"  - {employee.name}: PIN {employee.original_pin}")
            
        except Exception as e:
            logger.error(f"Migration error: {e}")
            print(f"❌ Error: {e}")

if __name__ == '__main__':
    print("🔄 Database Migration: Adding PIN Visibility")
    print("=" * 50)
    migrate_database()
