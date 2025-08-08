#!/usr/bin/env python3
"""
Setup script for Satellite Imagery Compression System
Run this script to set up the project structure and dependencies
"""

import os
import subprocess
import sys

def create_directories():
    """Create necessary directories"""
    directories = [
        'templates',
        'static',
        'uploads',
        'compressed',
        'static/css',
        'static/js'
    ]
    
    for directory in directories:
        os.makedirs(directory, exist_ok=True)
        print(f"✓ Created directory: {directory}")

def install_dependencies():
    """Install Python dependencies"""
    print("Installing Python dependencies...")
    try:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"])
        print("✓ Dependencies installed successfully")
    except subprocess.CalledProcessError as e:
        print(f"✗ Failed to install dependencies: {e}")
        return False
    return True

def create_database():
    """Initialize the database"""
    print("Initializing database...")
    try:
        import sqlite3
        from app import init_db
        init_db()
        print("✓ Database initialized successfully")
    except Exception as e:
        print(f"✗ Failed to initialize database: {e}")
        return False
    return True

def main():
    """Main setup function"""
    print("🛰️ Setting up Satellite Imagery Compression System")
    print("=" * 50)
    
    # Create directories
    create_directories()
    
    # Install dependencies
    if not install_dependencies():
        print("Setup failed. Please install dependencies manually.")
        return
    
    # Initialize database
    if not create_database():
        print("Setup failed. Please check database configuration.")
        return
    
    print("\n" + "=" * 50)
    print("✅ Setup completed successfully!")
    print("\nTo start the application:")
    print("1. Run: python app.py")
    print("2. Open your browser to: http://localhost:5000")
    print("\nFor development:")
    print("- Upload folder: ./uploads/")
    print("- Compressed files: ./compressed/")
    print("- Database: ./satellite_compression.db")

if __name__ == "__main__":
    main()