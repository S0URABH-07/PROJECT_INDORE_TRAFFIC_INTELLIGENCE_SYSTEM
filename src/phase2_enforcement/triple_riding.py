import numpy as np

class TripleRidingDetector:
    def __init__(self):
        self.violators = set()
        
        # Only check class 3 (Motorcycle) and class 0 (Person)
        self.motorcycle_class_id = 3
        self.person_class_id = 0

    def _calculate_iou(self, box1, box2):
        """ Calculate Intersection over Union (IoU) of two bounding boxes. """
        x1_inter = max(box1[0], box2[0])
        y1_inter = max(box1[1], box2[1])
        x2_inter = min(box1[2], box2[2])
        y2_inter = min(box1[3], box2[3])

        if x2_inter < x1_inter or y2_inter < y1_inter:
            return 0.0

        inter_area = (x2_inter - x1_inter) * (y2_inter - y1_inter)
        box1_area = (box1[2] - box1[0]) * (box1[3] - box1[1])
        box2_area = (box2[2] - box2[0]) * (box2[3] - box2[1])
        union_area = box1_area + box2_area - inter_area

        return inter_area / union_area if union_area > 0 else 0

    def _is_inside_or_overlapping(self, person_box, bike_box, threshold=0.1):
        """ Check if a person is riding the bike """
        # We can use IoU or check if person's centroid is inside the bike's upper boundary
        iou = self._calculate_iou(person_box, bike_box)
        
        # A simpler alternative: if person box intersects bike box significantly
        # or person's bottom edge is inside the bike box
        px_min, py_min, px_max, py_max = person_box
        bx_min, by_min, bx_max, by_max = bike_box
        
        person_centroid_x = (px_min + px_max) / 2
        
        # Check horizontal bounds loosely
        if bx_min - 20 <= person_centroid_x <= bx_max + 20:
            # Check overlap mathematically
            if iou > threshold:
                return True
                
        return False

    def update(self, tracked_detections):
        """
        Find instances where 3 or more persons map to a single motorcycle.
        """
        if len(tracked_detections) == 0:
            return self.violators

        motorcycles = tracked_detections[np.isin(tracked_detections.class_id, [self.motorcycle_class_id])]
        persons = tracked_detections[np.isin(tracked_detections.class_id, [self.person_class_id])]

        # No bikes or no people, return
        if len(motorcycles) == 0 or len(persons) == 0:
            return self.violators

        # Iterate over motorcycles
        for i in range(len(motorcycles.xyxy)):
            bike_box = motorcycles.xyxy[i]
            bike_id = motorcycles.tracker_id[i] if motorcycles.tracker_id is not None else None
            
            if bike_id is None:
                continue

            riders_count = 0
            
            # Check all persons against this bike
            for p_box in persons.xyxy:
                if self._is_inside_or_overlapping(p_box, bike_box):
                    riders_count += 1
            
            if riders_count >= 3:
                self.violators.add(bike_id)

        return self.violators
