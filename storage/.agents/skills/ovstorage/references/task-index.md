# Find the source for the task

Read the matching task section only. This index routes to original documentation;
it does not reproduce its parameter definitions. Reuse established inputs and
release choices. Resolve prerequisite tasks only when that context is missing.

## Resolve documentation roots

Each source below is a named root plus a relative path and section fragment.
Use the default root unless the caller explicitly supplies `docs_roots`, a map
such as `{"guide": "https://preview.example.com/ovstorage-guide/"}`. This is an
input to this lookup workflow; it does not change service or artifact versions.

1. Accept only named roots listed below. Keep unspecified roots at their defaults.
2. Accept an HTTPS directory URL ending in `/`, an explicit HTTP loopback preview,
   or an existing local documentation directory. Reject URL credentials, queries,
   fragments, path traversal and unknown roots. Do not use plain HTTP for remote docs.
3. Join the root and the recorded relative path, then append `#fragment`. Preserve
   the root directory and origin; do not interpret the path as a new host. For local
   docs, require a regular file inside the selected directory, reject symlink or
   reparse-point escapes, and read only that file's named section.
4. Retrieve that exact page and section using the available documentation tool.
   Check the page title/version and parameter definition, not just HTTP success.
   Report missing sections, redirects out of the selected documentation root,
   version conflicts or unavailable sources before generating dependent fields.
   Local preview checks must not make network requests or fall back to public docs.
5. Use the acquired contract or exact chart when the page and artifact disagree.
   Preserve the conflict; do not silently fall back from preview to published docs.

Override example: `guide` + `dev-journey/migration.html#migration` with the root
above resolves to `https://preview.example.com/ovstorage-guide/dev-journey/migration.html#migration`.
A guide override leaves component roots unchanged unless they are overridden too.

| Root | Default directory | Version context |
|---|---|---|
| `guide` | https://docs.omniverse.nvidia.com/ovstorage/ovstorage-guide/latest/ | 1.3.0 The latest URL is mutable. Verify the page version; artifact versions are listed separately. |
| `storage-service` | https://docs.omniverse.nvidia.com/ovstorage/storage-service/1.2.3/ | 1.2.3  |
| `permission-service` | https://docs.omniverse.nvidia.com/ovstorage/permission-service/0.0.53/ | 0.0.53  |
| `permission-api` | https://docs.omniverse.nvidia.com/ovstorage/permission-api/1.0.0-beta.1/ | 1.0.0-beta.1  |
| `userinfo-service` | https://docs.omniverse.nvidia.com/ovstorage/userinfo-service/0.0.8/ | 0.0.8  |
| `userinfo-api` | https://docs.omniverse.nvidia.com/ovstorage/userinfo-api/1.0.0-alpha.1/ | 1.0.0-alpha.1  |
| `storage-api` | https://docs.omniverse.nvidia.com/ovstorage/storage-api/1.0.0-beta.3/ | 1.0.0-beta.3 HTML version differs from the current 1.0.0-beta.4 NGC resource. Acquire the selected contract for exact signatures. |
| `notification-api` | https://docs.omniverse.nvidia.com/ovstorage/notification-api/1.0.0-beta.2/ | 1.0.0-beta.2 HTML version differs from the current 1.0.0-beta.3 NGC resources. Acquire the selected contracts for exact signatures. |
| `thumbnail` | https://docs.omniverse.nvidia.com/ovstorage/thumbnail-service/0.1.0/ | 0.1.0  |
| `client-library` | https://docs.omniverse.nvidia.com/kit/docs/client_library/2.72.0/ | 2.72.0 Public 2.72 documentation is the release baseline, not proof of 2.74 signatures. Packaged examples target 2.74; verify that target with its shipped headers, Python stubs and runtime. Public 2.74 documentation access remains unverified; do not silently downgrade examples. |

