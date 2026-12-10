# Microsoft Graph User Info Service

## Task handoff

Identify the provider-agnostic **User Info API** separately from NVIDIA's
**microsoft-graph-userinfo-service 0.0.8** Helm chart/implementation. Its REST
port is **8080** and gRPC port **50051**. For deployment, include Discovery
registration with service type `userinfo`. For stale names or memberships,
follow the [User Info map](../../../userinfo-service/SKILL.md),
[lookup API](../apis/userinfo-api.md) and the synchronization settings below;
explain freshness separately from Permission Service authorization decisions.
For synchronized deployment, carry the writer's sync and each reader's independent
refresh into the validation plan; healthy readers can temporarily see different
snapshots. If Permission Service authorization is enabled, include its fail-closed
decision dependency and the requested identity/membership operation, not only health
or readiness. Missing directory or authorization fixtures leave those outcomes
unverified; they do not justify disabling the dependency.

## Overview

The **Microsoft Graph User Info Service** is NVIDIA's pre-built implementation of the
[User Info API](../apis/userinfo-api.md) — a read-only identity service that gives every other
Omniverse service a single place to answer "who is this user?", "what groups do they belong
to?", and "which user or group matches this name?" without integrating with the identity
provider directly. It serves a continuously synchronized replica of **Microsoft Entra ID**
(read through the **Microsoft Graph API**), persisted to **PostgreSQL**, over the equivalent
REST and gRPC APIs defined by the contract.

> **API vs implementation:** The `userinfo-api` NGC resource is the **contract** (REST +
> gRPC, version `v1alpha`). This service is one concrete **implementation** of that contract,
> backed by Microsoft Entra ID. Other identity providers can be supported by implementing the
> same contract. See `references/apis/userinfo-api.md`.

### v-current Release Versions

| Component | Helm Chart | Chart / Image Version | Container Image |
|-----------|-----------|-----------------------|-----------------|
| User Info Service | `microsoft-graph-userinfo-service` | 0.0.8 | `microsoft-graph-userinfo-service` |

> Update these when a new release is available.

---

## Architecture — Writer and Reader Roles

The service runs in two roles, deployed as separate workloads that share one PostgreSQL
database:

- **Writer** — keeps the local directory replica aligned with Microsoft Entra ID. It performs
  an initial full synchronization and then periodically fetches only what changed (incremental
  sync), writing the result to the shared database. Only **one** writer runs at a time (the
  sync is a single sequential stream); the writer does not serve API traffic.
- **Reader** — serves the REST and gRPC APIs from an in-memory copy of the persisted replica,
  refreshed on a fixed interval. Readers never contact the identity provider for
  synchronization. Scale read capacity by adding reader replicas (`reader.replicaCount` or
  autoscaling). The Kubernetes Service routes API traffic only to reader pods.

Because each reader refreshes independently, the model is **eventually consistent** — a newly
added user may appear on one reader slightly before another.

A **reader-only live Graph mode** (writer and cache disabled) sends every request straight to
Microsoft Graph, removing the PostgreSQL dependency at the cost of tying availability and
latency to the provider. Intended for initial testing only.

---

## Service Ports

| Port  | Protocol  | Description       |
|-------|-----------|-------------------|
| 8080  | HTTP/REST | REST API endpoint |
| 50051 | gRPC      | gRPC API endpoint |

Health and readiness endpoints are served on the REST port at `/healthz` and `/readyz`. A
successful `/healthz` confirms the process is running; a successful `/readyz` confirms the
reader can serve directory data.

---

## Prerequisites

- A Kubernetes cluster with Helm 3 and `kubectl`, and the `ngcpull-secret` image-pull secret
  in the target namespace (same convention as the rest of the stack).
