import asyncio
import random
from typing import Dict
from core.models import FaultConfig
from core.transport import TransportLayer

class FaultInjector:
    def __init__(self, target_transport: TransportLayer):
        self.target = target_transport
        self.configs: Dict[str, FaultConfig] = {}

    def set_config(self, boat_id: str, config: FaultConfig):
        self.configs[boat_id] = config

    async def intercept_and_send(self, packet: str):
        parts = packet.split(',')
        if len(parts) < 2:
            await self.target.send_packet(packet)
            return
            
        boat_id = parts[1]
        config = self.configs.get(boat_id, FaultConfig())

        if random.random() < config.packet_loss_rate:
            return

        if random.random() < config.corruption_rate:
            packet = packet.replace(boat_id, "CORRUPT")

        if random.random() < config.delay_chance:
            asyncio.create_task(self._delayed_send(packet, config.delay_seconds))
            return

        await self.target.send_packet(packet)
        if random.random() < config.duplicate_rate:
            await asyncio.sleep(0.1)
            await self.target.send_packet(packet)

    async def _delayed_send(self, packet: str, delay: float):
        await asyncio.sleep(delay)
        await self.target.send_packet(packet)