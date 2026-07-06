import asyncio
import socket
import time
import math
import random
import os
from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, Optional, Protocol

# ==========================================
# COMMON CORE (Shared by Sim & Receiver)
# ==========================================

class BoatStatus(str, Enum):
    NORMAL = "NORMAL"
    WARNING = "WARNING"
    SOS = "SOS"
    OFFLINE = "OFFLINE"
    LOST_SIGNAL = "LOST_SIGNAL"

def calculate_checksum(payload: str) -> str:
    """Calculates an NMEA-style XOR checksum for the payload."""
    checksum = 0
    for char in payload:
        checksum ^= ord(char)
    return f"{checksum:02X}"

# ==========================================
# 1. COMMUNICATION ABSTRACTION LAYER
# ==========================================

class TransportLayer(Protocol):
    """Protocol defining how components talk to each other."""
    async def send_packet(self, packet: str) -> None: ...
    async def receive_packet(self) -> str: ...

class AsyncQueueTransport:
    """In-memory transport for the simulator. Replace with SerialLoRaTransport later."""
    def __init__(self):
        self._queue = asyncio.Queue()

    async def send_packet(self, packet: str) -> None:
        await self._queue.put(packet)

    async def receive_packet(self) -> str:
        return await self._queue.get()


class HybridTransport:
    """Broadcasts to UI via UDP while feeding the local terminal via Queue."""
    def __init__(self, ui_host="127.0.0.1", ui_port=5005):
        self._queue = asyncio.Queue()
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.ui_host = ui_host
        self.ui_port = ui_port

    async def send_packet(self, packet: str) -> None:
        await self._queue.put(packet) # Feed the terminal receiver
        # Broadcast to Tkinter Dashboard
        self.sock.sendto(packet.encode('utf-8'), (self.ui_host, self.ui_port)) 

    async def receive_packet(self) -> str:
        return await self._queue.get()
# ==========================================
# 2. VIRTUAL BOAT SIMULATION ENGINE
# ==========================================

class VirtualBoat:
    def __init__(self, boat_id: str, start_lat: float, start_lon: float):
        self.boat_id = boat_id
        self.lat = start_lat
        self.lon = start_lon
        self.status = BoatStatus.NORMAL
        self.seq_num = 1
        self.tx_interval = random.uniform(3.0, 6.0) # Transmit every 3-6 seconds
        
        # Real movement parameters
        self.speed_knots = random.uniform(5.0, 15.0)
        self.heading_degrees = random.uniform(0, 360)
        self.last_update_time = time.time()

    def _update_movement(self):
        """Simulates realistic gradual movement."""
        current_time = time.time()
        dt = current_time - self.last_update_time
        self.last_update_time = current_time

        # 1 knot = 0.51444 meters/second
        speed_ms = self.speed_knots * 0.51444
        distance_m = speed_ms * dt

        # Rough approximation: 1 degree lat = ~111,320 meters
        lat_movement = (distance_m * math.cos(math.radians(self.heading_degrees))) / 111320.0
        lon_movement = (distance_m * math.sin(math.radians(self.heading_degrees))) / (111320.0 * math.cos(math.radians(self.lat)))

        self.lat += lat_movement
        self.lon += lon_movement

        # Add a slight random drift to heading (simulate waves/steering)
        self.heading_degrees = (self.heading_degrees + random.uniform(-5, 5)) % 360

    def _build_packet(self) -> str:
        """Constructs the unified packet schema."""
        timestamp = int(time.time())
        # Schema: SEQ,BOAT_ID,TIMESTAMP,LAT,LON,STATUS
        payload = f"{self.seq_num},{self.boat_id},{timestamp},{self.lat:.6f},{self.lon:.6f},{self.status.value}"
        checksum = calculate_checksum(payload)
        full_packet = f"{payload},{checksum}"
        self.seq_num += 1
        return full_packet

    async def run(self, transport: TransportLayer):
        """Independent asynchronous node loop."""
        while True:
            self._update_movement()
            packet = self._build_packet()
            await transport.send_packet(packet)
            await asyncio.sleep(self.tx_interval)

# ==========================================
# 3. FAULT INJECTION SYSTEM
# ==========================================

@dataclass
class FaultConfig:
    packet_loss_rate: float = 0.0
    corruption_rate: float = 0.0
    duplicate_rate: float = 0.0
    delay_chance: float = 0.0
    delay_seconds: float = 0.0

class FaultInjector:
    """Intercepts packets from transport and intentionally causes chaos."""
    def __init__(self, target_transport: TransportLayer):
        self.target = target_transport
        self.configs: Dict[str, FaultConfig] = {}

    def set_config(self, boat_id: str, config: FaultConfig):
        self.configs[boat_id] = config

    async def intercept_and_send(self, packet: str):
        # Extract ID for specific rules (assumes CSV format, fails safely if malformed)
        parts = packet.split(',')
        if len(parts) < 2:
            await self.target.send_packet(packet)
            return
            
        boat_id = parts[1]
        config = self.configs.get(boat_id, FaultConfig())

        # 1. Packet Loss
        if random.random() < config.packet_loss_rate:
            return  # Drop packet

        # 2. Corruption
        if random.random() < config.corruption_rate:
            packet = packet.replace(boat_id, "CORRUPT")

        # 3. Delay handling (spawns a task so it doesn't block the injector)
        if random.random() < config.delay_chance:
            asyncio.create_task(self._delayed_send(packet, config.delay_seconds))
            return

        # 4. Duplication
        await self.target.send_packet(packet)
        if random.random() < config.duplicate_rate:
            await asyncio.sleep(0.1) # slight jitter
            await self.target.send_packet(packet)

    async def _delayed_send(self, packet: str, delay: float):
        await asyncio.sleep(delay)
        await self.target.send_packet(packet)

