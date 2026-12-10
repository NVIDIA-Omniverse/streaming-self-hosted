# Live Edit Operations — Reference

> Omniverse Storage APIs Developer Guide **1.3.0**, Live Edit Service **0.1.1**.
> Read [deployment and values](../deployment/live-edit-service.md),
> [client framing and reconnects](../apis/live-edit-api.md), and
> [Discovery configuration](../deployment/discovery-service.md) as needed.

---

For a focused answer, state the relevant boundary explicitly: editing is gRPC-only
(no REST/SSE editing), HTTP 9090 is `/metrics`, and read/stat permission on a base
asset does not provide a read-only live collaborator. Before inviting collaborators,
validate the intended participant boundary through the supported client path when
that validation is authorized; do not invent a separate write-policy control.
For token rotation, derive the minimum renewal lead as **180 seconds plus the
configured poll interval** (195 seconds only with the 15-second default), plus
operational margin. For a pool-saturation investigation, verify metric definitions
and labels against the deployed version or an authorized captured exposition;
documentation names alone do not establish which refusal signals exist.

## 1. Validation

### Read-only checks

Port-forward in a separate terminal (plaintext is only the local end of the tunnel):

```bash
kubectl -n storage-apis port-forward --address 127.0.0.1 service/live-edit-service 50001:50001 9090:9090
```

```bash
# Liveness only — does not prove readiness
grpcurl -plaintext -d '{"service":""}' localhost:50001 grpc.health.v1.Health/Check

# Readiness (Valkey, startup, service token) — expect SERVING
grpcurl -plaintext -d '{"service":"nvidia.omniverse.live.v1alpha.LiveService"}' \
  localhost:50001 grpc.health.v1.Health/Check

# Discovery capabilities — unauthenticated, static; NOT a readiness check
grpcurl -plaintext -d '{}' localhost:50001 \
  nvidia.omniverse.discovery.capabilities.v2alpha.CapabilitiesService/ListServices

# Metrics
curl --fail http://localhost:9090/metrics

# Authenticated round trip — token file is private to the local user.
(
  set +x
  : "${LIVE_EDIT_AUTH_TOKEN_FILE:?Protected caller-token file}"
  [[ -f "${LIVE_EDIT_AUTH_TOKEN_FILE}" && -r "${LIVE_EDIT_AUTH_TOKEN_FILE}" ]] || exit 1
  LIVE_EDIT_AUTH_TOKEN="$(< "${LIVE_EDIT_AUTH_TOKEN_FILE}")"
  [[ -n "${LIVE_EDIT_AUTH_TOKEN}" ]] || exit 1
  export LIVE_EDIT_AUTH_TOKEN
  grpcurl -plaintext -expand-headers \
    -rpc-header 'authorization: Bearer ${LIVE_EDIT_AUTH_TOKEN}' \
    -d '{"client_timestamp_microseconds_since_epoch":"0"}' \
    127.0.0.1:50001 nvidia.omniverse.live.v1alpha.LiveService/Ping
)
```

