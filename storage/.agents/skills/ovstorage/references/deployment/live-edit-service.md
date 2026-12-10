# Live Edit Service Deployment

If the caller keeps the older `published` profile, report that Live Edit is outside
that inventory. A separately approved current-profile plan still needs the exact
`live-edit-service:0.1.1` chart and image, chart acquisition and image-pull access,
and separately supplied **Valkey 7.2+** (or compatible Redis 7.x) with `noeviction` plus a durability
choice. Use the version requirements below. Provisioning Valkey alone does not
install Live Edit, and a conditional plan is not permission to upgrade the stack.

Live Edit belongs to the released [1.3.0 profile](../../GUIDE.md#release-selection)
and is absent from the fixed previous `published` profile. Use the component artifacts selected by profile `1.3.0` and verify exact versions before deployment.

> Omniverse Storage APIs Developer Guide **1.3.0** release baseline; Live Edit chart and image **0.1.1**.
> Read [API usage](../apis/live-edit-api.md) for RPCs, framing and reconnects,
> [operations](../operations/live-edit.md) for validation and recovery, and
> [script templates](script-templates.md) when deploying on the user's behalf.
> Inspect the extracted 0.1.1 chart's `values.yaml` for the full configuration surface.

---

## Overview

Live Edit adds collaborative scene-layer sessions to a Storage APIs stack. It is optional and
independent of Notifications (it uses Valkey, not RabbitMQ).

| Component | Purpose | Deployed by |
|-----------|---------|-------------|
| **Live Edit Service** | gRPC API for sessions, presence and layer edits | `live-edit-service` Helm chart |
| **Valkey** (or compatible Redis 7.x) | Authoritative live session and layer state | You — self-hosted or managed (not part of the chart) |
| **Storage Service** | Base assets; access checks for every Live Edit request | Already in your stack |
| Checkpoint store (optional) | Backups of live state for recovery after Valkey loss | Storage API location you choose |

When adding Live Edit to an existing stack, reuse the namespace, platform and Storage endpoint
the developer already has. The Live Edit-specific inputs to collect are: Valkey (self-hosted or
managed, and how it authenticates), the durability mode, ingress hostname/TLS, and how Discovery
is managed. Reuse the store's existing topology/endpoints, TLS trust and protected
credential references for the chosen authentication mode; obtain missing Secret
names/data keys or equivalent references before generating their bindings. Example
Secret names are placeholders, not defaults for the user's deployment. Never ask
for credential values in chat.

A Live Edit deployment plan always covers:
1. A Valkey store with `maxmemory-policy noeviction` (customer-provided).
2. The `live-edit-service` **0.1.1** chart with an explicit durability choice.
3. Registration with Auto Discovery Service 1.1.1 using the Service annotation and gRPC port 50001.
4. gRPC validation — `grpcurl` health check for `LiveService` and an authenticated `Ping` — then a
   two-client editing test. Not `curl`.

### Release Versions

| Service | Helm Chart | Chart Version | Container Image | Image Tag |
|---------|-----------|---------------|-----------------|-----------|
| Live Edit Service | `live-edit-service` | 0.1.1 | `live-edit-service` | 0.1.1 |

### Service Ports

| Port | Protocol | Purpose |
|------|----------|---------|
| 50001 | gRPC (HTTP/2) | Live Edit API, gRPC health, reflection, Discovery capabilities |
| 9090 | HTTP | Prometheus `/metrics` |

The service speaks plaintext gRPC inside the cluster. Terminate client TLS at an HTTP/2-capable
ingress (the chart can create a Contour HTTPProxy).

---

## Prerequisites

- Kubernetes with Helm and `kubectl`, gRPC probe support, and an NGC API key.
- Clients with Live Edit protocol support — installing the service does not make an arbitrary
  USD application collaborative.
- A **Valkey 7.2+** (or compatible Redis 7.x) store meeting the requirements below. One
  keyspace per Live Edit deployment.
- An **authenticated Storage Service** with existing base assets. The default REST access check
  calls `HEAD /v1alpha/fileobject/by-address/{address}`, so the Storage endpoint must support
  `HEAD` and validate callers' bearer tokens.
- Client tokens accepted by that Storage Service. With User Info disabled, tokens must be JWTs
  carrying a nonempty `name`, `preferred_username`, `sub` or `oid` claim.
- For external checkpoints: a dedicated backup prefix in Storage, a service identity with
  read/list/write/delete access there, and a renewable token provider for that identity.

The Storage endpoint, a base asset address and the checkpoint prefix are different settings:
e.g. endpoint `https://storage.example.com`, asset `https://assets.example.com/project/scene.usd`,
backup prefix `https://assets.example.com/live-edit-backups/`.

---

## Authorization boundary

Live Edit 0.1.1 uses Storage read/stat access checks for both reads and modifying
operations. A caller who can read/stat the base asset can modify its live sessions
and layers; Storage read-only permissions do not create a read-only Live Edit
participant role. Keep authentication and authorization enabled and validate the
intended collaborator boundary through the actual client path.

## Valkey Backing Store

Valkey holds **authoritative** live state — it is not an evictable cache.

| Requirement | Setting |
|-------------|---------|
| Eviction | `maxmemory-policy noeviction` — eviction (e.g. `allkeys-lru`) corrupts layer data |
| Memory | Explicit `maxmemory` below the pod/host memory limit; size for peak live data + retained updates |
| Durability | AOF (`appendonly yes`, `appendfsync everysec`) and/or Live Edit checkpoints |
| ACL | Data, Lua scripting, transactions, streams and pub/sub — a read-only user is insufficient |
| Network | Pods must reach every node/port a clustered store advertises, not only the bootstrap endpoint |
| Production | TLS + authentication; replication/failover for availability |

The Live Edit chart does not deploy Valkey, and NVIDIA does not ship a Valkey chart. Provision
the store before installing Live Edit.

**Managed stores** — confirm the provider's eviction, persistence, failover, ACL and network
configuration. Choose `rediss://` or `rediss-cluster://` for the actual endpoint topology.
Managed platforms may hide `CONFIG GET appendonly`; Live Edit can then start with a warning,
so startup does not verify the provider's durability guarantees.

**Self-hosted Valkey** — use persistent volumes and at least this server configuration:

```text
maxmemory <below the container memory limit>
maxmemory-policy noeviction
appendonly yes
appendfsync everysec
```

Plan replication, failover and backups for your availability needs; Live Edit replicas do not
make Valkey redundant. The release guide documents a single primary endpoint (`rediss://`)
and a cluster endpoint (`rediss-cluster://`). Confirm any other topology and TLS client
requirements against the selected backing store and the shipped service before deploying.

### Connection URL

| Topology | Scheme |
|----------|--------|
| Single primary endpoint, TLS | `rediss://` |
| Cluster-aware endpoint, TLS (MemoryDB, Azure Managed Redis, Valkey cluster mode) | `rediss-cluster://` |
| Development only, no TLS | `redis://` / `redis-cluster://` |

For password/ACL authentication, reuse a Secret named `live-edit-env` under key
`valkey-url`, or have the local secret provider write the complete URL to a private
regular file with no trailing newline. Set `LIVE_EDIT_VALKEY_URL_FILE` to that path.
Never place its contents in Helm values, command arguments or logs. URL-encode
reserved characters in embedded credentials.

```bash
kubectl create secret generic live-edit-env \
  --from-file=valkey-url="${LIVE_EDIT_VALKEY_URL_FILE:?Path to the protected Valkey URL file}" \
  --namespace storage-apis
```

A credential-free URL (used with the passwordless modes below) can be set inline, or taken from
another Secret:

```yaml
valkey:
  url:
    value: "rediss-cluster://valkey.example.com:6379"
    # or:
    # valueFrom:
    #   secretKeyRef: { name: live-edit-valkey, key: url }
```

Set at most one of `valkey.url.value` / `valkey.url.valueFrom`. With neither, the chart reads
`valkey-url` from the Secret named by `envSecretName` (default `live-edit-env`).

---

## Pull the Live Edit Helm Chart

Acquire **`nvidia/omniverse/live-edit-service:0.1.1`** through the
[configured local NGC client](../quickstart.md#accessing-the-ngc-catalog), or reuse
the exact verified local archive. Do not pass the registry key as a Helm argument.
Verify the archive name, chart metadata and trusted digest before extraction.

```bash
tar -xvf live-edit-service-0.1.1.tgz
cd live-edit-service
```

---

## Configure live-edit-values.yaml

### Choose durability first

The chart defaults to `checkpoint.enabled: true` with `checkpoint.adapter: Disabled`. **That
combination is rejected at startup** — pick one of:

| Mode | Values | Protects against |
|------|--------|------------------|
| Backing-store durability only | `checkpoint.enabled: false` | Pod/Valkey restarts (AOF). Losing the whole Valkey dataset loses live sessions. |
| External checkpoints (recommended for production) | `checkpoint.enabled: true`, `adapter: StorageApi` | Also recovers live state after complete Valkey loss |
| Local disk (single pod, development) | `checkpoint.enabled: true`, `adapter: LocalDisk`, `localDiskPath` on a persistent mount; `replicaCount: 1` with `autoscaling.enabled: false` | Not a shared store — not for multi-replica deployments |

With checkpoints disabled, startup is refused if Valkey reports `appendonly no`.
If a managed platform prevents the check, startup can continue with a warning; confirm
managed-store durability independently.

### Base values (checkpoints disabled)

```yaml
image:
  repository: nvcr.io/nvidia/omniverse/live-edit-service
  tag: "0.1.1"
  pullSecrets:
    - name: ngcpull-secret

envSecretName: live-edit-env       # Secret holding valkey-url

authorization:
  enabled: true
  protocol: rest
  storageServiceEndpoint: "http://storage-service.storage-apis.svc.cluster.local:8012"

userInfo:
  enabled: false

checkpoint:
  enabled: false
```

Use an HTTPS Storage endpoint outside a trusted cluster network. The chart's defaults of three
replicas, an HPA (3–10) and a PodDisruptionBudget (`minAvailable: 2`) stay enabled.

> **With checkpoints disabled**, keep `maxmemory-policy noeviction` and establish backing-store
> persistence (AOF plus persistent volumes for self-hosted Valkey; verified provider durability
> for managed stores). Losing the complete dataset loses all live sessions and layers because
> there is no external checkpoint to restore.

### Add external checkpoints (StorageApi)

Merge into `live-edit-values.yaml` (do not duplicate top-level keys):

```yaml
checkpoint:
  enabled: true
  adapter: StorageApi
  storageApiEndpoint: "https://storage.example.com"
  basePath: "https://assets.example.com/live-edit-backups/"
  interval: 60                       # seconds; key is `interval`, not `intervalSecs`
  credentials:
    accessTokenFile:
      path: /etc/secrets/access-token/access_token
      pollIntervalSecs: 15

serviceIdentity:
  accessTokenFile:
    enabled: true
    provisionerSidecar:
      container:
        image: "YOUR_TOKEN_PROVISIONER_IMAGE:VERSION"
        # add the env/args your token provider needs
```

- `basePath` is a storage address registered with Storage (for S3/Azure adapters, the HTTPS
  bucket/container path) — not the API endpoint. Backups are written under `<basePath>/.live-edit/`.
- The backup prefix must be dedicated to this deployment. Grant the service identity
  **read, list, write and delete** there.
- The token provider writes JSON `{"access_token": "...", "expires_on": "<RFC 3339 expiry>"}`
  atomically to the configured path, refreshing before expiry.
- **Three separate credentials:** this checkpoint service token (outbound, Storage audience),
  callers' own bearer tokens (inbound, forwarded for access checks) and the Valkey credentials.
  Never reuse one for another.
- `serviceIdentity.clientCredentials` does not acquire tokens in 0.1.1 — use the token-file provider.
- The interval is a schedule, not a recovery-point guarantee: busy layers, failed uploads or
  token problems delay completed backups.

**Network egress for checkpoints:** larger backups are uploaded directly to a presigned
object-storage URL returned by Storage, not through `storageApiEndpoint`. Allow DNS, TLS trust and
outbound HTTPS from the pods to the actual bucket/blob host as well as the Storage API. Small
backups succeeding while large ones never publish is the typical symptom of a missing route.
Never forward the Storage service token to the presigned host. Do not log or share
presigned URLs: possession can grant temporary object access.

---

## Authentication

| Surface | Configuration | Notes |
|---------|---------------|-------|
| Caller access checks | `authorization.enabled: true`, `protocol: rest` (or `grpc`), `storageServiceEndpoint` | Forwards the caller's token to Storage (`HEAD` by-address, or gRPC `FileObjectService.Stat`). Does not call the Permissions (PARC) API. |
| Caller identity | `userInfo.enabled: false` (default) decodes JWT display claims | Does **not** validate JWT signature, issuer, audience or expiry — Storage is the validation boundary. Opaque tokens need `userInfo.enabled: true` and `userInfo.endpoint`. |
| Checkpoint service identity | `serviceIdentity.accessTokenFile` + `checkpoint.credentials.accessTokenFile.path` | Only needed for StorageApi checkpoints (see readiness note below) |
| Valkey connection | URL credentials (default), `valkey.credentials.accessTokenFile`, or `valkey.credentials.awsIam` | Enable at most one credential mode |

- Authentication cannot be disabled. Disabling both authorization and User Info is rejected.
- A `405` from Storage on permission checks (clients see `INTERNAL`) means the endpoint does not
  support `HEAD` — fix the endpoint/backend; do not disable authorization. `protocol: grpc`
  needs the Storage **gRPC** endpoint and also switches User Info calls to gRPC.
- **Known limitation (0.1.1):** read and write RPCs use the same read/stat check. Anyone who can
  read the base asset can modify its live sessions. See `references/operations/known-issues.md`.

### Azure: passwordless Valkey (access-token file)

```yaml
valkey:
  url:
    value: "rediss-cluster://my-cache.region.redis.azure.net:10000"
  credentials:
    accessTokenFile:
      enabled: true
      username: "BACKING_STORE_PRINCIPAL_ID"
      path: /etc/secrets/access-token/valkey_access_token
```

Requires `serviceIdentity.accessTokenFile.enabled: true` and a provider writing the Redis-scoped
token to that path. Storage and Redis tokens are **separate files with separate audiences** in
the shared `/etc/secrets/access-token` volume. Refresh each token at least 195 seconds before
expiry (180 s + the 15 s default poll interval), with margin.

> **Readiness coupling:** enabling `serviceIdentity.accessTokenFile` also turns on the
> service-token readiness check, **even when checkpoints are disabled**. The provider must keep a
> valid token at `checkpoint.credentials.accessTokenFile.path`
> (default `/etc/secrets/access-token/access_token`) as well as the Redis token, or pods stay unready.

### AWS: IAM authentication (MemoryDB / ElastiCache)

```yaml
valkey:
  url:
    value: "rediss-cluster://clustercfg.my-cluster.xxxxxx.memorydb.us-east-1.amazonaws.com:6379"
  credentials:
    awsIam:
      enabled: true
      service: memorydb              # or elasticache
      username: "LIVE_EDIT_ACL_USER"
      region: "us-east-1"
      clusterHost: "my-cluster"      # cluster/cache NAME used for signing, not the endpoint FQDN
```

Tokens are signed in-process from the pod's IAM identity — no token sidecar is needed. Create the
IAM-enabled ACL user and grant the pod identity access (e.g. `memorydb:connect`) before
installing. On EKS with IRSA, set the role on the chart's ServiceAccount:

```yaml
serviceAccount:
  annotations:
    eks.amazonaws.com/role-arn: "arn:aws:iam::ACCOUNT_ID:role/live-edit-valkey"
```

---

## Ingress (Optional)

```yaml
httpProxy:
  enabled: true
  fqdn:
    host: live-edit          # hostname = <host>.<domain>; chart default host is grpc.live-edit
    domain: example.com
  tls:
    enabled: true            # chart default; set false explicitly for HTTP-only ingress
    secretName: live-edit-tls
```

- Requires Contour. Routes to port 50001 over h2c. The shared `ingress-values.yaml` from the
  production stack uses the same keys and can be layered instead (`-f ingress-values.yaml`);
  its Auth-mode variant also puts Live Edit's routes behind the Envoy auth extension.
- `JoinSession` and `SubscribeReadLayer` get dedicated 240-minute response/idle timeouts. Other
  RPCs, including layer uploads, use `httpProxy.timeoutPolicy` (30-second defaults) — raise it for
  large uploads.
- No session affinity is required.
- The built-in `networkPolicy` is off by default and does not cover every dependency (e.g.
  Storage REST 8012). Allow DNS, all Valkey nodes, Storage, User Info, token providers,
  object-storage upload hosts and telemetry before enabling it.

---

## Install the Live Edit Service

```bash
# validate
helm lint . -f live-edit-values.yaml
helm template . -f live-edit-values.yaml

# install
helm upgrade --install live-edit-service . -f live-edit-values.yaml --namespace storage-apis

# wait for pods
kubectl rollout status deployment/live-edit-service -n storage-apis --timeout=300s
kubectl logs deployment/live-edit-service -n storage-apis -c live-edit-service --tail=100
```

The startup probe allows 280 seconds; keep the chart's gRPC startup/readiness/liveness probes.

### Authenticated Smoke Tests (Optional)

The chart's smoke tests create and delete a disposable Storage fixture and a live session. They
do **not** exercise layer-content editing. When `tests.enabled: true` they also run as
post-install/post-upgrade hooks, so a failing test (e.g. a principal that cannot write the test
location) fails `helm upgrade --install`. They always use the Storage **REST** endpoint from
`authorization.storageServiceEndpoint`.

Reuse an existing test Secret, or let the local secret provider write the required
`client_id:client_secret` value to a private regular file without a trailing newline.
`TEST_CLIENT_CREDENTIALS_FILE` names that file; it does not contain the credential.
The [kubectl file-input option](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_create/kubectl_create_secret_generic/)
keeps the value out of process arguments.

```bash
kubectl create secret generic live-edit-smoke-auth \
  --from-file=credentials="${TEST_CLIENT_CREDENTIALS_FILE:?Protected client credentials file}" \
  --namespace storage-apis
```

```yaml
smokeTest:
  image:
    pullSecrets:
      - name: ngcpull-secret
tests:
  enabled: true
  storageApiResourceBase: "https://assets.example.com/live-edit-tests/"
  auth:
    microsoftUrl:
      value: "https://login.microsoftonline.com/TENANT_ID/v2.0/.well-known/openid-configuration"
    credentials:
      valueFrom:
        secretKeyRef:
          name: live-edit-smoke-auth
          key: credentials
    scope:
      value: "STORAGE_API_AUDIENCE/.default"
```

```bash
helm test live-edit-service --namespace storage-apis --logs
```

---

## Register with Discovery

Profile `1.3.0` selects the Kubernetes operator in **Auto Discovery Service 1.1.1**.
Read [Discovery deployment](../deployment/discovery-service.md) for operator installation,
endpoint visibility and external endpoint overrides.

Opt the Live Edit Kubernetes Service into discovery and specify its non-default gRPC port:

```yaml
service:
  annotations:
    discovery.omniverse.nvidia.com/enabled: "true"
    discovery.omniverse.nvidia.com/grpc-port: "50001"
```

The operator calls the unauthenticated
`nvidia.omniverse.discovery.capabilities.v2alpha.CapabilitiesService/ListServices`
which advertises `LiveService` with type `live-service`. Live Edit has no REST endpoint.
Use the operator's visibility and external-gRPC-endpoint annotations when the advertised
route must differ from its discovered ingress. Follow the Discovery reference for their
values; external clients need a reachable gRPC endpoint with HTTP/2 and TLS as configured.

Validate the registry at `/api/v2/services` using schema version 2, then test Live Edit
from the clients' network. A successful capabilities response or registry entry does not
prove readiness, authorization or edit delivery; perform the checks in
[Live Edit operations](../operations/live-edit.md).

---

## Secrets Reference

| Secret Name | Keys | Used By |
|-------------|------|---------|
| `ngcpull-secret` | Docker registry credentials | Live Edit (image pull) |
| `live-edit-env` | `valkey-url` | Live Edit (Valkey connection URL; not needed when `valkey.url` is set in values) |
| `live-edit-smoke-auth` | `credentials` (`CLIENT_ID:CLIENT_SECRET`) | Chart smoke tests (optional) |
| `live-edit-tls` | TLS cert + key | Contour HTTPProxy (optional) |
