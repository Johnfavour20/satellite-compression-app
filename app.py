import sqlite3
import secrets
from datetime import datetime, timedelta
from flask import Flask, request, jsonify, g, send_from_directory, send_file
from flask_cors import CORS
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import os
import json
import time
import uuid
import shutil

# ---------- Configuration ----------
APP_SECRET_KEY = os.environ.get("APP_SECRET_KEY", "change-this-secret-key-in-production")
DATABASE = "satellite_compression.db"
TOKEN_TTL_HOURS = 24
UPLOAD_FOLDER = 'uploads'
COMPRESSED_FOLDER = 'compressed'
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'tiff', 'tif'}
MAX_CONTENT_LENGTH = 50 * 1024 * 1024  # 50MB

# Create required directories
for folder in [UPLOAD_FOLDER, COMPRESSED_FOLDER]:
    os.makedirs(folder, exist_ok=True)

# ---------- App ----------
app = Flask(__name__)
app.config["SECRET_KEY"] = APP_SECRET_KEY
app.config['MAX_CONTENT_LENGTH'] = MAX_CONTENT_LENGTH

# Configure CORS to allow file:// origins and all methods
CORS(app, 
     origins=["http://localhost:5000", "http://127.0.0.1:5000", "null"],
     allow_headers=["Content-Type", "Authorization", "X-Auth-Token"],
     methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
     supports_credentials=True)

# In-memory stores
tokens = {}
uploads = {}  # upload_id -> file info
compression_results = {}  # download_token -> file info

# ---------- Database helpers ----------
def get_db():
    """Return a sqlite3 connection stored in flask.g for the request."""
    db = getattr(g, "_database", None)
    if db is None:
        db = g._database = sqlite3.connect(DATABASE, detect_types=sqlite3.PARSE_DECLTYPES)
        db.row_factory = sqlite3.Row
    return db

@app.teardown_appcontext
def close_connection(exception):
    db = getattr(g, "_database", None)
    if db is not None:
        db.close()

def init_db():
    """Create required tables if they don't exist."""
    with app.app_context():
        db = get_db()
        cur = db.cursor()
        
        # Users table
        cur.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                email TEXT UNIQUE,
                password_hash TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Compression history table
        cur.execute("""
            CREATE TABLE IF NOT EXISTS compression_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                filename TEXT NOT NULL,
                original_size INTEGER,
                compressed_size INTEGER,
                compression_ratio REAL,
                wavelet_type TEXT,
                processing_time REAL,
                upload_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                status TEXT DEFAULT 'uploaded',
                download_token TEXT,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        """)
        
        db.commit()

# ---------- Utility functions ----------
def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def create_token(username):
    token = secrets.token_hex(24)
    expires_at = datetime.utcnow() + timedelta(hours=TOKEN_TTL_HOURS)
    tokens[token] = {"username": username, "expires_at": expires_at}
    return token, expires_at

def validate_token(token):
    entry = tokens.get(token)
    if not entry:
        return False, None
    if datetime.utcnow() > entry["expires_at"]:
        tokens.pop(token, None)
        return False, None
    return True, entry["username"]

def revoke_token(token):
    return tokens.pop(token, None) is not None

def get_current_user():
    """Get current user from request headers"""
    auth = request.headers.get("Authorization", "")
    token = auth.replace("Bearer ", "").strip()
    
    # For development, also check session/cookies if no Bearer token
    if not token:
        token = request.headers.get("X-Auth-Token", "")
    
    if not token:
        return None, None
    
    valid, username = validate_token(token)
    if not valid:
        return None, None
        
    # Get user ID
    db = get_db()
    cur = db.cursor()
    cur.execute("SELECT id FROM users WHERE username = ?", (username,))
    row = cur.fetchone()
    
    return row["id"] if row else None, username