- A [Microsoft Entra app registration](https://learn.microsoft.com/en-us/entra/identity-platform/quickstart-register-app)
  with a tenant ID, client ID, and either a **client secret** or **Azure Workload Identity**
  federation. The service uses the OAuth 2.0 client-credentials flow and requests
  `https://graph.microsoft.com/.default`.
- Microsoft Graph **application** permissions (with tenant-admin consent): `User.Read.All`,
  `Group.Read.All`, and `GroupMember.Read.All` (the last only when membership queries or
  synchronization are enabled).
- A **PostgreSQL** database for the recommended synchronized-directory deployment (Azure
  Database for PostgreSQL flexible server is recommended on Azure; CloudNativePG is a common
  in-cluster option). Not required in live Graph mode.

---

## Deploy

### Pull the Chart

Use a locally provisioned, owner-readable NGC netrc file outside the repository. Set `NGC_NETRC_FILE` to its path; its machine entry must be exactly `helm.ngc.nvidia.com`. Keep the API key in that protected file, never in shell arguments, chat or logs. Downloads require HTTPS and do not follow redirects.

```bash
curl -q --fail --show-error --proto '=https' \
  --netrc-file "${NGC_NETRC_FILE:?Path to protected NGC netrc file}" \
  --output "microsoft-graph-userinfo-service-0.0.8.tgz" "https://helm.ngc.nvidia.com/nvidia/omniverse/charts/microsoft-graph-userinfo-service-0.0.8.tgz"
tar -xvf microsoft-graph-userinfo-service-0.0.8.tgz
cd microsoft-graph-userinfo-service
```

### Entra and PostgreSQL Secrets

Reuse existing Secret references when available. For new Secrets, provision exact secret bytes in owner-readable files outside the repository (no trailing newline); keep shell tracing disabled. Commands pass file paths, not secret values.

```bash
# Entra client secret (client-secret auth mode)
kubectl create secret generic microsoft-graph-userinfo-service-az-credentials \
  --from-file=client-secret="${AZURE_CLIENT_SECRET_FILE:?Path to protected client-secret file}" \
  --namespace <your-namespace>

# PostgreSQL password
kubectl create secret generic microsoft-graph-userinfo-service-pg-credentials \
  --from-file=password="${POSTGRES_PASSWORD_FILE:?Path to protected database-password file}" \
  --namespace <your-namespace>
```

For Azure Workload Identity, set `providers.entra.authMode: workload-identity`, annotate the
chart service account for the federated identity, and omit the client-secret Secret.

### Synchronized Directory Values

```yaml
# userinfo-values.yaml
image:
  pullSecrets:
    - name: ngcpull-secret

providers:
  entra:
    tenantId: "{AZURE_TENANT_ID}"
    clientId: "{AZURE_CLIENT_ID}"
    authMode: "client-secret"
    clientSecret:
      secretRef:
        name: "microsoft-graph-userinfo-service-az-credentials"
        key: "client-secret"

  cache:
    enabled: true
    users:
      enabled: true
    groups:
      enabled: true
    memberships:
      enabled: false      # enable when membership endpoints must be served from the snapshot
    syncInterval: "5m"
    postgres:
      enabled: true
      host: "userinfo-pg-rw"
      port: 5432
      dbname: "graph-userinfo"
      user: "microsoft_graph_userinfo_service"
      password:
        secretRef:
          name: "microsoft-graph-userinfo-service-pg-credentials"
          key: "password"
      sslMode: "require"   # database must support TLS and have a trusted certificate

writer:
  enabled: true

reader:
  enabled: true
  replicaCount: 1
  reloadInterval: "60s"
```

> Membership synchronization is disabled above because it can substantially increase initial
> sync time and memory for large directories. Enable `providers.cache.memberships.enabled`
> when the membership endpoints must be served from the local snapshot.

### Install

```bash
helm template . -f userinfo-values.yaml
helm upgrade --install userinfo-service . -f userinfo-values.yaml --namespace <your-namespace>
kubectl get pods -n <your-namespace>
```

The writer becomes ready after it can synchronize and persist directory data; readers become
ready after loading a snapshot from PostgreSQL.

### Reader-Only Live Graph Mode (Testing)

Disable the writer and cache to remove the PostgreSQL dependency; the reader queries Microsoft
Graph on every request:

```yaml
providers:
  cache:
    enabled: false
    postgres:
      enabled: false
writer:
  enabled: false
reader:
  enabled: true
```

---

## Permission Service Integration (Optional)

Authorization is disabled by default. When enabled, each request — and each item in a list
response — is authorized against the Permission Service under a named action; the service
**fails closed** if it cannot obtain a decision. Health, readiness, and current-user requests
are exempt.

```yaml
permission:
  enabled: true
  url: "http://permission-service.<your-namespace>.svc.cluster.local:3000/"
  serviceName: "userinfo"
  cacheTtl: "5m"
  cacheMaxCapacity: 10000
```

The Permission Service must already contain policies and service metadata for the configured
service name. See `references/apis/permissions-api.md`.

---

## Ingress (Optional)

Before admitting external callers, enable the intended Permission Service integration, register its service metadata/policies, and verify allowed and denied identities for the requested directory operations. TLS and readiness alone do not establish authorization; keep ingress disabled while those prerequisites are missing.

The chart exposes REST and gRPC through Contour HTTPProxy, creating two objects — a REST proxy
at `<host>.<domain>` and a gRPC proxy at `grpc.<host>.<domain>` (HTTP/2 cleartext `h2c` to the
backend):

```yaml
httpProxy:
  enabled: true
  fqdn:
    host: "userinfo"
    domain: "{DNS_DOMAIN}"
  tls:
    enabled: true
    secretName: "{TLS_SECRET_NAME}"
```

---

## Validation

```bash
# health / readiness on the REST port
kubectl run userinfo-health-check --rm --restart=Never -n <your-namespace> \
  --image=curlimages/curl \
  -- http://userinfo-service.<your-namespace>.svc.cluster.local:8080/healthz
kubectl run userinfo-readiness-check --rm --restart=Never -n <your-namespace> \
  --image=curlimages/curl \
  -- http://userinfo-service.<your-namespace>.svc.cluster.local:8080/readyz
```

The chart also ships an optional Helm smoke test (`smokeTest.enabled: true`) that exercises the
REST and gRPC APIs; run it with `helm test userinfo-service -n <your-namespace> --logs`. A
separate conformance test validates any implementation against the published contract.

---

## Discovery Registration

Register the Kubernetes Service with Auto Discovery 1.1.1 using the supported Service
annotations and the actual gRPC port 50051; REST uses 8080. Follow
[Auto Discovery deployment](discovery-service.md) for visibility, external endpoints and
schema-v2 catalog validation. The service exposes `CapabilitiesService`; verify its
`userinfo` capabilities and client-reachable transports in `/api/v2/services`.
The former static Discovery values/Helm-upgrade procedure does not apply to this release.

For database transport, read [User Info 0.0.8 transport security](https://docs.omniverse.nvidia.com/ovstorage/userinfo-service/0.0.8/database.html#transport-security). This version accepts only `disable`, `prefer` and `require`; do not substitute a libpq-only value such as `verify-full`. Its documentation states that negotiated TLS verifies the server certificate against the service container's trusted roots. `require` refuses plaintext; `prefer` can fall back to plaintext and `disable` always does. Reuse the deployment's trusted certificate path and database TLS support; do not disable verification to bypass a connection failure.
