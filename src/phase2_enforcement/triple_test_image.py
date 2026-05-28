import cv2
import sys
import os
import argparse
import numpy as np
from ultralytics import YOLO
import supervision as sv

# Add project root directory to path so we can import src
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from src.phase2_enforcement.triple_riding import TripleRidingDetector
from src.phase3_anpr.evidence_manager import EvidenceManager
from src.phase3_anpr.database_manager import DatabaseManager
from src.phase3_anpr.anpr_detector import ANPRDetector

def test_image(image_path):
    print(f"Loading image: {image_path}")
    original_image = cv2.imread(image_path)
    
    if original_image is None:
        print(f"Error: Could not load image from {image_path}. Please check the path.")
        return

    # Keep a clean copy for evidence
    image = original_image.copy()

    print("Loading YOLOv8 model...")
    model = YOLO("yolov8n.pt")
    
    print("Running detection...")
    results = model(image, verbose=False)[0]
    detections = sv.Detections.from_ultralytics(results)
    
    # We must assign dummy tracker IDs because the detector expects them 
    if len(detections) > 0:
        detections.tracker_id = np.arange(len(detections))
    else:
        print("No objects detected in the image.")
        return

    print("Checking for Triple Riding violations...")
    detector = TripleRidingDetector()
    violators = detector.update(detections)
    
    print(f"Detected {len(violators)} triple riding violation(s)!")

    # Initialize Managers for Saving Evidence, DB, and ANPR
    evidence_manager = EvidenceManager()
    db_manager = DatabaseManager()
    anpr_detector = ANPRDetector()

    # Draw boxes
    box_annotator = sv.BoxAnnotator(thickness=2)
    label_annotator = sv.LabelAnnotator(text_thickness=2, text_scale=0.5)

    labels = []
    filtered_indices = []
    
    for i, (tracker_id, class_id, conf) in enumerate(zip(detections.tracker_id, detections.class_id, detections.confidence)):
        bbox = detections.xyxy[i]
        
        if tracker_id in violators:
            # It's a triple riding violation
            labels.append(f"[TRIPLE RIDING] {model.names[class_id]} {conf:.2f}")
            filtered_indices.append(i)
            
            # Extract Number Plate using ANPR
            anpr_text = anpr_detector.extract_number_plate(original_image, bbox)
            
            # Save the violation
            evidence_frame = original_image.copy()
            x1, y1, x2, y2 = map(int, bbox)
            cv2.rectangle(evidence_frame, (x1, y1), (x2, y2), (0, 0, 255), 3) # Red box
            cv2.putText(evidence_frame, f"VIOLATION: TRIPLE RIDING [{anpr_text}]", (x1, y1 - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 255), 2)
            
            img_path_saved = evidence_manager.capture_evidence(evidence_frame, "TRIPLE RIDING", int(tracker_id))
            db_manager.log_violation(int(tracker_id), "TRIPLE RIDING", img_path_saved, anpr_text)
            
        elif class_id in [0, 3]: # Only show persons and motorcycles
            labels.append(f"{model.names[class_id]} {conf:.2f}")
            filtered_indices.append(i)

    if filtered_indices:
        filtered_detections = detections[filtered_indices]
        image = box_annotator.annotate(scene=image, detections=filtered_detections)
        image = label_annotator.annotate(scene=image, detections=filtered_detections, labels=labels)
        
    # Resize image to fit screen if it's too large
    h, w = image.shape[:2]
    if w > 1280 or h > 720:
        scale = min(1280/w, 720/h)
        image = cv2.resize(image, (int(w*scale), int(h*scale)))

    print("Showing result. Press any key to close the window.")
    cv2.imshow("Triple Riding Detection (Image Test)", image)
    cv2.waitKey(0) # Wait infinitely until a key is pressed
    cv2.destroyAllWindows()

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Test Triple Riding on a single image")
    parser.add_argument("image_path", type=str, help="Path to the image file")
    args = parser.parse_args()
    
    test_image(args.image_path)
