# 🚦 Indore Traffic Intelligence

An intelligent, AI-powered traffic management, violation detection, and safety analytics system designed to reduce congestion, enforce traffic rules, and improve road safety.

## 📋 Features

### Phase 1: Dynamic Traffic Control (Core Logic)
*Focuses on reducing traffic jams and improving flow.*
- **Vehicle Counting (Density Based)**: Live counting of vehicles using camera feeds.
- **Adaptive Timer**: Automatically adjusts the Green Light duration on high-traffic roads (e.g., peak hours at Vijay Nagar Square).
- **Emergency Vehicle Priority**: Immediate Green Corridor creation upon detecting an Ambulance or Fire Brigade.

### Phase 2: Traffic Rule Enforcement (Violation Detection)
*Focuses on automated challan generation and rule enforcement.*
- **Wrong Side Driving**: Highlights vehicles moving in unauthorized directions with a "Red Box" to track them.
- **Illegal/Long-Time Parking**: Generates an alert if a vehicle is parked in a "No Parking" zone for more than 2 minutes.
- **Triple Riding Detection**: Detects cases where 3 or more individuals are riding a single two-wheeler.
- **Zebra Crossing Violation**: Marks a violation if a vehicle halts over the zebra crossing during a red light.

### Phase 3: Evidence & ANPR (Number Plate Recognition)
*Focuses on capturing proof of violations and data management.*
- **Automatic Number Plate Recognition (ANPR)**: Extracts text from number plates using OCR technology (e.g., MP09-AB-1234).
- **Evidence Capture**: Captures high-quality screenshots at the exact moment of a rule violation.
- **Smart Database (CSV/SQL)**: Stores complete violation data securely (Vehicle Number, Date, Time, Rule Violated, and Screenshot Path).

### Phase 4: Integration & Simulation
*Provides a visual dashboard to demonstrate the system's dynamic traffic control capabilities.*
- **GUI Development**: A 4-way intersection (Chauraha) layout built using Python's Pygame library.
- **Visual Feedback**: Real-time traffic density counters and virtual Red/Green traffic lights simulated on the screen.
- **Emergency Mode**: A "Manual Override" button that simulates Ambulance detection, turning all conflicting lights Red and the emergency lane Green.

---

## 💻 Technical Requirements

- **Programming Language**: Python
- **Object Detection**: YOLOv8 / YOLOv10
- **Video Processing**: OpenCV
- **Number Plate OCR**: EasyOCR / PaddleOCR
- **Tracking**: Supervision / DeepSORT

---

## 📁 Proposed Folder Structure

```text
Indore-Traffic-Intelligence/
├── data/                      # Sample videos and images for testing
├── models/                    # Model weights (.pt files for YOLO)
├── src/                       # Main source code
│   ├── __init__.py
│   ├── main.py                # Main application entry point
│   ├── phase1_control/        # Dynamic Traffic Control module
│   ├── phase2_enforcement/    # Rule enforcement & Violation detection module
│   ├── phase3_anpr/           # Number Plate Recognition & Evidence module
│   └── phase4_simulation/     # GUI Dashboard & Traffic Simulation module
├── Violations/                # Standardized Evidence Storage
│   ├── Wrong_Side/
│   ├── Illegal_Parking/
│   ├── Triple_Riding/
│   └── Zebra_Crossing/
├── database/                  # SQLite DB or CSV exports for structured data
├── requirements.txt           # Python software dependencies
└── README.md                  # Project documentation (this file)
```
