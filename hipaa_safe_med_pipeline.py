#!/usr/bin/env python3
"""
HIPAA-Safe Medical Analysis Pipeline

This module provides functions to de-identify DICOM X-rays and medical PDFs,
then send only de-identified content to an LLM for review (no diagnosis).
Results are saved to local JSON files.

WARNING: This is for triage/QA and next-step suggestions only.
Do not use for medical diagnosis.
"""

import os
import json
import base64
import tempfile
import logging
from pathlib import Path
from typing import List, Literal, Optional, Dict, Any
from dataclasses import dataclass
import argparse

import pydicom
from pydicom.dataset import FileDataset
from PIL import Image
import numpy as np
import requests
from dotenv import load_dotenv

try:
    import fitz  # PyMuPDF
    import pikepdf
    import pytesseract
    from PIL import Image as PILImage
    import io
except ImportError as e:
    print(f"Warning: Some dependencies not available: {e}")
    print("Install with: pip install -r requirements.txt")

try:
    from presidio_analyzer import AnalyzerEngine
    from presidio_anonymizer import AnonymizerEngine
    PRESIDIO_AVAILABLE = True
except ImportError:
    PRESIDIO_AVAILABLE = False
    print("Warning: Presidio not available. Using regex fallback for text de-identification.")

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

@dataclass
class AnalysisResult:
    """Result of medical file analysis"""
    kind: Literal["dicom", "pdf"]
    inputs: List[str]  # De-identified input files
    findings: List[str]  # LLM analysis results

# Common PHI tags to remove from DICOM
PHI_DICOM_TAGS = [
    'PatientName', 'PatientID', 'PatientBirthDate', 'PatientSex',
    'PatientAge', 'PatientWeight', 'PatientAddress', 'PatientTelephoneNumbers',
    'InstitutionName', 'InstitutionAddress', 'ReferringPhysicianName',
    'PerformingPhysicianName', 'OperatorsName', 'StudyDate', 'SeriesDate',
    'AcquisitionDate', 'ContentDate', 'StudyTime', 'SeriesTime',
    'AcquisitionTime', 'ContentTime', 'AccessionNumber', 'StudyID',
    'SeriesNumber', 'InstanceNumber', 'SOPInstanceUID'
]

def load_and_deidentify_dicom(path: str) -> FileDataset:
    """
    Load DICOM file and remove PHI tags.
    
    Args:
        path: Path to DICOM file
        
    Returns:
        De-identified DICOM dataset
    """
    logger.info(f"Loading and de-identifying DICOM: {path}")
    
    # Load DICOM file
    ds = pydicom.dcmread(path)
    
    # Remove PHI tags
    for tag in PHI_DICOM_TAGS:
        if hasattr(ds, tag):
            delattr(ds, tag)
    
    # Remove private tags
    private_tags = [elem.tag for elem in ds if elem.tag.is_private]
    for tag in private_tags:
        del ds[tag]
    
    # Generate new SOPInstanceUID
    ds.SOPInstanceUID = pydicom.uid.generate_uid()
    
    logger.info("DICOM de-identification completed")
    return ds

def dicom_to_png_b64(ds: FileDataset) -> str:
    """
    Convert DICOM pixel data to PNG base64 string.
    
    Args:
        ds: DICOM dataset
        
    Returns:
        Base64 encoded PNG string
    """
    logger.info("Converting DICOM to PNG base64")
    
    # Get pixel data
    pixel_array = ds.pixel_array
    
    # Normalize to 8-bit if needed
    if pixel_array.dtype != np.uint8:
        if pixel_array.max() > 255:
            # Scale to 0-255 range
            pixel_array = ((pixel_array - pixel_array.min()) / 
                          (pixel_array.max() - pixel_array.min()) * 255).astype(np.uint8)
        else:
            pixel_array = pixel_array.astype(np.uint8)
    
    # Convert to PIL Image
    image = Image.fromarray(pixel_array)
    
    # Convert to PNG base64
    buffer = io.BytesIO()
    image.save(buffer, format='PNG')
    png_data = buffer.getvalue()
    base64_string = base64.b64encode(png_data).decode('utf-8')
    
    logger.info("DICOM converted to PNG base64")
    return base64_string

