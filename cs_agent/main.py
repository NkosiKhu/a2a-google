"""Serve the CS agent over A2A. Run: uvicorn main:app --host 0.0.0.0 --port 9002

Ingest runs first (readiness gate): the agent card is only served once the
knowledge-base index is built."""

import os

from google.adk.a2a.utils.agent_to_a2a import to_a2a
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from openinference.instrumentation.google_adk import GoogleADKInstrumentor

from ingest import build_index

build_index()

from agent import root_agent  # noqa: E402  (import after the readiness gate)

PHOENIX_HOST = os.environ.get("PHOENIX_HOST", "http://host.docker.internal:6006")

tracer_provider = TracerProvider()
tracer_provider.add_span_processor(
    BatchSpanProcessor(
        OTLPSpanExporter(
            endpoint=f"{PHOENIX_HOST}/v1/traces",
            headers={"x-project-name": "cs-agent"}
        )
    )
)
GoogleADKInstrumentor().instrument(tracer_provider=tracer_provider)

app = to_a2a(root_agent, host=os.environ.get("HOST", "0.0.0.0"), port=int(os.environ.get("PORT", "9002")))
