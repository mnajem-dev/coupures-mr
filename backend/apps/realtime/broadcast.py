"""À appeler depuis le code des incidents quand un incident change.

Exemple : broadcast("incident.updated", {"id": incident.id, "status": incident.status})
"""

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer

from .consumers import GROUP


def broadcast(event, data):
    layer = get_channel_layer()
    if layer is None:
        return
    async_to_sync(layer.group_send)(GROUP, {"type": "incident.event", "event": event, "data": data})
