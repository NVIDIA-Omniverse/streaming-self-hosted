---
name: gke-storage
description: Make GKE persistent storage ready for KAS/NVCF - verify the managed Compute Engine PD CSI driver, create cluster-labeled Hyperdisk (default) and pd-balanced StorageClasses, and optionally create a GCS bucket with Workload Identity access. Use after gke-nodes and before gar or gke-gpu-operator.
version: "1.0.0"
author: NVIDIA Omniverse Streaming
tags: ["gcp", "gke", "pd-csi", "storage", "storageclass", "gcs"]
tools: ["Shell", "Read", "Write"]
metadata:
  author: "NVIDIA Omniverse Streaming"
---

<!-- SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved. -->
<!-- SPDX-License-Identifier: CC-BY-4.0 AND Apache-2.0 -->

# GKE Storage - PD CSI, Default StorageClass, Optional GCS

## What This Skill Produces

1. `generated/<cluster-name>-storage.sh` - a bash script that:
   - Verifies the GKE-managed Compute Engine Persistent Disk CSI driver is
     enabled (enabled by `gke-cluster`; enables it if missing).
   - Creates `kas-hyperdisk` (`hyperdisk-balanced`, cluster default) and
     `kas-pd` (`pd-balanced`) StorageClasses. Both label every disk they
     provision with `kas-cluster=<cluster-name>`.
   - Removes the default annotation from GKE's built-in `standard-rwo`,
     `standard`, and `premium-rwo` StorageClasses so exactly one default
     remains.
   - Binds and deletes a probe PVC to prove dynamic provisioning works.
2. Optional, when `GCS_BUCKET_NAME` is set: Terraform for a GCS bucket in the
   same root module, plus an IAM binding that grants a Kubernetes service
   account access through Workload Identity Federation (no GSA keys).

## Why

GKE ships a working PD CSI driver, so unlike EKS there is no missing driver to
install. There are two gaps:

1. Disk type. GKE's built-in default `standard-rwo` is `pd-balanced`, which
   cannot attach to the Hyperdisk-only N4/C4/G4 nodes this foundation uses by
   default (`gke-nodes`). The default must be `hyperdisk-balanced`. `kas-pd`
   remains available for pods pinned to G2/N1 nodes.
2. Ownership. The PD CSI driver labels most, but not all, disks with
   `goog-k8s-cluster-name`. The `kas-*` classes add `kas-cluster=<cluster>` to
   every disk, so `gcp-infra` destroy can scope its leaked-disk sweep to this
   cluster with either label and never touch another cluster's disks.

## Prerequisites

- `gke-nodes` has been applied.
- kubeconfig context works for `CLUSTER_NAME`.
- Stateful NVCF pods (Cassandra, NATS, OpenBao, OVDC, UCC) land on the N4
  system/compute pools, which require Hyperdisk. If the user changed those
  pools to N2/E2, set `DEFAULT_STORAGE_CLASS=kas-pd`.

## Inputs

| Input | Default | Notes |
|---|---|---|
| `CLUSTER_NAME` | required | Cluster name and kube-context. |
| `GCP_PROJECT_ID` | required | |
| `GCP_REGION` | required | |
| `DEFAULT_STORAGE_CLASS` | `kas-hyperdisk` | `kas-hyperdisk` or `kas-pd`. |
| `GCS_BUCKET_NAME` | unset | Globally unique; enables the Terraform GCS block. |
| `GCS_WI_NAMESPACE` | `default` | Namespace of the KSA granted bucket access. |
| `GCS_WI_SERVICE_ACCOUNT` | unset | KSA name granted bucket access. Required with `GCS_BUCKET_NAME`. |
| `GCS_ROLE` | `roles/storage.objectUser` | Read/write objects; use `roles/storage.objectViewer` for read-only. |

## Terraform - Optional GCS Bucket

Add these resources to the cluster's root module only when `GCS_BUCKET_NAME`
is set. Do not create a new workspace.

