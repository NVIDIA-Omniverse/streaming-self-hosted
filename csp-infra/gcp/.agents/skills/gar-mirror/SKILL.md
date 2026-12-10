---
name: gar-mirror
description: Mirror every KAS/NVCF manifest image and optional Helm OCI chart from NGC into Google Artifact Registry using generated regsync config, driven by the image-manifest SBOM. Use after the gar repository exists and before a self-managed NVCF install on GKE.
version: "1.0.0"
author: NVIDIA Omniverse Streaming
tags: ["gcp", "artifact-registry", "regsync", "nvcf"]
tools: ["Shell", "Read", "Write"]
metadata:
  author: "NVIDIA Omniverse Streaming"
---

<!-- SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved. -->
<!-- SPDX-License-Identifier: CC-BY-4.0 AND Apache-2.0 -->

# Artifact Registry Mirror

## Purpose

Populate Google Artifact Registry from `image-manifest/manifest.yaml` before
installing the NVCF self-managed stack on GKE. The manifest is the source of
truth: mirror every non-helm `image:tag` entry, and mirror `helm-*` OCI chart
artifacts when `INCLUDE_HELM_CHARTS=true` (default).

Use this after `gar` has created the repository. Do not use this skill for
Terraform, GKE creation, NVCF installation, function deploys, or stream
validation. This is the GCP counterpart of AWS `ecr-mirror` and Azure
`acr-mirror`; the manifest walk, source-registry resolution, skip list, and
collision preflight are identical.

## Inputs

Required:

| Variable | Description |
|---|---|
| `GCP_PROJECT_ID` | Project that owns the Artifact Registry repository. Domain-scoped IDs are not supported. |
| `GCP_REGION` | Repository location, for example `us-east5`. |
| `CLUSTER_NAME` | Default repository ID when `TARGET_REPOSITORY` is unset. |

Optional:

| Variable | Default | Description |
|---|---|---|
| `NGC_API_KEY` / `NGC_API_KEY_FILE` | unset | Required only when `DRY_RUN=false`. Prefer `NGC_API_KEY_FILE` (mode-600 file); never print the key. |
| `TARGET_REPOSITORY` | `${CLUSTER_NAME}` | Base path. Its first segment is the Artifact Registry repository ID. Trailing slashes are removed. |
| `GAR_REPOSITORY` | first segment of `TARGET_REPOSITORY` | Artifact Registry repository ID. |
| `TARGET_IMAGE_REPOSITORY` | `${TARGET_REPOSITORY}` | Path prefix for images; must start with `GAR_REPOSITORY`. |
| `TARGET_CHART_REPOSITORY` | `${TARGET_REPOSITORY}/charts` | Path prefix for charts; must start with `GAR_REPOSITORY` and differ from the image prefix. |
| `MANIFEST_PATH` | `${REPO_ROOT}/image-manifest/manifest.yaml` | Manifest source of truth. |
| `SOURCE_REGISTRY_CONFIG` | beside `MANIFEST_PATH` | Source registry resolver. |
| `INCLUDE_HELM_CHARTS` | `true` | Include `helm-*` chart artifacts. |
| `INCLUDE_GROUPS` | empty | Comma-separated manifest groups to mirror; empty means all. |
| `SKIP_KEYS` | `nvcf-stack` | Manifest keys skipped by name because they are not OCI artifacts (`nvcf-stack` is an SBOM umbrella label). |
| `REGSYNC_PARALLEL` | `4` | Parallel copy count. |
| `DRY_RUN` | `false` | Generate config and inventory without touching the registry. |

Never print NGC API keys, access tokens, OpenBao tokens, kubeconfig contents,
or other secrets. The generated regsync file uses environment placeholders
only: `{{env "NGC_API_KEY"}}` and `{{env "GAR_PASSWORD"}}`.

## Target Paths

```text
image: <GCP_REGION>-docker.pkg.dev/<GCP_PROJECT_ID>/<TARGET_IMAGE_REPOSITORY>/<image>:<tag>
chart: <GCP_REGION>-docker.pkg.dev/<GCP_PROJECT_ID>/<TARGET_CHART_REPOSITORY>/<chart>:<tag>
```

