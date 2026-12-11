# Integration Tests — Reference

> Applies to `storage-api-integration-tests` chart **1.0.23**. Verify values against the
> chart you actually fetched — fields change between releases.

## Overview

The `storage-api-integration-tests` Helm chart runs a Kubernetes Job that validates
interactions between deployed Storage APIs services:

- **Storage + Permissions** — verifies permission enforcement on storage operations,
  on both allow paths and deny paths
- **Storage + Notifications** — verifies that storage events trigger notifications
- **Notifications standalone** — verifies event aggregation and event consumer services

For marker-selection questions, give the complete set for the selected image:
**1.0.23** supports `rest`, `grpc`, `storage_and_permission`,
`storage_and_notification`, `storage_and_thumbnail`, `live_edit`, `permit` and
`forbid`. Explain that `forbid` is deselected with `setupPolicies: false`; selecting
one interaction does not establish coverage of the others. The suite complements
direct service checks. For notifications, subscribe first, trigger a disposable
object write/publish in a second terminal, then correlate receipt with that event;
a completed integration Job alone does not demonstrate this client path.

### Repairing an installed 1.0.18 configuration

For `-m storage` producing zero tests, inspect the installed image's `pytest.ini`
and collection output. Bare `storage` and `notification` are not the interaction
markers. The released NGC **1.0.18** image inspected at digest
`sha256:fddd63931ed935b2237b9746f628c0e362f93faa9ba9bc9aaa900d7b829b7332`
registers `rest`, `grpc`, `storage_and_permission`, `storage_and_notification`,
`storage_and_thumbnail` and `live_edit`. Earlier guidance assuming only four
markers in 1.0.18 is incomplete for this image. Explicitly ask the operator to
check the running image digest and marker collection before changing the selector;
do not stop at saying that this evidence was not supplied. the **1.0.23** list above additionally includes `permit`
and `forbid` and its policy-mode behavior.

The acquired 1.0.18 chart already uses top-level `serviceIdentity.clientCredentials`
or `serviceIdentity.accessTokenFile`; `job.useTokenSecrets` is obsolete and does
not select either. The credentials mode references an existing Secret through
`clientSecretRef`; token-file mode uses the workload-identity provisioner. Configure
image selection with `image.repository` and `image.tag`, not nonexistent `job.image`.
Fix the selected installed version first; proposing 1.0.23 does not repair or prove
coverage on 1.0.18. Preserve exit status and collection/deselection counts.

### How it works

- Tests run inside a Kubernetes Job. **Completed** means the selected Job finished;
  retain the test process exit status and selected, executed, passed, failed, skipped
  and deselected counts from the actual run. A successful log command or an empty
  test selection does not prove the intended checks passed. Report any counts the
  runner does not expose as unavailable, rather than inferring them.
- A **preflight phase** runs first: it validates that required Helm values are set and that
  service endpoints (from Discovery or manual config) are reachable.
- Tests exercise both **gRPC** and **REST** APIs. Assertions cover status codes, response
  structure, and field values.
- A typical run completes in well under a minute.

**Reading the result.** The run ends with a summary block. A healthy run looks like:

```
Discovered Services: Storage (gRPC,REST), Permission (gRPC,REST),
                     Event Consumer (gRPC,REST), Event Aggregation (gRPC,REST)
Deselected 13 tests due to unavailable services
TEST SUMMARY  Total tests run: 44   Passed: 44   OVERALL STATUS: PASSED
```

Check three things: the **Discovered Services** line lists every service you expect, the
**deselected** count is what you expect, and **OVERALL STATUS** is `PASSED`.

**Deselection.** Tests are deselected when the service they exercise is unavailable — not
registered in Discovery, or not configured under `manualEndpoints`. **A non-zero deselected
count is normal**, even when every service you deployed was discovered: the suite also
covers services that may not be part of your deployment at all, and those tests are skipped
rather than failed. Compare the count between runs on the same cluster — a sudden increase
means something stopped being discovered. Treat the **Discovered Services** line, not the
deselected count, as the signal for whether your endpoints are configured correctly.

