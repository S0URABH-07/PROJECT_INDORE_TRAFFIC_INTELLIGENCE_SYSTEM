import cv2
import argparse
import sys
import os
import time

# Add src to the Python path if running from the root directory
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.phase1_control.vehicle_counter import VehicleCounter
from src.phase1_control.adaptive_timer import AdaptiveTimer
from src.phase1_control.emergency_priority import EmergencyDetector
from src.phase2_enforcement.violation_manager import ViolationManager
from src.phase1_control import __init__  # To ensure correct resolution during runtime

def main():
    print("🚦 Welcome to Indore Traffic Intelligence System 🚦")
    print("--------------------------------------------------")
    
    parser = argparse.ArgumentParser(description="Indore Traffic Intelligence System")
    parser.add_argument('--source', type=str, default='data/vdo1.mp4', help='Path to video file or camera index (e.g. 0)')
    parser.add_argument('--task', type=str, default='all', choices=['all', 'wrong_side', 'parking', 'triple_riding', 'zebra', 'counting', 'simulation', 'dashboard'], help='Specific module to test/visualize')
    parser.add_argument('--hide_safe_vehicles', action='store_true', help='Hide bounding boxes for non-violating vehicles to reduce clutter')
    args = parser.parse_args()

    print(f"Loading video source: {args.source}")
    print(f"Running mode: {args.task}")
    
    if args.task == 'simulation':
        print("Launching Phase 4: Integration & Simulation GUI...")
        from src.phase4_simulation.simulation_controller import SimulationController
        app = SimulationController()
        app.run()
        print("\nSimulation has shut down successfully.")
        return

    if args.task == 'dashboard':
        print("Launching Phase 4: Multi-Camera AI Traffic Dashboard...")
        from src.phase4_simulation.dashboard import MultiCameraDashboard
        app = MultiCameraDashboard()
        app.run()
        print("\nDashboard has shut down successfully.")
        return

    cap = cv2.VideoCapture(args.source if not args.source.isdigit() else int(args.source))
    
    if not cap.isOpened():
        print(f"Error: Could not open video source {args.source}.")
        return

    # Grab first frame to determine resolution
    ret, frame = cap.read()
    if not ret:
        print("Error: Could not read frame from video source.")
        return

    should_rotate = any(x in str(args.source) for x in ['vdo1', 'vdo2', 'vdo3'])
    if should_rotate:
        frame = cv2.rotate(frame, cv2.ROTATE_90_COUNTERCLOCKWISE)

    h, w, _ = frame.shape
    resolution_wh = (w, h)

    print("Initializing Core Modules for Phase 1...")
    # Initialize Phase 1 Modules
    vehicle_counter = VehicleCounter(model_path="yolov8n.pt", resolution_wh=resolution_wh)
    adaptive_timer = AdaptiveTimer(base_time=30, max_time=60)
    emergency_detector = EmergencyDetector()
    
    print("Initializing Enforcement Modules for Phase 2...")
    violation_manager = ViolationManager(
        model_path="yolov8n.pt", 
        resolution_wh=resolution_wh, 
        task=args.task,
        hide_safe_vehicles=args.hide_safe_vehicles
    )

    # OpenCV Window setup
    cv2.namedWindow('Indore Traffic Intelligence', cv2.WINDOW_NORMAL)
    cv2.resizeWindow('Indore Traffic Intelligence', 1280, 720)

    # Process loop
    prev_time = time.time()
    
    while cap.isOpened():
        ret, frame = cap.read()
        if not ret:
            print("Video stream ended.")
            break
            
        if should_rotate:
            frame = cv2.rotate(frame, cv2.ROTATE_90_COUNTERCLOCKWISE)
            
        current_loop_time = time.time()
        dt = current_loop_time - prev_time
        prev_time = current_loop_time
        
        # 1. Run the primary vehicle counter and update timer
        draw_phase1 = (args.task in ['all', 'counting']) and not args.hide_safe_vehicles
        annotated_frame, count_in_zone = vehicle_counter.process_frame(frame, draw=draw_phase1)
        
        # 2. Run the secondary emergency detector on the original clean frame to prevent hallucination
        annotated_frame, is_emergency = emergency_detector.process_frame(frame, annotated_frame)

        # 3. Auto-green logic if Emergency Vehicle is detected (ignores zebra block)
        if is_emergency:
            if adaptive_timer.current_time < 5:
                adaptive_timer.current_time = 5 # Extend time to keep signal Green
        
        # 4. Evaluate Signal State
        # Signal is "RED" if time is 0, else "GREEN"
        signal_state = "GREEN" if adaptive_timer.current_time > 0 else "RED"

        # 5. Run Phase 2 - Enforcement & Violation
        annotated_frame, is_zebra_blocked = violation_manager.process_frame(
            frame=frame,
            signal_state=signal_state,
            draw_frame=annotated_frame
        )
        
        # 6. Synchronize Phase 1 Timer with Phase 2 Zebra Data / Tick time
        if adaptive_timer.current_time <= 0:
            if not is_zebra_blocked:
                # Safe to turn Green
                adaptive_timer.calculate_green_time(count_in_zone)
        else:
            adaptive_timer.tick(dt)

        # 5. Generate and display the Timer and Density Status on the Screen Head-Up Display (HUD)
        cx, cy = resolution_wh[0] // 2, 80
        radius = 50
        timer_color = (0, 0, 255) if is_emergency else (0, 255, 0)
        
        # Black background for density / emergency text
        cv2.rectangle(annotated_frame, (10, 10), (550, 60), (0, 0, 0), -1)
        if is_emergency:
            cv2.putText(annotated_frame, "Emergency! Auto Green", (20, 45), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 0, 255), 3, cv2.LINE_AA)
        else:
            cv2.putText(annotated_frame, f"Density: {count_in_zone} Cars", (20, 45), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 255, 0), 3, cv2.LINE_AA)
            
        # Draw Circle for Timer at Top-Middle
        cv2.circle(annotated_frame, (cx, cy), radius, timer_color, -1)     # Solid filled circle
        cv2.circle(annotated_frame, (cx, cy), radius, (255, 255, 255), 4)  # White border
        
        time_str = str(int(adaptive_timer.current_time))
        # Get text size to center it perfectly
        text_size = cv2.getTextSize(time_str, cv2.FONT_HERSHEY_SIMPLEX, 2.0, 5)[0]
        text_x = cx - text_size[0] // 2
        text_y = cy + text_size[1] // 2
        
        # Draw text shadow for better visibility, then white text
        cv2.putText(annotated_frame, time_str, (text_x+2, text_y+2), cv2.FONT_HERSHEY_SIMPLEX, 2.0, (0, 0, 0), 5, cv2.LINE_AA)
        cv2.putText(annotated_frame, time_str, (text_x, text_y), cv2.FONT_HERSHEY_SIMPLEX, 2.0, (255, 255, 255), 5, cv2.LINE_AA)

        # Show the final frame
        cv2.imshow("Indore Traffic Intelligence", annotated_frame)
        
        # Press 'q' to exit
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

    cap.release()
    cv2.destroyAllWindows()
    print("\nSystem has shut down successfully.")

if __name__ == "__main__":
    main()
