#!/usr/bin/env python3
"""
Test script to demonstrate improved redaction capabilities.
"""

import os
from PIL import Image
from advanced_redaction import redact_medical_image

def test_redaction():
    """Test the redaction capabilities"""
    print("Testing Advanced Medical Image Redaction")
    print("=" * 50)
    
    # Check if we have test files
    test_files = [
        "test_files/sample.pdf",
        "uploads/original_20250808_111756_sample_x-ray_pdf.pdf"
    ]
    
    for test_file in test_files:
        if os.path.exists(test_file):
            print(f"\nTesting redaction on: {test_file}")
            
            try:
                # Convert PDF to image (simplified)
                import fitz
                doc = fitz.open(test_file)
                page = doc.load_page(0)
                pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))
                
                # Convert to PIL Image
                img_data = pix.tobytes("png")
                img = Image.open(io.BytesIO(img_data))
                
                print(f"Original image size: {img.size}")
                
                # Apply redaction
                redacted_img = redact_medical_image(img)
                
                print(f"Redacted image size: {redacted_img.size}")
                print("✅ Redaction completed successfully")
                
                # Save redacted image for inspection
                output_path = f"redacted_{os.path.basename(test_file)}.png"
                redacted_img.save(output_path)
                print(f"Redacted image saved to: {output_path}")
                
                doc.close()
                
            except Exception as e:
                print(f"❌ Error processing {test_file}: {e}")
        else:
            print(f"⚠️  Test file not found: {test_file}")
    
    print("\n" + "=" * 50)
    print("Redaction test completed!")
    print("\nTo see the results:")
    print("1. Check the generated PNG files")
    print("2. Upload a PDF to the web interface at http://localhost:8080")
    print("3. Compare the original vs de-identified images")

if __name__ == "__main__":
    import io
    test_redaction() 