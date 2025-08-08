#!/usr/bin/env python3
"""
Advanced Redaction Module for Medical Images

This module provides sophisticated redaction capabilities for medical images
with burned-in text and overlays containing PHI.
"""

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import pytesseract
import re
import logging

logger = logging.getLogger(__name__)

class MedicalImageRedactor:
    """Advanced redactor for medical images with PHI overlays"""
    
    def __init__(self):
        self.phi_patterns = [
            # Patient information patterns
            r'Patient ID[:\s]*([A-Z0-9]+)',
            r'Patient Name[:\s]*([A-Za-z\s]+)',
            r'Patient DOB[:\s]*(\d{2}/\d{2}/\d{4})',
            r'Date Acquired[:\s]*(\d{2}/\d{2}/\d{4})',
            r'Time Acquired[:\s]*(\d{2}:\d{2}[AP]M)',
            
            # Age and DOB specific patterns
            r'Age[:\s]*(\d+)',
            r'DOB[:\s]*(\d{2}/\d{2}/\d{2,4})',
            r'Date of Birth[:\s]*(\d{2}/\d{2}/\d{2,4})',
            r'Birth[:\s]*(\d{2}/\d{2}/\d{2,4})',
            
            # General patterns
            r'(\d{2}/\d{2}/\d{4})',  # Date pattern
            r'(\d{2}:\d{2}[AP]M)',   # Time pattern
            r'([A-Z]\d{8,})',        # ID pattern
            r'([A-Za-z]+)',          # Name pattern
        ]
        
        # More targeted PHI areas - expanded patient info box
        self.common_phi_areas = [
            # Top-left corner - expanded patient info box to cover all PHI
            {'name': 'patient_info_box', 'coords': (0.01, 0.01, 0.50, 0.30)},
            # Top header area - where patient info often appears
            {'name': 'top_header', 'coords': (0.01, 0.01, 0.98, 0.20)},
            # Right side patient info area
            {'name': 'right_patient_info', 'coords': (0.60, 0.01, 0.98, 0.25)},
        ]
    
    def redact_image(self, image):
        """
        Redact PHI from medical image using multiple strategies.
        
        Args:
            image: PIL Image object
            
        Returns:
            PIL Image with PHI redacted
        """
        try:
            # Strategy 1: OCR-based redaction
            ocr_redacted = self._ocr_based_redaction(image)
            
            # Strategy 2: Common area redaction
            area_redacted = self._redact_common_areas(ocr_redacted)
            
            # Strategy 3: Pattern-based redaction
            final_redacted = self._pattern_based_redaction(area_redacted)
            
            return final_redacted
            
        except Exception as e:
            logger.error(f"Error in image redaction: {e}")
            # Fallback to basic redaction
            return self._basic_redaction(image)
    
    def _ocr_based_redaction(self, image):
        """Use OCR to detect and redact text containing PHI"""
        try:
            # Convert PIL to OpenCV format
            img_cv = cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR)
            gray = cv2.cvtColor(img_cv, cv2.COLOR_BGR2GRAY)
            
            # Use pytesseract for OCR
            text = pytesseract.image_to_string(gray)
            
            # Find PHI patterns in OCR text
            phi_found = False
            for pattern in self.phi_patterns:
                if re.search(pattern, text, re.IGNORECASE):
                    phi_found = True
                    break
            
            # If PHI found, redact common areas
            if phi_found:
                return self._redact_common_areas(image)
            
            return image
            
        except ImportError:
            logger.warning("pytesseract not available for OCR redaction")
            return image
        except Exception as e:
            logger.error(f"OCR redaction failed: {e}")
            return image
    
    def _redact_common_areas(self, image):
        """Redact common areas where PHI typically appears"""
        try:
            redacted_img = image.copy()
            draw = ImageDraw.Draw(redacted_img)
            
            width, height = image.size
            
            # Redact each common area
            for area in self.common_phi_areas:
                x1 = int(area['coords'][0] * width)
                y1 = int(area['coords'][1] * height)
                x2 = int(area['coords'][2] * width)
                y2 = int(area['coords'][3] * height)
                
                # Draw black rectangle over the area
                draw.rectangle([x1, y1, x2, y2], fill='black')
            
            return redacted_img
            
        except Exception as e:
            logger.error(f"Common area redaction failed: {e}")
            return image
    
    def _pattern_based_redaction(self, image):
        """Redact based on visual patterns common in medical images"""
        try:
            redacted_img = image.copy()
            draw = ImageDraw.Draw(redacted_img)
            
            width, height = image.size
            
            # More targeted redaction - expanded patient info area
            # Don't redact the entire header/footer to preserve X-ray quality
            targeted_redaction_areas = [
                # Expanded patient info box in top-left (where PHI typically appears)
                (int(width * 0.01), int(height * 0.01), 
                 int(width * 0.50), int(height * 0.30)),
                # Top header area - covers most of the top where patient info appears
                (int(width * 0.01), int(height * 0.01), 
                 int(width * 0.98), int(height * 0.20)),
                # Right side patient info area
                (int(width * 0.60), int(height * 0.01), 
                 int(width * 0.98), int(height * 0.25)),
            ]
            
            for area in targeted_redaction_areas:
                draw.rectangle(area, fill='black')
            
            return redacted_img
            
        except Exception as e:
            logger.error(f"Pattern-based redaction failed: {e}")
            return image
    
    def _basic_redaction(self, image):
        """Basic redaction as fallback - targeted to patient info only"""
        try:
            redacted_img = image.copy()
            draw = ImageDraw.Draw(redacted_img)
            
            width, height = image.size
            
            # Only redact the expanded patient info box area (top-left corner)
            patient_info_box = (
                int(width * 0.01),  # 1% from left
                int(height * 0.01), # 1% from top
                int(width * 0.50),  # 50% width
                int(height * 0.30)  # 30% height
            )
            
            # Also redact the top header area
            top_header = (
                int(width * 0.01),  # 1% from left
                int(height * 0.01), # 1% from top
                int(width * 0.98),  # 98% width
                int(height * 0.20)  # 20% height
            )
            
            # Redact right side patient info area
            right_patient_info = (
                int(width * 0.60),  # 60% from left
                int(height * 0.01), # 1% from top
                int(width * 0.98),  # 98% width
                int(height * 0.25)  # 25% height
            )
            
            # Redact all areas
            draw.rectangle(patient_info_box, fill='black')
            draw.rectangle(top_header, fill='black')
            draw.rectangle(right_patient_info, fill='black')
            
            return redacted_img
            
        except Exception as e:
            logger.error(f"Basic redaction failed: {e}")
            return image

def redact_medical_image(image):
    """
    Convenience function to redact PHI from medical images.
    
    Args:
        image: PIL Image object
        
    Returns:
        PIL Image with PHI redacted
    """
    redactor = MedicalImageRedactor()
    return redactor.redact_image(image) 