# ==========================================
# 4. PACKET VALIDATION ENGINE
# ==========================================

class PacketValidator:
    @staticmethod
    def validate(packet: str) -> Optional[dict]:
        parts = packet.strip().split(',')
        if len(parts) != 7:
            return None # Malformed

        seq, b_id, ts, lat, lon, status, checksum = parts

        # Checksum Validation
        payload = f"{seq},{b_id},{ts},{lat},{lon},{status}"
        if calculate_checksum(payload) != checksum:
            return None # Corrupted
            
        try:
            return {
                "seq": int(seq),
                "boat_id": b_id,
                "timestamp": int(ts),
                "lat": float(lat),
                "lon": float(lon),
                "status": status
            }
        except ValueError:
            return None # Invalid data types

# ==========================================
# 5. RECEIVER STATE MANAGER & DASHBOARD
# ==========================================

@dataclass
class BoatState:
    last_seen: int = 0
    last_seq: int = 0
    lat: float = 0.0
    lon: float = 0.0
    status: str = "UNKNOWN"
    packets_received: int = 0
    anomalies: int = 0
    signal_health: str = "GOOD"

class ReceiverSystem:
    def __init__(self, transport: TransportLayer):
        self.transport = transport
        self.fleet_state: Dict[str, BoatState] = {}
        self.validator = PacketValidator()

    async def listen(self):
        """Main receiver loop: Reads transport, validates, updates state."""
        while True:
            raw_packet = await self.transport.receive_packet()
            parsed = self.validator.validate(raw_packet)
            
            if not parsed:
                continue # Ignore malformed/corrupt silently (or log to file)

            b_id = parsed["boat_id"]
            if b_id not  in self.fleet_state:
                self.fleet_state[b_id] = BoatState()

            state = self.fleet_state[b_id]
            seq = parsed["seq"]

            # Sequence Validation & Duplicate Detection
            if seq <= state.last_seq:
                state.anomalies += 1
                continue # Duplicate or outdated packet, ignore safely

            if state.last_seq != 0 and seq > state.last_seq + 1:
                state.anomalies += 1 # Missing sequence detected
                state.signal_health = "WEAK (PACKET LOSS)"
            else:
                state.signal_health = "GOOD"

            # Update State
            state.last_seq = seq
            state.last_seen = parsed["timestamp"]
            state.lat = parsed["lat"]
            state.lon = parsed["lon"]
            state.status = parsed["status"]
            state.packets_received += 1

    async def dashboard_ui(self):
        """Periodically prints the state of the fleet."""
        while True:
            os.system('cls' if os.name == 'nt' else 'clear')
            print("="*70)
            print("⚓ GEOSPATIAL BOUNDARY SURVEILLANCE - RECEIVER TERMINAL ⚓")
            print("="*70)
            print(f"{'BOAT ID':<10} | {'STATUS':<10} | {'SIGNAL HEALTH':<20} | {'LAST SEQ':<10} | {'LOCATION'}")
            print("-" * 70)
            
            now = int(time.time())
            for b_id, state in sorted(self.fleet_state.items()):
                # Mark as offline if no packets for 15 seconds
                if now - state.last_seen > 15:
                    state.status = BoatStatus.OFFLINE.value
                    state.signal_health = "NO SIGNAL"

                loc = f"{state.lat:.4f}, {state.lon:.4f}"
                print(f"{b_id:<10} | {state.status:<10} | {state.signal_health:<20} | {state.last_seq:<10} | {loc}")
            
            print("\n* Press Ctrl+C to stop simulation *")
            await asyncio.sleep(2.0) # Refresh rate

# ==========================================
# 6. MAIN EXECUTION (Wiring the architecture)
# ==========================================

async def main():
    # 1. Create the base transport layer (the physical medium)
    base_transport = HybridTransport()

    # 2. Create the Receiver System and bind it to the base transport
    receiver = ReceiverSystem(base_transport)

    # 3. Create the Fault Injector (sits in front of the base transport)
    fault_injector = FaultInjector(base_transport)
    
    # Configure faults for specific boats (Reliability Testing)
    # TN002 will simulate massive packet loss and delays
    fault_injector.set_config("TN002", FaultConfig(packet_loss_rate=0.4, delay_chance=0.2, delay_seconds=3.0))
    # TN003 will occasionally send corrupted and duplicate data
    fault_injector.set_config("TN003", FaultConfig(corruption_rate=0.2, duplicate_rate=0.3))

    # 4. Create Virtual Boats
    # Notice we pass the fault_injector.intercept_and_send as their transport mechanism.
    # The boats have NO IDEA they are talking to a simulator or a fault injector.
    boats = [
        VirtualBoat("TN001", start_lat=8.7345, start_lon=77.7562), # Perfect connection
        VirtualBoat("TN002", start_lat=8.8000, start_lon=77.8000), # Intermittent connection
        VirtualBoat("TN003", start_lat=8.6000, start_lon=77.6000)  # Corrupt connection
    ]

    class FaultTransportProxy(TransportLayer):
        """Tiny proxy mapping the injector to the TransportProtocol"""
        async def send_packet(self, packet: str):
            await fault_injector.intercept_and_send(packet)
        async def receive_packet(self) -> str:
            pass # Boats don't receive in this context

    proxy = FaultTransportProxy()

    # 5. Spin up all async tasks
    tasks = [asyncio.create_task(boat.run(proxy)) for boat in boats]
    tasks.append(asyncio.create_task(receiver.listen()))
    tasks.append(asyncio.create_task(receiver.dashboard_ui()))

    await asyncio.gather(*tasks)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nSimulation Terminated.")