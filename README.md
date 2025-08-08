# HIPAA-Safe Medical Analysis Pipeline

A comprehensive Python pipeline for de-identifying medical images and documents while maintaining HIPAA compliance. This tool can process DICOM X-rays, PDFs, and various image formats to remove Protected Health Information (PHI) before analysis.

## 🔒 Features

### **Multi-Format Support**
- **DICOM files** (.dcm) - X-ray images with metadata
- **PDF documents** - Medical reports and scanned documents
- **Image files** - PNG, JPG, JPEG, GIF, BMP, TIFF
- **Web interface** - User-friendly upload and comparison tool

### **Advanced De-identification**
- **Targeted PHI redaction** - Preserves medical image quality
- **OCR-based detection** - Finds burned-in text in images
- **Pattern matching** - Identifies patient names, ages, DOBs, IDs
- **Multi-layer redaction** - Comprehensive coverage strategy

### **HIPAA Compliance**
- **No PHI sent to external APIs** - All de-identification happens locally
- **Secure processing** - Temporary files only, no persistence
- **Audit trail** - JSON output for record keeping
- **Configurable storage** - Easy to swap for encrypted storage

## 🚀 Quick Start

### Prerequisites

```bash
# Install Python 3.8+
python3 --version

# Install Tesseract OCR (optional but recommended)
# macOS
brew install tesseract

# Ubuntu/Debian
sudo apt-get install tesseract-ocr

# Windows
# Download from: https://github.com/UB-Mannheim/tesseract/wiki
```

### Installation

```bash
# Clone the repository
git clone https://github.com/rish-balaji/med-docuument-classifier.git
cd med-docuument-classifier

# Install dependencies
pip install -r requirements.txt

# Set up environment variables
export OPENAI_API_KEY="your-api-key-here"  # Optional for AI analysis
```

### Usage

#### **Web Interface (Recommended)**
```bash
# Start the web server
python3 web_interface.py

# Open browser to: http://localhost:8080
# Upload any medical image or PDF
# See before/after de-identification comparison
```

#### **Command Line**
```bash
# Process a PDF file
python3 hipaa_safe_med_pipeline.py test_files/sample.pdf --outdir results

# Process a DICOM file
python3 hipaa_safe_med_pipeline.py test_files/sample.dcm --outdir results

# Use default runner (no arguments needed)
python3 hipaa_safe_med_pipeline_default.py
```

## 📁 Project Structure

```
med-docuument-classifier/
├── hipaa_safe_med_pipeline.py          # Core pipeline functions
├── hipaa_safe_med_pipeline_default.py  # Default runner
├── web_interface.py                     # Flask web application
├── advanced_redaction.py               # Image redaction module
├── requirements.txt                     # Python dependencies
├── templates/                          # Web interface templates
│   └── index.html
├── test_files/                         # Test files directory
│   ├── sample.pdf
│   └── README.md
├── uploads/                            # Uploaded files (auto-created)
├── web_results/                        # Analysis results (auto-created)
└── README.md
```

## 🔧 Configuration

### Environment Variables
```bash
# Required for AI analysis (optional)
export OPENAI_API_KEY="your-openai-api-key"

# Optional defaults
export DEFAULT_INPUT_PATH="test_files/sample.pdf"
export DEFAULT_OUTDIR="./analysis_out"
```

### Supported File Types
- **PDF**: Medical reports, scanned documents
- **DICOM**: X-ray images (.dcm)
- **Images**: PNG, JPG, JPEG, GIF, BMP, TIFF

## 🎯 How It Works

### **1. File Processing**
```python
# PDF Processing
- Strip metadata using pikepdf
- Extract text with PyMuPDF
- Apply OCR if needed (pytesseract)
- De-identify text with Presidio

# Image Processing
- Load with PIL
- Apply targeted redaction
- Convert to base64 for web display
```

### **2. PHI Detection**
```python
# Pattern-based detection
- Patient names: "Name: John Smith"
- Ages: "Age: 78"
- DOBs: "DOB: 05/12/42"
- IDs: "Patient ID: A12345"
- Dates: "2018 Oct 23"
- Times: "14:23:53"
```

