import cv2
import supervision as sv
from ultralytics import YOLO
import os
import numpy as np

class EmergencyDetector:
    def __init__(self, emergency_model_path="yolov8n.pt"):
        self.is_mock_mode = False
        
        print(f"Loading Emergency Model (Bus detection): {emergency_model_path}...")
        self.model = YOLO(emergency_model_path)
        self.emergency_classes = [5] # Class 5 is 'bus' in COCO dataset

        self.box_annotator = sv.BoxAnnotator(color=sv.Color.RED, thickness=3) 
        self.label_annotator = sv.LabelAnnotator(color=sv.Color.RED, text_color=sv.Color.WHITE, text_thickness=2, text_scale=0.6)

    def process_frame(self, original_frame, annotated_frame):
        """
        Runs the secondary YOLO model to hunt for ambulances.
        Returns the annotated frame and a boolean indicating if an emergency vehicle was found.
        """
        if self.model is None:
            return annotated_frame, False

        # Optimization: You should normally only run this model every X frames 
        # or when normal motion/siren is detected to save CPU/GPU.
        results = self.model(original_frame, verbose=False)[0]
        detections = sv.Detections.from_ultralytics(results)
        
        # Filter for emergency classes and high confidence to prevent false positives
        mask = np.isin(detections.class_id, self.emergency_classes) & (detections.confidence > 0.75)
        detections = detections[mask]

        is_emergency_present = len(detections) > 0

        # Draw red box for emergency explicitly
        if is_emergency_present:
            # OpenCV putText doesn't support emojis, so we remove the siren emoji.
            labels = [f"[EMERGENCY BUS] {confidence:.2f}" for confidence in detections.confidence]

            annotated_frame = self.box_annotator.annotate(scene=annotated_frame, detections=detections)
            annotated_frame = self.label_annotator.annotate(scene=annotated_frame, detections=detections, labels=labels)
            
        return annotated_frame, is_emergency_present

if __name__ == "__main__":
    import sys
    import argparse
    
    parser = argparse.ArgumentParser(description="Test Emergency Detector standalone")
    parser.add_argument('--source', type=str, default='data/vdo1.mp4', help='Path to video file')
    args = parser.parse_args()

    source_file = args.source
    if not os.path.exists(source_file):
        if os.path.exists('data') and os.path.isdir('data'):
            for f in os.listdir('data'):
                if f.endswith('.mp4'):
                    source_file = os.path.join('data', f)
                    break
        else:
            print("Error: Could not find 'data' folder or any .mp4 files.")
            sys.exit(1)

    print(f"Starting standalone Emergency Detector demo using source: {source_file}")
    cap = cv2.VideoCapture(source_file)
    if not cap.isOpened():
        print(f"Error: Could not open video source {source_file}")
        sys.exit(1)

    detector = EmergencyDetector()

    should_rotate = any(x in str(source_file) for x in ['vdo1', 'vdo2', 'vdo3'])

    cv2.namedWindow("Standalone Emergency Detector Demo", cv2.WINDOW_NORMAL)
    cv2.resizeWindow("Standalone Emergency Detector Demo", 1280, 720)

    while cap.isOpened():
        ret, frame = cap.read()
        if not ret:
            print("Stream finished.")
            break
        
        if should_rotate:
            frame = cv2.rotate(frame, cv2.ROTATE_90_COUNTERCLOCKWISE)

        annotated_frame, is_emergency = detector.process_frame(frame, frame.copy())
        
        # Display overlay status
        if is_emergency:
            cv2.putText(annotated_frame, "EMERGENCY DETECTED!", (50, 50), 
                        cv2.FONT_HERSHEY_SIMPLEX, 1.2, (0, 0, 255), 3)
        else:
            cv2.putText(annotated_frame, "No Emergency Vehicle", (50, 50), 
                        cv2.FONT_HERSHEY_SIMPLEX, 1.2, (0, 255, 0), 3)
        
        cv2.imshow("Standalone Emergency Detector Demo", annotated_frame)
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

    cap.release()
    cv2.destroyAllWindows()


