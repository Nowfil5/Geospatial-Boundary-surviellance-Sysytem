import asyncio
import socket
from typing import Protocol

class TransportLayer(Protocol):
    """Protocol defining how components talk to each other."""
    async def send_packet(self, packet: str) -> None: ...
    async def receive_packet(self) -> str: ...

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