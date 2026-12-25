"""broadcast() passe par Redis : ces tests ont besoin du service redis (docker compose ou CI)."""

import pytest
from asgiref.sync import async_to_sync, sync_to_async
from channels.testing import WebsocketCommunicator

from apps.realtime.broadcast import broadcast
from apps.realtime.consumers import IncidentConsumer

# À la déconnexion, channels ferme les connexions à la base : le test doit y avoir accès.
pytestmark = pytest.mark.django_db


def test_broadcast_reaches_a_connected_client():
    data = {"id": 88, "status": "confirmed"}

    async def scenario():
        client = WebsocketCommunicator(IncidentConsumer.as_asgi(), "/ws/incidents/")
        connected, _ = await client.connect()
        assert connected
        # broadcast() est synchrone, comme dans les vues : on l'appelle hors de la boucle asyncio.
        await sync_to_async(broadcast)("incident.updated", data)
        message = await client.receive_json_from(timeout=5)
        await client.disconnect()
        return message

    assert async_to_sync(scenario)() == {"event": "incident.updated", "data": data}
