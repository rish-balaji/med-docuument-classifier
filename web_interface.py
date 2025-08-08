#!/usr/bin/env python3
"""
Web Interface for HIPAA-Safe Medical Analysis Pipeline

A Flask web application that provides a user interface for:
- Uploading PDF files
- Viewing before/after de-identification
- Displaying analysis results
"""

import os
import json
import base64
import tempfile
import logging
from pathlib import Path
from datetime import datetime
from flask import Flask, render_template, request, jsonify, send_file, url_for
from werkzeug.utils import secure_filename
import fitz  # PyMuPDF
from PIL import Image, ImageDraw, ImageFont
import io
import re
import cv2
import numpy as np

# Import functions from the main pipeline
from hipaa_safe_med_pipeline import (
    strip_pdf_metadata,
    extract_text_with_pymupdf,
    presidio_deidentify,
    analyze_text_with_openai,
    chunk_text,
    store_analysis_securely
)

# Import advanced redaction
try:
    from advanced_redaction import redact_medical_image
    ADVANCED_REDACTION_AVAILABLE = True
except ImportError:
    ADVANCED_REDACTION_AVAILABLE = False
    logger.warning("Advanced redaction not available, using basic redaction")

# Configure Flask app
app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['RESULTS_FOLDER'] = 'web_results'

# Create necessary directories
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs(app.config['RESULTS_FOLDER'], exist_ok=True)
os.makedirs('static', exist_ok=True)
os.makedirs('templates', exist_ok=True)

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Supported file types
ALLOWED_EXTENSIONS = {'pdf', 'png', 'jpg', 'jpeg', 'gif', 'bmp', 'tiff'}

def allowed_file(filename):
    """Check if file extension is allowed"""
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def is_image_file(filename):
    """Check if file is an image (not PDF)"""
    ext = filename.rsplit('.', 1)[1].lower()
    return ext in {'png', 'jpg', 'jpeg', 'gif', 'bmp', 'tiff'}

def is_pdf_file(filename):
    """Check if file is a PDF"""
    return filename.rsplit('.', 1)[1].lower() == 'pdf'

def detect_and_redact_phi_in_image(image):
    """
    Detect and redact PHI in image using advanced redaction techniques.
    
    Args:
        image: PIL Image object
        
    Returns:
        PIL Image with PHI redacted
    """
    try:
        if ADVANCED_REDACTION_AVAILABLE:
            # Use advanced redaction module
            return redact_medical_image(image)
        else:
            # Fallback to basic redaction
            return redact_common_phi_areas(image)
            
    except Exception as e:
        logger.error(f"Error in image redaction: {e}")
        return redact_common_phi_areas(image)

