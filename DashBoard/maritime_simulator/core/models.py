import time
from dataclasses import dataclass
from enum import Enum

class BoatStatus(str, Enum):
    NORMAL = "NORMAL"
    WARNING = "WARNING"
    SOS = "SOS"
    OFFLINE = "OFFLINE"
    LOST_SIGNAL = "LOST_SIGNAL"

@dataclass
class FaultConfig:
    packet_loss_rate: float = 0.0
    corruption_rate: float = 0.0
    duplicate_rate: float = 0.0
    delay_chance: float = 0.0
    delay_seconds: float = 0.0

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

def calculate_checksum(payload: str) -> str:
    """Calculates an NMEA-style XOR checksum for the payload."""
    checksum = 0
    for char in payload:
        checksum ^= ord(char)
    return f"{checksum:02X}"