# 🛰️ Satellite Imagery Compression System

A web-based application for compressing satellite imagery using advanced Wavelet Transform techniques for agricultural monitoring and precision farming applications.

## 📋 Project Overview

This system implements a hybrid compression algorithm combining Wavelet Transform with sparse reconstruction techniques to efficiently compress high-resolution satellite images while preserving essential agricultural features like crop boundaries, vegetation indices, and soil patterns.

### Key Features

- **Advanced Wavelet Compression**: Uses Daubechies, Coiflets, and other wavelet families
- **Web-Based Interface**: User-friendly HTML/CSS/JavaScript frontend
- **Real-Time Processing**: Flask backend with SQLite database
- **Multiple Wavelet Types**: Support for db4, db8, coif2, coif4, haar, and biorthogonal wavelets
- **Compression Analytics**: Detailed metrics including PSNR, compression ratios, and processing time
- **User Management**: Registration, login, and session management
- **File History**: Track all uploaded and compressed images
- **Progressive Loading**: Optimized for bandwidth-limited agricultural areas

## 🚀 Quick Start

### Prerequisites

- Python 3.8 or higher
- pip (Python package manager)
- Modern web browser

### Installation

1. **Clone or download the project files:**
   ```bash
   # Create project directory
   mkdir satellite_compression
   cd satellite_compression
   ```

2. **Set up the project structure:**
   ```
   satellite_compression/
   ├── app.py                 # Flask backend
   ├── requirements.txt       # Python dependencies
   ├── setup.py              # Setup script
   ├── templates/
   │   └── index.html        # Frontend HTML
   ├── uploads/              # Original images
   ├── compressed/           # Compressed images
   └── satellite_compression.db  # SQLite database
   ```

3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Run the setup script:**
   ```bash
   python setup.py
   ```

5. **Start the application:**
   ```bash
   python app.py
   ```

6. **Open your browser:**
   Navigate to `http://localhost:5000`

## 📁 File Structure

```
satellite_compression/
├── app.py                    # Main Flask application
├── requirements.txt          # Python dependencies
├── setup.py                 # Setup and initialization script
├── README.md                # This file
├── templates/
│   └── index.html           # Main web interface
├── uploads/                 # Uploaded original images
├── compressed/              # Compressed output images
└── satellite_compression.db # SQLite database
```

## 🔧 Technical Implementation

### Backend (Flask + Python)

**Key Components:**
- **Flask Web Framework**: Handles HTTP requests and responses
- **SQLite Database**: Stores user data, upload records, and compression metadata
- **OpenCV**: Image processing and manipulation
- **PyWavelets**: Wavelet transform implementation
- **PIL/Pillow**: Additional image format support

**Wavelet Compression Algorithm:**
1. **Image Loading**: Supports PNG, JPG, JPEG, TIFF formats
2. **Wavelet Decomposition**: Multi-level decomposition using selected wavelet
3. **Coefficient Thresholding**: Sparse reconstruction for compression
4. **Inverse Transform**: Reconstruct compressed image
5. **Quality Metrics**: Calculate PSNR, MSE, and compression ratios

### Frontend (HTML/CSS/JavaScript)

**Features:**
- **Responsive Design**: Works on desktop, tablet, and mobile
- **Drag & Drop Upload**: Intuitive file selection
- **Real-Time Progress**: Visual feedback during compression
- **Interactive Controls**: Wavelet selection and compression level adjustment
- **Results Dashboard**: Comprehensive compression analytics
- **History Management**: View and download previous compressions

### Database Schema

**Tables:**
- `users`: User authentication and profiles
- `image_uploads`: Original image metadata
- `compressed_files`: Compression results and download tokens
- `logs`: System activity and user actions

## 🎯 Usage Guide

### 1. User Registration & Login
- Create a new account with username, email, and password
- Login to access compression features
- Session management for secure access

### 2. Image Upload
- Click upload area or drag & drop satellite images
- Supported formats: PNG, JPG, JPEG, TIFF
- Maximum file size: 50MB
- Real-time file validation

### 3. Compression Configuration
- **Wavelet Type**: Choose from 6 different wavelet families
  - `db4` (Daubechies 4) - Recommended for satellite imagery
  - `db8` (Daubechies 8) - Better for detailed images
  - `coif2`, `coif4` (Coiflets) - Symmetric wavelets
  - `haar` - Simple, fast compression
  - `bior2.2` - Biorthogonal wavelets
- **Compression Level**: 1% to 90% (lower = more compression)

### 4. Results Analysis
- **Original vs Compressed Size**: File size comparison
- **Compression Ratio**: Achieved compression percentage
- **Space Saved**: Storage savings percentage
- **Processing Time**: Algorithm execution time
- **Wavelet Used**: Selected wavelet family

### 5. Download & History
- Download compressed images instantly
- View compression history with detailed metrics
- Re-download previous compressions

## 📊 Performance Metrics

The system tracks several key performance indicators:

- **Peak Signal-to-Noise Ratio (PSNR)**: Image quality measurement
- **Mean Squared Error (MSE)**: Compression accuracy
- **Compression Ratio**: Size reduction achievement
- **Processing Time**: Algorithm efficiency
- **Storage Savings**: Bandwidth optimization

## 🌾 Agricultural Applications

This system is specifically designed for:

- **Crop Monitoring**: Preserve vegetation indices (NDVI, EVI)
- **Land Use Analysis**: Maintain field boundaries and patterns
- **Irrigation Planning**: Retain soil moisture indicators
- **Yield Forecasting**: Preserve growth pattern details
- **Pest Detection**: Maintain fine-scale crop health variations
- **Precision Farming**: Support variable rate applications

## 🔒 Security Features

- **Password Hashing**: Secure user authentication
- **Session Management**: Secure user sessions
- **File Validation**: Upload security checks
- **Access Control**: User-specific file access
- **Download Tokens**: Secure file download links

## 🚀 Advanced Configuration

### Wavelet Selection Guide

| Wavelet | Best For | Compression | Quality |
|---------|----------|-------------|---------|
| db4     | General satellite imagery | High | Excellent |
| db8     | Detailed terrain maps | Medium | Superior |
| coif2   | Agricultural fields | High | Very Good |
| coif4   | Forest/vegetation | Medium | Excellent |
| haar    | Quick processing | Very High | Good |
| bior2.2 | Mixed landscapes | High | Very Good |

### Compression Level Guide

| Level | File Size Reduction | Quality | Use Case |
|-------|-------------------|---------|----------|
|