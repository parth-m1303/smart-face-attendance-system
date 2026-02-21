#!/usr/bin/env python3
"""
Demo Data Script for Smart Attendance System
This script adds sample employees for testing purposes.
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app import app, db, Employee, hash_pin
import json
import numpy as np

def create_demo_employees():
    """Create demo employees with dummy face encodings"""
    
    with app.app_context():
        # Check if demo employees already exist
        existing_demo = Employee.query.filter(Employee.name.like('Demo Employee%')).first()
        if existing_demo:
            print("Demo employees already exist. Skipping creation.")
            return
        
        # Create demo employees
        demo_employees = [
            {
                'name': 'Demo Employee 1',
                'employee_id': 'emp1',
                'password': '1234',
                'phone': '555-0001'
            },
            {
                'name': 'Demo Employee 2', 
                'employee_id': 'emp2',
                'password': '5678',
                'phone': '555-0002'
            },
            {
                'name': 'Demo Employee 3',
                'employee_id': 'emp3',
                'password': '9999',
                'phone': '555-0003'
            }
        ]
        
        print("Creating demo employees...")
        
        for emp_data in demo_employees:
            # Create dummy face encoding (128 random values between -1 and 1)
            dummy_encoding = np.random.uniform(-1, 1, 128).tolist()
            
            employee = Employee(
                name=emp_data['name'],
                phone=emp_data['phone'],
                hashed_pin=hash_pin(emp_data['password']),
                face_embedding=json.dumps(dummy_encoding)
            )
            
            db.session.add(employee)
            print(f"✅ Added {emp_data['name']} with ID {emp_data['employee_id']} and password {emp_data['password']}")
        
        db.session.commit()
        print("\n🎉 Demo employees created successfully!")
        print("\nDemo Employee Credentials:")
        print("=========================")
        for emp_data in demo_employees:
            print(f"Name: {emp_data['name']}")
            print(f"ID: {emp_data['employee_id']}")
            print(f"Password: {emp_data['password']}")
            print(f"Phone: {emp_data['phone']}")
            print("---")
        
        print("\nNote: These employees have dummy face encodings.")
        print("For real face recognition, add employees through the admin panel.")

if __name__ == '__main__':
    create_demo_employees()
