"""Synchronous ChurchTools API client with a Rust core.

    import churchtools_api as ct

    client = ct.Client("https://meinegemeinde.church.tools", token="...")
    for event in client.events.list(from_=date(2026, 11, 1), to=date(2026, 11, 30)):
        print(event.start_date, event.name)
"""

from __future__ import annotations

import os
import typing as _t
from importlib import metadata as _metadata

from . import models
from ._base import UNSET, CTModel, Paginator, Upload, _body, _query
from ._core import Client as _CoreClient
from ._errors import (
    ApiError,
    BadRequest,
    ChurchToolsError,
    Conflict,
    ConnectError,
    DecodeError,
    Forbidden,
    InvalidArgument,
    NotFound,
    NotSupported,
    RedirectError,
    ResponseTooLarge,
    ServerError,
    Timeout,
    TransportError,
    Unauthorized,
    UnprocessableEntity,
)
from ._resources import Resources
from ._version import API_BUILD, API_VERSION

try:
    __version__ = _metadata.version("churchtools-api-rs")
except _metadata.PackageNotFoundError:  # pragma: no cover - not installed (e.g. plain source tree)
    __version__ = "0.0.0"


class ServerVersion(_t.NamedTuple):
    """ChurchTools version of a server, see `Client.server_version`."""

    version: str
    """E.g. `"3.139.0"`."""
    build: _t.Optional[str]
    """Build number, e.g. `"32955"`."""


class Client(Resources):
    """ChurchTools client.

    Args:
        base_url: Instance URL, e.g. `https://meinegemeinde.church.tools` (`/api` optional).
        token: Personal login token; sent as `Authorization: Login <token>`.
        timeout: Timeout in seconds for a whole request including the body; raise
            it for large downloads, uploads or slow exports.
        min_interval: Minimum time in seconds between two requests (rate limit),
            e.g. `0.25` for at most four requests per second. Answers with
            `429 Too Many Requests` are retried regardless of this setting, and so
            are `502`/`503`/`504` for idempotent methods (not POST).
        allow_insecure_http: Allows `http://` for hosts other than localhost. The
            token then travels unencrypted; only for instances in a trusted network.
        max_response_size: Largest response body in bytes that is read (default
            256 MiB); larger ones raise `TransportError`.
        connect_timeout: Timeout in seconds for establishing the connection
            (default 10, at most `timeout`), so an unreachable host fails fast.
    """

    def __init__(
        self,
        base_url: str,
        token: _t.Optional[str] = None,
        *,
        timeout: float = 30.0,
        min_interval: _t.Optional[float] = None,
        allow_insecure_http: bool = False,
        max_response_size: _t.Optional[int] = None,
        connect_timeout: _t.Optional[float] = None,
    ) -> None:
        self._core = _CoreClient(
            base_url, token, timeout, min_interval, allow_insecure_http, max_response_size, connect_timeout
        )
        super().__init__(self._core)

    @classmethod
    def from_env(
        cls,
        *,
        timeout: float = 30.0,
        min_interval: _t.Optional[float] = None,
        allow_insecure_http: bool = False,
        max_response_size: _t.Optional[int] = None,
        connect_timeout: _t.Optional[float] = None,
    ) -> Client:
        """Reads `CT_URL` and `CT_TOKEN`; raises `InvalidArgument` if `CT_URL` is not set.

        The other options are the same as for `Client(...)`.
        """
        url = os.environ.get("CT_URL")
        if not url:
            raise InvalidArgument("invalid base URL: CT_URL is not set")
        return cls(
            url,
            os.environ.get("CT_TOKEN"),
            timeout=timeout,
            min_interval=min_interval,
            allow_insecure_http=allow_insecure_http,
            max_response_size=max_response_size,
            connect_timeout=connect_timeout,
        )

    def login_with_password(self, username: str, password: str) -> Client:
        """Logs in with username and password; returns a client using that person's login token.

        Keeps URL, timeout and rate limit. Meant for tests and interactive tools;
        scripts should use a stored token.

        The token is the person's persistent login token: ChurchTools creates one
        if there is none, and it stays valid until it is revoked with
        `client.persons.delete_login_token(person_id)`.
        """
        client = Client.__new__(Client)
        client._core = self._core.login_with_password(username, password)
        Resources.__init__(client, client._core)
        return client

    def request(
        self,
        method: str,
        path: str,
        *,
        query: _t.Optional[_t.Mapping[str, _t.Any]] = None,
        json: _t.Any = UNSET,
    ) -> bytes:
        """Sends a request to any endpoint, e.g. one missing from the spec; returns the raw body.

        `path` is relative to `/api` (`"/persons/7"`); `query` values may be lists
        (repeated keys), dates and booleans like the generated methods take them;
        `json` is sent as the body unless left out. Errors raise the same
        exceptions as the generated methods. Decode the result with
        `json.loads` or a model's `model_validate_json`.
        """
        body = None if json is UNSET else _body(json)
        return self._core.request(method, path, _query((query or {}).items()), body)

    @property
    def api_url(self) -> str:
        return self._core.api_url

    def server_version(self) -> ServerVersion:
        """The ChurchTools version of the server.

        Asks the server once (`GET /info`, which needs no login) and remembers the
        answer. Compare it with `API_VERSION`, the version the client was generated
        from: an older server lacks what was added since (calling it raises
        `NotSupported`), a newer one may offer more than the client knows.
        """
        return ServerVersion(*self._core.server_version())

    def __repr__(self) -> str:
        return f"Client({self.api_url!r})"


__all__ = [
    "API_BUILD",
    "API_VERSION",
    "ApiError",
    "BadRequest",
    "ChurchToolsError",
    "Client",
    "Conflict",
    "ConnectError",
    "CTModel",
    "DecodeError",
    "Forbidden",
    "InvalidArgument",
    "NotFound",
    "NotSupported",
    "Paginator",
    "RedirectError",
    "ResponseTooLarge",
    "ServerError",
    "ServerVersion",
    "Timeout",
    "TransportError",
    "Unauthorized",
    "UnprocessableEntity",
    "UNSET",
    "Upload",
    "models",
]
