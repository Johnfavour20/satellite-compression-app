import os
import sqlite3
import hashlib
import uuid
from datetime import datetime
from flask import Flask, request, jsonify, session, send_file, render_template, flash, redirect, url_for
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash
import numpy as np
import cv2
import pywt
from PIL import Image
import io
import base64
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

app = Flask(__name__)
app.secret_key = os.environ.get('FLASK_SECRET_KEY') or 'your_secret_key_here'

# Configuration
UPLOAD_FOLDER = 'uploads'
COMPRESSED_FOLDER = 'compressed'
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'tiff', 'tif'}
MAX_FILE_SIZE = 50 * 1024 * 1024  # 50MB

# Create necessary directories
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(COMPRESSED_FOLDER, exist_ok=True)

# Database Configuration
db_url = os.environ.get('DATABASE_URL')
if db_url:
    # Render's PostgreSQL connection
    app.config['SQLALCHEMY_DATABASE_URI'] = db_url.replace('postgres://', 'postgresql://', 1)
else:
    # Local SQLite for development
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///satellite_compression.db'

# Create SQLAlchemy engine
engine = create_engine(app.config['SQLALCHEMY_DATABASE_URI'])

def init_db():
    """Initialize the database with required tables using SQLAlchemy"""
    with engine.connect() as connection:
        # Use SERIAL for auto-incrementing primary keys in PostgreSQL
        # TEXT for string columns for better compatibility
        if app.config['SQLALCHEMY_DATABASE_URI'].startswith('postgresql'):
            pk_type = 'SERIAL'
            text_type = 'TEXT'
            timestamp_default = 'CURRENT_TIMESTAMP'
        else: # SQLite
            pk_type = 'INTEGER PRIMARY KEY AUTOINCREMENT'
            text_type = 'TEXT'
            timestamp_default = 'CURRENT_TIMESTAMP'
            
        # Users table
        connection.execute(text(f'''
            CREATE TABLE IF NOT EXISTS users (
                id {pk_type},
                username {text_type} UNIQUE NOT NULL,
                email {text_type} UNIQUE NOT NULL,
                password_hash {text_type} NOT NULL,
                created_at TIMESTAMP DEFAULT {timestamp_default}
            )
        '''))
        
        # Image uploads table
        connection.execute(text(f'''
            CREATE TABLE IF NOT EXISTS image_uploads (
                id {pk_type},
                user_id INTEGER,
                original_filename {text_type} NOT NULL,
                file_path {text_type} NOT NULL,
                file_size INTEGER NOT NULL,
                upload_date TIMESTAMP DEFAULT {timestamp_default},
                status {text_type} DEFAULT 'uploaded',
                FOREIGN KEY (user_id) REFERENCES users (id)
            )
        '''))
        
        # Compressed files table
        connection.execute(text(f'''
            CREATE TABLE IF NOT EXISTS compressed_files (
                id {pk_type},
                upload_id INTEGER,
                compressed_filename {text_type} NOT NULL,
                compressed_path {text_type} NOT NULL,
                original_size INTEGER NOT NULL,
                compressed_size INTEGER NOT NULL,
                compression_ratio REAL NOT NULL,
                processing_time REAL NOT NULL,
                wavelet_type {text_type} NOT NULL,
                compression_date TIMESTAMP DEFAULT {timestamp_default},
                download_token {text_type} UNIQUE NOT NULL,
                FOREIGN KEY (upload_id) REFERENCES image_uploads (id)
            )
        '''))
        
        # Logs table
        connection.execute(text(f'''
            CREATE TABLE IF NOT EXISTS logs (
                id {pk_type},
                user_id INTEGER,
                action {text_type} NOT NULL,
                details {text_type},
                timestamp TIMESTAMP DEFAULT {timestamp_default},
                FOREIGN KEY (user_id) REFERENCES users (id)
            )
        '''))

    
def allowed_file(filename):
    """Check if the uploaded file has an allowed extension"""
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def log_action(user_id, action, details=None):
    """Log user actions for monitoring"""
    with engine.connect() as connection:
        connection.execute(text('''
            INSERT INTO logs (user_id, action, details)
            VALUES (:user_id, :action, :details)
        '''), {'user_id': user_id, 'action': action, 'details': details})

