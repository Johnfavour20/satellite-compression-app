"""Setup script that creates the required folders."""
import os

FOLDERS = ["uploads", "compressed", "templates", "static", "static/css", "static/js"]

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
    
    print("\n" + "=" * 50)
    print("Setup completed successfully!")
    print("\nNext steps:")
    print("1. Install dependencies: pip install -r requirements.txt")
    print("2. Run the application: python app.py")
    print("3. Open your browser and go to: http://localhost:5000")
    print("\nNote: Make sure to change the APP_SECRET_KEY in .env for production!")