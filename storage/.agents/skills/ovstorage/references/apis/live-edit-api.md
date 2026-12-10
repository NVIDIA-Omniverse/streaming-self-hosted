# Live Edit API Reference

> Omniverse Storage APIs Developer Guide **1.3.0**, Live Edit Service **0.1.1**.
> Read [deployment](../deployment/live-edit-service.md) for Helm, Valkey, checkpoints
> and Discovery, and [operations](../operations/live-edit.md) for validation and recovery.
> This reference covers sessions, layer edits and subscriptions; obtain the running service's
> wire schema through gRPC reflection when implementing a client.

---

## Overview

Live Edit lets multiple users collaborate on Omniverse scene layers in a shared live session.
It is a **stateful** service: it parses and applies each layer edit and reconstructs current
state for clients that join late or reconnect. It is not a message broker, and it does not use
RabbitMQ or the Notifications services.

| Service | Purpose | Default ports |
|---------|---------|---------------|
| **Live Edit Service** | Sessions, presence, layer edits and subscriptions | gRPC 50001 / Metrics 9090 |

**API version:** `v1alpha`
- gRPC service: `nvidia.omniverse.live.v1alpha.LiveService` (not `LiveEditService`)
- **gRPC only.** There is no REST or SSE editing API. Port 9090 serves HTTP Prometheus `/metrics` only; it is not a REST editing port.

**Authentication:** Bearer token on every `LiveService` RPC, including `Ping`.
- gRPC: `metadata = [('authorization', 'Bearer YOUR_TOKEN')]`
- gRPC health, server reflection and the Discovery capabilities RPC are unauthenticated.
  The latter is `nvidia.omniverse.discovery.capabilities.v2alpha.CapabilitiesService/ListServices`
  and advertises `LiveService`; its static response is not a readiness check.

**Proto file:** `nvidia/omniverse/live/v1alpha/live_service.proto`. Server reflection is
enabled, so tools such as `grpcurl` can fetch the schema from a running service.

**Client support:** clients need Live Edit protocol support. Installing the service does not
make an arbitrary USD application collaborative. Live sessions do not save or merge edits into
the base asset — that remains the application's save workflow.

**Client checklist** (details below):
- Every `CreateLayer` — including an overwrite — starts a new `object_id` generation;
  `UpdateLayer` with a stale `object_id` gets `FAILED_PRECONDITION`.
- Apply a subscription delivery only after `total_size` bytes have arrived; discard partial
  deliveries on disconnect.
- Resubscribe with the last **fully applied** `object_id` / `sequence_num`, with bounded backoff.
- A header with `total_size: 0` means "caught up", not end of stream.
- Matching nonempty `client_id` on update and subscribe suppresses the writer's own updates.

---

## Service Definition

```protobuf
service LiveService {
  rpc CreateSession(CreateSessionRequest) returns (CreateSessionResponse);
  rpc DeleteSession(DeleteSessionRequest) returns (DeleteSessionResponse);
  rpc ListSessions(ListSessionsRequest) returns (ListSessionsResponse);
  rpc JoinSession(stream JoinSessionRequest) returns (stream JoinSessionResponse);
  rpc CreateLayer(stream CreateLayerRequest) returns (CreateLayerResponse);
  rpc UpdateLayer(stream UpdateLayerRequest) returns (UpdateLayerResponse);
  rpc DeleteLayer(DeleteLayerRequest) returns (DeleteLayerResponse);
  rpc StatLayer(StatLayerRequest) returns (StatLayerResponse);
  rpc SubscribeReadLayer(SubscribeReadLayerRequest) returns (stream SubscribeReadLayerResponse);
  rpc Ping(PingRequest) returns (PingResponse);
}
```

| RPC | Shape | Request → Response |
|-----|-------|--------------------|
| `CreateSession` | Unary | `path`, `name` → `session_id`. `path` is an existing base asset address in Storage. |
| `ListSessions` | Unary | `path` → `sessions[]` (`session_id`, `name`, `created_by_user_name`, `created_at`) |
| `DeleteSession` | Unary | `session_id` → empty. Deletes the session and its layers. |
| `JoinSession` | Bidirectional stream | First request `header {session_id, user_application}`, then `message {data}`. First response `connected {connection_id}`, then `peer_joined`, `peer_left`, `peer_message`. |
| `CreateLayer` | Client stream | `header {session_id, layer_name}`, then `chunk {data}` → `object_id` |
| `UpdateLayer` | Client stream | `header {session_id, layer_name, object_id, timestamp_microseconds_since_epoch, client_id}`, then `chunk {data}` → `sequence_num`, `server_timestamp_microseconds_since_epoch` |
| `DeleteLayer` | Unary | `session_id`, `layer_name` → empty |
| `StatLayer` | Unary | `session_id`, `layer_name` → `created_by_user_name`, `created_at`, `last_modified_at` |
| `SubscribeReadLayer` | Server stream | `session_id`, `layer_name`, `object_id`, `sequence_num`, `client_id` → `header` / `chunk` deliveries |
| `Ping` | Unary | `client_timestamp_microseconds_since_epoch` → echoed client timestamp + server timestamp |

