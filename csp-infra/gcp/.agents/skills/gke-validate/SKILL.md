---
name: gke-validate
description: Generate a read-only validation script for a GCP KAS/NVCF GKE foundation. Checks project access, VPC/subnet ranges, Cloud NAT, GKE state with private nodes and Workload Identity, node pool composition and NVCA GPU labels, OVDC platform capacity, Artifact Registry pull access, optional GCS RBAC/probe, GPU Operator readiness, GPU resources, and an ephemeral CUDA smoke pod.
version: "1.0.0"
author: NVIDIA Omniverse Streaming
tags: ["gcp", "gke", "validation", "gpu"]
tools: ["Shell", "Read", "Write"]
metadata:
  author: "NVIDIA Omniverse Streaming"
---

<!-- SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved. -->
<!-- SPDX-License-Identifier: CC-BY-4.0 AND Apache-2.0 -->

# GKE Foundation Validation

## What This Skill Produces

Generate `generated/<cluster-name>-validate.sh`, a validation script that emits
PASS/WARN/FAIL lines and writes `generated/<cluster-name>-validate-report.json`.
Apart from the ephemeral smoke/probe pods it deletes, it changes nothing.

The report shape matches Azure `aks-validate` and AWS `eks-validate`:

```json
{
  "cluster": "gke-kas-dev-01",
  "timestamp": "2026-11-12T12:34:56Z",
  "summary": { "pass": 10, "warn": 2, "fail": 0 },
  "checks": [
    { "id": "project",      "status": "PASS", "detail": "my-project ACTIVE; caller ops@example.com; region us-east5" },
    { "id": "vpc",          "status": "PASS", "detail": "network gke-kas-dev-01-vpc; subnet 10.10.0.0/20 (pods 10.20.0.0/16, services 10.30.0.0/20); PGA on" },
    { "id": "nat",          "status": "PASS", "detail": "Cloud NAT gke-kas-dev-01-nat on router gke-kas-dev-01-router" },
    { "id": "gke",          "status": "PASS", "detail": "RUNNING; v1.33.5-gke.1000; REGULAR; private nodes; WI pool my-project.svc.id.goog" },
    { "id": "nodes",        "status": "PASS", "detail": "system=3, compute=1, gpu=1 (g4-standard-192, us-east5-c)" },
    { "id": "platform-capacity", "status": "WARN", "detail": "not requested (OVDC_REPLICAS=0)" },
    { "id": "gar-pull",     "status": "PASS", "detail": "gke-kas-dev-01-nodes@... has roles/artifactregistry.reader on gke-kas-dev-01" },
    { "id": "gcs-rbac",     "status": "WARN", "detail": "Skipped (no GCS_BUCKET_NAME)" },
    { "id": "gpu-op",       "status": "PASS", "detail": "14/14 pods Ready; chart v26.3.1" },
    { "id": "gpu-resource", "status": "PASS", "detail": "1 node(s) advertise nvidia.com/gpu=4" },
    { "id": "cuda-smoke",   "status": "PASS", "detail": "nvidia-smi pod returned 0; RTX PRO 6000 detected" },
    { "id": "gcs-probe",    "status": "WARN", "detail": "Skipped (no GCS_BUCKET_NAME / GCS_WI_SERVICE_ACCOUNT)" }
  ]
}
```

## Inputs

Required:

| Input | Notes |
|---|---|
| `CLUSTER_NAME` | GKE cluster name and kube-context. |
| `GCP_PROJECT_ID` | Project that owns the cluster. |
| `GCP_REGION` | Regional cluster location. |

Optional:

| Input | Default | Notes |
|---|---|---|
| `GAR_REPOSITORY` | `${CLUSTER_NAME}` | Artifact Registry repository from `gar`. |
| `GPU_OPERATOR_VERSION` | unset | If set, compared with the Helm chart version. |
| `CUDA_IMAGE` | `nvcr.io/nvidia/cuda:12.4.1-base-ubuntu22.04` | Image for smoke test. |
| `SKIP_CUDA` | `false` | Skip CUDA smoke with WARN. |
| `ALLOW_GPU_ZERO` | `false` | Treat no GPU nodes/resources as WARN instead of FAIL. |
| `OVDC_REPLICAS` | `0` | Number of OVDC replicas the CPU compute pool must host. |
| `OVDC_MEMORY_REQUEST_GIB` | unset | Required when `OVDC_REPLICAS > 0`. |
| `OVDC_PLATFORM_RESERVE_GIB` | `8` | Allocatable-memory headroom required on each eligible compute node. |
| `GCS_BUCKET_NAME` | unset | Enables optional GCS RBAC check. |
| `GCS_WI_NAMESPACE` | `default` | Namespace of the KSA expected to have bucket access. |
| `GCS_WI_SERVICE_ACCOUNT` | unset | KSA expected to have bucket access through Workload Identity. Enables the GCS probe. |
| `GCS_PROBE_IMAGE` | `gcr.io/google.com/cloudsdktool/google-cloud-cli:slim` | Pin a version tag for reproducibility. |
| `SKIP_GCS_PROBE` | `false` | Skip GCS probe with WARN. |
| `TIMEOUT_MIN` | `5` | Per-check timeout cap. |