Artifact Registry creates image paths inside the repository on push, so unlike
ECR there is no per-image repository to create. The repository itself is owned
by Terraform (`gar`); this skill fails if it is missing instead of creating it
out of band.

For an OCI source chart, `<chart>` is the manifest's `helm-*` artifact name.
For an HTTP source chart, `<chart>` drops the `helm-` prefix.

## Source Registry Resolution

Identical to `ecr-mirror`: `image-manifest/source-registry-config.yaml` is the
primary resolver; manifest groups map to plugin keys by replacing hyphens with
underscores, except `storage-api`, which tries `storage_service` then
`storage_api`. Only when the config file is missing, fall back to
`NGC_SOURCE_REGISTRY_<group>` (or legacy `NGC_SOURCE_REPO_<group>` with
`NGC_SOURCE_REGISTRY` as host, default `nvcr.io`).

Per-component overrides follow Azure `acr-mirror`:

- `component_source_registries.<name>`: pull this image or chart from its
  upstream registry (KAI Scheduler, Grove, Dynamo, NATS, alpine `k8s`).
- `component_chart_names.<name>`: the published chart name when it differs
  from the manifest key; the target path uses the published name.
- `source_only_components`: charts installed from the extracted release bundle;
  they are skipped.

Use the `source-registry-config.yaml` your NGC keys are entitled to. Internal
staging checkouts point the NVCF planes at
`nvcr.io/0651155215864979/ncp-dev` because `nvcr.io/nvidia/nvcf` charts and
third-party images are not entitled to (or published for) internal keys; a
public release checkout points at `nvcr.io/nvidia/nvcf`. NGC answers
`unauthorized` for both "no access" and some "does not exist" cases, so an
identical failure set across different keys means the source path is wrong,
not the key.

Plugins that set `helm_repo_url` (for example `ucc`, `ddcs`, `ovdc`,
`storage_api`) serve charts over an HTTP Helm repo. Those charts are
`helm pull`ed over HTTP and `helm push`ed to Artifact Registry instead of being
OCI-copied by regsync.

## Authentication

Artifact Registry accepts an OAuth access token as the password for user
`oauth2accesstoken`. Tokens from `gcloud auth print-access-token` last about
60 minutes. A full mirror usually finishes inside that window; if it does not,
re-run the script - regsync skips digests that are already present, and the
script fetches a fresh token each run. The caller needs
`roles/artifactregistry.writer` on the repository.

## Mirror Script

Generate `generated/gar-mirror.sh`. It writes:

- `generated/gar-regsync.yaml`
- `generated/gar-inventory.tsv`
- `generated/gar-helm-http.tsv`

