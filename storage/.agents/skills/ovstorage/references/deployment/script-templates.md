# Deployment Script Templates

For a script-generation request, deliver the selected per-service values, ordered
setup/deploy/validate scripts and `.env.example` with protected credential/Secret
references. Explain how the user runs them from the deployment root. Reuse supplied
cluster, namespace, bucket and region. Missing identity or exposure details should
block their dependent steps explicitly, not reduce the deliverable to downloads
only; do not fill those gaps with invented identity or network configuration.
Show actual script bodies and the manual invocation order, not only filenames.
Retain a setup step for missing namespace and registry prerequisites; a preflight
that merely requires them to exist does not prepare them. Reuse existing resources
and keep any creation or credential provisioning behind explicit execution opt-in
and protected inputs, without embedding the user's registry or backend secrets.
Check the written directory against the requested deliverable list. Include an
executable `deploy-all.sh` when orchestration was requested, invoking only selected
service scripts in dependency order and functional validation last. Pod/health checks
are readiness only. Include a Discovery-selected disposable Storage write/read check,
or return an explicit prerequisite blocker; readiness cannot substitute for it. Keep its
execution opt-in and missing-input checks; documentation alone is not orchestration.
When values cannot yet be completed, a per-service script can require the reviewed
values-file path and exact local chart as explicit inputs and refuse missing inputs.
Keep backend/OIDC configuration unresolved inside the values file until verified;
the script must not manufacture those fields or claim it deployed anything.

When generating deployment scripts for a developer (either for manual use or automated
deploy-on-behalf), use the templates below as the starting structure. Adapt service
sections based on which services the developer selected.

