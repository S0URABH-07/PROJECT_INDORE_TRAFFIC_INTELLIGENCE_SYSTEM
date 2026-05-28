import supervision as sv
import numpy as np

class ZebraCrossingDetector:
    def __init__(self, resolution_wh=(1280, 720)):
        self.w, self.h = resolution_wh
        
        # Define a static zone for zebra crossing across the bottom lane section
        # Modify these coordinates based on the actual camera angle
        polygon = np.array([
            [int(self.w * 0.20), int(self.h * 0.70)],
            [int(self.w * 0.80), int(self.h * 0.70)],
            [int(self.w * 0.80), int(self.h * 0.90)],
            [int(self.w * 0.20), int(self.h * 0.90)]
        ])
        
        self.zone = sv.PolygonZone(polygon=polygon)
        
        # Track vehicles
        self.vehicle_classes = [2, 3, 5, 7] # Car, Bike, Bus, Truck
        self.violators = set()
        self.is_blocked = False

    def update(self, tracked_detections, signal_state):
        """
        Check if signal is RED and vehicles are stopping in the zebra crossing.
        Returns the set of violators and a boolean flag `is_blocked`.
        """
        self.is_blocked = False
        
        if len(tracked_detections) == 0:
            return self.violators, self.is_blocked

        # Filter to only vehicles
        vehicles = tracked_detections[np.isin(tracked_detections.class_id, self.vehicle_classes)]
        
        if len(vehicles) == 0:
            return self.violators, self.is_blocked

        # Check if vehicles are in the zone
        in_zone = self.zone.trigger(detections=vehicles)
        
        # If any vehicle is in zone
        if in_zone.any():
            self.is_blocked = True
            
            # If signal is red, it's a violation
            if signal_state.upper() == "RED":
                for i, is_inside in enumerate(in_zone):
                    if is_inside and vehicles.tracker_id[i] is not None:
                        self.violators.add(vehicles.tracker_id[i])
                        
        return self.violators, self.is_blocked