HTML documentation versions can differ from NGC API resource versions. Use the
[release inventory](changelog.md#published-ngc-artifact-versions) for acquisition;
a documentation-root override does not translate schemas or select an API resource.

## Choose the task

| User need | Task |
|---|---|
| release, version pins, legacy profile, published profile, NGC artifacts | [Select the released or legacy artifact inventory](#select-release) |
| install prerequisites, cluster context, image pull, registry access, NGC credentials | [Establish the deployment target and artifact access](#deployment-preflight) |
| architecture, overview, ecosystem, which services, what do I need | [Choose the stack and contracts for a workflow](#architecture) |
| filesystem example, learning adapter, MicroK8s tutorial, local example | [Deploy the local filesystem teaching adapter](#deploy-filesystem-example) |
| reference app, browser demo, end-to-end workflow, connect to existing services, no local cluster, S3 provider undecided | [Plan or complete a deployment-to-client workflow](#deployment-client-workflow) |
| AWS S3 explicitly selected, AWS bucket, IRSA | [Deploy Storage Service with AWS S3](#deploy-storage-s3) |
| deploy Azure, Azure Blob, AKS storage, workload identity storage | [Deploy Storage Service with Azure Blob](#deploy-storage-azure) |
| Azure account key, storageKey, account-key authentication | [Configure Azure storage-key credentials when explicitly selected](#azure-storage-key) |
| MinIO, Dell ECS, Ceph RGW, Wasabi, S3 compatible endpoint | [Configure a non-AWS S3-compatible endpoint](#deploy-s3-compatible) |
| Auto Discovery, missing service, discovery catalog, service annotations, OIDC discovery | [Register or diagnose Auto Discovery](#discover-services) |
| discovery-service 2.3.11, static discovery, nginx discovery, previous deployment | [Maintain the legacy static Discovery chart](#legacy-discovery) |
| generate scripts, repeatable deployment, setup.sh, automate install | [Prepare repeatable deployment scripts](#generate-deployment-scripts) |
| Contour, ingress, load balancer, TLS, public endpoint | [Configure ingress, TLS and network exposure](#configure-ingress) |
| OIDC, Envoy auth, Entra login, JWT, service identity | [Configure caller authentication and service identity](#configure-authentication) |
| deploy notifications, event service stack, notification setup | [Deploy RabbitMQ, Aggregation and Consumer together](#deploy-notifications) |
| event aggregation, publish service, aggregation throughput, batch publishing | [Deploy or tune Event Aggregation](#deploy-aggregation) |
| event consumer, SSE service, durable subscriptions, consumer capacity | [Deploy or tune Event Consumer](#deploy-consumer) |
| DLQ, dead letter, replay, queue retune, lost notifications, drain queue, RabbitMQ queue growth, consumer restarted with backlog, broker dead letters | [Recover, retune or inspect durable queues and dead letters](#recover-notification-queues) |
| deploy permissions, Cedar service, policy backend, permission database | [Deploy Permission Service with scoped authorization](#deploy-permissions) |
| Cedar policy, authorization denied, priority order, policy management, permissions.edit | [Write or diagnose Permission Service policies](#manage-permission-policies) |
| permission API, authorization batch, service principal, user principal | [Call the Permission API contract](#use-permission-api) |
| Permission UI, policy web interface, config.main.json, browser policy administration, edit access policies in browser | [Deploy the Permission Web UI](#deploy-permission-ui) |
| deploy User Info, Entra directory, user info service, Graph sync | [Deploy Microsoft Graph User Info](#deploy-userinfo) |
| stale users, Graph sync failure, missing groups, User Info health, stale directory records, Entra group changes missing, directory synchronization delay | [Diagnose directory freshness or User Info errors](#diagnose-userinfo) |
| userinfo API, users/me, group membership, list users, retrieve user groups, query person group membership, user lookup request | [Call User Info REST or gRPC](#use-userinfo-api) |
| web file browser, Storage Navigator, Navigator permissions panel | [Deploy Storage Navigator](#deploy-navigator) |
| Live Edit deployment, collaborative editing, Valkey backing store | [Deploy collaborative Live Edit](#deploy-live-edit) |
| Live Edit API, live session, checkpoint, peer messages, subscription | [Implement Live Edit sessions and client lifecycle](#develop-live-edit) |
| thumbnail deployment, generate previews, thumbnail worker, USD asset preview, render preview image, generate thumbnails | [Deploy Thumbnail orchestrator and workers](#deploy-thumbnails) |
| missing previews, thumbnail errors, worker queue, thumbnail associations | [Diagnose thumbnail queues, workers and associations](#diagnose-thumbnails) |
| Nucleus migration, migration tool, catch up, cut over | [Migrate Nucleus data and permissions](#migrate-nucleus) |
| integration tests, validate deployment, smoke tests, conformance | [Run interaction tests and service smoke checks](#integration-validation) |
| Storage API, upload file, download file, gRPC storage, REST storage | [Implement Storage API file and folder operations](#use-storage-api) |
| custom storage adapter, filesystem adapter implementation, backend implementation | [Implement a custom storage backend adapter](#develop-storage-adapter) |
| publish event, aggregation API, notification publisher | [Publish custom notification events](#publish-notifications) |
| consume events, SSE subscription, notification client, durable queue client | [Consume durable or transient notification streams](#consume-notifications) |
| custom permissions adapter, custom authorizer, authorization implementation | [Implement a custom permission adapter](#develop-permission-adapter) |
| Client Library setup, SDK version, Kit runtime, provider selection | [Select the Client Library runtime, provider and language route](#client-library) |
| omni.client, Python SDK, read_file_async, Python StorageRegistration, Python client | [Implement Client Library Python operations and async ownership](#client-python) |
| C API, C++ SDK, omniClientReadFile, OmniClient.h, C client callbacks | [Implement Client Library C or C++ operations and ownership](#client-c) |
| client authentication, register_storage_auth_callback, SDK credential callback, unattended Kit, device flow, client Discovery registration, headless Kit login, unattended client sign-in, client without browser | [Configure Client Library authentication and Discovery registration](#client-auth) |
| storage cache, DynamoDB, Cosmos, metadata backend, request throttling, URL remapping | [Configure Storage metadata, caching, limits and remapping](#storage-tuning) |
| proxy, HTTP_PROXY, egress, backend connection failure | [Configure Storage outbound proxies and connectivity](#storage-egress) |
| incident, read failure, unhealthy service, database connectivity | [Triage storage, database and service incidents](#operations-triage) |
| credential expiry, secret rotation, certificate renewal | [Rotate service secrets or certificates](#rotate-credentials) |
| upgrade, rollback, recovery, schema migration, upgrade without losing data, restore previous deployment, recover persistent state | [Upgrade or recover a selected deployment](#upgrade-rollback) |
| metrics, OpenTelemetry, Prometheus, scale services, performance, request latency traces, telemetry dashboards, performance metrics | [Instrument and size the deployed stack](#monitor-scale) |
| OVCC, OVDC, Hub cache, WRAPP, derived cache | [Select cache and package companion utilities](#companion-utilities) |
| known issues, compatibility, read-only Live Edit, stale reads | [Assess documented limitations and runtime evidence](#known-issues) |

<a id="select-release"></a>
## Select the released or legacy artifact inventory

**Inputs:** Requested profile or existing deployment versions.
**Entry:** [ovstorage](../SKILL.md).
**Read sources in this order:**
1. Changelog: `guide` + `changelog.html#changelog`.
**Task guidance:** [changelog](changelog.md).
**Deliver:** Identify exact component coordinates and relevant documentation versions.
**Check:** Keep package, documentation, charts, images and API-resource versions separate; Use current NGC pins; report guide conflicts without substituting preparation pins.
**Stop only dependent work:** If the applicable definition is inaccessible or contradictory, report the exact gap before generating unverified fields.

<a id="deployment-client-workflow"></a>
## Plan or complete a deployment-to-client workflow

**Inputs:** Desired client outcome; Existing services; App execution location; Selected backend, if any.
**Entry:** [ovstorage](../SKILL.md).
**Task guidance:** [Deployment-to-client workflow](deployment/client-workflow.md).
**Deliver:** Choose connect, deploy or extend; plan the minimum dependencies and the ordered two-client acceptance checks. Continue independent preparation when access is missing.
**Read sources:** Follow only the component routes selected by that workflow; use the backend and notification source definitions before promising non-AWS event compatibility.
**Check:** Keep app host, service cluster and backend choices separate; preserve explicit AWS/Azure choices; do not infer AWS from S3; establish the request origin before network/client requirements. Record individual pass, fail, blocked and deselected outcomes.
**Stop only dependent work:** Missing cluster access blocks deployment, not planning or client preparation. Never claim the host supports a cluster, or that real events were observed, without evidence.

<a id="deployment-preflight"></a>
## Establish the deployment target and artifact access

**Inputs:** Kubernetes distribution and context; Namespace; Selected services and existing dependencies; Exposure and backend identity.
**Entry:** [ovstorage](../SKILL.md).
**Read sources in this order:**
1. Requirements: `guide` + `dev-journey/full-deployment/requirements.html#requirements`.
2. Ngc access: `guide` + `dev-journey/full-deployment/requirements.html#ngc-access`.
3. Setup kubernetes image pull secret: `guide` + `dev-journey/full-deployment/requirements.html#setup-kubernetes-image-pull-secret`.
**Task guidance:** [quickstart](quickstart.md).
**Deliver:** Resolve missing non-secret inputs and prepare customer-executable prerequisites.
**Check:** Validate local registry authentication and exact artifact coordinates independently; Distinguish chart acquisition from image pulls and running services; Keep secrets local; use Secret references.
**Stop only dependent work:** If the applicable definition is inaccessible or contradictory, report the exact gap before generating unverified fields; Without an authorized service environment, prepare and validate locally; mark service-backed results blocked.

<a id="architecture"></a>
## Choose the stack and contracts for a workflow

**Inputs:** Desired user workflow; Existing backends and services.
**Missing prerequisites:** [select-release](#select-release).
**Entry:** [ovstorage](../SKILL.md).
**Read sources in this order:**
1. Overview: `guide` + `index.html#overview`.
2. Architecture: `guide` + `architecture.html#architecture`.
**Task guidance:** [architecture](architecture.md), [overview](overview.md).
**Deliver:** Explain the minimum stack and optional services without deploying.
**Check:** Distinguish API contracts from implementations; Choose filesystem tutorial versus production S3/Azure explicitly.
**Stop only dependent work:** If the applicable definition is inaccessible or contradictory, report the exact gap before generating unverified fields.

<a id="deploy-filesystem-example"></a>
## Deploy the local filesystem teaching adapter

**Inputs:** Cluster distribution; Local workspace and durable mount; Loopback access.
**Missing prerequisites:** [select-release](#select-release), [deployment-preflight](#deployment-preflight).
**Entry:** [ovstorage](../SKILL.md).
**Read sources in this order:**
1. Deploy the Complete Stack for localhost access: `guide` + `dev-journey/local-deployment/deploy-the-stack.html#deploy-the-complete-stack-for-localhost-access`.
**Task guidance:** [example-adapter-stack](deployment/example-adapter-stack.md).
**Deliver:** Prepare or execute the local teaching stack within authorization.
**Check:** Use platform-appropriate commands; context name does not identify distribution; Reject path traversal and escaping symlinks; Validate body byte count and service contract.
**Stop only dependent work:** If the applicable definition is inaccessible or contradictory, report the exact gap before generating unverified fields; Without an authorized service environment, prepare and validate locally; mark service-backed results blocked.

<a id="deploy-storage-s3"></a>
## Deploy Storage Service with AWS S3

**Inputs:** Bucket and region; AWS identity method; Metadata backend; Client authentication and exposure.
**Missing prerequisites:** [select-release](#select-release), [deployment-preflight](#deployment-preflight).
**Entry:** [ovstorage](../SKILL.md), [storage-service](../../storage-service/SKILL.md).
**Read sources in this order:**
1. S3 backend: `storage-service` + `helm/storage-backend.html#s3-backend`.
2. Storage Service Configuration: `guide` + `dev-journey/full-deployment/storage-service.html#storage-service-configuration`.
3. Storage metadata backend: `storage-service` + `helm/storage-metadata.html#storage-metadata-backend`.
**Task guidance:** [production-adapter-stack](deployment/production-adapter-stack.md).
**Deliver:** Produce the requested task result with selected versions, justified configuration and validation steps.
**Check:** Verify exact endpoint schema and credential provider; Render selected chart; inspect all images; Validate storage read/write and Discovery separately; Use PostgreSQL for Storage Service 1.2.3; its metadata reference warns CosmosDB and DynamoDB are non-functional despite retained settings/examples.
**Stop only dependent work:** If the applicable definition is inaccessible or contradictory, report the exact gap before generating unverified fields; Without an authorized service environment, prepare and validate locally; mark service-backed results blocked.

<a id="deploy-storage-azure"></a>
## Deploy Storage Service with Azure Blob

**Inputs:** Kubernetes platform; Account HTTPS endpoint (container only for a requested scoped operation); Backend identity method; Caller authentication and exposure.
**Missing prerequisites:** [select-release](#select-release), [deployment-preflight](#deployment-preflight).
**Entry:** [ovstorage](../SKILL.md), [storage-service](../../storage-service/SKILL.md).
**Read sources in this order:**
1. Azure blob backend: `storage-service` + `helm/storage-backend.html#azure-blob-backend`.
2. Federated credentials workload identity authentication: `storage-service` + `helm/storage-backend.html#federated-credentials-workload-identity-authentication`.
3. Storage Service Configuration: `guide` + `dev-journey/full-deployment/storage-service.html#storage-service-configuration`.
4. Storage metadata backend: `storage-service` + `helm/storage-metadata.html#storage-metadata-backend`.
**Task guidance:** [production-adapter-stack](deployment/production-adapter-stack.md).
**Deliver:** Produce the requested task result with selected versions, justified configuration and validation steps.
**Check:** Separate backend workload identity from caller OIDC; Use config.storage.azureBlob with the documented credentials provider; Do not invent managedIdentity fields; For key mode read storage-key-authentication before values generation; Verify tenant, client ID and token-file requirements for federated credentials; authorityHost is provider-specific and not a guessed default; Use PostgreSQL for Storage Service 1.2.3; its metadata reference warns CosmosDB and DynamoDB are non-functional despite retained settings/examples.
**Stop only dependent work:** If the applicable definition is inaccessible or contradictory, report the exact gap before generating unverified fields; Without an authorized service environment, prepare and validate locally; mark service-backed results blocked.

<a id="azure-storage-key"></a>
## Configure Azure storage-key credentials when explicitly selected

**Inputs:** Account HTTPS endpoint; Existing Secret name/data key and workload namespace.
**Missing prerequisites:** [select-release](#select-release).
**Entry:** [ovstorage](../SKILL.md), [storage-service](../../storage-service/SKILL.md).
**Read sources in this order:**
1. Azure blob backend: `storage-service` + `helm/storage-backend.html#azure-blob-backend`.
2. Storage key authentication: `storage-service` + `helm/storage-backend.html#storage-key-authentication`.
**Task guidance:** [production-adapter-stack](deployment/production-adapter-stack.md).
**Deliver:** Produce the requested task result with selected versions, justified configuration and validation steps.
**Check:** Use credentials.storageKey.storageKey; no guessed schema; Keep credentials out of chat, history and generated examples; Explain workload identity alternative without replacing explicit intent; Ask for a container/path only when the requested operation needs it; storageAccount is an optional override, not an unconditional input.
**Stop only dependent work:** If the applicable definition is inaccessible or contradictory, report the exact gap before generating unverified fields.

<a id="deploy-s3-compatible"></a>
## Configure a non-AWS S3-compatible endpoint

**Inputs:** Exact endpoint address; Bucket and region; Credential provider; Backend capabilities.
**Missing prerequisites:** [select-release](#select-release), [deployment-preflight](#deployment-preflight).
**Entry:** [ovstorage](../SKILL.md), [storage-service](../../storage-service/SKILL.md).
**Read sources in this order:**
1. S3 backend: `storage-service` + `helm/storage-backend.html#s3-backend`.
2. S3-Compatible Backends: Requirements and Gaps: `guide` + `runbooks/s3-compatibility.html#s3-compatible-backends-requirements-and-gaps`.
3. Migration guide: `storage-service` + `helm/migration.html#migration-guide`.
**Task guidance:** [production-adapter-stack](deployment/production-adapter-stack.md).
**Deliver:** Produce the requested task result with selected versions, justified configuration and validation steps.
**Check:** Verify endpoint key scheme and bucket-path addressing; Verify credential-provider constraints and supported operations; Report undocumented provider compatibility.
**Stop only dependent work:** If the applicable definition is inaccessible or contradictory, report the exact gap before generating unverified fields.

<a id="discover-services"></a>
## Register or diagnose Auto Discovery

**Inputs:** Selected Discovery chart; Service annotations and addresses; Client version; Ingress route.
**Missing prerequisites:** [select-release](#select-release).
**Entry:** [ovstorage](../SKILL.md).
**Read sources in this order:**
1. Discovery: Clients Cannot Find Services: `guide` + `runbooks/discovery.html#discovery-clients-cannot-find-services`.
2. Discovery Service Configuration: `guide` + `dev-journey/full-deployment/discovery-service.html#discovery-service-configuration`.
**Task guidance:** [discovery-service](deployment/discovery-service.md).
**Deliver:** Produce the requested task result with selected versions, justified configuration and validation steps.
**Check:** Verify operator annotations and /api/v2/services catalog; Guide static Discovery examples do not define operator values; Check client support independently of catalog reachability; Carry the selected capability, supported transport, endpoint version and path into the actual client request; do not switch to an unrelated manual URL.
**Stop only dependent work:** If the applicable definition is inaccessible or contradictory, report the exact gap before generating unverified fields.

<a id="legacy-discovery"></a>
## Maintain the legacy static Discovery chart

**Inputs:** Legacy profile and existing configuration.
**Missing prerequisites:** [select-release](#select-release).
**Entry:** [ovstorage](../SKILL.md).
**Read sources in this order:**
1. Discovery Service Configuration: `guide` + `dev-journey/full-deployment/discovery-service.html#discovery-service-configuration`.
**Task guidance:** [discovery-service](deployment/discovery-service.md).
**Deliver:** Produce the requested task result with selected versions, justified configuration and validation steps.
**Check:** Keep legacy static schema separate from Auto Discovery; Do not upgrade by replacing only chart names.
**Stop only dependent work:** If the applicable definition is inaccessible or contradictory, report the exact gap before generating unverified fields.

<a id="generate-deployment-scripts"></a>
## Prepare repeatable deployment scripts

**Inputs:** Selected tasks; Output workspace; Platform and context; Existing values and identities.
**Missing prerequisites:** [select-release](#select-release), [deployment-preflight](#deployment-preflight).
**Entry:** [ovstorage](../SKILL.md).
**Read sources in this order:**
1. Requirements: `guide` + `dev-journey/full-deployment/requirements.html#requirements`.
**Task guidance:** [script-templates](deployment/script-templates.md).
**Deliver:** Generate only requested service scripts and distinguish preparation from execution.
**Check:** Render and syntax-check generated scripts; Preserve user files and summarize failures; Execution requires user authorization and real dependencies; Compare written files with requested deliverables; requested orchestration invokes selected scripts with functional validation last.
**Stop only dependent work:** If the applicable definition is inaccessible or contradictory, report the exact gap before generating unverified fields; Without an authorized service environment, prepare and validate locally; mark service-backed results blocked.

<a id="configure-ingress"></a>
## Configure ingress, TLS and network exposure

**Inputs:** Ingress controller; DNS names; Certificate source; Internal or external exposure.
**Missing prerequisites:** [select-release](#select-release), [deployment-preflight](#deployment-preflight).
**Entry:** [ovstorage](../SKILL.md).
**Read sources in this order:**
1. Ingress Configuration: `guide` + `dev-journey/full-deployment/ingress.html#ingress-configuration`.
2. Authentication: `guide` + `dev-journey/full-deployment/authentication.html#authentication`.
3. Certificate Expiry and TLS: `guide` + `runbooks/certificates.html#certificate-expiry-and-tls`.
**Task guidance:** [production-adapter-stack](deployment/production-adapter-stack.md).
**Deliver:** Produce the requested task result with selected versions, justified configuration and validation steps.
**Check:** Verify routes and upstream ports; Require intended authentication on exposed endpoints; Do not silently disable TLS verification.
**Stop only dependent work:** If the applicable definition is inaccessible or contradictory, report the exact gap before generating unverified fields.

<a id="configure-authentication"></a>
## Configure caller authentication and service identity

**Inputs:** Identity provider; Audiences and issuers; Inbound and outbound identities; Secret references.
**Missing prerequisites:** [select-release](#select-release), [deployment-preflight](#deployment-preflight).
**Entry:** [ovstorage](../SKILL.md).
**Read sources in this order:**
1. Authentication: `guide` + `dev-journey/full-deployment/authentication.html#authentication`.
2. Authenticating with an OpenID Connect Identity Provider: `permission-service` + `authentication.html#authenticating-with-an-openid-connect-identity-provider`.
**Task guidance:** [production-adapter-stack](deployment/production-adapter-stack.md).
**Deliver:** Produce the requested task result with selected versions, justified configuration and validation steps.
**Check:** Distinguish verified JWT from jwtUnverified; Check OIDC discovery and service identity separately; Verify protected calls reject invalid credentials.
**Stop only dependent work:** If the applicable definition is inaccessible or contradictory, report the exact gap before generating unverified fields.

<a id="deploy-notifications"></a>
## Deploy RabbitMQ, Aggregation and Consumer together

**Inputs:** Broker endpoint and vhost; Credentials reference; Storage integration; Authentication and authorization.
**Missing prerequisites:** [select-release](#select-release), [deployment-preflight](#deployment-preflight).
**Entry:** [ovstorage](../SKILL.md), [event-aggregation-service](../../event-aggregation-service/SKILL.md), [event-consumer-service](../../event-consumer-service/SKILL.md).
**Read sources in this order:**
1. Notifications Services Configuration: `guide` + `dev-journey/full-deployment/notifications-services.html#notifications-services-configuration`.
2. Event Aggregation Operations: `guide` + `dev-journey/full-deployment/event-aggregation-operations.html#event-aggregation-operations`.
3. Event Consumer Operations: `guide` + `dev-journey/full-deployment/event-consumer-operations.html#event-consumer-operations`.
4. Event Consumer Dead-Letter Capture: `guide` + `dev-journey/full-deployment/event-consumer-dead-letter-capture.html#event-consumer-dead-letter-capture`.
5. Storage backend event subscriptions: `storage-service` + `helm/storage-backend-events.html#storage-backend-event-subscriptions`.
**Task guidance:** [production-adapter-stack](deployment/production-adapter-stack.md), [notifications](operations/notifications.md), [Discovery registration](deployment/discovery-service.md#install-and-register-services).
**Deliver:** Produce the requested task result with selected versions, justified configuration and validation steps.
**Check:** For operator-discovered services, prepare Service registration and selected gRPC-port annotations using the Discovery route; keep local configuration preparation separate from unavailable live registration verification; Use supported RabbitMQ 4.x quorum topology and confirmed image coordinates; Supply Consumer policyHook management URL, vhost and Secret; Validate broker, services, events and authorization separately; For untrusted callers, verify issuer-specific negative controls separately from JWT signature/audience and permissions; preserve observed acceptance failures and require a verified non-bypassable enforcement path or owner-confirmed fix.
**Stop only dependent work:** If the applicable definition is inaccessible or contradictory, report the exact gap before generating unverified fields; Without an authorized service environment, prepare and validate locally; mark service-backed results blocked.

<a id="deploy-aggregation"></a>
## Deploy or tune Event Aggregation

**Inputs:** RabbitMQ connection; Publisher identity and policy; Limits and exposure.
**Missing prerequisites:** [select-release](#select-release), [deployment-preflight](#deployment-preflight).
**Entry:** [event-aggregation-service](../../event-aggregation-service/SKILL.md), [ovstorage](../SKILL.md).
**Read sources in this order:**
1. Notifications Services Configuration: `guide` + `dev-journey/full-deployment/notifications-services.html#notifications-services-configuration`.
2. Event Aggregation Operations: `guide` + `dev-journey/full-deployment/event-aggregation-operations.html#event-aggregation-operations`.
**Task guidance:** [production-adapter-stack](deployment/production-adapter-stack.md), [notifications](operations/notifications.md).
**Deliver:** Produce the requested task result with selected versions, justified configuration and validation steps.
**Check:** Confirm backend connection and publish outcomes; Use documented limits and cross-field constraints; Validate rollout and Discovery registration; For untrusted callers, verify issuer-specific negative controls separately from JWT signature/audience and permissions; preserve observed acceptance failures and require a verified non-bypassable enforcement path or owner-confirmed fix.
**Stop only dependent work:** If the applicable definition is inaccessible or contradictory, report the exact gap before generating unverified fields; Without an authorized service environment, prepare and validate locally; mark service-backed results blocked.

<a id="deploy-consumer"></a>
## Deploy or tune Event Consumer

**Inputs:** Broker and management endpoints; Queue vhost; Policy-hook Secret; Consumer auth and permissions.
**Missing prerequisites:** [select-release](#select-release), [deployment-preflight](#deployment-preflight).
**Entry:** [event-consumer-service](../../event-consumer-service/SKILL.md), [ovstorage](../SKILL.md).
**Read sources in this order:**
1. Event Consumer Operations: `guide` + `dev-journey/full-deployment/event-consumer-operations.html#event-consumer-operations`.
2. Event Consumer Dead-Letter Capture: `guide` + `dev-journey/full-deployment/event-consumer-dead-letter-capture.html#event-consumer-dead-letter-capture`.
3. Notifications Services Configuration: `guide` + `dev-journey/full-deployment/notifications-services.html#notifications-services-configuration`.
**Task guidance:** [notifications](operations/notifications.md), [production-adapter-stack](deployment/production-adapter-stack.md).
**Deliver:** Produce the requested task result with selected versions, justified configuration and validation steps.
**Check:** Separate REST and gRPC Service ports from forwarded ports; Validate required policy hook inputs; Check rollout, stream reconnection and queue permissions; For untrusted callers, verify issuer-specific negative controls separately from JWT signature/audience and permissions; preserve observed acceptance failures and require a verified non-bypassable enforcement path or owner-confirmed fix.
**Stop only dependent work:** If the applicable definition is inaccessible or contradictory, report the exact gap before generating unverified fields; Without an authorized service environment, prepare and validate locally; mark service-backed results blocked.

<a id="recover-notification-queues"></a>
## Recover, retune or inspect durable queues and dead letters

**Inputs:** Affected queue IDs; Backlog and acknowledgements; Management authorization; Desired recovery scope.
**Missing prerequisites:** [select-release](#select-release).
**Entry:** [event-consumer-service](../../event-consumer-service/SKILL.md), [ovstorage](../SKILL.md).
**Read sources in this order:**
1. Recovery path: `guide` + `dev-journey/full-deployment/event-consumer-dead-letter-capture.html#recovery-path`.
2. Rollout sequence existing durable queues: `guide` + `dev-journey/full-deployment/event-consumer-dead-letter-capture.html#rollout-sequence-existing-durable-queues`.
3. Event Consumer Dead-Letter Capture: `guide` + `dev-journey/full-deployment/event-consumer-dead-letter-capture.html#event-consumer-dead-letter-capture`.
4. Notifications: Delayed, Missing or Duplicated: `guide` + `runbooks/notifications.html#notifications-delayed-missing-or-duplicated`.
**Task guidance:** [notifications](operations/notifications.md).
**Deliver:** Produce the requested task result with selected versions, justified configuration and validation steps.
**Check:** Drain existing work before destructive queue recreation; Verify per-message replay and original queue state; Do not promise unbounded retention or exactly-once delivery.
**Stop only dependent work:** If the applicable definition is inaccessible or contradictory, report the exact gap before generating unverified fields; Without an authorized service environment, prepare and validate locally; mark service-backed results blocked.

<a id="deploy-permissions"></a>
## Deploy Permission Service with scoped authorization

**Inputs:** Kubernetes target; OIDC principal mapping; Service identity; Config-file or Postgres mode; Initial scoped policy.
**Missing prerequisites:** [select-release](#select-release), [deployment-preflight](#deployment-preflight).
**Entry:** [permission-service](../../permission-service/SKILL.md), [ovstorage](../SKILL.md).
**Read sources in this order:**
1. Permission Service Configuration: `permission-service` + `deployment.html#permission-service-configuration`.
2. Authenticating with an OpenID Connect Identity Provider: `permission-service` + `authentication.html#authenticating-with-an-openid-connect-identity-provider`.
3. Database Configuration: `permission-service` + `database-configuration.html#database-configuration`.
4. Writing Cedar policies for Permission Service: `permission-service` + `policy-language.html#writing-cedar-policies-for-permission-service`.
5. Granting administrative permissions: `permission-service` + `deployment.html#granting-administrative-permissions`.
6. Setting up service metadata: `permission-service` + `deployment.html#setting-up-service-metadata`.
7. Permission service integration: `storage-service` + `helm/storage-permissions.html#permission-service-integration`.
**Task guidance:** [production-adapter-stack](deployment/production-adapter-stack.md).
**Deliver:** Produce the requested task result with selected versions, justified configuration and validation steps.
**Check:** Verify service metadata and authentication requirements; Use scoped seed policies and test allow plus deny; Validate selected persistence mode and rollout; Verify meta-permission action names against the actual installed contract; mutable same-version documentation is not runtime evidence.
**Stop only dependent work:** If the applicable definition is inaccessible or contradictory, report the exact gap before generating unverified fields; Without an authorized service environment, prepare and validate locally; mark service-backed results blocked.

<a id="manage-permission-policies"></a>
## Write or diagnose Permission Service policies

**Inputs:** Principal, action, resource and context; Management identity; Service metadata.
**Entry:** [permission-service](../../permission-service/SKILL.md), [ovstorage](../SKILL.md).
**Read sources in this order:**
1. Writing Cedar policies for Permission Service: `permission-service` + `policy-language.html#writing-cedar-policies-for-permission-service`.
2. How authorization requests are evaluated: `permission-service` + `policy-evaluation.html#how-authorization-requests-are-evaluated`.
3. Managing policies through the REST API: `permission-service` + `policy-management.html#managing-policies-through-the-rest-api`.
4. Diagnostics API: `permission-service` + `diagnostics.html#diagnostics-api`.
5. Service notifications: `permission-service` + `notifications.html#service-notifications`.
**Task guidance:** [permissions-api](apis/permissions-api.md), [production-adapter-stack](deployment/production-adapter-stack.md).
**Deliver:** Produce the requested task result with selected versions, justified configuration and validation steps.
**Check:** Verify source-defined ordering and conflict behavior; Distinguish evaluation API contract from service-specific policy management; Test allowed and denied outcomes.
**Stop only dependent work:** If the applicable definition is inaccessible or contradictory, report the exact gap before generating unverified fields.

<a id="use-permission-api"></a>
## Call the Permission API contract

**Inputs:** Contract version; Principal type; Action and resource.
**Entry:** [permission-service](../../permission-service/SKILL.md), [ovstorage](../SKILL.md).
**Read sources in this order:**
1. REST API: `permission-api` + `rest-api.html#rest-api`.
2. Authorization for a user principal: `permission-api` + `authorization-for-a-user-principal.html#authorization-for-a-user-principal`.
3. Authorization for a service principal: `permission-api` + `authorization-for-a-service-principal.html#authorization-for-a-service-principal`.
**Task guidance:** [permissions-api](apis/permissions-api.md).
**Deliver:** Produce the requested task result with selected versions, justified configuration and validation steps.
**Check:** Acquire 1.0.0-beta.1 definitions for exact client generation; Keep auth-check contract separate from policy-management APIs.
**Stop only dependent work:** If the applicable definition is inaccessible or contradictory, report the exact gap before generating unverified fields.

<a id="deploy-permission-ui"></a>
## Deploy the Permission Web UI

**Inputs:** Permission Service URL; UI origin; OIDC settings; User Info URL when needed.
**Missing prerequisites:** [select-release](#select-release), [deployment-preflight](#deployment-preflight).
**Entry:** [ovstorage](../SKILL.md).
**Read sources in this order:**
1. Permission Web UI: `permission-service` + `web-ui.html#permission-web-ui`.
2. Permission Service Configuration: `permission-service` + `deployment.html#permission-service-configuration`.
**Task guidance:** [production-adapter-stack](deployment/production-adapter-stack.md).
**Deliver:** Produce the requested task result with selected versions, justified configuration and validation steps.
**Check:** UI is a frontend and requires Permission Service; Validate generated config.main.json and port 8080; Verify browser authentication and policy API requests.
**Stop only dependent work:** If the applicable definition is inaccessible or contradictory, report the exact gap before generating unverified fields; Without an authorized service environment, prepare and validate locally; mark service-backed results blocked.

<a id="deploy-userinfo"></a>
## Deploy Microsoft Graph User Info

**Inputs:** Entra tenant/app; Credential or workload identity; Directory consent; Postgres host/TLS; Scope and authorization.
**Missing prerequisites:** [select-release](#select-release), [deployment-preflight](#deployment-preflight).
**Entry:** [userinfo-service](../../userinfo-service/SKILL.md), [ovstorage](../SKILL.md).
**Read sources in this order:**
1. User Info Service Configuration: `userinfo-service` + `deployment.html#user-info-service-configuration`.
2. Microsoft Entra ID Integration: `userinfo-service` + `identity-provider.html#microsoft-entra-id-integration`.
3. Database Configuration: `userinfo-service` + `database.html#database-configuration`.
4. Transport security: `userinfo-service` + `database.html#transport-security`.
5. Directory Scoping: `userinfo-service` + `directory-scoping.html#directory-scoping`.
6. Authorization with the Permission Service: `userinfo-service` + `authorization.html#authorization-with-the-permission-service`.
**Task guidance:** [userinfo-service](deployment/userinfo-service.md).
**Deliver:** Produce the requested task result with selected versions, justified configuration and validation steps.
**Check:** Validate directory consent and app identity; Verify initial sync before readiness claims; Check DB TLS and authorized plus denied lookup; Distinguish writer synchronization from independent reader refresh and temporary snapshot differences; When authorization is enabled, include the fail-closed Permission dependency and the requested identity/membership operation beyond health.
**Stop only dependent work:** If the applicable definition is inaccessible or contradictory, report the exact gap before generating unverified fields; Without an authorized service environment, prepare and validate locally; mark service-backed results blocked.

<a id="diagnose-userinfo"></a>
## Diagnose directory freshness or User Info errors

**Inputs:** Affected identities; Sync status; Directory scoping; Database health.
**Entry:** [userinfo-service](../../userinfo-service/SKILL.md), [ovstorage](../SKILL.md).
**Read sources in this order:**
1. Directory Synchronization and Data Freshness: `userinfo-service` + `directory-synchronization.html#directory-synchronization-and-data-freshness`.
2. Directory Scoping: `userinfo-service` + `directory-scoping.html#directory-scoping`.
3. Troubleshooting and Error Behavior: `userinfo-service` + `troubleshooting.html#troubleshooting-and-error-behavior`.
**Task guidance:** [userinfo-service](deployment/userinfo-service.md), [userinfo-api](apis/userinfo-api.md).
**Deliver:** Produce the requested task result with selected versions, justified configuration and validation steps.
**Check:** Distinguish sync freshness, scoped directory visibility and authorization; Do not substitute Graph permission changes without evidence.
**Stop only dependent work:** If the applicable definition is inaccessible or contradictory, report the exact gap before generating unverified fields.

<a id="use-userinfo-api"></a>
## Call User Info REST or gRPC

**Inputs:** Base URL; Principal and auth; Pagination needs; REST or gRPC transport.
**Entry:** [userinfo-service](../../userinfo-service/SKILL.md), [ovstorage](../SKILL.md).
**Read sources in this order:**
1. REST API: `userinfo-api` + `rest-api.html#rest-api`.
2. gRPC Specification: `userinfo-api` + `grpc.html#grpc-specification`.
3. Authentication and Authorization: `userinfo-api` + `authentication-and-authorization.html#authentication-and-authorization`.
**Task guidance:** [userinfo-api](apis/userinfo-api.md).
**Deliver:** Produce the requested task result with selected versions, justified configuration and validation steps.
**Check:** Verify /api/v1alpha routes and transport ports; Preserve pagination and permission checks; Explain the provider-agnostic contract and the read-only Graph implementation; replica synchronization is not a directory-write API.
**Stop only dependent work:** If the applicable definition is inaccessible or contradictory, report the exact gap before generating unverified fields.

<a id="deploy-navigator"></a>
## Deploy Storage Navigator

**Inputs:** Storage and Discovery URLs; UI origin; OIDC and CORS.
**Missing prerequisites:** [select-release](#select-release), [deployment-preflight](#deployment-preflight).
**Entry:** [ovstorage](../SKILL.md).
**Read sources in this order:**
1. Storage Navigator Configuration: `guide` + `dev-journey/full-deployment/storage-navigator.html#storage-navigator-configuration`.
2. Authentication: `guide` + `dev-journey/full-deployment/authentication.html#authentication`.
**Task guidance:** [production-adapter-stack](deployment/production-adapter-stack.md).
**Deliver:** Produce the requested task result with selected versions, justified configuration and validation steps.
**Check:** Validate browser CORS and OIDC; Confirm configured public routes point to selected services.
**Stop only dependent work:** If the applicable definition is inaccessible or contradictory, report the exact gap before generating unverified fields; Without an authorized service environment, prepare and validate locally; mark service-backed results blocked.

<a id="deploy-live-edit"></a>
## Deploy collaborative Live Edit

**Inputs:** Managed or self-hosted backing-store topology/endpoints; Existing protected authentication references and TLS trust; Durability choice; Caller auth; Storage integration; Limits.
**Missing prerequisites:** [select-release](#select-release), [deployment-preflight](#deployment-preflight).
**Entry:** [ovstorage](../SKILL.md).
**Read sources in this order:**
1. Live Edit Service configuration: `guide` + `dev-journey/full-deployment/live-edit-service.html#live-edit-service-configuration`.
2. Live Edit backing store: `guide` + `dev-journey/full-deployment/live-edit-backing-store.html#live-edit-backing-store`.
3. Live Edit operations: `guide` + `dev-journey/full-deployment/live-edit-operations.html#live-edit-operations`.
4. Known Issues and Troubleshooting: `guide` + `knownissues.html#known-issues-and-troubleshooting`.
**Task guidance:** [live-edit-service](deployment/live-edit-service.md).
**Deliver:** Produce the requested task result with selected versions, justified configuration and validation steps.
**Check:** Verify capacity and coupled settings; Validate two clients, backing-store interruption and recovery when environment exists; Read-only access and revoked live streams have documented limitations.
**Stop only dependent work:** If the applicable definition is inaccessible or contradictory, report the exact gap before generating unverified fields; Without an authorized service environment, prepare and validate locally; mark service-backed results blocked.

<a id="develop-live-edit"></a>
## Implement Live Edit sessions and client lifecycle

**Inputs:** Client/runtime version; Session identity; Layer addressing; Auth context.
**Missing prerequisites:** [select-release](#select-release).
**Entry:** [ovstorage](../SKILL.md).
**Read sources in this order:**
1. Live Edit Service configuration: `guide` + `dev-journey/full-deployment/live-edit-service.html#live-edit-service-configuration`.
2. Live Edit operations: `guide` + `dev-journey/full-deployment/live-edit-operations.html#live-edit-operations`.
3. Known Issues and Troubleshooting: `guide` + `knownissues.html#known-issues-and-troubleshooting`.
**Task guidance:** [live-edit-api](apis/live-edit-api.md), [live-edit](operations/live-edit.md).
**Deliver:** Produce the requested task result with selected versions, justified configuration and validation steps.
**Check:** Keep session/subscription handles alive; Distinguish capacity waiting from refusal; Test collaboration and stale state after recovery; report unavailable runtime.
**Stop only dependent work:** If the applicable definition is inaccessible or contradictory, report the exact gap before generating unverified fields.

<a id="deploy-thumbnails"></a>
## Deploy Thumbnail orchestrator and workers

**Inputs:** Storage, notifications and auth endpoints; Service identity; Prefixes; Absolute destination template; Worker image access.
**Missing prerequisites:** [select-release](#select-release), [deployment-preflight](#deployment-preflight).
**Entry:** [ovstorage](../SKILL.md).
**Read sources in this order:**
1. Thumbnail Service Configuration: `thumbnail` + `deployment.html#thumbnail-service-configuration`.
2. Environment configuration reference: `thumbnail` + `configuration.html#environment-configuration-reference`.
3. Authenticating with an OpenID Connect Identity Provider: `thumbnail` + `authentication.html#authenticating-with-an-openid-connect-identity-provider`.
4. Thumbnail destination path template: `thumbnail` + `destination-path-template.html#thumbnail-destination-path-template`.
5. Thumbnail generation worker: `thumbnail` + `generation-pipeline.html#thumbnail-generation-worker`.
**Task guidance:** [thumbnail-service](deployment/thumbnail-service.md).
**Deliver:** Produce the requested task result with selected versions, justified configuration and validation steps.
**Check:** Validate recursion prevention and both queue acknowledgement domains; Verify thumbnail-task-worker access separately from orchestrator; Render required values; exercise generation only with actual services; When worker recovery is requested, prepare an owned disposable interruption/recovery check with retained task identity and a concrete expected result; do not claim it was executed.
**Stop only dependent work:** If the applicable definition is inaccessible or contradictory, report the exact gap before generating unverified fields; Without an authorized service environment, prepare and validate locally; mark service-backed results blocked.

<a id="diagnose-thumbnails"></a>
## Diagnose thumbnail queues, workers and associations

**Inputs:** Source object and version; Queue IDs; Worker and orchestrator health; Destination template.
**Missing prerequisites:** [select-release](#select-release).
**Entry:** [ovstorage](../SKILL.md).
**Read sources in this order:**
1. Troubleshooting: `thumbnail` + `troubleshooting.html#troubleshooting`.
2. Storage event consumption: `thumbnail` + `event-consumption.html#storage-event-consumption`.
3. Thumbnail generation worker: `thumbnail` + `generation-pipeline.html#thumbnail-generation-worker`.
4. Association metadata and queries: `thumbnail` + `associations.html#association-metadata-and-queries`.
5. Conformance and smoke tests: `thumbnail` + `conformance-and-smoke-tests.html#conformance-and-smoke-tests`.
6. Service notifications: `thumbnail` + `notifications.html#service-notifications`.
**Task guidance:** [thumbnail-service](deployment/thumbnail-service.md).
**Deliver:** Produce the requested task result with selected versions, justified configuration and validation steps.
**Check:** Trace storage event through generation to association; Distinguish retryable failure from budget rejection; Validate permission-filtered results without claiming runtime evidence.
**Stop only dependent work:** If the applicable definition is inaccessible or contradictory, report the exact gap before generating unverified fields.

<a id="migrate-nucleus"></a>
## Migrate Nucleus data and permissions

**Inputs:** Source DB/export; Target services and inventory; Identity mapping; Host directories; Cutover plan.
**Missing prerequisites:** [select-release](#select-release).
**Entry:** [ovstorage](../SKILL.md).
**Read sources in this order:**
1. Migrating from Nucleus: `guide` + `dev-journey/migration.html#migrating-from-nucleus`.
2. Permission Service Configuration: `permission-service` + `deployment.html#permission-service-configuration`.
**Task guidance:** [migration](operations/migration.md).
**Deliver:** Produce the requested task result with selected versions, justified configuration and validation steps.
**Check:** Verify exact migration-tool image and CLI; Separate scan/upload/scrub and destructive actions; Validate content and permissions before cutover.
**Stop only dependent work:** If the applicable definition is inaccessible or contradictory, report the exact gap before generating unverified fields; Without an authorized service environment, prepare and validate locally; mark service-backed results blocked.

<a id="integration-validation"></a>
## Run interaction tests and service smoke checks

**Inputs:** Disposable test scope; Service URLs; Identities and permissions; Exact test chart.
**Missing prerequisites:** [select-release](#select-release), [deployment-preflight](#deployment-preflight).
**Entry:** [ovstorage](../SKILL.md).
**Read sources in this order:**
1. Integration Tests Configuration: `guide` + `dev-journey/full-deployment/integration-tests.html#integration-tests-configuration`.
2. Kit Testing: `guide` + `dev-journey/full-deployment/kit-testing.html#kit-testing`.
**Task guidance:** [integration-tests](operations/integration-tests.md).
**Deliver:** Produce the requested task result with selected versions, justified configuration and validation steps.
**Check:** Integration tests complement direct service checks; Delete only test releases by default, never shared namespace; Distinguish chart rendering from executed service tests.
**Stop only dependent work:** If the applicable definition is inaccessible or contradictory, report the exact gap before generating unverified fields; Without an authorized service environment, prepare and validate locally; mark service-backed results blocked.

<a id="use-storage-api"></a>
## Implement Storage API file and folder operations

**Inputs:** Contract version; Capability response; Resource address and identity; Caller auth.
**Entry:** [storage-protos](../../storage-protos/SKILL.md), [ovstorage](../SKILL.md).
**Read sources in this order:**
1. Storage API Introduction: `storage-api` + `user_manual.html#storage-api-introduction`.
2. Client examples: `storage-api` + `client_example_include.html#client-examples`.
**Task guidance:** [storage-api](apis/storage-api.md).
**Deliver:** Produce the requested task result with selected versions, justified configuration and validation steps.
**Check:** Acquire beta.4 contract despite beta.3 HTML; Choose /v1beta or advertised extension /v1alpha routes; Compute encoded body bytes and respect upload response trust boundary.
**Stop only dependent work:** If the applicable definition is inaccessible or contradictory, report the exact gap before generating unverified fields.

<a id="develop-storage-adapter"></a>
## Implement a custom storage backend adapter

**Inputs:** Backend semantics; Selected contract; Path boundary; Auth model.
**Entry:** [storage-protos](../../storage-protos/SKILL.md), [ovstorage](../SKILL.md).
**Read sources in this order:**
1. Custom Adapter Development: `guide` + `dev-journey/custom-adapter/custom-adapter-development.html#custom-adapter-development`.
2. Service examples: `storage-api` + `service_example_include.html#service-examples`.
3. Omniverse Storage API conformance tests: `storage-api` + `conformance_tests_include.html#omniverse-storage-api-conformance-tests`.
**Task guidance:** [custom-storage-adapter](development/custom-storage-adapter.md).
**Deliver:** Produce the requested task result with selected versions, justified configuration and validation steps.
**Check:** Confine decoded paths and reject escaping symlinks; Validate port and route differences between examples; Confirm available conformance suite before claiming pass.
**Stop only dependent work:** If the applicable definition is inaccessible or contradictory, report the exact gap before generating unverified fields.

<a id="publish-notifications"></a>
## Publish custom notification events

**Inputs:** Exact event contract; Resource identity; Publisher authorization; Payload bytes.
**Entry:** [notification-protos](../../notification-protos/SKILL.md), [event-aggregation-service](../../event-aggregation-service/SKILL.md), [ovstorage](../SKILL.md).
**Read sources in this order:**
1. API Reference: `notification-api` + `api-reference.html#api-reference`.
2. Publishing Events: `notification-api` + `publishing-events.html#publishing-events`.
3. Permissions & Authorization: `notification-api` + `permissions.html#permissions-authorization`.
**Task guidance:** [notifications-api](apis/notifications-api.md), [custom-notifications-adapter](development/custom-notifications-adapter.md).
**Deliver:** Produce the requested task result with selected versions, justified configuration and validation steps.
**Check:** Acquire beta.3 resource; beta.2 HTML is only navigation aid; Verify event names, prefixes and payload schema; Handle partial publish outcomes.
**Stop only dependent work:** If the applicable definition is inaccessible or contradictory, report the exact gap before generating unverified fields.

<a id="consume-notifications"></a>
## Consume durable or transient notification streams

**Inputs:** Selected contract; Queue lifetime; Resource filters; Auth and recovery requirements.
**Entry:** [notification-protos](../../notification-protos/SKILL.md), [event-consumer-service](../../event-consumer-service/SKILL.md), [ovstorage](../SKILL.md).
**Read sources in this order:**
1. API Reference: `notification-api` + `api-reference.html#api-reference`.
2. Consuming Events: `notification-api` + `consuming-events.html#consuming-events`.
3. Permissions & Authorization: `notification-api` + `permissions.html#permissions-authorization`.
**Task guidance:** [notifications-api](apis/notifications-api.md), [notifications](operations/notifications.md).
**Deliver:** Produce the requested task result with selected versions, justified configuration and validation steps.
**Check:** Acquire beta.3 contract; Separate durable ACK lifecycle from transient delivery; Reconnect and validate authorization.
**Stop only dependent work:** If the applicable definition is inaccessible or contradictory, report the exact gap before generating unverified fields.

<a id="develop-permission-adapter"></a>
## Implement a custom permission adapter

**Inputs:** Permission API contract; Identity mapping; Policy engine.
**Entry:** [permission-service](../../permission-service/SKILL.md), [ovstorage](../SKILL.md).
**Read sources in this order:**
1. REST API: `permission-api` + `rest-api.html#rest-api`.
2. Authorization for a user principal: `permission-api` + `authorization-for-a-user-principal.html#authorization-for-a-user-principal`.
3. Authorization for a service principal: `permission-api` + `authorization-for-a-service-principal.html#authorization-for-a-service-principal`.
**Task guidance:** [custom-permissions-adapter](development/custom-permissions-adapter.md).
**Deliver:** Produce the requested task result with selected versions, justified configuration and validation steps.
**Check:** Acquire released protocol definitions instead of copying proprietary source; Test decision ordering and principal validation.
**Stop only dependent work:** If the applicable definition is inaccessible or contradictory, report the exact gap before generating unverified fields.

<a id="client-library"></a>
## Select the Client Library runtime, provider and language route

**Inputs:** Actual Kit and Client Library versions; Provider URL; Credential callback; Sync or async caller.
**Entry:** [omni-client-library](../../omni-client-library/SKILL.md), [ovstorage](../SKILL.md).
**Read sources in this order:**
1. Omnistorage: `client-library` + `index.html#omnistorage`.
2. Kit Testing: `guide` + `dev-journey/full-deployment/kit-testing.html#kit-testing`.
**Task guidance:** [configuration](../../omni-client-library/references/configuration.md), [runtime-behavior](../../omni-client-library/references/runtime-behavior.md).
**Deliver:** Establish the exact SDK/runtime and provider, then choose client-python, client-c or client-auth as required.
**Check:** Examples target 2.74; documentation manifest baseline remains 2.72; Retain registration lifetimes and exact-origin credential callbacks; Avoid blocking Kit UI loop; never shut down host-owned client.
**Stop only dependent work:** If the target is 2.74 and its required declaration cannot be verified from shipped SDK headers/stubs or runtime, identify the exact missing declaration; do not substitute 2.72 behavior; If the applicable definition is inaccessible or contradictory, report the exact gap before generating unverified fields.

<a id="client-python"></a>
## Implement Client Library Python operations and async ownership

**Inputs:** Exact loaded Client Library version; Kit or standalone process; Operation and provider URL; Existing event loop and auth.
**Entry:** [omni-client-library](../../omni-client-library/SKILL.md), [ovstorage](../SKILL.md).
**Read sources in this order:**
1. Omni client: `client-library` + `docs/python.html#omni-client`.
**Task guidance:** [python-api](../../omni-client-library/references/python-api.md), [runtime-behavior](../../omni-client-library/references/runtime-behavior.md).
**Deliver:** Produce the Python operation and lifecycle handling for the verified target SDK.
**Check:** Use the requested SDK version; packaged examples target 2.74; Verify 2.74 signatures against shipped stubs/runtime rather than 2.72 HTML; Retain requests and registration objects through dependent operations; Validate result/error handling without blocking the Kit event loop.
**Stop only dependent work:** If the target is 2.74 and its required declaration cannot be verified from shipped SDK headers/stubs or runtime, identify the exact missing declaration; do not substitute 2.72 behavior; If the applicable definition is inaccessible or contradictory, report the exact gap before generating unverified fields.

<a id="client-c"></a>
## Implement Client Library C or C++ operations and ownership

**Inputs:** Exact headers and linked runtime version; Provider URL; Operation; Callback and object lifetimes.
**Entry:** [omni-client-library](../../omni-client-library/SKILL.md), [ovstorage](../SKILL.md).
**Read sources in this order:**
1. Omniverse client library api: `client-library` + `api/client_library_api.html#omniverse-client-library-api`.
2. Group__content: `client-library` + `api/group__content.html#group__content`.
**Task guidance:** [c-api](../../omni-client-library/references/c-api.md), [runtime-behavior](../../omni-client-library/references/runtime-behavior.md).
**Deliver:** Produce the requested C/C++ operation using the target SDK declarations.
**Check:** Name the exact public C API and Content sections as the 2.72.0 baseline, separately from the required target 2.74 headers and linked runtime; Verify exact C declarations and ownership against target OmniClient.h; Public 2.72 C API pages do not certify 2.74-only calls; Keep callback user data and request lifetimes valid; Check results and release SDK-owned resources correctly.
**Stop only dependent work:** If the target is 2.74 and its required declaration cannot be verified from shipped SDK headers/stubs or runtime, identify the exact missing declaration; do not substitute 2.72 behavior; If the applicable definition is inaccessible or contradictory, report the exact gap before generating unverified fields.

<a id="client-auth"></a>
## Configure Client Library authentication and Discovery registration

**Inputs:** Loaded Client Library version; Nucleus or OmniStorage provider; Exact allowed origin; Interactive or unattended identity.
**Entry:** [omni-client-library](../../omni-client-library/SKILL.md), [ovstorage](../SKILL.md).
**Read sources in this order:**
1. Authentication: `client-library` + `index.html#authentication`.
2. Group__auth: `client-library` + `api/group__auth.html#group__auth`.
**Task guidance:** [configuration](../../omni-client-library/references/configuration.md).
**Deliver:** Implement the selected provider authentication path without forwarding credentials to unrelated origins.
**Check:** Use exact-origin credential callbacks and keep their registrations alive; Do not confuse auth_handle, Registration, Request and StorageRegistration; Device flow remains interactive; verify target-specific Discovery behavior; Use shipped 2.74 stubs/headers when 2.74 is selected; 2.72 HTML is not signature evidence; Select client-python or client-c for language-specific callback declarations and ownership; do not load both languages by default.
**Stop only dependent work:** If the target is 2.74 and its required declaration cannot be verified from shipped SDK headers/stubs or runtime, identify the exact missing declaration; do not substitute 2.72 behavior; If the applicable definition is inaccessible or contradictory, report the exact gap before generating unverified fields.

<a id="storage-tuning"></a>
## Configure Storage metadata, caching, limits and remapping

**Inputs:** Workload and consistency requirements; Backend type; Cache topology; Measured bottleneck.
**Entry:** [storage-service](../../storage-service/SKILL.md), [ovstorage](../SKILL.md).
**Read sources in this order:**
1. Storage metadata backend: `storage-service` + `helm/storage-metadata.html#storage-metadata-backend`.
2. Storage response caching: `storage-service` + `helm/storage-backend-caching.html#storage-response-caching`.
3. URL remapper: `storage-service` + `helm/url-remapper.html#url-remapper`.
4. Request throttling: `storage-service` + `helm/request-throttling.html#request-throttling`.
**Task guidance:** [scalability](operations/scalability.md).
**Deliver:** Produce the requested task result with selected versions, justified configuration and validation steps.
**Check:** Validate selected schema and coupled bounds; Check invalidation across replicas and direct backend writes; Measure before claiming throughput; Use PostgreSQL for Storage Service 1.2.3; its metadata reference warns CosmosDB and DynamoDB are non-functional despite retained settings/examples.
**Stop only dependent work:** If the applicable definition is inaccessible or contradictory, report the exact gap before generating unverified fields.

<a id="storage-egress"></a>
## Configure Storage outbound proxies and connectivity

**Inputs:** Actual backend destinations and required internal bypass destinations; Proxy endpoint and protected authentication reference; TLS trust and affected network paths.
**Entry:** [storage-service](../../storage-service/SKILL.md), [ovstorage](../SKILL.md).
**Read sources in this order:**
1. Contour HTTP Proxy: `storage-service` + `helm/http-proxy.html#contour-http-proxy`.
2. Loss of Connectivity: Backend and Egress: `guide` + `runbooks/connectivity.html#loss-of-connectivity-backend-and-egress`.
**Task guidance:** [runbooks](operations/runbooks.md).
**Deliver:** Produce the requested task result with selected versions, justified configuration and validation steps.
**Check:** Distinguish service outbound proxy, incoming API reverse proxy and client object transfers; prepare separate checks for affected paths; Verify supported proxy settings and NO_PROXY scope before emitting variables; request actual destinations and bypass requirements; Keep destination/proxy TLS verification and protected authentication; unavailable parameter definitions block only dependent configuration.
**Stop only dependent work:** If the applicable definition is inaccessible or contradictory, report the exact gap before generating unverified fields.

<a id="operations-triage"></a>
## Triage storage, database and service incidents

**Inputs:** Symptoms and timestamps; Affected services; Versions; Authorized observations.
**Entry:** [ovstorage](../SKILL.md).
**Read sources in this order:**
1. First Response: Triage: `guide` + `runbooks/triage.html#first-response-triage`.
2. Read Path: Failures and Slow Reads: `guide` + `runbooks/read-path.html#read-path-failures-and-slow-reads`.
3. Database Connectivity Loss: `guide` + `runbooks/databases.html#database-connectivity-loss`.
**Task guidance:** [runbooks](operations/runbooks.md).
**Deliver:** Produce the requested task result with selected versions, justified configuration and validation steps.
**Check:** Read observed errors before changing settings; Separate diagnosis from authorized remediation; Preserve evidence and service data.
**Stop only dependent work:** If the applicable definition is inaccessible or contradictory, report the exact gap before generating unverified fields.

<a id="rotate-credentials"></a>
## Rotate service secrets or certificates

**Inputs:** Affected identity or certificate; Rotation mechanism; Overlap and rollback plan.
**Entry:** [ovstorage](../SKILL.md).
**Read sources in this order:**
1. Secret Rotation and Credential Expiry: `guide` + `runbooks/secrets.html#secret-rotation-and-credential-expiry`.
2. Certificate Expiry and TLS: `guide` + `runbooks/certificates.html#certificate-expiry-and-tls`.
**Task guidance:** [runbooks](operations/runbooks.md).
**Deliver:** Produce the requested task result with selected versions, justified configuration and validation steps.
**Check:** Validate new credential before retiring old one; Check rollout or reload behavior against selected service docs; Keep credential values local.
**Stop only dependent work:** If the applicable definition is inaccessible or contradictory, report the exact gap before generating unverified fields.

<a id="upgrade-rollback"></a>
## Upgrade or recover a selected deployment

**Inputs:** Current and target versions; Persistent data; Backup and compatibility evidence.
**Missing prerequisites:** [select-release](#select-release).
**Entry:** [ovstorage](../SKILL.md).
**Read sources in this order:**
1. Upgrade, Rollback and Recovery: `guide` + `runbooks/upgrade-rollback.html#upgrade-rollback-and-recovery`.
2. Migration guide: `storage-service` + `helm/migration.html#migration-guide`.
3. Known Issues and Troubleshooting: `guide` + `knownissues.html#known-issues-and-troubleshooting`.
**Task guidance:** [runbooks](operations/runbooks.md).
**Deliver:** Produce the requested task result with selected versions, justified configuration and validation steps.
**Check:** Validate migrations and backup restoration; Do not equate Helm rollback with database rollback; Report undocumented compatibility.
**Stop only dependent work:** If the applicable definition is inaccessible or contradictory, report the exact gap before generating unverified fields; Without an authorized service environment, prepare and validate locally; mark service-backed results blocked.

<a id="monitor-scale"></a>
## Instrument and size the deployed stack

**Inputs:** Workload; Telemetry endpoints; Current limits and resources.
**Entry:** [ovstorage](../SKILL.md).
**Read sources in this order:**
1. Metrics: `storage-service` + `helm/observability.html#metrics`.
2. Logging: `storage-service` + `helm/observability.html#logging`.
3. Observability (Metrics, Traces, Logs): `guide` + `dev-journey/full-deployment/observability.html#observability-metrics-traces-logs`.
4. Scalability: `guide` + `dev-journey/full-deployment/scalability.html#scalability`.
**Task guidance:** [monitoring](operations/monitoring.md), [scalability](operations/scalability.md).
**Deliver:** Produce the requested task result with selected versions, justified configuration and validation steps.
**Check:** Separate actual measurements from sizing examples; Verify exact service metrics and chart options; For Storage Service distinguish observability.metrics.enabled for OTLP export from service.metrics.enabled for Prometheus exposure; verify defaults and OTLP precedence when both are enabled.
**Stop only dependent work:** If the applicable definition is inaccessible or contradictory, report the exact gap before generating unverified fields; Without an authorized service environment, prepare and validate locally; mark service-backed results blocked.

<a id="companion-utilities"></a>
## Select cache and package companion utilities

**Inputs:** Workload and platform; Kit version; Required cache semantics.
**Entry:** [ovstorage](../SKILL.md).
**Read sources in this order:**
1. Additional Utilities: `guide` + `additional-utilities.html#additional-utilities`.
**Task guidance:** [additional-utilities](additional-utilities.md).
**Deliver:** Produce the requested task result with selected versions, justified configuration and validation steps.
**Check:** Separate chart and image numbering; Optional companion skills may be unavailable; Verify utility-specific platform scope.
**Stop only dependent work:** If the applicable definition is inaccessible or contradictory, report the exact gap before generating unverified fields.

<a id="known-issues"></a>
## Assess documented limitations and runtime evidence

**Inputs:** Exact versions; Observed output; Relevant workflow.
**Entry:** [ovstorage](../SKILL.md).
**Read sources in this order:**
1. Known Issues and Troubleshooting: `guide` + `knownissues.html#known-issues-and-troubleshooting`.
**Task guidance:** [known-issues](operations/known-issues.md).
**Deliver:** Produce the requested task result with selected versions, justified configuration and validation steps.
**Check:** Separate documented limitation from runtime reproduction; No 1.3.x compatibility row means compatibility is unverified; Report contradictions rather than choosing a convenient example.
**Stop only dependent work:** If the applicable definition is inaccessible or contradictory, report the exact gap before generating unverified fields.