class WaveletCompressor:
    """Wavelet-based image compression using PyWavelets"""
    
    def __init__(self, wavelet='db4', levels=4):
        self.wavelet = wavelet
        self.levels = levels
    
    def compress_image(self, image_path, compression_ratio=0.1):
        """
        Compress image using wavelet transform
        compression_ratio: percentage of coefficients to keep (0.1 = keep 10%)
        """
        try:
            # Read image
            img = cv2.imread(image_path, cv2.IMREAD_GRAYSCALE)
            if img is None:
                # Try with PIL for other formats
                pil_img = Image.open(image_path)
                if pil_img.mode != 'L':
                    pil_img = pil_img.convert('L')
                img = np.array(pil_img)
            
            original_size = img.nbytes
            
            # Apply wavelet transform
            coeffs = pywt.wavedec2(img, self.wavelet, level=self.levels)
            
            # Flatten coefficients for thresholding
            coeffs_flat = []
            shapes = []
            for i, coeff in enumerate(coeffs):
                if i == 0:  # Approximation coefficients
                    coeffs_flat.extend(coeff.flatten())
                    shapes.append(coeff.shape)
                else:  # Detail coefficients (tuple of 3 arrays)
                    for detail in coeff:
                        coeffs_flat.extend(detail.flatten())
                        shapes.append(detail.shape)
            
            coeffs_array = np.array(coeffs_flat)
            
            # Apply thresholding to achieve compression
            threshold = np.percentile(np.abs(coeffs_array), (1 - compression_ratio) * 100)
            coeffs_array[np.abs(coeffs_array) < threshold] = 0
            
            # Reconstruct coefficient structure
            idx = 0
            new_coeffs = []
            
            # Approximation coefficients
            size = shapes[0][0] * shapes[0][1]
            approx = coeffs_array[idx:idx+size].reshape(shapes[0])
            new_coeffs.append(approx)
            idx += size
            
            # Detail coefficients
            for level in range(self.levels):
                details = []
                for j in range(3):  # H, V, D components
                    shape_idx = 1 + level * 3 + j
                    size = shapes[shape_idx][0] * shapes[shape_idx][1]
                    detail = coeffs_array[idx:idx+size].reshape(shapes[shape_idx])
                    details.append(detail)
                    idx += size
                new_coeffs.append(tuple(details))
            
            # Inverse wavelet transform
            reconstructed = pywt.waverec2(new_coeffs, self.wavelet)
            reconstructed = np.clip(reconstructed, 0, 255).astype(np.uint8)
            
            return reconstructed, original_size
            
        except Exception as e:
            raise Exception(f"Compression failed: {str(e)}")

@app.route('/')
def index():
    """Serve the main page"""
    return render_template('index.html')

