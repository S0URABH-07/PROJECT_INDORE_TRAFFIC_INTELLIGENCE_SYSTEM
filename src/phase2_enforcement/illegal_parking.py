import time
import numpy as np
import math

class IllegalParkingDetector:
    def __init__(self, time_threshold_sec=120, distance_threshold=20):
        """
        time_threshold_sec: Time in seconds a vehicle must be stationary to be considered parked.
        distance_threshold: The maximum distance (pixels) a vehicle can move to still be considered stationary.
        """
        self.time_threshold_sec = time_threshold_sec
        self.distance_threshold = distance_threshold
        
        self.initial_positions = {}  # tracker_id -> (start_time, initial_centroid)
        self.violators = set()
        
        # Optionally, one could define a sv.PolygonZone for "No Parking" specific areas.
        # For now, we assume if it's stationary anywhere on the highway/camera frame, it's illegal.
        # Self.no_parking_zone = sv.PolygonZone(...)

    def _get_centroid(self, xyxy):
        x1, y1, x2, y2 = xyxy
        return ((x1 + x2) / 2, (y1 + y2) / 2)

    def _calculate_distance(self, pt1, pt2):
        return math.sqrt((pt2[0] - pt1[0])**2 + (pt2[1] - pt1[1])**2)

    def update(self, tracked_detections, current_time):
        """
        Updates parking timers and detects illegal parking violations.
        """
        current_ids = set()
        
        if len(tracked_detections) == 0:
            return self.violators

        for tracker_id, xyxy in zip(tracked_detections.tracker_id, tracked_detections.xyxy):
            if tracker_id is None:
                continue
                
            current_ids.add(tracker_id)
            centroid = self._get_centroid(xyxy)
            
            if tracker_id not in self.initial_positions:
                # Record the time and position when first seen
                self.initial_positions[tracker_id] = (current_time, centroid)
            else:
                start_time, start_centroid = self.initial_positions[tracker_id]
                
                # Check if it has moved from initial position
                dist = self._calculate_distance(start_centroid, centroid)
                
                if dist > self.distance_threshold:
                    # It moved! Reset the timer and starting position
                    self.initial_positions[tracker_id] = (current_time, centroid)
                else:
                    # Has it been stationary for longer than threshold?
                    elapsed_time = current_time - start_time
                    if elapsed_time > self.time_threshold_sec:
                        self.violators.add(tracker_id)

        # Cleanup old IDs
        stale_ids = set(self.initial_positions.keys()) - current_ids
        for s_id in stale_ids:
            del self.initial_positions[s_id]

        return self.violators
