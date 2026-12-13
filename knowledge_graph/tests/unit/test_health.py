from fastapi.testclient import TestClient

from kg import api


class FakeDriver:
    def __init__(self, ok):
        self.ok = ok

    def verify_connectivity(self):
        if not self.ok:
            raise RuntimeError("down")


def test_health_reports_neo4j_state():
    client = TestClient(api.app)  # no lifespan: driver is injected
    api.app.state.driver = FakeDriver(True)
    assert client.get("/health").json() == {"status": "ok", "neo4j": "ok"}
    api.app.state.driver = FakeDriver(False)
    assert client.get("/health").json()["neo4j"] == "unreachable"
