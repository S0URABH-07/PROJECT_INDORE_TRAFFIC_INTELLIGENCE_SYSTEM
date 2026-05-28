import cv2
import os
from datetime import datetime

class EvidenceManager:
    """
    Handles capturing and saving screenshots of violations.
    Manages the 'Violations' directory structure.
    """
    def __init__(self, base_dir="Violations"):
        # The base_dir should be relative to the project root
        self.base_dir = base_dir
        self.setup_directories()

    def setup_directories(self):
        """Creates the necessary folder structure for storing evidence."""
        categories = ["Wrong_Side", "Illegal_Parking", "Triple_Riding", "Zebra_Crossing"]
        
        if not os.path.exists(self.base_dir):
            os.makedirs(self.base_dir)
            
        for category in categories:
            path = os.path.join(self.base_dir, category)
            if not os.path.exists(path):
                os.makedirs(path)

    def _get_category_folder(self, violation_type):
        """Maps generic violation types to specific folder names."""
        v_type = violation_type.upper()
        if "WRONG SIDE" in v_type:
            return "Wrong_Side"
        elif "NO PARKING" in v_type or "ILLEGAL PARKING" in v_type:
            return "Illegal_Parking"
        elif "TRIPLE RIDING" in v_type:
            return "Triple_Riding"
        elif "ZEBRA CROSS" in v_type:
            return "Zebra_Crossing"
        return "Unknown"

    def capture_evidence(self, frame, violation_type, tracker_id):
        """
        Saves the given frame as an image file.
        Returns the relative path to the saved image.
        """
        folder_name = self._get_category_folder(violation_type)
        
        # If folder doesn't exist (e.g. Unknown), create it
        save_dir = os.path.join(self.base_dir, folder_name)
        if not os.path.exists(save_dir):
            os.makedirs(save_dir)
            
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{timestamp}_ID{tracker_id}_{folder_name}.jpg"
        filepath = os.path.join(save_dir, filename)
        
        # Save the image using OpenCV
        cv2.imwrite(filepath, frame)
        print(f"Captured Evidence: {filepath}")
        
        return filepath
