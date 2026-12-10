# Monitor the selected Storage APIs services

Use this route for missing metrics, traces or logs and for capacity diagnosis.
Select the component version and intended signal first; do not copy another
service's metric names, configuration block or units.

## Storage Service 1.2.3

Read [metrics and exporter selection](https://docs.omniverse.nvidia.com/ovstorage/storage-service/1.2.3/helm/observability.html#metrics),
then [tracing](https://docs.omniverse.nvidia.com/ovstorage/storage-service/1.2.3/helm/observability.html#tracing)
or [logging](https://docs.omniverse.nvidia.com/ovstorage/storage-service/1.2.3/helm/observability.html#logging)
only for the requested signals.

- Prometheus requires `service.metrics.enabled: true`; its documented port is
  8013. The default is disabled. Confirm the rendered Service exposes that port.
- `observability.metrics.enabled: true` selects OTLP/gRPC and takes precedence
  over Prometheus. Do not promise both exporters from this configuration.
- An enabled OTLP signal requires its `endpoint.grpc`. Verify collector protocol,
  network path and authorization separately from a healthy Storage pod.
- Logging uses `config.logging.extraTargets`, not `extra_targets`. Read the
  definitions before changing levels, backtraces or trace sampling.

Use [Prometheus configuration](https://docs.omniverse.nvidia.com/ovstorage/storage-service/1.2.3/helm/observability.html#prometheus-scraping-configuration)
when preparing scrape values. For an authorized local check, port-forward the
verified Service metrics port and fetch `/metrics` through loopback. Retain the
actual returned names, labels and types before writing alert expressions. An
older copied catalog may describe removed metadata backends or different names.
A successful HTTP response does not prove that the collector ingests the metric.

The [Storage Service 1.2.3 metadata manual](https://docs.omniverse.nvidia.com/ovstorage/storage-service/1.2.3/helm/storage-metadata.html)
marks CosmosDB and DynamoDB non-functional. Use PostgreSQL for this version;
historical metric names and settings tables do not establish backend support.

## Notification services

For Aggregation **1.6.0** and Consumer **1.11.0**, follow
[notification rollout and observability](notifications.md#roll-out-observe-and-verify)
and the component task maps. Configure `observability.metrics` and
`observability.tracing` independently using OTLP/gRPC. Either enabled signal
supersedes legacy `telemetry`; disable legacy telemetry too when disabling export.
HTTP export endpoints are ignored in this release.

For saturation, read [Consumer sizing](notifications.md#size-consumer-and-preserve-streams).
`channels_in_use` and `channels_total` in `/api/v1beta/metrics/channel-pool` are
**stream slots**, despite their names. Observe individual pods and effective
broker policy. Separate readiness pressure, admission refusal and liveness;
adding CPU autoscaling does not establish capacity or reconnect behavior.

## Other components

| Task | Versioned source or installed task route |
|---|---|
| Live Edit cache, streams, drain and metrics | [Live Edit operations](live-edit.md) |
| Thumbnail task/worker failures and latency | [Thumbnail observability](https://docs.omniverse.nvidia.com/ovstorage/thumbnail-service/0.1.0/observability.html) and [task path](../deployment/thumbnail-service.md) |
| Permission policy decisions and service metrics | [Permission Service 0.0.53 observability](https://docs.omniverse.nvidia.com/ovstorage/permission-service/0.0.53/observability.html) |
| User Info sync freshness and reader lookup | [User Info 0.0.8 observability](https://docs.omniverse.nvidia.com/ovstorage/userinfo-service/0.0.8/observability.html) and [writer/reader roles](../deployment/userinfo-service.md) |
| Missing Discovery registrations | [Discovery deployment and validation](../deployment/discovery-service.md) |
| Pod restarts, credentials, TLS or backend latency | [Operational runbooks](runbooks.md) |

## Complete a monitoring task

Return only the selected signals' configuration, collection path, required
inputs and expected evidence. Keep production values separate from example
collector addresses and alert thresholds. Do not invent latency/error budgets
from example names or a single sample.

When inspection is authorized, correlate the failed user operation with time,
component version, sanitized logs and service/broker metrics. Check emission,
transport, collector ingestion and query separately. Follow one affected service
through that path before expanding the investigation. If only preparation is
authorized, provide those checks without claiming they ran.
