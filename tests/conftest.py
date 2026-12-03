import socket
import pytest

from sentinel.config import Scope


@pytest.fixture(autouse=True)
def disable_network(monkeypatch):
    def blocked(*args, **kwargs):
        raise AssertionError("Network disabled during offline tests")
    for method in ("connect", "connect_ex", "sendto"):
        monkeypatch.setattr(socket.socket, method, blocked)
    monkeypatch.setattr(socket, "getaddrinfo", blocked)


@pytest.fixture
def scope():
    return Scope.from_env({"SENTINEL_ACCOUNT_ID": "000000000001",
                           "SENTINEL_INSTANCE_IDS": "i-00000001,i-00000000000000002"})