Required tools: `gcloud`, `kubectl` (with `gke-gcloud-auth-plugin`), `jq`.
`helm` is optional (chart version detail only).

## Check Parity

| Azure | AWS | GCP | What it proves |
|---|---|---|---|
| `rg` | `account` | `project` | Project exists, is `ACTIVE`, caller can read it. |
| `vnet` | `vpc` | `vpc` | Cluster subnet, pod/service secondary ranges, Private Google Access. |
| - | - | `nat` | Cloud NAT on the cluster network (private nodes need it for `nvcr.io`). |
| `aks` | `eks` | `gke` | `RUNNING`, version, release channel, private nodes, Workload Identity pool. |
| `nodes` | `nodes` | `nodes` | system/compute/GPU labels, readiness, NVCA GPU labels. |
| `platform-capacity` | `platform-capacity` | `platform-capacity` | OVDC replicas fit on Ready non-GPU compute nodes by allocatable memory. |
| `acr-pull` | `ecr-pull` | `gar-pull` | Node service account can read the Artifact Registry repository. |
| `blob-rbac` | `s3-rbac` | `gcs-rbac` | Optional bucket IAM for the Workload Identity principal. |
| `gpu-op` | `gpu-op` | `gpu-op` | GPU Operator pods Ready, chart version. |
| `gpu-resource` | `gpu-resource` | `gpu-resource` | `nvidia.com/gpu` advertised. |
| `cuda-smoke` | `cuda-smoke` | `cuda-smoke` | Ephemeral `nvidia-smi` pod succeeds. |
| `blob-probe` | `s3-probe` | `gcs-probe` | Optional in-cluster list of the bucket as the KSA. |

## Bash Script

