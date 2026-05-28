import cv2
import easyocr
import re
import numpy as np

class ANPRDetector:
    """
    Automatic Number Plate Recognition (ANPR) module using EasyOCR.
    """
    def __init__(self):
        print("Loading EasyOCR for ANPR (this might take a few seconds)...")
        # Initialize EasyOCR reader for English language
        self.reader = easyocr.Reader(['en'])

    def clean_text(self, text):
        """
        Removes all special characters and spaces, keeping only uppercase alphanumeric.
        """
        cleaned = re.sub(r'[^A-Z0-9]', '', text.upper())
        return cleaned

    def extract_number_plate(self, image, bbox):
        """
        Takes the full image and the bounding box of the violating vehicle.
        Crops the vehicle, focuses on its lower half, and extracts text.
        Returns the recognized number plate string, or "PENDING" if none found.
        """
        x1, y1, x2, y2 = map(int, bbox)
        
        # Ensure coordinates are within image bounds
        h, w = image.shape[:2]
        x1, y1 = max(0, x1), max(0, y1)
        x2, y2 = min(w, x2), min(h, y2)
        
        # Crop the full vehicle
        vehicle_crop = image[y1:y2, x1:x2]
        
        if vehicle_crop.size == 0:
            return "PENDING"
            
        # Focus on the bottom 60% of the vehicle where the plate usually is
        vh, vw = vehicle_crop.shape[:2]
        start_y = int(vh * 0.4)
        bottom_half = vehicle_crop[start_y:vh, :]
        
        if bottom_half.size == 0:
            return "PENDING"
            
        # Convert to grayscale to improve OCR accuracy
        gray = cv2.cvtColor(bottom_half, cv2.COLOR_BGR2GRAY)
        
        # Run EasyOCR
        results = self.reader.readtext(gray)
        
        if not results:
            # Fallback: Try running on the whole vehicle crop
            gray_full = cv2.cvtColor(vehicle_crop, cv2.COLOR_BGR2GRAY)
            results = self.reader.readtext(gray_full)
            if not results:
                return "PENDING"
            
        # Iterate over detected text blocks to find the best license plate candidate
        best_text = ""
        max_alnum_count = 0
        
        for (coord, text, prob) in results:
            cleaned = self.clean_text(text)
            # Valid license plates usually have at least 4 alphanumeric characters (e.g. MP09)
            # We take the one with the most characters as it's likely the full plate.
            if len(cleaned) > max_alnum_count and len(cleaned) >= 4:
                best_text = cleaned
                max_alnum_count = len(cleaned)
                
        # If no string with >= 4 chars was found, just take the first detected text
        if not best_text and len(results) > 0:
            best_text = self.clean_text(results[0][1])
            
        return best_text if best_text else "PENDING"