@app.route('/register', methods=['POST'])
def register():
    """User registration endpoint"""
    try:
        data = request.get_json()
        username = data.get('username')
        email = data.get('email')
        password = data.get('password')
        
        if not all([username, email, password]):
            return jsonify({'error': 'All fields are required'}), 400
        
        with engine.connect() as connection:
            # Check if user already exists
            result = connection.execute(text('SELECT id FROM users WHERE username = :username OR email = :email'), 
                                        {'username': username, 'email': email}).fetchone()
            if result:
                return jsonify({'error': 'Username or email already exists'}), 400
            
            # Create new user
            password_hash = generate_password_hash(password)
            result = connection.execute(text('''
                INSERT INTO users (username, email, password_hash)
                VALUES (:username, :email, :password_hash)
            '''), {'username': username, 'email': email, 'password_hash': password_hash})
            
            user_id = result.lastrowid
        
        log_action(user_id, 'User Registration', f'New user: {username}')
        
        return jsonify({'message': 'Registration successful', 'user_id': user_id}), 201
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/login', methods=['POST'])
def login():
    """User login endpoint"""
    try:
        data = request.get_json()
        username = data.get('username')
        password = data.get('password')
        
        if not all([username, password]):
            return jsonify({'error': 'Username and password are required'}), 400
        
        with engine.connect() as connection:
            result = connection.execute(text('SELECT id, password_hash FROM users WHERE username = :username'), 
                                        {'username': username})
            user = result.fetchone()
        
        if user and check_password_hash(user.password_hash, password):
            session['user_id'] = user.id
            session['username'] = username
            
            log_action(user.id, 'User Login', f'User {username} logged in')
            
            return jsonify({'message': 'Login successful', 'user_id': user.id}), 200
        else:
            return jsonify({'error': 'Invalid credentials'}), 401
            
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/upload', methods=['POST'])
def upload_image():
    """Handle image upload"""
    try:
        if 'user_id' not in session:
            return jsonify({'error': 'Please login first'}), 401
        
        if 'file' not in request.files:
            return jsonify({'error': 'No file uploaded'}), 400
        
        file = request.files['file']
        if file.filename == '':
            return jsonify({'error': 'No file selected'}), 400
        
        if not allowed_file(file.filename):
            return jsonify({'error': 'Invalid file type. Supported: PNG, JPG, JPEG, TIFF'}), 400
        
        # Check file size
        file.seek(0, os.SEEK_END)
        file_size = file.tell()
        file.seek(0)
        
        if file_size > MAX_FILE_SIZE:
            return jsonify({'error': 'File too large. Maximum size: 50MB'}), 400
        
        # Save uploaded file
        filename = secure_filename(file.filename)
        unique_filename = f"{uuid.uuid4()}_{filename}"
        file_path = os.path.join(UPLOAD_FOLDER, unique_filename)
        file.save(file_path)
        
        # Save to database
        with engine.connect() as connection:
            result = connection.execute(text('''
                INSERT INTO image_uploads (user_id, original_filename, file_path, file_size)
                VALUES (:user_id, :original_filename, :file_path, :file_size)
            '''), {'user_id': session['user_id'], 'original_filename': filename, 'file_path': file_path, 'file_size': file_size})
            
            upload_id = result.lastrowid
        
        log_action(session['user_id'], 'Image Upload', f'Uploaded: {filename} ({file_size} bytes)')
        
        return jsonify({
            'message': 'Upload successful',
            'upload_id': upload_id,
            'filename': filename,
            'size': file_size
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/compress', methods=['POST'])
def compress_image():
    """Compress uploaded image using wavelet transform"""
    try:
        if 'user_id' not in session:
            return jsonify({'error': 'Please login first'}), 401
        
        data = request.get_json()
        upload_id = data.get('upload_id')
        wavelet_type = data.get('wavelet_type', 'db4')
        compression_ratio = float(data.get('compression_ratio', 0.1))
        
        # Validate compression ratio
        if not 0.01 <= compression_ratio <= 0.9:
            return jsonify({'error': 'Compression ratio must be between 0.01 and 0.9'}), 400
        
        # Get upload info
        with engine.connect() as connection:
            result = connection.execute(text('''
                SELECT original_filename, file_path, file_size
                FROM image_uploads
                WHERE id = :upload_id AND user_id = :user_id
            '''), {'upload_id': upload_id, 'user_id': session['user_id']})
            upload_info = result.fetchone()
        
        if not upload_info:
            return jsonify({'error': 'Upload not found'}), 404
        
        original_filename, file_path, original_size = upload_info.original_filename, upload_info.file_path, upload_info.file_size
        
        # Compress image
        start_time = datetime.now()
        compressor = WaveletCompressor(wavelet=wavelet_type)
        compressed_img, _ = compressor.compress_image(file_path, compression_ratio)
        processing_time = (datetime.now() - start_time).total_seconds()
        
        # Save compressed image
        compressed_filename = f"compressed_{uuid.uuid4()}_{original_filename}"
        compressed_path = os.path.join(COMPRESSED_FOLDER, compressed_filename)
        
        # Convert to PIL Image and save
        pil_img = Image.fromarray(compressed_img)
        pil_img.save(compressed_path, format='PNG', optimize=True)
        
        compressed_size = os.path.getsize(compressed_path)
        compression_ratio_achieved = compressed_size / original_size
        download_token = str(uuid.uuid4())
        
        # Save compression info to database
        with engine.connect() as connection:
            result = connection.execute(text('''
                INSERT INTO compressed_files 
                (upload_id, compressed_filename, compressed_path, original_size, 
                 compressed_size, compression_ratio, processing_time, wavelet_type, download_token)
                VALUES (:upload_id, :compressed_filename, :compressed_path, :original_size, 
                        :compressed_size, :compression_ratio, :processing_time, 
                        :wavelet_type, :download_token)
            '''), {
                'upload_id': upload_id,
                'compressed_filename': compressed_filename,
                'compressed_path': compressed_path,
                'original_size': original_size,
                'compressed_size': compressed_size,
                'compression_ratio': compression_ratio_achieved,
                'processing_time': processing_time,
                'wavelet_type': wavelet_type,
                'download_token': download_token
            })
        
        log_action(session['user_id'], 'Image Compression', 
                  f'Compressed: {original_filename} (Ratio: {compression_ratio_achieved:.3f})')
        
        return jsonify({
            'message': 'Compression successful',
            'original_size': original_size,
            'compressed_size': compressed_size,
            'compression_ratio': compression_ratio_achieved,
            'processing_time': processing_time,
            'download_token': download_token,
            'savings': f"{((original_size - compressed_size) / original_size * 100):.1f}%"
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/download/<download_token>')
def download_compressed(download_token):
    """Download compressed image"""
    try:
        with engine.connect() as connection:
            result = connection.execute(text('''
                SELECT cf.compressed_path, cf.compressed_filename, iu.user_id
                FROM compressed_files cf
                JOIN image_uploads iu ON cf.upload_id = iu.id
                WHERE cf.download_token = :download_token
            '''), {'download_token': download_token})
            row = result.fetchone()
        
        if not row:
            return jsonify({'error': 'Download not found'}), 404
        
        compressed_path, compressed_filename, file_user_id = row.compressed_path, row.compressed_filename, row.user_id
        
        # Check if file belongs to current user or allow public download
        if 'user_id' not in session or session['user_id'] != file_user_id:
            # For demo purposes, allow download. In production, add proper access control
            pass
        
        if not os.path.exists(compressed_path):
            return jsonify({'error': 'File not found on server'}), 404
        
        log_action(file_user_id, 'File Download', f'Downloaded: {compressed_filename}')
        
        return send_file(compressed_path, as_attachment=True, 
                        download_name=compressed_filename)
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/history')
def get_history():
    """Get user's compression history"""
    try:
        if 'user_id' not in session:
            return jsonify({'error': 'Please login first'}), 401
        
        with engine.connect() as connection:
            result = connection.execute(text('''
                SELECT 
                    iu.original_filename,
                    iu.file_size as original_size,
                    iu.upload_date,
                    cf.compressed_size,
                    cf.compression_ratio,
                    cf.processing_time,
                    cf.wavelet_type,
                    cf.download_token,
                    cf.compression_date
                FROM image_uploads iu
                LEFT JOIN compressed_files cf ON iu.id = cf.upload_id
                WHERE iu.user_id = :user_id
                ORDER BY iu.upload_date DESC
            '''), {'user_id': session['user_id']})
            
            history = []
            for row in result.fetchall():
                history.append({
                    'filename': row.original_filename,
                    'original_size': row.original_size,
                    'upload_date': row.upload_date,
                    'compressed_size': row.compressed_size,
                    'compression_ratio': row.compression_ratio,
                    'processing_time': row.processing_time,
                    'wavelet_type': row.wavelet_type,
                    'download_token': row.download_token,
                    'compression_date': row.compression_date,
                    'status': 'compressed' if row.compressed_size else 'uploaded'
                })
        
        return jsonify({'history': history}), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/logout', methods=['POST'])
def logout():
    """User logout"""
    if 'user_id' in session:
        log_action(session['user_id'], 'User Logout', f'User {session.get("username")} logged out')
    session.clear()
    return jsonify({'message': 'Logged out successfully'}), 200

if __name__ == '__main__':
    init_db()
    app.run(debug=True, host='0.0.0.0', port=5000)