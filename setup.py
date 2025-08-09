"""Setup script that creates the DB and required folders."""
import os
import sys

# Add current directory to path to import app
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    from app import init_db
except ImportError as e:
    print(f"Error importing app: {e}")
    print("Make sure you have installed the required dependencies:")
    print("pip install -r requirements.txt")
    sys.exit(1)

FOLDERS = ["uploads", "compressed"]

def create_folders():
    """Create required folders for the application."""
    for folder in FOLDERS:
        os.makedirs(folder, exist_ok=True)
        print(f"✓ Created folder: {folder}")

def create_env_file():
    """Create a .env file with default configuration."""
    env_content = """# Flask Configuration
APP_SECRET_KEY=your-super-secret-key-change-this-in-production
FLASK_ENV=development
FLASK_DEBUG=True

# Database Configuration
DATABASE=satellite_compression.db

# Upload Configuration  
MAX_CONTENT_LENGTH=52428800
UPLOAD_FOLDER=uploads
COMPRESSED_FOLDER=compressed
"""
    
    if not os.path.exists('.env'):
        with open('.env', 'w') as f:
            f.write(env_content)
        print("✓ Created .env file with default configuration")
    else:
        print("✓ .env file already exists")

if __name__ == "__main__":
    print("Setting up Agricultural Satellite Compression System...")
    print("=" * 50)
    
    print("\n1. Creating project folders...")
    create_folders()
    
    print("\n2. Creating environment configuration...")
    create_env_file()
    
    print("\n3. Initializing database...")
    try:
        init_db()
        print("✓ Database initialized successfully (satellite_compression.db)")
    except Exception as e:
        print(f"✗ Database initialization failed: {e}")
        sys.exit(1)
    
    print("\n" + "=" * 50)
    print("Setup completed successfully!")
    print("\nNext steps:")
    print("1. Install dependencies: pip install -r requirements.txt")
    print("2. Run the application: python app.py")
    print("3. Open your browser and go to: http://localhost:5000")
    print("\nNote: Make sure to change the APP_SECRET_KEY in .env for production!")