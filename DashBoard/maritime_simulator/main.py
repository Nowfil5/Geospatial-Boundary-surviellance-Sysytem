import asyncio
import random
from shapely.geometry import Point, Polygon
from core.models import FaultConfig
from core.transport import HybridTransport, TransportLayer
from engine.boat import VirtualBoat
from engine.faults import FaultInjector
from receiver.dashboard import ReceiverSystem
import global_land_mask as globe

# The predefined maritime boundary
BOUNDARY_COORDS = [
    (13.6309, 80.2003), (13.3882, 80.2841), (13.2599, 80.2950), (13.1315, 80.2950),
    (13.0352, 80.2621), (12.8853, 80.2401), (12.7353, 80.2181), (12.5960, 80.1742),
    (12.4080, 80.1083), (12.3385, 79.9984), (12.1345, 79.8666), (11.9841, 79.8116),
    (11.6293, 79.7018), (11.5432, 79.7128), (11.3709, 79.8007), (11.1125, 79.8226),
    (10.3135, 79.8226), (10.3351, 79.3063), (9.5189, 78.8454), (9.3151, 78.7904),
    (9.0114, 78.2247), (8.7455, 78.1313), (8.5337, 78.1313), (8.2674, 77.7962),
    (8.1378, 77.5653), (7.3500, 78.6474), (7.5883, 78.7617), (8.2033, 78.8958),
    (8.3700, 78.9233), (8.5200, 79.0783), (8.6200, 79.2167), (8.6667, 79.3033),
    (8.8833, 79.4883), (9.0000, 79.5217), (9.1000, 79.5333), (9.1500, 79.5333),
    (9.3812, 79.4437), (9.6142, 79.4669), (9.8700, 79.5572), (9.9850, 79.7159),
    (10.0424, 79.8871), (10.0833, 80.0500), (10.0967, 80.0833), (10.1400, 80.1583),
    (10.5500, 80.7667), (10.6950, 81.0117), (11.0450, 81.9333), (11.2667, 82.4067),
    (11.4433, 83.3667), (11.8936, 82.9936), (12.2159, 82.5047), (12.6216, 81.9003),
    (13.0140, 81.2185), (13.6309, 80.2003)
]

def get_random_spawn_point():
    """Generates a random coordinate strictly inside the boundary polygon."""
    # Shapely uses (x, y) which maps to (lon, lat)
    poly = Polygon([(lon, lat) for lat, lon in BOUNDARY_COORDS])
    min_lon, min_lat, max_lon, max_lat = poly.bounds

    while True:
        random_lon = random.uniform(min_lon, max_lon)
        random_lat = random.uniform(min_lat, max_lat)
        if poly.contains(Point(random_lon, random_lat)):
            return random_lat, random_lon

async def main():
    base_transport = HybridTransport(ui_host="127.0.0.1", ui_port=5005)
    receiver = ReceiverSystem(base_transport)
    fault_injector = FaultInjector(base_transport)
    
    fault_injector.set_config("TN002", FaultConfig(packet_loss_rate=0.4, delay_chance=0.2, delay_seconds=3.0))
    fault_injector.set_config("TN003", FaultConfig(corruption_rate=0.2, duplicate_rate=0.3))

    class FaultTransportProxy(TransportLayer):
        async def send_packet(self, packet: str):
            await fault_injector.intercept_and_send(packet)
        async def receive_packet(self) -> str:
            pass

    proxy = FaultTransportProxy()

    # Dynamically spawn boats inside the boundary
    boats = []
    boat_ids = ["TN001", "TN002", "TN003", "TN004", "TN005"]
    
    for b_id in boat_ids:
        start_lat, start_lon = get_random_spawn_point()
        boats.append(VirtualBoat(b_id, start_lat=start_lat, start_lon=start_lon))

    tasks = [asyncio.create_task(boat.run(proxy)) for boat in boats]
    tasks.append(asyncio.create_task(receiver.listen()))
    tasks.append(asyncio.create_task(receiver.dashboard_ui()))

    await asyncio.gather(*tasks)

def get_random_spawn_point():
    """Generates a random coordinate strictly inside the boundary polygon AND on water."""
    poly = Polygon([(lon, lat) for lat, lon in BOUNDARY_COORDS])
    min_lon, min_lat, max_lon, max_lat = poly.bounds

    while True:
        random_lon = random.uniform(min_lon, max_lon)
        random_lat = random.uniform(min_lat, max_lat)
        
        # Check 1: Is it inside our maritime boundary?
        in_boundary = poly.contains(Point(random_lon, random_lat))
        
        # Check 2: Is it on land? (globe.is_land returns True for land)
        on_land = globe.is_land(random_lat, random_lon)
        
        if in_boundary and not on_land:
            return random_lat, random_lon

if __name__ == "__main__":
    try:
        print("Starting Virtual Maritime Simulator...")
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nSimulation Terminated.")