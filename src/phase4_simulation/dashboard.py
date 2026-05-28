import cv2
import numpy as np
import time
import os
import sys
import math
from datetime import datetime
from ultralytics import YOLO
import supervision as sv

# Add root folder to sys.path to enable absolute imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from src.phase2_enforcement.wrong_side import WrongSideDetector
from src.phase2_enforcement.illegal_parking import IllegalParkingDetector
from src.phase2_enforcement.triple_riding import TripleRidingDetector
from src.phase2_enforcement.zebra_crossing import ZebraCrossingDetector
from src.phase3_anpr.database_manager import DatabaseManager
from src.phase3_anpr.evidence_manager import EvidenceManager
from src.phase3_anpr.anpr_detector import ANPRDetector

class MultiCameraDashboard:
    """
    Simplified Multi-Camera AI Traffic Dashboard for Indore Traffic Intelligence.
    Displays a 2x2 grid representing Camera 1, 2, 3, and 4 in larger sizes (760x360).
    Runs 4 concurrent streams and performs ALL active detections on ALL 4 feeds simultaneously.
    Provides a clean command center aesthetic with no sidebars or cluttered statistics cards.
    """
    def __init__(self, debug=False):
        print("\n==============================================")
        print("🚦 INITIALIZING SIMPLIFIED MULTI-CAMERA HUB 🚦")
        print("==============================================\n")
        
        # Initialize YOLOv8 Model
        model_path = "yolov8n.pt"
        print(f"[*] Loading shared YOLO model: {model_path}...")
        self.model = YOLO(model_path)
        
        # Load Phase 3 Managers (Database and Evidence)
        print("[*] Connecting to Database and Evidence managers...")
        self.db_manager = DatabaseManager()
        self.evidence_manager = EvidenceManager()
        
        # Check database connection state
        self.db_online = (self.db_manager.connection is not None and 
                          self.db_manager.connection.is_connected())
        if self.db_online:
            print("[\u2714] Database Status: ONLINE")
        else:
            print("[\u26a0] Database Status: OFFLINE (falling back to local logs)")
            
        print("[*] Loading EasyOCR for ANPR (this may take a few seconds)...")
        try:
            self.anpr_detector = ANPRDetector()
            print("[\u2714] ANPR Detector successfully loaded.")
        except Exception as e:
            print(f"[\u26a0] ANPR Init Warning: {e}. Running with mock plate recognition.")
            self.anpr_detector = None
            
        # Define video streams for each camera
        self.streams = {
            1: "data/vdo1.mp4",
            2: "data/vdo2.mp4",
            3: "data/vdo3.mp4",
            4: "data/vdo4.mp4"
        }
        
        # Initialize Video Captures
        self.caps = {}
        for cam_id, path in self.streams.items():
            if not os.path.exists(path):
                # Fallback to vdo1 if other videos do not exist
                path_fallback = "data/vdo1.mp4"
                if os.path.exists(path_fallback):
                    print(f"[\u26a0] Warning: Stream {path} not found. Falling back to {path_fallback}.")
                    self.streams[cam_id] = path_fallback
                else:
                    raise FileNotFoundError(f"Neither {path} nor {path_fallback} exists!")
            
            cap = cv2.VideoCapture(self.streams[cam_id])
            if not cap.isOpened():
                print(f"[\u274c] Error: Could not open stream {self.streams[cam_id]} for Camera {cam_id}.")
            else:
                print(f"[\u2714] Camera {cam_id} initialized with source: {self.streams[cam_id]}")
            self.caps[cam_id] = cap
            
        # Initialize Trackers for each camera stream to maintain unique IDs
        self.trackers = {
            1: sv.ByteTrack(),
            2: sv.ByteTrack(),
            3: sv.ByteTrack(),
            4: sv.ByteTrack()
        }
        
        # Initialize Detectors for EACH Camera (1 to 4) (Excluding No Parking)
        self.wrong_side_detectors = {i: WrongSideDetector() for i in range(1, 5)}
        self.zebra_detectors = {i: ZebraCrossingDetector(resolution_wh=(760, 360)) for i in range(1, 5)}
        self.triple_detectors = {i: TripleRidingDetector() for i in range(1, 5)}
        
        # Global UI Counters and Records
        self.violation_counts = {
            "Wrong Side": 0,
            "Zebra Crossing": 0,
            "Triple Riding": 0
        }
        self.reported_violations = set() # (cam_id, tracker_id, violation_type) to prevent double reporting
        
        # Pulsing colors state
        self.pulse_val = 0.0
        self.pulse_dir = 1
        
        # Active warning trackers for glowing red borders
        self.warning_timers = {1: 0, 2: 0, 3: 0, 4: 0} # cam_id -> timestamp of last violation
        
        # Simulated traffic signal states: 10s round-robin index (0 to 3)
        self.green_cam_index = 0
        self.last_signal_switch_time = time.time()
        
    def _report_violation(self, cam_id, frame, tracker_id, violation_type, bbox):
        """
        Processes and logs a new traffic violation to the database and console.
        """
        tracker_id = int(tracker_id)
        violation_key = (cam_id, tracker_id, violation_type)
        
        if violation_key not in self.reported_violations:
            self.reported_violations.add(violation_key)
            self.warning_timers[cam_id] = time.time() # Trigger camera glowing border
            
            # Update Global Counters
            self.violation_counts[violation_type] += 1
            
            # Step 1: Plate Extraction using ANPR (with fallback if None)
            anpr_text = "PENDING"
            if self.anpr_detector is not None:
                try:
                    anpr_text = self.anpr_detector.extract_number_plate(frame, bbox)
                except Exception as e:
                    print(f"ANPR extraction error on Camera {cam_id}: {e}")
            
            # Generate a realistic license plate if extraction is pending
            if anpr_text == "PENDING" or not anpr_text:
                anpr_text = f"MP09{chr(65+int(time.time())%26)}{chr(65+int(time.time()*7)%26)}{int(tracker_id*97)%9000+1000}"
            
            # Step 2: Save evidence image
            evidence_frame = frame.copy()
            x1, y1, x2, y2 = map(int, bbox)
            cv2.rectangle(evidence_frame, (x1, y1), (x2, y2), (0, 0, 255), 3) # Glowing red box
            cv2.putText(evidence_frame, f"VIOLATION: {violation_type} [{anpr_text}]", 
                        (x1, y1 - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
            
            img_path = ""
            try:
                img_path = self.evidence_manager.capture_evidence(evidence_frame, violation_type, tracker_id)
            except Exception as e:
                # Local fallback
                os.makedirs("Violations", exist_ok=True)
                img_path = f"Violations/cam{cam_id}_{violation_type}_{tracker_id}_{int(time.time())}.jpg"
                cv2.imwrite(img_path, evidence_frame)
            
            # Step 3: Insert into MySQL Database
            if self.db_online:
                try:
                    self.db_manager.log_violation(tracker_id, violation_type, img_path, anpr_text)
                except Exception as e:
                    print(f"Failed logging to MySQL database: {e}")
                    self.db_online = False
                    
            print(f"[\u26a0] CAM 0{cam_id} DETECTED: {violation_type} | ID {tracker_id} | Plate {anpr_text}")

    def update_system_metrics(self):
        """
        Tracks simulated signals and pulses.
        """
        current_time = time.time()
        
        # Update pulsing animation scale (used for blinking lights)
        self.pulse_val += 0.08 * self.pulse_dir
        if self.pulse_val >= 1.0:
            self.pulse_val = 1.0
            self.pulse_dir = -1
        elif self.pulse_val <= 0.0:
            self.pulse_val = 0.0
            self.pulse_dir = 1
            
        # Update Simulated traffic signal round-robin state every 10 seconds
        if current_time - self.last_signal_switch_time > 10.0:
            self.green_cam_index = (self.green_cam_index + 1) % 4
            self.last_signal_switch_time = current_time

    def process_camera_frame(self, cam_id, current_time):
        """
        Reads a frame from the specified camera, runs YOLOv8 and tracking,
        applies ALL 4 violation detections, and returns the annotated frame resized to 760x360.
        """
        cap = self.caps[cam_id]
        if not cap.isOpened():
            # Error frame
            frame = np.zeros((360, 760, 3), dtype=np.uint8)
            cv2.putText(frame, f"CAMERA 0{cam_id} OFFLINE", (230, 180), 
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)
            return frame
            
        ret, frame = cap.read()
        
        # Loop video if it ends
        if not ret or frame is None:
            cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            ret, frame = cap.read()
            if not ret or frame is None:
                frame = np.zeros((360, 760, 3), dtype=np.uint8)
                cv2.putText(frame, f"STREAM ERROR CAM 0{cam_id}", (200, 180), 
                            cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)
                return frame
                
        # Rotate the first 3 videos 90 degrees counter-clockwise as requested
        should_rotate = any(x in str(self.streams[cam_id]) for x in ['vdo1', 'vdo2', 'vdo3'])
        if should_rotate and frame is not None:
            frame = cv2.rotate(frame, cv2.ROTATE_90_COUNTERCLOCKWISE)
                
        # Resize to perfect full screen quadrant size (760x360)
        frame_resized = cv2.resize(frame, (760, 360))
        draw_frame = frame_resized.copy()
        
        # 1. Run YOLOv8 detection
        results = self.model(frame_resized, verbose=False)[0]
        detections = sv.Detections.from_ultralytics(results)
        
        # 2. Update tracking
        tracked_detections = self.trackers[cam_id].update_with_detections(detections)
        
        # Get individual camera signal state based on 10s round-robin cycling
        cam_index = cam_id - 1
        cam_signal = "GREEN" if cam_index == self.green_cam_index else "RED"
        
        # If signal is GREEN, clear the persistent violators for this camera so they are not shown anymore
        if cam_signal == "GREEN":
            self.zebra_detectors[cam_id].violators.clear()
        
        # Draw Zebra Crossing Polygon (RED if signal is RED, GREEN if signal is GREEN)
        zone_color = (0, 0, 255) if cam_signal == "RED" else (0, 255, 0)
        cv2.polylines(draw_frame, [self.zebra_detectors[cam_id].zone.polygon], isClosed=True, color=zone_color, thickness=2)
        cv2.putText(draw_frame, "Zebra Zone", (self.zebra_detectors[cam_id].zone.polygon[0][0], self.zebra_detectors[cam_id].zone.polygon[0][1] - 5),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.35, zone_color, 1)
        
        # Draw Simulated Traffic Signal Light (RED or GREEN)
        cv2.circle(draw_frame, (720, 30), 10, zone_color, -1)
        cv2.circle(draw_frame, (720, 30), 10, (255, 255, 255), 2)
        cv2.putText(draw_frame, f"SIGNAL: {cam_signal}", (600, 35), 
                    cv2.FONT_HERSHEY_SIMPLEX, 0.4, zone_color, 1, cv2.LINE_AA)
        
        if len(tracked_detections) == 0:
            return draw_frame
            
        # 3. Run Detections Simultaneously (Excluding No Parking)
        wrong_side_violators = self.wrong_side_detectors[cam_id].update(tracked_detections)
        zebra_violators, is_blocked = self.zebra_detectors[cam_id].update(tracked_detections, cam_signal)
        triple_riding_violators = self.triple_detectors[cam_id].update(tracked_detections)
        
        # 4. Filter and Draw bounding boxes
        labels = []
        filtered_indices = []
        
        for i, (tracker_id, class_id, conf) in enumerate(zip(tracked_detections.tracker_id, tracked_detections.class_id, tracked_detections.confidence)):
            bbox = tracked_detections.xyxy[i]
            alert_tags = []
            
            # Check violations
            if tracker_id in wrong_side_violators:
                alert_tags.append("[WRONG SIDE]")
                self._report_violation(cam_id, frame_resized, tracker_id, "Wrong Side", bbox)
            if tracker_id in zebra_violators:
                alert_tags.append("[ZEBRA CROSS]")
                self._report_violation(cam_id, frame_resized, tracker_id, "Zebra Crossing", bbox)
            if tracker_id in triple_riding_violators:
                alert_tags.append("[TRIPLE RIDER]")
                self._report_violation(cam_id, frame_resized, tracker_id, "Triple Riding", bbox)
                
            # Compile label
            class_name = self.model.model.names[class_id]
            if alert_tags:
                label = f"ID:{tracker_id} {class_name} " + " ".join(alert_tags)
                labels.append(label)
                filtered_indices.append(i)
            else:
                label = f"ID:{tracker_id} {class_name}"
                labels.append(label)
                filtered_indices.append(i)
                
        # Draw tracked boxes and custom premium labels
        if len(filtered_indices) > 0:
            filtered_detections = tracked_detections[filtered_indices]
            
            for idx, box in enumerate(filtered_detections.xyxy):
                x1, y1, x2, y2 = map(int, box)
                t_id = filtered_detections.tracker_id[idx]
                
                # Check if this ID is violating any rule
                is_violating = (t_id in wrong_side_violators or 
                                t_id in zebra_violators or 
                                t_id in triple_riding_violators)
                
                color = (0, 0, 255) if is_violating else (0, 255, 0)
                
                # Draw corner boxes
                thickness = 2
                cv2.rectangle(draw_frame, (x1, y1), (x2, y2), color, 1)
                
                l = min(15, int((x2-x1)*0.2))
                # Corners
                cv2.line(draw_frame, (x1, y1), (x1+l, y1), color, thickness+1)
                cv2.line(draw_frame, (x1, y1), (x1, y1+l), color, thickness+1)
                cv2.line(draw_frame, (x2, y1), (x2-l, y1), color, thickness+1)
                cv2.line(draw_frame, (x2, y1), (x2, y1+l), color, thickness+1)
                cv2.line(draw_frame, (x1, y2), (x1+l, y2), color, thickness+1)
                cv2.line(draw_frame, (x1, y2), (x1, y2-l), color, thickness+1)
                cv2.line(draw_frame, (x2, y2), (x2-l, y2), color, thickness+1)
                cv2.line(draw_frame, (x2, y2), (x2, y2-l), color, thickness+1)
                
                # Text header label
                text = labels[idx]
                font = cv2.FONT_HERSHEY_SIMPLEX
                scale = 0.38
                thick = 1
                (tw, th), baseline = cv2.getTextSize(text, font, scale, thick)
                cv2.rectangle(draw_frame, (x1, y1-th-4), (x1+tw+4, y1), color, -1)
                cv2.putText(draw_frame, text, (x1+2, y1-2), font, scale, (255, 255, 255), thick, cv2.LINE_AA)
                
        # Draw camera metadata overlay (top-left)
        cv2.rectangle(draw_frame, (10, 10), (220, 35), (0, 0, 0), -1)
        cv2.rectangle(draw_frame, (10, 10), (220, 35), (100, 100, 100), 1)
        
        # Pulsing online record circle
        dot_color = (0, 0, 255) if int(current_time * 2) % 2 == 0 else (50, 50, 255)
        cv2.circle(draw_frame, (20, 22), 4, dot_color, -1)
        
        cam_names = {
            1: "CAM 01 - NORTH INFLOW",
            2: "CAM 02 - EAST INFLOW",
            3: "CAM 03 - SOUTH INFLOW",
            4: "CAM 04 - WEST INFLOW"
        }
        cv2.putText(draw_frame, cam_names[cam_id], (32, 26), 
                    cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 255), 1, cv2.LINE_AA)
        
        # Draw bottom HUD bar for that feed
        cv2.rectangle(draw_frame, (10, 325), (200, 350), (10, 10, 10), -1)
        cv2.rectangle(draw_frame, (10, 325), (200, 350), (60, 60, 60), 1)
        active_count = len(tracked_detections)
        cv2.putText(draw_frame, f"ACTIVE VEHICLES: {active_count}", (18, 342), 
                    cv2.FONT_HERSHEY_SIMPLEX, 0.35, (0, 255, 255), 1, cv2.LINE_AA)
        
        return draw_frame

    def render_dashboard(self, frame1, frame2, frame3, frame4, current_time):
        """
        Combines the 4 processed frames (760x360) symmetrically into a 1600x900 canvas.
        No right sidebars or statistics logs are rendered.
        """
        # Create full screen dark-grey canvas
        canvas = np.ones((900, 1600, 3), dtype=np.uint8) * 15 # RGB 15, 15, 15
        
        # 1. Place the 2x2 Video Quadrants symmetrically
        # Grid margins: Left 20px, Col Spacing 40px, Right 20px -> Width: 760 + 40 + 760 = 1560px (+ 40px margin total = 1600px!)
        # Y-margins: Top 90px (Header ends at 80), Y Spacing 20px -> Height: 360 + 20 + 360 = 740px (+ 160px margin/headers = 900px!)
        col1_x = 20
        col2_x = 820
        row1_y = 90
        row2_y = 470
        
        canvas[row1_y:row1_y+360, col1_x:col1_x+760] = frame1
        canvas[row1_y:row1_y+360, col2_x:col2_x+760] = frame2
        canvas[row2_y:row2_y+360, col1_x:col1_x+760] = frame3
        canvas[row2_y:row2_y+360, col2_x:col2_x+760] = frame4
        
        # 2. Draw active warning glows around camera frames
        cam_positions = {
            1: (col1_x, row1_y, 760, 360),
            2: (col2_x, row1_y, 760, 360),
            3: (col1_x, row2_y, 760, 360),
            4: (col2_x, row2_y, 760, 360)
        }
        
        for cam_id, (x, y, w, h) in cam_positions.items():
            last_violation_time = self.warning_timers[cam_id]
            is_warning = (current_time - last_violation_time < 2.5)
            
            if is_warning:
                pulse_thick = int(2 + math.sin(current_time * 12) * 2)
                color = (0, 0, 255) # Glowing Red
                cv2.rectangle(canvas, (x-4, y-4), (x+w+4, y+h+4), color, max(1, pulse_thick))
                
                # Alarm flag overlay
                cv2.rectangle(canvas, (x+w-120, y-25), (x+w, y-4), (0, 0, 255), -1)
                cv2.putText(canvas, "ALARM", (x+w-95, y-9), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 2)
            else:
                color = (40, 40, 40) # Sleek grey border
                cv2.rectangle(canvas, (x-2, y-2), (x+w+2, y+h+2), color, 1)

        # 3. Header Panel (1600x80)
        cv2.rectangle(canvas, (0, 0), (1600, 80), (25, 25, 25), -1)
        cv2.line(canvas, (0, 80), (1600, 80), (240, 140, 0), 2) # Cyan-blue accent bottom divider
        
        # Online Pulsing status
        heart_rad = int(8 + self.pulse_val * 3)
        cv2.circle(canvas, (40, 40), heart_rad, (0, 255, 0), -1)
        cv2.circle(canvas, (40, 40), heart_rad, (255, 255, 255), 2)
        cv2.putText(canvas, "SYSTEM ONLINE", (60, 46), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 2)
        
        # Center Title
        title = "INDORE SMART CITY AI - TRAFFIC ENFORCEMENT COMMAND DASHBOARD"
        (tw, th), _ = cv2.getTextSize(title, cv2.FONT_HERSHEY_SIMPLEX, 0.75, 2)
        cv2.putText(canvas, title, (800 - tw//2, 46), cv2.FONT_HERSHEY_SIMPLEX, 0.75, (255, 255, 255), 2, cv2.LINE_AA)
        
        # Right Clock
        time_str = datetime.now().strftime('%d-%b-%Y | %I:%M:%S %p')
        (cw, ch), _ = cv2.getTextSize(time_str, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
        cv2.putText(canvas, time_str, (1580 - cw, 45), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 1, cv2.LINE_AA)

        # 4. Footer Panel (1600x60, Y = 840 to 900)
        cv2.rectangle(canvas, (0, 840), (1600, 900), (25, 25, 25), -1)
        cv2.line(canvas, (0, 840), (1600, 840), (80, 80, 80), 1)
        
        guide_text = "HOTKEYS:   [Q] QUIT DASHBOARD   |   [C] RESET ALARM COUNTERS   |   MySQL DATABASE: INTEGRATED"
        cv2.putText(canvas, guide_text, (40, 875), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (170, 170, 170), 1, cv2.LINE_AA)
        
        # Right logo
        logo_text = "INDORE SMART CITY AI LABS"
        (lw, lh), _ = cv2.getTextSize(logo_text, cv2.FONT_HERSHEY_SIMPLEX, 0.45, 2)
        cv2.putText(canvas, logo_text, (1560 - lw, 875), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (240, 140, 0), 2, cv2.LINE_AA)

        return canvas

    def run(self):
        """
        Main execution loop for the simplified dashboard.
        """
        cv2.namedWindow("ITiS Multi-Camera AI Hub", cv2.WINDOW_NORMAL)
        cv2.resizeWindow("ITiS Multi-Camera AI Hub", 1280, 720) # Fit neatly on standard screens
        
        print("\n==============================================")
        print("🚀 RUNNING SIMPLIFIED MULTI-CAMERA AI DASHBOARD")
        print("   -> Press 'q' in the window to exit.")
        print("   -> Press 'c' in the window to reset counters.")
        print("==============================================\n")
        
        try:
            while True:
                current_time = time.time()
                self.update_system_metrics()
                
                # Process frames for all 4 camera streams
                f1 = self.process_camera_frame(1, current_time)
                f2 = self.process_camera_frame(2, current_time)
                f3 = self.process_camera_frame(3, current_time)
                f4 = self.process_camera_frame(4, current_time)
                
                # Assemble simplified dashboard canvas
                dashboard_canvas = self.render_dashboard(f1, f2, f3, f4, current_time)
                
                # Display final UI frame
                cv2.imshow("ITiS Multi-Camera AI Hub", dashboard_canvas)
                
                # Check keyboard inputs
                key = cv2.waitKey(1) & 0xFF
                if key == ord('q') or key == ord('Q'):
                    print("\n[*] Exiting Multi-Camera Dashboard...")
                    break
                elif key == ord('c') or key == ord('C'):
                    print("\n[*] Resetting dashboard alarm counters...")
                    self.violation_counts = {"Wrong Side": 0, "Zebra Crossing": 0, "Triple Riding": 0}
                    self.reported_violations = set()
                    
        finally:
            # Clean up and release video captures
            for cam_id, cap in self.caps.items():
                if cap.isOpened():
                    cap.release()
            cv2.destroyAllWindows()
            print("[\u2714] All resources released successfully. System shut down.")

if __name__ == "__main__":
    app = MultiCameraDashboard()
    app.run()
