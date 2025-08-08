#!/usr/bin/env python3
"""
Default Runner for HIPAA-Safe Medical Analysis Pipeline

This script provides a no-args runner that uses environment variables
or sensible defaults for easy testing and deployment.
"""

import os
import sys
from pathlib import Path
from dotenv import load_dotenv

# Import functions from the main pipeline
from hipaa_safe_med_pipeline import (
    analyze_dicom_file,
    analyze_pdf_file,
    store_analysis_securely
)

# Load environment variables
load_dotenv()

def main():
    """Default runner with environment variable support"""
    
    # Get input path from environment or use default
    input_path = os.getenv('DEFAULT_INPUT_PATH', 'test_files/sample.pdf')
    
    # Get output directory from environment or use default
    output_dir = os.getenv('DEFAULT_OUTDIR', './analysis_out')
    
    # Check if CLI arguments were provided
    if len(sys.argv) > 1:
        # First argument is the file path
        input_path = sys.argv[1]
        
        # Check for --outdir argument
        if '--outdir' in sys.argv:
            try:
                outdir_index = sys.argv.index('--outdir')
                if outdir_index + 1 < len(sys.argv):
                    output_dir = sys.argv[outdir_index + 1]
            except ValueError:
                pass
    
    # Validate input file
    input_path = Path(input_path)
    if not input_path.exists():
        print(f"Error: Input file not found: {input_path}")
        print("Please provide a valid file path or set DEFAULT_INPUT_PATH environment variable")
        return 1
    
    # Check file type and analyze
    try:
        if input_path.suffix.lower() == '.dcm':
            print(f"Analyzing DICOM file: {input_path}")
            result = analyze_dicom_file(str(input_path))
        elif input_path.suffix.lower() == '.pdf':
            print(f"Analyzing PDF file: {input_path}")
            # Check if --force-ocr was specified
            force_ocr = '--force-ocr' in sys.argv
            result = analyze_pdf_file(str(input_path), force_ocr=force_ocr)
        else:
            print(f"Error: Unsupported file type: {input_path.suffix}")
            print("Supported formats: .dcm (DICOM), .pdf")
            return 1
        
        # Store results
        output_path = store_analysis_securely(result, output_dir)
        print(f"Analysis complete. Results saved to: {output_path}")
        
        return 0
        
    except Exception as e:
        print(f"Error during analysis: {e}")
        return 1

if __name__ == "__main__":
    exit(main()) 