The single-quoted header uses [grpcurl environment expansion](../apis/live-edit-api.md#calling-the-api-with-grpcurl)
inside the process; do not replace it with shell-expanded bearer arguments.

Health, reflection, capabilities and metrics answer early in startup, before the full API is
serving. `Ping` proves connectivity and bearer handling only — not permissions on a base asset,
checkpoint health or edit delivery. Through TLS ingress, drop `-plaintext` and use the ingress
host and port. Also validate Discovery from the clients' network, not only from the cluster.

### Functional checks

| Check | What it proves | How |
|-------|----------------|-----|
| Chart smoke tests | Auth, Storage fixture, session create/delete | `tests.enabled: true`, then `helm test live-edit-service --logs` (see deployment reference) |
| Two-client edit | Actual collaborative editing | Two Live Edit-capable clients join one session on a disposable base asset; one publishes a layer edit, the other receives it |
| Storage APIs integration tests 1.0.23 | Released integration coverage for the available services | Run the Live Edit tasks described in [integration tests](integration-tests.md); inspect collected tests and skips. An absent service or skipped test is not validation of Live Edit. |
| Backup and recovery | Checkpoints can be restored | See section 2 |

---

## 2. Checkpoints and Recovery

Checkpoints protect live session state. They do not save or merge edits into the base asset.

Before relying on recovery:

1. Edit a disposable layer; confirm successful checkpoint writes and objects under the backup prefix.
2. Confirm the service identity can read, list, write and delete there — including large uploads
   that go directly to object storage.
3. Restore into an **isolated** deployment using a copy of the backups and an empty Valkey. Check
   sessions and layer content with fresh and reconnecting clients, not just readiness or `Ping`.
4. Measure recovery time and recovered content against your requirements.

> **After a restore, clients must reload the layer from empty state before editing.**
> Reconnecting clients can keep content newer than the recovered backup (for example, prims
> created after it). Resuming from the last applied cursor is not enough. Keep
> `layer.catchup_snapshot_enabled: true`, and test your client's reload procedure.

- Do not delete individual backup objects or apply bucket lifecycle rules to the backup prefix.
- One backup prefix per deployment; all replicas use the same checkpoint configuration.
- `LocalDisk` is not a shared backup store; never use `InMemory` for recovery.

---

## 3. Access Changes

| Setting | Default | Effect |
|---------|---------|--------|
| `authorization.cache_ttl_secs` | 600 | Allowed access decisions are cached this long |
| `authorization.cache_negative_ttl_secs` | 30 | Denied decisions are cached this long |

Long-lived streams check access when they open; revoking a permission does not immediately
disconnect existing sessions or subscriptions.

---

## 4. Scaling and Capacity

| Helm setting | Default | Effect |
|--------------|---------|--------|
| `replicaCount` / `autoscaling` | 3; HPA 3–10 on CPU + memory (80% of requests) | Replicas share Valkey state; no session affinity |
| `podDisruptionBudget.minAvailable` | 2 | Keep consistent with a fixed replica count |
| `valkey.subscriber_pool_size` | 256 | **Concurrent layer subscriptions per replica** — counts open layer streams, not users. Each slot is a Valkey connection, so raising it raises Valkey connection count |
| `valkey.pool_size` | 64 | General Valkey connections; does **not** raise the subscription limit |
| `layer.max_size` | 104857600 | Maximum layer upload (bytes) |
| `valkey.layer_stream_maxlen` | 4096 | Retained updates per layer; lowering it saves memory but shrinks the incremental-backup window |
| `shutdown.timeout_secs` / `shutdown.overall_budget_secs` | 5 / 30 | Drain allowance, then cleanup budget on pod shutdown |
| `terminationGracePeriodSeconds` | 40 | Keep longer than the two shutdown budgets combined |

- Existing streams stay on the pod that accepted them; adding replicas does not move them.
- Check subscription capacity independently of CPU/memory autoscaling. The release guide
  describes additional subscriptions waiting for capacity; inspect delayed streams, latency
  and load distribution before increasing the pool or replica count.
- After transient stream failures, resubscribe with bounded backoff from the last fully
  applied `object_id` / `sequence_num`. A retry is not guaranteed to reach another pod.
- Source discrepancy: the inherited !30 guidance described immediate `UNAVAILABLE` on
  saturation, whereas the Omniverse Storage APIs Developer Guide 1.3.0 describes waiting. Do not promise a particular
  refusal status or metric for 0.1.1 without confirming it against the deployed artifact.
- Size Valkey separately: more Live Edit replicas add connections and load to the same store,
  and a single very busy layer is limited by one Valkey shard's CPU regardless of replica count.

---

## 5. Metrics

Prometheus metrics are always served at `:9090/metrics`. Set `serviceMonitor.enabled: true` only
when the Prometheus Operator CRDs are installed.

| Metric | Watch for |
|--------|-----------|
| `live_edit_valkey_pool_in_use{pool="subscriber_pool"}` | Subscriptions in use per replica vs `subscriber_pool_size` |
| `live_subscribe_regime_total`, `live_subscribe_catch_up_duration_seconds` | Bootstrap vs reconnect load; catch-up latency |
| `live_edit_valkey_errors_total`, `live_edit_valkey_reconnects_total` | Valkey connectivity/auth trouble — should trend to zero |
| `live_edit_checkpoint_writes_total{result="error"}` | Failed backups |
| `live_edit_checkpoint_oldest_pending_age_seconds` | Backups falling behind |
| `live_edit_checkpoint_layers_never_written` | Layers with no backup yet |
| `live_edit_checkpoint_adapter_redirect_total{verb="put", outcome="target_failed"}` | Large backups failing to reach object storage (egress/DNS/TLS) |
| `live_edit_checkpoint_tail_total{outcome="refused_trimmed"}` | Edits aged out of Valkey before incremental backup |
| `live_edit_service_token_available` | Checkpoint service token missing/expired |

**OTLP export** (each signal needs its own `endpoint.grpc`):

```yaml
observability:
  metrics:
    enabled: true
    endpoint:
      grpc: "http://otel-collector.observability.svc.cluster.local:4317"
  tracing:
    enabled: true
    endpoint:
      grpc: "http://otel-collector.observability.svc.cluster.local:4317"
```

These keys differ from the Notifications services' `telemetry` block.

---

## 6. Configuration Changes

- Keep the deployment's complete values files in your normal release workflow (for example a
  Git repo applied by a GitOps controller). Avoid one-off `helm upgrade --set`: the next
  release-workflow sync reverts it or it drifts from the recorded values.
