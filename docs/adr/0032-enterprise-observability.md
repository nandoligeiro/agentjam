# ADR 0032 — Bounded operational telemetry

Status: proposed.

Six increments: optional OpenTelemetry SDK/HTTPS OTLP traces, Prometheus text exposition, sanitized structured error logs, process-local request correlation, a rolling job success SLI, and authenticated read-only readiness. Existing health and authorization boundaries preserved.

Trace export is off by default. Explicit HTTPS endpoint and optional observability dependencies required. Fixed operation names only; no prompt, HTTP path, user/agent identifier, exception details or incoming trace header propagation. Local correlation IDs are generated per operation and returned in HTTP responses. Worker tick and reconciliation spans are separate from HTTP traces; durable distributed parent/child propagation is not implemented. Worker process metrics are not exported by the API; persisted job and worker aggregate gauges are. SDK shutdown/flush lifecycle and real collector interoperability require validation. Existing server access logs are outside this adapter.

Metrics are process-local counters/histograms and persisted aggregate gauges; no per-agent labels. Authenticated operator access only. Job SLI uses running-to-terminal transitions in last hour, excludes explicitly identified cancellation reasons, counts other interruptions as unsuccessful, returns unknown for zero samples. Cancellation via generic control interruption may still count as failure. Illustrative target 99%, not an SLA or availability guarantee. Readiness checks database readability and budget configuration presence, not writes, workers or provider availability.

No externally exposed endpoint or bypass of local Host/Origin restrictions. Scrape and export must be authorized; no automatic collector deployment, alerting, distributed trace propagation or production certification. CI dependency audit includes optional telemetry packages. Tests exercise metrics, logs, readiness and SLI with synthetic data; real OTLP export remains unverified.
