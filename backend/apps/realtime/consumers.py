"""WebSocket des incidents — responsable : Mouhamed.

Le client se connecte à ws://<hôte>/ws/incidents/?token=<access> (jeton facultatif).
Le serveur envoie {"event": "incident.created" | "incident.updated" | "incident.resolved", "data": {...}}.
"""

from channels.generic.websocket import AsyncJsonWebsocketConsumer

GROUP = "incidents"


class IncidentConsumer(AsyncJsonWebsocketConsumer):
    async def connect(self):
        await self.channel_layer.group_add(GROUP, self.channel_name)
        await self.accept()

    async def disconnect(self, code):
        await self.channel_layer.group_discard(GROUP, self.channel_name)

    async def incident_event(self, message):
        """Reçoit les messages envoyés par broadcast() et les transmet au client."""
        await self.send_json({"event": message["event"], "data": message["data"]})