def simulate_compression(file_path, wavelet_type, compression_ratio):
    """Simulate wavelet compression (replace with actual implementation)"""
    time.sleep(2)  # Simulate processing time
    
    # Get original file size
    original_size = os.path.getsize(file_path)
    
    # Simple compression simulation - just copy file and calculate "compressed" size
    compressed_size = int(original_size * compression_ratio)
    
    # For demo purposes, just copy the file
    compressed_filename = f"compressed_{int(time.time())}_{os.path.basename(file_path)}"
    compressed_path = os.path.join(COMPRESSED_FOLDER, compressed_filename)
    
    # Copy original to compressed folder (in real implementation, this would be the compressed file)
    with open(file_path, 'rb') as src, open(compressed_path, 'wb') as dst:
        dst.write(src.read())
    
    return compressed_path, compressed_size

# ---------- Routes ----------
@app.route("/")
def index():
    """Serve the main HTML file"""
    # Check if index.html exists in the current directory
    if os.path.exists('index.html'):
        return send_file('index.html')
    else:
        # Return a simple HTML response if index.html doesn't exist
        return """
        <!DOCTYPE html>
        <html>
        <head>
            <title>Agricultural Satellite Compression System</title>
            <style>
                body { font-family: Arial, sans-serif; margin: 40px; background: #f5f5f5; }
                .container { max-width: 600px; margin: 0 auto; background: white; padding: 40px; border-radius: 10px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }
                .error { color: #e74c3c; background: #ffeaea; padding: 15px; border-radius: 5px; margin: 20px 0; }
                .success { color: #27ae60; background: #eafaf1; padding: 15px; border-radius: 5px; margin: 20px 0; }
                pre { background: #f8f9fa; padding: 15px; border-radius: 5px; overflow-x: auto; }
            </style>
        </head>
        <body>
            <div class="container">
                <h1>🛰️ Agricultural Satellite Compression System</h1>
                <div class="error">
                    <h3>Setup Required</h3>
                    <p>The <code>index.html</code> file is missing from your project directory.</p>
                </div>
                
                <h3>Quick Fix:</h3>
                <p>Create an <code>index.html</code> file in your project directory with the frontend interface.</p>
                
                <div class="success">
                    <h3>✅ Flask Backend is Running!</h3>
                    <p>Your Flask server is working correctly. You can test the API endpoints:</p>
                    <ul>
                        <li><strong>POST /register</strong> - Create a new account</li>
                        <li><strong>POST /login</strong> - User authentication</li>
                        <li><strong>POST /upload</strong> - Upload satellite images</li>
                        <li><strong>POST /compress</strong> - Compress uploaded images</li>
                        <li><strong>GET /history</strong> - View compression history</li>
                    </ul>
                </div>
                
                <h3>Project Structure Should Be:</h3>
                <pre>
satellite imagery/
├── app.py                    ✅ (Running)
├── index.html               ❌ (Missing)
├── setup.py                 
├── requirements-minimal.txt
├── uploads/                 ✅ (Created)
├── compressed/             ✅ (Created)
└── satellite_compression.db ✅ (Created)
                </pre>
                
                <p><strong>Next Step:</strong> Create the <code>index.html</code> file in your project directory and refresh this page.</p>
            </div>
        </body>
        </html>
        """

@app.route("/register", methods=["POST"])
def register():
    try:
        data = request.get_json(force=True)
        username = data.get("username", "").strip()
        password = data.get("password", "")
        email = data.get("email", "").strip()

        if not username or not password:
            return jsonify({"error": "Username and password are required"}), 400
        
        if len(username) < 3:
            return jsonify({"error": "Username must be at least 3 characters long"}), 400
        
        if len(password) < 6:
            return jsonify({"error": "Password must be at least 6 characters long"}), 400

        password_hash = generate_password_hash(password)

        db = get_db()
        cur = db.cursor()
        try:
            cur.execute(
                "INSERT INTO users (username, email, password_hash) VALUES (?, ?, ?)",
                (username, email if email else None, password_hash)
            )
            db.commit()
            user_id = cur.lastrowid
            
            return jsonify({
                "message": "Registration successful", 
                "user_id": user_id,
                "username": username
            }), 201

        except sqlite3.IntegrityError as e:
            if "username" in str(e):
                return jsonify({"error": "Username already exists"}), 409
            elif "email" in str(e):
                return jsonify({"error": "Email already exists"}), 409
            else:
                return jsonify({"error": "Registration failed"}), 409

    except Exception as e:
        print(f"Registration error: {e}")
        return jsonify({"error": "Internal server error"}), 500

