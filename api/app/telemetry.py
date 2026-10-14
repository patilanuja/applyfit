"""OpenTelemetry: traces and metrics, sent over OTLP to Grafana when configured.

Libraries are instrumented once per process: every request, query, Redis
command and LLM call becomes a span, with no code at the call sites.
"""

from fastapi import FastAPI
from opentelemetry import metrics, trace
from opentelemetry.exporter.otlp.proto.http.metric_exporter import OTLPMetricExporter
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.httpx import HTTPX2ClientInstrumentor
from opentelemetry.instrumentation.redis import RedisInstrumentor
from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.sdk.trace.sampling import ParentBased, TraceIdRatioBased

from app.config import Settings

SERVICE_NAME = "applyfit-api"
# Render's health check and the keep-warm ping would drown out real traffic.
UNTRACED_URLS = "/health$"

_set_up = False


def build_providers(settings: Settings) -> tuple[TracerProvider, MeterProvider]:
    """Providers that export to the settings' OTLP endpoint."""
    endpoint = settings.otel_exporter_otlp_endpoint.rstrip("/")
    resource = Resource.create(
        {"service.name": SERVICE_NAME, "deployment.environment": settings.environment}
    )
    tracer_provider = TracerProvider(
        resource=resource,
        sampler=ParentBased(TraceIdRatioBased(settings.otel_traces_sample_rate)),
    )
    tracer_provider.add_span_processor(
        BatchSpanProcessor(OTLPSpanExporter(endpoint=f"{endpoint}/v1/traces"))
    )
    meter_provider = MeterProvider(
        resource=resource,
        metric_readers=[
            PeriodicExportingMetricReader(
                OTLPMetricExporter(endpoint=f"{endpoint}/v1/metrics")
            )
        ],
    )
    return tracer_provider, meter_provider


def set_up_telemetry(settings: Settings) -> None:
    """Instrument the libraries, and export if OTEL_EXPORTER_OTLP_ENDPOINT is set.

    OpenTelemetry's providers and instrumentation are global, so only the
    first call in a process does anything.
    """
    global _set_up
    if _set_up:
        return
    _set_up = True
    if settings.otel_exporter_otlp_endpoint:
        tracer_provider, meter_provider = build_providers(settings)
        trace.set_tracer_provider(tracer_provider)
        metrics.set_meter_provider(meter_provider)
    SQLAlchemyInstrumentor().instrument()
    RedisInstrumentor().instrument()
    # The LLM providers call their APIs with httpx2.
    HTTPX2ClientInstrumentor().instrument()


def instrument_app(app: FastAPI) -> None:
    FastAPIInstrumentor.instrument_app(app, excluded_urls=UNTRACED_URLS)
