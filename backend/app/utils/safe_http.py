import ipaddress
import socket

import httpcore
import httpx


class PublicOnlyNetworkBackend(httpcore.SyncBackend):
    def connect_tcp(
        self,
        host: str,
        port: int,
        timeout: float | None = None,
        local_address: str | None = None,
        socket_options=None,
    ):
        addresses = socket.getaddrinfo(
            host, port, type=socket.SOCK_STREAM
        )
        resolved = []
        for result in addresses:
            address = result[4][0]
            parsed = ipaddress.ip_address(address)
            if not parsed.is_global:
                raise OSError("Connection to a private or non-public IP is blocked.")
            if address not in resolved:
                resolved.append(address)
        if not resolved:
            raise OSError("Hostname did not resolve to a public IP.")

        # Connect to the validated numeric address. HTTPcore retains the original
        # origin for TLS hostname verification and SNI.
        return super().connect_tcp(
            resolved[0], port, timeout=timeout, local_address=local_address,
            socket_options=socket_options,
        )


class SafeHTTPTransport(httpx.HTTPTransport):
    def __init__(self, timeout: float = 8.0):
        limits = httpx.Limits(max_connections=10, max_keepalive_connections=5)
        super().__init__(verify=True, trust_env=False, limits=limits)
        self._pool = httpcore.ConnectionPool(
            ssl_context=self._pool._ssl_context,
            max_connections=limits.max_connections,
            max_keepalive_connections=limits.max_keepalive_connections,
            keepalive_expiry=limits.keepalive_expiry,
            http1=True,
            http2=False,
            network_backend=PublicOnlyNetworkBackend(),
        )

    def handle_request(self, request):
        try:
            return super().handle_request(request)
        except OSError as exc:
            raise httpx.ConnectError("Public connection failed.", request=request) from exc
