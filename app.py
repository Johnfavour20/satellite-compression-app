import os
import sqlite3
import hashlib
import uuid
from datetime import datetime
from flask import Flask, request, jsonify, session, send_file
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash
import numpy as np
import cv2
import pywt
from PIL import Image
import io
import base64

app = Flask(__name__)
app.secret_key = 'your_secret_key_here'  # Change this in production

# Configuration
UPLOAD_FOLDER = 'uploads'
COMPRESSED_FOLDER = 'compressed'
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'tiff', 'tif'}
MAX_FILE_SIZE = 50 * 1024 * 1024  # 50MB

# Create necessary directories
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(COMPRESSED_FOLDER, exist_ok=True)

def init_db():
    """Initialize the database with required tables"""
    conn = sqlite3.connect('satellite_compression.db')
    cursor = conn.cursor()
    
    # Users table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username VARCHAR(50) UNIQUE NOT NULL,
            email VARCHAR(100) UNIQUE NOT NULL,
            password_hash VARCHAR(255) NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Image uploads table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS image_uploads (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            original_filename VARCHAR(255) NOT NULL,
            file_path VARCHAR(255) NOT NULL,
            file_size INTEGER NOT NULL,
            upload_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            status VARCHAR(50) DEFAULT 'uploaded',
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    ''')
    
    # Compressed files table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS compressed_files (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            upload_id INTEGER,
            compressed_filename VARCHAR(255) NOT NULL,
            compressed_path VARCHAR(255) NOT NULL,
            original_size INTEGER NOT NULL,
            compressed_size INTEGER NOT NULL,
            compression_ratio REAL NOT NULL,
            processing_time REAL NOT NULL,
            wavelet_type VARCHAR(50) NOT NULL,
            compression_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            download_token VARCHAR(255) UNIQUE NOT NULL,
            FOREIGN KEY (upload_id) REFERENCES image_uploads (id)
        )
    ''')
    
    # Logs table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            action VARCHAR(100) NOT NULL,
            details TEXT,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    ''')
    
    conn.commit()
    conn.close()

def allowed_file(filename):
    """Check if the uploaded file has an allowed extension"""
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def log_action(user_id, action, details=None):
    """Log user actions for monitoring"""
    conn = sqlite3.connect('satellite_compression.db')
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO logs (user_id, action, details)
        VALUES (?, ?, ?)
    ''', (user_id, action, details))
    conn.commit()
    conn.close()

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
    return send_file('templates/index.html')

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
        
        conn = sqlite3.connect('satellite_compression.db')
        cursor = conn.cursor()
        
        # Check if user already exists
        cursor.execute('SELECT id FROM users WHERE username = ? OR email = ?', (username, email))
        if cursor.fetchone():
            return jsonify({'error': 'Username or email already exists'}), 400
        
        # Create new user
        password_hash = generate_password_hash(password)
        cursor.execute('''
            INSERT INTO users (username, email, password_hash)
            VALUES (?, ?, ?)
        ''', (username, email, password_hash))
        
        conn.commit()
        user_id = cursor.lastrowid
        conn.close()
        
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
        
        conn = sqlite3.connect('satellite_compression.db')
        cursor = conn.cursor()
        
        cursor.execute('SELECT id, password_hash FROM users WHERE username = ?', (username,))
        user = cursor.fetchone()
        
        if user and check_password_hash(user[1], password):
            session['user_id'] = user[0]
            session['username'] = username
            
            log_action(user[0], 'User Login', f'User {username} logged in')
            
            return jsonify({'message': 'Login successful', 'user_id': user[0]}), 200
        else:
            return jsonify({'error': 'Invalid credentials'}), 401
            
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        conn.close()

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
        conn = sqlite3.connect('satellite_compression.db')
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO image_uploads (user_id, original_filename, file_path, file_size)
            VALUES (?, ?, ?, ?)
        ''', (session['user_id'], filename, file_path, file_size))
        
        upload_id = cursor.lastrowid
        conn.commit()
        conn.close()
        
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
        conn = sqlite3.connect('satellite_compression.db')
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT original_filename, file_path, file_size
            FROM image_uploads
            WHERE id = ? AND user_id = ?
        ''', (upload_id, session['user_id']))
        
        upload_info = cursor.fetchone()
        if not upload_info:
            return jsonify({'error': 'Upload not found'}), 404
        
        original_filename, file_path, original_size = upload_info
        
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
        cursor.execute('''
            INSERT INTO compressed_files 
            (upload_id, compressed_filename, compressed_path, original_size, 
             compressed_size, compression_ratio, processing_time, wavelet_type, download_token)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (upload_id, compressed_filename, compressed_path, original_size,
              compressed_size, compression_ratio_achieved, processing_time, 
              wavelet_type, download_token))
        
        conn.commit()
        conn.close()
        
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
        conn = sqlite3.connect('satellite_compression.db')
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT cf.compressed_path, cf.compressed_filename, iu.user_id
            FROM compressed_files cf
            JOIN image_uploads iu ON cf.upload_id = iu.id
            WHERE cf.download_token = ?
        ''', (download_token,))
        
        result = cursor.fetchone()
        if not result:
            return jsonify({'error': 'Download not found'}), 404
        
        compressed_path, compressed_filename, file_user_id = result
        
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
    finally:
        conn.close()

@app.route('/history')
def get_history():
    """Get user's compression history"""
    try:
        if 'user_id' not in session:
            return jsonify({'error': 'Please login first'}), 401
        
        conn = sqlite3.connect('satellite_compression.db')
        cursor = conn.cursor()
        
        cursor.execute('''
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
            WHERE iu.user_id = ?
            ORDER BY iu.upload_date DESC
        ''', (session['user_id'],))
        
        history = []
        for row in cursor.fetchall():
            history.append({
                'filename': row[0],
                'original_size': row[1],
                'upload_date': row[2],
                'compressed_size': row[3],
                'compression_ratio': row[4],
                'processing_time': row[5],
                'wavelet_type': row[6],
                'download_token': row[7],
                'compression_date': row[8],
                'status': 'compressed' if row[3] else 'uploaded'
            })
        
        return jsonify({'history': history}), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        conn.close()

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