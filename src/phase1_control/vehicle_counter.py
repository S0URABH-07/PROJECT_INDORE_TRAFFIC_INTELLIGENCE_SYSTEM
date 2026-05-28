import cv2
import supervision as sv
from ultralytics import YOLO
import numpy as np

class VehicleCounter:
    def __init__(self, model_path="yolov8n.pt", resolution_wh=(1280, 720)):
        print(f"Loading Primary Traffic Model: {model_path}...")
        self.model = YOLO(model_path)
        
        # COCO Class IDs for vehicles: 2 (car), 3 (motorcycle), 5 (bus), 7 (truck)
        self.target_classes = [2, 3, 5, 7] 
        
        # Initialize a PolygonZone to count vehicles across all four lanes, 
        # stretching towards the back of the frame as seen in the dashcam/feed.
        w, h = resolution_wh
        polygon = [
            [int(w * 0.25), int(h * 0.10)],  # Top left (far away)
            [int(w * 0.75), int(h * 0.10)],  # Top right (far away)
            [w, h],                          # Bottom right (closest)
            [0, h]                           # Bottom left (closest)
        ]
        self.zone = sv.PolygonZone(polygon=np.array(polygon))
        
        # Annotators
        self.box_annotator = sv.BoxAnnotator(thickness=2)
        self.label_annotator = sv.LabelAnnotator(text_thickness=2, text_scale=0.5)
        self.zone_annotator = sv.PolygonZoneAnnotator(zone=self.zone, color=sv.Color.WHITE, thickness=2)

    def process_frame(self, frame, draw=True):
        """
        Processes a single frame, runs YOLO prediction, filters vehicles,
        draws annotations if draw=True, and returns the annotated frame and vehicle count.
        """
        # Run YOLO inference
        results = self.model(frame, verbose=False)[0]
        
        # Convert to Supervision Detections
        detections = sv.Detections.from_ultralytics(results)
        
        # Filter for only target vehicle classes
        mask = np.isin(detections.class_id, self.target_classes)
        detections = detections[mask]

        # Trigger zone to count vehicles inside polygon
        zone_mask = self.zone.trigger(detections=detections)
        count_in_zone = int(sum(zone_mask))

        annotated_frame = frame.copy()

        if draw:
            # Build labels
            labels = [
                f"{self.model.model.names[class_id]} {confidence:.2f}"
                for class_id, confidence in zip(detections.class_id, detections.confidence)
            ]

            # Draw annotations
            annotated_frame = self.box_annotator.annotate(scene=annotated_frame, detections=detections)
            annotated_frame = self.label_annotator.annotate(scene=annotated_frame, detections=detections, labels=labels)
            annotated_frame = self.zone_annotator.annotate(scene=annotated_frame)

        return annotated_frame, count_in_zone

if __name__ == "__main__":
    import os
    import sys
    import argparse
    
    parser = argparse.ArgumentParser(description="Test Vehicle Counter standalone")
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

    print(f"Starting standalone Vehicle Counter demo using source: {source_file}")
    cap = cv2.VideoCapture(source_file)
    if not cap.isOpened():
        print(f"Error: Could not open video source {source_file}")
        sys.exit(1)

    ret, frame = cap.read()
    if not ret:
        print("Error: Could not read frame")
        sys.exit(1)
    
    should_rotate = any(x in str(source_file) for x in ['vdo1', 'vdo2', 'vdo3'])
    if should_rotate:
        frame = cv2.rotate(frame, cv2.ROTATE_90_COUNTERCLOCKWISE)

    h, w, _ = frame.shape
    counter = VehicleCounter(resolution_wh=(w, h))

    cv2.namedWindow("Standalone Vehicle Counter Demo", cv2.WINDOW_NORMAL)
    cv2.resizeWindow("Standalone Vehicle Counter Demo", 1280, 720)

    while cap.isOpened():
        ret, frame = cap.read()
        if not ret:
            print("Stream finished.")
            break
        
        if should_rotate:
            frame = cv2.rotate(frame, cv2.ROTATE_90_COUNTERCLOCKWISE)

        annotated_frame, count = counter.process_frame(frame, draw=True)
        
        # Display count overlay
        cv2.putText(annotated_frame, f"Count: {count}", (50, 50), 
                    cv2.FONT_HERSHEY_SIMPLEX, 1.2, (0, 255, 0), 3)
        
        cv2.imshow("Standalone Vehicle Counter Demo", annotated_frame)
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

    cap.release()
    cv2.destroyAllWindows()


