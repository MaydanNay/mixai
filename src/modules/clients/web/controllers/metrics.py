import logging
from fastapi import APIRouter, Response
from prometheus_client import Counter, Gauge, generate_latest, REGISTRY, CONTENT_TYPE_LATEST

# Метрики (дефолтный REGISTRY — подходит для single-process)
MSG_PROCESSED = Counter("bot_messages_processed_total", "Messages processed by user workers")
QUEUES_ACTIVE = Gauge("bot_active_queues", "Number of active user queues")
MSG_DROPPED = Counter("bot_messages_dropped_total", "Messages dropped due to full queues")
AI_INVOKE_TIMEOUTS = Counter("ai_invoke_timeouts_total", "AI invoke timeouts")
MAX_QUEUE_SIZE_SEEN = Gauge("bot_max_queue_size_seen", "Max queue size observed (per-process)")

def get_metrics_payload():
    return generate_latest(REGISTRY), CONTENT_TYPE_LATEST

def register_metrics_route(router: APIRouter):
    """Register /metrics endpoint on given router."""
    @router.get("/metrics")
    async def metrics_endpoint():
        data, content_type = get_metrics_payload()
        return Response(content=data, media_type=content_type)
