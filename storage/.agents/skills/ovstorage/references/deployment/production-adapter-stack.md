# Production Adapter Stack

Choose [the release profile](../../GUIDE.md#release-selection) before using this
reference. The concrete configuration and commands below target released
**Omniverse Storage APIs Developer Guide 1.3.0**. For the published snapshot, use its exact artifact
versions and [published deployment journey](https://docs.omniverse.nvidia.com/ovstorage/ovstorage-guide/latest/dev-journey/full-deployment/example-deployment.html),
checking the selected chart's values/schema rather than replacing version numbers
in 1.3 configuration. The [script templates](script-templates.md) select the matching
artifact set; [Discovery](discovery-service.md) has different implementations in the
two profiles. Verify the selected released artifacts and customer access separately.

## Overview

The Production Adapter Stack uses the NVIDIA pre-built Storage Service adapter (S3 and Azure Blob Storage) with a composable set of services. The stack is **cluster-agnostic** -- any Kubernetes distribution (EKS, AKS, GKE, on-prem, etc.) works.

**Minimum starting point:** Storage Service + Discovery Service. From there, add services incrementally as your needs require:

| Layer | Services | Required? |
|-------|----------|-----------|
| Core | Storage Service, Discovery Service | Yes |
| Notifications | RabbitMQ, Event Aggregation, Event Consumer | Optional |
| Ingress | Contour (load balancer) | Optional |
| Authentication | Envoy Auth Extension (OIDC) | Optional |
| Authorization | Permission Service | Optional |
| UI | Storage Navigator | Optional |
| Admin UI | Permission Web UI | Optional |

Each optional service is independently deployable. You do not need to deploy all services -- add them as your requirements grow.

### Release Versions

The chart and image versions below are pinned by the released **Omniverse Storage APIs Developer Guide 1.3.0** inventory. The skill package is independently versioned 1.2.0.

| Service | Helm Chart | Chart Version | Container Image | Image Tag |
|---------|-----------|---------------|-----------------|-----------|
| Storage Service | `storage-service` | 1.2.4 | `storage-service` | 1.2.4 |
| Auto Discovery Service | `auto-discovery-service` | 1.1.1 | `auto-discovery-service` | 1.1.1 |
| Event Aggregation | `event-aggregation-service` | 1.6.0 | `event-aggregation-service` | 1.6.0 |
| Event Consumer | `event-consumer-service` | 1.11.0 | `event-consumer-service` | 1.11.0 |
| RabbitMQ | `rabbitmq` | 99.3.0 | `rabbitmq` | 4.1.3-debian-12-r1 |
| Envoy Auth Extension | `envoy-auth-extension` | 2.4.0 | `envoy-auth-ext` | 2.4.0 |
| Permission Service | `permission-service` | 0.0.53 | `permission-service` | 0.0.53 |
| Storage Navigator | `storage-navigator` | 1.0.4 | `storage-navigator` | 1.0.4 |
| Permission Web UI | `permission-ui` | 0.0.22 | `permission-ui` | 0.0.22 |
| Integration Tests | `storage-api-integration-tests` | 1.0.23 | `integration-tests` | 1.0.23 |
| Live Edit | `live-edit-service` | 0.1.1 | `live-edit-service` | 0.1.1 |
| Thumbnail | `thumbnail-service` | 0.1.0 | `thumbnail-service` / `thumbnail-task-worker` | 0.1.0 |
| Smoke Test Base | n/a | n/a | `smoke-test-base` | 1.0.9 |
| Nucleus Migration | n/a | n/a | `migration-tool` (release inventory; see [coordinate conflict](../operations/migration.md)) | 0.1.0 |

---

## Prerequisites

### Minimum Application Versions

- **Kubernetes** -- v1.31.0+
- **kubectl** -- v1.32.0+
- **Helm** -- v3.0.0+

### NGC Account

Use the [local NGC authentication and entitlement setup](../quickstart.md#accessing-the-ngc-catalog).
Acquire charts with the user's existing authenticated NGC client, or use the
HTTPS download examples below with `NGC_NETRC_FILE`: an absolute path to a protected
netrc file provisioned by the local credential manager. It must contain an entry
for **only** `helm.ngc.nvidia.com`, login `$oauthtoken`, and the applicable NGC key;
do not use a `default` entry. Restrict access to the current user (POSIX mode 0600
or equivalent Windows ACL). The [curl netrc option](https://curl.se/docs/manpage.html#--netrc-file)
reads the credential inside curl, rather than expanding it into process arguments.
The commands require HTTPS, disable the default curl config and do not follow
redirects. An unexpected redirect or 403 requires coordinate/access diagnosis,
not adding `--location-trusted` or disabling TLS verification. Verify the downloaded
archive's chart name/version before extraction. Never log the credential file.

Prefer existing namespace-scoped Secrets. Where a Secret must be created, the
`*_FILE` variables below are **paths**, not credential values: supply protected
files through the local credential manager, without a trailing newline for scalar
values. Kubernetes [file-based Secret creation](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_create/kubectl_create_secret_generic/)
keeps their contents out of argv. Do not print/dry-run secret manifests, enable
shell tracing around credentials, or put secret files inside the repository.

### Cluster and exposure decisions

Reuse the selected Kubernetes distribution **and** context; a context name does
not identify the distribution. For MicroK8s, use its wrappers or explicitly point
both standalone Helm and kubectl at the MicroK8s kubeconfig before presenting
commands. The examples below use `storage-apis` as an example namespace, not an
instruction to create or modify that namespace without the user's selection.

For a team or production deployment, establish private/public exposure, DNS,
TLS termination and caller authentication before enabling ingress. An Azure
backend does not imply AKS, public networking, an account key or disabled OIDC.
Retain the existing controller/load balancer when supported; verify the selected
chart's Contour configuration if adding Contour is actually required. Plain HTTP
checks below are for loopback or protected in-cluster paths, not a public endpoint.

### Recommended Hardware

Compute nodes are sufficient (no GPUs required).

- **CPU**: 32 vCPU
- **Memory**: 128 GiB
- Instance examples:
  - AWS: m5.8xlarge (32 vCPU, 128 GiB)
  - Azure: Standard_D32as_v4 (32 vCPU, 128 GiB)

### Namespace and Pull Secret

```bash
# create the namespace
kubectl create namespace storage-apis

# Only when ngcpull-secret does not already exist. Supply a protected Docker
# config containing the nvcr.io auth entry (not a credential-helper-only config).
kubectl create secret generic ngcpull-secret \
  --type=kubernetes.io/dockerconfigjson \
  --from-file=.dockerconfigjson="${NGC_REGISTRY_CONFIG_FILE:?Protected Docker config path required}" \
  -n storage-apis

# validate
kubectl get secret ngcpull-secret -n storage-apis
```

---

## Storage Service

The Storage Service is the core component that provides S3 and Azure Blob Storage access via gRPC (port 8011) and REST (port 8012).

> **Storage Service 1.2.3** (chart/image `1.2.3`). Config changes a deploying user should know about:
> - **Standardized `observability` block** — enable OTLP metrics/tracing and structured (JSON) logging via `observability.*` instead of ad-hoc `extraEnvs`. See `references/operations/monitoring.md`.
> - **Optional shared Redis/Valkey L2 cache tier** — `config.redis.enabled` adds a shared L2 tier (with cross-pod invalidation) for the small-object/stat/list and manifest caches. See `references/operations/scalability.md`.
> - **Per-endpoint permission bypass** — `permissionsEnabled: false` on an S3/Azure endpoint skips the permission layer for public endpoints (default `true`). The global `config.permissions.enabled` gate defaults to `false`; enable it before expecting endpoint permission checks. See the [global permission settings](https://docs.omniverse.nvidia.com/ovstorage/storage-service/1.2.3/helm/storage-permissions.html) and [endpoint defaults](https://docs.omniverse.nvidia.com/ovstorage/storage-service/1.2.3/helm/storage-backend.html).
> - **`allowUnconfiguredEndpoints`** — S3 (`config.storage.s3.allowUnconfiguredEndpoints`) and Azure Blob (`config.storage.azureBlob.allowUnconfiguredEndpoints`) can accept requests to buckets/accounts not declared under `endpoints` (default `false`).
> - **PostgreSQL metadata backend** (`config.metadata.<id>.postgres`) — the S3, Azure Blob, and Azure Table metadata backends were removed. The [Storage Service 1.2.3 metadata manual](https://docs.omniverse.nvidia.com/ovstorage/storage-service/1.2.3/helm/storage-metadata.html) still marks Cosmos DB and DynamoDB metadata backends non-functional: declaring either causes startup termination. Use PostgreSQL for this documented release; their listed configuration fields do not establish support. This restriction concerns metadata, not the S3/Azure content backends. Postgres migrations run from an init container before replicas serve; the token provisioner runs as a native sidecar (**requires Kubernetes 1.29+**).
> - **Synthetic directory events** — `config.syntheticDirEvents.enabled` (default `true`) publishes `dir_created`/`dir_deleted` events derived from file events.
> - **Manifest layer** — `config.manifest.enabled` for manifest-overlay reads.
> - **Ingress throttling / load shedding** — `config.ingressThrottle`, `config.ingressLoadShed`, and `config.egressThrottle`.
> - The permission gRPC client now defaults to `http://permission-service:3010` when `config.permissions.enabled: true` and no client endpoint is set, and balances requests across permission-service pods (point it at a headless Service).
> - REST `Copy` moved to `/v1alpha/.../copy` (the `/v1testcopy/...` path was removed).

Changing the metadata backend is not a metadata migration. Before proposing a
cutover to PostgreSQL, require the source version/backend, a recoverable backup,
a documented conversion path and an explicit plan to validate the converted
metadata and affected operations. If conversion or validation is unspecified,
record that prerequisite as unresolved and preserve the existing store.

### Deployment handoff

For the NVIDIA pre-built adapter, include **gRPC 8011 / REST 8012** in the plan.
The Python filesystem reference implementation uses **gRPC 50051 / REST 8011**
and is a learning/custom-adapter path. Production exposes `/v1beta/` plus
additional extension endpoints under `/v1alpha/`; select the prefix from the
operation contract and capabilities rather than migrating every v1beta caller. Configure the selected backend and metadata store,
then register the Service with the selected Discovery implementation; running
Storage alone does not establish client discovery. State which user inputs remain
unresolved before producing installation commands.

### Choose Your Storage Backend

The Storage Service supports **S3** and **Azure Blob Storage** backends (public or private). S3-compatible storage (e.g., Dell ECS, MinIO, Ceph RGW) is also supported via [custom endpoints](#s3-compatible-non-aws-endpoints). Set up at least one backend before deploying.

### AWS S3 Bucket Permissions

Attach the following minimal IAM policy to the bucket or the IAM user/role accessing it:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "BucketLevelPermissions",
      "Effect": "Allow",
      "Action": [
        "s3:ListBucket",
        "s3:ListBucketVersions"
      ],
      "Resource": "arn:aws:s3:::BUCKET_NAME_HERE"
    },
    {
      "Sid": "ObjectLevelPermissions",
      "Effect": "Allow",
      "Action": [
        "s3:GetObject",
        "s3:GetObjectVersion",
        "s3:PutObject",
        "s3:DeleteObject",
        "s3:DeleteObjectVersion",
        "s3:AbortMultipartUpload",
        "s3:ListMultipartUploadParts"
      ],
      "Resource": "arn:aws:s3:::BUCKET_NAME_HERE/*"
    }
  ]
}
```

Replace `BUCKET_NAME_HERE` with your actual S3 bucket name in both Resource ARNs. The versioning-related permissions (`s3:ListBucketVersions`, `s3:GetObjectVersion`, `s3:DeleteObjectVersion`) are optional if you do not use versioned buckets.

### Azure Blob Storage Permissions

Read Storage Service **1.2.3** [Azure permissions](https://docs.omniverse.nvidia.com/ovstorage/storage-service/1.2.3/helm/storage-backend.html#permissions)
before assigning a built-in or custom role. Its definition includes container
access and user-delegation-key permissions as well as blob operations. A copied
blob-only policy is insufficient for every Storage operation. Select the intended
account/container scope and verify the chosen identity's access there.

### Pull the Storage Service Helm Chart

```bash
# pull the chart from NGC
curl -q --fail --silent --show-error --proto '=https' \
  --netrc-file "${NGC_NETRC_FILE:?Protected NGC netrc path required}" \
  --output storage-service-1.2.4.tgz \
  https://helm.ngc.nvidia.com/nvidia/omniverse/charts/storage-service-1.2.4.tgz

# unpack the chart
tar -xvf storage-service-1.2.4.tgz
cd storage-service
```

### Configure storage-values.yaml

#### Base Values

```yaml
image:
  pullSecrets:
    - name: ngcpull-secret
```

#### Private S3 Bucket Configuration

Create the Secret only if absent. Replace `{mybucketname}` with the selected bucket name; the access-key files must be provisioned locally as described above:

```bash
kubectl create secret generic {mybucketname}-bucket-secret \
  --from-file=BUCKET_ACCESS_KEY_ID="${BUCKET_ACCESS_KEY_ID_FILE:?Protected access-key ID file required}" \
  --from-file=BUCKET_SECRET_ACCESS_KEY="${BUCKET_SECRET_ACCESS_KEY_FILE:?Protected secret-key file required}" \
  --namespace storage-apis

# validate
kubectl get secret {mybucketname}-bucket-secret -n storage-apis
```

Prepare `config.storage.s3.endpoints` from the selected chart's
[S3 endpoint definition](https://docs.omniverse.nvidia.com/ovstorage/storage-service/1.2.3/helm/storage-backend.html#endpoint-settings).
Keep the intended resource address as a complete HTTPS URL. For the selected
access-key provider, the nested fields are `credentials.accessKey.accessKeyId`
and `credentials.accessKey.secretAccessKey`, supplied through the protected
`BUCKET_ACCESS_KEY_ID` and `BUCKET_SECRET_ACCESS_KEY` environment references below.

**Render before completing the endpoint values:** the acquired 1.2.3 chart has an
endpoint-key normalization discrepancy described below. A full-URL values example
can render a duplicated scheme; this reference therefore does not provide an
unchecked runnable endpoint fragment. Inspect the effective `[storage.s3.endpoints]`
keys, bucket and addressing configuration in the generated ConfigMap. If the
selected chart cannot produce the intended address, stop installation and report
the chart/version, intended address and observed normalization discrepancy without
secrets. Do not silently rewrite a resource URL or assume a bare key is portable.

Add `extraEnvs` to inject the secret values as environment variables:

```yaml
extraEnvs:
  - name: BUCKET_ACCESS_KEY_ID
    valueFrom:
      secretKeyRef:
        name: "{mybucketname}-bucket-secret"
        key: BUCKET_ACCESS_KEY_ID
  - name: BUCKET_SECRET_ACCESS_KEY
    valueFrom:
      secretKeyRef:
        name: "{mybucketname}-bucket-secret"
        key: BUCKET_SECRET_ACCESS_KEY
```

**Verified provider definition summary (1.2.3).** The [Storage Service 1.2.3 S3 authentication definitions](https://docs.omniverse.nvidia.com/ovstorage/storage-service/1.2.3/helm/storage-backend.html)
define `credentials.accessKey.accessKeyId` and `credentials.accessKey.secretAccessKey`
as required strings for that provider, with optional `sessionToken`. Values support
environment interpolation. The example above binds those variables through existing
Kubernetes Secret references in `extraEnvs`; its placeholder values are not literal
credentials. Choose this provider only when the user selects access keys. IRSA,
workload identity and assumed-role providers have their own definitions. Keep
backend credentials separate from NGC image-pull and caller authentication.
For an AWS S3 getting-started answer, show the documented endpoint and Secret-reference
structure as a conditional access-key example if that mode has not been selected;
request the actual bucket, region, provider and Secret reference before deployment.
Do not treat an unavailable cluster as a reason to omit a documented values example.

#### S3-Compatible (Non-AWS) Endpoints

S3-compatible backends (MinIO, Dell ECS, Ceph RGW, Wasabi, and others) are configured
with the same `config.storage.s3.endpoints` keys as AWS S3. **Do not configure them
from this page.** The endpoint key format, the `endpointUrl` / `addressingStyle` /
`bucket` / `region` overrides, which are required, and a worked non-AWS example
are specified by the Storage Service chart's own reference:

- **S3 backend → Endpoint settings** —
  [Storage Service backend configuration](https://docs.omniverse.nvidia.com/ovstorage/storage-service/1.2.3/helm/storage-backend.html).
- **Authentication (the `credentials` object and its providers)** — the same page,
  under *S3 backend → Authentication*.
- **Upgrading an older values file** —
  [Storage Service migration guidance](https://docs.omniverse.nvidia.com/ovstorage/storage-service/1.2.3/helm/migration.html).

Read that reference before answering or generating any S3 endpoint configuration;
it is the authoritative source and changes with the chart. Two important details:

- An endpoint key is an **address, not a hostname**: `<scheme>://<host>(/<path>)?`.
  A bare `object.example.com` does not select both HTTP and HTTPS.
- Encoding the bucket in the key's **path** (`https://s3.example.com/mybucket`)
  selects path-style addressing when `addressingStyle` is omitted. `region` and
  `addressingStyle` are optional overrides; follow the reference and the provider's
  requirements rather than treating an ECS example as a universal configuration.

These links are pinned to Storage Service **1.2.3** for current profile **`1.3.0`**. For the published profile's **1.2.0**, or another explicitly selected
chart version, use the same documentation paths at that version. If the matching
reference cannot be retrieved, report that limitation and obtain it before
generating unverified values.

Follow the selected chart's nested `credentials` provider configuration; omission
does not select an implicit SDK credential chain. Preserve existing workload identity: EKS IRSA uses
`credentials.webIdentityToken`, while `credentials.anonymous: true` means
anonymous, read-only access. `assumeRole` is an optional overlay on a
non-anonymous base provider, not a standalone credential source. Use the referenced
authentication and migration sections for exact fields and flat-to-nested mapping.

**Source contradiction:** the release-pinned chart helper appears to reverse Helm's `contains` arguments while normalizing endpoint keys. This can prepend `https://` twice to an already complete URL. Inspect the endpoint section in `helm template` output before installation; the published chart must be checked independently. Do not assume either a bare hostname or a full URL has passed rendering for the selected artifact. A successful Helm exit is not endpoint validation: reject a rendered key containing a duplicated scheme before deployment. Keep the user-facing resource URL separate from any chart-specific input workaround, and verify the effective endpoint, bucket and addressing style together.

Before declaring an S3 clone compatible, test list/stat, conditional writes, versions, copy/move, multipart transfer and client-side presigned downloads. Treat ETags as opaque. A successful endpoint connection alone is insufficient.

For an app acceptance demo, also follow the [deployment-to-client workflow](client-workflow.md#choose-the-backend-and-event-path): object-store compatibility does not establish compatibility with the selected backend event subscriber. Verify the real upload-to-notification path separately; a manually published event proves only the downstream notification path.

#### Azure Private Blob Storage Configuration

If an account key was placed in Helm values, assess where those values were
exposed or retained (repository history, rendered manifests, release history,
logs and shared outputs). Do not request or repeat the key. Removing its current
copy does not revoke prior exposure; use the authorized credential-management
procedure to rotate/revoke it when exposed, and update affected consumers.

First choose backend identity separately from NGC download credentials and caller
OIDC identity. For production, prefer the documented federated workload identity
when the cluster's OIDC issuer, Entra federated trust and projected token are
available. Do not assume that selecting Azure or AKS configures that trust.

Read the selected Storage Service **1.2.3** definitions in this order:

1. [Azure endpoint settings](https://docs.omniverse.nvidia.com/ovstorage/storage-service/1.2.3/helm/storage-backend.html#endpoint-settings):
   the path is `config.storage.azureBlob.endpoints`; the key is the account's full
   HTTPS address. There is no additional `azure` nesting level.
2. [Federated workload identity](https://docs.omniverse.nvidia.com/ovstorage/storage-service/1.2.3/helm/storage-backend.html#federated-credentials-workload-identity-authentication):
   use `credentials.federated` with `tenantId`, `clientId` and
   `federatedTokenFile`; `authorityHost` is optional. Use the documented
   ServiceAccount annotations and Pod label. The identity addon supplies the
   projected token and environment values; do not create substitute secrets for them.
3. [Permissions](https://docs.omniverse.nvidia.com/ovstorage/storage-service/1.2.3/helm/storage-backend.html#permissions)
   and the selected metadata backend: verify both before calling the values deployable.

If the user explicitly selects an account key, the documented
[storage-key provider](https://docs.omniverse.nvidia.com/ovstorage/storage-service/1.2.3/helm/storage-backend.html#storage-key-authentication)
is `credentials.storageKey.storageKey`, not `credentials.storageAccount`.
For this account-level credential configuration, reuse the supplied account HTTPS
endpoint and existing Secret name, data key and workload namespace; request only
missing references. Collect a container or target path only for an operation that
needs that scope. A separate account-name input is needed only if the documented
`storageAccount` override is required.

The following only wires an **existing** namespace-local Secret; replace its name
and data key with the supplied references. Configure the selected endpoint's
`credentials.storageKey.storageKey` with the runtime `${AZ_BLOB_STORAGE_KEY}`
reference after verifying the endpoint rendering. The same 1.2.3 normalizer affects
Azure `[storage.azure_blob.endpoints]` keys: inspect the actual ConfigMap and reject
a duplicated scheme before installation. Account keys grant broad account access
and are not the recommended production identity.

```yaml
extraEnvs:
  - name: AZ_BLOB_STORAGE_KEY
    valueFrom:
      secretKeyRef:
        name: existing-azure-storage-secret
        key: AZ_BLOB_STORAGE_KEY
```

Do not ask for key values in chat or pass a real key as a shell command argument.
When workload identity is unavailable, use the documented
[service-principal provider](https://docs.omniverse.nvidia.com/ovstorage/storage-service/1.2.3/helm/storage-backend.html#service-principal-authentication)
only if selected by the user; inject its secret through the same protected mechanism.

#### Notification Integration Values (Optional)

Configure the selected backend event source using the released
[Storage 1.2.3 event-subscription reference](https://docs.omniverse.nvidia.com/ovstorage/storage-service/1.2.3/helm/storage-backend-events.html).
Each entry under `config.storageEvents` is a **subscriber ID**, containing either
`sqs` or `azureServiceBus`. Preserve existing subscribers and `extraEnvs`; add only
the backend and credential provider selected for this deployment.

For an SQS subscriber using EKS IRSA, merge this example into the existing values.
Configure the ServiceAccount role annotation and projected token separately; retain
the environment-variable references for expansion inside the pod.

```yaml
config:
  # ... existing storage config ...
  storageEvents:
    s3-object-events:
      sqs:
        queueUrl: "<sqs-queue-url>"
        region: "<aws-region>"
        credentials:
          webIdentityToken:
            webIdentityTokenFile: "${AWS_WEB_IDENTITY_TOKEN_FILE}"
            roleArn: "${AWS_ROLE_ARN}"

  notificationClient:
    enabled: true
    endpointUrl: "http://event-aggregation-service.<namespace>.svc.cluster.local:50051"
```

For static SQS credentials, replace `webIdentityToken` with the documented
`accessKey` provider and inject only the selected keys from a Kubernetes Secret.
For Azure, use `config.storageEvents.<subscriber-id>.azureServiceBus` with the
documented namespace, queue and selected credential provider. Do not enable both
backends merely because both are supported.

Without explicit `notificationClient.credentials`, the client uses Storage's
configured `serviceIdentity`; ensure that principal can publish the selected event
types. Backend SQS/Service Bus credentials do not authenticate notification publishing.
The released client configuration has no `notificationClient.secure` field; use its
documented endpoint and authentication settings.

**Source contradiction:** the release-pinned event-backend documentation describes
omitted SQS credentials as an SDK/IRSA fallback, but its Helm template invokes the
credentials helper unconditionally and that helper requires a provider. Use explicit
credentials for Helm deployments and validate the rendered chart.

### Install the Storage Service

```bash
# validate the chart
helm template . -f storage-values.yaml

# dry-run
helm upgrade --install storage-service . -f storage-values.yaml --namespace storage-apis --dry-run --debug

# install
helm upgrade --install storage-service . -f storage-values.yaml --namespace storage-apis

# wait for pods
kubectl get pods -n storage-apis
```

### Validate the Storage Service

```bash
# test REST endpoint
curl http://storage-service.storage-apis.svc.cluster.local:8012/v1alpha/capabilities/services

# test access to a public S3 bucket
curl -v "http://storage-service.storage-apis.svc.cluster.local:8012/v1alpha/filefolder/list/https%3A%2F%2Fomniverse-content-production.s3.us-west-2.amazonaws.com%2F"
```

Using port-forwarding for local testing:

```bash
kubectl port-forward -n storage-apis service/storage-service 8012:8012

curl http://localhost:8012/v1alpha/capabilities/services
```

---

## Auto Discovery Service

Use [Auto Discovery 1.1.1](discovery-service.md) for operator installation, Service annotations, OIDC configuration and v1/v2 client migration. The old static Discovery values are incompatible with this release's chart.

## Notifications Services (Optional)

Read [Notifications operations](../operations/notifications.md) before upgrading queues or deploying production traffic. It covers 1.6.0/1.11.0 authentication, bounds, queue expiry, capacity, graceful shutdown, DLQ and verification. Preserve existing broker/vhost overrides.

Enable when you need event-driven workflows (e.g., Kit-based apps reacting to file create/delete/modify events). If you do not need notifications, skip this section.

The notification stack consists of three components:
1. **RabbitMQ** -- event broker
2. **Event Aggregation Service** -- publishes events to RabbitMQ
3. **Event Consumer Service** -- clients consume events from RabbitMQ

### RabbitMQ

#### Pull the RabbitMQ Helm Chart

```bash
curl -q --fail --silent --show-error --proto '=https' \
  --netrc-file "${NGC_NETRC_FILE:?Protected NGC netrc path required}" \
  --output rabbitmq-99.3.0.tgz \
  https://helm.ngc.nvidia.com/nvidia/omniverse/charts/rabbitmq-99.3.0.tgz

tar -xvf rabbitmq-99.3.0.tgz
cd rabbitmq
```

#### Create RabbitMQ Secrets

For production, establish authenticated broker transport **before** starting event
services: verify the broker TLS listener, the certificate's hostname/CA, and each
selected event-service client's trust configuration. Use the [RabbitMQ 4.1 TLS
reference](https://www.rabbitmq.com/docs/4.1/ssl) and the acquired **99.3.0** chart's
values/schema. The minimal values below do not configure TLS. Do not claim that a
Secret or an `amqps` URI alone enables certificate verification; if exact client
TLS support cannot be verified, stop the dependent production deployment and
report that prerequisite. Alternatively, an independently verified encrypted and
authenticated transport must cover the entire client-to-broker path.

Provision `RABBITMQ_URI_FILE` locally with the verified broker URI, correctly
URL-encoded credentials and the `notifications` vhost. Plain `amqp` is appropriate
only for an explicitly isolated development fixture with no production data or
credentials; never silently fall back to it when TLS fails. Keep both files
private and reuse existing Secrets rather than overwriting them.

```bash
# RabbitMQ password secret
kubectl create secret generic rabbitmq-service-env \
  --from-file=rabbitmq-password="${RABBITMQ_PASSWORD_FILE:?Protected broker password file required}" \
  --namespace storage-apis

# Verified broker connection URI for event services; contents stay out of argv.
kubectl create secret generic event-services-env \
  --from-file=rabbitmq_uri="${RABBITMQ_URI_FILE:?Protected verified broker URI file required}" \
  --namespace storage-apis
```

#### Configure rabbitmq-values.yaml

```yaml
image:
  pullSecrets:
    - name: ngcpull-secret
  registry: nvcr.io
  repositoryPrefix: nvidia/omniverse
  repository: rabbitmq
  tag: 4.1.3-debian-12-r1

auth:
  username: rabbitmq-user
  existingPasswordSecret: "rabbitmq-service-env"
  existingSecretPasswordKey: "rabbitmq-password"

persistence:
  enabled: true  # select a persistent StorageClass appropriate for the broker

# Load vhost definitions on startup
loadDefinition:
  enabled: true
  existingSecret: rabbitmq-load-definition
extraSecrets:
  rabbitmq-load-definition:
    load_definition.json: |
      {
        "vhosts": [
          {"name": "/"},
          {"name": "notifications"}
        ]
      }
initScripts:
  setup-permissions.sh: |
    #!/bin/bash
    rabbitmqctl set_permissions -p notifications rabbitmq-user ".*" ".*" ".*"
```

#### Deploy RabbitMQ

```bash
helm upgrade --install rabbitmq -n storage-apis -f rabbitmq-values.yaml .

# validate
kubectl get pods -n storage-apis
kubectl get service -n storage-apis
```

### Event Aggregation Service

#### Pull the Chart

```bash
curl -q --fail --silent --show-error --proto '=https' \
  --netrc-file "${NGC_NETRC_FILE:?Protected NGC netrc path required}" \
  --output event-aggregation-service-1.6.0.tgz \
  https://helm.ngc.nvidia.com/nvidia/omniverse/charts/event-aggregation-service-1.6.0.tgz

tar -xvf event-aggregation-service-1.6.0.tgz
cd event-aggregation-service
```

#### Configure event-aggregation-values.yaml

```yaml
image:
  pullSecrets:
    - name: ngcpull-secret

# Override the default secret name to use our shared secret
envSecretName: event-services-env

# Optional (1.5.6+): JWT/userinfo claim used as the principal identity.
# Default "sub". Set to "oid" for Azure AD, where "sub" is pairwise per
# client-app and "oid" is the stable, tenant-wide object ID. This is a
# identity choice must match the Event Consumer Service's
# openId.principalIdClaim — the two services derive the same principal ID.
openId:
  principalIdClaim: "sub"
```

> **Cross-service consistency:** `openId.principalIdClaim` must be identical on
> the Event Aggregation and Event Consumer services. Consumer queue behavior is described in notification operations.
> Keep identity claims consistent across services. Consumer 1.11.0 queue IDs are deployment-wide; migrate old identity-prefixed queues using notification operations before changing the deployment.

#### Deploy

```bash
helm upgrade --install event-aggregation-service -n storage-apis -f event-aggregation-values.yaml .

# validate
kubectl get pods -n storage-apis
kubectl get service -n storage-apis
```

### Event Consumer Service

#### Pull the Chart

```bash
curl -q --fail --silent --show-error --proto '=https' \
  --netrc-file "${NGC_NETRC_FILE:?Protected NGC netrc path required}" \
  --output event-consumer-service-1.11.0.tgz \
  https://helm.ngc.nvidia.com/nvidia/omniverse/charts/event-consumer-service-1.11.0.tgz

tar -xvf event-consumer-service-1.11.0.tgz
cd event-consumer-service
```

#### Create the Policy-Hook Credential

Consumer charts 1.11.0 and later apply the durable-queue bounds policy
(`event-queue-limits`) from a post-install/post-upgrade hook Job and refuse to
render without its management API settings. Give the hook its own broker
principal; never reuse the service AMQP credential. The `policymaker` tag plus
access to the `notifications` vhost is sufficient, so grant no configure, write
or read rights.

Provision `RABBITMQ_POLICY_PASSWORD_FILE` locally like the other broker
password files.

```bash
RABBITMQ_POD=rabbitmq-0
# The password is read from standard input, so it stays out of argv.
kubectl exec -i -n storage-apis "${RABBITMQ_POD}" -- rabbitmqctl add_user event-consumer-policy \
  < "${RABBITMQ_POLICY_PASSWORD_FILE:?Protected policy-hook password file required}"
kubectl exec -n storage-apis "${RABBITMQ_POD}" -- rabbitmqctl set_user_tags event-consumer-policy policymaker
# Vhost access only: empty configure, write and read patterns.
kubectl exec -n storage-apis "${RABBITMQ_POD}" -- \
  rabbitmqctl set_permissions -p notifications event-consumer-policy "" "" ""

# Process substitution: no username file is written into the chart directory.
kubectl create secret generic event-consumer-policy-hook \
  --from-file=username=<(printf %s event-consumer-policy) \
  --from-file=password="${RABBITMQ_POLICY_PASSWORD_FILE}" \
  --namespace storage-apis
```

For a managed or externally hosted broker, create the equivalent principal with
that provider's tooling and use its management endpoint; see
[policy management](../operations/notifications.md#prepare-durable-queues-and-policy-management).

#### Configure event-consumer-values.yaml

```yaml
image:
  pullSecrets:
    - name: ngcpull-secret

# Override the default secret name to use our shared secret
envSecretName: event-services-env

# JWT/userinfo claim resolving the same identity across services.
# Consumer 1.11.0 queue IDs are deployment-wide, without principal prefixes.
# Migrate older identity-prefixed queues using notifications operations;
# changing identity claims still changes authorization, not queue ownership.
openId:
  principalIdClaim: "sub"

# Required by chart 1.11.0+: the hook applies the event-queue-limits policy
# through the in-cluster broker's management API after install and upgrade.
policyHook:
  managementApi:
    # Same broker host as rabbitmq_uri (the hook warns when they differ). Use
    # https and the management TLS port when the broker TLS listener is set up.
    baseUrl: "http://rabbitmq:15672"
    vhost: "notifications"   # must match the vhost in event-services-env
    existingSecret:
      name: event-consumer-policy-hook
```

> **RabbitMQ 4.x required (1.10.0+):** Durable queues are now backed by **quorum queues**, which
> require a **RabbitMQ 4.x** broker. The stack's `rabbitmq` chart already provisions a 4.x image
> (`4.1.3-debian-12-r1`), verify persistence, quorum replication and the Consumer policy hook before durable traffic. The release image also has the documented policy-repair caveat; see notification operations.

> **Dead-letter capture (1.10.0+):** Undeliverable durable-queue events (delivery-limit exhausted,
> expired, or over max length) are dead-lettered to an app-declared dead-letter exchange/queue
> rather than dropped. Defaults are sensible; override via env vars only if needed:
> `OMNI_EVENTS_DEAD_LETTER_EXCHANGE_NAME` (`events.dlx`), `OMNI_EVENTS_DEAD_LETTER_QUEUE_NAME`
> (`events.dlq`), `OMNI_EVENTS_DEAD_LETTER_QUEUE_MESSAGE_TTL_MS` (14 days), and
> `OMNI_EVENTS_DEAD_LETTER_QUEUE_MAX_LENGTH` (1,000,000; drop-head). Operators inspect/replay
> dead-lettered events via the gRPC `ManageDeadLetteredEvents` RPC, which requires the
> `inspect-and-replay-all-dlq` permission in the permissions API.

#### Deploy

```bash
helm upgrade --install event-consumer-service -n storage-apis -f event-consumer-values.yaml .

# validate
kubectl get pods -n storage-apis
kubectl get service -n storage-apis
# The release fails if the policy hook fails; confirm the applied policy as well.
kubectl exec -n storage-apis "${RABBITMQ_POD}" -- rabbitmqctl list_policies -p notifications
```

### SQS IAM Policy for Notifications

If the Storage Service uses a separate IAM user for SQS (not IRSA), create this policy:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "StorageServiceSQSAccess",
      "Effect": "Allow",
      "Action": [
        "sqs:ReceiveMessage",
        "sqs:DeleteMessage",
        "sqs:GetQueueAttributes",
        "sqs:GetQueueUrl"
      ],
      "Resource": "arn:aws:sqs:<aws-region>:<aws-account-id>:<sqs-queue-name>"
    }
  ]
}
```

When using IRSA, attach this policy to the same IAM role used for S3 bucket access -- no separate user or access keys needed.

### SQS Queue Policy

The SQS queue must allow S3 to send notification messages. Apply this queue policy:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "AllowS3ToSendMessage",
      "Effect": "Allow",
      "Principal": {
        "Service": "s3.amazonaws.com"
      },
      "Action": "sqs:SendMessage",
      "Resource": "arn:aws:sqs:<aws-region>:<aws-account-id>:<sqs-queue-name>",
      "Condition": {
        "ArnEquals": {
          "aws:SourceArn": "arn:aws:s3:::BUCKET_NAME_HERE"
        },
        "StringEquals": {
          "aws:SourceAccount": "<source-bucket-owner-account-id>"
        }
      }
    }
  ]
}
```

Use the source bucket owner's AWS account ID, which can differ from the queue
owner. Preserve both the exact bucket ARN and account condition: a bucket ARN
alone does not bind its name to that owner. See AWS's [S3 destination permission
policies](https://docs.aws.amazon.com/AmazonS3/latest/userguide/grant-destinations-permissions-to-s3.html).

### Multi-Region Notifications: SNS -> SQS Fan-Out

For multi-region deployments where multiple S3 buckets in different regions need to publish to a single SQS queue, use an SNS topic as an intermediary:

1. **Create an SNS topic** in the same region as your SQS queue.

2. **SNS topic policy** — allow S3 buckets from any region to publish:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "AllowS3ToPublish",
      "Effect": "Allow",
      "Principal": {
        "Service": "s3.amazonaws.com"
      },
      "Action": "sns:Publish",
      "Resource": "arn:aws:sns:<aws-region>:<aws-account-id>:<sns-topic-name>",
      "Condition": {
        "ArnLike": {
          "aws:SourceArn": "arn:aws:s3:::<source-bucket-name>"
        },
        "StringEquals": {
          "aws:SourceAccount": "<source-account-id>"
        }
      }
    }
  ]
}
```

3. **Subscribe the SQS queue to the SNS topic** with a filter policy to only receive storage events:

```json
{
  "s3:EventName": [
    { "prefix": "s3:ObjectCreated:" },
    { "prefix": "s3:ObjectRemoved:" }
  ]
}
```

4. **SQS queue policy for SNS** — allow the SNS topic to send messages to the queue:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "AllowSNSToSendMessage",
      "Effect": "Allow",
      "Principal": {
        "Service": "sns.amazonaws.com"
      },
      "Action": "sqs:SendMessage",
      "Resource": "arn:aws:sqs:<aws-region>:<aws-account-id>:<sqs-queue-name>",
      "Condition": {
        "ArnEquals": {
          "aws:SourceArn": "arn:aws:sns:<aws-region>:<aws-account-id>:<sns-topic-name>"
        }
      }
    }
  ]
}
```

5. **Configure each S3 bucket** to send event notifications to the SNS topic (instead of directly to SQS).

### Azure Service Bus Configuration

1. Create or select a Service Bus Namespace (Basic tier is sufficient) in the same region as your other services.
2. Create a queue in the namespace. Set message time to live (e.g., several hours).
3. In the Storage Account, go to **Events** and create an event subscription:
   - Event Schema: **Cloud Event Schema v1.0**
   - Event Types: **Blob Created** and **Blob Deleted**
   - Endpoint Type: **Service Bus Queue**, pointing to the queue from step 2.

### Redeploy Storage Service with Notifications

After configuring the notification values in `storage-values.yaml` (see Storage Service section above), redeploy:

```bash
helm upgrade --install storage-service ./storage-service -f ./storage-service/storage-values.yaml --namespace storage-apis
```

---

## Ingress (Optional)

Use **Contour** as the load balancer for external access.

### Install Contour

```bash
helm repo add contour https://projectcontour.github.io/helm-charts/
helm pull contour/contour --version 0.2.0

# deploy (optionally add -f local-contour-values.yaml for CSP-specific config)
helm upgrade --install --create-namespace -n contour-system contour contour-0.2.0.tgz

# verify
kubectl get pods -n contour-system
```

#### AWS NLB Annotations Example

If deploying on AWS with a Network Load Balancer, create a `local-contour-values.yaml`:

```yaml
envoy:
    service:
        annotations:
          service.beta.kubernetes.io/aws-load-balancer-type: nlb
          service.beta.kubernetes.io/aws-load-balancer-nlb-target-type: ip
          service.beta.kubernetes.io/aws-load-balancer-scheme: internet-facing
          service.beta.kubernetes.io/aws-load-balancer-security-groups: {SECURITY_GROUP_ID}
          service.beta.kubernetes.io/aws-load-balancer-attributes: load_balancing.cross_zone.enabled=true
```

### Configure DNS

Create a DNS record pointing to the load balancer's external IP:

```bash
# test DNS resolution (replace {DNS_URL} with your domain)
dig {DNS_URL}
```

### Configure ingress-values.yaml

The following `ingress-values.yaml` applies only to charts supporting this schema. For Auto Discovery 1.1.1, inspect its `httpProxy.endpoints`, FQDN and auth-extension values separately; do not assume a shared overlay has the same shape across every chart. Register each Service with the operator and validate the external catalog.

#### HTTP Mode

```yaml
# ingress-values.yaml
httpProxy:
  enabled: true
  fqdn:
      domain: "{DNS_URL}" # e.g. my-company.storage-apis.example.com
```

#### HTTPS Mode

```yaml
# ingress-values.yaml
httpProxy:
  enabled: true
  fqdn:
      domain: "{DNS_URL}"
  tls:
      enabled: true
      secretName: storage-apis-cert
```

#### Auth Mode (with Envoy Auth Extension)

```yaml
# ingress-values.yaml
httpProxy:
  enabled: true
  fqdn:
      domain: "{DNS_URL}"
  tls:
      enabled: true
      secretName: storage-apis-cert
  authExtension:
      enabled: true
```

### TLS Certificate DNS Names

Get certificates for these DNS names:

```
"{DNS_URL}"
"storage.{DNS_URL}"
"event-aggregation.{DNS_URL}"
"event-consumer.{DNS_URL}"
"*.storage.{DNS_URL}"
"*.event-aggregation.{DNS_URL}"
"*.event-consumer.{DNS_URL}"
```

If deploying Storage Navigator, also add:

```
"navigator.{DNS_URL}"
"*.navigator.{DNS_URL}"
```

### Redeploy All Services with Ingress

```bash
# redeploy discovery service
helm upgrade --install auto-discovery-service ./auto-discovery-service -f ./auto-discovery-service/discovery-values.yaml -f ./auto-discovery-service/ingress-values.yaml --namespace storage-apis

# test HTTP
curl http://{DNS_URL}/api/v1/services

# validate httpproxy resources
kubectl get httpproxy -n storage-apis

# redeploy storage service
helm upgrade --install storage-service ./storage-service -f ./storage-service/storage-values.yaml -f ./ingress-values.yaml --namespace storage-apis

# if using notifications, redeploy those as well
helm upgrade --install event-aggregation-service ./event-aggregation-service -f ./event-aggregation-service/event-aggregation-values.yaml -f ./ingress-values.yaml --namespace storage-apis

helm upgrade --install event-consumer-service ./event-consumer-service -f ./event-consumer-service/event-consumer-values.yaml -f ./ingress-values.yaml --namespace storage-apis

# validate httpproxy
kubectl get httpproxy -n storage-apis
```

After configuring HTTPS, redeploy all services again:

```bash
# test HTTPS
curl https://{DNS_URL}/api/v1/services
```

---

## Authentication (Optional)

Configure OpenID Connect (OIDC) authentication using the Envoy Auth Extension.

### Pull the Envoy Auth Extension Chart

```bash
curl -q --fail --silent --show-error --proto '=https' \
  --netrc-file "${NGC_NETRC_FILE:?Protected NGC netrc path required}" \
  --output envoy-auth-extension-2.4.0.tgz \
  https://helm.ngc.nvidia.com/nvidia/omniverse/charts/envoy-auth-extension-2.4.0.tgz

tar -xvf envoy-auth-extension-2.4.0.tgz
cd envoy-auth-extension
```

### Configure envoy-values.yaml

```yaml
image:
  pullSecrets:
    - name: ngcpull-secret
```

### Configure oidc-config.yaml

Replace `{tenant-id}` and `{client-id}` with values from your identity provider (e.g., Microsoft Entra ID):

```yaml
openId:
  enabled: true
  description: "My OIDC Configuration"
  openIdConfigurationUri: "https://login.microsoftonline.com/{tenant-id}/v2.0/.well-known/openid-configuration"
  clientRegistrations:
    - name: "default"
      clientId: "{client-id}"
      scope: "openid profile email offline_access {client-id}/.default"
```

### Install the Auth Extension

```bash
helm upgrade --install envoy-auth-extension . -f envoy-values.yaml -f oidc-config.yaml --namespace storage-apis

# validate
kubectl get pods -n storage-apis
```

### Redeploy Services with Auth

Update `ingress-values.yaml` to enable the auth extension (see Auth Mode in the Ingress section above), then redeploy all services:

```bash
# redeploy discovery service (includes oidc-config.yaml for auth-config endpoint)
helm upgrade --install auto-discovery-service ./auto-discovery-service -f ./auto-discovery-service/discovery-values.yaml -f ./auto-discovery-service/ingress-values.yaml -f ./oidc-config.yaml --namespace storage-apis

# redeploy storage service
helm upgrade --install storage-service ./storage-service -f ./storage-service/storage-values.yaml -f ./ingress-values.yaml --namespace storage-apis

# if using notifications
helm upgrade --install event-aggregation-service ./event-aggregation-service -f ./event-aggregation-service/event-aggregation-values.yaml -f ./ingress-values.yaml --namespace storage-apis

helm upgrade --install event-consumer-service ./event-consumer-service -f ./event-consumer-service/event-consumer-values.yaml -f ./ingress-values.yaml --namespace storage-apis

# redeploy storage navigator
helm upgrade --install storage-navigator ./storage-navigator -f ./storage-navigator/navigator-values.yaml -f ./ingress-values.yaml --namespace storage-apis

# validate
kubectl get pods -n storage-apis
```

### Validate Authentication

Separate the public Discovery bootstrap from a protected service operation. The
[Omniverse Storage APIs Developer Guide 1.3.0 authentication example](https://docs.omniverse.nvidia.com/ovstorage/ovstorage-guide/latest/dev-journey/full-deployment/authentication.html#test-authentication)
shows the bootstrap response; its later `/api/v1/services` denial example depends
on that deployment's ingress policy. A catalog may be public. Select a read-only
GET route that the rendered ingress/auth-extension rules actually protect, using
the selected service's API contract. Do not use bootstrap, health or a public
catalog response as proof of authentication enforcement.

The variables below are user-selected HTTPS URLs, without credentials or token
query parameters. `curl -q` prevents a default curl configuration from silently
adding credentials to the unauthenticated request; retain TLS verification.

```bash
: "${DISCOVERY_BASE_URL:?Set the Discovery HTTPS base URL}"
curl -q --fail --silent --show-error --connect-timeout 5 --max-time 15 \
  "${DISCOVERY_BASE_URL%/}/api/v1/auth-config"

: "${PROTECTED_SERVICE_URL:?Select a protected read-only service URL}"
curl -q --silent --show-error --connect-timeout 5 --max-time 15 \
  --output /dev/null --write-out '%{http_code}\n' "$PROTECTED_SERVICE_URL"
```

Check the printed HTTP status, not just curl's transport exit code. For the
selected bearer-protected route, missing/invalid credentials should produce
**401**. Repeat the same operation through the existing protected credential
mechanism: an allowed identity must receive the API's documented success response;
a valid identity lacking permission must receive its documented denial (for
example, User Info API 1.0.0-alpha.1 specifies **403**). See the selected service's
authentication/authorization definition, such as
[User Info authentication and authorization](https://docs.omniverse.nvidia.com/ovstorage/userinfo-api/1.0.0-alpha.1/authentication-and-authorization.html).
A 401 alone does not prove valid-token handling or authorization; redirects,
transport errors and server errors are separate failures to investigate.

---

## Storage Navigator (Optional)

Navigator 1.0.4 adds Discovery v2 with v1 fallback and fixes Path Tree rendering/duplicates, upload retries and overwrite handling. Verify those paths against the deployed Discovery catalog using the intended identity.

The Storage Navigator is a JavaScript web app for browsing and managing storage. Deploy it after your services and ingress are in place.

### CORS Configuration

Browser-based clients require CORS on the storage backend.

#### AWS S3 CORS

Create `cors.json`:

```json
[
  {
    "AllowedHeaders": ["*"],
    "AllowedMethods": ["GET", "PUT", "POST", "DELETE", "HEAD"],
    "AllowedOrigins": ["https://your-app-domain.com", "https://*.your-domain.com"],
    "ExposeHeaders": ["ETag", "Content-Length"],
    "MaxAgeSeconds": 3600
  }
]
```

Apply:

```bash
aws s3api put-bucket-cors --bucket BUCKET_NAME_HERE --cors-configuration file://cors.json
```

#### Azure Blob CORS

```bash
az storage cors add \
  --account-name <storage-account> \
  --services b \
  --methods GET PUT POST DELETE HEAD OPTIONS \
  --origins "https://your-app-domain.com" "https://*.your-domain.com" \
  --allowed-headers "*" \
  --exposed-headers "ETag" "Content-Length" \
  --max-age 3600
```

### Pull the Storage Navigator Chart

```bash
curl -q --fail --silent --show-error --proto '=https' \
  --netrc-file "${NGC_NETRC_FILE:?Protected NGC netrc path required}" \
  --output storage-navigator-1.0.4.tgz \
  https://helm.ngc.nvidia.com/nvidia/omniverse/charts/storage-navigator-1.0.4.tgz

tar -xvf storage-navigator-1.0.4.tgz
cd storage-navigator
```

### Configure navigator-values.yaml

```yaml
image:
  pullSecrets:
    - name: ngcpull-secret
```

### Deploy

```bash
helm upgrade --install storage-navigator . -f navigator-values.yaml --namespace storage-apis

# validate
kubectl get pods -n storage-apis
```

When validating Navigator, fetch its root page with `curl` and inspect the body
for the Navigator HTML/application title or shell expected from the selected image.
A status-only check or an identity-provider login page does not demonstrate that
Navigator itself was served. Then validate its configured Discovery route and
real browsing/upload behavior with the intended user identity.

### Navigator DNS Names

Ensure certificates cover these names:

```
"navigator.{DNS_URL}"
"*.navigator.{DNS_URL}"
```

### Deploy with Ingress

```bash
helm upgrade --install storage-navigator ./storage-navigator -f ./storage-navigator/navigator-values.yaml -f ./ingress-values.yaml --namespace storage-apis
```

Access the Navigator at `https://navigator.{DNS_URL}`.

---

## Permission Service (Optional)

The Permission Service answers authorization questions for the stack — **can Principal P perform Action A on Resource R?** — using the PARC model and [Cedar](https://www.cedarpolicy.com/) policies. It implements the Permissions API (see `references/apis/permissions-api.md`) over gRPC (port 3010) and REST (port 3000). Other services (Storage, Notifications, custom services) call it to enforce access control; it **reads** authorization policy, it does not manage the identity provider. Deploy it when you need centralized, policy-driven authorization across the stack.

> The Permission Service is the NVIDIA pre-built implementation of the Permissions API. If you instead want to build your own authorization backend against the API spec, see `references/development/custom-permissions-adapter.md`.

### Inputs and completion criteria

For Permission Service 0.0.53, establish the namespace, Kubernetes/runtime,
network exposure, database or config-file policy mode, OIDC issuer/client/scope,
protected Secret references and service/action/resource metadata. When
authentication is enabled, seed the documented administrator meta-permissions
before expecting policy administration to work. Return the values and policy
setup appropriate to that mode, then describe both an allowed and a denied
principal/action/resource check. Do not broaden permits to make a check pass.

### Policy Backends

The service runs against one of two backends, selected by `database.type`:

| `database.type` | Mode | Use when |
|-----------------|------|----------|
| `config-file` | Read-only. Cedar policies/metadata come from YAML mounted via a ConfigMap; edits to the files auto-reload without a restart. | Testing and static deployments where policies do not change at runtime. |
| `postgres` (default) | Read-write. Policies and metadata are stored in PostgreSQL and can be created/updated/deleted at runtime through the REST API. | Production, dynamic policy management (and the Permission Web UI). |

### Pull the Permission Service Helm Chart

```bash
curl -q --fail --silent --show-error --proto '=https' \
  --netrc-file "${NGC_NETRC_FILE:?Protected NGC netrc path required}" \
  --output permission-service-0.0.53.tgz \
  https://helm.ngc.nvidia.com/nvidia/omniverse/charts/permission-service-0.0.53.tgz

tar -xvf permission-service-0.0.53.tgz
cd permission-service
```

### Configure permission-values.yaml (config-file mode)

Read the **0.0.53** [deployment definition](https://docs.omniverse.nvidia.com/ovstorage/permission-service/0.0.53/deployment.html#config-file-mode)
and [policy/entity model](https://docs.omniverse.nvidia.com/ovstorage/permission-service/0.0.53/policy-language.html)
before preparing values. Select `database.type: config-file` for static policies;
write APIs return 501 in this mode. Seed **scoped** policies under
`database.init.policies` and service/action/resource definitions under
`database.init.services`. Preserve configured `idClaim` and `evaluationPriority`.
Do not copy the upstream unrestricted starter permit into a production deployment.

Configure authentication before exposure. Read
[administrative permissions](https://docs.omniverse.nvidia.com/ovstorage/permission-service/0.0.53/deployment.html#granting-administrative-permissions)
for the exact actions governing policy management, metadata read/write and
diagnostics; seed only the required administrator grants. A valid bearer token
alone does not grant administration. If the acquired version's contract or observed
behavior disagrees with that page, retain the discrepancy and verify the action
names against that version before generating policies.

> **Meta-permissions.** When `openId.enabled: true`, the policy-management, metadata, and diagnostics APIs use five Cedar actions on the reserved `permissions` service — `permissions:view`, `permissions:edit`, `permissions:meta:read`, `permissions:meta:write`, `permissions:diagnostics`. Grant the actions each administrator needs through `database.init.policies`; missing grants cause the corresponding operations to return `403`. The [Permission Service 0.0.53 deployment manual](https://docs.omniverse.nvidia.com/ovstorage/permission-service/0.0.53/deployment.html) separates metadata read and write; do not substitute `permissions:meta`. When auth is disabled, meta-permissions are not evaluated.

### Configure permission-values.yaml (Postgres mode)

Choose `database.type: postgres` when policy or metadata changes must persist
through the management API, including Permission Web UI edits. Read
[Postgres mode](https://docs.omniverse.nvidia.com/ovstorage/permission-service/0.0.53/deployment.html#postgres-mode)
and [database configuration](https://docs.omniverse.nvidia.com/ovstorage/permission-service/0.0.53/database-configuration.html)
for the actual host, port, database, identity, transport security and connection
budget. Use an existing Secret through `secret.name` and `secret.create: false`
with the documented `POSTGRES_PASSWORD` key. Do not print it or create an
unrestricted system policy to bypass initial authorization failures.

Keep namespace ownership, database backup and credential lifecycle separate from
this service installation. Uninstalling the test release does not authorize deleting
the shared namespace or PostgreSQL cluster.

### Install the Permission Service

```bash
# validate and dry-run
helm template . -f permission-values.yaml
helm upgrade --install permission-service . -f permission-values.yaml --namespace storage-apis --dry-run --debug

# install
helm upgrade --install permission-service . -f permission-values.yaml --namespace storage-apis

# wait for the pod
kubectl get pods -n storage-apis
```

### Validate the Permission Service

```bash
# health endpoint
curl http://permission-service.storage-apis.svc.cluster.local:3000/health

# single authorization check (see references/apis/permissions-api.md for the request schema)
curl -X POST http://permission-service.storage-apis.svc.cluster.local:3000/v1beta/authorization/ \
  -H "Content-Type: application/json" \
  -d '{"action":{"name":"read","service":"storage-service"},
       "resource":{"id":"/Projects/Scene.usd","type":"object","data":{}}}'
```

### Ingress

The chart exposes REST and gRPC through Contour `HTTPProxy` resources when `httpProxy.enabled: true`:

```yaml
httpProxy:
  enabled: true
  fqdn:
    host: "permissions"
    domain: "{DNS_URL}"
```

Add `permissions.{DNS_URL}` (and `*.permissions.{DNS_URL}`) to your TLS certificate DNS names, then redeploy. Register the service with Discovery like any other component (see the Composability Pattern in `GUIDE.md`) so clients can locate it.

---

## Permission Web UI (Optional)

The **Permission Web UI** is a browser-based admin console for the Permission Service. It is a React single-page app served by nginx that lets administrators browse, create, edit, and delete Cedar **policies**, edit **service metadata** (services, actions, resource types), and run **diagnostics** to inspect which policies would be evaluated for a given request. Every screen maps to a call on the Permission Service REST API — the UI is a thin front-end, not a separate backend. Deploy it only when the Permission Service is running.

Authentication is handled client-side against the same OpenID Connect provider the Permission Service trusts. The signed-in user's bearer token is attached to every backend call, so grant the Permission Service **meta-permissions** needed by the requested UI operations (`permissions:view`, `permissions:edit`, `permissions:meta:read`, `permissions:meta:write`, `permissions:diagnostics`). Metadata read and write are separate grants in the [Permission Service 0.0.53 deployment manual](https://docs.omniverse.nvidia.com/ovstorage/permission-service/0.0.53/deployment.html). Optionally, the UI can call a **User Info Service** to resolve principal identifiers to display names and drive user autocomplete; when none is configured, the Users and Groups pages are hidden and principal inputs fall back to plain text.

At runtime the chart renders a `main.json` ConfigMap that the container serves at `/config/main.json`; the SPA fetches it on startup to pick up the OIDC client, the Permission Service URL, and (optionally) the User Info Service URL.

### Pull the Permission Web UI Chart

```bash
curl -q --fail --silent --show-error --proto '=https' \
  --netrc-file "${NGC_NETRC_FILE:?Protected NGC netrc path required}" \
  --output permission-ui-0.0.22.tgz \
  https://helm.ngc.nvidia.com/nvidia/omniverse/charts/permission-ui-0.0.22.tgz

tar -xvf permission-ui-0.0.22.tgz
cd permission-ui
```

### Configure permission-ui-values.yaml

```yaml
image:
  pullSecrets:
    - name: ngcpull-secret

openId:
  # OIDC discovery document of the identity provider the UI and the Permission
  # Service share. The chart strips the "/.well-known/openid-configuration"
  # suffix to derive the authority URL passed to the browser OIDC client.
  openIdConfigurationUri: "https://login.microsoftonline.com/{tenant-id}/v2.0/.well-known/openid-configuration"
  clientRegistrations:
    # The chart prefers an entry named "permission-ui"; otherwise "default".
    - name: "default"
      clientId: "{client-id}"
      scope: "openid email profile"

config:
  endpoints:
    # Permission Service REST base URL. The UI calls "/v1beta/..." relative to it.
    # If httpProxy is enabled and this is left empty, the chart derives it from
    # httpProxy.fqdn.domain as "permissions.<domain>".
    backend: "https://permissions.{DNS_URL}"
    # Optional User Info Service base URL; leave unset if you do not run one.
    userService: ""

httpProxy:
  enabled: true
  fqdn:
    host: "web.permissions"
    domain: "{DNS_URL}"
  tls:
    enabled: true
```

> The IdP must have `<protocol>://<host>.<domain>/openid` registered as a redirect URI for the configured client — the UI's OIDC callback route is `/openid`, and the redirect URI is derived from `httpProxy.fqdn` the same way the hostname is.

### Install the Permission Web UI

```bash
helm template . -f permission-ui-values.yaml
helm upgrade --install permission-ui . -f permission-ui-values.yaml --namespace storage-apis --dry-run --debug

helm upgrade --install permission-ui . -f permission-ui-values.yaml --namespace storage-apis

kubectl get pods -n storage-apis
```

The UI is a thin frontend with no authorization backend of its own; a running
Permission Service is required. Validate the UI configuration and its backend
independently. The following check fetches `/config/main.json` on the UI port
**8080**; inspect the configured Permission Service and OIDC values, not just 200.

### Validate the Permission Web UI

```bash
# fetch the rendered runtime config (nginx serves the SPA + config on port 8080)
curl http://permission-ui.storage-apis.svc.cluster.local:8080/config/main.json
```

With ingress enabled, the UI is reachable at `https://web.permissions.{DNS_URL}/`. Add `web.permissions.{DNS_URL}` (and `*.web.permissions.{DNS_URL}`) to your TLS certificate DNS names.

---

## Layered Values Pattern

The deployment uses a layered values pattern where each Helm install command accepts multiple `-f` flags. Values files are applied in order, with later files overriding earlier ones:

1. **Base values** (`storage-values.yaml`, `discovery-values.yaml`, etc.) -- service-specific configuration
2. **ingress-values.yaml** -- shared ingress/DNS/TLS configuration
3. **oidc-config.yaml** -- shared OIDC authentication configuration (Discovery Service only)

### Full Redeployment Commands (All Layers)

```bash
# Discovery Service (base + ingress + OIDC)
helm upgrade --install auto-discovery-service ./auto-discovery-service \
  -f ./auto-discovery-service/discovery-values.yaml \
  -f ./auto-discovery-service/ingress-values.yaml \
  -f ./oidc-config.yaml \
  --namespace storage-apis

# Storage Service (base + ingress)
helm upgrade --install storage-service ./storage-service \
  -f ./storage-service/storage-values.yaml \
  -f ./ingress-values.yaml \
  --namespace storage-apis

# Event Aggregation Service (base + ingress)
helm upgrade --install event-aggregation-service ./event-aggregation-service \
  -f ./event-aggregation-service/event-aggregation-values.yaml \
  -f ./ingress-values.yaml \
  --namespace storage-apis

# Event Consumer Service (base + ingress)
helm upgrade --install event-consumer-service ./event-consumer-service \
  -f ./event-consumer-service/event-consumer-values.yaml \
  -f ./ingress-values.yaml \
  --namespace storage-apis

# Storage Navigator (base + ingress)
helm upgrade --install storage-navigator ./storage-navigator \
  -f ./storage-navigator/navigator-values.yaml \
  -f ./ingress-values.yaml \
  --namespace storage-apis

# Envoy Auth Extension (base + OIDC, no ingress-values needed)
helm upgrade --install envoy-auth-extension ./envoy-auth-extension \
  -f ./envoy-auth-extension/envoy-values.yaml \
  -f ./oidc-config.yaml \
  --namespace storage-apis
```

---

## Secrets Reference

| Secret Name | Namespace | Keys | Used By |
|------------|-----------|------|---------|
| `ngcpull-secret` | `storage-apis` | Docker registry credentials | All services (image pull) |
| `{mybucketname}-bucket-secret` | `storage-apis` | `BUCKET_ACCESS_KEY_ID`, `BUCKET_SECRET_ACCESS_KEY` | Storage Service (S3 credentials) |
| `{mystorageaccount}-container-secret` | `storage-apis` | `AZ_BLOB_STORAGE_KEY` | Storage Service (Azure credentials) |
| `rabbitmq-service-env` | `storage-apis` | `rabbitmq-password` | RabbitMQ (auth password) |
| `event-services-env` | `storage-apis` | `rabbitmq_uri` | Event Aggregation, Event Consumer (RabbitMQ connection) |
| `event-consumer-policy-hook` | `storage-apis` | `username`, `password` | Event Consumer policy hook (RabbitMQ management API, `policymaker`) |
| `storage-notifications-secret` | `storage-apis` | `AZURE_SERVICE_BUS_POLICY_KEY`, `SQS_ACCESS_KEY_ID`, `SQS_SECRET_ACCESS_KEY`, `NOTIFICATION_SERVICE_CLIENT_SECRET` | Storage Service (notification credentials) |
| `storage-apis-cert` | `storage-apis` | TLS cert + key | Ingress (HTTPS termination) |

---

## Service Ports Reference

| Service | gRPC Port | REST Port | Other |
|---------|-----------|-----------|-------|
| Storage Service | 8011 | 8012 | -- |
| Discovery Service | -- | 8080 | -- |
| RabbitMQ | -- | -- | AMQP 5672 |
| Event Aggregation Service | 50051 | 8000 | Verify rendered `rest.port` |
| Event Consumer Service | 50051 | 8000 | Verify rendered Service ports |
| Storage Navigator | -- | 80 | Web UI |
| Envoy Auth Extension | -- | -- | Envoy sidecar |
| Permission Service | 3010 | 3000 | Health: `/health` |
| Permission Web UI | -- | 8080 | nginx SPA + `/config/main.json` |

---

## Validation

### Storage Service

```bash
# REST capabilities
curl http://storage-service.storage-apis.svc.cluster.local:8012/v1alpha/capabilities/services

# list a public S3 bucket
curl -v "http://storage-service.storage-apis.svc.cluster.local:8012/v1alpha/filefolder/list/https%3A%2F%2Fomniverse-content-production.s3.us-west-2.amazonaws.com%2F"

# port-forward alternative
kubectl port-forward -n storage-apis service/storage-service 8012:8012
curl http://localhost:8012/v1alpha/capabilities/services
```

### Discovery Service

```bash
curl http://auto-discovery-service.storage-apis.svc.cluster.local:8080/api/v1/services

# port-forward alternative
kubectl port-forward -n storage-apis service/auto-discovery-service 8080:8080
curl http://localhost:8080/api/v1/services
```

### Notifications Services

```bash
# port-forward the event consumer service
kubectl port-forward -n storage-apis deployment/event-consumer-service 8000:8000

# port-forward the storage service
kubectl port-forward -n storage-apis service/storage-service 8012:8012

# Terminal 1: subscribe to events
FILTERS='[
  {"event_type":"omni.storage.created","filters":[{"filter_type":"starts_with_greedy","resource_id":""}]},
  {"event_type":"omni.storage.deleted","filters":[{"filter_type":"starts_with_greedy","resource_id":""}]}
]'

curl -N -G "http://localhost:8000/api/v1beta/events/stream" \
  -H "Accept: text/event-stream" \
  --data-urlencode "filter_groups=$FILTERS"

# Terminal 2: trigger a storage event
export BUCKET_NAME=<YOUR_BUCKET_NAME>
export REGION=<YOUR_REGION>
payload='Hello from Storage API!'
size=$(printf '%s' "${payload}" | wc -c)
curl -X PUT "http://localhost:8012/v1beta/fileobject/by-address/https%3A%2F%2F${BUCKET_NAME}.s3.${REGION}.amazonaws.com%2Fhello.txt?data_object_size=${size}" \
  -H "Content-Type: application/octet-stream" \
  --data-binary "${payload}"
```

### Ingress

```bash
# HTTP
curl http://{DNS_URL}/api/v1/services

# HTTPS
curl https://{DNS_URL}/api/v1/services

# verify httpproxy resources
kubectl get httpproxy -n storage-apis
```

### Authentication

Follow [Validate Authentication](#validate-authentication): check public bootstrap
configuration, rejection at an actually protected service route, then allowed and
denied authenticated operations. Use that route's contract for expected statuses;
the Discovery catalog is not a universal authentication test.

### All Pods

```bash
kubectl get pods -n storage-apis
kubectl get services -n storage-apis
```

---

## Kit SDK Testing

Connect from the Omniverse Kit SDK to validate the full stack.

### Requirements

- Kit SDK 109.0.1 or later
- Download: [Linux](https://catalog.ngc.nvidia.com/orgs/nvidia/teams/omniverse/resources/kit-sdk-linux) | [Windows](https://catalog.ngc.nvidia.com/orgs/nvidia/teams/omniverse/resources/kit-sdk-windows)

### Configuration

Set the `OMNI_STORAGE_DISCOVERY` environment variable before launching Kit. Add it to the Kit launch script (e.g., `omni.app.full.sh`) before the `${EXEC:-exec}` line:

```bash
# for HTTPS deployments
export OMNI_STORAGE_DISCOVERY=https://{discovery-url}

# for HTTP-only / local deployments
export OMNI_STORAGE_DISCOVERY=http://{discovery-url}
```

### Launch and Connect

1. Run the Kit launch script (e.g., `./omni.app.full.sh`).
2. Click **Add New Connection**.
3. Enter your storage URL in the Connection Path field.
4. Click **Add**.
5. Browse your bucket in the Content Browser. Try creating, opening, editing, and saving files to verify access.
