import pygame
import sys
import time

# Colors
GRASS_GREEN = (34, 139, 34)
ROAD_GRAY = (80, 80, 80)
WHITE = (255, 255, 255)
YELLOW = (255, 215, 0)
RED = (255, 0, 0)
GREEN = (0, 255, 0)
BLACK = (0, 0, 0)
DARK_RED = (100, 0, 0)
DARK_GREEN = (0, 100, 0)

class IntersectionGUI:
    def __init__(self, width=800, height=800):
        pygame.init()
        self.width = width
        self.height = height
        self.screen = pygame.display.set_mode((self.width, self.height))
        pygame.display.set_caption("Phase 4: Traffic Intersection Simulation")
        self.font = pygame.font.SysFont(None, 40)
        self.small_font = pygame.font.SysFont(None, 24)
        self.extra_small_font = pygame.font.SysFont(None, 20)
        
        # Road parameters
        self.road_w = 200
        self.center_x = self.width // 2
        self.center_y = self.height // 2
        
        # Calculate road boundaries
        self.road_left = self.center_x - self.road_w // 2
        self.road_right = self.center_x + self.road_w // 2
        self.road_top = self.center_y - self.road_w // 2
        self.road_bottom = self.center_y + self.road_w // 2

    def draw_background(self):
        self.screen.fill(GRASS_GREEN)
        
        # Draw roads (Vertical and Horizontal)
        pygame.draw.rect(self.screen, ROAD_GRAY, (self.road_left, 0, self.road_w, self.height))
        pygame.draw.rect(self.screen, ROAD_GRAY, (0, self.road_top, self.width, self.road_w))
        
        # Draw dividers (dashed lines)
        dash_length = 20
        # Vertical divider
        for y in range(0, self.height, dash_length * 2):
            if y < self.road_top or y > self.road_bottom:
                pygame.draw.rect(self.screen, YELLOW, (self.center_x - 2, y, 4, dash_length))
        # Horizontal divider
        for x in range(0, self.width, dash_length * 2):
            if x < self.road_left or x > self.road_right:
                pygame.draw.rect(self.screen, YELLOW, (x, self.center_y - 2, dash_length, 4))
                
        # Draw Zebra Crossings
        z_width = 40
        z_lines = 8
        spacing = self.road_w // z_lines
        
        # Top Zebra
        for i in range(z_lines):
            pygame.draw.rect(self.screen, WHITE, (self.road_left + i*spacing + 2, self.road_top - z_width, spacing - 4, z_width))
        # Bottom Zebra
        for i in range(z_lines):
            pygame.draw.rect(self.screen, WHITE, (self.road_left + i*spacing + 2, self.road_bottom, spacing - 4, z_width))
        # Left Zebra
        for i in range(z_lines):
            pygame.draw.rect(self.screen, WHITE, (self.road_left - z_width, self.road_top + i*spacing + 2, z_width, spacing - 4))
        # Right Zebra
        for i in range(z_lines):
            pygame.draw.rect(self.screen, WHITE, (self.road_right, self.road_top + i*spacing + 2, z_width, spacing - 4))

    def draw_light(self, x, y, state, time_left):
        # Single light circle
        color = RED if state == 'Red' else GREEN
        radius = 20
        pygame.draw.circle(self.screen, color, (x, y), radius)
        # White border
        pygame.draw.circle(self.screen, WHITE, (x, y), radius, width=3)
        
        # Draw Timer
        if time_left is not None:
            text = "HOLD" if time_left == float('inf') else f"{int(time_left)}s"
            time_surf = self.small_font.render(text, True, WHITE)
            time_rect = time_surf.get_rect(midtop=(x, y + radius + 4))
            
            # Background for timer text
            bg_rect = time_rect.copy()
            bg_rect.inflate_ip(6, 6)
            pygame.draw.rect(self.screen, BLACK, bg_rect, border_radius=3)
            self.screen.blit(time_surf, time_rect)

    def draw_vehicles(self, vehicles):
        for v in vehicles:
            rect = pygame.Rect(v['x'], v['y'], v['w'], v['h'])
            pygame.draw.rect(self.screen, v['color'], rect, border_radius=3)
            # Outline
            pygame.draw.rect(self.screen, BLACK, rect, width=1, border_radius=3)
            
            # Draw 'A' for Ambulance
            if v.get('is_emergency'):
                text_surf = self.extra_small_font.render("A", True, WHITE)
                text_rect = text_surf.get_rect(center=rect.center)
                self.screen.blit(text_surf, text_rect)
                
            # Zebra violation
            if v.get('violating_zebra'):
                if int(time.time() * 4) % 2 == 0:
                    pygame.draw.rect(self.screen, RED, rect.inflate(6, 6), width=3, border_radius=3)
                    alert_surf = self.extra_small_font.render("VIOLATION", True, RED)
                    alert_rect = alert_surf.get_rect(midbottom=(rect.centerx, rect.top - 5))
                    self.screen.blit(alert_surf, alert_rect)
            elif v.get('violating_wrong_side'):
                if int(time.time() * 4) % 2 == 0:
                    PURPLE = (200, 0, 255)
                    pygame.draw.rect(self.screen, PURPLE, rect.inflate(6, 6), width=3, border_radius=3)
                    alert_surf = self.extra_small_font.render("WRONG SIDE", True, PURPLE)
                    alert_rect = alert_surf.get_rect(midbottom=(rect.centerx, rect.top - 5))
                    self.screen.blit(alert_surf, alert_rect)
            elif v.get('violating_speed'):
                if int(time.time() * 4) % 2 == 0:
                    ORANGE = (255, 140, 0)
                    pygame.draw.rect(self.screen, ORANGE, rect.inflate(6, 6), width=3, border_radius=3)
                    alert_surf = self.extra_small_font.render("SPEEDING", True, ORANGE)
                    alert_rect = alert_surf.get_rect(midbottom=(rect.centerx, rect.top - 5))
                    self.screen.blit(alert_surf, alert_rect)

    def draw_counters(self, counts):
        # Place counters cleanly in the 4 grassy corners
        positions = {
            'North': (self.road_right + 15, self.road_top - 30),      # Top-Right grass
            'South': (self.road_left - 95, self.road_bottom + 15),    # Bottom-Left grass
            'East': (self.road_right + 15, self.road_bottom + 15),    # Bottom-Right grass
            'West': (self.road_left - 95, self.road_top - 30)         # Top-Left grass
        }
        
        for direction, count in counts.items():
            pos = positions.get(direction)
            if pos:
                text_surf = self.small_font.render(f"Cars: {count}", True, WHITE)
                bg_rect = text_surf.get_rect(topleft=pos)
                bg_rect.inflate_ip(16, 10) # Add padding
                
                # Draw sleek pill badge
                pygame.draw.rect(self.screen, (40, 40, 40), bg_rect, border_radius=12)
                pygame.draw.rect(self.screen, (100, 100, 100), bg_rect, width=2, border_radius=12)
                
                # Center text inside the inflated rect
                text_rect = text_surf.get_rect(center=bg_rect.center)
                self.screen.blit(text_surf, text_rect)

    def draw_emergency_button(self):
        # Draw a manual override button on the UI
        btn_rect = pygame.Rect(self.width - 220, 20, 200, 50)
        pygame.draw.rect(self.screen, RED, btn_rect, border_radius=10)
        pygame.draw.rect(self.screen, WHITE, btn_rect, width=3, border_radius=10)
        
        text_surf = self.small_font.render("EMERGENCY OVERRIDE", True, WHITE)
        text_rect = text_surf.get_rect(center=btn_rect.center)
        self.screen.blit(text_surf, text_rect)
        return btn_rect

    def render(self, lights_state, time_left, counts, vehicles, emergency_mode=False, pedestrians=None):
        self.draw_background()
        
        if pedestrians:
            for p in pedestrians:
                pygame.draw.circle(self.screen, p['color'], (int(p['x']), int(p['y'])), p['radius'])
                
        self.draw_vehicles(vehicles)
        
        # Positions for traffic lights (centered on the lane and exactly over the middle of the zebra crossing)
        self.draw_light(450, 280, lights_state.get('North', 'Red'), time_left.get('North')) # North lane (East side)
        self.draw_light(350, 520, lights_state.get('South', 'Red'), time_left.get('South')) # South lane (West side)
        self.draw_light(520, 450, lights_state.get('East', 'Red'), time_left.get('East'))   # East lane (South side)
        self.draw_light(280, 350, lights_state.get('West', 'Red'), time_left.get('West'))   # West lane (North side)
        
        self.draw_counters(counts)
        btn_rect = self.draw_emergency_button()
        
        if emergency_mode:
            em_text = self.font.render("EMERGENCY MODE ACTIVE", True, RED)
            bg_rect = em_text.get_rect(center=(self.center_x, 40))
            bg_rect.inflate_ip(20, 10)
            pygame.draw.rect(self.screen, BLACK, bg_rect)
            self.screen.blit(em_text, em_text.get_rect(center=(self.center_x, 40)))
            
        pygame.display.flip()
        return btn_rect
