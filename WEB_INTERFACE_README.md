# Web Interface for HIPAA-Safe Medical Analysis Pipeline

A beautiful, interactive web interface for uploading PDF files and viewing before/after de-identification results.

## Features

- **📄 PDF Upload**: Drag & drop or click to upload PDF files
- **🔍 Text Comparison**: Side-by-side view of original vs de-identified text
- **📊 PDF Images**: Visual comparison of PDF pages before/after de-identification
- **🤖 AI Analysis**: Get LLM analysis of de-identified content
- **💾 Download Results**: Download analysis results as JSON files
- **🔒 HIPAA Safe**: All processing happens locally, no PHI sent to external APIs

## Quick Start

1. **Start the web interface**:
   ```bash
   python3 web_interface.py
   ```

2. **Open your browser** and go to:
   ```
   http://localhost:8080
   ```

3. **Upload a PDF file** and see the magic happen!

## How to Use

### 1. Upload PDF
- Drag and drop a PDF file onto the upload area
- Or click "Choose File" to browse and select a file
- Click "Process PDF" to start the analysis

### 2. View Results
The interface has three tabs:

#### 📝 Text Comparison Tab
- **Left side**: Original text extracted from PDF
- **Right side**: De-identified text with PHI removed
- Shows exactly what was redacted and how

#### 📄 PDF Images Tab
- **Left side**: Original PDF pages as images
- **Right side**: De-identified PDF pages as images
- Visual comparison of the documents

#### 🤖 AI Analysis Tab
- Click "Analyze with AI" to send de-identified text to LLM
- View analysis results with insights and recommendations
- Download results as JSON file

## What You'll See

### De-identification Examples
```
Original: "Patient Name: John Smith"
De-identified: "Patient Name: <PERSON>"

Original: "Phone: 555-123-4567"
De-identified: "Phone: <PHONE_NUMBER>"

Original: "Email: john.smith@email.com"
De-identified: "Email: <EMAIL_ADDRESS>"
```

### AI Analysis Results
- Potential inconsistencies in medical documentation
- Missing data points that need verification
- Medication and lab result red flags
- Recommended follow-up actions
- Quality assurance suggestions

## Security Features

- **Local Processing**: All file processing happens on your machine
- **No PHI Persistence**: Original files are not stored permanently
- **Secure De-identification**: Uses Microsoft Presidio for advanced PII detection
- **HIPAA Compliant**: Only de-identified content sent to external APIs
- **Temporary Storage**: Files processed in secure temporary directories

## File Structure

```
.
├── web_interface.py              # Flask web application
├── templates/
│   └── index.html               # Main web interface
├── uploads/                     # Temporary upload storage
├── web_results/                 # Analysis result files
└── static/                      # Static assets (if needed)
```

## Troubleshooting

### Port Issues
If you get "Address already in use" error:
- The default port 8080 might be in use
- Edit `web_interface.py` and change the port number
- Or kill the process using the port

### File Upload Issues
- Ensure the PDF file is not corrupted
- Check file size (max 16MB)
- Verify the file is actually a PDF

### Analysis Issues
- Make sure `OPENAI_API_KEY` environment variable is set
- Check your internet connection for API calls
- Verify the PDF contains extractable text

## Technical Details

### Dependencies
- Flask: Web framework
- PyMuPDF: PDF text extraction and image conversion
- Presidio: Advanced text de-identification
- PIL: Image processing
- OpenAI API: LLM analysis

### Processing Pipeline
1. **Upload**: PDF file uploaded to server
2. **Metadata Stripping**: Remove PDF metadata using pikepdf
3. **Text Extraction**: Extract text using PyMuPDF
4. **De-identification**: Remove PHI using Microsoft Presidio
5. **Image Conversion**: Convert PDF pages to base64 images
6. **Analysis**: Send de-identified text to OpenAI API
7. **Results**: Display and allow download of results

## Browser Compatibility

- ✅ Chrome/Chromium
- ✅ Firefox
- ✅ Safari
- ✅ Edge
- ✅ Mobile browsers (responsive design)

## Development

To modify the web interface:

1. **Edit templates/index.html** for UI changes
2. **Edit web_interface.py** for backend logic
3. **Restart the server** to see changes

The interface uses modern CSS Grid and Flexbox for responsive design, with smooth animations and intuitive user experience.

## License

This web interface is part of the HIPAA-Safe Medical Analysis Pipeline project. 
Use responsibly and ensure compliance with local regulations. 