from prometheus_client import Counter

REQUESTS = Counter(
    "simzy_http_requests_total",
    "HTTP requests served by a Simzy data service",
    ["service", "method", "path", "status"],
)
LOADS = Counter("simzy_loads_total", "Warehouse loads", ["result"])