- Changing ConfigMap-backed chart settings triggers a rolling restart; clients must reconnect.
- Rotating a Secret used as an environment variable (e.g. `live-edit-env`) does **not** restart
  pods — arrange the restart through the same release workflow. Renewable token files are
  re-read without a restart.
- Validate before applying, keeping every values file in its original order:

```bash
helm lint ./live-edit-service -f ./live-edit-service/live-edit-values.yaml
helm template live-edit-service ./live-edit-service \
  --namespace storage-apis -f ./live-edit-service/live-edit-values.yaml
```

- Roll back through the chart release (`helm rollback` or the release workflow); reverting only
  a pod template does not restore its ConfigMap. Re-run the smoke tests afterwards.

---

## 7. Troubleshooting

| Symptom | Likely cause | Resolution |
|---------|--------------|------------|
| Pod exits at startup with default values | `checkpoint.enabled: true` + `adapter: Disabled` | Configure StorageApi/LocalDisk, or set `checkpoint.enabled: false` with AOF-backed Valkey |
| Startup refused with checkpoints off | Valkey reports `appendonly no` | Enable AOF, or enable checkpoints. Do not switch to an eviction policy |
| Liveness `SERVING`, readiness `NOT_SERVING` | Valkey connectivity/auth/TLS, startup still running, or service token missing | Check logs; Storage/User Info reachability is not part of readiness |
| Redis token valid but pod unready (checkpoints off) | `serviceIdentity.accessTokenFile` also requires the service token | Keep a valid token at `checkpoint.credentials.accessTokenFile.path` too |
| Slow first start | Startup work within the 280 s probe budget | Increase Helm `--timeout`; do not weaken probes |
| `INTERNAL` with opaque tokens | JWT claim decoding cannot read opaque tokens | Enable `userInfo` or use JWTs; never bypass validation |
| `helm upgrade --install` fails with smoke tests enabled | Smoke tests run as post-install/upgrade hooks | Check the test pod logs; fix the test principal's access to `tests.storageApiResourceBase` |
| Live Edit absent from Discovery or unreachable to clients | Service annotation, capability port or endpoint visibility | Check the enabled annotation, `grpc-port: "50001"`, operator logs and the schema-version-2 registry at `/api/v2/services`; verify the advertised gRPC endpoint from the client network |
| Path RPCs return `INTERNAL`, Storage logs 405 | Storage endpoint does not support `HEAD` by-address | Point at a Storage REST endpoint that supports `HEAD`, or use `protocol: grpc` with the Storage **gRPC** endpoint (this also switches User Info calls to gRPC) |
| Small backups work, large ones never publish | Pods cannot reach the presigned object-storage host | Allow DNS/TLS/HTTPS egress to the bucket host; check the `redirect_total{outcome="target_failed"}` metric |
| AWS IAM AUTH fails | `clusterHost` set to endpoint FQDN, non-cluster URL, or missing ACL grant | `clusterHost` = cluster name; `rediss-cluster://` URL; check IAM/ACL |
| Layer subscriptions wait or time out | Subscriber capacity, load distribution, Valkey latency or ingress timeout | Inspect active subscriptions and dependency health; tune measured capacity and timeouts, retaining bounded client reconnects |
| Writer never sees its own edit on its subscription | Same nonempty `client_id` (self-echo suppression) | Expected; test with two client IDs |
| Streams drop during rollout or scale-down | Pods draining | Clients resubscribe from the last fully applied version; also handle an `OK` stream end |
| Writes fail as Valkey fills | `noeviction` at `maxmemory` | Add memory or reduce retained data; keep `noeviction`; never `FLUSHALL` |

```bash
kubectl logs deployment/live-edit-service -n storage-apis -c live-edit-service --tail=100
kubectl describe pods -n storage-apis -l app.kubernetes.io/instance=live-edit-service
```