```bash
#!/bin/bash
set -euo pipefail

command -v yq >/dev/null 2>&1 || { echo "ERROR: yq not installed" >&2; exit 1; }

: "${GCP_PROJECT_ID:?Set GCP_PROJECT_ID}"
: "${GCP_REGION:?Set GCP_REGION}"
: "${CLUSTER_NAME:?Set CLUSTER_NAME}"
if [[ "$GCP_PROJECT_ID" == *:* ]]; then
  echo "ERROR: domain-scoped project IDs are not supported" >&2
  exit 1
fi

strip_slashes() { local v="$1"; while [[ "$v" == */ ]]; do v="${v%/}"; done; printf '%s' "$v"; }
TARGET_REPOSITORY="$(strip_slashes "${TARGET_REPOSITORY:-$CLUSTER_NAME}")"
[[ -n "$TARGET_REPOSITORY" ]] || { echo "ERROR: TARGET_REPOSITORY is empty. Set it or CLUSTER_NAME." >&2; exit 1; }
GAR_REPOSITORY="${GAR_REPOSITORY:-${TARGET_REPOSITORY%%/*}}"
TARGET_IMAGE_REPOSITORY="$(strip_slashes "${TARGET_IMAGE_REPOSITORY:-$TARGET_REPOSITORY}")"
TARGET_CHART_REPOSITORY="$(strip_slashes "${TARGET_CHART_REPOSITORY:-${TARGET_REPOSITORY}/charts}")"
if [[ ! "$GAR_REPOSITORY" =~ ^[a-z][a-z0-9-]{0,62}$ ]]; then
  echo "ERROR: GAR_REPOSITORY '$GAR_REPOSITORY' must be lowercase letters, digits, hyphens, starting with a letter (max 63)." >&2
  exit 1
fi
for p in "$TARGET_IMAGE_REPOSITORY" "$TARGET_CHART_REPOSITORY"; do
  if [[ -z "$p" || "${p%%/*}" != "$GAR_REPOSITORY" ]]; then
    echo "ERROR: prefix '$p' must be non-empty and start with GAR_REPOSITORY '$GAR_REPOSITORY'." >&2
    exit 1
  fi
done
if [[ "$TARGET_IMAGE_REPOSITORY" == "$TARGET_CHART_REPOSITORY" ]]; then
  echo "ERROR: TARGET_IMAGE_REPOSITORY and TARGET_CHART_REPOSITORY must differ." >&2
  exit 1
fi

REPO_ROOT="${REPO_ROOT:-$(pwd)}"
MANIFEST_PATH="${MANIFEST_PATH:-$REPO_ROOT/image-manifest/manifest.yaml}"
SOURCE_REGISTRY_CONFIG="${SOURCE_REGISTRY_CONFIG:-$(dirname "$MANIFEST_PATH")/source-registry-config.yaml}"
INCLUDE_HELM_CHARTS="${INCLUDE_HELM_CHARTS:-true}"
INCLUDE_GROUPS="${INCLUDE_GROUPS:-}"
REGSYNC_PARALLEL="${REGSYNC_PARALLEL:-4}"
DRY_RUN="${DRY_RUN:-false}"
SKIP_KEYS="${SKIP_KEYS:-nvcf-stack}"
IFS=',' read -ra SKIP_KEYS_ARR <<< "$SKIP_KEYS"

mkdir -p "$REPO_ROOT/generated"
CONFIG="$REPO_ROOT/generated/gar-regsync.yaml"
INVENTORY="$REPO_ROOT/generated/gar-inventory.tsv"
HELM_HTTP="$REPO_ROOT/generated/gar-helm-http.tsv"
GAR_HOST="${GCP_REGION}-docker.pkg.dev"
GAR_PREFIX="${GAR_HOST}/${GCP_PROJECT_ID}"

[[ -f "$MANIFEST_PATH" ]] || { echo "ERROR: manifest not found at $MANIFEST_PATH" >&2; exit 1; }

plugin_for_group() {
  case "$1" in
    storage-api) printf '%s\n' storage_service storage_api ;;
    *) printf '%s\n' "${1//-/_}" ;;
  esac
}
env_name() { printf '%s' "$1" | tr -c '[:alnum:]' '_'; }

source_registry_for_group() {
  local group="$1" plugin value var
  if [[ -f "$SOURCE_REGISTRY_CONFIG" ]]; then
    while IFS= read -r plugin; do
      value="$(yq -r ".upstream_plugins.\"$plugin\".source_registry // \"\"" "$SOURCE_REGISTRY_CONFIG")"
      if [[ -n "$value" && "$value" != "null" ]]; then printf '%s' "${value%/}"; return 0; fi
    done < <(plugin_for_group "$group")
    return 1
  fi
  var="NGC_SOURCE_REGISTRY_$(env_name "$group")"; value="${!var:-}"
  if [[ -n "$value" ]]; then printf '%s' "${value%/}"; return 0; fi
  var="NGC_SOURCE_REPO_$(env_name "$group")"; value="${!var:-}"
  if [[ -n "$value" ]]; then printf '%s/%s' "${NGC_SOURCE_REGISTRY:-nvcr.io}" "${value#/}"; return 0; fi
  return 1
}

helm_repo_url_for_group() {
  local group="$1" plugin value
  [[ -f "$SOURCE_REGISTRY_CONFIG" ]] || return 0
  while IFS= read -r plugin; do
    value="$(yq -r ".upstream_plugins.\"$plugin\".helm_repo_url // \"\"" "$SOURCE_REGISTRY_CONFIG")"
    if [[ -n "$value" && "$value" != "null" ]]; then printf '%s' "${value%/}"; return 0; fi
  done < <(plugin_for_group "$group")
}

# Per-component overrides (same contract as acr-mirror):
#   component_source_registries.<name>  third-party image/chart source
#   component_chart_names.<name>        published chart name when it differs
#   source_only_components[]            charts installed from the release bundle
config_component_value() {
  local group="$1" field="$2" name="$3" plugin value
  [[ -f "$SOURCE_REGISTRY_CONFIG" ]] || return 1
  while IFS= read -r plugin; do
    value="$(yq -r ".upstream_plugins.\"$plugin\".\"$field\".\"$name\" // \"\"" "$SOURCE_REGISTRY_CONFIG")"
    if [[ -n "$value" && "$value" != "null" ]]; then printf '%s' "${value%/}"; return 0; fi
  done < <(plugin_for_group "$group")
  return 1
}

source_registry_for_component() {
  config_component_value "$1" component_source_registries "$2" || source_registry_for_group "$1"
}

is_source_only_chart() {
  local group="$1" name="$2" plugin found
  [[ -f "$SOURCE_REGISTRY_CONFIG" ]] || return 1
  while IFS= read -r plugin; do
    found="$(yq -r ".upstream_plugins.\"$plugin\".source_only_components // [] | .[] | select(. == \"$name\")" "$SOURCE_REGISTRY_CONFIG")"
    [[ -n "$found" ]] && return 0
  done < <(plugin_for_group "$group")
  return 1
}

cat > "$CONFIG" <<EOF
version: 1
creds:
  - registry: nvcr.io
    user: \$oauthtoken
    pass: '{{env "NGC_API_KEY"}}'
    repoAuth: true
  - registry: ${GAR_HOST}
    user: oauth2accesstoken
    pass: '{{env "GAR_PASSWORD"}}'
defaults:
  parallel: ${REGSYNC_PARALLEL}
sync:
EOF
: > "$INVENTORY"
: > "$HELM_HTTP"

ALL_GROUPS=()
while IFS= read -r group; do
  [[ -n "$group" ]] && ALL_GROUPS+=("$group")
done < <(yq -r 'to_entries | .[] | select(.value | type == "!!map") | .key' "$MANIFEST_PATH")

# Do NOT name this array GROUPS: bash reserves GROUPS for the user's group IDs.
if [[ -n "$INCLUDE_GROUPS" ]]; then
  IFS=',' read -ra REQUESTED <<< "$INCLUDE_GROUPS"
  SELECTED_GROUPS=()
  for requested in "${REQUESTED[@]}"; do
    # Trim surrounding whitespace; skip empty entries such as a trailing comma.
    requested="$(printf '%s' "$requested" | sed -e 's/^[[:space:]]*//' -e 's/[[:space:]]*$//')"
    [[ -z "$requested" ]] && continue
    found=false
    for group in "${ALL_GROUPS[@]}"; do
      [[ "$group" == "$requested" ]] && { found=true; break; }
    done
    if [[ "$found" != true ]]; then
      echo "ERROR: INCLUDE_GROUPS entry '$requested' is not a manifest group (known: ${ALL_GROUPS[*]})" >&2
      exit 1
    fi
    SELECTED_GROUPS+=("$requested")
  done
  if [[ "${#SELECTED_GROUPS[@]}" -eq 0 ]]; then
    echo "ERROR: INCLUDE_GROUPS='$INCLUDE_GROUPS' selects no manifest groups" >&2
    exit 1
  fi
else
  SELECTED_GROUPS=("${ALL_GROUPS[@]}")
fi

for group in "${SELECTED_GROUPS[@]}"; do
  source_registry="$(source_registry_for_group "$group")" || {
    echo "ERROR: no source registry for manifest group $group" >&2
    exit 1
  }
  helm_repo_url="$(helm_repo_url_for_group "$group")"

  while IFS= read -r pair; do
    name="${pair%%:*}"
    tag="${pair#*:}"
    skip=""
    for s in "${SKIP_KEYS_ARR[@]}"; do [[ "$name" == "$s" ]] && skip=1 && break; done
    if [[ -n "$skip" ]]; then
      echo "SKIP: $group/$name (non-OCI / package artifact, not mirrorable)" >&2
      continue
    fi
    if [[ "$name" == helm-* ]]; then kind="helm"; else kind="image"; fi
    [[ "$kind" == "helm" && "$INCLUDE_HELM_CHARTS" != "true" ]] && continue

    if [[ "$kind" == "helm" ]] && is_source_only_chart "$group" "$name"; then
      echo "SKIP: $group/$name (source-only; installed from the extracted release bundle)" >&2
      continue
    fi
    chart_alias=""
    [[ "$kind" == "helm" ]] && chart_alias="$(config_component_value "$group" component_chart_names "$name" || true)"

    if [[ "$kind" == "helm" && -n "$helm_repo_url" ]]; then
      chart="${chart_alias:-${name#helm-}}"
      path="${TARGET_CHART_REPOSITORY}/${chart}"
      printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\n' \
        "helm-http" "$group" "$chart" "$tag" "$path" "${helm_repo_url}/${chart}" "${GAR_PREFIX}/${path}" >> "$INVENTORY"
      printf '%s\t%s\t%s\t%s\n' "$group" "$chart" "$tag" "$path" >> "$HELM_HTTP"
      continue
    fi

    src_prefix="$(source_registry_for_component "$group" "$name")"
    if [[ "$kind" == "helm" ]]; then
      art="${chart_alias:-$name}"
      path="${TARGET_CHART_REPOSITORY}/${art}"
    else
      art="$name"
      path="${TARGET_IMAGE_REPOSITORY}/${name}"
    fi
    source="${src_prefix}/${art}:${tag}"
    target="${GAR_PREFIX}/${path}:${tag}"
    printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\n' "$kind" "$group" "$name" "$tag" "$path" "$source" "$target" >> "$INVENTORY"
    cat >> "$CONFIG" <<EOF
  - source: ${source}
    target: ${target}
    type: image
EOF
  done < <(yq -r "
    .\"$group\"
    | to_entries
    | .[]
    | .key as \$name
    | (.value | [.] | flatten | .[]) as \$tag
    | \$name + \":\" + \$tag
  " "$MANIFEST_PATH")
done

# One target path:tag can reference only one artifact. Reject collisions before copying.
awk -F '\t' '
  {
    key = $5 SUBSEP $4
    signature = $1 SUBSEP $3 SUBSEP $6
    label = $2 "/" $3 " (" $1 ", source=" $6 ")"
    if ((key in signatures) && signatures[key] != signature) {
      printf "ERROR: target collision at %s:%s between %s and %s\n", $5, $4, labels[key], label > "/dev/stderr"
      collision = 1
    } else { signatures[key] = signature; labels[key] = label }
  }
  END { exit collision }
' "$INVENTORY"

if [[ "$DRY_RUN" == "true" ]]; then
  echo "DRY_RUN=true: generated $CONFIG, $INVENTORY, and $HELM_HTTP"
  # image/helm targets already carry ":tag"; HTTP-chart rows do not.
  awk -F '\t' '{ print "DRY: " $1 " " $6 " -> " $7 ($1 == "helm-http" ? ":" $4 : "") }' "$INVENTORY"
  exit 0
fi

for tool in gcloud regsync; do
  command -v "$tool" >/dev/null 2>&1 || { echo "ERROR: $tool not installed" >&2; exit 1; }
done
if [[ -s "$HELM_HTTP" ]]; then
  command -v helm >/dev/null 2>&1 || { echo "ERROR: helm not installed (required for HTTP helm charts)" >&2; exit 1; }
fi

if [[ -z "${NGC_API_KEY:-}" && -n "${NGC_API_KEY_FILE:-}" && -r "${NGC_API_KEY_FILE}" ]]; then
  NGC_API_KEY="$(<"$NGC_API_KEY_FILE")"
fi
: "${NGC_API_KEY:?Set NGC_API_KEY or NGC_API_KEY_FILE without printing it}"
export NGC_API_KEY

if ! gcloud artifacts repositories describe "$GAR_REPOSITORY" \
    --location "$GCP_REGION" --project "$GCP_PROJECT_ID" >/dev/null 2>&1; then
  echo "ERROR: Artifact Registry repository $GAR_REPOSITORY not found in $GCP_REGION; run the gar stage first." >&2
  exit 1
fi

# Isolate registry credentials so a concurrent mirror or deploy on this host
# cannot overwrite them (helm/docker keep one login per host).
REGISTRY_CONFIG_DIR="$(mktemp -d -t gar-mirror-auth.XXXXXX)"
CHARTS_DIR="$(mktemp -d -t gar-mirror-charts.XXXXXX)"
trap 'rm -rf "$REGISTRY_CONFIG_DIR" "$CHARTS_DIR"' EXIT
export DOCKER_CONFIG="$REGISTRY_CONFIG_DIR"
export HELM_REGISTRY_CONFIG="$REGISTRY_CONFIG_DIR/helm-registry.json"
export HELM_REPOSITORY_CONFIG="$REGISTRY_CONFIG_DIR/helm-repositories.yaml"
export HELM_REPOSITORY_CACHE="$REGISTRY_CONFIG_DIR/helm-cache"

GAR_PASSWORD="$(gcloud auth print-access-token)"
export GAR_PASSWORD
regsync once -c "$CONFIG"

if [[ -s "$HELM_HTTP" ]]; then
  echo "--- Mirroring HTTP helm charts ---"
  printf '%s' "$GAR_PASSWORD" | helm registry login "$GAR_HOST" --username oauth2accesstoken --password-stdin
  HELM_REPOS_ADDED=" "   # space-delimited set; no associative arrays (bash 3.2)
  while IFS=$'\t' read -r group chart tag path; do
    helm_repo_url="$(helm_repo_url_for_group "$group")"
    [[ -z "$helm_repo_url" ]] && continue
    alias="src_$(env_name "$group")"
    if [[ "$HELM_REPOS_ADDED" != *" $alias "* ]]; then
      printf '%s' "$NGC_API_KEY" | helm repo add "$alias" "$helm_repo_url" \
        --username '$oauthtoken' --password-stdin >/dev/null
      HELM_REPOS_ADDED+="$alias "
    fi
    helm pull "$alias/$chart" --version "$tag" -d "$CHARTS_DIR"
    helm push "$CHARTS_DIR/${chart}-${tag}.tgz" "oci://${GAR_PREFIX}/${path%/*}"
    rm -f "$CHARTS_DIR/${chart}-${tag}.tgz"
  done < "$HELM_HTTP"
fi
unset GAR_PASSWORD NGC_API_KEY
```