`StatLayer` does **not** return `object_id` or `sequence_num` — take those from `CreateLayer`
and from subscription headers. Timestamps are microseconds since the Unix epoch. `JoinSession`
carries presence and peer messages, not layer content.

---

## Calling the API with grpcurl

Server reflection is enabled, so `grpcurl` needs no local proto files. In protobuf JSON,
`uint64` fields are decimal strings and `bytes` fields are base64. Use the
[grpcurl 1.9.3 header-expansion option](https://github.com/fullstorydev/grpcurl/blob/v1.9.3/cmd/grpcurl/grpcurl.go)
with a **single-quoted literal** environment reference: grpcurl expands it inside
the process. Load the token from a private local provider/file, never a command
argument, and keep shell tracing and verbose request logging disabled. The temporary
process environment still requires a trusted local account. `-rpc-header` avoids
sending the bearer token on the unauthenticated reflection request.

```bash
LIVE_EDIT=live-edit.example.com:443      # or localhost:50001 via port-forward (add -plaintext)
(
set +x
: "${LIVE_EDIT_AUTH_TOKEN_FILE:?Path to the private caller-token file}"
[[ -f "${LIVE_EDIT_AUTH_TOKEN_FILE}" && -r "${LIVE_EDIT_AUTH_TOKEN_FILE}" ]] || exit 1
LIVE_EDIT_AUTH_TOKEN="$(< "${LIVE_EDIT_AUTH_TOKEN_FILE}")"
[[ -n "${LIVE_EDIT_AUTH_TOKEN}" ]] || exit 1
export LIVE_EDIT_AUTH_TOKEN

# Create a session on an existing base asset
grpcurl -expand-headers -rpc-header 'authorization: Bearer ${LIVE_EDIT_AUTH_TOKEN}' -d '{"path":"https://assets.example.com/project/scene.usd","name":"review"}' \
  "$LIVE_EDIT" nvidia.omniverse.live.v1alpha.LiveService/CreateSession
# returns the new session_id

# List sessions for that asset
grpcurl -expand-headers -rpc-header 'authorization: Bearer ${LIVE_EDIT_AUTH_TOKEN}' -d '{"path":"https://assets.example.com/project/scene.usd"}' \
  "$LIVE_EDIT" nvidia.omniverse.live.v1alpha.LiveService/ListSessions

# Inspect a layer
grpcurl -expand-headers -rpc-header 'authorization: Bearer ${LIVE_EDIT_AUTH_TOKEN}' -d '{"session_id":"SESSION_ID","layer_name":"root"}' \
  "$LIVE_EDIT" nvidia.omniverse.live.v1alpha.LiveService/StatLayer
) # The token environment is discarded with this subshell.
```

Layer content cannot be hand-written with `grpcurl` — see the payload format below.

---

## Layer Uploads and Generations

**Framing:** send exactly one `header` first, then zero or more `chunk` messages.

**Payload format:** each upload is a binary **OMPF container holding an OODF delta plus any
external values**. It is not USD text, a JSON patch or an arbitrary blob. Use a Live
Edit-capable client or its codec; do not invent a FlatBuffers schema or container format.

**Generations:** every `CreateLayer` — including overwriting an existing layer — allocates a
new `object_id` and restarts its sequence at 1. `UpdateLayer` must name the current
`object_id`; a stale ID returns `FAILED_PRECONDITION`. Re-read the current generation before
deciding whether an edit can be reapplied.

**Size limits:**

| Limit | Default | Error |
|-------|---------|-------|
| Total upload bytes (`layer.max_size`) | 104857600 (100 MB) | `RESOURCE_EXHAUSTED` |
| Single gRPC message | 4 MB (gRPC library default, not configurable) | `OUT_OF_RANGE` — send large uploads as multiple chunks |
| Chunk count | `layer.max_size / 1024` | `INVALID_ARGUMENT` |
| Missing / repeated header, chunk before header | — | `INVALID_ARGUMENT` |

A connection dropped mid-upload ends the call with `CANCELLED`; the upload may be retried.

---

## Subscriptions and Reconnects

Subscribe with the **wire field names** `object_id` and `sequence_num` — the last version the
client has fully applied.

| Request | Server behavior |
|---------|-----------------|
| `object_id: 0, sequence_num: 0` | Full content of the current generation |
| Stale or different `object_id` | Full content of the current generation |
| Same generation, behind | Catch-up from retained state; missed edits may be coalesced into one delivery |
| Already current | Header-only acknowledgement (`total_size: 0`, both timestamps 0), then future updates |

The caught-up acknowledgement is **not** end-of-stream.

**Delivery framing:** each delivery starts with `header {object_id, sequence_num, total_size, ...}`
followed by chunks. Accumulate chunks until `total_size` bytes have arrived, then apply the
update and advance the resume cursor. Discard a partial delivery on disconnect.

**Reconnecting:**
- On `UNAVAILABLE` or a dropped stream, resubscribe with bounded exponential backoff, using the
  last **fully applied** `object_id` / `sequence_num`. gRPC libraries do not resume a server
  stream automatically.
- A stream can also end with `OK` (for example, during pod shutdown). Treat that as "reconnect",
  not "done", or the client stays detached.
- A reconnect may land on a different replica; no session affinity is required.

> **After a backup restore**, reconnecting clients can hold content newer than the recovered
> backup. Reload the layer from empty client state (`object_id: 0, sequence_num: 0`) instead of
> resuming the cached cursor. See the recovery section of `references/operations/live-edit.md`.

**Self-echo suppression:** when `UpdateLayer` and `SubscribeReadLayer` carry the same nonempty
`client_id`, the writer's own updates are not delivered back to it. Use different IDs (or omit
one) when testing delivery between two clients. `client_id` is at most 256 bytes, with no
control characters or `|`; empty disables suppression.