```bash
#!/bin/bash
set -uo pipefail

: "${CLUSTER_NAME:?Set CLUSTER_NAME before running}"
: "${GCP_PROJECT_ID:?Set GCP_PROJECT_ID before running}"
: "${GCP_REGION:?Set GCP_REGION before running}"

GAR_REPOSITORY="${GAR_REPOSITORY:-$CLUSTER_NAME}"
CUDA_IMAGE="${CUDA_IMAGE:-nvcr.io/nvidia/cuda:12.4.1-base-ubuntu22.04}"
SKIP_CUDA="${SKIP_CUDA:-false}"
ALLOW_GPU_ZERO="${ALLOW_GPU_ZERO:-false}"
OVDC_REPLICAS="${OVDC_REPLICAS:-0}"
OVDC_PLATFORM_RESERVE_GIB="${OVDC_PLATFORM_RESERVE_GIB:-8}"
GCS_WI_NAMESPACE="${GCS_WI_NAMESPACE:-default}"
GCS_PROBE_IMAGE="${GCS_PROBE_IMAGE:-gcr.io/google.com/cloudsdktool/google-cloud-cli:slim}"
SKIP_GCS_PROBE="${SKIP_GCS_PROBE:-false}"
TIMEOUT_MIN="${TIMEOUT_MIN:-5}"
[[ "$TIMEOUT_MIN" =~ ^[1-9][0-9]*$ ]] || { echo "ERROR: TIMEOUT_MIN must be a positive integer (got '$TIMEOUT_MIN')" >&2; exit 2; }
GC=(--project "$GCP_PROJECT_ID")
KCTX=(--context "$CLUSTER_NAME")

for tool in gcloud kubectl jq; do
  command -v "$tool" >/dev/null 2>&1 || { echo "ERROR: $tool is required but not installed" >&2; exit 2; }
done
kubectl "${KCTX[@]}" get nodes >/dev/null 2>&1 || {
  echo "ERROR: cannot reach cluster context $CLUSTER_NAME (run gcloud container clusters get-credentials and rename the context)" >&2
  exit 2
}

mkdir -p generated
REPORT_FILE="generated/${CLUSTER_NAME}-validate-report.json"
PASS=0; WARN=0; FAIL=0
CHECKS=()

record() {
  local id="$1" status="$2" detail="$3"
  CHECKS+=("$(jq -cn --arg id "$id" --arg s "$status" --arg d "$detail" '{id:$id,status:$s,detail:$d}')")
  case "$status" in
    PASS) ((PASS++)) ;;
    WARN) ((WARN++)) ;;
    FAIL) ((FAIL++)) ;;
  esac
  printf '[%s] %s - %s\n' "$status" "$id" "$detail"
}

# --- check: project ---
PROJECT_STATE="$(gcloud projects describe "$GCP_PROJECT_ID" --format='value(lifecycleState)' 2>/dev/null || true)"
PROJECT_NUMBER="$(gcloud projects describe "$GCP_PROJECT_ID" --format='value(projectNumber)' 2>/dev/null || true)"
CALLER="$(gcloud config get-value account 2>/dev/null || true)"
if [[ "$PROJECT_STATE" == "ACTIVE" ]]; then
  record project PASS "$GCP_PROJECT_ID ACTIVE; caller ${CALLER:-unknown}; region $GCP_REGION"
else
  record project FAIL "project $GCP_PROJECT_ID not readable or not ACTIVE (state=${PROJECT_STATE:-unknown}, caller=${CALLER:-unknown})"
fi

CLUSTER_JSON="$(gcloud container clusters describe "$CLUSTER_NAME" --region "$GCP_REGION" "${GC[@]}" --format=json 2>/dev/null || true)"
CLUSTER_READABLE=true
if [[ -z "$CLUSTER_JSON" ]]; then
  record gke FAIL "cluster $CLUSTER_NAME not found or not readable in $GCP_REGION"
  CLUSTER_JSON='{}'
  CLUSTER_READABLE=false
fi
NETWORK="$(echo "$CLUSTER_JSON" | jq -r '.network // ""')"
SUBNET="$(echo "$CLUSTER_JSON" | jq -r '.subnetwork // ""')"

# --- check: vpc ---
if [[ -z "$SUBNET" ]]; then
  record vpc FAIL "cluster subnetwork unavailable"
else
  SUBNET_JSON="$(gcloud compute networks subnets describe "$SUBNET" --region "$GCP_REGION" "${GC[@]}" --format=json 2>/dev/null || echo '{}')"
  CIDR="$(echo "$SUBNET_JSON" | jq -r '.ipCidrRange // "unknown"')"
  RANGES="$(echo "$SUBNET_JSON" | jq -r '[.secondaryIpRanges[]? | "\(.rangeName) \(.ipCidrRange)"] | join(", ")')"
  PGA="$(echo "$SUBNET_JSON" | jq -r '.privateIpGoogleAccess // false')"
  POD_RANGE="$(echo "$CLUSTER_JSON" | jq -r '.ipAllocationPolicy.clusterSecondaryRangeName // ""')"
  if [[ "$(echo "$CLUSTER_JSON" | jq -r '.ipAllocationPolicy.useIpAliases // false')" != "true" ]]; then
    record vpc FAIL "cluster is not VPC-native (ip aliases disabled)"
  elif [[ "$PGA" != "true" ]]; then
    record vpc WARN "network $NETWORK; subnet $SUBNET $CIDR (${RANGES:-no secondary ranges}); Private Google Access OFF"
  else
    record vpc PASS "network $NETWORK; subnet $SUBNET $CIDR (${RANGES:-auto-allocated}); pod range ${POD_RANGE:-auto}; PGA on"
  fi
fi

# --- check: nat ---
if [[ -z "$NETWORK" ]]; then
  record nat FAIL "cluster network unavailable"
else
  NAT_DETAIL=""
  while IFS= read -r router; do
    [[ -z "$router" ]] && continue
    nats="$(gcloud compute routers nats list --router "$router" --region "$GCP_REGION" "${GC[@]}" --format='value(name)' 2>/dev/null | paste -sd ',' -)"
    [[ -n "$nats" ]] && NAT_DETAIL+="${NAT_DETAIL:+; }Cloud NAT $nats on router $router"
  done < <(gcloud compute routers list --regions "$GCP_REGION" "${GC[@]}" --format=json 2>/dev/null \
            | jq -r --arg n "$NETWORK" '.[] | select((.network | split("/") | last) == $n) | .name')
  if [[ -n "$NAT_DETAIL" ]]; then
    record nat PASS "$NAT_DETAIL"
  else
    record nat FAIL "no Cloud NAT on network $NETWORK in $GCP_REGION; private nodes cannot pull from nvcr.io"
  fi
fi

# --- check: gke ---
if [[ "$CLUSTER_READABLE" == "true" ]]; then
  STATUS="$(echo "$CLUSTER_JSON" | jq -r '.status // ""')"
  VERSION="$(echo "$CLUSTER_JSON" | jq -r '.currentMasterVersion // ""')"
  CHANNEL="$(echo "$CLUSTER_JSON" | jq -r '.releaseChannel.channel // "UNSPECIFIED"')"
  WI_POOL="$(echo "$CLUSTER_JSON" | jq -r '.workloadIdentityConfig.workloadPool // ""')"
  PRIVATE="$(echo "$CLUSTER_JSON" | jq -r '.privateClusterConfig.enablePrivateNodes // .networkConfig.defaultEnablePrivateNodes // false')"
  AUTOPILOT="$(echo "$CLUSTER_JSON" | jq -r '.autopilot.enabled // false')"
  DETAIL="${STATUS:-UNKNOWN}; v${VERSION:-unknown}; ${CHANNEL}; private-nodes=${PRIVATE}; WI pool ${WI_POOL:-unset}"
  if [[ "$AUTOPILOT" == "true" ]]; then
    record gke FAIL "$DETAIL; Autopilot is not supported by GPU Operator"
  elif [[ "$STATUS" != "RUNNING" ]]; then
    record gke FAIL "$DETAIL"
  elif [[ "$WI_POOL" != "${GCP_PROJECT_ID}.svc.id.goog" ]]; then
    record gke FAIL "$DETAIL; Workload Identity pool must be ${GCP_PROJECT_ID}.svc.id.goog"
  elif [[ "$PRIVATE" != "true" ]]; then
    record gke WARN "$DETAIL; nodes have public IPs"
  else
    record gke PASS "$DETAIL"
  fi
fi

# --- check: nodes ---
NODES_JSON="$(kubectl "${KCTX[@]}" get nodes -o json 2>/dev/null || echo '{"items":[]}')"
count_type() { echo "$NODES_JSON" | jq --arg t "$1" '[.items[] | select(.metadata.labels["node-type"]==$t)] | length'; }
SYSTEM_COUNT="$(count_type system)"; COMPUTE_COUNT="$(count_type compute)"; GPU_COUNT="$(count_type gpu)"
NOT_READY="$(echo "$NODES_JSON" | jq '[.items[] | select(((.status.conditions // []) | map(select(.type=="Ready" and .status=="True")) | length) == 0)] | length')"
GPU_DETAILS="$(echo "$NODES_JSON" | jq -r '[.items[] | select(.metadata.labels["node-type"]=="gpu") | ((.metadata.labels["node.kubernetes.io/instance-type"] // "unknown") + ", " + (.metadata.labels["topology.kubernetes.io/zone"] // "unknown"))] | unique | join("; ")')"
GPU_LABEL_GAPS="$(echo "$NODES_JSON" | jq '[.items[] | select(.metadata.labels["node-type"]=="gpu") | select(.metadata.labels["nvidia.com/gpu.present"] != "true" or (.metadata.labels["nvidia.com/gpu.product"] // "") == "" or .metadata.labels["gke-no-default-nvidia-gpu-device-plugin"] != "true")] | length')"
NODE_DETAIL="system=${SYSTEM_COUNT}, compute=${COMPUTE_COUNT}, gpu=${GPU_COUNT}${GPU_DETAILS:+ (${GPU_DETAILS})}"
if [[ "$NOT_READY" -gt 0 ]]; then
  record nodes FAIL "$NODE_DETAIL; not-ready=${NOT_READY}"
elif [[ "$SYSTEM_COUNT" -eq 0 ]]; then
  record nodes FAIL "$NODE_DETAIL; missing node-type=system"
elif [[ "$COMPUTE_COUNT" -eq 0 ]]; then
  # NVCF, caches and Storage APIs schedule on node-type=compute; a compute stockout must not pass.
  record nodes FAIL "$NODE_DETAIL; missing node-type=compute"
elif [[ "$GPU_COUNT" -eq 0 && "$ALLOW_GPU_ZERO" == "true" ]]; then
  record nodes WARN "$NODE_DETAIL; no GPU nodes and ALLOW_GPU_ZERO=true"
elif [[ "$GPU_COUNT" -eq 0 ]]; then
  record nodes FAIL "$NODE_DETAIL; missing node-type=gpu"
elif [[ "$GPU_LABEL_GAPS" -gt 0 ]]; then
  record nodes FAIL "$NODE_DETAIL; ${GPU_LABEL_GAPS} GPU node(s) missing nvidia.com/gpu.present, nvidia.com/gpu.product, or gke-no-default-nvidia-gpu-device-plugin"
else
  record nodes PASS "$NODE_DETAIL"
fi

# --- check: platform-capacity ---
if ! [[ "$OVDC_REPLICAS" =~ ^[0-9]+$ && "$OVDC_PLATFORM_RESERVE_GIB" =~ ^[0-9]+$ ]]; then
  record platform-capacity FAIL "OVDC_REPLICAS and OVDC_PLATFORM_RESERVE_GIB must be non-negative integers"
elif [[ "$OVDC_REPLICAS" -eq 0 ]]; then
  record platform-capacity WARN "not requested (OVDC_REPLICAS=0)"
elif ! [[ "${OVDC_MEMORY_REQUEST_GIB:-}" =~ ^[1-9][0-9]*$ ]]; then
  record platform-capacity FAIL "OVDC_MEMORY_REQUEST_GIB must be a positive integer when OVDC_REPLICAS>0"
else
  REQUIRED_GIB=$((OVDC_MEMORY_REQUEST_GIB + OVDC_PLATFORM_RESERVE_GIB))
  ELIGIBLE="$(echo "$NODES_JSON" | jq --argjson required "$((REQUIRED_GIB * 1024))" '
    def mem_mib:
      if test("Ki$") then (rtrimstr("Ki") | tonumber / 1024)
      elif test("Mi$") then (rtrimstr("Mi") | tonumber)
      elif test("Gi$") then (rtrimstr("Gi") | tonumber * 1024)
      elif test("K$") then (rtrimstr("K") | tonumber * 1000 / 1048576)
      elif test("M$") then (rtrimstr("M") | tonumber * 1000000 / 1048576)
      elif test("G$") then (rtrimstr("G") | tonumber * 1000000000 / 1048576)
      else (tonumber / 1048576) end;
    [.items[]
      | select(.metadata.labels["node-type"] == "compute")
      | select(any(.status.conditions[]?; .type == "Ready" and .status == "True"))
      | select(((.status.allocatable["nvidia.com/gpu"] // "0") | tonumber) == 0)
      | select((.status.allocatable.memory | mem_mib) >= $required)
    ] | length')"
  if [[ "$ELIGIBLE" -ge "$OVDC_REPLICAS" ]]; then
    record platform-capacity PASS "OVDC replicas=${OVDC_REPLICAS}; eligible compute nodes=${ELIGIBLE}; required allocatable memory per node=${REQUIRED_GIB} GiB"
  else
    record platform-capacity FAIL "OVDC replicas=${OVDC_REPLICAS}; eligible compute nodes=${ELIGIBLE}; need ${OVDC_REPLICAS} Ready non-GPU node-type=compute nodes with at least ${REQUIRED_GIB} GiB allocatable each"
  fi
fi

# --- check: gar-pull ---
NODE_SAS=()
while IFS= read -r sa; do
  [[ -n "$sa" ]] && NODE_SAS+=("$sa")
done < <(gcloud container node-pools list --cluster "$CLUSTER_NAME" --region "$GCP_REGION" "${GC[@]}" --format=json 2>/dev/null \
  | jq -r --arg d "${PROJECT_NUMBER}-compute@developer.gserviceaccount.com" '.[].config.serviceAccount // "default" | if . == "default" then $d else . end' | sort -u)
READER_ROLES='["roles/artifactregistry.reader","roles/artifactregistry.writer","roles/artifactregistry.repoAdmin","roles/artifactregistry.admin"]'
if [[ "${#NODE_SAS[@]}" -eq 0 ]]; then
  record gar-pull WARN "no node pool service accounts found; cannot prove Artifact Registry pull access"
elif ! gcloud artifacts repositories describe "$GAR_REPOSITORY" --location "$GCP_REGION" "${GC[@]}" >/dev/null 2>&1; then
  record gar-pull FAIL "Artifact Registry repository $GAR_REPOSITORY not found in $GCP_REGION (run the gar stage)"
else
  REPO_POLICY="$(gcloud artifacts repositories get-iam-policy "$GAR_REPOSITORY" --location "$GCP_REGION" "${GC[@]}" --format=json 2>/dev/null || true)"
  PROJ_POLICY="$(gcloud projects get-iam-policy "$GCP_PROJECT_ID" --format=json 2>/dev/null || true)"
  if [[ -z "$REPO_POLICY" && -z "$PROJ_POLICY" ]]; then
    record gar-pull WARN "cannot read repository or project IAM policy; node SA(s): ${NODE_SAS[*]}"
  else
    [[ -n "$REPO_POLICY" ]] || REPO_POLICY='{}'
    [[ -n "$PROJ_POLICY" ]] || PROJ_POLICY='{}'
    missing=()
    for sa in "${NODE_SAS[@]}"; do
      if [[ "$sa" == *"-compute@developer.gserviceaccount.com" ]]; then
        missing+=("$sa(default compute SA)")
        continue
      fi
      has="$(jq -n --argjson r "$READER_ROLES" --arg m "serviceAccount:$sa" \
        --argjson a "$REPO_POLICY" --argjson b "$PROJ_POLICY" \
        '[$a, $b] | map(.bindings // []) | add | map(select((.role as $x | $r | index($x)) and (.members | index($m)))) | length')"
      [[ "$has" -gt 0 ]] || missing+=("$sa")
    done
    if [[ "${#missing[@]}" -eq 0 ]]; then
      record gar-pull PASS "${NODE_SAS[*]} can read $GAR_REPOSITORY"
    else
      record gar-pull FAIL "no Artifact Registry read role on $GAR_REPOSITORY for: ${missing[*]}"
    fi
  fi
fi

# --- check: gcs-rbac ---
WI_MEMBER=""
if [[ -n "${GCS_WI_SERVICE_ACCOUNT:-}" && -n "$PROJECT_NUMBER" ]]; then
  WI_MEMBER="principal://iam.googleapis.com/projects/${PROJECT_NUMBER}/locations/global/workloadIdentityPools/${GCP_PROJECT_ID}.svc.id.goog/subject/ns/${GCS_WI_NAMESPACE}/sa/${GCS_WI_SERVICE_ACCOUNT}"
fi
if [[ -z "${GCS_BUCKET_NAME:-}" ]]; then
  record gcs-rbac WARN "Skipped (no GCS_BUCKET_NAME)"
elif [[ -z "$WI_MEMBER" ]]; then
  record gcs-rbac WARN "GCS_BUCKET_NAME set but GCS_WI_SERVICE_ACCOUNT unset; cannot name the principal to check"
else
  BUCKET_POLICY="$(gcloud storage buckets get-iam-policy "gs://${GCS_BUCKET_NAME}" "${GC[@]}" --format=json 2>/dev/null || true)"
  if [[ -z "$BUCKET_POLICY" ]]; then
    record gcs-rbac WARN "cannot read IAM policy for gs://${GCS_BUCKET_NAME}"
  else
    roles="$(echo "$BUCKET_POLICY" | jq -r --arg m "$WI_MEMBER" '[.bindings[]? | select(.members | index($m)) | .role] | join(",")')"
    if [[ "$roles" =~ roles/storage\.(objectViewer|objectUser|objectAdmin|admin) ]]; then
      record gcs-rbac PASS "ns/${GCS_WI_NAMESPACE}/sa/${GCS_WI_SERVICE_ACCOUNT} has ${roles} on gs://${GCS_BUCKET_NAME}"
    else
      record gcs-rbac FAIL "ns/${GCS_WI_NAMESPACE}/sa/${GCS_WI_SERVICE_ACCOUNT} has no object role on gs://${GCS_BUCKET_NAME} (roles: ${roles:-none})"
    fi
  fi
fi

# --- check: gpu-op ---
PODS_JSON="$(kubectl "${KCTX[@]}" get pods -n gpu-operator -o json 2>/dev/null || echo '{"items":[]}')"
GPU_OP_TOTAL="$(echo "$PODS_JSON" | jq '[.items[] | select(.status.phase != "Succeeded")] | length')"
GPU_OP_NOT_READY="$(echo "$PODS_JSON" | jq '[.items[] | select(.status.phase != "Succeeded") | select(((.status.conditions // []) | map(select(.type=="Ready" and .status=="True")) | length) == 0)] | length')"
GPU_OP_READY=$((GPU_OP_TOTAL - GPU_OP_NOT_READY))
CHART_VER=""
command -v helm >/dev/null 2>&1 && CHART_VER="$(helm --kube-context "$CLUSTER_NAME" list -n gpu-operator -o json 2>/dev/null | jq -r '.[] | select(.name=="gpu-operator") | .chart // ""' | sed 's/^gpu-operator-v\{0,1\}//')"
if [[ "$GPU_OP_TOTAL" -eq 0 ]]; then
  record gpu-op FAIL "no running pods in gpu-operator namespace"
elif [[ "$GPU_OP_NOT_READY" -gt 0 ]]; then
  record gpu-op FAIL "${GPU_OP_READY}/${GPU_OP_TOTAL} pods Ready"
elif [[ -n "${GPU_OPERATOR_VERSION:-}" && -n "$CHART_VER" && "$CHART_VER" != "${GPU_OPERATOR_VERSION#v}" ]]; then
  record gpu-op WARN "${GPU_OP_READY}/${GPU_OP_TOTAL} pods Ready; chart v${CHART_VER}, expected v${GPU_OPERATOR_VERSION#v}"
else
  record gpu-op PASS "${GPU_OP_READY}/${GPU_OP_TOTAL} pods Ready${CHART_VER:+; chart v$CHART_VER}"
fi

# --- check: gpu-resource ---
GPU_RESOURCE_NODES="$(echo "$NODES_JSON" | jq '[.items[] | select((.status.allocatable["nvidia.com/gpu"] // "0" | tonumber) >= 1)] | length')"
GPU_RESOURCE_TOTAL="$(echo "$NODES_JSON" | jq '[.items[] | (.status.allocatable["nvidia.com/gpu"] // "0" | tonumber)] | add // 0')"
if [[ "$GPU_RESOURCE_NODES" -gt 0 ]]; then
  record gpu-resource PASS "${GPU_RESOURCE_NODES} node(s) advertise nvidia.com/gpu=${GPU_RESOURCE_TOTAL}"
elif [[ "$ALLOW_GPU_ZERO" == "true" ]]; then
  record gpu-resource WARN "no nodes advertise nvidia.com/gpu and ALLOW_GPU_ZERO=true"
else
  record gpu-resource FAIL "no nodes advertise nvidia.com/gpu"
fi

# --- check: cuda-smoke ---
SMOKE_POD="gke-validate-cuda-smoke-$$"
cleanup_smoke() { kubectl "${KCTX[@]}" delete pod "$SMOKE_POD" --ignore-not-found >/dev/null 2>&1 || true; }
if [[ "$SKIP_CUDA" == "true" ]]; then
  record cuda-smoke WARN "Skipped (SKIP_CUDA=true)"
elif [[ "$GPU_RESOURCE_NODES" -eq 0 ]]; then
  record cuda-smoke WARN "Skipped (no GPU nodes available)"
else
  trap cleanup_smoke EXIT
  kubectl "${KCTX[@]}" run "$SMOKE_POD" --image="$CUDA_IMAGE" --restart=Never \
    --overrides='{"spec":{"nodeSelector":{"node-type":"gpu"},"tolerations":[{"key":"nvidia.com/gpu","operator":"Exists","effect":"NoSchedule"}],"containers":[{"name":"smoke","image":"'"$CUDA_IMAGE"'","command":["nvidia-smi"],"resources":{"limits":{"nvidia.com/gpu":"1"}}}]}}' \
    >/dev/null 2>&1
  end=$((SECONDS + TIMEOUT_MIN * 60)); phase=""
  while (( SECONDS < end )); do
    phase="$(kubectl "${KCTX[@]}" get pod "$SMOKE_POD" -o jsonpath='{.status.phase}' 2>/dev/null || true)"
    [[ "$phase" == "Succeeded" || "$phase" == "Failed" ]] && break
    sleep 5
  done
  if [[ "$phase" == "Succeeded" ]]; then
    GPU_MODEL="$(kubectl "${KCTX[@]}" logs "$SMOKE_POD" 2>/dev/null | grep -Eom1 'RTX PRO 6000|L40S|A10|T4|H100|A100|L4' || true)"
    record cuda-smoke PASS "nvidia-smi pod returned 0${GPU_MODEL:+; $GPU_MODEL detected}"
  else
    pod_log="$(kubectl "${KCTX[@]}" logs "$SMOKE_POD" 2>/dev/null | tail -20 | tr '\n' ' ' || true)"
    record cuda-smoke FAIL "nvidia-smi pod did not complete (phase=${phase:-UNKNOWN}${pod_log:+; logs: $pod_log})"
  fi
  cleanup_smoke
  trap - EXIT
fi

# --- check: gcs-probe ---
GCS_POD="gke-validate-gcs-probe-$$"
cleanup_gcs() { kubectl "${KCTX[@]}" delete pod "$GCS_POD" -n "$GCS_WI_NAMESPACE" --ignore-not-found >/dev/null 2>&1 || true; }
if [[ "$SKIP_GCS_PROBE" == "true" || -z "${GCS_BUCKET_NAME:-}" || -z "${GCS_WI_SERVICE_ACCOUNT:-}" ]]; then
  record gcs-probe WARN "Skipped (SKIP_GCS_PROBE=${SKIP_GCS_PROBE} GCS_BUCKET_NAME=${GCS_BUCKET_NAME:-unset} GCS_WI_SERVICE_ACCOUNT=${GCS_WI_SERVICE_ACCOUNT:-unset})"
else
  trap cleanup_gcs EXIT
  kubectl "${KCTX[@]}" run "$GCS_POD" -n "$GCS_WI_NAMESPACE" --image="$GCS_PROBE_IMAGE" --restart=Never \
    --overrides='{"spec":{"serviceAccountName":"'"$GCS_WI_SERVICE_ACCOUNT"'","nodeSelector":{"node-type":"system"},"containers":[{"name":"gcs","image":"'"$GCS_PROBE_IMAGE"'","command":["gcloud","storage","ls","gs://'"$GCS_BUCKET_NAME"'"]}]}}' \
    >/dev/null 2>&1
  if kubectl "${KCTX[@]}" wait pod "$GCS_POD" -n "$GCS_WI_NAMESPACE" --for=jsonpath='{.status.phase}'=Succeeded --timeout="${TIMEOUT_MIN}m" >/dev/null 2>&1; then
    record gcs-probe PASS "ns/${GCS_WI_NAMESPACE}/sa/${GCS_WI_SERVICE_ACCOUNT} listed gs://${GCS_BUCKET_NAME}"
  else
    phase="$(kubectl "${KCTX[@]}" get pod "$GCS_POD" -n "$GCS_WI_NAMESPACE" -o jsonpath='{.status.phase}' 2>/dev/null || echo unknown)"
    record gcs-probe FAIL "GCS probe failed (phase=$phase ksa=${GCS_WI_NAMESPACE}/${GCS_WI_SERVICE_ACCOUNT} bucket=${GCS_BUCKET_NAME})"
  fi
  cleanup_gcs
  trap - EXIT
fi

# --- emit report ---
printf '%s\n' "${CHECKS[@]}" | jq -s \
  --arg c "$CLUSTER_NAME" --arg t "$(date -u +%FT%TZ)" \
  --argjson p "$PASS" --argjson w "$WARN" --argjson f "$FAIL" \
  '{cluster:$c, timestamp:$t, summary:{pass:$p, warn:$w, fail:$f}, checks:.}' > "$REPORT_FILE"

echo ""
echo "=== Summary: PASS=$PASS WARN=$WARN FAIL=$FAIL ==="
echo "Report: $REPORT_FILE"
[[ "$FAIL" -gt 0 ]] && exit 1 || exit 0
```

