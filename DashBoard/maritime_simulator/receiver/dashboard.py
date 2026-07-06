import asyncio
import os
import time
from typing import Dict
from core.models import BoatState, BoatStatus
from core.transport import TransportLayer
from receiver.validation import PacketValidator

class ReceiverSystem:
    def __init__(self, transport: TransportLayer):
        self.transport = transport
        self.fleet_state: Dict[str, BoatState] = {}
        self.validator = PacketValidator()

    async def listen(self):
        while True:
            raw_packet = await self.transport.receive_packet()
            parsed = self.validator.validate(raw_packet)
            
            if not parsed:
                continue

            b_id = parsed["boat_id"]
            if b_id not in self.fleet_state:
                self.fleet_state[b_id] = BoatState()

            state = self.fleet_state[b_id]
            seq = parsed["seq"]

            if seq <= state.last_seq:
                state.anomalies += 1
                continue

            if state.last_seq != 0 and seq > state.last_seq + 1:
                state.anomalies += 1
                state.signal_health = "WEAK (PACKET LOSS)"
            else:
                state.signal_health = "GOOD"

            state.last_seq = seq
            state.last_seen = parsed["timestamp"]
            state.lat = parsed["lat"]
            state.lon = parsed["lon"]
            state.status = parsed["status"]
            state.packets_received += 1

    async def dashboard_ui(self):
        while True:
            os.system('cls' if os.name == 'nt' else 'clear')
            print("="*70)
            print("⚓ GEOSPATIAL BOUNDARY SURVEILLANCE - RECEIVER TERMINAL ⚓")
            print("="*70)
            print(f"{'BOAT ID':<10} | {'STATUS':<10} | {'SIGNAL HEALTH':<20} | {'LAST SEQ':<10} | {'LOCATION'}")
            print("-" * 70)
            
            now = int(time.time())
            for b_id, state in sorted(self.fleet_state.items()):
                if now - state.last_seen > 15:
                    state.status = BoatStatus.OFFLINE.value
                    state.signal_health = "NO SIGNAL"

                loc = f"{state.lat:.4f}, {state.lon:.4f}"
                print(f"{b_id:<10} | {state.status:<10} | {state.signal_health:<20} | {state.last_seq:<10} | {loc}")
            
            print("\n* Press Ctrl+C to stop simulation *")
            await asyncio.sleep(2.0)