### **3. Redaction Strategy**
```python
# Multi-layer approach
1. OCR-based detection (if Tesseract available)
2. Common area redaction (top-left, top-right)
3. Pattern-based redaction (targeted areas)
4. Fallback to basic redaction
```

## 🛡️ Security Features

### **HIPAA Compliance**
- ✅ **Local processing** - No PHI sent to external services
- ✅ **Temporary files** - No persistent storage of PHI
- ✅ **De-identification first** - PHI removed before any API calls
- ✅ **Audit logging** - JSON output for compliance records

### **Data Protection**
- **No hardcoded API keys** - Environment variables only
- **Secure file handling** - Temporary directories only
- **Configurable storage** - Easy to swap for encrypted storage
- **No PHI persistence** - All sensitive data removed

## 📊 Output Format

### **Analysis Results (JSON)**
```json
{
  "kind": "pdf",
  "timestamp": "20250808_143022",
  "findings": [
    "Chunk 1: Analysis result from LLM",
    "Chunk 2: Additional findings..."
  ],
  "input_count": 1
}
```

### **Web Interface**
- **Before/after comparison** - Visual de-identification results
- **Text comparison** - Original vs de-identified text
- **AI analysis** - LLM analysis of de-identified content
- **Download results** - JSON export functionality

## 🔍 Testing

### **Test Files**
```bash
# Test with sample PDF
python3 hipaa_safe_med_pipeline.py test_files/sample.pdf

# Test redaction module
python3 test_redaction.py

# Test web interface
python3 web_interface.py
# Then visit: http://localhost:8080
```

### **Expected Results**
- ✅ **PHI redacted** - All patient information removed
- ✅ **Image quality preserved** - Medical diagnostic value maintained
- ✅ **JSON output** - Analysis results saved locally
- ✅ **No errors** - Clean processing pipeline

## 🤝 Contributing

1. **Fork the repository**
2. **Create a feature branch** (`git checkout -b feature/amazing-feature`)
3. **Commit your changes** (`git commit -m 'Add amazing feature'`)
4. **Push to the branch** (`git push origin feature/amazing-feature`)
5. **Open a Pull Request**

## 📝 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## ⚠️ Important Notes

### **HIPAA Compliance**
- This tool is for **triage/QA and next-step suggestions only**
- **Do not use for medical diagnosis**
- **Always verify results with qualified medical professionals**
- **Ensure compliance with your organization's HIPAA policies**

### **API Usage**
- OpenAI API is **optional** - for AI analysis only
- **No PHI is sent to external APIs** - all de-identification happens locally
- **Consider using Azure OpenAI or other BAA-covered services** for production use

### **System Requirements**
- **Python 3.8+** required
- **Tesseract OCR** recommended for better text detection
- **16MB+ RAM** recommended for large files
- **Modern web browser** for web interface

## 🆘 Troubleshooting

### **Common Issues**

**"tesseract is not installed"**
```bash
# Install Tesseract OCR
# macOS: brew install tesseract
# Ubuntu: sudo apt-get install tesseract-ocr
```

**"OPENAI_API_KEY not set"**
```bash
# Set environment variable
export OPENAI_API_KEY="your-api-key"
# Or skip AI analysis - tool works without it
```

**"Port 8080 is in use"**
```bash
# Change port in web_interface.py
app.run(debug=True, host='0.0.0.0', port=8081)
```

**"File too large"**
```bash
# Increase max file size in web_interface.py
app.config['MAX_CONTENT_LENGTH'] = 32 * 1024 * 1024  # 32MB
```

## 📞 Support

For questions or issues:
1. **Check the troubleshooting section above**
2. **Review the code comments** for implementation details
3. **Open an issue** on GitHub with detailed information
4. **Ensure HIPAA compliance** with your organization's policies

---

**Built with ❤️ for medical data privacy and HIPAA compliance** 