> **The suite writes to real storage.** Tests create and modify objects under
> `job.storageApiResourceBase` (e.g. `<base>/test/test-<id>/file-<id>`) and do not remove
> everything they create. Point `storageApiResourceBase` at a path you are willing to have
> written to — a dedicated prefix such as `<container>/.tests/`, never a production data
> path. Repeated runs accumulate artifacts there.

> **The Job is installed as a Helm hook.** It carries
> `helm.sh/hook: post-install,post-upgrade` and
> `helm.sh/hook-delete-policy: before-hook-creation,hook-succeeded`.
> Three consequences:
> 1. The Job runs on `helm install` **and** on every `helm upgrade` of this release.
> 2. `helm upgrade --install` **blocks until the Job finishes** — the hook runs
>    synchronously, so your shell is held for the duration of the test run.
> 3. **A successful Job is deleted as soon as it succeeds.** Collect logs from a passing
>    run promptly, or you will find no pod to read. Failed Jobs are retained for debugging.

> ### ⚠ `job.name` does not come from the release name — check it before installing
>
> The Job object is named by **`job.name`**, which defaults to
> `storage-api-integration-tests` regardless of what you call the Helm release. Two
> releases in the same namespace therefore produce a Job with the *same name* by default.
>
> Combined with the `before-hook-creation` delete policy above, this is destructive:
> installing or upgrading a second release **deletes the first release's Job before
> creating its own**. Choosing a distinct release name is *not* enough to stay isolated.
>
> If any other release of this chart already exists in the target namespace, set a distinct
> Job name:
>
> ```yaml
> job:
>   name: my-integration-tests   # must be unique within the namespace
> ```
>
> Check first:
> ```bash
> helm list -n <your-namespace> | grep storage-api-integration-tests
> kubectl get jobs -n <your-namespace>
> ```
>
> Note that `serviceAccount.name` defaults to `job.name` — see the ServiceAccount notes
> under Authentication before changing it on an authenticated cluster.

---

## Helm Chart

| Field | Value |
|-------|-------|
| Chart name | `storage-api-integration-tests` |
| NGC URL | `https://helm.ngc.nvidia.com/nvidia/omniverse/charts/storage-api-integration-tests-1.0.23.tgz` |
| Chart version | `1.0.23` |
| Image | `nvcr.io/nvidia/omniverse/integration-tests` |
| Image tag | `1.0.23` (baked into `image.tag` by the publish pipeline) |

> The coordinates above are the public NGC ones. If you consume the chart and image from a
> mirror or a private registry, override `image.repository` and set `image.pullSecrets` to
> the pull secret that exists in your namespace — `ngcpull-secret` throughout this document
> is only an example name.

### Fetch and unpack

Use a locally provisioned, owner-readable NGC netrc file outside the repository. Set `NGC_NETRC_FILE` to its path; its machine entry must be exactly `helm.ngc.nvidia.com`. Keep the API key in that protected file, never in shell arguments, chat or logs. Downloads require HTTPS and do not follow redirects.

```bash
# pull the chart from NGC
curl -q --fail --show-error --proto '=https' \
  --netrc-file "${NGC_NETRC_FILE:?Path to protected NGC netrc file}" \
  --output "storage-api-integration-tests-1.0.23.tgz" "https://helm.ngc.nvidia.com/nvidia/omniverse/charts/storage-api-integration-tests-1.0.23.tgz"

# unpack and enter the chart directory
tar -xvf storage-api-integration-tests-1.0.23.tgz
cd storage-api-integration-tests
```

---

## Values.yaml

### Minimal required values

```yaml
image:
  repository: nvcr.io/nvidia/omniverse/integration-tests
  pullSecrets:
    - name: ngcpull-secret

job:
  storageApiResourceBase: "https://storage.example.com/bucket"   # S3 bucket URL or Azure Blob container
  discoveryServiceEndpoint: "http://discovery-service:8080"
```

> **Image fields are top-level, not under `job`.** The image is configured via
> `image.repository`, `image.tag`, `image.pullPolicy`, and `image.pullSecrets`.
> There is no `job.image` field.

`image.tag` defaults to the chart's `appVersion`, which the publish pipeline sets to the
release version. Leave it empty unless you are pinning a different build.

