#!/usr/bin/env python3
"""
Face Recognition Debug Tool
This script helps debug face recognition issues by testing with sample images.
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app import app, db, Employee
import face_recognition
import cv2
import numpy as np
from PIL import Image
import base64
import io
import json
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def test_face_recognition():
    """Test face recognition with current employees"""
    
    with app.app_context():
        try:
            employees = Employee.query.all()
            
            if not employees:
                print("No employees found.")
                return
            
            print("🔍 Face Recognition Debug Tool")
            print("=" * 40)
            
            for employee in employees:
                print(f"\n👤 Testing: {employee.name}")
                print("-" * 30)
                
                try:
                    # Load stored face encoding
                    stored_encoding = json.loads(employee.face_embedding)
                    print(f"✅ Stored encoding loaded: {len(stored_encoding)} values")
                    
                    # Test encoding validity
                    if isinstance(stored_encoding, list) and len(stored_encoding) == 128:
                        print("✅ Face encoding format is correct")
                    else:
                        print("❌ Face encoding format is incorrect")
                        continue
                    
                    # Test with a dummy image (you can replace this with actual test)
                    print("ℹ️  To test face recognition:")
                    print("   1. Go to employee section")
                    print("   2. Enter PIN and try attendance")
                    print("   3. Check logs for detailed face detection info")
                    
                except Exception as e:
                    print(f"❌ Error testing {employee.name}: {e}")
            
            print(f"\n📋 Debugging Tips:")
            print("1. Ensure good lighting (face well-lit, no shadows)")
            print("2. Look directly at camera")
            print("3. Remove glasses, hats, masks")
            print("4. Keep face centered and fill most of camera view")
            print("5. Maintain neutral expression")
            print("6. Ensure camera is at eye level")
            print("7. Try different angles if needed")
            
        except Exception as e:
            logger.error(f"Error: {e}")
            print(f"❌ Error: {e}")

if __name__ == '__main__':
    test_face_recognition()
