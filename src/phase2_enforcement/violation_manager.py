import cv2
import supervision as sv
from ultralytics import YOLO
import numpy as np
import time

from .wrong_side import WrongSideDetector
from .illegal_parking import IllegalParkingDetector
from .triple_riding import TripleRidingDetector
from .zebra_crossing import ZebraCrossingDetector

from src.phase3_anpr.database_manager import DatabaseManager
from src.phase3_anpr.evidence_manager import EvidenceManager

class ViolationManager:
    """
    Central Controller for Phase 2 Traffic Enforcement.
    It runs YOLO detection and object tracking ONCE per frame,
    and dispatches data to individual rule checkers.
    """
    def __init__(self, model_path="yolov8n.pt", resolution_wh=(1280, 720), task='all', hide_safe_vehicles=False):
        print(f"Loading Enforcement Controller (Phase 2): {model_path}...")
        self.task = task
        self.hide_safe_vehicles = hide_safe_vehicles
        self.model = YOLO(model_path)
        
        # Standard tracker
        self.tracker = sv.ByteTrack()

        # Initialize individual rule detectors
        self.wrong_side_detector = WrongSideDetector()
        self.parking_detector = IllegalParkingDetector(time_threshold_sec=120)
        self.triple_riding_detector = TripleRidingDetector()
        self.zebra_crossing_detector = ZebraCrossingDetector(resolution_wh)
        
        # Supervision Annotators
        self.box_annotator = sv.BoxAnnotator(thickness=2)
        self.label_annotator = sv.LabelAnnotator(text_thickness=2, text_scale=0.5)

        # Phase 3: Evidence & Database
        self.db_manager = DatabaseManager()
        self.evidence_manager = EvidenceManager()
        from src.phase3_anpr.anpr_detector import ANPRDetector
        self.anpr_detector = ANPRDetector()
        
        # Track reported violations: set of (tracker_id, violation_type)
        self.reported_violations = set()

    def _report_violation(self, frame, tracker_id, violation_type, bbox):
        tracker_id = int(tracker_id)
        violation_key = (tracker_id, violation_type)
        if violation_key not in self.reported_violations:
            self.reported_violations.add(violation_key)
            
            # Extract Number Plate using ANPR
            anpr_text = self.anpr_detector.extract_number_plate(frame, bbox)
            
            # Draw a red box on the copy of the frame for evidence
            evidence_frame = frame.copy()
            x1, y1, x2, y2 = map(int, bbox)
            cv2.rectangle(evidence_frame, (x1, y1), (x2, y2), (0, 0, 255), 3) # Red box
            cv2.putText(evidence_frame, f"VIOLATION: {violation_type} [{anpr_text}]", (x1, y1 - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 255), 2)
            
            # Capture evidence
            img_path = self.evidence_manager.capture_evidence(evidence_frame, violation_type, tracker_id)
            # Log to DB
            self.db_manager.log_violation(tracker_id, violation_type, img_path, anpr_text)

    def process_frame(self, frame, signal_state="RED", draw_frame=None):
        """
        Takes the current video frame and traffic light state.
        Returns the annotated frame, and the signal block status from Zebra crossing.
        """
        if draw_frame is None:
            draw_frame = frame.copy()

        # 1. Run YOLO inference ONCE
        results = self.model(frame, verbose=False)[0]
        detections = sv.Detections.from_ultralytics(results)
        
        # 2. Run tracker
        tracked_detections = self.tracker.update_with_detections(detections)
        if len(tracked_detections) == 0:
            return draw_frame, False

        current_time = time.time()
        
        # 3. Dispatch to specific Detectors
        wrong_side_violators = set()
        parking_violators = set()
        triple_riding_violators = set()
        zebra_violators = set()
        is_zebra_blocked = False

        if self.task in ['all', 'wrong_side']:
            wrong_side_violators = self.wrong_side_detector.update(tracked_detections)
        
        if self.task in ['all', 'parking']:
            parking_violators = self.parking_detector.update(tracked_detections, current_time)
        
        if self.task in ['all', 'triple_riding']:
            triple_riding_violators = self.triple_riding_detector.update(tracked_detections)
        
        if self.task in ['all', 'zebra']:
            zebra_violators, is_zebra_blocked = self.zebra_crossing_detector.update(tracked_detections, signal_state)

        # 4. Draw Annotations on Frame 
        labels = []
        filtered_indices = []
        for i, (tracker_id, class_id, conf) in enumerate(zip(tracked_detections.tracker_id, tracked_detections.class_id, tracked_detections.confidence)):
            alert_tags = []
            bbox = tracked_detections.xyxy[i]
            
            if tracker_id in wrong_side_violators:
                alert_tags.append("[WRONG SIDE]")
                self._report_violation(frame, tracker_id, "WRONG SIDE", bbox)
            if tracker_id in parking_violators:
                alert_tags.append("[NO PARKING]")
                self._report_violation(frame, tracker_id, "NO PARKING", bbox)
            if tracker_id in triple_riding_violators:
                alert_tags.append("[TRIPLE RIDING]")
                self._report_violation(frame, tracker_id, "TRIPLE RIDING", bbox)
            if tracker_id in zebra_violators:
                alert_tags.append("[ZEBRA CROSS]")
                self._report_violation(frame, tracker_id, "ZEBRA CROSS", bbox)
                
            if alert_tags:
                label = f"ID:{tracker_id} {self.model.model.names[class_id]} " + " ".join(alert_tags)
                labels.append(label)
                filtered_indices.append(i)
            elif not self.hide_safe_vehicles and self.task in ['all']:
                label = f"ID:{tracker_id} {self.model.model.names[class_id]}"
                labels.append(label)
                filtered_indices.append(i)

        # Annotate Boxes and Labels only for filtered indices
        if len(filtered_indices) > 0:
            filtered_detections = tracked_detections[filtered_indices]
            draw_frame = self.box_annotator.annotate(scene=draw_frame, detections=filtered_detections)
            draw_frame = self.label_annotator.annotate(scene=draw_frame, detections=filtered_detections, labels=labels)

        # Highlight Zebra Zone Region
        if self.task in ['all', 'zebra']:
            cv2.polylines(draw_frame, [self.zebra_crossing_detector.zone.polygon], isClosed=True, color=(0, 255, 255), thickness=2)
            cv2.putText(draw_frame, "Zebra Crossing Zone", (self.zebra_crossing_detector.zone.polygon[0][0], self.zebra_crossing_detector.zone.polygon[0][1] - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 2)


        # Highlight Status on HUD
        if is_zebra_blocked and signal_state == "RED":
            cv2.putText(draw_frame, "WARNING: ZEBRA BLOCKED - HOLDING SIGNAL", (30, 90), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)

        return draw_frame, is_zebra_blocked
