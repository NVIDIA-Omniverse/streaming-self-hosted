# Notifications API Reference

Choose [the release profile](../../GUIDE.md#release-selection) first. The previous `published`
profile uses Aggregation 1.5.6 / Consumer 1.10.0 and the available beta.2 resource
archives below. Released Aggregation 1.6.0 / Consumer 1.11.0 behavior is covered by
[notification operations](../operations/notifications.md), including negative
acknowledgements and queue limits. New wire operations require their matching
contracts; do not infer negative-ack fields from the older illustrative snippets.

> **Deployment info** (Helm charts, values files, RabbitMQ setup) is in `references/deployment/`.
> This file covers the **API specification** — how to publish and consume events using the
> Notifications APIs.

---

## Overview

The Notifications system exposes two separate services, each with dual gRPC and REST interfaces:

| Service | Purpose | Default ports |
|---------|---------|---------------|
| **Event Aggregation Service** | Accepts events from publishers and routes them via RabbitMQ | gRPC 50051 / REST 8000 in the release-referenced chart |
| **Event Consumer Service** | Streams events to subscribers with filtering | gRPC 50051 / REST 8000 in the release-referenced chart |

Resolve actual endpoints from the rendered Services and Discovery before connecting.
The released Aggregation 1.6.0 chart uses `rest.port: 8000`; the upstream
component skill says 8001 and older generic guidance said 8080. The installed map
uses the release-referenced chart value. Ports remain configurable deployment settings.

**API version:** `v1beta`
- REST prefix: `/api/v1beta/`
- gRPC package: `v1beta`

**Authentication:** Bearer token on all requests.
- REST: `Authorization: Bearer YOUR_TOKEN`
- gRPC: `metadata = [('authorization', 'Bearer YOUR_TOKEN')]`

**Released contract coordinates:** use
`nvidia/omniverse/notifications-aggregation-api:1.0.0-beta.3` and
`nvidia/omniverse/notifications-consumer-api:1.0.0-beta.3` for the current inventory.
Both archives were acquired and inspected on 2026-10-07. The consumer proto contains
`nack_delivery_tags` and optional `CreateDurableQueueRequest.queue_id` for same-ID
ensure-exists behavior. Read that proto and its imports before generating bindings;
do not infer wire fields from the illustrative examples below.

The fixed previous profile retains `notifications-*` **1.0.0-beta.2**. Its consumer
proto lacks these newer fields. Earlier documentation used `event-*` resource names and `beta-2` spelling.
Use the [published API overview](https://docs.omniverse.nvidia.com/ovstorage/ovstorage-guide/latest/index.html)
and the exact NGC coordinates above; historical names are not download coordinates.
The [publisher resource](https://catalog.ngc.nvidia.com/orgs/nvidia/teams/omniverse/resources/notifications-aggregation-api)
and [consumer resource](https://catalog.ngc.nvidia.com/orgs/nvidia/teams/omniverse/resources/notifications-consumer-api)
contain proto, OpenAPI and HTML documentation. Resource acquisition can require
customer entitlement and local authentication. The public [HTML reference](https://docs.omniverse.nvidia.com/ovstorage/notification-api/1.0.0-beta.2/api-reference.html)
has an independent documentation version; match wire behavior to the downloaded
resource. These archives do not establish that a service conformance suite was run.

---

## Event Structure

Every event contains these fields:

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `event_type` | string | Yes | Dot-notation identifier (e.g. `omni.storage.created`) |
| `message` | JSON object | Yes | Payload — structure defined by publisher/consumer contract |
| `occurred_at` | ISO 8601 timestamp | Yes | When the event occurred (UTC) |
| `resource` | object | No | Optional `resource_id` for consumer filtering |

**`event_type` conventions:** Use dot notation, lowercase, specific enough to filter on.
Common Omniverse storage events: `omni.storage.created`, `omni.storage.deleted`, `omni.storage.dir_created`, `omni.storage.dir_deleted`

Application-defined names such as `myapp.file.created` are separate contracts;
they do not select built-in Storage event permission handling. Use the exact
event names and payloads emitted by the intended producer.

**`resource_id`** should be path-like and hierarchical (e.g. `/projects/projectA/file.txt`).
If omitted, equivalent to `resource_id=""`.

**Consumed events** include two additional fields set by the service:
- `principal_identity` — identity of the publisher
- `published_at` — when the event was received by the aggregation service

---

## Publishing Events

### REST — Single Event

For authenticated curl examples, set `API_HEADERS_FILE` to an owner-readable file outside the repository containing the Authorization header supplied by the credential provider. Do not print it, enable tracing, or use curl `-L`: redirects must not forward the caller token to another origin. The argument contains only a file path; retain normal HTTPS certificate verification.

```bash
curl -q -X POST "https://<aggregation-service>/api/v1beta/events" \
  --header "@${API_HEADERS_FILE:?Path to protected Authorization header file}" \
  -H "Content-Type: application/json" \
  -d '{
    "event": {
      "event_type": "omni.storage.created",
      "message": { "file_name": "scene.usd", "file_size": 102400 },
      "occurred_at": "2024-10-16T14:30:00Z",
      "resource": { "resource_id": "/projects/myproject/scene.usd" }
    }
  }'
```

**Response (success):** `{ "result": { "event": {...}, "success": true } }`
**Response (failure):** `{ "result": { "event": {...}, "success": false, "failure_reason": "..." } }`

### REST — Batch (Multiple Events in Parallel)

```bash
curl -q -X POST "https://<aggregation-service>/api/v1beta/events/batch" \
  --header "@${API_HEADERS_FILE:?Path to protected Authorization header file}" \
  -H "Content-Type: application/json" \
  -d '{
    "events": [
      { "event_type": "omni.storage.created", "message": { "file_name": "a.usd" }, "occurred_at": "2024-10-16T14:30:00Z" },
      { "event_type": "omni.storage.deleted", "message": { "file_name": "b.usd" }, "occurred_at": "2024-10-16T14:30:01Z" }
    ]
  }'
```

**Response:** `{ "results": [ { "success": true }, { "success": false, "failure_reason": "..." } ] }`

Always check each result — some events in a batch may succeed while others fail.

### gRPC — PublishEvent

```protobuf
service EventPublishingService {
  rpc PublishEvent(PublishEventRequest) returns (PublishEventResponse);
  rpc BatchPublishEvents(BatchPublishEventsRequest) returns (BatchPublishEventsResponse);
}

message Event {
  string event_type = 1;
  google.protobuf.Struct message = 2;
  google.protobuf.Timestamp occurred_at = 3;
  EventResource resource = 4;  // Optional
}
```

### Publishing Best Practices

- Use batch publishing for multiple simultaneous events.
- **Batch limit:** Maximum 1000 events per batch publish request.
- Set `occurred_at` to when the event happened, not when it is published.
- Keep message payloads under 100KB; reference large data by URL.
- Establish consistent `resource_id` conventions across event types.

---

## Consuming Events

### Non-Durable vs Durable Queues

| | Non-Durable | Durable |
|---|---|---|
| **Setup** | None — auto-created on connect | Must create explicitly before consuming |
| **Events while disconnected** | May be retained until the disconnected queue expires; reconnect with its saved token | Matching events retained within message TTL, capacity, delivery and queue-lifetime limits |
| **Cleanup** | Disconnected queue expires after its configured TTL (default 20 seconds) | Explicit delete or idle expiry (default 24 hours without a consumer); expiry discards remaining messages |
| **Undeliverable events** | Dropped | Dead-lettered when supported; transfer and DLQ retention have loss limits |
| **Best for** | Real-time UI, live dashboards | Processing that must resume after disconnect within a configured recovery window |

Use a durable queue for reconnect recovery. If missing an event would break your
application, also provide source reconciliation; neither a durable queue nor its
DLQ guarantees lossless delivery.

> **Durable queues (1.10.0+):** Durable queues are backed by **RabbitMQ quorum queues** and
> require a **RabbitMQ 4.x** broker. Redelivery is bounded by a delivery-count limit rather
> than retried indefinitely. A durable-queue event that exhausts its delivery limit, expires,
> or overflows the queue's max length is eligible for **dead-lettering** for operator
> inspection and replay via `ManageDeadLetteredEvents`. Initial dead-letter transfer
> is at-most-once, and the DLQ also expires or drops messages at its limits. Idle
> expiry of the origin queue discards its remaining messages without dead-lettering.
> See [notification retention and DLQ limits](../operations/notifications.md).

---

### Consuming — Non-Durable (REST SSE)

```bash
# One built-in event type, all resource paths
curl -q -N "https://<consumer-service>/api/v1beta/events/stream" \
  --header "@${API_HEADERS_FILE:?Path to protected Authorization header file}" \
  -G --data-urlencode 'filter_groups=[{"event_type":"omni.storage.created","filters":[]}]'

# With filter by event type and resource path
FILTERS='[{"event_type":"omni.storage.created","filters":[{"filter_type":"starts_with_greedy","resource_id":"/projects/"}]}]'
curl -q -N "https://<consumer-service>/api/v1beta/events/stream" \
  --header "@${API_HEADERS_FILE:?Path to protected Authorization header file}" \
  -G --data-urlencode "filter_groups=$FILTERS"
```

**SSE response stream:**
```
event: message
id: 12345
data: {"event_type":"omni.storage.created","principal_identity":"user@example.com","occurred_at":"2024-10-16T14:30:00Z","published_at":"2024-10-16T14:30:01Z","message":{"file_name":"scene.usd"}}

event: reconnect_token
data: {"reconnect_token":"abc123xyz"}
```

**Reconnecting:** Forward the last received `Last-Event-ID` as described in
[notification operations](../operations/notifications.md). The deprecated query
parameter below also works while the disconnected queue exists. After expiry,
start a new stream with saved filters; missing events are not restored:
```bash
curl -q -N "https://<consumer-service>/api/v1beta/events/stream?reconnect_token=abc123xyz" \
  --header "@${API_HEADERS_FILE:?Path to protected Authorization header file}"
```

---

### Consuming — Durable Queue (REST SSE)

**Step 1: Create the queue (once, during application setup)**
```bash
curl -q -X POST "https://<consumer-service>/api/v1beta/queues/durable" \
  --header "@${API_HEADERS_FILE:?Path to protected Authorization header file}" \
  -H "Content-Type: application/json" \
  -d '{
    "filter_groups": [
      { "event_type": "omni.storage.created", "filters": [{ "filter_type": "starts_with_greedy", "resource_id": "" }] }
    ]
  }'
# Response: { "queue_id": "durable-queue-abc123" }
# Save this queue_id!
```

**Step 2: Consume from the queue**
```bash
curl -q -N "https://<consumer-service>/api/v1beta/events/stream-durable?queue_id=durable-queue-abc123" \
  --header "@${API_HEADERS_FILE:?Path to protected Authorization header file}"
# Reconnect while the queue exists using its saved queue_id. For a confirmed
# missing/expired queue, follow the selected profile's recovery procedure below.
```

For the **previous-profile Consumer 1.10.0 / beta.2 contract**, create a replacement queue
with the saved filters using Step 1, then persist and consume using the **returned
new queue ID**. That contract's creation request does not accept a caller-selected
`queue_id`; do not promise recreation with the expired ID. First distinguish a
missing queue from a wrong endpoint or authorization failure.

For **released Consumer 1.11.0 / beta.3 resources**, same-ID/idempotent recreation
uses the optional `CreateDurableQueueRequest.queue_id` field in the consumer proto.
Read the selected beta.3 definitions and imports before generating the request;
do not infer a REST mapping solely from a proto field.
Neither recovery path restores messages discarded when the old queue expired.

> **Acknowledgment (1.10.0+):** The REST durable SSE stream uses **server-side delayed
> acknowledgment** — the server auto-acknowledges each message after a short delay, and the SSE
> payload no longer carries `session_id` / `delivery_tag` fields. The former
> `POST /api/v1beta/events/ack-durable` endpoint has been **removed**. If you need explicit,
> per-message client acknowledgment (at-least-once with client-controlled acks), use the gRPC
> `ConsumeDurableEventsWithAcks` RPC instead of REST.

**Step 3: Delete the queue when done**
```bash
curl -q -X DELETE "https://<consumer-service>/api/v1beta/queues/durable?queue_id=durable-queue-abc123" \
  --header "@${API_HEADERS_FILE:?Path to protected Authorization header file}"
```

---

### Filter Types

| Filter type | Match behavior |
|-------------|---------------|
| `EQ` | Exact match on `resource_id` |
| `STARTS_WITH_LAZY` | Shallow prefix match (one level) |
| `STARTS_WITH_GREEDY` | Deep prefix match (all descendants) |
| `UNSPECIFIED` | Defaults to `EQ` |

---

### Consumer gRPC Service

```protobuf
service EventConsumerService {
  rpc ConsumeNonDurableEvents(stream ConsumeNonDurableEventsRequest)
      returns (stream ConsumeNonDurableEventsResponse);

  // Deprecated (1.10.0): unary request / server-streaming response, no client acks.
  // Preserved for backwards compatibility; prefer ConsumeDurableEventsWithAcks.
  rpc ConsumeDurableEvents(ConsumeDurableEventsRequest)
      returns (stream ConsumeDurableEventsResponse);

  // New (1.10.0): bidirectional stream. The server sends events carrying a
  // delivery_tag; the client streams acknowledgments back on the same stream.
  // Unacknowledged messages are redelivered on reconnect (at-least-once).
  rpc ConsumeDurableEventsWithAcks(stream ConsumeDurableEventsWithAcksRequest)
      returns (stream ConsumeDurableEventsWithAcksResponse);

  // New (1.10.0): operator inspect-and-replay of dead-lettered events (bidirectional
  // stream). The server streams DeadLetteredEvent messages (original event, dead-letter
  // reason — DELIVERY_LIMIT / EXPIRED / MAXLEN — origin queue, delivery count, and a
  // session-scoped delivery_tag); the client streams back REPLAY / DISCARD / LEAVE per
  // message. Requires the `inspect-and-replay-all-dlq` permission.
  rpc ManageDeadLetteredEvents(stream ManageDeadLetteredEventsRequest)
      returns (stream ManageDeadLetteredEventsResponse);

  rpc CreateDurableQueue(CreateDurableQueueRequest)
      returns (CreateDurableQueueResponse);
  rpc UpdateDurableQueue(UpdateDurableQueueRequest)
      returns (UpdateDurableQueueResponse);
  rpc DeleteDurableQueue(DeleteDurableQueueRequest)
      returns (DeleteDurableQueueResponse);
}
```

**`ConsumeNonDurableEvents` is bidirectional streaming** — the client can send updated
`filter_groups` and `previous_filter_groups` mid-stream to change filters without
disconnecting. This is also available via the REST SSE stream by reconnecting with the
`reconnect_token` and supplying new `filter_groups` + `previous_filter_groups` query parameters.

Consumer gRPC endpoint: use the advertised/rendered Service endpoint. The referenced
Consumer 1.11.0 chart defaults `service.grpc.port` to 50051; a standalone process or
configured deployment can use a different port, including 50052.

---

## REST Endpoint Summary

### Event Aggregation Service

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/v1beta/events` | Publish a single event |
| `POST` | `/api/v1beta/events/batch` | Publish multiple events in parallel |
| `GET` | `/api/v1beta/health` | Health check |

### Event Consumer Service

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/v1beta/events/stream` | Non-durable SSE stream |
| `GET` | `/api/v1beta/events/stream-durable` | Durable SSE stream (requires `queue_id`) |
| `POST` | `/api/v1beta/queues/durable` | Create durable queue |
| `PATCH` | `/api/v1beta/queues/durable` | Update durable queue filters |
| `DELETE` | `/api/v1beta/queues/durable` | Delete durable queue |
| `GET` | `/api/v1beta/metrics/channel-pool` | Channel pool utilization metrics |
| `GET` | `/api/v1beta/health` | Health check |

---

## Channel Pool Metrics

The Event Consumer Service exposes a channel pool metrics endpoint used by autoscalers
to make scaling decisions based on channel pool capacity.

```bash
curl -q "https://<consumer-service>/api/v1beta/metrics/channel-pool" \
  --header "@${API_HEADERS_FILE:?Path to protected Authorization header file}"
```

**Response:**
```json
{
  "utilization_percent": 75,
  "channels_in_use": 75,
  "channels_total": 100
}
```

| Field | Type | Description |
|-------|------|-------------|
| `utilization_percent` | integer (0-100) | Percentage of channel pool capacity in use |
| `channels_in_use` | integer | Number of channels currently in use |
| `channels_total` | integer | Maximum number of channels available in the pool |

A `503 Service Unavailable` response from streaming endpoints indicates the channel pool
is exhausted. Clients should retry with exponential backoff.

---

## Storage Event Types

These event types are published by the Storage Service when bucket notifications are configured:

| Event type | Description |
|------------|-------------|
| `omni.storage.created` | A file was created or updated |
| `omni.storage.deleted` | A file was deleted |
| `omni.storage.dir_created` | A directory was created |
| `omni.storage.dir_deleted` | A directory was deleted |

---

## Permissions

| Action | Required permission |
|--------|-------------------|
| Publishing events | `publish-event` |
| Creating durable queues | `create-durable-queues` |
| Consuming from durable queues | `consume-durable-queues` |
| Deleting durable queues | `delete-durable-queues` |
| Inspecting/replaying dead-lettered events (`ManageDeadLetteredEvents`) | `inspect-and-replay-all-dlq` |

See [Custom Notifications Adapter](../development/custom-notifications-adapter.md) for full permissions documentation.

---

## Cloud Load Balancer Guidance

AWS NLB/ALB and Azure LB idle timeouts (typically 60s to 4 minutes) can cause
`UNAVAILABLE` errors on long-lived SSE and gRPC streams. Use reconnect tokens
(non-durable) or queue IDs (durable) to handle disconnections gracefully and
resume consumption within the service's retained state and configured expiry and
capacity limits. If that state expires or events are no longer retained, reconcile
with the source before continuing.

---

## Error Codes

| HTTP | gRPC | Meaning |
|------|------|---------|
| 401 | UNAUTHENTICATED | Invalid/expired token |
| 403 | PERMISSION_DENIED | Not authorized for this event type or action |
| 400 | INVALID_ARGUMENT | Invalid request format |
| 404 | NOT_FOUND | Queue ID not found |
| 503 | RESOURCE_EXHAUSTED | Service temporarily overloaded — retry with backoff |
| 500 | INTERNAL | Server error |
