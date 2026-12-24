"""The app works offline (spec 13): any connection to another machine fails the test that makes it."""

import ipaddress
import socket

import pytest


def _is_local(address) -> bool:
    if not isinstance(address, tuple):          # Unix sockets
        return True
    host = address[0]
    try:
        return host == "localhost" or ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


@pytest.fixture(scope="session", autouse=True)
def no_network():
    real = {n: getattr(socket.socket, n) for n in ("connect", "connect_ex")}

    def guard(name):
        def call(self, address):
            if not _is_local(address):
                raise AssertionError(f"network access during the tests: {address!r}")
            return real[name](self, address)
        return call

    for n in real:
        setattr(socket.socket, n, guard(n))
    yield
    for n, f in real.items():
        setattr(socket.socket, n, f)