`helm push` appends the chart name to the OCI reference, so the push target is
the chart path's parent (`${path%/*}` = `TARGET_CHART_REPOSITORY`).

## NVCF Helmfile Handoff

After mirroring, point the NVCF Helmfile environment at Artifact Registry:

```yaml
global:
  image:
    registry: <GCP_REGION>-docker.pkg.dev
    repository: <GCP_PROJECT_ID>/<TARGET_IMAGE_REPOSITORY>
  helm:
    sources:
      registry: <GCP_REGION>-docker.pkg.dev
      repository: <GCP_PROJECT_ID>/<TARGET_CHART_REPOSITORY>
```

GKE nodes pull with the node service account (`roles/artifactregistry.reader`
from `gar`); no `imagePullSecrets` are needed.

**Worker images** (verified on a live 26.10.1 install):

- Worker sidecars inherit `global.image` when `global.sidecars` is unset
  (stack `global.yaml.gotmpl`), so they come from Artifact Registry and GKE
  nodes pull them with the node service account. The sidecar pull secret
  (`NVCF_API_SIDECARS_IMAGE_PULL_SECRET`) holds an `nvcr.io` credential that
  never matches `*.pkg.dev`, so it is harmless and not used for these pulls.
- Function images are different: `function create` validates the image with
  an account registry credential matched by **hostname** (`registryHostname`).
  Artifact Registry has no long-lived password except a service account key,
  which `gcp-tf-conventions` forbids, and `oauth2accesstoken` expires in about
  an hour. Keep function images on `nvcr.io` (an NGC credential in the stack
  secrets) unless the security owner approves an Artifact Registry key.

