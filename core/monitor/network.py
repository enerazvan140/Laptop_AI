import psutil
import socket


class NetworkMonitor:
    def __init__(self):
        self._last_traffic = None


    def get_interfaces(self):
        interfaces = []

        stats = psutil.net_if_stats()
        addresses = psutil.net_if_addrs()

        for name, info in stats.items():

            if not info.isup:
                continue

            ip = "N/A"

            for addr in addresses.get(name, []):

                if addr.family == socket.AF_INET:
                    ip = addr.address
                    break

            interfaces.append({
                "name": name,
                "ip": ip,
                "speed": info.speed
            })

        return interfaces

    def get_traffic(self):
        counters = psutil.net_io_counters()
        if counters is None:
            return {
                "available": False,
                "download_mb": 0,
                "upload_mb": 0,
                "bytes_recv": 0,
                "bytes_sent": 0,
            }

        return {
            "available": True,
            "download_mb": round(
                counters.bytes_recv / 1048576, 2
            ),
            "upload_mb": round(
                counters.bytes_sent / 1048576, 2
            ),
            "bytes_recv": counters.bytes_recv,
            "bytes_sent": counters.bytes_sent
        }

    def get_network(self):
        traffic = self.get_traffic()
        if not traffic.get("available", True):
            return {
                "available": False,
                "connected": self.get_connection_status(),
                "sent": 0,
                "received": 0,
                "traffic_sampled": False,
                "sent_delta": 0,
                "received_delta": 0,
            }

        sent = traffic["bytes_sent"]
        received = traffic["bytes_recv"]
        last_traffic = self._last_traffic
        sampled = last_traffic is not None
        sent_delta = (
            max(0, sent - last_traffic[0])
            if last_traffic is not None
            else 0
        )
        received_delta = (
            max(0, received - last_traffic[1])
            if last_traffic is not None
            else 0
        )
        self._last_traffic = (sent, received)

        return {
            "available": True,
            "connected": self.get_connection_status(),
            "sent": sent,
            "received": received,
            "traffic_sampled": sampled,
            "sent_delta": sent_delta,
            "received_delta": received_delta,
        }

    def get_connection_status(self):

        return any(
            info.isup
            for info in psutil.net_if_stats().values()
        )

    def has_internet(self):

        try:
            with socket.create_connection(
                ("8.8.8.8", 53),
                timeout=2
            ):
                return True

        except OSError:
            return False