---

## Permissions

| RPC | Permission the API declares |
|-----|-----------------------------|
| `ListSessions`, `JoinSession`, `StatLayer`, `SubscribeReadLayer` | Read on the base asset |
| `CreateSession`, `DeleteSession`, `CreateLayer`, `UpdateLayer`, `DeleteLayer` | Write on the base asset |

Live Edit checks access by forwarding the caller's token to Storage for the session's base
asset. It does not call the Permissions (PARC) API.

> **Known limitation (0.1.1):** read and modifying operations both use Storage's read/stat access
> check. A caller who can read the base asset can also modify its live sessions and layers.
> Do not rely on Storage read-versus-write permissions to provide a read-only Live Edit
> participant role. Admit only participants authorized to modify the affected assets;
> if that restriction cannot be enforced independently, do not expose this Live Edit
> deployment to read-only asset users. This does not add a server-side write check.

---

## Cloud Load Balancer Guidance

`JoinSession` and `SubscribeReadLayer` are long-lived streams. Load balancer and ingress idle
timeouts end them; the chart's Contour route allows 240 minutes for these two RPCs. Clients
must reconnect as described above whenever a stream ends.

---

## Error Codes

| gRPC status | Meaning | Client action |
|-------------|---------|---------------|
| `UNAUTHENTICATED` | Missing, invalid or expired bearer token | Refresh the token |
| `PERMISSION_DENIED` | Caller cannot access the base asset | Check access in Storage |
| `NOT_FOUND` | Session, layer or base asset does not exist | Do not retry with fabricated IDs |
| `ALREADY_EXISTS` | Session name already used for that asset | Reuse the existing session |
| `FAILED_PRECONDITION` | Stale `object_id` on `UpdateLayer` | Re-read the current generation |
| `INVALID_ARGUMENT` | Bad framing, content or field values | Fix the request; retrying will not help |
| `RESOURCE_EXHAUSTED` | Upload larger than `layer.max_size` | Reduce the upload |
| `OUT_OF_RANGE` | One gRPC message over 4 MB | Split the payload into smaller chunks |
| `CANCELLED` | Upload connection dropped mid-stream | Retry the upload |
| `UNAVAILABLE` | Transient service or dependency failure | Retry with bounded backoff; diagnose capacity and dependency health |
| `INTERNAL` | Server error (details are in server logs, not on the wire) | Report; do not retry indefinitely |
