import time
import sys
sys.path.append('src')
from phase4_simulation.simulation_controller import SimulationController

ctrl = SimulationController()
print("Initial state:", ctrl.lights_state)

# Spawn an ambulance from West
from phase4_simulation.simulation_controller import Vehicle
amb = Vehicle('West', is_emergency=True)
ctrl.vehicles.append(amb)

print("\nAmbulance spawned from West.")
for _ in range(5):
    ctrl.update_logic()
    print("State:", ctrl.state, "| Lights:", ctrl.lights_state)
    time.sleep(0.1)

# Fast forward 4 seconds
print("\nFast forwarding 3.1 seconds...")
ctrl.last_switch_time -= 3.1
ctrl.update_logic()
print("State:", ctrl.state, "| Lights:", ctrl.lights_state)

print("\nAmbulance clears intersection...")
amb.x = 900 # Move it off screen
ctrl.update_logic()
print("State:", ctrl.state, "| Lights:", ctrl.lights_state)

print("\nFast forwarding 3.1 seconds...")
ctrl.last_switch_time -= 3.1
ctrl.update_logic()
print("State:", ctrl.state, "| Lights:", ctrl.lights_state)