### Endpoint modes

You must choose one of two modes for telling the tests where services live.

The HTTP and plaintext gRPC addresses below are **isolated tokenless fixture examples**. Before enabling either credential mode, replace every credential-bearing route with verified HTTPS/TLS, or use independently verified encrypted transport that protects the entire token path. Check the test runner's supported gRPC TLS configuration at its exact version; changing a URL scheme alone does not prove encryption. Do not send access tokens over these plaintext examples, and do not disable certificate verification to make a test pass. Discovery reachability does not establish transport protection for the endpoints it returns.

#### Option 1 — Discovery-based (default)

Set `job.discoveryServiceEndpoint` to the Discovery **base URL**. The chart appends
`/api/v1/services` itself — do not include that path yourself or the tests will request
a doubled path.

```yaml
job:
  discoveryServiceEndpoint: "http://discovery-service:8080"
```

#### Option 2 — Manual endpoints

Leave `discoveryServiceEndpoint` empty (or omit it) and set individual endpoints under
`job.manualEndpoints`. Only set the services you want to test; leave others empty or omit
them and those tests are deselected.

```yaml
job:
  discoveryServiceEndpoint: ""
  manualEndpoints:
    grpcStorage: "storage-service:8011"
    httpStorage: "http://storage-service:8012"
    grpcPermission: "permission-service:3010"
    httpPermission: "http://permission-service:3000"
    grpcNotificationConsumer: "event-consumer-service:50051"
    httpNotificationConsumer: "http://event-consumer-service:8000"
    grpcNotificationAggregation: "event-aggregation-service:50051"
    httpNotificationAggregation: "http://event-aggregation-service:8000"
```

These are the default service ports in Storage 1.2.3, Permission 0.0.53, Aggregation 1.6.0 and Consumer 1.11.0 charts. Reconcile the selected chart's rendered Service ports and reachable endpoint routes before use; the APIs do not share one universal port pair.

Each populated field becomes a `*_ENDPOINT` environment variable on the test container.
Empty fields emit no variable at all.

---

## Authentication

Three modes. Pick exactly one — `clientCredentials.enabled` and `accessTokenFile.enabled`
must not both be true.

### Mode 1 — No authentication

Leave both blocks disabled only when every selected service is deliberately tokenless inside an isolated fixture. Absence of Envoy Auth Extension does not imply that service authentication or permission enforcement is disabled.

### Mode 2 — OAuth2 client credentials

The test Job exchanges a client ID and secret for an access token.

```yaml
serviceIdentity:
  clientCredentials:
    enabled: true
    openIdConfigurationUri: "https://login.microsoftonline.com/{tenant-id}/v2.0/.well-known/openid-configuration"
    clientScope: "openid profile email offline_access {client-id}/.default"
    clientId: "{client-id}"
    clientSecretRef:
      name: "integration-tests-client-secret"   # existing Secret
      key: "client-secret"
```

The client secret is only ever read from `clientSecretRef` — an existing Kubernetes Secret
you create yourself. Never put the secret value in a values file.

### Mode 3 — Workload identity (token file)

A sidecar authenticates via federated identity and writes a token file that the test
container reads. No client secret is stored anywhere.

```yaml
podLabels:
  azure.workload.identity/use: "true"

serviceAccount:
  create: true
  annotations:
    azure.workload.identity/client-id: "{aad-app-client-id}"

serviceIdentity:
  accessTokenFile:
    enabled: true
    path: "/etc/secrets/access-token/token"
    provisionerSidecar:
      container:
        image: "{registry}/client-credentials-sidecar:{tag}"
        env:
          - name: AZURE_TENANT_ID
            value: "{tenant-uuid}"
          - name: OAUTH2_CLIENT_ID
            value: "{client-id}"
          - name: OAUTH2_SCOPE
            value: "{client-id}/.default"
          - name: AUTH_MODE
            value: workload-identity
          - name: TOKEN_OUTPUT_PATH
            value: /etc/secrets/access-token/token
```

Requirements and gotchas for this mode:

| Requirement | Why |
|---|---|
| **Kubernetes 1.29+** | The sidecar is rendered as a native sidecar — an `initContainer` with `restartPolicy: Always`. On older clusters the Job never reaches Completed because the sidecar keeps running after the tests finish. |
| `podLabels."azure.workload.identity/use": "true"` | The webhook only injects the projected federated token volume when this pod label is present. |
| `serviceAccount.annotations."azure.workload.identity/client-id"` | The webhook keys off this annotation to mint the federated token. |
| `accessTokenFile.path` must equal the sidecar's `TOKEN_OUTPUT_PATH` | Reader and writer must agree on the same file, and it must stay under the `/etc/secrets/access-token` mount. |
| `provisionerSidecar.container.image` is mandatory | The chart fails template rendering with an explicit error if `accessTokenFile.enabled=true` and no image is set. |

The token volume is an in-memory `emptyDir` (`medium: Memory`, 4Mi), mounted read-only in
the test container.

The rendered pod has **two containers**: the test container (named after `job.name`) and
the token-provisioner init container (named after the **chart**, not `job.name`). `kubectl
logs` defaults to the test container, so no `-c` flag is normally needed.

#### The ServiceAccount name is part of the trust relationship

An Azure federated identity credential is bound to a specific subject —
`system:serviceaccount:<namespace>:<serviceaccount-name>`. The token the sidecar presents
only works if **both** the namespace and the ServiceAccount name match what was registered
in the AAD app registration. Two practical rules follow:

- **Changing `job.name` changes the ServiceAccount name** (it defaults to `job.name`), which
  breaks the federated credential match. If you must rename the Job to avoid a collision,
  pin the ServiceAccount separately — see below.
- **Installing into a different namespace breaks it too**, even with an identical
  ServiceAccount name. A new namespace needs a new federated credential registered for it.

**Reusing an existing ServiceAccount** — the normal case on a shared cluster, and the way
to keep auth working while renaming the Job:

```yaml
serviceAccount:
  create: false
  name: storage-api-integration-tests   # the SA the federated credential is bound to
job:
  name: my-integration-tests            # distinct Job name, avoids the hook collision
```

> With `create: false` the chart does **not** create or modify the ServiceAccount — so the
> `azure.workload.identity/client-id` annotation must **already be present on it**. The
> chart cannot add it for you. Verify before installing:
> ```bash
> kubectl get sa <name> -n <your-namespace> \
>   -o jsonpath='{.metadata.annotations.azure\.workload\.identity/client-id}'
> ```

> `serviceAccount.name` overrides the generated name. When `serviceAccount.create=false`
> you **must** set it — the chart fails rendering otherwise.

---

## Pytest Markers

Use `job.pytestMarkers` to run a subset of tests. Leave empty (the default) to run all
tests. The value is a pytest marker expression, so `and`, `or`, and `not` all work.

| Marker | What it runs |
|--------|-------------|
| `rest` | REST API tests only |
| `grpc` | gRPC API tests only |
| `storage_and_permission` | Storage + Permission interaction tests |
| `storage_and_notification` | Storage + Notification interaction tests |
| `storage_and_thumbnail` | Storage + Thumbnail integration |
| `live_edit` | Live Edit integration |
| `permit` | Allow paths using existing permits |
| `forbid` | Policy-mutating denial checks; deselected with setupPolicies false |

```yaml
job:
  pytestMarkers: ""                                    # default — run everything
  # pytestMarkers: "storage_and_permission and rest"   # one interaction, REST only
  # pytestMarkers: "not storage_and_notification"      # skip notification interaction tests
```

> There is no bare `storage` or `notification` marker. Filtering on a marker that does not
> exist selects nothing and the run reports zero tests.

---

## Options

### setupPolicies

Controls whether the suite provisions the permission policies it needs. Surfaced to the
container as `INTEGRATION_TESTS_SETUP_POLICIES`. Default `true`.

```yaml
job:
  setupPolicies: true    # tests create and delete their own permits
  # setupPolicies: false # self-managed — pre-provision the permits yourself
```

| Value | Behaviour | Requirement |
|-------|-----------|-------------|
| `true` (default) | The tests create and delete the permits they need as they run. | The test principal must hold **`permissions:edit`**. |
| `false` | The tests create nothing. | You **pre-provision** the permits for the test principal. The runtime-mutating `forbid` cases are **auto-deselected**, so the permission-denial coverage does not run. |

