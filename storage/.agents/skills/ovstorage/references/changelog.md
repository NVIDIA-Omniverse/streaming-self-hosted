# NVIDIA Omniverse Storage APIs: released artifact versions

Documentation: [Omniverse Storage APIs Developer Guide](https://docs.omniverse.nvidia.com/ovstorage/ovstorage-guide/latest/index.html), version **1.3.0**. NGC collection: [NVIDIA Omniverse Storage APIs](https://catalog.ngc.nvidia.com/orgs/nvidia/teams/omniverse/collections/storage_apis). Skill package: **1.2.0**. See [deployment release profiles](../GUIDE.md#release-selection).

Adds Live Edit 0.1.1, public Thumbnail Service 0.1.0 and Nucleus Migration Tool 0.1.0. Navigator 1.0.4 adds Discovery v2 with v1 fallback and fixes tree, duplicate, retry and overwrite behavior. Notifications adds request/pool controls, durable queue bounds/expiry, shared IDs, negative acknowledgements, shutdown and observability. Integration tests 1.0.23 adds pre-provisioned policy and optional-service guidance. Operator runbooks and known issues are revised.

## Published NGC artifact versions

The released **NVIDIA Omniverse Storage APIs** NGC inventory supplied by the release owner, recorded on **2026-10-07**, is listed below. Container, chart and API resource versions are independent. This inventory includes the legacy Discovery chart; its presence does not replace Auto Discovery 1.1.1 in the current deployment profile.

### Containers

| Container | Version |
|---|---|
| `auto-discovery-service` | `1.1.1` |
| `envoy-auth-ext` | `2.4.0` |
| `event-aggregation-service` | `1.6.0` |
| `event-consumer-service` | `1.11.0` |
| `integration-tests` | `1.0.23` |
| `live-edit-service` | `0.1.1` |
| `microsoft-graph-userinfo-service` | `0.0.8` |
| `migration-tool` | `0.1.0` |
| `permission-service` | `0.0.53` |
| `permission-ui` | `0.0.22` |
| `rabbitmq` | `4.1.3-debian-12-r1` |
| `simple-nginx` | `1.1.0` |
| `smoke-test-base` | `1.0.9` |
| `storage-navigator` | `1.0.4` |
| `storage-service` | `1.2.3` |
| `thumbnail-service` | `0.1.0` |

### Helm charts

| Helm chart | Version |
|---|---|
| `auto-discovery-service` | `1.1.1` |
| `discovery-service` | `2.3.11` |
| `envoy-auth-extension` | `2.4.0` |
| `event-aggregation-service` | `1.6.0` |
| `event-consumer-service` | `1.11.0` |
| `live-edit-service` | `0.1.1` |
| `microsoft-graph-userinfo-service` | `0.0.8` |
| `permission-service` | `0.0.53` |
| `permission-ui` | `0.0.22` |
| `rabbitmq` | `99.3.0` |
| `storage-api-integration-tests` | `1.0.23` |
| `storage-navigator` | `1.0.4` |
| `storage-service` | `1.2.3` |
| `thumbnail-service` | `0.1.0` |

### API resources

| API resource | Version |
|---|---|
| `notifications-aggregation-api` | `1.0.0-beta.3` |
| `notifications-consumer-api` | `1.0.0-beta.3` |
| `permission-api` | `1.0.0-beta.1` |
| `storage-api` | `1.0.0-beta.4` |
| `userinfo-api` | `1.0.0-alpha.1` |

Permission API uses **1.0.0-beta.1** for both its NGC resource and
[HTML documentation](https://docs.omniverse.nvidia.com/ovstorage/permission-api/1.0.0-beta.1/index.html).

The historical notes below preserve prior component changes; their version numbers are not the current release pins.

## Storage Service 1.2.0 upgrade boundary

When the **target Storage Service is 1.2.0**, upgrading from 1.0.2 with S3
metadata requires migrating metadata, not just changing the image tag. S3, Azure
Blob and Azure Table metadata backends were removed; DynamoDB and CosmosDB were
temporarily disabled **because batch operations were not implemented for those
backends**. Include that reason when explaining why they are not alternatives
for this target. PostgreSQL is the supported
metadata destination for that target. PostgreSQL migrations run in an init
container before replicas serve traffic, and the token provisioner uses a native
sidecar requiring Kubernetes 1.29 or later. Back up and plan data conversion before
rollout; an image rollback does not reverse a metadata migration.

Source: the released Storage Service **1.2.0** component changelog and chart,
and the [Omniverse Storage APIs Developer Guide 1.2.0 release notes](https://docs.omniverse.nvidia.com/ovstorage/ovstorage-guide/latest/changelog.html).
The [Storage Service 1.2.3 metadata manual](https://docs.omniverse.nvidia.com/ovstorage/storage-service/1.2.3/helm/storage-metadata.html)
also marks CosmosDB and DynamoDB metadata backends non-functional and warns that
configuring either causes startup termination. Use PostgreSQL for that version;
listed configuration fields do not establish backend support. Keep the caller's
explicit installed/target versions when selecting the component documentation.

## v1.0.0 GA Release (April 2026)

Updated chart versions from EA2/beta to 1.0.0 GA:

| Service | EA2 Chart | v1.0.0 Chart |
|---------|-----------|--------------|
| `storage-service` | 0.7.19 | **1.0.2** |
| `discovery-service` | 2.3.2 | **2.3.8** |
| `event-aggregation-service` | 1.4.13 | **1.5.6** |
| `event-consumer-service` | 1.7.16 | **1.9.6** |
| `envoy-auth-extension` | 2.3.2 | **2.3.3** |
| `storage-navigator` | 0.0.46 | **1.0.1** |
| `storage-api-integration-tests` | 0.7.4 | **1.0.3** |
| `rabbitmq` | 99.3.0 | 99.3.0 (unchanged) |

New known issues documented in this release:
- `FILESERVICE_STATIC_DIR` env var ignored in Kubernetes/Docker deployments — workaround: pass `filesystem --static-dir /data/storage` as container startup args
- IRSA Web Identity Tokens not consumed on EKS — workaround: inject AWS credentials explicitly via K8s secret

New integration test configuration options:
- `skipConnectivityChecks` — bypass preflight health checks
- `serviceIdentity.clientCredentials.*` — explicit OAuth2 client credentials block for authenticated deployments

`storage-service` 1.2.2 notes (relative to the v1.0.0 GA 1.0.2 chart):

The chart/image moved 1.0.2 -> **1.2.2**, spanning the 1.2.0, 1.2.1 and 1.2.2 releases. Operator-visible changes:

**New capabilities**
- **PostgreSQL metadata backend** (`config.metadata`), with advanced query limits and a faster continuation-token format. Migrations run from an init container before replicas serve; the token provisioner runs as a native sidecar, so this path needs **Kubernetes 1.29+**.
- **Shared Redis/Valkey L2 cache tier** (`config.redis.address`) for the Metadata API and, separately, for the manifest cache (`config.manifest.*`).
- **Manifest layer** (`config.manifest.enabled`) with its own optional L2 tier and cache capacity limit.
- **Workload identity** — AKS Workload Identity and EKS IRSA credentials, plus injected AWS/Azure client credentials and an access-token-file service identity provider.
- **Synthetic directory events** (`config.syntheticDirEvents`) derived from file events, with its own retry policy.
- **Standardized `observability` block** — `observability.metrics.enabled` / `tracing.enabled` with `endpoint.grpc`, `metrics.exportIntervalMs` (default 15000), and `observability.logging.structured.enabled` for JSON logs. This supersedes the older `service.metrics.enabled` switch, which it takes precedence over.
- **Probe configuration** (`probes.liveness` / `probes.readiness`, each `periodSeconds` + `failureThreshold`) and a dedicated gRPC probe service.
- Batch metadata operations, `UpdateMetadataBatch` (v1alpha), and multiple storage event subscribers of the same kind.

**Behaviour changes to watch when upgrading**
- `enable_permissions` / `enablePermissions` was **renamed** to `permissions_enabled` / `permissionsEnabled`. Values files carrying the old name silently lose the setting.
- `allowUnconfiguredEndpoints` (S3 and Azure Blob) — when `false`, the router rejects requests to unconfigured endpoints instead of forwarding them.
- `Copy` and `Move` **across different backends** now return `UNIMPLEMENTED` (REST 501) rather than `INVALID_ARGUMENT`.
- Discovery v2alpha now advertises the REST version mount base (`/v1alpha`) instead of embedding the resource name; clients combine it with the endpoint name and the group's OpenAPI paths.
- Deprecated and unused chart properties were removed — the chart ships a migration guide. Default HTTPProxy route timeouts increased, with a separate timeout policy for streamed routes.

---

## Omniverse Storage APIs Developer Guide 1.3.0 Update — Live Edit Service

The Live Edit changes described in Omniverse Storage APIs Developer Guide 1.3.0 are summarized here.

`live-edit-service` 0.1.1 (released service; preparation snapshot used 0.1.0):

- **Live Edit Service** — real-time collaborative editing of scene layers over the gRPC API `nvidia.omniverse.live.v1alpha.LiveService` (port 50001; Prometheus metrics on 9090). No REST API.
- Requires a Valkey 7.2+ (or compatible Redis 7.x) backing store with `maxmemory-policy noeviction`, and an authenticated Storage Service that holds the sessions' base assets.
- Durability must be chosen explicitly: the chart's default checkpoint settings refuse to start. Use backing-store persistence (`checkpoint.enabled: false`) or `StorageApi` checkpoints for recovery after complete Valkey loss.
- Access checks forward the caller's token to Storage; in this release read and write RPCs use the same read/stat check (see Known Issues).
- Registers with Auto Discovery Service 1.1.1 through the enabled Service annotation and `grpc-port: "50001"`. Validate the schema-version-2 registry and client-reachable gRPC endpoint.
- Storage APIs Integration Tests 1.0.23 include gRPC Live Edit tests (pytest marker `live_edit`).

---

## 1.0.0-beta Initial Release

  - Initial release of the Omniverse Storage APIs and Service Adapters.

  - Added the following APIs: - Discovery - Storage - Permissions - Notifications

  - Added the following Examples - Storage Navigator - Permissions UI - Deployment
