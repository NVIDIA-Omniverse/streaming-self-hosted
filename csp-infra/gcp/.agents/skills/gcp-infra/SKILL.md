---
name: gcp-infra
description: Orchestrate the GCP KAS/NVCF GKE foundation by delegating to the component GCP infrastructure skills - gcp-tf-conventions, gcp-iam-vpc, gke-cluster, gke-nodes, gke-storage, gar, gke-gpu-operator, gke-validate, and optionally gar-mirror. Use when setting up, reviewing, or tearing down the full GCP foundation end-to-end; not for runtime installation, functions, or stream validation.
version: "1.0.0"
author: NVIDIA Omniverse Streaming
tags: ["gcp", "gke", "terraform", "gpu"]
tools: ["Shell", "Read", "Write"]
metadata:
  author: "NVIDIA Omniverse Streaming"
---

<!-- SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved. -->
<!-- SPDX-License-Identifier: CC-BY-4.0 AND Apache-2.0 -->

# GCP Infra Orchestrator

## Purpose

Set up the GCP infrastructure foundation for KAS/NVCF self-hosted on GKE by
reading and applying the smaller component skills. This skill is the entrypoint
for end-to-end GCP foundation work; it should not carry detailed Terraform,
node, GPU Operator, or validation logic directly.

Use this for infra setup only. Use later NVCF skills for runtime installation,
NVCA, functions, stream validation, caches, UCC, OVDC, or storage APIs. Use
`gar-mirror` after the Artifact Registry repository exists when images or OCI
Helm charts need to be mirrored from NGC.

## Component Skills

Run or read these skills in order:

| Stage | Skill | Scope |
|---|---|---|
| 00 | `gcp-tf-conventions` | Terraform ownership, labels, state, secrets, and module layout rules. |
| 01 | `gcp-iam-vpc` | Project APIs, VPC, subnet + secondary ranges, Cloud Router/NAT, node service account. |
| 02 | `gke-cluster` | GKE Standard regional cluster, private nodes, Workload Identity, system pool, kubeconfig handoff. |
| 03 | `gke-nodes` | Compute and GPU node pools, GPU type mapping, NVCA labels, reservations, quota preflight. |
| 04 | `gke-storage` | PD CSI check, cluster-labeled Hyperdisk/PD StorageClasses, optional GCS bucket + WI binding. |
| 05 | `gar` | Artifact Registry Docker repository and node pull permission. |
| 06 | `gke-gpu-operator` | Google COS driver installer + NVIDIA GPU Operator Helm install. |
| 07 | `gke-validate` | Read-only health checks plus ephemeral CUDA smoke test. |
| optional | `gar-mirror` | NGC image and OCI chart mirror into Artifact Registry. |
| optional | `gke-container-cache` | NVCF container cache with node pulls routed through GKE containerd `registryHosts` (not the chart's DaemonSet). |

Cloud parity mapping:

| Azure foundation | AWS foundation | GCP foundation |
|---|---|---|
| Resource group | Terraform stack + tags | Project + Terraform stack + labels |
| VNet/subnets | VPC, subnets, NAT gateways | Custom VPC, subnet with pod/service secondary ranges, Cloud NAT |
| User-assigned identity | Node IAM role | Dedicated node service account |
| AKS | EKS | GKE Standard (regional) |
| Workload identity | IRSA / Pod Identity | Workload Identity Federation for GKE |
| ACR | ECR repositories | Artifact Registry repository |
| Blob storage | (S3, optional) | GCS bucket (optional) |
| Azure Disk CSI | EBS CSI addon | PD CSI addon (Hyperdisk/PD) |
| GPU node pool | GPU managed node group | Single-zone GPU node pool |
| GPU enablement | GPU Operator | Google COS driver installer + GPU Operator |

## Required Inputs

Collect these once, then pass them to the component skills:

| Input | Notes |
|---|---|
| `GCP_PROJECT_ID` | Must be `ACTIVE` and readable by the caller and by ADC. |
| `GCP_REGION` | Default `us-east5` only when the user has no preference. |
| `CLUSTER_NAME` | Lowercase letters, digits, hyphens; starts with a letter. Keep under 20 chars for downstream naming (service account IDs, streaming). |
| `OWNER` | Owner/team label (sanitized to a valid GCP label value). |

Confirm these when missing:

| Input | Default |
|---|---|
| node subnet / pod range / service range | `10.10.0.0/20` / `10.20.0.0/16` / `10.30.0.0/20` |
| release channel | `REGULAR` |
| `MASTER_AUTHORIZED_CIDRS` | empty (warn that the endpoint is public but IAM-gated) |
| system pool | `n4-standard-8`, 1 per zone across 3 zones |
| compute pool | `n4-standard-8`, `1`/`1`/`3`, single zone |
| `GPU_TYPE` | `RTX_PRO_6000` (`g4-standard-192`, 4 GPUs); `L4` is the fallback |
| `GPU_ZONE` | `us-east5-c` (confirm with the accelerator preflight) |
| GPU initial/min/max | `1` / `0` / `2` |
| `RESERVATION_NAME` | unset; required if the org enforces `gpuRequireReservation` |
| `GPU_OPERATOR_VERSION` | `v26.3.1` |
| `GAR_REPOSITORY` | `${CLUSTER_NAME}` |
| `GCS_BUCKET_NAME` | unset (GCS skipped) |
| `DELETION_PROTECTION` | `true` |

When the stack includes OVDC, collect these and pass them unchanged to
`gke-nodes` and `gke-validate`:

| Input | Default | Notes |
|---|---|---|
| `OVDC_REPLICAS` | `0` | `0` means OVDC capacity is not part of this run. |
| `OVDC_MEMORY_REQUEST_GIB` | required when `OVDC_REPLICAS > 0` | Rendered OVDC pod memory request, rounded up to GiB. |
| `OVDC_PLATFORM_RESERVE_GIB` | `8` | Per-node allocatable-memory headroom. |

Do not use a GPU node as an OVDC capacity fallback.

## Tooling Preflight

```bash
for t in gcloud terraform kubectl helm jq; do command -v "$t" >/dev/null || echo "missing: $t"; done
gke-gcloud-auth-plugin --version >/dev/null 2>&1 || echo "missing: gcloud components install gke-gcloud-auth-plugin"
gcloud auth list --filter=status:ACTIVE --format='value(account)'
gcloud auth application-default print-access-token >/dev/null || echo "run: gcloud auth application-default login"
gcloud projects describe "$GCP_PROJECT_ID" --format='value(lifecycleState)'
```

Also run the `gke-nodes` accelerator, quota, and **capacity-probe** gate
before planning. Do not tell the user GPUs are available until a probe VM of
the exact shape was created in the target zone.
`gar-mirror` additionally needs `yq` and `regsync`.

## Mode Detection

Default to generate mode: create Terraform and helper scripts for review under
`generated/`. Use deploy mode only when the user explicitly asks to apply,
deploy, create, provision, run, or execute the stack.

Only enter destroy mode when the user explicitly requests teardown or cleanup:

- "destroy cluster ..."
- "terraform destroy ..."
- "tear down cluster ..."
- "clean up cluster ..."
- "delete the cluster ..."
- "remove the stack ..."

## Generate Workflow

1. Read `gcp-tf-conventions` first and apply its rules to every generated file.
2. Use `gcp-iam-vpc`, `gke-cluster`, `gke-nodes`, `gar`, and (when
   `GCS_BUCKET_NAME` is set) the `gke-storage` GCS block to generate one
   Terraform root stack at `generated/terraform/gcp/envs/<cluster>/`. When
   `OVDC_REPLICAS > 0`, size the compute pool through the OVDC capacity
   contract.
3. Use `gke-storage` to generate `generated/<cluster>-storage.sh`.
4. Use `gke-gpu-operator` to generate `generated/<cluster>-gpu-operator.sh`.
5. Use `gke-validate` to generate `generated/<cluster>-validate.sh`, passing
   the OVDC inputs.
6. Keep every generated script runnable on bash 3.2 (macOS `/bin/bash`): no
   `mapfile`/`readarray`, `declare -A`, or `${var,,}`; guard empty arrays
   before expanding them under `set -u`.
7. Print the generated paths and the exact command order for review.

Expected generated layout:

```text
generated/
├── <cluster>-storage.sh
├── <cluster>-gpu-operator.sh
├── <cluster>-validate.sh
└── terraform/gcp/envs/<cluster>/
    ├── main.tf
    ├── providers.tf
    ├── variables.tf
    ├── outputs.tf
    └── terraform.tfvars
```

## Deploy Workflow

Run from the generated Terraform environment directory after reading the plan:

```bash
cd "generated/terraform/gcp/envs/${CLUSTER_NAME}"
terraform fmt -recursive
terraform init
terraform validate
terraform plan -out=tfplan
terraform apply tfplan
cd -

gcloud container clusters get-credentials "$CLUSTER_NAME" \
  --region "$GCP_REGION" --project "$GCP_PROJECT_ID"
kubectl config delete-context "$CLUSTER_NAME" >/dev/null 2>&1 || true
kubectl config rename-context "gke_${GCP_PROJECT_ID}_${GCP_REGION}_${CLUSTER_NAME}" "$CLUSTER_NAME"
```

Read the plan before applying. Investigate every destroy/replace and every
resource outside the expected GCP foundation list. If the GPU pool apply fails
on stockout or a reservation policy, follow the `gke-nodes` guidance; re-run
`terraform apply` rather than deleting a partially created pool.

Then run the post-Terraform scripts in order:

```bash
bash "generated/${CLUSTER_NAME}-storage.sh"
bash "generated/${CLUSTER_NAME}-gpu-operator.sh"
bash "generated/${CLUSTER_NAME}-validate.sh"
```

`terraform apply` exiting `0` does not prove nodes exist: after a stockout
GKE leaves the pool `RUNNING` with `0` nodes. Check
`kubectl get nodes -L node-type` before the scripts, and treat a missing
pool as a capacity problem (see `gke-nodes`), not a Terraform failure.

Exit `0` from validation means the foundation is ready. Exit `1` means one or
more checks failed; read `generated/<cluster>-validate-report.json`. Exit `2`
means preflight failed.

Downstream NVCF notes (observed on GKE with the 26.10.1 stack):

- `nvcf-cli cluster register --region` is validated by ICMS (`icms-service-oss`
  0.7.7) against a fixed list compiled into the service: `asia-east1
  asia-northeast1 asia-south1 asia-southeast1 europe-central2 europe-north1
  europe-west1 europe-west4 us-central1 us-east1 us-east4 us-west1`. Other GCP
  regions (for example `asia-southeast2`) fail with HTTP 400 "not one of the
  supported regions". Register with the nearest listed name; it is an NVCF
  label only and does not move workloads.
- Install LLS after the NVCA compute plane: the LLS install needs the
  `nvcf-backend` namespace that NVCA creates.

Storage APIs on GCS (observed with `storage-service` 1.2.3, Discovery 2.3.11):

- There is no native GCS adapter. Run the S3 adapter against the GCS XML API
  (`https://storage.googleapis.com`, region `auto`) with a GCS HMAC key on a
  service account that has `roles/storage.objectUser` on the bucket only.
- Create the HMAC key outside Terraform (`google_storage_hmac_key` writes the
  secret to state) and load it straight into the Kubernetes Secret. The org
  policy `constraints/iam.disableServiceAccountKeyCreation` can block key
  creation for project service accounts; if so, grant bucket access to an
  approved service account that already holds a key (`gcs_extra_object_users`).
- `readRedirectSize` is the minimum object size that gets a redirect; `"0"`
  redirects every read (HTTP 300 with a SigV4 presigned URL and
  `additional_headers` such as `If-Match`). A 300 on GET is expected, not a
  failure.
- OVCC is a reverse proxy, not a forward proxy (`CONNECT` returns 405). To read
  through it, send the presigned path and query to
  `https://ovcc.ovcc.svc.cluster.local:14128/` with
  `Host: storage.googleapis.com` and the `If-Match` header. Expect MISS, then
  HIT.
- Storage events do not work on GCS: `storageEvents` accepts only AWS SQS and
  Azure Service Bus, so bucket changes never reach Event Aggregation (Storage
  Service logs "no event subscribers are configured"). The notification
  services (RabbitMQ, Event Aggregation, Event Consumer) deploy and pass their
  own checks. With notifications deployed, `storage-api-integration-tests`
  1.0.18 passes 4 of 6; `test_storage_write_triggers_non_durable_consumer_event_grpc`
  and `_rest` fail on GCP. With storage only, it selects 0 tests (all tests are
  cross-service). For event coverage, back the cluster with S3 + SQS or
  Blob + Service Bus instead.
- An outside service that allowlists by source IP sees the Cloud NAT address.
  Reserve a static NAT IP first (see `gcp-iam-vpc`).

## Destroy Workflow

Before running any destroy, print the following and require exact cluster-name
confirmation:

```text
You are about to destroy the full GCP stack for cluster <CLUSTER_NAME>
in project <GCP_PROJECT_ID>:

  Step 1 - GPU operator (Helm):  helm uninstall gpu-operator
  Step 2 - Resources GKE created outside Terraform: delete LoadBalancer
           Services, Ingresses, Gateways (forwarding rules, health checks,
           k8s-* firewall rules) and PVCs (persistent disks)
  Step 3 - GCP infra (Terraform): disable deletion protection, then
           terraform destroy deletes GKE, node pools, Artifact Registry,
           VPC, NAT, node service account (and the GCS bucket if empty)
  Step 4 - Sweep leaked disks labeled kas-cluster=<CLUSTER_NAME> or
           goog-k8s-cluster-name=<CLUSTER_NAME>

Type the cluster name to confirm:
```

Only proceed if the user types the cluster name exactly.

A real deployment provisions GCP resources outside Terraform state: Services of
`type=LoadBalancer`, Ingress, and Gateway objects create forwarding rules,
backend services/target pools, health checks, and `k8s-*` firewall rules on
the cluster VPC; every PVC creates a persistent disk. Leftover `k8s-*` firewall
rules block deleting the VPC (`resourceInUseByAnotherResource`), and leaked
disks keep billing.

**Scoping guarantee.** The extra steps never touch Terraform-owned resources
and never touch another cluster's resources. Firewall-rule cleanup is limited
to the Terraform-created VPC dedicated to this cluster. Disk cleanup requires
this cluster's `kas-cluster` or `goog-k8s-cluster-name` label and no attached
users. Every destructive step outside Terraform prints the exact resources and
re-confirms the cluster name first.

```bash
# --- Step 0: kube context ---
# Destroy may run from a fresh machine or a reset kubeconfig. Without this, the
# Helm/kubectl cleanup below silently no-ops and leaves LBs and disks that block
# terraform destroy. If the cluster is already gone (re-run after a partial
# destroy), skip Steps 1-2 and continue at Step 3.
gcloud container clusters get-credentials "$CLUSTER_NAME" \
  --region "$GCP_REGION" --project "$GCP_PROJECT_ID"
kubectl config delete-context "$CLUSTER_NAME" >/dev/null 2>&1 || true
kubectl config rename-context "gke_${GCP_PROJECT_ID}_${GCP_REGION}_${CLUSTER_NAME}" "$CLUSTER_NAME"
kubectl --context "$CLUSTER_NAME" get nodes >/dev/null || {
  echo "ERROR: cannot reach $CLUSTER_NAME; fix access before cleanup, or resources outside Terraform will leak" >&2
  exit 1
}

# --- Step 1: GPU operator (Helm) ---
helm uninstall gpu-operator \
  --kube-context "$CLUSTER_NAME" \
  --namespace gpu-operator \
  --wait --timeout 5m || true
kubectl --context "$CLUSTER_NAME" delete namespace gpu-operator --ignore-not-found

# Pin identity up front - the network name scopes the firewall cleanup below.
CLUSTER_NETWORK="$(gcloud container clusters describe "$CLUSTER_NAME" \
  --region "$GCP_REGION" --project "$GCP_PROJECT_ID" --format='value(network)')"
CLUSTER_ZONES="$(gcloud container clusters describe "$CLUSTER_NAME" \
  --region "$GCP_REGION" --project "$GCP_PROJECT_ID" --format='value(locations)' | tr ';' ' ')"
echo "Cluster $CLUSTER_NAME -> network $CLUSTER_NETWORK, zones $CLUSTER_ZONES"

# --- Step 2: release resources GKE created outside Terraform ---
# 2a. Ingress and Gateway objects (GCLB), then LoadBalancer Services.
kubectl --context "$CLUSTER_NAME" delete ingress --all -A --wait=true --timeout=5m 2>/dev/null || true
kubectl --context "$CLUSTER_NAME" delete gateway --all -A --wait=true --timeout=5m 2>/dev/null || true
kubectl --context "$CLUSTER_NAME" get svc -A \
  -o jsonpath='{range .items[?(@.spec.type=="LoadBalancer")]}{.metadata.namespace}/{.metadata.name}{"\n"}{end}' \
  | while IFS=/ read -r ns name; do
      [ -n "$name" ] && kubectl --context "$CLUSTER_NAME" -n "$ns" \
        delete svc "$name" --wait=true --timeout=5m || true
    done

# 2b. Wait up to ~4 min for the service controller to remove its k8s-* firewall
#     rules from this cluster's dedicated network.
k8s_firewalls() {
  gcloud compute firewall-rules list --project "$GCP_PROJECT_ID" \
    --filter="network~/${CLUSTER_NETWORK}\$ AND name~^k8s-" --format='value(name)'
}
for i in $(seq 1 12); do
  [ -z "$(k8s_firewalls)" ] && break
  echo "Waiting for GKE LB firewall rules to release ($i/12): $(k8s_firewalls | tr '\n' ' ')"
  sleep 20
done

# 2c. Delete all PVCs so the PD CSI driver deletes their disks while it still runs.
kubectl --context "$CLUSTER_NAME" delete pvc --all -A --wait=true --timeout=5m || true
```

Some `k8s-*` health-check firewall rules can survive until the cluster is
deleted; that is expected. They are handled in Step 3b.

```bash
# --- Step 3: GCP infra (Terraform) ---
TF_DIR="generated/terraform/gcp/envs/${CLUSTER_NAME}"
# deletion_protection is a Terraform-side guard; flipping it makes no API call.
terraform -chdir="$TF_DIR" apply -auto-approve -var deletion_protection=false \
  -target=google_container_cluster.this
terraform -chdir="$TF_DIR" destroy -auto-approve
```

**Step 3b - only if destroy fails deleting the VPC** with
`resourceInUseByAnotherResource`. List the leftover GKE-created firewall rules
on this cluster's dedicated network. **Print them to the user and require exact
cluster-name confirmation**, then delete them and re-run destroy:

```bash
leftover_fw="$(gcloud compute firewall-rules list --project "$GCP_PROJECT_ID" \
  --filter="network~/${CLUSTER_NETWORK}\$ AND (name~^k8s- OR name~^gke-${CLUSTER_NAME}-)" \
  --format='value(name)')"
echo "Leftover firewall rules on ${CLUSTER_NETWORK}:"
printf '  %s\n' $leftover_fw
# after confirmation:
for fw in $leftover_fw; do
  gcloud compute firewall-rules delete "$fw" --project "$GCP_PROJECT_ID" --quiet
done
terraform -chdir="$TF_DIR" destroy -auto-approve
```

**Step 4 - backstop sweep of leaked disks** (not in Terraform state).
Discover first; the filter requires this cluster's label, no attached users,
and a zone of this cluster:

```bash
zone_filter="$(printf 'zone:(%s)' "$CLUSTER_ZONES")"
leaked_disks="$(gcloud compute disks list --project "$GCP_PROJECT_ID" \
  --filter="${zone_filter} AND -users:* AND (labels.kas-cluster=${CLUSTER_NAME} OR labels.goog-k8s-cluster-name=${CLUSTER_NAME})" \
  --format='value(name,zone.basename(),description)')"
echo "Leaked disks (name, zone, description):"
echo "${leaked_disks:-  (none)}"
```

**Print `leaked_disks` to the user and require exact cluster-name
confirmation.** Only then delete them:

```bash
echo "$leaked_disks" | awk 'NF {print $1, $2}' | while read -r disk zone; do
  echo "Deleting leaked disk $disk ($zone)"
  gcloud compute disks delete "$disk" --zone "$zone" --project "$GCP_PROJECT_ID" --quiet
done
```

Notes:

- The Artifact Registry repository is destroyed with the stack, including any
  mirrored images. Export or keep them (`terraform state rm`) first if needed.
- The GCS bucket has `force_destroy = false`, so `terraform destroy` stops on a
  non-empty bucket. Empty it deliberately or `terraform state rm` it to keep it.
- Project APIs are not disabled (`disable_on_destroy = false`).
- External forwarding rules are not on the VPC, so they do not block destroy.
  If Step 2 timed out, list regional forwarding rules whose description names a
  Service from this cluster before deleting anything by hand.

## Validation Checklist

- [ ] Component skills were read instead of recreating detailed logic here.
- [ ] Generated Terraform follows `gcp-tf-conventions`.
- [ ] GPU Operator and the driver installer stay outside Terraform state.
- [ ] `gar-mirror` remains optional and separate from infra apply.
- [ ] Deploy renames the kube-context to `$CLUSTER_NAME` before the scripts run.
- [ ] Destroy requires exact cluster-name confirmation.
- [ ] Destroy deletes Ingress, Gateway, LoadBalancer Services, and PVCs before
      `terraform destroy`, flips `deletion_protection` first, and sweeps leaked
      disks after.
- [ ] Out-of-Terraform deletes are scoped to this cluster (dedicated VPC for
      firewall rules; cluster labels, cluster zones, and no users for disks),
      and each prints the resources and re-confirms first.