def strip_pdf_metadata(input_path: str, output_path: str) -> None:
    """
    Strip PDF metadata using pikepdf.
    
    Args:
        input_path: Input PDF path
        output_path: Output PDF path
    """
    logger.info(f"Stripping PDF metadata: {input_path}")
    
    with pikepdf.open(input_path) as pdf:
        # Remove document info
        if hasattr(pdf, 'docinfo'):
            # Clear all document info
            for key in list(pdf.docinfo.keys()):
                del pdf.docinfo[key]
        
        # Remove XMP metadata
        if hasattr(pdf, 'metadata'):
            # Clear all metadata
            for key in list(pdf.metadata.keys()):
                del pdf.metadata[key]
        
        # Save de-identified PDF
        pdf.save(output_path)
    
    logger.info("PDF metadata stripped")

def extract_text_with_pymupdf(pdf_path: str) -> str:
    """
    Extract text from PDF using PyMuPDF.
    
    Args:
        pdf_path: Path to PDF file
        
    Returns:
        Extracted text
    """
    logger.info(f"Extracting text with PyMuPDF: {pdf_path}")
    
    text = ""
    try:
        doc = fitz.open(pdf_path)
        for page in doc:
            text += page.get_text()
        doc.close()
    except Exception as e:
        logger.warning(f"PyMuPDF extraction failed: {e}")
        return ""
    
    logger.info(f"Extracted {len(text)} characters")
    return text.strip()

def ocr_pdf_to_text(pdf_path: str, dpi: int = 300) -> str:
    """
    Extract text from PDF using OCR.
    
    Args:
        pdf_path: Path to PDF file
        dpi: DPI for image conversion
        
    Returns:
        Extracted text
    """
    logger.info(f"Extracting text with OCR: {pdf_path}")
    
    try:
        doc = fitz.open(pdf_path)
        text = ""
        
        for page_num in range(len(doc)):
            page = doc.load_page(page_num)
            mat = fitz.Matrix(dpi/72, dpi/72)  # Scale for DPI
            pix = page.get_pixmap(matrix=mat)
            
            # Convert to PIL Image
            img_data = pix.tobytes("png")
            img = PILImage.open(io.BytesIO(img_data))
            
            # OCR
            page_text = pytesseract.image_to_string(img)
            text += page_text + "\n"
        
        doc.close()
        return text.strip()
    
    except Exception as e:
        logger.error(f"OCR extraction failed: {e}")
        return ""

def presidio_deidentify(text: str) -> str:
    """
    De-identify text using Microsoft Presidio or regex fallback.
    
    Args:
        text: Input text
        
    Returns:
        De-identified text
    """
    if not text.strip():
        return text
    
    if PRESIDIO_AVAILABLE:
        logger.info("Using Presidio for text de-identification")
        try:
            analyzer = AnalyzerEngine()
            anonymizer = AnonymizerEngine()
            
            # Analyze for PII
            analyzer_results = analyzer.analyze(text=text, language='en')
            
            # Anonymize
            anonymized_result = anonymizer.anonymize(text=text, analyzer_results=analyzer_results)
            return anonymized_result.text
            
        except Exception as e:
            logger.warning(f"Presidio failed, using regex fallback: {e}")
    
    # Regex fallback
    logger.info("Using regex fallback for text de-identification")
    import re
    
    # Common patterns for medical text
    patterns = [
        r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b',  # Email
        r'\b\d{3}[-.]?\d{3}[-.]?\d{4}\b',  # Phone
        r'\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b',  # Date
        r'\b[A-Z]{2}\d{6,}\b',  # Medical IDs
        r'\b\d{10,}\b',  # Long numeric IDs
    ]
    
    deidentified_text = text
    for pattern in patterns:
        deidentified_text = re.sub(pattern, '[REDACTED]', deidentified_text)
    
    return deidentified_text

