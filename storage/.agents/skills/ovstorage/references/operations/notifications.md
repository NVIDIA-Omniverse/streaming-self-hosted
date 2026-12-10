# Operate notification publishing and delivery

Use this reference to prepare, deploy, upgrade, size or troubleshoot released Event
Aggregation **1.6.0** and Event Consumer **1.11.0**, as documented in the Omniverse Storage APIs Developer Guide **1.3.0**.
Select [the release profile](../../GUIDE.md#release-selection) first. The published
snapshot instead uses Aggregation **1.5.6** / Consumer **1.10.0**; follow those
charts' values/schema and the [published notification API](https://docs.omniverse.nvidia.com/ovstorage/notification-api/1.0.0-beta.2/index.html).
Do not apply new NACK or queue-creation fields to its older consumer contract.
Retain existing authentication, ingress and broker overrides when updating values.

Documentation: **Omniverse Storage APIs Developer Guide 1.3.0**. See the [published documentation](https://docs.omniverse.nvidia.com/ovstorage/ovstorage-guide/latest/index.html) and [released NGC inventory](../changelog.md#published-ngc-artifact-versions).

## Upgrading to Consumer 1.10.0

For an installed **1.10.0** client, `POST /api/v1beta/events/ack-durable` was removed.
Explicit client acknowledgements use the gRPC `ConsumeDurableEventsWithAcks`
bidirectional stream. REST `stream-durable` instead uses server-side delayed
acknowledgement and no longer carries `session_id` or `delivery_tag`. This release
uses RabbitMQ 4.x quorum queues; exhausted deliveries, message expiry and overflow
can dead-letter messages. That does not recover messages discarded by **1.11.0
idle queue expiry**, and dead-letter capture is not guaranteed lossless. Do not
apply the newer NACK/schema fields to an older acquired contract.

## Task handoff

For a durable-queue recovery answer, retain the deployment-wide queue ID and
filters, call `CreateDurableQueue` with `queue_id` and `filter_groups`, verify
quorum type and bindings, then reconnect. Give the effective origin message TTL,
message-count/drop-head and delivery-limit bounds (or the documented defaults
when no overrides are supplied), separately from idle queue expiry and DLQ
retention. Include reconciliation of permanently lost events; recreating a queue
is not replay. Queue permissions do not establish ownership of an individual ID.
For policy changes, inspect the **effective RabbitMQ policy** after the hook runs.

For negative acknowledgements, RabbitMQ can requeue immediately; implement bounded
consumer-side retry spacing and budget, not a tight NACK loop. Separate initial
at-most-once dead-letter capture from broker-confirmed replay, and explain
`ACTION_REPLAY`, `ACTION_DISCARD` and `ACTION_LEAVE` before choosing an action.
For capacity values, verify parameter units and cross-field constraints against
the selected version and current overrides before emitting a runnable combination.

## Obtain the release's configuration and API contracts

The NGC charts and API resources require the account, org/team access and Storage
APIs enablement described in [NGC prerequisites](../quickstart.md#accessing-the-ngc-catalog).
Use the configured local NGC CLI profile for API resources and a protected netrc file for
the chart downloads below. Never ask for the token in chat. The NGC inventory selected by profile `1.3.0` is published; diagnose failed downloads using the exact
artifact coordinate and customer access requirements. A chart URL
returning `403` does not by itself diagnose credentials or artifact existence.
Documentation website access is a separate prerequisite;
if a linked page is unavailable, report that gap and use only verified packaged
guidance for the task, without substituting a different contract version.

Inspect the pinned charts before changing settings. Run downloads in the user's chosen deployment workspace:

Use a locally provisioned, owner-readable NGC netrc file outside the repository. Set `NGC_NETRC_FILE` to its path; its machine entry must be exactly `helm.ngc.nvidia.com`. Keep the API key in that protected file, never in shell arguments, chat or logs. Downloads require HTTPS and do not follow redirects.

```bash
curl -q --fail --show-error --proto '=https' \
  --netrc-file "${NGC_NETRC_FILE:?Path to protected NGC netrc file}" \
  --output "event-aggregation-service-1.6.0.tgz" "https://helm.ngc.nvidia.com/nvidia/omniverse/charts/event-aggregation-service-1.6.0.tgz"
tar -xvf "event-aggregation-service-1.6.0.tgz"
curl -q --fail --show-error --proto '=https' \
  --netrc-file "${NGC_NETRC_FILE:?Path to protected NGC netrc file}" \
  --output "event-consumer-service-1.11.0.tgz" "https://helm.ngc.nvidia.com/nvidia/omniverse/charts/event-consumer-service-1.11.0.tgz"
tar -xvf "event-consumer-service-1.11.0.tgz"
helm show values ./event-aggregation-service
helm show values ./event-consumer-service
ngc registry resource download-version "nvidia/omniverse/notifications-aggregation-api:1.0.0-beta.3"
ngc registry resource download-version "nvidia/omniverse/notifications-consumer-api:1.0.0-beta.3"
```

The API resource version differs from the service version and from the [Notifications API documentation](https://docs.omniverse.nvidia.com/ovstorage/notification-api/1.0.0-beta.2/index.html) directory version. If a resource cannot be obtained, identify the unavailable prerequisite; do not substitute an arbitrary newer schema. See the [resource version mapping](../apis/notifications-api.md#overview) before attempting acquisition.

## Prepare authentication and authorization

Both services must use the same RabbitMQ broker and vhost. Tokenless examples are for the getting-started deployment.

- Every `principalSource` except `disabled` requires a token and a nonempty resolved identity. `jwt` and `jwtUnverified` read `openId.principalIdClaim` (default `sub`); `opaque` reads that field from the IdP userinfo response; `userInfoService` requires a nonempty response `id`.
- `jwtUnverified` does not validate signature, audience or expiry. Use it only behind a component that already validates tokens. Direct untrusted access needs independently verified token validation, including [issuer enforcement](#verify-issuer-enforcement).
- Aggregation JWT audiences come only from the `default` client registration's `clientId`. Consumer additionally supports `openId.additionalJwtAudience`.
- `principalSource: disabled` requires authorization gates to be disabled. Authentication alone does not enforce queue or DLQ permissions.
- Enable `permissions.enabled` and configure its endpoint for both services' permission-service checks. Aggregation requires `publish-event` on each `EventType`; a batch checks all distinct event types before publishing.
- Consumer has a separate `permissions.storage_permissions.enabled` gate and endpoint array. Durable storage events use the permission-service gate; non-durable storage events use the storage-service gate. Enable both to enforce both paths. Aggregation has no storage gate.

For Aggregation upgrades, invalid credentials now take precedence over request-validation errors, except oversized requests. Test clients that depend on error ordering.

### Verify issuer enforcement

Issuer enforcement must be verified separately from a successful JWT signature or
audience check. In a local test on **2026-10-09**, Aggregation **1.6.0** and Consumer
**1.11.0** with `principalSource: jwt` accepted correctly signed tokens with the
expected key and audience but a different issuer for `PublishEvent` and
`CreateDurableQueue`. This observation does not establish behavior in every
configuration or imply that every claim was promised to be validated by the docs.

Before claiming issuer isolation for untrusted clients, test the wrong-issuer
negative control in the authorized deployment, alongside invalid-signature,
wrong-audience, expired-token and intended-valid-principal checks. Require an
independently verified issuer-enforcing ingress whose backend cannot be reached
through a bypass path, or a component-owner-confirmed fix. Neither mitigation is
established merely by selecting `jwt`; notification ingress enforcement must itself
be verified. Keep issuer validation separate from queue/event permission checks.
If execution is not authorized, prepare these checks and leave their outcomes
unverified rather than claiming isolation.


## Handle publishing failures and size Aggregation

REST bodies default to 4 MiB including the JSON envelope (`rest.maxRequestBytes: 4194304`, positive integer). REST batches must contain 1-1000 events and fit the byte limit. HTTP `413` closes the connection; split or reduce the request before retrying. gRPC has a separate 4 MiB inbound limit and returns `RESOURCE_EXHAUSTED`; changing the REST setting does not change gRPC.

Before raising limits, inspect RabbitMQ `max_message_size`, pod memory, event sizes and expected concurrency. Published messages may exceed the incoming request size.

HTTP `200` does not prove successful publication. Inspect `result.success` and `failure_reason`, and every entry in batch `results`; gRPC also returns per-event results. Retry transient failed entries with backoff without resending successful entries. Lost responses leave outcomes uncertain, so consumers must tolerate duplicates. Do not depend on pool exhaustion producing HTTP `503`.

Aggregation defaults:

| Setting | Value and meaning |
|---|---|
| `rabbitmq.channel_pool_size` / `channel_pool_min_size` | 25 / 5 channels |
| `rabbitmq.channel_client_limit` | 1 |
| `rabbitmq.channel_overflow_enabled` | `true`: additional operations share channels; this is not a concurrency cap |
| `rabbitmq.channel_wait_ms` | 500 ms |
| `replicaCount` / `autoscaling.enabled` | 1 / `false` |

For a bounded pool, disable overflow: operations are limited to pool size x client limit, wait up to `channel_wait_ms`, then return failed publish results. Channel sharing means one channel error can affect multiple in-flight operations. Size replicas and autoscaling from measured workload and broker capacity.

## Size Consumer and preserve streams

Keep `service.rest.enabled: true` for the default channel-pool autoscaler. Do not attach a second autoscaler to the same Deployment.

At chart defaults, 100 channels x 8 streams gives a packing target of 800; the 80-slot readiness reserve gives 720 usable stream slots. More than 720 active streams makes the pod unready for new main-Service connections while existing streams continue. The admission cap is separate: the default computed cap is 3342; REST/SSE and proxied gRPC refuse new streams from 2071, reserving remaining capacity for direct gRPC. Capacity refusals use HTTP `503` or gRPC `RESOURCE_EXHAUSTED`; reconnect with backoff.

These counts depend on configuration. `broker_stream_memory_budget_mib` defaults to 1024 MiB across the fleet; autoscaling defaults to 3-10 replicas. Raising `maxReplicas` divides the same budget across more pods and lowers per-pod caps; it also rolls pods. Allocate actual broker RAM and allow for durable queues, replication and disconnected queues before raising the budget. `max_non_durable_streams_per_pod` bypasses the computed budget; use measured fleet capacity. For a single replica, align `max_re_routable_streams_per_pod` with the chosen admission cap.

Before changing capacity values, inspect the effective RabbitMQ policy on the
affected queues as well as the service configuration and broker-memory budget.
For the proposed rollout, include a client recovery acceptance check: reconnect
affected streams using the selected protocol's documented filters, cursor and
acknowledgement rules, then verify publish/receive resumes within the applicable
retention window. Record any lost interval or failed reconnect. A ready Deployment,
HPA target or successful Helm hook is not evidence that the effective policy or
client stream recovery is correct; keep unexecuted checks explicit.

Durable consumers and DLQ browsing use a separate pool: `durable_channel_pool_size: 100`, `durable_channel_client_limit: 1`. The non-durable autoscaler does not measure this pool. Scaling to zero disables the fleet; the autoscaler needs reporting pods to restore its floor.

Preserve streaming routes for all four gRPC streaming methods, including `ManageDeadLetteredEvents`, and both REST streams. Chart retries help initial connection failures or capacity refusals; they cannot resume established streams. Direct clients use the main Service and must not set `X-Via-Proxy` themselves.

For REST non-durable reconnects, forward `Last-Event-ID`. The deprecated `reconnect_token` parameter still works. A disconnected queue expires after 20 seconds by default (`rabbitmq.non_durable_queue_ttl_seconds`); after expiry, open a new stream using saved filters. Events published while the queue was absent cannot be recovered through it. Inspect SSE `error` events even after HTTP `200`.

## Prepare durable queues and policy management

RabbitMQ 4.x with quorum queues is required for DLQ capture. The release pins `4.1.3-debian-12-r1`, while the operations guidance recommends 4.1.5 or newer because 4.0.5-4.1.4 has a policy-repair bug when delivery limits are disabled. Keep this difference explicit: the chart rejects negative `deliveryLimit`. Selecting a newer broker is a separate validated deployment decision.

Enable broker persistence; without it, pod restart loses queues and messages. For production HA, prepare a multi-node cluster before Consumer starts and declares its DLQ. Scaling an existing broker adds nodes without adding replicas to existing quorum queues; inspect Raft membership and use `rabbitmq-queues grow "rabbit@<new-node-name>" all` for each new node after it joins, using names from `rabbitmqctl cluster_status`.

The policy hook requires:

- `policyHook.managementApi.baseUrl`: actual management endpoint, without a trailing path; do not assume port 15672 on a managed broker.
- `policyHook.managementApi.vhost`: identical to the service's AMQP vhost.
- `policyHook.managementApi.existingSecret.name`: namespace-local Secret with `username` and `password`, using a management principal with `policymaker` and vhost access.

Use a separate management credential from the service AMQP credential. The hook runs post-install/post-upgrade: pods may already run when a policy failure fails the release. Verify policy success before starting durable workloads.

Default `policyHook.policy.definition` values are `deliveryLimit: 10`, `messageTtlMs: 86400000`, `maxLength: 100000`, `overflow: drop-head`, and `expiresMs: 86400000`. The policy targets `^event-queue:` with `apply-to: quorum_queues`. Only one regular policy applies; a higher-priority matching policy displaces these bounds rather than merging them.

Retune origin-queue bounds through Helm and verify the effective broker policy. Disabling the hook does not remove an already applied policy. If no policy has ever applied, configure equivalent bounds yourself before workloads. An unchanged policy is deliberately not rewritten because applying it resets matching queues' idle clocks.

## Recover an expired or migrated durable queue

Queue IDs match `^[A-Za-z0-9._-]{1,200}$` and are deployment-wide. Persist each ID together with its filters. Create is ensure-exists: an existing queue is returned with its original filters. Create/update, consume and delete permissions do not enforce per-queue ownership.

Default queue expiry is 24 hours without an attached consumer. Publishing and redeclaring do not keep it alive. Queue expiry discards remaining messages rather than sending them to the DLQ; matching queue TTL and message TTL does not eliminate this loss.

On REST `404` or gRPC `NOT_FOUND`, recreate with the stored `queue_id` and `filter_groups`, then reconnect. Lost events are not recovered by recreation. For legitimately infrequent consumers, choose a longer `expiresMs`; `null` disables expiry, while zero is invalid.

When upgrading old identity-prefixed queues:

1. Inventory IDs, filters and messages; resolve deployment-wide ID collisions and save the client mapping.
2. Pause publishers and drain old queues using the old service. Resolve dead letters addressed to old broker names.
3. Deploy the new service and verify the policy. A classic queue cannot be redeclared as quorum; never delete a queue containing needed messages.
4. Explicitly create destination queues, verify quorum type and bindings, connect mapped clients, then resume publishers.
5. Plan rollback around the broker names understood by each version. A reconnect alone does not create a queue.

## Acknowledge failures and triage dead letters

Durable consumers support negative acknowledgements in this release. Read the released `ConsumeDurableEventsWithAcks` request schema before generating client code; preserve its stream-local delivery tags and negative-acknowledgement semantics. Do not teach that the client can only acknowledge or disconnect. Keep retry delays bounded and account for RabbitMQ 4.1 requeues consuming the delivery budget.

Durable prefetch defaults to 20. `consumerTimeoutMs` defaults to `null`, leaving broker timeout in force (30 minutes by default on RabbitMQ 4.1); there is no service-level 60-second default. `OMNI_EVENTS_CONSUMER_TIMEOUT_MS` is removed and ignored. Size timeout above prefetch x worst-case processing time; the chart rejects values below 60000 ms, and RabbitMQ discourages less than five minutes.

The supported DLQ operator interface is the bidirectional gRPC method:
`nvidia.omniverse.notifications.consumer.v1beta.EventConsumerService/ManageDeadLetteredEvents`

Use the released Consumer specification and configured endpoint (chart default gRPC port 50051; standalone container default 50052). There is no REST/SSE equivalent. With `permissions.enabled: true`, grant `event-consumer-service:inspect-and-replay-all-dlq`; without enforcement this gate is bypassed.

Open the request stream with `{}` and keep it open. Inspect each response's reason and origin queue before sending actions. Delivery tags are valid only on this live stream; never reuse them after reconnecting.

| Action | Consequence |
|---|---|
| `ACTION_REPLAY` | Publishes to the recorded origin queue; acknowledges the DLQ copy after broker confirmation. Duplicates remain possible. |
| `ACTION_DISCARD` | Permanently removes the message. |
| `ACTION_LEAVE` | Requeues for later triage; repeated requeues consume the DLQ delivery budget on RabbitMQ 4.1. |

Example subsequent request: `{"actions":[{"deliveryTag":"42","action":"ACTION_REPLAY"}]}`. Use a tag actually received on that stream. Check every `actionOutcome`: `OUTCOME_REPLAYED` confirms publication, not successful downstream processing. `OUTCOME_ORIGIN_QUEUE_DELETED` and `OUTCOME_REPLAY_FAILED` preserve the copy subject to retention/redelivery limits.

Fix poison-message failures before replaying `REASON_DELIVERY_LIMIT`; resolve backlog/capacity and assess historical relevance for `REASON_EXPIRED` or `REASON_MAXLEN`. Replay cannot redirect to a new destination. Verify a recreated queue still belongs to the intended application. The DLQ is global; this permission exposes all dead letters without per-event browsing checks.

The DLQ defaults to `events.dlq`, 14-day message TTL and 1,000,000 messages with `drop-head`; overflow or expiry permanently discards messages. Initial dead-letter transfer is at-most-once and is not made lossless by confirmed replay. DLQ bounds are declaration-time environment settings, not the origin-queue policy. Changing them does not retune an existing queue; inspect `Dead-letter queue argument mismatch` logs. Adding those variables to `event-services-env` alone does not inject them.

## Roll out, observe and verify

Both charts require `terminationGracePeriodSeconds >= settleDelaySeconds + drainWindowSeconds + 10`. Defaults: Aggregation settle/drain/grace = 15/5/60 seconds; Consumer = 15/30/60. Retain extra shutdown headroom. Consumer's old `preStopDelaySeconds` key is rejected; use `settleDelaySeconds`. Clients must reconnect after termination.

For both services, independently enable `observability.metrics` and `observability.tracing` with an OTLP `endpoint.grpc` for each enabled signal. HTTP endpoints are ignored. Either enabled signal overrides legacy `telemetry`; log export uses tracing's endpoint or metrics' endpoint. Disable legacy `telemetry.enabled` too when turning export off.

Monitor failed publish results as well as HTTP status. Authentication refusals may have no REST request span; Aggregation logs authentication and oversized-body refusals at `WARNING`. Non-durable telemetry uses `queue_ref` instead of `queue_id`; durable queues retain `queue_id`.

Before applying values, run `helm lint` and inspect rendered manifests with the same ordered overrides used for deployment. After deployment, verify both rollouts, Consumer's queue-policy Job and its logs, and the effective RabbitMQ policy. Hook jobs are retained for 900 seconds by default.

Check each service's `/api/v1beta/health` on its REST port. Consumer's `/api/v1beta/metrics/channel-pool` reports one pod; `channels_in_use` and `channels_total` are stream slots despite their names. Above-target use does not necessarily mean admission-cap exhaustion. Keep readiness pressure separate from gRPC liveness to avoid restarting healthy busy pods.

Run authenticated chart smoke tests plus an end-to-end publish/receive test before production traffic. Aggregation has four smoke tests and Consumer six. Configure `tests.auth` and required permissions; disable REST smoke tests when that API is disabled. Test negative acknowledgements, reconnects, expiry recovery and DLQ actions separately: successful rollout, health and smoke checks alone do not prove those behaviors.