```hcl
data "google_project" "this" {}

resource "google_storage_bucket" "kas" {
  count                       = var.gcs_bucket_name == "" ? 0 : 1
  name                        = var.gcs_bucket_name
  location                    = upper(var.gcp_region)
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  force_destroy               = false
  labels                      = local.common_labels

  versioning {
    enabled = true
  }
}

# Workload Identity Federation principal for one KSA - no Google service account
# and no key. The KSA needs no annotation for this direct-principal form.
resource "google_storage_bucket_iam_member" "kas_wi" {
  count  = var.gcs_bucket_name == "" ? 0 : 1
  bucket = google_storage_bucket.kas[0].name
  role   = var.gcs_role
  member = "principal://iam.googleapis.com/projects/${data.google_project.this.number}/locations/global/workloadIdentityPools/${var.gcp_project_id}.svc.id.goog/subject/ns/${var.gcs_wi_namespace}/sa/${var.gcs_wi_service_account}"
}

output "gcs_bucket_name" {
  value = var.gcs_bucket_name
}
```

`force_destroy = false` makes `terraform destroy` stop on a non-empty bucket,
so mirrored or generated data is never deleted by accident.

## Bash Script

Generate `generated/<cluster>-storage.sh`:

```bash
#!/bin/bash
set -euo pipefail

: "${CLUSTER_NAME:?Set CLUSTER_NAME before running}"
: "${GCP_PROJECT_ID:?Set GCP_PROJECT_ID before running}"
: "${GCP_REGION:?Set GCP_REGION before running}"
DEFAULT_STORAGE_CLASS="${DEFAULT_STORAGE_CLASS:-kas-hyperdisk}"
case "$DEFAULT_STORAGE_CLASS" in
  kas-hyperdisk|kas-pd) ;;
  *) echo "ERROR: DEFAULT_STORAGE_CLASS must be kas-hyperdisk or kas-pd" >&2; exit 1 ;;
esac
# Check tools before the first cluster change so a missing tool cannot leave a partial run.
for tool in gcloud kubectl jq; do
  command -v "$tool" >/dev/null 2>&1 || { echo "ERROR: $tool is required but not installed" >&2; exit 1; }
done
KCTX=(--context "$CLUSTER_NAME")

echo "==> Checking PD CSI driver addon on ${CLUSTER_NAME}"
pd_enabled="$(gcloud container clusters describe "$CLUSTER_NAME" \
  --region "$GCP_REGION" --project "$GCP_PROJECT_ID" \
  --format='value(addonsConfig.gcePersistentDiskCsiDriverConfig.enabled)')"
if [[ "$(printf '%s' "$pd_enabled" | tr '[:upper:]' '[:lower:]')" != "true" ]]; then
  echo "    PD CSI driver disabled - enabling (cluster update, may take minutes)"
  gcloud container clusters update "$CLUSTER_NAME" \
    --region "$GCP_REGION" --project "$GCP_PROJECT_ID" \
    --update-addons=GcePersistentDiskCsiDriver=ENABLED
fi

echo "==> Creating kas-hyperdisk and kas-pd StorageClasses (default: ${DEFAULT_STORAGE_CLASS})"
for sc_type in kas-hyperdisk:hyperdisk-balanced kas-pd:pd-balanced; do
  sc="${sc_type%%:*}"; disk_type="${sc_type#*:}"
  is_default=false; [[ "$sc" == "$DEFAULT_STORAGE_CLASS" ]] && is_default=true
  kubectl "${KCTX[@]}" apply -f - <<EOF
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: ${sc}
  annotations:
    storageclass.kubernetes.io/is-default-class: "${is_default}"
provisioner: pd.csi.storage.gke.io
volumeBindingMode: WaitForFirstConsumer
reclaimPolicy: Delete
allowVolumeExpansion: true
parameters:
  type: ${disk_type}
  labels: kas-cluster=${CLUSTER_NAME},managed-by=gke-storage
EOF
done

echo "==> Removing default annotation from GKE built-in StorageClasses"
for sc in standard-rwo standard premium-rwo; do
  if kubectl "${KCTX[@]}" get storageclass "$sc" >/dev/null 2>&1; then
    kubectl "${KCTX[@]}" annotate storageclass "$sc" \
      storageclass.kubernetes.io/is-default-class=false --overwrite
  fi
done

defaults="$(kubectl "${KCTX[@]}" get storageclass -o json \
  | jq -r '[.items[] | select(.metadata.annotations["storageclass.kubernetes.io/is-default-class"]=="true") | .metadata.name] | join(",")')"
if [[ "$defaults" != "$DEFAULT_STORAGE_CLASS" ]]; then
  echo "ERROR: expected exactly one default StorageClass (${DEFAULT_STORAGE_CLASS}), found: ${defaults:-none}" >&2
  exit 1
fi

echo "==> Probing dynamic provisioning"
probe="kas-storage-probe-$$"
cleanup() {
  # One resource list: "delete pod X pvc X" would treat "pvc" as a pod name.
  kubectl "${KCTX[@]}" delete pod,pvc "$probe" -n default --ignore-not-found --wait=false >/dev/null 2>&1 || true
}
trap cleanup EXIT
kubectl "${KCTX[@]}" apply -n default -f - <<EOF
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: ${probe}
spec:
  accessModes: ["ReadWriteOnce"]
  resources:
    requests:
      storage: 10Gi   # hyperdisk-balanced minimum is 4 GB
---
apiVersion: v1
kind: Pod
metadata:
  name: ${probe}
spec:
  nodeSelector:
    node-type: system
  containers:
    - name: probe
      image: busybox:1.36
      command: ["sh", "-c", "echo ok > /data/ok && cat /data/ok"]
      volumeMounts:
        - name: data
          mountPath: /data
  restartPolicy: Never
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: ${probe}
EOF
kubectl "${KCTX[@]}" wait -n default pvc "$probe" --for=jsonpath='{.status.phase}'=Bound --timeout=180s
kubectl "${KCTX[@]}" wait -n default pod "$probe" --for=jsonpath='{.status.phase}'=Succeeded --timeout=180s
echo "    PVC bound and pod wrote to the volume"

kubectl "${KCTX[@]}" get storageclass
echo "done."
```

