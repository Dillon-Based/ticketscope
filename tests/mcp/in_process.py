"""Runs the `mcp` app in process: no cluster, no socket."""

import asyncio
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any

import httpx2
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from starlette.applications import Starlette

from ticketscope import telemetry


def run(app: Starlette, host: str, scenario: Callable[[httpx2.AsyncClient], Any]) -> Any:
    """What `scenario` returns, given a client of `app` that sends `host`, inside its lifespan."""

    async def main() -> Any:
        async with app.router.lifespan_context(app):
            transport = httpx2.ASGITransport(app=app)
            async with httpx2.AsyncClient(transport=transport, base_url=f"http://{host}") as http:
                return await scenario(http)

    return asyncio.run(main())


@contextmanager
def span_exporter() -> Iterator[InMemorySpanExporter]:
    """The spans of the global provider, which the SDK's tracer follows. It is write-once, so this
    registers ours or attaches to the one already there; use it once per module."""
    memory = InMemorySpanExporter()
    provider = trace.get_tracer_provider()
    if not isinstance(provider, TracerProvider):
        provider = telemetry.tracer_provider(telemetry.SERVICE_MCP, "")
        trace.set_tracer_provider(provider)
    processor = SimpleSpanProcessor(memory)
    provider.add_span_processor(processor)
    try:
        yield memory
    finally:
        processor.shutdown()
