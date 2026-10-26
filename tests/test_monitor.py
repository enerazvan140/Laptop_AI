from core.monitor.system_monitor import SystemMonitor

monitor = SystemMonitor()

snapshot = getattr(monitor, "collect")()

print("CPU:", snapshot.cpu)
print("RAM:", snapshot.ram)
print("DISK:", snapshot.disk)
print("BATTERY:", snapshot.battery)
print("NETWORK:", snapshot.network)