def redact_common_phi_areas(image):
    """
    Redact common areas where PHI typically appears in medical images.
    
    Args:
        image: PIL Image object
        
    Returns:
        PIL Image with common PHI areas redacted
    """
    try:
        # Create a copy for redaction
        redacted_img = image.copy()
        draw = ImageDraw.Draw(redacted_img)
        
        # Get image dimensions
        width, height = image.size
        
        # Define common areas where PHI appears (top-left corner, top-right, etc.)
        redaction_areas = [
            # Top-left corner (common for patient info) - expanded
            (10, 10, width//2, height//3),
            # Top header area - covers most of the top
            (10, 10, width-10, height//5),
            # Top-right corner - expanded for patient info
            (width//2, 10, width-10, height//4),
            # Right side patient info area
            (width*3//5, 10, width-10, height//4),
            # Bottom-left corner
            (10, height*5//6, width//3, height-10),
            # Bottom-right corner
            (width*2//3, height*5//6, width-10, height-10),
        ]
        
        # Redact each area with black rectangles
        for area in redaction_areas:
            draw.rectangle(area, fill='black')
            
        return redacted_img
        
    except Exception as e:
        logger.error(f"Error in basic redaction: {e}")
        return image

def pdf_to_images(pdf_path, max_pages=3, redact_phi=True):
    """Convert PDF pages to base64 images with optional PHI redaction"""
    try:
        doc = fitz.open(pdf_path)
        images = []
        
        for page_num in range(min(len(doc), max_pages)):
            page = doc.load_page(page_num)
            mat = fitz.Matrix(2, 2)  # Scale for better quality
            pix = page.get_pixmap(matrix=mat)
            
            # Convert to PIL Image
            img_data = pix.tobytes("png")
            img = Image.open(io.BytesIO(img_data))
            
            # Redact PHI if requested
            if redact_phi:
                img = detect_and_redact_phi_in_image(img)
            
            # Convert to base64
            buffer = io.BytesIO()
            img.save(buffer, format='PNG')
            img_base64 = base64.b64encode(buffer.getvalue()).decode('utf-8')
            
            images.append({
                'page': page_num + 1,
                'data': f"data:image/png;base64,{img_base64}"
            })
        
        doc.close()
        return images
    except Exception as e:
        logger.error(f"Error converting PDF to images: {e}")
        return []

def extract_text_safely(pdf_path):
    """Extract text from PDF with error handling"""
    try:
        return extract_text_with_pymupdf(pdf_path)
    except Exception as e:
        logger.error(f"Error extracting text: {e}")
        return "Error extracting text from PDF"

def process_image_file(image_path):
    """
    Process an image file through the de-identification pipeline.
    
    Args:
        image_path: Path to the image file
        
    Returns:
        dict: Processing results with original and de-identified images
    """
    try:
        # Load the original image
        with Image.open(image_path) as img:
            # Convert to RGB if necessary
            if img.mode != 'RGB':
                img = img.convert('RGB')
            
            # Convert to base64 for display
            img_buffer = io.BytesIO()
            img.save(img_buffer, format='PNG')
            img_buffer.seek(0)
            original_b64 = base64.b64encode(img_buffer.getvalue()).decode('utf-8')
            original_data = f"data:image/png;base64,{original_b64}"
            
            # Apply de-identification
            deidentified_img = detect_and_redact_phi_in_image(img)
            
            # Convert de-identified image to base64
            deidentified_buffer = io.BytesIO()
            deidentified_img.save(deidentified_buffer, format='PNG')
            deidentified_buffer.seek(0)
            deidentified_b64 = base64.b64encode(deidentified_buffer.getvalue()).decode('utf-8')
            deidentified_data = f"data:image/png;base64,{deidentified_b64}"
            
            return {
                'original_images': [{'page': 1, 'data': original_data}],
                'deidentified_images': [{'page': 1, 'data': deidentified_data}],
                'original_text': 'Image file - no text content',
                'deidentified_text': 'Image file - no text content'
            }
            
    except Exception as e:
        logger.error(f"Error processing image file: {e}")
        raise

@app.route('/')
def index():
    """Main page"""
    return render_template('index.html')

@app.route('/upload', methods=['POST'])
def upload_file():
    """Handle file upload and processing"""
    try:
        if 'file' not in request.files:
            return jsonify({'error': 'No file provided'}), 400
        
        file = request.files['file']
        if file.filename == '':
            return jsonify({'error': 'No file selected'}), 400
        
        if not allowed_file(file.filename):
            return jsonify({'error': 'Only PDF and image files are allowed'}), 400
        
        # Save uploaded file
        filename = secure_filename(file.filename)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        original_filename = f"original_{timestamp}_{filename}"
        original_path = os.path.join(app.config['UPLOAD_FOLDER'], original_filename)
        file.save(original_path)
        
        # Create temporary directory for processing
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            
            if is_pdf_file(filename):
                # Strip metadata for PDF
                deidentified_pdf_path = temp_path / "deidentified.pdf"
                strip_pdf_metadata(original_path, str(deidentified_pdf_path))
                
                # Extract text from original
                original_text = extract_text_safely(original_path)
                
                # Extract text from deidentified
                deidentified_text = extract_text_safely(str(deidentified_pdf_path))
                
                # De-identify text using Presidio
                deidentified_text_final = presidio_deidentify(deidentified_text)
                
                # Convert PDFs to images with different redaction settings
                original_images = pdf_to_images(original_path, redact_phi=False)
                deidentified_images = pdf_to_images(str(deidentified_pdf_path), redact_phi=True)
                
                # Prepare response
                result = {
                    'original_text': original_text,
                    'deidentified_text': deidentified_text_final,
                    'original_images': original_images,
                    'deidentified_images': deidentified_images,
                    'filename': filename,
                    'timestamp': timestamp
                }
                
            elif is_image_file(filename):
                # Process image file
                result = process_image_file(original_path)
                result['filename'] = filename
                result['timestamp'] = timestamp
                
            else:
                return jsonify({'error': 'Unsupported file type'}), 400

            return jsonify(result)
    
    except Exception as e:
        logger.error(f"Error processing file: {e}")
        return jsonify({'error': f'Error processing file: {str(e)}'}), 500

@app.route('/analyze', methods=['POST'])
def analyze_text():
    """Analyze de-identified text with LLM"""
    try:
        data = request.get_json()
        deidentified_text = data.get('text', '')
        
        if not deidentified_text.strip():
            return jsonify({'error': 'No text to analyze'}), 400
        
        # Chunk text for LLM
        text_chunks = chunk_text(deidentified_text)
        
        # Analyze each chunk
        findings = []
        for i, chunk in enumerate(text_chunks):
            if chunk.strip():
                try:
                    result = analyze_text_with_openai(chunk)
                    findings.append(f"Chunk {i+1}: {result}")
                except Exception as e:
                    findings.append(f"Chunk {i+1}: Analysis failed - {str(e)}")
        
        # Save results
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        result_data = {
            'kind': 'pdf',
            'timestamp': timestamp,
            'findings': findings,
            'input_count': 1
        }
        
        filename = f"analysis_web_{timestamp}.json"
        result_path = os.path.join(app.config['RESULTS_FOLDER'], filename)
        
        with open(result_path, 'w') as f:
            json.dump(result_data, f, indent=2)
        
        return jsonify({
            'findings': findings,
            'result_file': filename
        })
    
    except Exception as e:
        logger.error(f"Error analyzing text: {e}")
        return jsonify({'error': f'Error analyzing text: {str(e)}'}), 500

@app.route('/download/<filename>')
def download_result(filename):
    """Download analysis result file"""
    try:
        return send_file(
            os.path.join(app.config['RESULTS_FOLDER'], filename),
            as_attachment=True
        )
    except Exception as e:
        return jsonify({'error': f'File not found: {str(e)}'}), 404

if __name__ == '__main__':
    print("Starting HIPAA-Safe Medical Analysis Web Interface...")
    print("Open your browser and go to: http://localhost:8080")
    app.run(debug=True, host='0.0.0.0', port=8080) 