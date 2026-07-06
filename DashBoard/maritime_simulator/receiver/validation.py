from typing import Optional
from core.models import calculate_checksum

class PacketValidator:
    @staticmethod
    def validate(packet: str) -> Optional[dict]:
        parts = packet.strip().split(',')
        if len(parts) != 7:
            return None

        seq, b_id, ts, lat, lon, status, checksum = parts

        payload = f"{seq},{b_id},{ts},{lat},{lon},{status}"
        if calculate_checksum(payload) != checksum:
            return None
            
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
            return None