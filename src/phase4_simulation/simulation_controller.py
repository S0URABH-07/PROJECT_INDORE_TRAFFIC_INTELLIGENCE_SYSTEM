import pygame
import sys
import time
import random
from .intersection_gui import IntersectionGUI

class Pedestrian:
    def __init__(self, zone):
        self.zone = zone
        self.radius = 4
        self.color = (255, 165, 0) # Orange
        self.speed = random.uniform(1.0, 2.5)
        
        if zone == 'Top':
            self.x = random.choice([250, 550]) 
            self.y = random.randint(265, 295)  
            self.dx = self.speed if self.x == 250 else -self.speed
            self.dy = 0
            self.target_x = 550 if self.x == 250 else 250
        elif zone == 'Bottom':
            self.x = random.choice([250, 550])
            self.y = random.randint(505, 535)
            self.dx = self.speed if self.x == 250 else -self.speed
            self.dy = 0
            self.target_x = 550 if self.x == 250 else 250
        elif zone == 'Left':
            self.x = random.randint(265, 295)
            self.y = random.choice([250, 550]) 
            self.dx = 0
            self.dy = self.speed if self.y == 250 else -self.speed
            self.target_y = 550 if self.y == 250 else 250
        elif zone == 'Right':
            self.x = random.randint(505, 535)
            self.y = random.choice([250, 550])
            self.dx = 0
            self.dy = self.speed if self.y == 250 else -self.speed
            self.target_y = 550 if self.y == 250 else 250
            
    def move(self):
        self.x += self.dx
        self.y += self.dy
        
    def has_crossed(self):
        if self.dx > 0 and self.x >= self.target_x: return True
        if self.dx < 0 and self.x <= self.target_x: return True
        if self.dy > 0 and self.y >= self.target_y: return True
        if self.dy < 0 and self.y <= self.target_y: return True
        return False

class Vehicle:
    def __init__(self, direction, is_emergency=False):
        self.direction = direction
        self.is_emergency = is_emergency
        self.w = 20 if direction in ['North', 'South'] else 40
        self.h = 40 if direction in ['North', 'South'] else 20
        
        self.rogue_type = 'none'
        if not self.is_emergency:
            rand = random.random()
            if rand < 0.05:
                self.rogue_type = 'speeding'
            elif rand < 0.10:
                self.rogue_type = 'wrong_side'
                
        if self.rogue_type == 'wrong_side':
            if direction in ['North', 'South']:
                self.w, self.h = 14, 28
            else:
                self.w, self.h = 28, 14
                
        self.rogue_zebra = (self.rogue_type == 'none' and not self.is_emergency and random.random() < 0.05)
        self.violating_zebra = False
        self.violating_speed = False
        self.violating_wrong_side = False
        self.speed_x = 0
        self.speed_y = 0
        
        if self.is_emergency:
            self.color = (255, 0, 0)
            self.speed = 7.0
        elif self.rogue_type == 'speeding':
            self.color = (255, 140, 0) # Orange
            self.speed = 5.0
        else:
            self.color = (random.randint(50, 255), random.randint(50, 255), random.randint(50, 255))
            self.speed = random.uniform(3.0, 6.0)
            if self.color[0] > 200 and self.color[1] < 100 and self.color[2] < 100:
                self.color = (0, 0, 255)
        
        if direction == 'North':
            if self.rogue_type == 'wrong_side': self.x = random.randint(310, 370)
            else: self.x = random.randint(410, 470)
            self.y = -self.h - 10
        elif direction == 'South':
            if self.rogue_type == 'wrong_side': self.x = random.randint(410, 470)
            else: self.x = random.randint(310, 370)
            self.y = 800 + 10
        elif direction == 'East':
            self.x = 800 + 10
            if self.rogue_type == 'wrong_side': self.y = random.randint(310, 370)
            else: self.y = random.randint(410, 470)
        elif direction == 'West':
            self.x = -self.w - 10
            if self.rogue_type == 'wrong_side': self.y = random.randint(410, 470)
            else: self.y = random.randint(310, 370)
            
    def get_rect(self):
        return pygame.Rect(self.x, self.y, self.w, self.h)

