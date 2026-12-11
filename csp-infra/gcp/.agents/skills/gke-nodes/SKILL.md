---
name: gke-nodes
description: Generate Terraform for additional GKE node pools for KAS/NVCF workloads - a CPU compute pool and a single-zone NVIDIA GPU pool (RTX PRO 6000 on G4 by default; L4/T4 alternatives) with GPU Operator-ready driver settings, NVCA GPU labels, optional reservations, and quota/capacity preflight. Use after gke-cluster and before gke-storage.
version: "1.0.0"
author: NVIDIA Omniverse Streaming
tags: ["gcp", "gke", "node-pools", "gpu"]
tools: ["Shell", "Read", "Write"]
metadata:
  author: "NVIDIA Omniverse Streaming"
---

<!-- SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved. -->
<!-- SPDX-License-Identifier: CC-BY-4.0 AND Apache-2.0 -->

# GKE Additional Node Pools

## What This Skill Produces

Generate Terraform for workload node pools on an existing GKE cluster:

- `compute` node pool for CPU-heavy services such as streaming proxy,
  gateway-side helpers, and OVDC
- `gpu` node pool for function workloads

Do not create the GKE control plane here. Do not install GPU Operator or the
driver-installer DaemonSet here; use `gke-gpu-operator`.

When a GPU pool fails on a reservation org policy, see
[Reservations](#reservations) below.

## Inputs

Required:

| Input | Notes |
|---|---|
| `CLUSTER_NAME` / cluster ID | Existing GKE cluster from `gke-cluster`. |
| `GCP_PROJECT_ID`, `GCP_REGION` | Cluster project and location. |
| `node_service_account_email` | From `gcp-iam-vpc`. |

Defaults:

| Input | Default |
|---|---|
| `GPU_ZONE` | `us-east5-c` when `GCP_REGION=us-east5`; otherwise a zone that the accelerator preflight confirms |
| `COMPUTE_ZONE` | `${GPU_ZONE}` |
| `COMPUTE_MACHINE_TYPE` | `n4-standard-8` |
| compute initial / min / max | `1` / `1` / `3` |
| `GPU_TYPE` | `RTX_PRO_6000` |
| `GPU_MACHINE_TYPE`, accelerator, count, product label | from the GPU type table |
| `GPU_IMAGE_TYPE` | `COS_CONTAINERD` |
| GPU initial / min / max | `1` / `0` / `2` |
| GPU boot disk | `200` GB; type from the GPU type table |
| `RESERVATION_NAME` | unset (on-demand capacity) |
| `GPU_LOCAL_SSD_COUNT` | `0`; must match the reservation (for example `4` for a G4 reservation that requires local SSD) |
| `ENABLE_SOCKET_BUFFER_TUNING` | `false` |

Both workload pools are single-zone, so per-zone counts equal pool totals. The
GPU pool must be single-zone so GPU workloads and LLS land in one zone; keep
the compute pool in the same zone unless the user asks otherwise.

## GPU Type Table

Resolve every column from `GPU_TYPE` in one place. An unknown `GPU_TYPE` is an
error; never fall through to a default silently.

| `GPU_TYPE` | Accelerator | Machine type | GPUs | `nvidia.com/gpu.product` | Boot disk |
|---|---|---|---|---|---|
| `RTX_PRO_6000` (default) | `nvidia-rtx-pro-6000` | `g4-standard-192` | 4 | `NVIDIA-RTX-PRO-6000` | `hyperdisk-balanced` |
| `RTX_PRO_6000_VWS` | `nvidia-rtx-pro-6000-vws` | `g4-standard-48` | 1 | `NVIDIA-RTX-PRO-6000` | `hyperdisk-balanced` |
| `L4` | `nvidia-l4` | `g2-standard-48` | 4 | `NVIDIA-L4` | `pd-balanced` |
| `T4` | `nvidia-tesla-t4` | `n1-standard-16` | 1 | `Tesla-T4` | `pd-balanced` |

Notes:

- KAS streaming needs RTX-capable GPUs (RTX PRO 6000, L4). A100/H100
  (`a2-*`/`a3-*`) have no RT cores and are not suitable for Kit rendering.
  T4 is for smoke tests only.
- G4 is not offered in every region, and some orgs block it with
  `custom.RestrictG4`; fall back to `L4`. Some regions only have VWS quota
  (`NVIDIA_RTX_PRO_6000_VWS_GPUS`).
- Smaller sizes are fine if the accelerator count matches the machine
  (`g2-standard-4..32` = 1 L4, `-24` = 2, `-48` = 4, `-96` = 8;
  `g4-standard-48` = 1, `-96` = 2, `-192` = 4).
- Always confirm the accelerator string with
  `gcloud compute accelerator-types list --filter="zone:${GPU_ZONE}"`.
- NVCF deploy names come from NVCA, not from this table. NVCA derives the GPU
  name from the `nvidia.com/gpu.product` label that GPU Feature Discovery
  writes (it replaces the value set at pool creation) and registers instance
  type `NCP.GPU.<NAME>_<count>x`. The mapping is not a simple rule. Observed:

  | Pool | Product label after GFD | NVCA `gpu` | `instanceType` |
  |---|---|---|---|
  | `n1-standard-16` + 1× T4 | `Tesla-T4` | `TESLA` | `NCP.GPU.TESLA_1x` |
  | `g4-standard-48` (1× RTX PRO 6000) | `NVIDIA-RTX-PRO-6000-Blackwell-Server-Edition` | `RTXPRO6000` | `NCP.GPU.RTXPRO6000_1x` |

  The node label `nvca.nvcf.nvidia.io/instance-type` shows the type without
  the `_<count>x` suffix (for example `NCP.GPU.TESLA`), and the deploy API
  rejects that form. For any GPU, read `gpu` and `instanceType` from
  `nvcf-cli cluster agent status` before writing the deploy spec. Select GPU
  nodes with `node-type=gpu`, never the product label.
- T4 (`n1-standard-16` + 1× `nvidia-tesla-t4`, `pd-balanced`) is a separate
  capacity pool from L4 and RTX PRO 6000 and can be available when both are
  stocked out. It is RTX-capable but much slower; use it to unblock Level 1,
  not to judge streaming quality.

## Required Labels

```text
all pools:  cloud.google.com/gke-metrics-agent-scaling-level=100
compute:    node-type=compute
gpu:        node-type=gpu
            nvidia.com/gpu.present=true
            nvidia.com/gpu.product=<product label from the GPU type table>
            gke-no-default-nvidia-gpu-device-plugin=true
            nvidia.com/gpu.deploy.driver=false
```

`nvidia.com/gpu.present` and `nvidia.com/gpu.product` are set at pool creation
so NVCA can discover GPU capacity before GPU Feature Discovery runs. Once
GFD runs it overwrites `nvidia.com/gpu.product` with the hardware name, so the
value from the table is a bootstrap value only; nothing should select on it.
The
device-plugin label disables GKE's managed plugin so GPU Operator owns
`nvidia.com/gpu`. These labels and `gpu-driver-version` cannot be patched onto
an existing pool; recreate the pool if they are wrong.

GKE automatically taints GPU nodes with `nvidia.com/gpu=present:NoSchedule`,
and its admission controller adds the matching toleration to pods that request
`nvidia.com/gpu`. Do not add a second GPU taint. Pods that run on GPU nodes
without requesting a GPU (DaemonSets, `nodeSelector`-only pods) need an
explicit `nvidia.com/gpu` toleration.

## OVDC Compute Capacity Contract

OVDC capacity inputs:

| Input | Default | Notes |
|---|---|---|
| `OVDC_REPLICAS` | `0` | Number of OVDC replicas the compute pool must host. |
| `OVDC_MEMORY_REQUEST_GIB` | required when `OVDC_REPLICAS > 0` | Rendered pod request rounded up to GiB. |
| `OVDC_PLATFORM_RESERVE_GIB` | `8` | Allocatable-memory headroom per OVDC node. |

When `OVDC_REPLICAS > 0`:

1. Require `OVDC_MEMORY_REQUEST_GIB` to be a positive integer.
2. Set compute `initial_node_count` and `min_node_count` to at least
   `OVDC_REPLICAS`. OVDC uses hard pod anti-affinity, so each replica needs a
   separate eligible node.
3. Choose a CPU machine type whose memory is greater than
   `OVDC_MEMORY_REQUEST_GIB + OVDC_PLATFORM_RESERVE_GIB`. Nominal machine RAM
   is only a planning preflight; GKE reserves memory for the kubelet and system
   daemons, so the joined node's allocatable memory is authoritative.
4. Keep `node-type=compute` on the pool. Do not satisfy an undersized compute
   pool by allowing OVDC onto a GPU node.
5. Pass the same three inputs to `gke-validate`.

Planning examples with the default 8 GiB reserve:

| OVDC request | Minimum planning machine type |
|---|---|
| 16 GiB | `n4-standard-8` (32 GB), subject to the allocatable gate |
| 32 GiB | `n4-standard-16` (64 GB) |
| 56 GiB | `n4-highmem-16` (128 GB); 64 GB nominal is too close after reservations |

## Preflight

Run before `terraform plan`, and block on failure:

```bash
# 1. Accelerator offered in the zone.
gcloud compute accelerator-types list --project "$GCP_PROJECT_ID" \
  --filter="zone:${GPU_ZONE} AND name=${GPU_ACCELERATOR_TYPE}" --format='value(name)'

# 2. Machine types offered, each in its own pool's zone.
for mt_zone in "${GPU_MACHINE_TYPE}:${GPU_ZONE}" "${COMPUTE_MACHINE_TYPE}:${COMPUTE_ZONE}"; do
  gcloud compute machine-types describe "${mt_zone%%:*}" --zone "${mt_zone#*:}" \
    --project "$GCP_PROJECT_ID" --format='value(name,guestCpus,memoryMb)'
done

# 3. Project-wide GPU cap (visible through the legacy quota API).
gcloud compute project-info describe --project "$GCP_PROJECT_ID" --format=json \
  | jq -r '.quotas[] | select(.metric=="GPUS_ALL_REGIONS") | "\(.metric) usage=\(.usage) limit=\(.limit)"'
```

**Required capacity gate.** Quota and the accelerator/machine-type listings
only prove the project *may* use a shape, not that the zone has stock. Before
`terraform plan`, create one throwaway VM per GPU and CPU pool shape in its
zone, then delete it. Block the apply on `ZONE_RESOURCE_POOL_EXHAUSTED*` or a
quota error; do not report a zone as "available" from quota alone.

```bash
probe="kas-capacity-probe-$$"
# Network: the cluster subnet from gcp-iam-vpc; do not assume a default VPC exists.
NET_ARGS=(--subnet "${CLUSTER_NAME}-nodes")
# Probe the same capacity the pool will use: reservation affinity and local SSDs
# must match, or a reserved deployment fails this gate despite having capacity.
RES_ARGS=()
if [[ -n "${RESERVATION_NAME:-}" ]]; then
  RES_ARGS=(--reservation-affinity specific --reservation "$RESERVATION_NAME")
fi
SSD_ARGS=()
i=0  # counter loop: macOS `seq 1 0` counts down and would add two SSDs
while (( i < ${GPU_LOCAL_SSD_COUNT:-0} )); do SSD_ARGS+=(--local-ssd interface=NVME); i=$((i + 1)); done
gcloud compute instances create "$probe" --project "$GCP_PROJECT_ID" --zone "$GPU_ZONE" \
  --machine-type "$GPU_MACHINE_TYPE" --accelerator "type=${GPU_ACCELERATOR_TYPE},count=${GPU_ACCELERATOR_COUNT}" \
  --maintenance-policy TERMINATE --no-restart-on-failure --no-address \
  "${NET_ARGS[@]}" ${RES_ARGS[@]+"${RES_ARGS[@]}"} ${SSD_ARGS[@]+"${SSD_ARGS[@]}"} \
  --image-family cos-stable --image-project cos-cloud \
  --boot-disk-type "$GPU_DISK_TYPE" --quiet \
  && gcloud compute instances delete "$probe" --project "$GCP_PROJECT_ID" --zone "$GPU_ZONE" --quiet
```

The subnet must exist (run `gcp-iam-vpc` first). For a probe before any VPC
exists, use `--network default` only if the project still has a default VPC.
For a shared reservation owned by another project, pass the full
`projects/<owner>/reservations/<name>` path as `RESERVATION_NAME`.
`GPU_LOCAL_SSD_COUNT` must match the reservation (`g4-standard-48`: `0` or `4`)
and the pool's `local_ssd_count`. Repeat for `COMPUTE_MACHINE_TYPE` in
`COMPUTE_ZONE` (no accelerator, reservation or local SSD flags) and for each
`SYSTEM_ZONES` entry (N4/C4 can stock out per zone too). GKE reports a node pool `RUNNING` with `0` nodes after a
stockout and `terraform apply` still exits `0`, so this gate and
`gke-validate` are the only checks that catch it.

C4, N4, G2, and G4 use the "CPUs per VM family" quota, which
`gcloud compute regions describe` reports as `0` even when quota exists. Do not
fail on that output. Treat the real node-pool create (or a throwaway
`gcloud compute instances create` probe in `GPU_ZONE`, deleted immediately) as
the authoritative quota/capacity check, and on `QUOTA_EXCEEDED` tell the user
which "CPUs per VM family" or `NVIDIA_*_GPUS` metric to raise for the region.
On `GCE_STOCKOUT` / `ZONE_RESOURCE_POOL_EXHAUSTED`, offer another zone or a
reservation before asking for quota.

## Reservations

When `RESERVATION_NAME` is set, the GPU pool consumes it:

```hcl
dynamic "reservation_affinity" {
  for_each = var.reservation_name == "" ? [] : [1]
  content {
    consume_reservation_type = "SPECIFIC_RESERVATION"
    key                      = "compute.googleapis.com/reservation-name"
    values                   = [var.reservation_name]
  }
}
```

Shared reservations owned by another project do **not** appear in
`gcloud compute reservations list --project <consumer>`, and VMs/pools with
the default `ANY_RESERVATION` affinity consume a matching shared reservation
automatically. To match, every reservation property must match, including
local SSDs: `g4-standard-48` accepts only **0 or 4** local SSDs, so a
reservation that "requires a local SSD" means 4 (GKE:
`ephemeral_storage_local_ssd_config { local_ssd_count = 4 }` on the GPU pool).
Probe the exact shape (machine type, accelerator, local SSD count) before
planning around a reservation.

Accepted forms: `<name>` (same project) or
`projects/<host-project>/reservations/<name>` (shared from another project or
the org - required in that case). If apply fails with
`custom.GpuRequireReservation` or `constraints/compute.gpuRequireReservation`,
a reservation is mandatory. An empty
`gcloud compute reservations list --project <consumer>` does not prove none
exists; shared reservations are not listed there.

## Terraform Shape

```hcl
locals {
  metrics_label = { "cloud.google.com/gke-metrics-agent-scaling-level" = "100" }
}

resource "google_container_node_pool" "compute" {
  name           = "compute"
  cluster        = google_container_cluster.this.id
  location       = var.gcp_region
  node_locations = [var.compute_zone]

  initial_node_count = var.compute_initial_count
  autoscaling {
    min_node_count = var.compute_min_count
    max_node_count = var.compute_max_count
  }
  management {
    auto_repair  = true
    auto_upgrade = true
  }

  node_config {
    machine_type    = var.compute_machine_type
    image_type      = "COS_CONTAINERD"
    disk_type       = var.compute_disk_type # hyperdisk-balanced for n4/c4
    disk_size_gb    = 100
    service_account = var.node_service_account_email
    oauth_scopes    = ["https://www.googleapis.com/auth/cloud-platform"]
    labels          = merge(local.metrics_label, { "node-type" = "compute" })
    resource_labels = local.common_labels
    workload_metadata_config { mode = "GKE_METADATA" }
    shielded_instance_config { enable_secure_boot = true }

    dynamic "linux_node_config" {
      for_each = var.enable_socket_buffer_tuning ? [1] : []
      content { sysctls = local.socket_buffer_sysctls }
    }
  }

  lifecycle {
    ignore_changes = [initial_node_count]
  }
}

resource "google_container_node_pool" "gpu" {
  name           = "gpu"
  cluster        = google_container_cluster.this.id
  location       = var.gcp_region
  node_locations = [var.gpu_zone]

  initial_node_count = var.gpu_initial_count
  autoscaling {
    min_node_count = var.gpu_min_count
    max_node_count = var.gpu_max_count
  }
  management {
    auto_repair  = true
    auto_upgrade = true
  }

  node_config {
    machine_type    = var.gpu_machine_type
    image_type      = var.gpu_image_type
    disk_type       = var.gpu_disk_type
    disk_size_gb    = 200
    service_account = var.node_service_account_email
    oauth_scopes    = ["https://www.googleapis.com/auth/cloud-platform"]
    resource_labels = local.common_labels

    guest_accelerator {
      type  = var.gpu_accelerator_type
      count = var.gpu_accelerator_count
      gpu_driver_installation_config {
        gpu_driver_version = "INSTALLATION_DISABLED"
      }
    }

    labels = merge(local.metrics_label, {
      "node-type"                               = "gpu"
      "nvidia.com/gpu.present"                  = "true"
      "nvidia.com/gpu.product"                  = var.gpu_product_label
      "gke-no-default-nvidia-gpu-device-plugin" = "true"
      "nvidia.com/gpu.deploy.driver"            = "false"
    })

    gvnic { enabled = true }
    workload_metadata_config { mode = "GKE_METADATA" }
    shielded_instance_config { enable_secure_boot = true }

    dynamic "reservation_affinity" {
      for_each = var.reservation_name == "" ? [] : [1]
      content {
        consume_reservation_type = "SPECIFIC_RESERVATION"
        key                      = "compute.googleapis.com/reservation-name"
        values                   = [var.reservation_name]
      }
    }

    dynamic "linux_node_config" {
      for_each = var.enable_socket_buffer_tuning ? [1] : []
      content { sysctls = local.socket_buffer_sysctls }
    }
  }

  lifecycle {
    ignore_changes = [initial_node_count]
  }
}
```

Generate the GPU type table as a Terraform `locals` map keyed by `gpu_type`,
with a `validation` block on `var.gpu_type` that only allows the four table
keys. Derive `gpu_machine_type`, `gpu_accelerator_type`,
`gpu_accelerator_count`, `gpu_product_label`, and `gpu_disk_type` from it,
allowing explicit overrides.

## Socket Buffer Tuning

High-throughput streaming can need larger socket buffers. When
`ENABLE_SOCKET_BUFFER_TUNING=true`, set them through GKE node system config
(`linux_node_config.sysctls`), which applies inside pod network namespaces. A
DaemonSet running `sysctl -w` only changes the host namespace and does not
work.

```hcl
locals {
  socket_buffer_sysctls = {
    "net.core.rmem_max" = "5242880"
    "net.core.wmem_max" = "5242880"
    "net.ipv4.tcp_rmem" = "4096 87380 16777216"
    "net.ipv4.tcp_wmem" = "4096 65536 16777216"
  }
}
```

## Machine Series And Disks

G4, N4, and C4 support only Hyperdisk; using `pd-balanced` or `pd-ssd` on
them fails with HTTP 400. G2 and N1 use `pd-balanced`/`pd-ssd`. The default
StorageClass from `gke-storage` must work on the nodes where stateful pods
land; the CPU pools default to N4, so `gke-storage` defaults to
`hyperdisk-balanced`.

## Generation Rules

- Read `gcp-tf-conventions` before generating Terraform.
- Keep GPU Operator and the driver installer out of Terraform; this skill only
  creates nodes.
- GPU `initial_node_count` defaults to `1` so a freshly applied cluster has a
  GPU node and `gke-validate` `gpu-resource`/`cuda-smoke` checks pass. If the
  user sets the GPU pool to zero for cost, `gke-validate` FAILs those checks
  unless run with `ALLOW_GPU_ZERO=true`, which downgrades them to WARN.
- GPU stockouts (observed in a live test):
  - Creating a GPU pool with `initial_node_count > 0` during a stockout holds
    the cluster's operation lock for ~35 minutes, blocks every other node-pool
    change, then leaves the pool in `ERROR` (tainted in Terraform state).
  - A pool updated or created while stocked out ends with the managed
    instance group at target `0`; the autoscaler backs off and does not
    enforce `min_node_count`, so nothing keeps retrying.
  - When capacity is uncertain, create GPU pools with `initial_node_count = 0`
    and `min_node_count = 0` (the create returns in seconds), then drive
    scale-up with a pending GPU placeholder: a Deployment requesting
    `nvidia.com/gpu: 1` with `nodeSelector: node-type=gpu` and a negative,
    `preemptionPolicy: Never` PriorityClass. Cluster-autoscaler retries every
    matching GPU pool with backoff, and real GPU workloads preempt the
    placeholder. Several GPU pools (for example L4 and RTX PRO 6000 in the
    same zone) can share the placeholder; scale the unused pool to zero once
    one lands.
  - Observed with a 0-node GPU pool: right after cluster create, the
    autoscaler can scale the GPU pool up for kube-system pods that are pending
    while system nodes boot. Apply the placeholder as soon as the GPU Operator
    is installed, or that node is removed again once idle.
  - A GPU node whose GPU stack is not ready (no allocatable `nvidia.com/gpu`,
    for example GPU Operator pods in `ImagePullBackOff`) cannot run the
    placeholder, so the autoscaler treats it as unneeded, removes it after
    ~10 minutes and adds a new one. Fix the GPU stack; node churn is the symptom.
  - Delete the placeholder just before the first NVCF function deploy so the
    GPU is free for the KAI-scheduled worker; the idle-node timeout (~10
    minutes) leaves ample time for the worker pod to land.
  - Re-run `terraform apply` to replace an `ERROR` pool; do not delete it by
    hand outside Terraform.
- When OVDC capacity is requested, reject generation if the selected compute
  machine's memory cannot exceed request plus reserve. Still require the
  post-join allocatable-memory validation.

## Validation Checklist

- [ ] `GPU_TYPE` resolves through the table; unknown values are rejected.
- [ ] GPU pool is single-zone in a zone that offers the accelerator.
- [ ] GPU accelerator count matches the machine type.
- [ ] GPU pool uses `gpu_driver_version = "INSTALLATION_DISABLED"`.
- [ ] GPU nodes carry `node-type=gpu`, `nvidia.com/gpu.present=true`,
      `nvidia.com/gpu.product`, `gke-no-default-nvidia-gpu-device-plugin=true`,
      and `nvidia.com/gpu.deploy.driver=false`.
- [ ] Every pool carries `cloud.google.com/gke-metrics-agent-scaling-level=100`.
- [ ] Disk types match machine families (Hyperdisk for G4/N4/C4).
- [ ] `reservation_affinity` is emitted only when `RESERVATION_NAME` is set.
- [ ] Compute nodes are labeled `node-type=compute`; when `OVDC_REPLICAS > 0`,
      compute initial/min count is at least the replica count and the machine
      passes the request-plus-reserve check.
- [ ] OVDC capacity is never satisfied by GPU nodes.
- [ ] Autoscaling bounds are explicit.
- [ ] Every pool uses the dedicated node service account and `GKE_METADATA`.
- [ ] No Helm releases or Kubernetes objects are created here.
