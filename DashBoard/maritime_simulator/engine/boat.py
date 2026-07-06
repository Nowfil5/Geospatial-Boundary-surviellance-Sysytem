import asyncio
import time
import math
import random
from core.models import BoatStatus, calculate_checksum
from core.transport import TransportLayer
import global_land_mask as globe

class VirtualBoat:
    def __init__(self, boat_id: str, start_lat: float, start_lon: float):
        self.boat_id = boat_id
        self.lat = start_lat
        self.lon = start_lon
        self.status = BoatStatus.NORMAL
        self.seq_num = 1
        self.tx_interval = random.uniform(3.0, 6.0)
        
        # Realistic Movement Properties
        self.activity_state = "CRUISING" # CRUISING or FISHING
        self.speed_knots = random.uniform(10.0, 15.0)
        self.heading_degrees = random.uniform(0, 360)
        self.target_heading = self.heading_degrees
        self.last_update_time = time.time()

    # def _update_movement(self):
    #     current_time = time.time()
    #     dt = current_time - self.last_update_time
    #     self.last_update_time = current_time

    #     # --- Behavioral Simulation ---
    #     # 5% chance to change their current activity
    #     if random.random() < 0.05:
    #         self.activity_state = random.choice(["CRUISING", "FISHING"])
            
    #         if self.activity_state == "CRUISING":
    #             self.speed_knots = random.uniform(8.0, 18.0) # Fast
    #             self.target_heading = (self.heading_degrees + random.uniform(-30, 30)) % 360 # Relatively straight
    #         else: # FISHING
    #             self.speed_knots = random.uniform(1.0, 4.0) # Slow loitering
    #             self.target_heading = (self.heading_degrees + random.uniform(-120, 120)) % 360 # Erratic turning

    #     # Smoothly steer current heading towards target heading
    #     diff = (self.target_heading - self.heading_degrees + 180) % 360 - 180
    #     self.heading_degrees = (self.heading_degrees + (diff * 0.2)) % 360 # Turn 20% towards target per tick

    #     # --- Kinematics ---
    #     speed_ms = self.speed_knots * 0.51444
    #     distance_m = speed_ms * dt

    #     # Convert meters to decimal degrees (approximate)
    #     lat_movement = (distance_m * math.cos(math.radians(self.heading_degrees))) / 111320.0
    #     lon_movement = (distance_m * math.sin(math.radians(self.heading_degrees))) / (111320.0 * math.cos(math.radians(self.lat)))

    #     self.lat += lat_movement
    #     self.lon += lon_movement


    def _update_movement(self):
        current_time = time.time()
        dt = current_time - self.last_update_time
        self.last_update_time = current_time

        # --- Behavioral Simulation ---
        if random.random() < 0.05:
            self.activity_state = random.choice(["CRUISING", "FISHING"])
            
            if self.activity_state == "CRUISING":
                self.speed_knots = random.uniform(8.0, 18.0) 
                self.target_heading = (self.heading_degrees + random.uniform(-30, 30)) % 360 
            else: 
                self.speed_knots = random.uniform(1.0, 4.0) 
                self.target_heading = (self.heading_degrees + random.uniform(-120, 120)) % 360 

        diff = (self.target_heading - self.heading_degrees + 180) % 360 - 180
        self.heading_degrees = (self.heading_degrees + (diff * 0.2)) % 360 

        # --- Kinematics ---
        speed_ms = self.speed_knots * 0.51444
        TIME_MULTIPLIER = 100.0  # Keep our visual speed boost
        distance_m = speed_ms * dt * TIME_MULTIPLIER

        lat_movement = (distance_m * math.cos(math.radians(self.heading_degrees))) / 111320.0
        lon_movement = (distance_m * math.sin(math.radians(self.heading_degrees))) / (111320.0 * math.cos(math.radians(self.lat)))

        # 🚀 LOOK-AHEAD COASTAL COLLISION DETECTION 🚀
        next_lat = self.lat + lat_movement
        next_lon = self.lon + lon_movement

        if globe.is_land(next_lat, next_lon):
            # COASTAL IMPACT DETECTED! 
            # 1. Do not apply the movement (stay at current lat/lon)
            # 2. Reverse heading by 180 degrees to bounce off the coast
            self.heading_degrees = (self.heading_degrees + 180) % 360
            self.target_heading = self.heading_degrees
        else:
            # Safe water: Apply the movement
            self.lat = next_lat
            self.lon = next_lon


    def _build_packet(self) -> str:
        timestamp = int(time.time())
        payload = f"{self.seq_num},{self.boat_id},{timestamp},{self.lat:.6f},{self.lon:.6f},{self.status.value}"
        checksum = calculate_checksum(payload)
        self.seq_num += 1
        return f"{payload},{checksum}"

    async def run(self, transport: TransportLayer):
        while True:
            self._update_movement()
            packet = self._build_packet()
            await transport.send_packet(packet)
            await asyncio.sleep(self.tx_interval)