## Verification

Check every inventory row exists in Artifact Registry:

```bash
missing=0
while IFS=$'\t' read -r kind group name tag path source target; do
  ref="${GCP_REGION}-docker.pkg.dev/${GCP_PROJECT_ID}/${path}:${tag}"
  if ! gcloud artifacts docker images describe "$ref" >/dev/null 2>&1; then
    echo "MISSING: $ref ($kind $group/$name)"
    missing=1
  fi
done < generated/gar-inventory.tsv
test "$missing" -eq 0
```

**Render-driven check (required before `helmfile sync`).** Charts can pin image
tags that differ from `manifest.yaml`. A live 26.10.1 install rendered
`nvcf-cassandra-migrations:0.17.7`, `nvcf-openbao-migrations:0.19.10`,
`pylon:0.15.1`, and `nats-box:0.19.7-nonroot`, none of which match the manifest
tags, so the inventory verified clean while pods hit `ImagePullBackOff`. Check
every Artifact Registry reference in the rendered manifests and mirror any
missing tag from the same source:

```bash
helmfile template > rendered.yaml
grep -ohE "${GCP_REGION}-docker\.pkg\.dev/${GCP_PROJECT_ID}/[a-z0-9._/-]+:[A-Za-z0-9._-]+" rendered.yaml \
  | sort -u | while read -r ref; do
      gcloud artifacts docker images describe "$ref" >/dev/null 2>&1 || echo "MISSING (render drift): $ref"
    done
```

