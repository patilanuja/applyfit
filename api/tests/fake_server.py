import json
from collections.abc import Callable
from typing import Any

import httpx2 as httpx


class Server:
    """A fake JSON API that records each request and replies with `reply`.

    `reply` is the reply body, or a function from the request body to one.
    """

    def __init__(self, reply: Any) -> None:
        self.reply = reply
        self.requests: list[httpx.Request] = []

    @property
    def bodies(self) -> list[dict[str, Any]]:
        return [json.loads(request.content) for request in self.requests]

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        body = (
            self.reply(json.loads(request.content))
            if callable(self.reply)
            else self.reply
        )
        return httpx.Response(200, json=body)


Handler = Callable[[httpx.Request], httpx.Response]
