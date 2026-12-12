"""Small HTTPS transport: verified TLS, no proxies/redirects/retries, bounded bodies."""

import http.client
import ssl


def request(
    host: str,
    path: str,
    headers: dict[str, str],
    body: bytes | None,
    timeout: float,
    ca_file: str | None = None,
    limit: int = 65536,
) -> bytes:
    connection = http.client.HTTPSConnection(
        host, timeout=timeout, context=ssl.create_default_context(cafile=ca_file)
    )
    try:
        connection.request("POST" if body is not None else "GET", path, body=body, headers=headers)
        response = connection.getresponse()
        if response.status != 200:
            raise RuntimeError("Dependency returned a non-success response")
        content = response.read(limit + 1)
        if len(content) > limit:
            raise ValueError("Dependency response exceeded limit")
        return content
    finally:
        connection.close()
