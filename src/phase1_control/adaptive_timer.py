class AdaptiveTimer:
    def __init__(self, base_time=30, max_time=60):
        self.base_time = base_time
        self.max_time = max_time
        self.current_time = 0
        
    def calculate_green_time(self, vehicle_count):
        """
        Calculates how long the green light should stay on based on the number of vehicles waiting.
        Rules (from user):
        - >= 20 vehicles -> 30s
        - >= 10 vehicles -> 20s
        - >= 5 vehicles -> 10s
        - < 5 vehicles -> Base time (let's say 5s or maybe default to 10s)
        """
        if vehicle_count >= 20:
            assigned_time = 30
        elif vehicle_count >= 10:
            assigned_time = 20
        elif vehicle_count >= 5:
            assigned_time = 10
        else:
            assigned_time = 5 # Default minimal time
            
        # Only set if we need a refresh or starting new
        self.current_time = assigned_time
            
        return self.current_time
        
    def tick(self, dt):
        """Decreases current time by delta time (dt in seconds)"""
        if self.current_time > 0:
            self.current_time = max(0.0, self.current_time - dt)
        return int(self.current_time)

    def get_status_text(self, vehicle_count, is_emergency=False):
        """Generates a text displaying current timer info."""
        if is_emergency:
            return f"🚨 Emergency vehicle - Auto Green Signal 🚨"
            
        return f"Density: {vehicle_count} Cars | Green Signal: {int(self.current_time)} Secs"

if __name__ == "__main__":
    import time
    
    timer = AdaptiveTimer(base_time=30, max_time=60)
    print("🚦 Standalone Adaptive Timer Simulation Demo 🚦")
    print("-------------------------------------------------")
    
    # Test cases with different vehicle densities
    test_scenarios = [2, 6, 12, 22]
    for count in test_scenarios:
        green_time = timer.calculate_green_time(count)
        status = timer.get_status_text(count)
        print(f"Waiting Vehicles: {count:2d} | Calculated Green Time: {green_time}s")
        print(f"HUD Status Text:  \"{status}\"\n")
        
    print("⏰ Simulating real-time countdown for 5 seconds...")
    timer.current_time = 5.0
    while timer.current_time > 0:
        remaining = timer.tick(1.0)
        print(f"Countdown: {remaining}s left...")
        time.sleep(0.5)  # Speeds up display but counts down nicely
        
    print("\nEmergency Vehicle test case:")
    status_em = timer.get_status_text(vehicle_count=0, is_emergency=True)
    print(f"HUD Status Text:  \"{status_em}\"")

