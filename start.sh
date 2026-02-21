#!/bin/bash

# Smart Attendance System Startup Script

echo "🚀 Starting Smart Attendance System..."
echo "=================================="

# Check if Python is installed
if ! command -v python &> /dev/null; then
    echo "❌ Python is not installed. Please install Python 3.7 or higher."
    exit 1
fi

# Check if we're in the right directory
if [ ! -f "app.py" ]; then
    echo "❌ app.py not found. Please run this script from the project directory."
    exit 1
fi

# Check if requirements are installed
echo "📦 Checking dependencies..."
python -c "import flask, face_recognition, cv2" 2>/dev/null
if [ $? -ne 0 ]; then
    echo "📥 Installing dependencies..."
    pip install -r requirements.txt
    if [ $? -ne 0 ]; then
        echo "❌ Failed to install dependencies. Please check your Python environment."
        exit 1
    fi
fi

# Start the application
echo "🌐 Starting web server..."
# Determine port from environment (default 5001 to match app default)
PORT=${PORT:-5001}
echo "📍 Server will be available at: http://localhost:${PORT}"
echo "🔐 Admin login: username='admin', password='admin123'"
echo "👥 Employee login: Use any 4-digit PIN (add employees first)"
echo "📊 System features: Face recognition, automatic backups, logging"
echo ""
echo "Press Ctrl+C to stop the server"
echo "=================================="
export PORT
python app.py