@app.route("/login", methods=["POST"])
def login():
    try:
        data = request.get_json(force=True)
        username = data.get("username", "").strip()
        password = data.get("password", "")

        if not username or not password:
            return jsonify({"error": "Username and password are required"}), 400

        db = get_db()
        cur = db.cursor()
        cur.execute("SELECT id, password_hash FROM users WHERE username = ?", (username,))
        row = cur.fetchone()
        
        if not row or not check_password_hash(row["password_hash"], password):
            return jsonify({"error": "Invalid username or password"}), 401

        token, expires_at = create_token(username)
        return jsonify({
            "message": "Login successful",
            "user_id": row["id"],
            "username": username,
            "token": token,
            "expires_at": expires_at.isoformat()
        })

    except Exception as e:
        print(f"Login error: {e}")
        return jsonify({"error": "Internal server error"}), 500

@app.route("/logout", methods=["POST"])
def logout():
    user_id, username = get_current_user()
    auth = request.headers.get("Authorization", "")
    token = auth.replace("Bearer ", "").strip()
    
    if token:
        revoke_token(token)
    
    return jsonify({"message": "Logged out successfully"})

@app.route("/upload", methods=["POST"])
def upload_file():
    try:
        user_id, username = get_current_user()
        if not user_id:
            return jsonify({"error": "Authentication required"}), 401

        if 'file' not in request.files:
            return jsonify({"error": "No file provided"}), 400

        file = request.files['file']
        if file.filename == '':
            return jsonify({"error": "No file selected"}), 400

        if not allowed_file(file.filename):
            return jsonify({"error": "File type not allowed"}), 400

        # Generate upload ID and secure filename
        upload_id = str(uuid.uuid4())
        filename = secure_filename(file.filename)
        filepath = os.path.join(UPLOAD_FOLDER, f"{upload_id}_{filename}")
        
        # Save file
        file.save(filepath)
        file_size = os.path.getsize(filepath)

        # Store upload info
        uploads[upload_id] = {
            'user_id': user_id,
            'filename': filename,
            'filepath': filepath,
            'size': file_size,
            'upload_time': datetime.utcnow()
        }

        # Save to database
        db = get_db()
        cur = db.cursor()
        cur.execute("""
            INSERT INTO compression_history (user_id, filename, original_size, status)
            VALUES (?, ?, ?, 'uploaded')
        """, (user_id, filename, file_size))
        db.commit()

        return jsonify({
            "message": "File uploaded successfully",
            "upload_id": upload_id,
            "filename": filename,
            "size": file_size
        })

    except Exception as e:
        print(f"Upload error: {e}")
        return jsonify({"error": "Upload failed"}), 500