class SimulationController:
    def __init__(self):
        self.gui = IntersectionGUI()
        self.directions = ['North', 'East', 'South', 'West']
        self.current_green_idx = 0
        self.last_switch_time = time.time()
        self.green_interval = 3.0  # Initial base interval
        self.clearance_interval = 3.0 # seconds for all-red clearance
        self.state = 'Green'
        
        self.lights_state = {d: 'Red' for d in self.directions}
        self.lights_state[self.directions[self.current_green_idx]] = 'Green'
        
        self.emergency_mode = False
        self.emergency_lane = None
        self.resume_green_idx = 0
        
        self.vehicles = []
        self.spawn_timer = time.time()
        self.last_ambulance_time = time.time()
        self.pedestrians = []
        self.pedestrian_spawn_timer = time.time()

    def get_time_left_dict(self, current_time):
        time_left_dict = {}
        elapsed = current_time - self.last_switch_time
        avg_cycle_len = 6.0 + self.clearance_interval
        
        for i, d in enumerate(self.directions):
            if self.emergency_mode:
                if d == self.emergency_lane and self.lights_state[d] == 'Green':
                    time_left_dict[d] = float('inf') # Hold indefinitely
                else:
                    time_left_dict[d] = None
                continue
                
            phases_away = (i - self.current_green_idx) % len(self.directions)
            
            if self.state == 'Green':
                if phases_away == 0:
                    time_left_dict[d] = max(0, self.green_interval - elapsed)
                else:
                    wait_time = (self.green_interval - elapsed) + self.clearance_interval + (phases_away - 1) * avg_cycle_len
                    time_left_dict[d] = max(0, wait_time)
            elif self.state == 'Clearance':
                if phases_away == 0:
                    wait_time = (self.clearance_interval - elapsed) + 3 * avg_cycle_len
                    time_left_dict[d] = max(0, wait_time)
                else:
                    wait_time = (self.clearance_interval - elapsed) + (phases_away - 1) * avg_cycle_len
                    time_left_dict[d] = max(0, wait_time)
                
        return time_left_dict

    def is_ambulance_cleared(self, ambulance):
        # Coordinates past the intersection box
        if ambulance.direction == 'North' and ambulance.y > 540: return True
        if ambulance.direction == 'South' and ambulance.y < 260: return True
        if ambulance.direction == 'East' and ambulance.x < 260: return True
        if ambulance.direction == 'West' and ambulance.x > 540: return True
        return False

    def update_logic(self):
        current_time = time.time()
        
        # 1. Update Lights State Machine
        active_ambulance = next((v for v in self.vehicles if v.is_emergency), None)
        
        if active_ambulance and not self.is_ambulance_cleared(active_ambulance):
            if not self.emergency_mode:
                self.emergency_mode = True
                self.emergency_lane = active_ambulance.direction
                if self.state == 'Clearance':
                    self.resume_green_idx = (self.current_green_idx + 1) % len(self.directions)
                else:
                    self.resume_green_idx = self.current_green_idx
                
            target_lane = self.emergency_lane
            
            if self.lights_state[target_lane] != 'Green':
                # Force switch to target lane
                if self.state == 'Green':
                    self.state = 'Clearance'
                    self.last_switch_time = current_time
                    self.lights_state[self.directions[self.current_green_idx]] = 'Red'
                elif self.state == 'Clearance':
                    if current_time - self.last_switch_time > self.clearance_interval:
                        self.state = 'Green'
                        self.current_green_idx = self.directions.index(target_lane)
                        self.lights_state[target_lane] = 'Green'
            else:
                # Already green, hold it
                self.last_switch_time = current_time
        else:
            if self.emergency_mode:
                self.emergency_mode = False
                
                if self.current_green_idx == self.resume_green_idx:
                    # Ambulance was in the lane that was supposed to be green anyway
                    self.last_switch_time = current_time 
                    current_dir = self.directions[self.current_green_idx]
                    count = sum(1 for v in self.vehicles if v.direction == current_dir)
                    if count > 8:
                        self.green_interval = 9.0
                    elif count >= 5:
                        self.green_interval = 5.0
                    else:
                        self.green_interval = 3.0
                else:
                    # Immediately turn this lane Red and go to Clearance
                    self.state = 'Clearance'
                    self.last_switch_time = current_time
                    self.lights_state[self.directions[self.current_green_idx]] = 'Red'
                    # Set up current_green_idx so the next lane is the interrupted one
                    self.current_green_idx = (self.resume_green_idx - 1) % len(self.directions)
                
            # Normal cyclic operation
            if self.state == 'Green':
                if current_time - self.last_switch_time > self.green_interval:
                    self.state = 'Clearance'
                    self.last_switch_time = current_time
                    self.lights_state[self.directions[self.current_green_idx]] = 'Red'
            elif self.state == 'Clearance':
                if current_time - self.last_switch_time > self.clearance_interval:
                    self.state = 'Green'
                    self.last_switch_time = current_time
                    self.current_green_idx = (self.current_green_idx + 1) % len(self.directions)
                    new_dir = self.directions[self.current_green_idx]
                    self.lights_state[new_dir] = 'Green'
                    
                    # Density-Based Green Interval Calculation
                    count = sum(1 for v in self.vehicles if v.direction == new_dir)
                    if count > 8:
                        self.green_interval = 9.0
                    elif count >= 5:
                        self.green_interval = 5.0
                    else:
                        self.green_interval = 3.0

        # 2. Spawn Vehicles
        if current_time - self.spawn_timer > 0.8:
            self.spawn_timer = current_time
            
            # Predictably spawn an ambulance every 15 seconds
            wants_ambulance = (current_time - self.last_ambulance_time > 15.0)
            
            if wants_ambulance and not any(v.is_emergency for v in self.vehicles):
                # Try to spawn the ambulance
                d = random.choice(self.directions)
                new_v = Vehicle(d, is_emergency=True)
                spawn_rect = new_v.get_rect().inflate(20, 20)
                if not any(spawn_rect.colliderect(v.get_rect()) for v in self.vehicles):
                    self.vehicles.append(new_v)
                    self.last_ambulance_time = current_time
            else:
                # Normal civilian traffic spawn
                for d in random.sample(self.directions, random.randint(1, 3)):
                    new_v = Vehicle(d, is_emergency=False)
                    spawn_rect = new_v.get_rect().inflate(20, 20)
                    if not any(spawn_rect.colliderect(v.get_rect()) for v in self.vehicles):
                        self.vehicles.append(new_v)

        # 3. Move Vehicles
        rects = [v.get_rect() for v in self.vehicles]
        stop_lines = {
            'North': 260, # y < 260
            'South': 540, # y > 540
            'East': 540,  # x > 540
            'West': 260   # x < 260
        }
        
        for i, v in enumerate(self.vehicles):
            dx = dy = 0
            if v.direction == 'North': dy = v.speed
            elif v.direction == 'South': dy = -v.speed
            elif v.direction == 'East': dx = -v.speed
            elif v.direction == 'West': dx = v.speed
            
            next_rect = v.get_rect().move(dx, dy)
            can_move = True
            
            # Check Light (Ambulance ignores red light if it wants to, but let's make it obey the Clearance phase to avoid crashing!)
            # In our logic, the system forces Green for the ambulance, so it will wait for the 3s clearance if it's Red.
            if self.lights_state[v.direction] == 'Red' and getattr(v, 'rogue_type', 'none') != 'wrong_side':
                target_stop = stop_lines[v.direction]
                if getattr(v, 'rogue_zebra', False):
                    target_stop += 10 if v.direction in ['North', 'West'] else -10
                    
                if v.direction == 'North' and v.y + v.h <= target_stop and next_rect.bottom >= target_stop:
                    v.y = target_stop - v.h
                    can_move = False
                elif v.direction == 'South' and v.y >= target_stop and next_rect.top <= target_stop:
                    v.y = target_stop
                    can_move = False
                elif v.direction == 'East' and v.x >= target_stop and next_rect.left <= target_stop:
                    v.x = target_stop
                    can_move = False
                elif v.direction == 'West' and v.x + v.w <= target_stop and next_rect.right >= target_stop:
                    v.x = target_stop - v.w
                    can_move = False
                    
            if not can_move:
                v.speed_x = 0
                v.speed_y = 0
                continue

            # Check Vehicle Collisions
            dodge_dx = dodge_dy = 0
            collided = False
            for j, other_v in enumerate(self.vehicles):
                if i != j:
                    is_in_front = False
                    if v.direction == 'North' and other_v.y > v.y: is_in_front = True
                    elif v.direction == 'South' and other_v.y < v.y: is_in_front = True
                    elif v.direction == 'East' and other_v.x < v.x: is_in_front = True
                    elif v.direction == 'West' and other_v.x > v.x: is_in_front = True
                    
                    if is_in_front:
                        buffer_rect = v.get_rect().move(dx, dy)
                        if v.direction == 'North': buffer_rect.height += 20
                        elif v.direction == 'South': buffer_rect.y -= 20; buffer_rect.height += 20
                        elif v.direction == 'East': buffer_rect.x -= 20; buffer_rect.width += 20
                        elif v.direction == 'West': buffer_rect.width += 20
                        
                        if buffer_rect.colliderect(other_v.get_rect()):
                            collided = True
                            if getattr(v, 'rogue_type', 'none') in ['speeding', 'wrong_side']:
                                if v.direction in ['North', 'South']:
                                    dodge_dx = -4 if v.x + v.w/2 < other_v.x + other_v.w/2 else 4
                                    dy = 0
                                elif v.direction in ['East', 'West']:
                                    dodge_dy = -4 if v.y + v.h/2 < other_v.y + other_v.h/2 else 4
                                    dx = 0
                            else:
                                dx = dy = 0
                            break
                            
            if collided and getattr(v, 'rogue_type', 'none') in ['speeding', 'wrong_side']:
                dodge_rect = v.get_rect().move(dodge_dx, dodge_dy)
                can_dodge = True
                if v.direction in ['North', 'South'] and not (260 < v.x + dodge_dx < 540 - v.w): can_dodge = False
                if v.direction in ['East', 'West'] and not (260 < v.y + dodge_dy < 540 - v.h): can_dodge = False
                
                if can_dodge:
                    for j, other_v in enumerate(self.vehicles):
                        if i != j and dodge_rect.colliderect(other_v.get_rect()):
                            can_dodge = False
                            break
                
                if can_dodge:
                    dx, dy = dodge_dx, dodge_dy
                else:
                    dx = dy = 0
            
            # Additional safety: hard physical check for any overlap. 
            if dx != 0 or dy != 0:
                future = v.get_rect().move(dx, dy)
                if any(i != j and future.colliderect(self.vehicles[j].get_rect()) for j in range(len(self.vehicles))):
                    dx = dy = 0
            
            v.speed_x = dx
            v.speed_y = dy
            v.x += dx
            v.y += dy
            rects[i] = v.get_rect()
                
        zebra_rects = {
            'North': pygame.Rect(300, 260, 200, 40), # Top Zebra
            'South': pygame.Rect(300, 500, 200, 40), # Bottom Zebra
            'East': pygame.Rect(500, 300, 40, 200),  # Right Zebra
            'West': pygame.Rect(260, 300, 40, 200)   # Left Zebra
        }
        
        for v in self.vehicles:
            v.violating_zebra = False
            v.violating_speed = False
            v.violating_wrong_side = False
            
            if self.lights_state[v.direction] == 'Red':
                if v.get_rect().colliderect(zebra_rects[v.direction]):
                    v.violating_zebra = True
                    
            # Intersection box check
            if 260 < v.x < 540 and 260 < v.y < 540:
                if getattr(v, 'speed', 0) > 8.0:
                    v.violating_speed = True
                
                center_x = v.x + v.w/2
                center_y = v.y + v.h/2
                if v.direction == 'North' and center_x < 400: v.violating_wrong_side = True
                elif v.direction == 'South' and center_x > 400: v.violating_wrong_side = True
                elif v.direction == 'East' and center_y < 400: v.violating_wrong_side = True
                elif v.direction == 'West' and center_y > 400: v.violating_wrong_side = True

        # 3.5 Pedestrian Spawning and Movement
        if current_time - getattr(self, 'pedestrian_spawn_timer', 0) > 1.0:
            self.pedestrian_spawn_timer = current_time
            safe_zones = []
            if self.lights_state['North'] == 'Green' or self.lights_state['South'] == 'Green':
                safe_zones.extend(['Left', 'Right'])
            elif self.lights_state['East'] == 'Green' or self.lights_state['West'] == 'Green':
                safe_zones.extend(['Top', 'Bottom'])
                
            if safe_zones and random.random() < 0.6: 
                zone = random.choice(safe_zones)
                self.pedestrians.append(Pedestrian(zone))
                
        for p in getattr(self, 'pedestrians', [])[:]:
            p.move()
            if p.has_crossed():
                self.pedestrians.remove(p)

        # 4. Remove off-screen vehicles
        self.vehicles = [v for v in self.vehicles if -100 < v.x < 900 and -100 < v.y < 900]

    def trigger_emergency(self):
        # Manual trigger from button spawns an ambulance from South immediately
        if not any(v.is_emergency for v in self.vehicles):
            new_v = Vehicle('South', is_emergency=True)
            self.vehicles.append(new_v)

    def run(self):
        clock = pygame.time.Clock()
        running = True
        
        while running:
            current_time = time.time()
            self.update_logic()
            
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.MOUSEBUTTONDOWN:
                    if self.btn_rect and self.btn_rect.collidepoint(event.pos):
                        self.trigger_emergency()
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_e:
                        self.trigger_emergency()

            time_left_dict = self.get_time_left_dict(current_time)
            
            counts = {d: 0 for d in self.directions}
            for v in self.vehicles:
                counts[v.direction] += 1
                
            vehicles_data = [{'x': v.x, 'y': v.y, 'w': v.w, 'h': v.h, 'color': v.color, 'is_emergency': v.is_emergency, 'violating_zebra': getattr(v, 'violating_zebra', False), 'violating_speed': getattr(v, 'violating_speed', False), 'violating_wrong_side': getattr(v, 'violating_wrong_side', False)} for v in self.vehicles]
            pedestrians_data = [{'x': p.x, 'y': p.y, 'color': p.color, 'radius': p.radius} for p in getattr(self, 'pedestrians', [])]

            self.btn_rect = self.gui.render(self.lights_state, time_left_dict, counts, vehicles_data, self.emergency_mode, pedestrians=pedestrians_data)
            
            clock.tick(60)
            
        pygame.quit()

if __name__ == "__main__":
    app = SimulationController()
    app.run()