With `false`, pre-provision Storage `read`/`write` on the test prefix. Notification tests also need Consumer `create-durable-queues`, `consume-durable-queues`, `delete-durable-queues`, `consume-all-storage-create-events`, `consume-all-storage-delete-events`, and Aggregation `publish-event` for `omni.storage.created`. Thumbnail and Live Edit reuse Storage permits for fixtures. Authenticate with exactly one configured mechanism unless all tested services are tokenless.

Use `false` where the test principal cannot be granted policy-editing rights. Expect a smaller
set of executed tests in that mode — the reduced count is the auto-deselection, not a failure.

---

### timeoutSeconds

Per-request timeout for API calls made by the tests. Default `10`.

```yaml
job:
  timeoutSeconds: 10
```

### skipConnectivityChecks

Set to `true` to bypass the preflight health checks that verify service endpoints are
reachable before running tests. Useful when endpoints are accessible but don't respond
to the preflight probe pattern.

```yaml
job:
  skipConnectivityChecks: false   # default; set true to skip preflight checks
```

### Output controls

```yaml
job:
  pytestTechnicalOutput: "false"  # "true" = raw pytest output for debugging
  pytestTraceback: "no"           # no | short | long | line
  pytestLogLevel: "INFO"          # INFO | DEBUG | WARNING | ERROR | CRITICAL
```

`pytestTechnicalOutput: "false"` (default) produces customer-friendly summary output.
Set it to `"true"` together with `pytestTraceback: "short"` when diagnosing a failure.

### Job behaviour

```yaml
job:
  restartPolicy: Never
  backoffLimit: 0                 # no retries; a failure is reported immediately
  ttlSecondsAfterFinished: ""     # disables TTL cleanup; Helm still deletes successful hooks
  securityContext:
    runAsNonRoot: true
    runAsUser: 1000
    allowPrivilegeEscalation: false
```

> **Do not drop `runAsUser: 1000`.** The test image sets `USER nvs` — a *username*, not a
> numeric UID. With `runAsNonRoot: true` and no numeric UID, the kubelet cannot prove the
> user is non-root and the pod fails with
> `CreateContainerConfigError: image has non-numeric user (nvs)`. Pinning UID 1000 both
> satisfies admission and runs the process as the user the image was built for, so file
> ownership under `/home/nvs` is correct.

---

## Complete Values Example

Save this as `integration-tests-values.yaml` in the unpacked chart directory — every
command below passes it with `-f`.

```yaml
image:
  repository: nvcr.io/nvidia/omniverse/integration-tests
  tag: ""                      # defaults to chart appVersion
  pullPolicy: IfNotPresent
  pullSecrets:
    - name: ngcpull-secret     # name of YOUR pull secret; varies per environment

# Required for workload identity (Mode 3) — the webhook only injects the projected
# token volume when this label is present. Leave as {} for other auth modes.
podLabels: {}
# podLabels:
#   azure.workload.identity/use: "true"

serviceAccount:
  create: true
  automount: true
  annotations: {}
  name: ""                     # required when create: false
  # create: false              # reuse an existing SA (see Authentication)
  # name: storage-api-integration-tests

serviceIdentity:
  # Enable AT MOST ONE of the two blocks below.
  clientCredentials:
    enabled: false
    # openIdConfigurationUri: ""
    # clientScope: ""
    # clientId: ""
    # clientSecretRef:
    #   name: ""
    #   key: ""
  accessTokenFile:
    enabled: false
    path: "/etc/secrets/access-token/token"   # must match the sidecar's TOKEN_OUTPUT_PATH
    provisionerSidecar:
      container: {}            # REQUIRED when enabled: true — rendering fails without an image
      # container:
      #   image: "{registry}/client-credentials-sidecar:{tag}"
      #   env:
      #     - name: AUTH_MODE
      #       value: workload-identity
      #     - name: TOKEN_OUTPUT_PATH
      #       value: /etc/secrets/access-token/token

job:
  # Names the Job object. Does NOT derive from the release name — must be unique
  # within the namespace or it will delete another release's Job. See the warning above.
  name: storage-api-integration-tests
  storageApiResourceBase: "https://storage.example.com/bucket"

  # Endpoint mode — pick ONE
  discoveryServiceEndpoint: "http://discovery-service:8080"
  # manualEndpoints:          # uncomment and fill if not using Discovery
  #   grpcStorage: ""
  #   httpStorage: ""
  #   grpcPermission: ""
  #   httpPermission: ""
  #   grpcNotificationConsumer: ""
  #   httpNotificationConsumer: ""
  #   grpcNotificationAggregation: ""
  #   httpNotificationAggregation: ""

  timeoutSeconds: 10
  skipConnectivityChecks: false

  # Permission policies
  setupPolicies: true          # false = provision the permits yourself

  # Pytest options
  pytestMarkers: ""            # empty = all tests
  pytestTechnicalOutput: "false"
  pytestTraceback: "no"
  pytestLogLevel: "INFO"

  # Job behaviour
  restartPolicy: Never
  backoffLimit: 0
  ttlSecondsAfterFinished: ""
  securityContext:
    runAsNonRoot: true
    runAsUser: 1000
    allowPrivilegeEscalation: false
```