## Generation Rules

- Read `gcp-tf-conventions` before generating Terraform.
- The script must be idempotent: `apply -f -` and `annotate --overwrite` are
  safe to re-run, and the probe resources are deleted on every exit path.
- `hyperdisk-balanced` disks must be at least 4 GB; a smaller PVC fails with
  `Disk size cannot be smaller than 4 GB` and stays `Pending`. N4/C4 nodes
  cannot attach `pd-*` disks, so `kas-pd` is not a fallback there. Before
  installing a chart, check its PVC requests (for example
  `helmfile template | grep -A3 'kind: PersistentVolumeClaim'` and
  `volumeClaimTemplates`) and raise any request below `4Gi`.
- Always set `volumeBindingMode: WaitForFirstConsumer` so disks are created in
  the zone of the scheduled pod (system nodes span three zones; the GPU and
  compute pools are single-zone).
- Always set the `labels` parameter with `kas-cluster=<cluster>`; destroy
  depends on it.
- Do not patch GKE-managed `*-rwx` Filestore classes; GKE reconciles them back.
  If RWX volumes are needed, enable the Filestore CSI addon and create a
  separate `filestore-rwx` class with `network: <cluster VPC>` (see the mega
  `gcp-cluster` skill).
- PD encryption at rest is on by default with Google-managed keys. Add the
  `disk-encryption-kms-key` parameter only when the user supplies a CMEK key.
- GCS resources are optional and live in the same root module as the cluster.

## Destroy Notes

The StorageClass is a Kubernetes object and disappears with the cluster. PVC
disks are not in Terraform state: `gcp-infra` destroy deletes PVCs before the
cluster and then sweeps unattached disks labeled `kas-cluster=<cluster>` or
`goog-k8s-cluster-name=<cluster>`.

## Validation Checklist

- [ ] PD CSI driver addon is enabled.
- [ ] `kas-hyperdisk` and `kas-pd` exist and use `pd.csi.storage.gke.io`.
- [ ] Exactly one default StorageClass exists, and its disk type works on the
      N4/C4 pools (`kas-hyperdisk` unless the CPU pools were changed).
- [ ] `volumeBindingMode: WaitForFirstConsumer` is set.
- [ ] Provisioned disks carry the `kas-cluster=<cluster>` label.
- [ ] The probe PVC bound and the probe pod succeeded.
- [ ] When `GCS_BUCKET_NAME` is set, the bucket has uniform access, public
      access prevention, and a Workload Identity principal binding; no GSA key
      exists.
