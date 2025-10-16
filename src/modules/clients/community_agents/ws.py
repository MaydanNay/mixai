class WSManager:
    def __init__(self):
        self.buffers = {}

    async def send_agent_message(self, agent_id: str, payload: dict):
        websocket = self._lookup_ws_by_agent(agent_id)
        if websocket:
            await websocket.send_json(payload)

    def append_to_buffer(self, agent_id, role, message):
        self.buffers.setdefault(agent_id, []).append((role, message))