---

## Install and Run

Throughout, substitute `<release-name>` with your Helm release name, `<job-name>` with
`job.name` from your values file, and `<your-namespace>` with your namespace.

> **Before you install, check for an existing release of this chart in the namespace.**
> Both the release name and `job.name` must be unique — see the `job.name` warning above.
> ```bash
> helm list -n <your-namespace> | grep storage-api-integration-tests
> kubectl get jobs -n <your-namespace>
> ```

```bash
# validate the rendered templates
helm template . -f integration-tests-values.yaml

# dry-run to check for issues
helm upgrade --install <release-name> . \
  -f integration-tests-values.yaml \
  --namespace <your-namespace> \
  --dry-run --debug

# install and run the tests (blocks until the Job finishes)
helm upgrade --install <release-name> . \
  -f integration-tests-values.yaml \
  --namespace <your-namespace>
```

Because the Job is a Helm hook, `helm upgrade --install` re-runs the suite every time.
To re-run without changing configuration, repeat the same `helm upgrade` command.

### Capturing the results

This needs care, for two reasons stated above: `helm upgrade --install` **blocks** for the
whole run, and the `hook-succeeded` delete policy **removes the Job the moment it passes**.
So you cannot install and then read the logs — by the time helm returns, a passing Job is
already gone.

Start a watcher **before** you install, from a second terminal or as a background job. The
retry loop is required, not defensive: the Job does not exist for the first few seconds,
and under workload identity the test container reports `PodInitializing` until the token
sidecar is ready.

```bash
# terminal 1 (or background) — start this FIRST
# Propagate kubectl failures through tee so the retry loop waits for the Job.
set -o pipefail
until kubectl logs -f job/<job-name> -n <your-namespace> 2>/dev/null | tee results.txt; do
  sleep 2
done

# terminal 2 — then install
helm upgrade --install <release-name> . \
  -f integration-tests-values.yaml \
  --namespace <your-namespace>
```