For the dry-run count check against the manifest, reuse the `ecr-mirror`
"local dry-run count check" with `generated/gar-inventory.tsv` in place of
`generated/ecr-inventory.tsv`; the inventory columns are the same.

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `401`/`403` from `*-docker.pkg.dev` mid-run | Access token expired (~60 min) or caller lacks `artifactregistry.writer` | Re-run; regsync skips present digests. Check IAM on the repository. |
| `403` from `nvcr.io` that looks like a bad key | Another login overwrote shared helm/docker config | The script isolates `DOCKER_CONFIG`/`HELM_*`; do not remove that block. |
| Entry count lower than the manifest | Source registry config missing or a group cannot resolve | Provide `image-manifest/source-registry-config.yaml`. |
| Target collision in preflight | Two artifacts resolve to the same path and tag | Keep image and chart prefixes separate; inspect the reported rows. |
| Pods `ImagePullBackOff` from `*.pkg.dev` | Node SA lacks reader, or pool lacks `cloud-platform` scope | Re-apply `gar`; check node pool OAuth scopes. |
| Image pull fails after a successful mirror | Chart-rendered image name differs from the manifest name | Compare rendered images with `generated/gar-inventory.tsv`; mirror the rendered name or fix the manifest mapping. |

## Validation Checklist

- [ ] Mirror consumes `image-manifest/manifest.yaml` and resolves sources from
      `source-registry-config.yaml`.
- [ ] Only map-valued manifest groups are enumerated; scalar and list tags both
      produce entries.
- [ ] Image and chart prefixes start with `GAR_REPOSITORY`, have no trailing
      slash, and differ.
- [ ] Preflight rejects distinct artifacts that resolve to the same target.
- [ ] The repository must already exist; the mirror never creates it.
- [ ] Credentials are isolated per run; NGC key goes through `--password-stdin`
      and is never on argv or printed.
- [ ] Verification checks every inventory row in Artifact Registry.
