"""OpenTelemetry: traces, metrics and logs, sent over OTLP to Grafana when set.

Libraries are instrumented once per process: every request, query, Redis
command and LLM call becomes a span, with no code at the call sites. Logs are
JSON lines carrying the trace and span ids, so Grafana can link them.
"""

import logging
from collections.abc import MutableMapping
from typing import Any

import structlog
from fastapi import FastAPI
from opentelemetry import metrics, trace
from opentelemetry.exporter.otlp.proto.http.log_exporter import OTLPLogExporter
from opentelemetry.exporter.otlp.proto.http.metric_exporter import OTLPMetricExporter
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.httpx import HTTPX2ClientInstrumentor
from opentelemetry.instrumentation.logging.handler import LoggingHandler
from opentelemetry.instrumentation.redis import RedisInstrumentor
from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor
from opentelemetry.logs import set_logger_provider
from opentelemetry.sdk.logs import LoggerProvider
from opentelemetry.sdk.logs.export import BatchLogRecordProcessor
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
from opentelemetry.sdk.metrics.view import ExplicitBucketHistogramAggregation, View
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.sdk.trace.sampling import ParentBased, TraceIdRatioBased

from app.config import Settings

SERVICE_NAME = "applyfit-api"
# Render's health check and the keep-warm ping would drown out real traffic.
UNTRACED_URLS = "/health$"

# The default buckets stop at 10 s, but an LLM call can take up to two minutes.
LLM_CALL_BUCKETS_MS = [
    250,
    500,
    1000,
    2500,
    5000,
    10000,
    20000,
    30000,
    45000,
    60000,
    90000,
    120000,
]
# Outgoing HTTP calls are all LLM calls, in this app.
LATENCY_VIEWS = [
    View(
        instrument_name="http.client.duration",
        aggregation=ExplicitBucketHistogramAggregation(LLM_CALL_BUCKETS_MS),
    )
]

_set_up = False


def build_providers(
    settings: Settings,
) -> tuple[TracerProvider, MeterProvider, LoggerProvider]:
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
        views=LATENCY_VIEWS,
        metric_readers=[
            PeriodicExportingMetricReader(
                OTLPMetricExporter(endpoint=f"{endpoint}/v1/metrics")
            )
        ],
    )
    logger_provider = LoggerProvider(resource=resource)
    logger_provider.add_log_record_processor(
        BatchLogRecordProcessor(OTLPLogExporter(endpoint=f"{endpoint}/v1/logs"))
    )
    return tracer_provider, meter_provider, logger_provider


def _add_trace_ids(
    logger: Any, method_name: str, event: MutableMapping[str, Any]
) -> MutableMapping[str, Any]:
    context = trace.get_current_span().get_span_context()
    if context.is_valid:
        event["trace_id"] = format(context.trace_id, "032x")
        event["span_id"] = format(context.span_id, "016x")
    return event


def json_formatter() -> logging.Formatter:
    """Renders standard library log records as JSON with structlog."""
    return structlog.stdlib.ProcessorFormatter(
        foreign_pre_chain=[
            structlog.stdlib.add_log_level,
            structlog.stdlib.add_logger_name,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            _add_trace_ids,
        ],
        processors=[
            structlog.stdlib.ProcessorFormatter.remove_processors_meta,
            structlog.processors.format_exc_info,
            structlog.processors.JSONRenderer(),
        ],
    )


def set_up_telemetry(settings: Settings) -> None:
    """Instrument the libraries, and export if OTEL_EXPORTER_OTLP_ENDPOINT is set.

    OpenTelemetry's providers and instrumentation are global, so only the
    first call in a process does anything.
    """
    global _set_up
    if _set_up:
        return
    _set_up = True
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    console = logging.StreamHandler()
    console.setFormatter(json_formatter())
    root.addHandler(console)
    if settings.otel_exporter_otlp_endpoint:
        tracer_provider, meter_provider, logger_provider = build_providers(settings)
        trace.set_tracer_provider(tracer_provider)
        metrics.set_meter_provider(meter_provider)
        set_logger_provider(logger_provider)
        root.addHandler(LoggingHandler(logger_provider=logger_provider))
    SQLAlchemyInstrumentor().instrument()
    RedisInstrumentor().instrument()
    # The LLM providers call their APIs with httpx2.
    HTTPX2ClientInstrumentor().instrument()


def instrument_app(app: FastAPI) -> None:
    FastAPIInstrumentor.instrument_app(app, excluded_urls=UNTRACED_URLS)
