import numpy as np

class WrongSideDetector:
    def __init__(self):
        """
        Traffic flow logic:
        Top to Bottom -> Right Direction
        Bottom to Top -> Wrong Direction
        """
        self.start_positions = {}  # tracker_id -> (start_x, start_y)
        self.violators = set()

    def _get_centroid(self, xyxy):
        x1, y1, x2, y2 = xyxy
        return ((x1 + x2) / 2, (y1 + y2) / 2)

    def update(self, tracked_detections):
        """
        Updates tracking history and detects wrong side violations.
        """
        current_ids = set()
        
        if len(tracked_detections) == 0:
            return self.violators

        for tracker_id, xyxy in zip(tracked_detections.tracker_id, tracked_detections.xyxy):
            if tracker_id is None:
                continue
                
            current_ids.add(tracker_id)
            centroid = self._get_centroid(xyxy)
            
            # Store the absolute first position we see for this ID
            if tracker_id not in self.start_positions:
                self.start_positions[tracker_id] = centroid
                continue
            
            start_y = self.start_positions[tracker_id][1]
            current_y = centroid[1]
            
            # Calculate absolute displacement since the vehicle appeared
            dy = current_y - start_y
            
            # If dy is less than -80, the vehicle has moved UPWARDS by 80 pixels
            # from where it started. This filters out all minor jitters.
            if dy < -80:
                self.violators.add(tracker_id)

        # Cleanup old IDs to prevent memory leaks
        stale_ids = set(self.start_positions.keys()) - current_ids
        for s_id in stale_ids:
            del self.start_positions[s_id]
            if s_id in self.violators:
                self.violators.remove(s_id)

        return self.violators