Select the [release profile](../../GUIDE.md#release-selection) first. New current
installations use profile `1.3.0`; retain `published` for the fixed previous inventory.
A profile selects versions and configuration together. Inspect the selected charts;
do not reuse newer values unchanged with an older deployment.

---

## Directory Structure

Generate this layout in the developer's chosen deployment directory:

```
ovstorage-deploy/
├── .env.example          # Template — commit this
├── .env                  # Filled with real values — NEVER commit (gitignored)
├── .gitignore            # Ignores .env
├── release-profile.sh    # Select previous or current released artifacts and reject unsupported tasks
├── 00-setup.sh           # Namespace, pull secret, chart fetches
├── 01-deploy-storage.sh  # Storage Service
├── 02-deploy-discovery.sh # Discovery Service
├── 03-deploy-rabbitmq.sh  # RabbitMQ (if Notifications selected)
├── 04-deploy-notifications.sh # Event Aggregation + Consumer (if selected)
├── 05-deploy-contour.sh   # Contour ingress (if selected)
├── 06-deploy-auth.sh      # Envoy Auth Extension (if selected)
├── 07-deploy-navigator.sh # Storage Navigator (if selected)
├── 08-deploy-integration-tests.sh # Integration tests (if selected)
├── 09-deploy-live-edit.sh # Live Edit (if selected; provision Valkey separately)
├── 10-deploy-permissions.sh # Permission Service (if selected)
├── 11-deploy-userinfo.sh # User Info (if selected)
├── 12-deploy-permission-ui.sh # Permission UI (if selected)
├── 13-deploy-thumbnail.sh # Thumbnail (if selected; workers provisioned separately)
├── 99-validate.sh         # Post-deployment validation
├── deploy-all.sh          # Master orchestrator — runs all in order
├── values/
│   ├── storage-values.yaml
│   ├── discovery-values.yaml
│   ├── rabbitmq-values.yaml       # if Notifications
│   ├── event-aggregation-values.yaml # if Notifications
│   ├── event-consumer-values.yaml   # if Notifications
│   ├── ingress-values.yaml          # if Contour
│   ├── oidc-config.yaml             # if Auth
│   ├── envoy-values.yaml            # if Auth
│   ├── navigator-values.yaml        # if Navigator
│   ├── integration-tests-values.yaml # if integration tests
│   ├── live-edit-values.yaml        # if Live Edit
│   └── observability-values.yaml    # optional — logging, metrics, OTLP
└── charts/                # Fetched Helm chart tarballs (gitignored)
```

---

For Storage chart **1.2.3**, also copy the packaged
[validate_storage_config.py](../../assets/validate_storage_config.py) beside
`release-profile.sh`, retaining its license header. This offline guard requires
**Python 3.11+ and PyYAML** in an existing, approved environment; set
`STORAGE_CONFIG_PYTHON` to that interpreter if it is not `python3`. It parses
rendered YAML and TOML and rejects repeated URL schemes in S3/Azure endpoint keys,
including configurations that pass Helm lint. It installs nothing and emits no
rendered Secret or endpoint values. A missing parser/helper is a prerequisite
failure, not permission to skip the check. The previous 1.2.0 profile is explicitly
outside this defect check; neither profile's render proves backend access.

Copy the packaged [validate_storage.py](../../assets/validate_storage.py) helper
into the generated deployment directory beside `99-validate.sh`. Keep its license
header. It selects a schema-2 Discovery REST `fileobject` capability, its advertised
version/path and the caller-approved Storage base URL before performing an exact-byte
write/read under an explicitly authorized disposable prefix. It retains the new object;
no bucket, namespace or existing object is cleaned up. Python 3 standard library only.

The helper follows the [Storage API beta.3 REST client contract](https://docs.omniverse.nvidia.com/ovstorage/storage-api/1.0.0-beta.3/client_example_include.html)
for body uploads/downloads and [Discovery service in the Omniverse Storage APIs Developer Guide 1.3.0](https://docs.omniverse.nvidia.com/ovstorage/ovstorage-guide/latest/dev-journey/full-deployment/discovery-service.html).
The service must advertise the selected REST version; a gRPC capability does not prove
a REST endpoint. Older Discovery schemas, unavailable credentials, inaccessible routes
or required redirect/multipart flows need their matching client procedure and remain
blocked in this bounded helper. It does not establish authorization-policy correctness,
notification delivery, UI behavior or optional-service functionality. Keep those
service-specific validation steps when requested.

For readiness validation, also copy [validate_deployment.py](../../assets/validate_deployment.py)
next to `99-validate.sh`. It checks bounded JSON observations without printing their
contents. Populate `VALIDATION_WORKLOADS` from **every selected chart's rendered
workloads**, including secondary workers; preserve actual names, kinds and namespaces.
An absent mapping is blocked; a mapped but missing/unready workload fails. Select
only resources in the authorized deployment scope. Populate Discovery names from
actual registrations, not chart names. Schema 1 and 2 remain distinct.

For every selected task other than Storage and Discovery, generate a reviewed
`validate-<task>.sh` that checks its requested functional outcome. Use exit 0 only
for measured success, 1 for an observed failure and 2 for missing prerequisites.
These scripts must source the selected `.env` and must not provision, weaken security
or delete a namespace. Examples: notifications must deliver a correlated event;
Live Edit needs authenticated two-client edit delivery (and recovery when requested);
Thumbnail needs generated bytes readable by the client. Missing scripts are counted
as blocked, never silently skipped. Readiness and Ping alone do not satisfy them.

## .env.example

This is the template. The developer copies it to `.env` and fills in real values.

Keep credential values in existing Kubernetes Secrets or private regular files supplied by
the local credential provider (0600 on POSIX; a current-user-only ACL on Windows).
The `_FILE` settings below contain paths, not secrets; key/URL/token files contain only
the exact value without a trailing newline. Registry config uses Docker config JSON for
`nvcr.io`. Do not run these scripts with shell tracing or log rendered Secret manifests.
See [kubectl file-based Secret input](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_create/kubectl_create_secret_generic/)
and [grpcurl protected header handling](../apis/live-edit-api.md#calling-the-api-with-grpcurl).
Include comments explaining each variable. Only include variables relevant to the
developer's selected services.

```bash
# =============================================================================
# Omniverse Storage APIs — Deployment Configuration
# Copy this file to .env and fill in your values. NEVER commit .env to git.
# =============================================================================

# --- Core (required) ---
STORAGE_RELEASE_PROFILE=1.3.0 # 1.3.0 current | published previous snapshot
SELECTED_SERVICES=(storage discovery) # Add only the tasks requested; see release-profile.sh.
NAMESPACE=                    # Kubernetes namespace (e.g., storage-apis, omni-prod)
NGC_REGISTRY_CONFIG_FILE=     # Protected Docker config JSON; needed only to create a missing ngcpull-secret.
CHART_SOURCE=ngc              # ngc uses the existing local NGC CLI profile; local uses exact archives.
NGC_CHART_NAMESPACE=nvidia/omniverse # Use the public release namespace; override only for an explicit alternative inventory.
LOCAL_CHART_DIR=              # Required only for CHART_SOURCE=local; exact chart-version.tgz files.
CHART_SHA256_FILE=            # Independently trusted owner/publisher SHA256SUMS file; required before deployment for every chart.
KUBECTL=kubectl               # Use "microk8s kubectl" for MicroK8s
STORAGE_CONFIG_PYTHON=python3  # Existing Python 3.11+ environment with PyYAML; no automatic installation.

# --- Observed readiness expectations (derive from rendered manifests) ---
# chart|namespace|kind/name; repeat a chart for each required workload.
# Replace placeholders before execution; do not infer custom release names.
VALIDATION_WORKLOADS=(
  "storage-service|${NAMESPACE}|deployment/storage-service"
  "auto-discovery-service|${NAMESPACE}|deployment/auto-discovery-service"
)
# chart=exact advertised name, from registrations. Include selected API services;
# a Discovery-only task still needs the expected existing services here.
VALIDATION_DISCOVERY_NAMES=()
VALIDATION_DISCOVERY_RESOURCE= # Actual service/name for the selected Discovery release.
# VALIDATION_LIVE_EDIT_RESOURCE= # Actual service/name, when Live Edit is selected.

# --- Functional validation (fill only for an authorized disposable test) ---
VALIDATION_ALLOW_WRITE=no     # Set yes only when this operation/prefix is authorized.
VALIDATION_DISCOVERY_URL=     # Exact catalog URL reachable from this client, not a guessed cluster URL.
VALIDATION_STORAGE_SERVICE=   # Exact Discovery service name to select.
VALIDATION_STORAGE_BASE_URL=  # Caller-approved REST base; must match the catalog entry exactly.
VALIDATION_RESOURCE_PREFIX=   # Actual backend address/prefix reserved for fresh test objects, not s3://.
VALIDATION_AUTH_MODE=         # anonymous only when intended; otherwise bearer with a protected file.
VALIDATION_TOKEN_FILE=        # Storage bearer-token file, private to this user; never paste/log the token.
VALIDATION_DISCOVERY_TOKEN_FILE= # Separate protected Discovery token reference only if needed.
# HTTPS keeps certificate verification; HTTP is allowed only on explicit loopback.
# On Windows, restrict token-file ACLs to the current user before running the helper.

# --- Storage Backend (required for S3/Azure Production Storage Adapter) ---
# For S3:
S3_BUCKET_NAME=               # e.g., my-omniverse-bucket
S3_REGION=                    # e.g., us-west-2
S3_ENDPOINT=                  # e.g., https://my-omniverse-bucket.s3.us-west-2.amazonaws.com
S3_CREDENTIAL_MODE=           # access-key | web-identity | credentials-file | anonymous
# Include these only for access-key mode:
# BUCKET_ACCESS_KEY_ID_FILE=     # Protected file containing the selected access key ID
# BUCKET_SECRET_ACCESS_KEY_FILE= # Protected file containing the selected secret access key

# For Azure (uncomment if using Azure instead of S3):
# AZ_STORAGE_ACCOUNT=         # e.g., omnidata
# AZ_BLOB_STORAGE_KEY_FILE=   # Protected Azure storage account key file

# --- Notifications (if deploying Notifications) ---
RABBITMQ_PASSWORD_FILE=       # Protected RabbitMQ password file, when a Secret must be created
# For S3 bucket notifications via SQS:
# SQS_QUEUE_URL=              # e.g., https://sqs.us-west-2.amazonaws.com/123456789/my-queue
# SQS_REGION=                 # e.g., us-west-2
# SQS_ACCESS_KEY_ID_FILE=     # Protected file for the selected SQS identity
# SQS_SECRET_ACCESS_KEY_FILE= # Prefer workload identity; do not assume bucket and SQS identities match

# --- Ingress (if deploying Contour) ---
# DNS_URL=                    # e.g., storage.example.com
# TLS_CERT_PATH=              # Path to TLS certificate file
# TLS_KEY_PATH=               # Path to TLS private key file

# --- Auth (if deploying Envoy Auth Extension) ---
# OIDC_ISSUER=                # e.g., https://login.microsoftonline.com/{tenant-id}/v2.0
# OIDC_CLIENT_ID=             # OAuth2 client ID

# --- Live Edit (if selected) ---
# LIVE_EDIT_VALKEY_URL_FILE=  # Protected file containing the credential-bearing Valkey URL
#                            # Use rediss:// or rediss-cluster:// as appropriate.
# LIVE_EDIT_VALKEY_PASSWORDLESS=false
#                            # Set true only after configuring valkey.url and
#                            # token-file or IAM authentication in Live Edit values.
# LIVE_EDIT_AUTH_TOKEN_FILE=  # Protected caller-token file for optional authenticated Ping

```

---

## .gitignore

Always generate this in the deployment directory:

```
.env
charts/
*.tgz
```

---

## Script Conventions

Every script follows these conventions so a developer can read, debug, and rerun:

1. **`set -euo pipefail`** at the top — fail fast on errors
2. **Source `.env`** — all configuration comes from one place
3. **Print what is about to happen** before each command (`echo ">>> ..."`)
4. **Validate prerequisites** at the start (check kubectl access, namespace exists, etc.)
5. **Check result after each deploy** (`$KUBECTL rollout status` or `$KUBECTL get pods`)
6. **Exit with clear success/failure message**

Keep shell tracing disabled (`set +x`); do not print `.env`, authentication headers,
signed download URLs, or rendered Secrets. Configure NGC authentication locally
using the user's existing profile or local sign-in workflow. Never request an API
key in chat. Existing cluster pull Secrets and NGC CLI login are separate: CLI
authentication does not automatically configure image pulls in Kubernetes.

Generate the following helper beside the deployment scripts, then source it after
`.env`. Keep one helper for the selected deployment; it performs no downloads or
cluster operations. The table in [release selection](../../GUIDE.md#release-selection)
explains each profile's provenance. Values files must also be prepared from that
profile's chart documentation and `helm show values` output.
Use a separate deployment directory when changing profiles so that values and
numbered scripts from an earlier deployment cannot be reused accidentally.

`contour` is an optional task in either profile, provisioned separately from the
NGC service charts. Follow the selected release's [ingress guidance](production-adapter-stack.md#ingress-optional)
and upstream chart source, or reuse the customer's existing ingress. Selecting it
does not add a chart or version to the NGC acquisition list.
For a Contour-only request, use its separate ingress setup; the NGC namespace/pull
secret setup below is unnecessary.

## release-profile.sh Template

```bash
#!/usr/bin/env bash
# Pure selection: select_release_profile PROFILE [TASK ...]. No network or writes.
select_release_profile() {
  # Failed selections cannot retain a previously selected release's artifacts.
  RELEASE_PROFILE=; CHARTS=(); DISCOVERY_CHART=; DISCOVERY_VERSION=
  DISCOVERY_IMAGE_REPOSITORY=; DISCOVERY_IMAGE_TAG=; DISCOVERY_API_PATH=
  STORAGE_VERSION=; AGGREGATION_VERSION=; CONSUMER_VERSION=; ENVOY_VERSION=
  PERMISSION_VERSION=; USERINFO_VERSION=; NAVIGATOR_VERSION=
  INTEGRATION_TESTS_VERSION=; SMOKE_TEST_VERSION=; RABBITMQ_CHART_VERSION=
  RABBITMQ_IMAGE_TAG=; PERMISSION_UI_VERSION=; ENVOY_IMAGE_REPOSITORY=
  LIVE_EDIT_VERSION=; THUMBNAIL_VERSION=; MIGRATION_IMAGE_NAME=; MIGRATION_IMAGE_REPOSITORY=; MIGRATION_IMAGE_TAG=
  local profile="${1:-1.3.0}" task chart existing
  if (( $# )); then shift; fi
  if (( $# == 0 )); then set -- storage discovery; fi
  case "$profile" in
    published|1.3.0) ;;
    *) echo "ERROR: Select published or 1.3.0 in STORAGE_RELEASE_PROFILE (.env). For an earlier staging profile, preserve the old deployment directory, regenerate scripts in a new directory, and fetch charts for the selected profile; see GUIDE.md release selection." >&2; return 1 ;;
  esac
  for task in "$@"; do
    case "$task" in
      storage|discovery|notifications|rabbitmq|contour|auth|navigator|permissions|permission-ui|userinfo|integration-tests) ;;
      live-edit|thumbnail|migration)
        if [[ "$profile" == published ]]; then
          echo "ERROR: $task is not in the published inventory. Select profile 1.3.0 for this capability." >&2
          return 1
        fi ;;
      *) echo "ERROR: Unknown deployment task: $task" >&2; return 1 ;;
    esac
  done
  RELEASE_PROFILE="$profile"
  RABBITMQ_CHART_VERSION=99.3.0; RABBITMQ_IMAGE_TAG=4.1.3-debian-12-r1
  PERMISSION_UI_VERSION=0.0.22
  ENVOY_IMAGE_REPOSITORY=nvcr.io/nvidia/omniverse/envoy-auth-ext
  case "$profile" in
    published)
      STORAGE_VERSION=1.2.0; AGGREGATION_VERSION=1.5.6; CONSUMER_VERSION=1.10.0
      ENVOY_VERSION=2.3.3; PERMISSION_VERSION=0.0.52; USERINFO_VERSION=0.0.7
      NAVIGATOR_VERSION=1.0.3; INTEGRATION_TESTS_VERSION=1.0.18; SMOKE_TEST_VERSION=1.0.7
      DISCOVERY_CHART=discovery-service; DISCOVERY_VERSION=2.3.11
      DISCOVERY_IMAGE_REPOSITORY=nvcr.io/nvidia/omniverse/simple-nginx
      DISCOVERY_IMAGE_TAG=1.1.0; DISCOVERY_API_PATH=/api/v1/services
      ;;
    1.3.0)
      STORAGE_VERSION=1.2.3; AGGREGATION_VERSION=1.6.0; CONSUMER_VERSION=1.11.0
      ENVOY_VERSION=2.4.0; PERMISSION_VERSION=0.0.53; USERINFO_VERSION=0.0.8
      NAVIGATOR_VERSION=1.0.4; INTEGRATION_TESTS_VERSION=1.0.23; SMOKE_TEST_VERSION=1.0.9
      DISCOVERY_CHART=auto-discovery-service; DISCOVERY_VERSION=1.1.1
      DISCOVERY_IMAGE_REPOSITORY=nvcr.io/nvidia/omniverse/auto-discovery-service
      DISCOVERY_IMAGE_TAG=1.1.1; DISCOVERY_API_PATH=/api/v2/services
      LIVE_EDIT_VERSION=0.1.1; THUMBNAIL_VERSION=0.1.0
      MIGRATION_IMAGE_NAME=migration-tool
      # Informational inventory only: these fields do not set MIGRATION_IMAGE.
      # Follow operations/migration.md to verify image access and CLI behavior,
      # then set MIGRATION_IMAGE explicitly to the verified coordinate or digest.
      MIGRATION_IMAGE_REPOSITORY=nvcr.io/nvidia/omniverse/migration-tool
      MIGRATION_IMAGE_TAG=0.1.0
      ;;
  esac
  local requested=()
  for task in "$@"; do
    case "$task" in
      storage) requested+=("storage-service:${STORAGE_VERSION}") ;;
      discovery) requested+=("${DISCOVERY_CHART}:${DISCOVERY_VERSION}") ;;
      notifications) requested+=("rabbitmq:${RABBITMQ_CHART_VERSION}" "event-aggregation-service:${AGGREGATION_VERSION}" "event-consumer-service:${CONSUMER_VERSION}") ;;
      rabbitmq) requested+=("rabbitmq:${RABBITMQ_CHART_VERSION}") ;;
      auth) requested+=("envoy-auth-extension:${ENVOY_VERSION}") ;;
      navigator) requested+=("storage-navigator:${NAVIGATOR_VERSION}") ;;
      permissions) requested+=("permission-service:${PERMISSION_VERSION}") ;;
      permission-ui) requested+=("permission-ui:${PERMISSION_UI_VERSION}") ;;
      userinfo) requested+=("microsoft-graph-userinfo-service:${USERINFO_VERSION}") ;;
      integration-tests) requested+=("storage-api-integration-tests:${INTEGRATION_TESTS_VERSION}") ;;
      live-edit) requested+=("live-edit-service:${LIVE_EDIT_VERSION}") ;;
      thumbnail) requested+=("thumbnail-service:${THUMBNAIL_VERSION}") ;;
      contour) ;; # Third-party ingress: acquire separately, not from the NGC chart list.
      migration) ;; # Image/tool only: do not invent a Helm chart.
    esac
  done
  for chart in "${requested[@]}"; do
    existing=false
    for task in "${CHARTS[@]}"; do
      [[ "$task" != "$chart" ]] || existing=true
    done
    [[ "$existing" == true ]] || CHARTS+=("$chart")
  done
  return 0
}

has_chart() {
  local chart
  for chart in "${CHARTS[@]}"; do
    [[ "${chart%%:*}" != "$1" ]] || return 0
  done
  return 1
}
has_task() {
  local task
  for task in "${SELECTED_SERVICES[@]}"; do
    [[ "$task" != "$1" ]] || return 0
  done
  return 1
}

# Verify an archive before rendering/installing. Stdout is its measured SHA256.
# The required independently trusted file contains: <64 hex SHA256>  <archive-filename.tgz>.
verify_chart_archive() {
  local archive="$1" name="$2" version="$3" checksum_file="${4:-}"
  local basename="${archive##*/}" expected= digest= file= extra= actual= metadata=
  local line= value= found_name= found_version=
  if [[ -z "$checksum_file" ]]; then
    echo "ERROR: Chart use requires an independently trusted owner/publisher checksum file, including NGC cache entries." >&2; return 1
  fi
  [[ -f "$archive" ]] || { echo "ERROR: Chart archive is missing." >&2; return 1; }
  if [[ -n "$checksum_file" ]]; then
    [[ -f "$checksum_file" ]] || { echo "ERROR: Trusted checksum file is missing." >&2; return 1; }
    while read -r digest file extra || [[ -n "$digest" ]]; do
      file="${file%$'\r'}"
      extra="${extra%$'\r'}"
      file="${file#\*}"
      [[ "$file" == "$basename" ]] || continue
      if [[ -n "$expected" || -n "$extra" || ! "$digest" =~ ^[[:xdigit:]]{64}$ ]]; then
        echo "ERROR: Ambiguous or malformed expected chart checksum." >&2; return 1
      fi
      expected="$digest"
    done < "$checksum_file"
    [[ -n "$expected" ]] || { echo "ERROR: No trusted checksum for $basename." >&2; return 1; }
  fi
  actual="$(sha256sum -- "$archive")" || { echo "ERROR: Cannot calculate chart SHA256." >&2; return 1; }
  actual="${actual%% *}"
  [[ "$actual" =~ ^[[:xdigit:]]{64}$ ]] || { echo "ERROR: Invalid SHA256 tool output." >&2; return 1; }
  if [[ -n "$expected" && "${actual,,}" != "${expected,,}" ]]; then
    echo "ERROR: Chart checksum mismatch for $basename." >&2; return 1
  fi
  metadata="$(helm show chart "$archive" 2>/dev/null)" || {
    echo "ERROR: Helm could not read chart metadata for $basename." >&2; return 1
  }
  # Helm emits normalized YAML. Accept its plain or quoted top-level scalars;
  # reject missing/duplicate/complex values rather than evaluating YAML as shell.
  while IFS= read -r line; do
    line="${line%$'\r'}"
    case "$line" in
      'name: '*|'version: '*)
        value="${line#*: }"
        if [[ "$value" == \"*\" || "$value" == \'*\' ]]; then
          value="${value:1:${#value}-2}"
        fi
        case "$line" in
          'name: '*)
            [[ -z "$found_name" && "$value" == "$name" ]] || { echo "ERROR: Chart name mismatch or duplicate." >&2; return 1; }
            found_name="$value" ;;
          'version: '*)
            [[ -z "$found_version" && "$value" == "$version" ]] || { echo "ERROR: Chart version mismatch or duplicate." >&2; return 1; }
            found_version="$value" ;;
        esac ;;
    esac
  done <<< "$metadata"
  [[ "$found_name" == "$name" && "$found_version" == "$version" ]] || {
    echo "ERROR: Required chart name/version metadata is missing." >&2; return 1
  }
  printf '%s\n' "${actual,,}"
}

# Call after verify_chart_archive, using the same ordered values as helm upgrade.
# The subshell enforces pipefail even when the caller uses an if/! condition.
validate_storage_render() (
  set +x
  set -euo pipefail
  local archive="$1" version="$2" namespace="$3"
  shift 3
  local python="${STORAGE_CONFIG_PYTHON:-python3}" values
  local -a value_args=()
  [[ "$#" -gt 0 ]] || { echo "ERROR: Reviewed Storage values files are required." >&2; return 1; }
  for values in "$@"; do
    [[ -f "$values" ]] || { echo "ERROR: Reviewed Storage values file is missing." >&2; return 1; }
    value_args+=(-f "$values")
  done
  case "$version" in
    1.2.3)
      [[ -f "$SCRIPT_DIR/validate_storage_config.py" ]] || {
        echo "ERROR: Packaged Storage render guard is missing." >&2; return 1;
      }
      ;;
    1.2.0) ;; # Previous profile: no claim that this 1.2.3-specific check applies.
    *) echo "ERROR: No reviewed Storage render procedure for this chart version." >&2; return 1 ;;
  esac
  # Helm diagnostics may contain values: emit only a fixed error here.
  if ! helm lint "$archive" "${value_args[@]}" >/dev/null 2>&1; then
    echo "ERROR: Storage Helm lint failed; inspect privately with redacted diagnostics." >&2; return 1
  fi
  if [[ "$version" == 1.2.3 ]]; then
    if ! helm template storage-service "$archive" "${value_args[@]}" --namespace "$namespace" 2>/dev/null |
        "$python" "$SCRIPT_DIR/validate_storage_config.py" --chart-version "$version"; then
      echo "ERROR: Storage rendering/endpoint inspection failed; no cluster changes are permitted." >&2
      return 1
    fi
  else
    if ! helm template storage-service "$archive" "${value_args[@]}" --namespace "$namespace" >/dev/null 2>&1; then
      echo "ERROR: Previous-profile Storage render failed." >&2; return 1
    fi
    echo "Storage 1.2.0 rendered; the 1.2.3 endpoint-defect check is not applicable."
  fi
)
```

```bash
#!/usr/bin/env bash
# <script-name>.sh — <what this script does>
# Usage: bash <script-name>.sh
set +x
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "${SCRIPT_DIR}/.env"

echo "=== <Script Title> ==="

source "${SCRIPT_DIR}/release-profile.sh"
select_release_profile "${STORAGE_RELEASE_PROFILE:-1.3.0}" "${SELECTED_SERVICES[@]}"
CHART_DIR_ROOT="${SCRIPT_DIR}/charts/${RELEASE_PROFILE}"

# Apply this preflight to every generated numbered chart deployment, including
# broker/dependency scripts. Inspect all selected archives before any cluster call.
for CHART in "${CHARTS[@]}"; do
  NAME="${CHART%:*}"
  VERSION="${CHART#*:}"
  verify_chart_archive "${CHART_DIR_ROOT}/${NAME}-${VERSION}.tgz" \
    "$NAME" "$VERSION" "${CHART_SHA256_FILE:-}" > /dev/null || exit 1
done

# --- Pre-checks ---
${KUBECTL} cluster-info > /dev/null 2>&1 || { echo "ERROR: Cannot reach cluster"; exit 1; }
${KUBECTL} get namespace "${NAMESPACE}" > /dev/null 2>&1 || { echo "ERROR: Namespace '${NAMESPACE}' does not exist. Run 00-setup.sh first."; exit 1; }

# --- Main ---
echo ">>> <Describe step>"
# <command>

echo ">>> Waiting for rollout..."
${KUBECTL} rollout status deployment/<service-name> -n "${NAMESPACE}" --timeout=120s

echo "=== DONE: <what completed> ==="
```

---

## 00-setup.sh Template

Acquire the selected exact archives before creating cluster resources. This
template uses the saved NGC CLI profile, or local archives from the
selected released inventory (or an explicitly authorized staging inventory). Keep profiles in separate chart directories.
The helper requires Helm, Bash and `sha256sum` (available in common Linux/WSL
environments). Every deployment, including NGC-acquired archives and dependency
charts such as RabbitMQ, requires an independently trusted SHA256SUMS file supplied
by the artifact owner or publisher. NGC is not assumed to publish such a manifest:
obtain it through a separately trusted channel before deployment. Do not create
expected hashes from the files being checked or trust an adjacent self-generated
`.sha256` sidecar. A fresh authenticated NGC download may succeed without that
manifest; setup retains the archive but then stops before any cluster access.
Authenticated acquisition and later verification of cached bytes are separate
steps. A missing trusted digest is a deployment prerequisite, not a reason to
redownload automatically. Every path checks `Chart.yaml` name/version after the
trusted checksum and before cluster operations.
Also inspect dependency locks and rendered image references; a catalog page
returning 200 is not an archive check. Helm installs the `.tgz` directly.

For **offline preparation only**, source `release-profile.sh`, select the requested
profile and run `verify_chart_archive` against the supplied archives and trusted
checksums. Then use `helm lint` and `helm template` with the selected chart's
prepared values and locally available dependencies. For Storage, run
`validate_storage_render "$STORAGE_CHART" "$STORAGE_VERSION" "$NAMESPACE" "$SCRIPT_DIR/values/storage-values.yaml"`
after setting those paths to the selected archive/deployment directory. Use the same
values and order for rendering and installation; if adding overlays, pass that
identical ordered set through the guard too. Keep other rendered Secrets in a
protected workspace or discard rendering output. Do not run `00-setup.sh`,
`deploy-all.sh` or the numbered deployment scripts for this task: those scripts
create cluster resources. Missing dependencies remain prerequisites; do not fetch
replacement versions or describe rendering as a deployment.

```bash
#!/usr/bin/env bash
# 00-setup.sh — Create namespace, pull secret, and fetch Helm charts
set +x
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "${SCRIPT_DIR}/.env"
source "${SCRIPT_DIR}/release-profile.sh"
select_release_profile "${STORAGE_RELEASE_PROFILE:-1.3.0}" "${SELECTED_SERVICES[@]}"
CHART_DIR_ROOT="${SCRIPT_DIR}/charts/${RELEASE_PROFILE}"

echo "=== Setup: Namespace, Pull Secret, Charts ==="

case "${CHART_SOURCE:-ngc}" in
  ngc) ;;
  local) : "${CHART_SHA256_FILE:?Provide a trusted SHA256SUMS file from the artifact owner for local archives}" ;;
  *) echo "ERROR: CHART_SOURCE must be ngc or local."; exit 1 ;;
esac

# --- Acquire exact Helm charts; do not silently substitute another profile ---
mkdir -p "${CHART_DIR_ROOT}"
for CHART in "${CHARTS[@]}"; do
  NAME="${CHART%:*}"
  VERSION="${CHART#*:}"
  ARCHIVE="${CHART_DIR_ROOT}/${NAME}-${VERSION}.tgz"
  # A pre-existing cache entry has not been authenticated by this acquisition.
  # A locally calculated .sha256 sidecar is not independent source evidence.
  if [[ -e "${ARCHIVE}" || -L "${ARCHIVE}" ]]; then
    : "${CHART_SHA256_FILE:?Existing cached charts require an independently trusted checksum file; preserve them and use a fresh deployment directory otherwise}"
  else
    case "${CHART_SOURCE:-ngc}" in
      local)
        : "${LOCAL_CHART_DIR:?Set LOCAL_CHART_DIR to the exact artifact directory}"
        SOURCE_ARCHIVE="${LOCAL_CHART_DIR}/${NAME}-${VERSION}.tgz"
        [[ -f "${SOURCE_ARCHIVE}" ]] || { echo "ERROR: Exact local archive missing: ${NAME}-${VERSION}.tgz"; exit 1; }
        cp -n "${SOURCE_ARCHIVE}" "${ARCHIVE}"
        ;;
      ngc)
        # Authentication stays in the user's local NGC CLI profile. Suppress CLI
        # output that could include signed download URLs; never enable tracing.
        if NGC_RESULT="$(ngc registry chart pull "${NGC_CHART_NAMESPACE:-nvidia/omniverse}/${CHART}" \
            --dest "${CHART_DIR_ROOT}" 2>&1)"; then
          unset NGC_RESULT
        else
          case "$NGC_RESULT" in
            *403*|*401*|*"Access Denied"*) echo "ERROR: NGC denied access to ${NAME}:${VERSION}; check catalog scope and local entitlement." ;;
            *404*|*"not found"*|*"Not Found"*) echo "ERROR: NGC did not find ${NAME}:${VERSION} in the selected catalog." ;;
            *) echo "ERROR: NGC could not retrieve ${NAME}:${VERSION}; investigate locally with redacted diagnostics." ;;
          esac
          unset NGC_RESULT
          if [[ "${RELEASE_PROFILE}" == 1.3.0 ]]; then
            echo "The NGC inventory for profile 1.3.0 is released. Verify the exact catalog coordinate, local authentication/entitlement and network access; a retrieval failure does not establish publication status."
          fi
          echo "Do not paste credentials or signed download URLs in chat."
          exit 1
        fi
        ;;
      *) echo "ERROR: CHART_SOURCE must be ngc or local."; exit 1 ;;
    esac
  fi
  [[ -f "${ARCHIVE}" ]] || { echo "ERROR: Expected archive was not returned: ${NAME}-${VERSION}.tgz"; exit 1; }
  verify_chart_archive "${ARCHIVE}" "${NAME}" "${VERSION}" "${CHART_SHA256_FILE:-}" > /dev/null || exit 1
done

# Retain the independently trusted manifest and its provenance separately from
# the cache. Do not write or trust adjacent checksum sidecars. Every numbered
# deployment rechecks its archives; a previous setup run is not verification of
# bytes that may have changed since that run.

# Inspect selected Storage values before namespace/Secret changes. Do not rewrite
# an invalid endpoint automatically: resolve the exact chart's behavior first.
for CHART in "${CHARTS[@]}"; do
  if [[ "$CHART" == storage-service:* ]]; then
    validate_storage_render "$CHART_DIR_ROOT/storage-service-${STORAGE_VERSION}.tgz" \
      "$STORAGE_VERSION" "$NAMESPACE" "$SCRIPT_DIR/values/storage-values.yaml" || exit 1
  fi
done

# --- Create namespace ---
echo ">>> Creating namespace '${NAMESPACE}'..."
${KUBECTL} create namespace "${NAMESPACE}" --dry-run=client -o yaml | ${KUBECTL} apply -f -

# --- Create NGC pull secret ---
if ! ${KUBECTL} get secret ngcpull-secret -n "${NAMESPACE}" > /dev/null 2>&1; then
  : "${NGC_REGISTRY_CONFIG_FILE:?Reuse ngcpull-secret or supply a protected nvcr.io Docker config file}"
  [[ -f "${NGC_REGISTRY_CONFIG_FILE}" && -r "${NGC_REGISTRY_CONFIG_FILE}" ]] || {
    echo "ERROR: Protected registry config file unavailable."; exit 1;
  }
  echo ">>> Creating NGC pull secret from the protected local file..."
  ${KUBECTL} create secret generic ngcpull-secret \
    --type=kubernetes.io/dockerconfigjson \
    --from-file=.dockerconfigjson="${NGC_REGISTRY_CONFIG_FILE}" \
    -n "${NAMESPACE}" \
    --dry-run=client -o yaml | ${KUBECTL} apply -f -
fi

echo ">>> Verifying pull secret..."
${KUBECTL} get secret ngcpull-secret -n "${NAMESPACE}"

echo "=== DONE: Setup complete ==="
```

---

## 01-deploy-storage.sh Template (S3 example)

Set `S3_CREDENTIAL_MODE` to the identity the user selected and prepare matching
`credentials` in `values/storage-values.yaml` using the selected chart's schema.
The [published guide](https://docs.omniverse.nvidia.com/ovstorage/ovstorage-guide/latest/index.html)
and `helm show values` for Storage 1.2.0 govern `published`; the 1.2.3 backend
reference governs profile `1.3.0`. Resolve differences before generating the values;
changing the image tag alone does not migrate configuration. For EKS IRSA, use `web-identity`,
explicit `credentials.webIdentityToken` and the ServiceAccount role annotation.
Keep projected token/role environment expansion in the pod configuration; do not
generate static bucket keys. `assumeRole` can extend a non-anonymous base provider.

```bash
#!/usr/bin/env bash
# 01-deploy-storage.sh — Deploy the S3/Azure Production Storage Adapter
set +x
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "${SCRIPT_DIR}/.env"

echo "=== Deploy: Storage Service ==="

source "${SCRIPT_DIR}/release-profile.sh"
select_release_profile "${STORAGE_RELEASE_PROFILE:-1.3.0}" storage
STORAGE_CHART="${SCRIPT_DIR}/charts/${RELEASE_PROFILE}/storage-service-${STORAGE_VERSION}.tgz"
verify_chart_archive "${STORAGE_CHART}" storage-service "${STORAGE_VERSION}" "${CHART_SHA256_FILE:-}" > /dev/null

# Validate these exact values before any cluster read, credentials or upgrade.
# Helm success alone does not detect repeated schemes in the generated TOML.
validate_storage_render "$STORAGE_CHART" "$STORAGE_VERSION" "$NAMESPACE" \
  "$SCRIPT_DIR/values/storage-values.yaml" || exit 1

# --- Pre-checks ---
${KUBECTL} get secret ngcpull-secret -n "${NAMESPACE}" > /dev/null 2>&1 || \
  { echo "ERROR: ngcpull-secret not found. Run 00-setup.sh first."; exit 1; }

# --- Create static credentials only when explicitly selected ---
case "${S3_CREDENTIAL_MODE:?Set S3_CREDENTIAL_MODE to match storage-values.yaml}" in
  access-key)
    if ! ${KUBECTL} get secret "${S3_BUCKET_NAME}-bucket-secret" -n "${NAMESPACE}" > /dev/null 2>&1; then
      : "${BUCKET_ACCESS_KEY_ID_FILE:?Protected access key ID file required}"
      : "${BUCKET_SECRET_ACCESS_KEY_FILE:?Protected secret access key file required}"
      echo ">>> Creating bucket credentials Secret from protected local files..."
      ${KUBECTL} create secret generic "${S3_BUCKET_NAME}-bucket-secret" \
        --from-file=BUCKET_ACCESS_KEY_ID="${BUCKET_ACCESS_KEY_ID_FILE}" \
        --from-file=BUCKET_SECRET_ACCESS_KEY="${BUCKET_SECRET_ACCESS_KEY_FILE}" \
        -n "${NAMESPACE}" \
        --dry-run=client -o yaml | ${KUBECTL} apply -f -
    fi
    ;;
  web-identity|credentials-file|anonymous)
    echo ">>> Using the credential provider configured in storage-values.yaml."
    ;;
  *)
    echo "ERROR: Unsupported S3_CREDENTIAL_MODE."
    exit 1
    ;;
esac

# --- Deploy via Helm ---
echo ">>> Installing Storage Service..."
helm upgrade --install storage-service "${STORAGE_CHART}" \
  -f "${SCRIPT_DIR}/values/storage-values.yaml" \
  --namespace "${NAMESPACE}"

echo ">>> Waiting for rollout..."
${KUBECTL} rollout status deployment/storage-service -n "${NAMESPACE}" --timeout=180s

# --- Quick validation ---
echo ">>> Validating Storage Service..."
${KUBECTL} get pods -n "${NAMESPACE}" -l app.kubernetes.io/name=storage-service

echo "=== DONE: Storage Service deployed ==="
```

---

## 02-deploy-discovery.sh Template

Generate `discovery-values.yaml` using the selected [Discovery profile](discovery-service.md).
`published` uses static `discovery.services` with Discovery 2.3.11 and simple-nginx
1.1.0; verify the v1 catalog. Profile `1.3.0` uses Auto Discovery 1.1.1 Service annotations
and its v2 catalog. Do not pass static values to the operator or operator values to
the published chart. Validate advertised addresses from the client's network.

```bash
#!/usr/bin/env bash
# 02-deploy-discovery.sh — Deploy the Discovery Service
set +x
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "${SCRIPT_DIR}/.env"

echo "=== Deploy: Discovery Service ==="

source "${SCRIPT_DIR}/release-profile.sh"
select_release_profile "${STORAGE_RELEASE_PROFILE:-1.3.0}" discovery
DISCOVERY_ARCHIVE="${SCRIPT_DIR}/charts/${RELEASE_PROFILE}/${DISCOVERY_CHART}-${DISCOVERY_VERSION}.tgz"
verify_chart_archive "${DISCOVERY_ARCHIVE}" "${DISCOVERY_CHART}" "${DISCOVERY_VERSION}" "${CHART_SHA256_FILE:-}" > /dev/null

# Use the same ordered values for lint, rendering, and installation.
DISCOVERY_VALUES=(-f "${SCRIPT_DIR}/values/discovery-values.yaml")

# Add ingress values if the file exists
if [ -f "${SCRIPT_DIR}/values/ingress-values.yaml" ]; then
  DISCOVERY_VALUES+=(-f "${SCRIPT_DIR}/values/ingress-values.yaml")
fi

# Add OIDC config if the file exists
if [ -f "${SCRIPT_DIR}/values/oidc-config.yaml" ]; then
  DISCOVERY_VALUES+=(-f "${SCRIPT_DIR}/values/oidc-config.yaml")
fi

helm lint "${DISCOVERY_ARCHIVE}" "${DISCOVERY_VALUES[@]}"
helm template "${DISCOVERY_CHART}" "${DISCOVERY_ARCHIVE}" \
  "${DISCOVERY_VALUES[@]}" --namespace "${NAMESPACE}" > /dev/null

echo ">>> Installing Discovery Service..."
helm upgrade --install "${DISCOVERY_CHART}" "${DISCOVERY_ARCHIVE}" \
  "${DISCOVERY_VALUES[@]}" --namespace "${NAMESPACE}"

echo ">>> Waiting for rollout..."
${KUBECTL} rollout status "deployment/${DISCOVERY_CHART}" -n "${NAMESPACE}" --timeout=120s

# --- Quick validation ---
echo ">>> Validating Discovery Service..."
${KUBECTL} get pods -n "${NAMESPACE}" -l "app.kubernetes.io/name=${DISCOVERY_CHART}"

echo "=== DONE: Discovery Service deployed ==="
```

---

## 09-deploy-live-edit.sh Template

Generate only for the selected `1.3.0` deployment-script profile with the exact Live
Edit artifact available. Live Edit is absent from the published inventory; do not
silently switch a published deployment to the 1.3.0 profile. Provision Valkey separately and prepare
`values/live-edit-values.yaml` using
`references/deployment/live-edit-service.md`. Choose durability explicitly:
the chart's default checkpoint configuration cannot start.

This template uses the documented default `live-edit-env` Secret and `valkey-url`
key. Adapt it together with the values if the deployment uses another Secret.
For passwordless authentication, configure the endpoint and the selected credential
mode in the values before setting `LIVE_EDIT_VALKEY_PASSWORDLESS=true`.

```bash
#!/usr/bin/env bash
# 09-deploy-live-edit.sh - Deploy Live Edit 0.1.1
set +x
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "${SCRIPT_DIR}/.env"
source "${SCRIPT_DIR}/release-profile.sh"
select_release_profile "${STORAGE_RELEASE_PROFILE:-1.3.0}" live-edit
CHART_DIR="${SCRIPT_DIR}/charts/${RELEASE_PROFILE}/live-edit-service-${LIVE_EDIT_VERSION}.tgz"
VALUES_FILE="${SCRIPT_DIR}/values/live-edit-values.yaml"

echo "=== Deploy: Live Edit Service ==="
[[ -f "${CHART_DIR}" && -f "${VALUES_FILE}" ]] || {
  echo "ERROR: Fetch the chart and prepare live-edit-values.yaml first."
  exit 1
}
verify_chart_archive "${CHART_DIR}" live-edit-service "${LIVE_EDIT_VERSION}" "${CHART_SHA256_FILE:-}" > /dev/null
${KUBECTL} get secret ngcpull-secret -n "${NAMESPACE}" > /dev/null 2>&1 || {
  echo "ERROR: ngcpull-secret not found. Run 00-setup.sh first."
  exit 1
}
case "${LIVE_EDIT_VALKEY_PASSWORDLESS:-false}" in
  true)
    [[ -z "${LIVE_EDIT_VALKEY_URL_FILE:-}" ]] || {
      echo "ERROR: Select either URL credentials or passwordless authentication."
      exit 1
    }
    ;;
  false)
    if [[ -n "${LIVE_EDIT_VALKEY_URL_FILE:-}" ]]; then
      echo ">>> Creating the Valkey connection Secret..."
      ${KUBECTL} create secret generic live-edit-env \
        --from-file=valkey-url="${LIVE_EDIT_VALKEY_URL_FILE}" \
        -n "${NAMESPACE}" --dry-run=client -o yaml |
        ${KUBECTL} apply -f -
    else
      ${KUBECTL} get secret live-edit-env -n "${NAMESPACE}" > /dev/null 2>&1 || {
        echo "ERROR: Provide LIVE_EDIT_VALKEY_URL_FILE or an existing live-edit-env Secret."
        exit 1
      }
    fi
    ;;
  *)
    echo "ERROR: LIVE_EDIT_VALKEY_PASSWORDLESS must be true or false."
    exit 1
    ;;
esac

# Use the same ordered values for validation and installation.
VALUES_ARGS=(-f "${VALUES_FILE}")
if [[ -f "${SCRIPT_DIR}/values/ingress-values.yaml" ]]; then
  VALUES_ARGS+=(-f "${SCRIPT_DIR}/values/ingress-values.yaml")
fi
helm lint "${CHART_DIR}" --namespace "${NAMESPACE}" "${VALUES_ARGS[@]}"
helm template live-edit-service "${CHART_DIR}" \
  --namespace "${NAMESPACE}" "${VALUES_ARGS[@]}" > /dev/null
helm upgrade --install live-edit-service "${CHART_DIR}" \
  --namespace "${NAMESPACE}" "${VALUES_ARGS[@]}"
${KUBECTL} rollout status deployment/live-edit-service \
  -n "${NAMESPACE}" --timeout=300s

echo "=== DONE: Live Edit deployed; complete client and recovery checks ==="
```

Include Auto Discovery registration in `live-edit-values.yaml` before installation:

```yaml
service:
  annotations:
    discovery.omniverse.nvidia.com/enabled: "true"
    discovery.omniverse.nvidia.com/grpc-port: "50001"
```

Use `references/deployment/discovery-service.md` for visibility and external
endpoint overrides. Validate `/api/v2/services`, schema version 2, and the
advertised gRPC endpoint from the client's network.

## 99-validate.sh Template

The pod, capabilities, health and Ping probes below report readiness. The separate
functional helper must pass before reporting a Storage roundtrip. Exit 1 indicates
a failed check; exit 2 indicates an incomplete functional check with missing prerequisites.

```bash
#!/usr/bin/env bash
# 99-validate.sh — Post-deployment validation
set +x
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "${SCRIPT_DIR}/.env"

echo "=== Post-Deployment Validation ==="
source "${SCRIPT_DIR}/release-profile.sh"
select_release_profile "${STORAGE_RELEASE_PROFILE:-1.3.0}" "${SELECTED_SERVICES[@]}"
PASS=0
FAIL=0
BLOCKED=0

check() {
  local name="$1"
  shift
  echo ""
  echo "--- Checking: ${name} ---"
  if "$@" > /dev/null 2>&1; then
    echo "  PASS: ${name}"
    PASS=$((PASS + 1))
  else
    echo "  FAIL: ${name}"
    # Do not print command arguments: they can contain credentials.
    FAIL=$((FAIL + 1))
  fi
}

# Execute arguments directly; never reinterpret cluster values as shell code.
pods_running() {
  ${KUBECTL} get pods -n "$1" -l "app.kubernetes.io/name=$2" \
    -o jsonpath='{.items[0].status.phase}' | grep -q Running
}

live_ready() {
  grpcurl -plaintext -connect-timeout 10 -max-time 15 \
    -d '{"service":"nvidia.omniverse.live.v1alpha.LiveService"}' \
    127.0.0.1:15001 grpc.health.v1.Health/Check | grep -q '"SERVING"'
}

wait_for_forward() {
  local pid="$1" log="$2" port="$3" attempt
  for attempt in {1..100}; do
    kill -0 "$pid" 2>/dev/null || return 1
    if grep -q "^Forwarding from 127\.0\.0\.1:${port} -> " "$log"; then
      return 0
    fi
    sleep 0.1
  done
  return 1
}

# Own the forwarding processes and private logs until script exit.
FORWARD_DIR=$(mktemp -d)
FORWARD_PIDS=()
cleanup_forwards() {
  local pid
  for pid in "${FORWARD_PIDS[@]}"; do
    kill "$pid" 2>/dev/null || true
    wait "$pid" 2>/dev/null || true
  done
  rm -f "${FORWARD_DIR}/discovery.log" "${FORWARD_DIR}/storage.log" "${FORWARD_DIR}/live-edit.log" "${FORWARD_DIR}/workload.json" "${FORWARD_DIR}/catalog.json"
  rmdir "${FORWARD_DIR}" 2>/dev/null || true
}
trap cleanup_forwards EXIT

# Check only the selected plan. A partial stack must not require unrelated services.
blocked() { echo "  BLOCKED: $1"; BLOCKED=$((BLOCKED + 1)); }
failed() { echo "  FAIL: $1"; FAIL=$((FAIL + 1)); }
if (( ${#SELECTED_SERVICES[@]} == 0 )); then
  blocked "Select at least one task before validation."
  echo "Validation Complete: ${PASS} passed, ${FAIL} failed, ${BLOCKED} blocked"
  exit 2
fi
if [[ ! "${NAMESPACE:-}" =~ ^[a-z0-9]([-a-z0-9]*[a-z0-9])?$ || ${#NAMESPACE} -gt 63 ]]; then
  blocked "Select the actual namespace before execution; placeholders are preparation only."
  echo "Validation Complete: ${PASS} passed, ${FAIL} failed, ${BLOCKED} blocked"
  exit 2
fi
HELPER_READY=false
if command -v python3 >/dev/null 2>&1 && [[ -f "${SCRIPT_DIR}/validate_deployment.py" ]]; then
  HELPER_READY=true
else
  blocked "Python 3 and the packaged validate_deployment.py helper are required."
fi
required_charts=()
for entry in "${CHARTS[@]}"; do required_charts+=("${entry%%:*}"); done
if has_task contour; then required_charts+=(contour); fi
for chart in "${required_charts[@]}"; do
  mapped=false
  for entry in "${VALIDATION_WORKLOADS[@]}"; do
    IFS='|' read -r owner ns resource extra <<< "$entry"
    [[ "$owner" == "$chart" ]] || continue
    mapped=true
    if [[ -n "$extra" || ! "$ns" =~ ^[a-z0-9]([-a-z0-9]*[a-z0-9])?$ ||
          ! "$resource" =~ ^(deployment|statefulset|daemonset|job|pod)/[a-z0-9]([-a-z0-9.]*[a-z0-9])?$ ]]; then
      blocked "Invalid workload mapping for ${chart}; regenerate from rendered manifests."
      continue
    fi
    if ! ${KUBECTL} get "$resource" -n "$ns" --ignore-not-found -o json >"${FORWARD_DIR}/workload.json" 2>/dev/null; then
      blocked "Cannot inspect selected ${chart} workload; verify context, access and connectivity."
    elif [[ ! -s "${FORWARD_DIR}/workload.json" ]]; then
      failed "Selected ${chart} workload is missing: ${resource}"
    elif "$HELPER_READY"; then
      check "Selected ${chart} workload ready: ${resource}" \
        python3 "${SCRIPT_DIR}/validate_deployment.py" workload <"${FORWARD_DIR}/workload.json"
    fi
  done
  "$mapped" || blocked "Missing rendered workload mapping for selected ${chart}."
done

# --- Discovery catalog, only when selected ---
DISCOVERY_FORWARD_READY=false
if has_task discovery; then
  expected=()
  expectation_complete=true
  for entry in "${VALIDATION_DISCOVERY_NAMES[@]}"; do
    name="${entry#*=}"
    if [[ "$entry" != *=* || -z "$name" || "$name" == *'<'* ]]; then
      expectation_complete=false
    else
      expected+=(--expected "$name")
    fi
  done
  # Selected API components must have their registration expectations recorded.
  for chart in storage-service event-aggregation-service event-consumer-service permission-service microsoft-graph-userinfo-service live-edit-service thumbnail-service; do
    has_chart "$chart" || continue
    registered=false
    for entry in "${VALIDATION_DISCOVERY_NAMES[@]}"; do
      [[ "${entry%%=*}" != "$chart" ]] || registered=true
    done
    "$registered" || expectation_complete=false
  done
  if (( ${#expected[@]} == 0 )) || ! "$expectation_complete"; then
    blocked "Expected Discovery names for the selected API services are incomplete."
  elif [[ ! "${VALIDATION_DISCOVERY_RESOURCE:-}" =~ ^service/[a-z0-9]([-a-z0-9]*[a-z0-9])?$ ]]; then
    blocked "Select the actual Discovery service/name before forwarding."
  else
    # Verify the external client catalog; current internal port 8080 advertises cluster DNS.
    discovery_port=8081
    [[ "$RELEASE_PROFILE" != published ]] || discovery_port=8080
    ${KUBECTL} port-forward --address 127.0.0.1 -n "${NAMESPACE}" \
      "${VALIDATION_DISCOVERY_RESOURCE}" "18080:${discovery_port}" >"${FORWARD_DIR}/discovery.log" 2>&1 &
    PF_PID=$!
    FORWARD_PIDS+=("${PF_PID}")
    if wait_for_forward "${PF_PID}" "${FORWARD_DIR}/discovery.log" 18080; then
      DISCOVERY_FORWARD_READY=true
      if curl -q -sf --connect-timeout 5 --max-time 15 "http://127.0.0.1:18080${DISCOVERY_API_PATH}" >"${FORWARD_DIR}/catalog.json"; then
        schema=2
        [[ "$RELEASE_PROFILE" != published ]] || schema=1
        if "$HELPER_READY"; then
          check "Discovery schema and all expected services" \
            python3 "${SCRIPT_DIR}/validate_deployment.py" catalog --schema "$schema" "${expected[@]}" <"${FORWARD_DIR}/catalog.json"
        fi
      else
        failed "Discovery catalog request failed."
      fi
    else
      failed "Discovery port-forward unavailable; catalog unverified."
    fi
  fi
fi

# --- Live Edit readiness (functional checks remain separate) ---
if has_task live-edit; then
  if [[ ! "${VALIDATION_LIVE_EDIT_RESOURCE:-}" =~ ^service/[a-z0-9]([-a-z0-9]*[a-z0-9])?$ ]]; then
    blocked "Select the actual Live Edit service/name for readiness and Ping."
  else
  FORWARD_LOG="${FORWARD_DIR}/live-edit.log"
  ${KUBECTL} port-forward --address 127.0.0.1 -n "${NAMESPACE}" \
    "${VALIDATION_LIVE_EDIT_RESOURCE}" 15001:50001 19090:9090 >"${FORWARD_LOG}" 2>&1 &
  PF_LIVE=$!
  FORWARD_PIDS+=("${PF_LIVE}")
  if ! wait_for_forward "${PF_LIVE}" "${FORWARD_LOG}" 15001 || \
     ! wait_for_forward "${PF_LIVE}" "${FORWARD_LOG}" 19090; then
    echo "  FAIL: Live Edit port-forward did not bind both loopback ports; no token sent."
    FAIL=$((FAIL + 1))
  else
    check "Live Edit metrics endpoint responds" \
      curl -sf --connect-timeout 5 --max-time 15 http://127.0.0.1:19090/metrics
    if command -v grpcurl > /dev/null 2>&1; then
      check "Live Edit readiness is SERVING" \
        live_ready
      if [[ -n "${LIVE_EDIT_AUTH_TOKEN_FILE:-}" ]]; then
        # grpcurl expands a literal environment reference inside its process.
        # No secret value is passed in argv; do not enable tracing or verbose logs.
        echo "--- Checking: Live Edit authenticated Ping ---"
        if kill -0 "${PF_LIVE}" 2>/dev/null && (
          set +x
          [[ -f "${LIVE_EDIT_AUTH_TOKEN_FILE}" && -r "${LIVE_EDIT_AUTH_TOKEN_FILE}" ]] || exit 1
          LIVE_EDIT_AUTH_TOKEN="$(< "${LIVE_EDIT_AUTH_TOKEN_FILE}")"
          [[ -n "${LIVE_EDIT_AUTH_TOKEN}" ]] || exit 1
          export LIVE_EDIT_AUTH_TOKEN
          grpcurl -plaintext -connect-timeout 10 -max-time 15 -expand-headers \
            -rpc-header 'authorization: Bearer ${LIVE_EDIT_AUTH_TOKEN}' -d '{}' \
            127.0.0.1:15001 nvidia.omniverse.live.v1alpha.LiveService/Ping
        ) > /dev/null 2>&1; then
          echo "  PASS: Live Edit authenticated Ping"
          PASS=$((PASS + 1))
        else
          echo "  FAIL: Live Edit authenticated Ping"
          FAIL=$((FAIL + 1))
        fi
      else
        blocked "LIVE_EDIT_AUTH_TOKEN_FILE not set; authenticated Ping unverified."
      fi
    else
      blocked "grpcurl unavailable; Live Edit readiness and Ping unverified."
    fi
  fi
  echo "  NOTE: These checks do not establish base-asset access, edit delivery or recovery."
  echo "  REQUIRED: Record authenticated smoke-test and two-client editing results."
  echo "  REQUIRED: With checkpoints enabled, verify backup and isolated recovery separately."
  fi
fi

# --- Functional Storage operation (distinct from readiness above) ---
if has_task storage; then
echo "=== Functional Storage write/read ==="
if [[ "${VALIDATION_ALLOW_WRITE:-no}" != yes ]]; then
  echo "  BLOCKED: authorize a disposable resource prefix and set VALIDATION_ALLOW_WRITE=yes."
  BLOCKED=$((BLOCKED + 1))
elif [[ ! -f "${SCRIPT_DIR}/validate_storage.py" ]] || ! command -v python3 > /dev/null 2>&1; then
  echo "  BLOCKED: copy the packaged validate_storage.py helper and provide Python 3."
  BLOCKED=$((BLOCKED + 1))
else
  # Export references only; the helper reads private token files without printing them.
  export VALIDATION_ALLOW_WRITE VALIDATION_DISCOVERY_URL VALIDATION_STORAGE_SERVICE
  export VALIDATION_STORAGE_BASE_URL VALIDATION_RESOURCE_PREFIX VALIDATION_AUTH_MODE
  export VALIDATION_TOKEN_FILE VALIDATION_DISCOVERY_TOKEN_FILE
  if python3 "${SCRIPT_DIR}/validate_storage.py"; then
    PASS=$((PASS + 1))
  else
    functional_exit=$?
    if [[ "$functional_exit" == 2 ]]; then
      BLOCKED=$((BLOCKED + 1))
    else
      FAIL=$((FAIL + 1))
    fi
  fi
fi

fi

# Run only explicitly selected outcome scripts, never arbitrary directory contents.
for task in "${SELECTED_SERVICES[@]}"; do
  case "$task" in storage|discovery) continue ;; esac
  outcome="${SCRIPT_DIR}/validate-${task}.sh"
  if [[ ! -f "$outcome" ]]; then
    blocked "Selected ${task} functional outcome has no validation script."
  elif bash "$outcome"; then
    PASS=$((PASS + 1))
  else
    outcome_exit=$?
    if [[ "$outcome_exit" == 2 ]]; then
      blocked "Selected ${task} functional outcome has missing prerequisites."
    else
      failed "Selected ${task} functional outcome failed."
    fi
  fi
done

# --- Summary ---
echo ""
echo "==========================================="
echo "  Validation Complete: ${PASS} passed, ${FAIL} failed, ${BLOCKED} blocked"
echo "==========================================="

if [ ${FAIL} -gt 0 ]; then
  echo ""
  echo "Some checks failed. Debug with:"
  echo "  ${KUBECTL} describe pod <pod-name> -n ${NAMESPACE}"
  echo "  ${KUBECTL} logs -f deployment/<service> -n ${NAMESPACE}"
  exit 1
fi
if [ ${BLOCKED} -gt 0 ]; then
  echo "Validation is incomplete; readiness results are not a completed deployment test."
  exit 2
fi
```

---

## deploy-all.sh Template

```bash
#!/usr/bin/env bash
# deploy-all.sh — Deploy selected tasks in dependency order
set +x
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "============================================="
echo "  Omniverse Storage APIs — Selected Deployment"
echo "============================================="
echo ""

# Check .env exists
if [ ! -f "${SCRIPT_DIR}/.env" ]; then
  echo "ERROR: .env file not found."
  echo "Copy .env.example to .env and fill in your values:"
  echo "  cp .env.example .env"
  exit 1
fi

source "${SCRIPT_DIR}/.env"
if (( ${#SELECTED_SERVICES[@]} == 0 )); then
  echo "ERROR: Select at least one task before deployment." >&2
  exit 2
fi
if [[ ! "${NAMESPACE:-}" =~ ^[a-z0-9]([-a-z0-9]*[a-z0-9])?$ || ${#NAMESPACE} -gt 63 ]]; then
  echo "ERROR: Select an actual namespace before execution; placeholders are preparation only." >&2
  exit 2
fi
echo "Namespace: ${NAMESPACE}"
source "${SCRIPT_DIR}/release-profile.sh"
select_release_profile "${STORAGE_RELEASE_PROFILE:-1.3.0}" "${SELECTED_SERVICES[@]}"
echo "Release profile: ${RELEASE_PROFILE}"
echo "kubectl:   ${KUBECTL}"
echo ""

# Run only selected tasks and dependencies already selected by the release profile.
# Retained files from an earlier, larger deployment are not execution authority.
if has_task migration; then
  echo "ERROR: Prepare migration with its separate guarded migration workflow; deploy-all does not execute data migration." >&2
  exit 1
fi
scripts=()
# A Contour-only task does not need the NGC namespace/registry setup.
(( ${#CHARTS[@]} == 0 )) || scripts+=(00-setup.sh)
has_task contour && scripts+=(05-deploy-contour.sh)
has_chart envoy-auth-extension && scripts+=(06-deploy-auth.sh)
has_chart permission-service && scripts+=(10-deploy-permissions.sh)
has_chart microsoft-graph-userinfo-service && scripts+=(11-deploy-userinfo.sh)
has_chart storage-service && scripts+=(01-deploy-storage.sh)
has_chart "${DISCOVERY_CHART}" && scripts+=(02-deploy-discovery.sh)
has_chart rabbitmq && scripts+=(03-deploy-rabbitmq.sh)
if has_chart event-aggregation-service || has_chart event-consumer-service; then
  scripts+=(04-deploy-notifications.sh)
fi
has_chart permission-ui && scripts+=(12-deploy-permission-ui.sh)
has_chart storage-navigator && scripts+=(07-deploy-navigator.sh)
has_chart live-edit-service && scripts+=(09-deploy-live-edit.sh)
has_chart thumbnail-service && scripts+=(13-deploy-thumbnail.sh)
has_chart storage-api-integration-tests && scripts+=(08-deploy-integration-tests.sh)

# Validate the whole selected plan before any script can mutate the deployment.
for script in "${scripts[@]}" 99-validate.sh; do
  if [[ ! -f "${SCRIPT_DIR}/${script}" ]]; then
    echo "ERROR: Missing selected deployment script: ${script}" >&2
    exit 1
  fi
done
for script in "${scripts[@]}"; do
  echo ""
  echo ">>> Running ${script}..."
  bash "${SCRIPT_DIR}/${script}"
done

# Always run validation last
echo ""
echo ">>> Running validation..."
bash "${SCRIPT_DIR}/99-validate.sh"

echo ""
echo "============================================="
echo "  Deployment Complete"
echo "============================================="
```

---

## Usage in the Skill

When a developer asks for deployment (Step 5 — Deploy Method):

1. **Always generate**: `.env.example`, `.env` (with nonsecret user inputs and
   placeholders for locally supplied credentials), `.gitignore`, `release-profile.sh`,
   per-service values YAML files, and numbered deploy scripts for the selected services.
   Include `deploy-all.sh`, `99-validate.sh`, the packaged `validate_deployment.py`
   and `validate_storage.py`, and selected service outcome scripts. Derive workload
   mappings from all rendered workloads and Discovery names from registrations.
   Require actual context/namespace before execution; labelled placeholders are
   allowed when preparing examples.

2. **Automated deploy**: Execute `deploy-all.sh` only when deployment is authorized
   for the selected context, namespace and resources. It invokes the selected scripts
   in dependency order and runs validation last; preserve each step's observed result.

3. **Preparation or manual deploy**: Generate the complete requested deployment and
   functional-validation logic without executing it. For preparation-only delivery,
   require an explicit execution opt-in and check required input variables before
   any cluster/backend operation. Missing inputs are named, guarded variables;
   unsupported or unverified operations remain specifically blocked. Do not replace
   the whole script with an unconditional exit or only render Helm templates.
   Check syntax and read back the generated files locally, then explain which
   operations the user could authorize later and which prerequisites remain missing.
   An explicit prohibition on preparing an operation still applies.

4. **Adapt the templates**: These are starting points. Adjust based on:
   - The developer's selected services (omit scripts for unselected services)
   - Generate every selected script named by the orchestrator; never infer selection from files left in the directory. Reuse existing dependencies when supplied; selecting notifications adds RabbitMQ. Collect other missing dependencies explicitly.
   - Keep the required independently trusted checksum verification in every numbered chart deployment, including RabbitMQ and other dependencies, before any cluster call. Recheck each exact archive immediately before use; successful setup or a self-generated sidecar does not replace this check.
   - Their cluster type (replace `kubectl` default with `microk8s kubectl` if MicroK8s)
   - Their storage backend (S3 vs Azure — different secrets and values)
   - Whether ingress/auth are selected (add or omit layered values files)
   - When Live Edit is selected, collect the backing-store endpoint and identity,
     durability, Storage endpoint and network exposure. Generate its script and
     values; run Live Edit before integration tests so they can discover it.

5. **Release profile**: Default to `1.3.0` for an unspecified current-release request; retain
   `published` only when the user selects the fixed previous-release inventory. Keep chart names, chart versions and image names/tags separate using
   [release selection](../../GUIDE.md#release-selection). Reject Live Edit, Thumbnail
   and migration requests under `published`. Generate each selected service's values
   from the matching chart schema. For an explicit offline or staging task, use authorized staging
   or exact local artifacts and report their provenance and actual acquisition results.

6. **Image overrides and smoke checks**: Inspect the selected archive's values;
   chart `appVersion` is not a reliable image-tag selector. The published Storage,
   Discovery and event-service charts default their smoke-test image to `1.0.1`,
   while the supplied published inventory specifies `1.0.7`. When enabling their
   smoke checks, set `smokeTest.image.tag` to the profile's `SMOKE_TEST_VERSION`.
   For selected charts, verify that value path in each exact artifact before applying
   the `1.0.9` pin; do not assume older and newer schemas are interchangeable.

---

## Optional: Observability Values Template

Generate a values fragment **for each selected service** using the
[monitoring task route](../operations/monitoring.md). Do not apply Storage logging
keys to the event services or enable old `telemetry` alongside a new export mode.
The Storage Service 1.2.3 [observability definition](https://docs.omniverse.nvidia.com/ovstorage/storage-service/1.2.3/helm/observability.html)
verifies this Prometheus-only example:

```yaml
# Storage Service 1.2.3 only; select Prometheus instead of OTLP metrics.
service:
  metrics:
    enabled: true
    port: 8013
observability:
  metrics:
    enabled: false
config:
  logging:
    level: info
    # extraTargets: "hyper=warn"
    # backtrace: "0"   # supported strings: "0", "1", "full"
```

For OTLP metrics instead, enable `observability.metrics` with its required
`endpoint.grpc`; it takes precedence over Prometheus. For notifications, follow
the current service's independent metrics/tracing blocks and preserve its
signal-specific requirements. Keep collector addresses as unresolved deployment
inputs until the caller supplies them.

---

## Scalability Notes for storage-values.yaml

When generating `values/storage-values.yaml`, include these comments and optional config blocks to surface critical scalability constraints from the developer guide:

```yaml
# --- Scaling ---
# Size replicas from measured request rate, object sizes, memory and backend limits.
# replicaCount: 1
# replicaMinCount: 1
# replicaScalingFactor: 1
# Formula: max(replicaMinCount, ceil(replicaCount / replicaScalingFactor))
#
# Multiple consumers compete for backend events. Use shared Redis/Valkey L2
# invalidation or account for per-replica cache staleness; see scalability guidance.

# --- Caching (optional) ---
# config:
#   smallObjectCache:
#     timeToLive: 300       # seconds — cache TTL for small objects
#   statCache:
#     timeToLive: "1m"      # example duration, not the default
#     invalidateOnUpdate: true
#   listCache:
#     timeToLive: "1m"      # example duration, not the default
#     invalidateOnUpdate: true
```