`job.ttlSecondsAfterFinished` controls Kubernetes TTL cleanup; it does not override
Helm's `hook-succeeded` deletion policy. Increasing or disabling the TTL cannot keep
a successful hook Job available after Helm returns. Retain the prestarted log watcher
or use a configured cluster log collector. See [Helm hook deletion policies](https://helm.sh/docs/topics/charts_hooks/#hook-deletion-policies).

> Helm does not delete a **failed** Job under this hook policy. Its logs remain
> available until a configured TTL, the next run's `before-hook-creation` policy,
> or another cleanup removes it. Capture them before retrying the release.

---

## Troubleshooting

| Symptom | Cause | Resolution |
|---|---|---|
| `CreateContainerConfigError: image has non-numeric user (nvs)` | `runAsUser` removed or overridden while `runAsNonRoot: true` remains | Restore `job.securityContext.runAsUser: 1000` |
| Job never reaches Completed; sidecar still running | Native sidecar (`initContainer` with `restartPolicy: Always`) on Kubernetes older than 1.29 | Upgrade the cluster to 1.29+, or use `clientCredentials` instead of `accessTokenFile` |
| Very few tests ran | Endpoints not discovered, so those tests were deselected | Check the **Discovered Services** line in the output — not the deselected count. If a service you deployed is missing, verify Discovery lists it, or set `manualEndpoints` |
| Some tests deselected even though every service was discovered | Normal — the suite covers services that may not be in your deployment | No action. Compare the deselected count against previous runs on the same cluster rather than expecting zero |
| Zero tests ran | `pytestMarkers` references a marker that does not exist | Use only the markers in the table above; empty string runs everything |
| Preflight fails but services are reachable | Endpoints don't answer the preflight probe pattern | Set `job.skipConnectivityChecks: true` |
| Template error: `serviceAccount.name is required when serviceAccount.create=false` | `create: false` without a name | Set `serviceAccount.name` to the pre-existing ServiceAccount |
| Template error: `provisionerSidecar.container.image is required` | `accessTokenFile.enabled: true` with no sidecar image | Set the sidecar image, or disable `accessTokenFile` |
| `AADSTS70021` / `AADSTS70025` from the sidecar | No federated credential matches `system:serviceaccount:<namespace>:<sa-name>` — usually because the namespace or the ServiceAccount name changed | Register a federated credential for that exact subject, or reuse the ServiceAccount it is already bound to via `serviceAccount.create: false` + `name` |
| Auth worked before, broke after renaming `job.name` | `serviceAccount.name` defaults to `job.name`, so the federated credential subject changed | Pin `serviceAccount.name` to the original ServiceAccount and set `create: false` |
| No pod found after a successful run | `hook-succeeded` delete policy removed the Job | Start the log watcher *before* installing — see Capturing the results |
| `error: jobs.batch "..." not found` when reading logs | The Job does not exist yet; `helm` has not created the hook | Use the retry loop in Capturing the results |
| `container "..." is waiting to start: PodInitializing` | Under workload identity the token sidecar is an init container, so the test container is not ready yet | Expected — the retry loop handles it |
| Another release's Job disappeared after you installed | `job.name` collided; `before-hook-creation` deleted it | Set a unique `job.name`; see the warning above |
| Discovery requests hit a doubled `/api/v1/services` path | `/api/v1/services` included in `discoveryServiceEndpoint` | Set the base URL only; the chart appends the path |

---

## Base Image

The integration-tests image is built on the **smoke-test-base** image, which release
profile `1.3.0` pins at **1.0.9**.

The base image is a distroless Python runtime: dependencies are installed into a virtual
environment in a builder stage, then copied into an NVIDIA distroless Python image. It
runs as the non-root user `nvs` (UID 1000) and carries no shell or package manager.

Two practical consequences:

- **`runAsUser: 1000` is required** in the Job's security context — see the security
  context note above. This comes directly from the base image's `USER nvs`.
- **`kubectl exec ... -- /bin/sh` will not work** against the test pod. There is no shell.
  Diagnose from logs, and use `pytestTechnicalOutput: "true"` with
  `pytestTraceback: "short"` for detail.

The base image also bundles source distributions for every third-party package it
installs, under `/usr/local/share/oss-source`, to satisfy open-source redistribution
obligations for the container.

---

## Cleanup

Preserve the namespace and the services under test. An upstream example that
deletes the namespace tears down the shared stack; it is not test-release cleanup.
Retain the test logs first. Confirm the cluster context and ownership of the named
release, including any resources its uninstall would remove, before proceeding.

```bash
# uninstall YOUR release — confirm the name first
helm list -n <your-namespace>
helm uninstall <release-name> -n <your-namespace>
```

> Confirm the release name before running this. `storage-api-integration-tests` is the
> chart's default name and may belong to someone else's release in a shared namespace —
> uninstalling it removes their deployment, not yours.

Uninstalling does not remove test artifacts written under `job.storageApiResourceBase`.
Keep those objects by default: ownership alone is not permission to delete retained
data. Remove only an explicitly authorized test prefix after confirming retention
requirements and any needed backup. Do not delete shared PVCs, volumes or other
teams' data as part of test cleanup.