def chunk_text(text: str, max_chars: int = 6000) -> List[str]:
    """
    Split text into chunks for LLM processing.
    
    Args:
        text: Input text
        max_chars: Maximum characters per chunk
        
    Returns:
        List of text chunks
    """
    if len(text) <= max_chars:
        return [text]
    
    chunks = []
    current_chunk = ""
    
    for sentence in text.split('.'):
        if len(current_chunk + sentence) > max_chars:
            if current_chunk:
                chunks.append(current_chunk.strip())
                current_chunk = sentence
            else:
                # Single sentence is too long, split by words
                words = sentence.split()
                for word in words:
                    if len(current_chunk + word) > max_chars:
                        if current_chunk:
                            chunks.append(current_chunk.strip())
                            current_chunk = word
                        else:
                            chunks.append(word)
                    else:
                        current_chunk += " " + word if current_chunk else word
        else:
            current_chunk += sentence + "."
    
    if current_chunk.strip():
        chunks.append(current_chunk.strip())
    
    return chunks

def analyze_image_with_openai(image_b64: str) -> str:
    """
    Analyze image using OpenAI Vision API.
    
    Args:
        image_b64: Base64 encoded PNG image
        
    Returns:
        Analysis results
    """
    api_key = os.getenv('OPENAI_API_KEY')
    if not api_key:
        raise ValueError("OPENAI_API_KEY environment variable not set")
    
    system_prompt = """You are a medical imaging assistant. Analyze the anonymized X-ray for notable observations and image quality issues (positioning, exposure, artifact). Do not diagnose. Provide potential issues to verify and recommended next steps or clarifying checks."""
    
    user_message = "Please review the attached anonymized X-ray image and summarize notable observations."
    
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }
    
    data = {
        "model": "gpt-4o-mini",
        "messages": [
            {"role": "system", "content": system_prompt},
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": user_message},
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:image/png;base64,{image_b64}"
                        }
                    }
                ]
            }
        ],
        "max_tokens": 1000,
        "timeout": 180
    }
    
    try:
        response = requests.post(
            "https://api.openai.com/v1/chat/completions",
            headers=headers,
            json=data,
            timeout=180
        )
        response.raise_for_status()
        
        result = response.json()
        return result['choices'][0]['message']['content']
        
    except Exception as e:
        logger.error(f"OpenAI API call failed: {e}")
        return f"Analysis failed: {str(e)}"

def analyze_text_with_openai(text_chunk: str) -> str:
    """
    Analyze text chunk using OpenAI API.
    
    Args:
        text_chunk: Text to analyze
        
    Returns:
        Analysis results
    """
    api_key = os.getenv('OPENAI_API_KEY')
    if not api_key:
        raise ValueError("OPENAI_API_KEY environment variable not set")
    
    system_prompt = """You are a clinical documentation QA assistant. Review de-identified clinical text for potential inconsistencies, missing data, medication/lab red flags, and follow-up needs. Do not provide diagnosis; propose clarifying questions and next steps."""
    
    user_message = f"Review the following de-identified clinical text. List potential issues to double-check and suggested next-step clarifications:\n\n{text_chunk}"
    
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }
    
    data = {
        "model": "gpt-4o-mini",
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message}
        ],
        "max_tokens": 1000,
        "timeout": 180
    }
    
    try:
        response = requests.post(
            "https://api.openai.com/v1/chat/completions",
            headers=headers,
            json=data,
            timeout=180
        )
        response.raise_for_status()
        
        result = response.json()
        return result['choices'][0]['message']['content']
        
    except Exception as e:
        logger.error(f"OpenAI API call failed: {e}")
        return f"Analysis failed: {str(e)}"

def analyze_dicom_file(dicom_path: str, workdir: Optional[str] = None) -> AnalysisResult:
    """
    Analyze DICOM file with de-identification.
    
    Args:
        dicom_path: Path to DICOM file
        workdir: Working directory for temporary files
        
    Returns:
        AnalysisResult
    """
    logger.info(f"Analyzing DICOM file: {dicom_path}")
    
    # Create working directory
    if workdir is None:
        workdir = tempfile.mkdtemp(prefix="hipaa_analysis_")
    
    workdir_path = Path(workdir)
    workdir_path.mkdir(exist_ok=True)
    
    try:
        # Load and de-identify DICOM
        ds = load_and_deidentify_dicom(dicom_path)
        
        # Convert to PNG base64
        image_b64 = dicom_to_png_b64(ds)
        
        # Analyze with OpenAI
        findings = analyze_image_with_openai(image_b64)
        
        # Save de-identified DICOM
        deidentified_path = workdir_path / "deidentified.dcm"
        ds.save_as(str(deidentified_path))
        
        return AnalysisResult(
            kind="dicom",
            inputs=[str(deidentified_path)],
            findings=[findings]
        )
        
    except Exception as e:
        logger.error(f"DICOM analysis failed: {e}")
        raise

