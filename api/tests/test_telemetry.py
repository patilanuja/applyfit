import asyncio
import json
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from fastapi.testclient import TestClient
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from redis.asyncio import Redis

from app.config import Settings
from app.llm.ollama import OllamaProvider
from app.queue import enqueue
from app.telemetry import SERVICE_NAME, build_providers
from tests.conftest import MakeToken, bearer


def _names(spans: InMemorySpanExporter) -> list[str]:
    return [span.name for span in spans.get_finished_spans()]


def test_a_request_and_its_queries_are_traced(
    api: TestClient, make_token: MakeToken, spans: InMemorySpanExporter
) -> None:
    api.get("/api/v1/me", headers=bearer(make_token()))

    names = _names(spans)
    assert "GET /api/v1/me" in names
    assert any(name.startswith(("SELECT", "INSERT")) for name in names)


def test_health_checks_are_not_traced(
    client: TestClient, spans: InMemorySpanExporter
) -> None:
    client.get("/health")

    assert not any("/health" in name for name in _names(spans))


def test_redis_commands_are_traced(redis_url: str, spans: InMemorySpanExporter) -> None:
    async def run() -> None:
        async with Redis.from_url(redis_url) as redis:
            await enqueue(redis, "job-1")

    asyncio.run(run())

    assert "RPUSH" in _names(spans)


class _OllamaReply(BaseHTTPRequestHandler):
    def do_POST(self) -> None:
        body = json.dumps({"embeddings": [[0.0] * 768]}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:
        pass


@pytest.fixture
def ollama_url() -> Iterator[str]:
    """A local server that answers like Ollama's embed endpoint."""
    server = ThreadingHTTPServer(("127.0.0.1", 0), _OllamaReply)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()


def test_llm_calls_are_traced(ollama_url: str, spans: InMemorySpanExporter) -> None:
    async def run() -> None:
        llm = OllamaProvider(ollama_url, "chat", "embed")
        await llm.embed(["Python"])
        await llm.aclose()

    asyncio.run(run())

    assert "POST" in _names(spans)


def test_providers_name_the_service_and_sample(settings: Settings) -> None:
    tracer_provider, meter_provider = build_providers(
        settings.model_copy(
            update={
                "otel_exporter_otlp_endpoint": "http://collector:4318/",
                "otel_traces_sample_rate": 0.2,
            }
        )
    )

    assert tracer_provider.resource.attributes["service.name"] == SERVICE_NAME
    assert "TraceIdRatioBased{0.2}" in tracer_provider.sampler.get_description()
    tracer_provider.shutdown()
    meter_provider.shutdown()