## Validation Checklist

- [ ] Report uses the shared `cluster`, `timestamp`, `summary`, and
      `checks[].{id,status,detail}` shape.
- [ ] Preflight exits `2` if a tool is missing or the cluster is unreachable.
- [ ] Project check requires `ACTIVE`; VPC check requires VPC-native and
      reports secondary ranges and Private Google Access.
- [ ] NAT check FAILs when the cluster network has no Cloud NAT.
- [ ] GKE check requires `RUNNING`, Standard (not Autopilot), and the
      `<project>.svc.id.goog` Workload Identity pool; public nodes are WARN.
- [ ] Node check verifies `node-type` labels and the NVCA/GPU Operator labels
      on GPU nodes; `ALLOW_GPU_ZERO=true` downgrades missing GPU nodes to WARN.
- [ ] Platform-capacity check gates on Kubernetes allocatable memory of Ready,
      non-GPU `node-type=compute` nodes.
- [ ] `gar-pull` FAILs on a missing repository, on the default compute service
      account, or when no reader role is bound at repository or project level.
- [ ] Optional GCS RBAC and probe checks WARN when not configured.
- [ ] GPU Operator check inspects pod Ready conditions, not just phase.
- [ ] CUDA smoke pod requests one GPU, tolerates the GKE GPU taint, and is
      deleted on every exit path.
- [ ] No secrets, tokens, or kubeconfig contents are printed.
