import pytest

from tests.e2e import real_world as rw
from tests.integration.conftest import driver, repo  # noqa: F401
from tests.integration.query_world import world  # noqa: F401
from tests.integration.scripted import run  # noqa: F401


@pytest.fixture(scope="session")
def company(driver):  # noqa: F811 - the session driver fixture
    """The six real sources loaded once for every end-to-end module that needs them; the graph is emptied again."""
    client = rw.start(driver)
    with client:
        yield client, rw.load_six(client)
    rw.wipe(driver)