def analyze_pdf_file(pdf_path: str, workdir: Optional[str] = None, force_ocr: bool = False) -> AnalysisResult:
    """
    Analyze PDF file with de-identification.
    
    Args:
        pdf_path: Path to PDF file
        workdir: Working directory for temporary files
        force_ocr: Force OCR instead of text extraction
        
    Returns:
        AnalysisResult
    """
    logger.info(f"Analyzing PDF file: {pdf_path}")
    
    # Create working directory
    if workdir is None:
        workdir = tempfile.mkdtemp(prefix="hipaa_analysis_")
    
    workdir_path = Path(workdir)
    workdir_path.mkdir(exist_ok=True)
    
    try:
        # Strip PDF metadata
        deidentified_pdf_path = workdir_path / "deidentified.pdf"
        strip_pdf_metadata(pdf_path, str(deidentified_pdf_path))
        
        # Extract text
        if force_ocr:
            text = ocr_pdf_to_text(str(deidentified_pdf_path))
        else:
            text = extract_text_with_pymupdf(str(deidentified_pdf_path))
            if not text.strip():
                logger.info("No text found, falling back to OCR")
                text = ocr_pdf_to_text(str(deidentified_pdf_path))
        
        # De-identify text
        deidentified_text = presidio_deidentify(text)
        
        # Chunk text for LLM
        text_chunks = chunk_text(deidentified_text)
        
        # Analyze each chunk
        findings = []
        for i, chunk in enumerate(text_chunks):
            if chunk.strip():
                logger.info(f"Analyzing text chunk {i+1}/{len(text_chunks)}")
                result = analyze_text_with_openai(chunk)
                findings.append(f"Chunk {i+1}: {result}")
        
        # Save de-identified text
        text_path = workdir_path / "deidentified_text.txt"
        with open(text_path, 'w') as f:
            f.write(deidentified_text)
        
        return AnalysisResult(
            kind="pdf",
            inputs=[str(deidentified_pdf_path), str(text_path)],
            findings=findings
        )
        
    except Exception as e:
        logger.error(f"PDF analysis failed: {e}")
        raise

def store_analysis_securely(result: AnalysisResult, output_dir: str) -> str:
    """
    Store analysis results securely.
    
    Args:
        result: AnalysisResult to store
        output_dir: Output directory
        
    Returns:
        Path to stored JSON file
    """
    output_path = Path(output_dir)
    output_path.mkdir(exist_ok=True)
    
    # Create timestamped filename
    import datetime
    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"analysis_{result.kind}_{timestamp}.json"
    json_path = output_path / filename
    
    # Prepare data for JSON (exclude actual file paths for security)
    json_data = {
        "kind": result.kind,
        "timestamp": timestamp,
        "findings": result.findings,
        "input_count": len(result.inputs)
    }
    
    # Save to JSON
    with open(json_path, 'w') as f:
        json.dump(json_data, f, indent=2)
    
    logger.info(f"Analysis results saved to: {json_path}")
    return str(json_path)

def main():
    """Main CLI function"""
    parser = argparse.ArgumentParser(description="HIPAA-Safe Medical Analysis Pipeline")
    parser.add_argument("file_path", help="Path to DICOM (.dcm) or PDF file")
    parser.add_argument("--outdir", default="./analysis_out", help="Output directory")
    parser.add_argument("--force-ocr", action="store_true", help="Force OCR for PDFs")
    
    args = parser.parse_args()
    
    file_path = Path(args.file_path)
    if not file_path.exists():
        print(f"Error: File not found: {file_path}")
        return 1
    
    # Check file type
    if file_path.suffix.lower() == '.dcm':
        result = analyze_dicom_file(str(file_path))
    elif file_path.suffix.lower() == '.pdf':
        result = analyze_pdf_file(str(file_path), force_ocr=args.force_ocr)
    else:
        print(f"Error: Unsupported file type: {file_path.suffix}")
        return 1
    
    # Store results
    output_path = store_analysis_securely(result, args.outdir)
    print(f"Analysis complete. Results saved to: {output_path}")
    
    return 0

if __name__ == "__main__":
    exit(main()) 