@app.route("/compress", methods=["POST"])
def compress_image():
    try:
        user_id, username = get_current_user()
        if not user_id:
            return jsonify({"error": "Authentication required"}), 401

        data = request.get_json()
        upload_id = data.get('upload_id')
        wavelet_type = data.get('wavelet_type', 'db4')
        compression_ratio = data.get('compression_ratio', 0.1)

        if not upload_id or upload_id not in uploads:
            return jsonify({"error": "Invalid upload ID"}), 400

        upload_info = uploads[upload_id]
        if upload_info['user_id'] != user_id:
            return jsonify({"error": "Unauthorized access"}), 403

        start_time = time.time()
        
        # Perform compression (simulated)
        compressed_path, compressed_size = simulate_compression(
            upload_info['filepath'], 
            wavelet_type, 
            compression_ratio
        )
        
        processing_time = time.time() - start_time
        
        # Generate download token
        download_token = str(uuid.uuid4())
        
        # Store compression result
        compression_results[download_token] = {
            'filepath': compressed_path,
            'original_filename': upload_info['filename'],
            'user_id': user_id
        }

        # Calculate savings
        original_size = upload_info['size']
        savings_percent = ((original_size - compressed_size) / original_size) * 100
        savings = f"{savings_percent:.1f}%"

        # Update database
        db = get_db()
        cur = db.cursor()
        cur.execute("""
            UPDATE compression_history 
            SET compressed_size = ?, compression_ratio = ?, wavelet_type = ?, 
                processing_time = ?, status = 'compressed', download_token = ?
            WHERE user_id = ? AND filename = ? AND status = 'uploaded'
        """, (compressed_size, compression_ratio, wavelet_type, processing_time, 
              download_token, user_id, upload_info['filename']))
        db.commit()

        return jsonify({
            "message": "Compression completed successfully",
            "download_token": download_token,
            "original_size": original_size,
            "compressed_size": compressed_size,
            "compression_ratio": compression_ratio,
            "savings": savings,
            "processing_time": processing_time,
            "wavelet_type": wavelet_type
        })

    except Exception as e:
        print(f"Compression error: {e}")
        return jsonify({"error": "Compression failed"}), 500

@app.route("/download/<download_token>")
def download_file(download_token):
    try:
        user_id, username = get_current_user()
        
        if download_token not in compression_results:
            return jsonify({"error": "Invalid download token"}), 404

        result_info = compression_results[download_token]
        
        # Check authorization (optional - you might want to allow downloads without auth)
        if user_id and result_info['user_id'] != user_id:
            return jsonify({"error": "Unauthorized access"}), 403

        filepath = result_info['filepath']
        if not os.path.exists(filepath):
            return jsonify({"error": "File not found"}), 404

        directory = os.path.dirname(filepath)
        filename = os.path.basename(filepath)
        
        return send_from_directory(
            directory, 
            filename, 
            as_attachment=True,
            download_name=f"compressed_{result_info['original_filename']}"
        )

    except Exception as e:
        print(f"Download error: {e}")
        return jsonify({"error": "Download failed"}), 500

@app.route("/history", methods=["GET"])
def get_history():
    try:
        user_id, username = get_current_user()
        if not user_id:
            return jsonify({"error": "Authentication required"}), 401

        db = get_db()
        cur = db.cursor()
        cur.execute("""
            SELECT filename, original_size, compressed_size, compression_ratio, 
                   wavelet_type, processing_time, upload_date, status, download_token
            FROM compression_history 
            WHERE user_id = ? 
            ORDER BY upload_date DESC
        """, (user_id,))
        
        rows = cur.fetchall()
        
        history = []
        for row in rows:
            history.append({
                'filename': row['filename'],
                'original_size': row['original_size'],
                'compressed_size': row['compressed_size'],
                'compression_ratio': row['compression_ratio'],
                'wavelet_type': row['wavelet_type'],
                'processing_time': row['processing_time'],
                'upload_date': row['upload_date'].isoformat() if row['upload_date'] else None,
                'status': row['status'],
                'download_token': row['download_token']
            })

        return jsonify({"history": history})

    except Exception as e:
        print(f"History error: {e}")
        return jsonify({"error": "Failed to load history"}), 500

# ---------- Error handlers ----------
@app.errorhandler(404)
def not_found(error):
    return jsonify({"error": "Not found"}), 404

@app.errorhandler(500)
def internal_error(error):
    return jsonify({"error": "Internal server error"}), 500

# ---------- Run ----------
if __name__ == "__main__":
    # Initialize database
    init_db()
    print("✓ Database initialized")
    print("✓ Upload folder created")
    print("✓ Compressed folder created")
    print("Starting Agricultural Satellite Compression System...")
    app.run(debug=True, host="0.0.0.0", port=5000)