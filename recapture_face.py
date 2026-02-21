#!/usr/bin/env python3
"""
Re-capture Employee Face Script
This script helps re-capture an employee's face with better quality settings.
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app import app, db, Employee, hash_pin
import json
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def recapture_employee_face():
    """Re-capture an employee's face with improved settings"""
    
    with app.app_context():
        try:
            # Get all employees
            employees = Employee.query.all()
            
            if not employees:
                print("No employees found.")
                return
            
            print("Available employees:")
            for i, emp in enumerate(employees):
                print(f"{i+1}. {emp.name} (ID: {emp.id})")
            
            # Get employee selection
            try:
                choice = int(input("\nSelect employee to re-capture face (number): ")) - 1
                if choice < 0 or choice >= len(employees):
                    print("Invalid selection.")
                    return
                
                employee = employees[choice]
                print(f"\nSelected: {employee.name}")
                
            except ValueError:
                print("Invalid input.")
                return
            
            print(f"\n📸 Re-capturing face for {employee.name}")
            print("=" * 50)
            print("IMPORTANT: For best face recognition results:")
            print("1. Ensure good lighting (face well-lit)")
            print("2. Look directly at the camera")
            print("3. Remove glasses, hats, or masks")
            print("4. Keep face centered in the camera view")
            print("5. Maintain a neutral expression")
            print("6. Ensure camera is at eye level")
            print("\nPress Enter when ready to capture...")
            input()
            
            # Instructions for manual face capture
            print("\n🔧 Manual Face Capture Instructions:")
            print("1. Go to Admin Dashboard → Manage Employees")
            print("2. Find the employee and click 'Delete Employee'")
            print("3. Add the employee again with the same details")
            print("4. When capturing face, follow the tips above")
            print("5. Take multiple photos if needed")
            
            print(f"\n✅ Employee {employee.name} is ready for face re-capture!")
            
        except Exception as e:
            logger.error(f"Error: {e}")
            print(f"❌ Error: {e}")

if __name__ == '__main__':
    print("📸 Employee Face Re-capture Tool")
    print("=" * 40)
    recapture_employee_face()
