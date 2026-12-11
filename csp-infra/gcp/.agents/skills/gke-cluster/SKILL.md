---
name: gke-cluster
description: Generate Terraform for a GKE Standard regional cluster with private nodes, Workload Identity Federation, Dataplane V2, the PD CSI addon, a system node pool, and the kubeconfig handoff. Use after gcp-iam-vpc and before gke-nodes in the gcp-infra workflow.
version: "1.0.0"
author: NVIDIA Omniverse Streaming
tags: ["gcp", "gke", "terraform", "kubernetes"]
tools: ["Shell", "Read", "Write"]
metadata:
  author: "NVIDIA Omniverse Streaming"
---

<!-- SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved. -->
<!-- SPDX-License-Identifier: CC-BY-4.0 AND Apache-2.0 -->

# GKE Cluster

## What This Skill Produces

Generate Terraform for:

- GKE **Standard** regional cluster (Autopilot is not supported by the NVIDIA
  GPU Operator)
- VPC-native networking on the `gcp-iam-vpc` subnet and secondary ranges
- private nodes with a public, optionally allowlisted control-plane endpoint
- Workload Identity Federation for GKE (`<project>.svc.id.goog`)
- Dataplane V2 (`ADVANCED_DATAPATH`)
- Compute Engine Persistent Disk CSI driver addon
- `system` node pool spread across three zones
- outputs needed by downstream node, storage, registry, GPU Operator, and
  validation skills

Do not create compute or GPU workload node pools here; use `gke-nodes`.
Do not install Kubernetes add-ons with Helm here; use later skills.

## Inputs

Required:

| Input | Notes |
|---|---|
| `GCP_PROJECT_ID` | Target project. |
| `GCP_REGION` | Regional cluster location. |
| `CLUSTER_NAME` | GKE cluster name: 1–40 chars, starts with a lowercase letter, lowercase letters/digits/hyphens only. Add a Terraform `validation` block. Keep under 20 chars for downstream naming. |
| `network_id`, `subnetwork_id`, range names | From `gcp-iam-vpc`. |
| `node_service_account_email` | From `gcp-iam-vpc`. |
| `OWNER` | Owner label. |

Optional:

| Input | Default |
|---|---|
| `RELEASE_CHANNEL` | `REGULAR` |
| `KUBERNETES_VERSION` | unset (channel default); set only to pin `min_master_version` |
| `SYSTEM_ZONES` | first three `UP` zones in `GCP_REGION` |
| system machine type | `n4-standard-8` (Hyperdisk-only family; boot disk `hyperdisk-balanced`) |
| system nodes per zone (initial / min / max) | `1` / `1` / `2` (3–6 total); Terraform variables `system_initial_node_count` / `system_min_node_count` / `system_max_node_count` |
| `MASTER_AUTHORIZED_CIDRS` | empty (endpoint reachable from any IP; still requires IAM auth) |
| `DELETION_PROTECTION` | `true` |
| `ENABLE_GCS_FUSE_CSI` | `false` |

## Regional Node Counts

In a regional cluster, node pool `initial_node_count` and `autoscaling`
`min_node_count`/`max_node_count` are **per zone**. A system pool of `1` per
zone across three zones yields three nodes, which matches the 3-replica HA
layout NVCF expects for its control plane. Use
`total_min_node_count`/`total_max_node_count` only when a whole-pool bound is
intended.

## Generation Rules

- Read `gcp-tf-conventions` before generating Terraform.
- `remove_default_node_pool = true`, `initial_node_count = 1`. Set
  `node_config.service_account` on the cluster so the temporary default pool
  never uses the Compute Engine default service account, and ignore
  `node_config` / `initial_node_count` drift on the cluster resource.
- `private_cluster_config.enable_private_nodes = true`,
  `enable_private_endpoint = false`. If `MASTER_AUTHORIZED_CIDRS` is empty,
  print a warning in the run instructions: the endpoint is public but still
  requires Google IAM authentication. Use a corp-egress allowlist when
  network-layer hardening is required, not a laptop `/32`.
- Every node pool uses `workload_metadata_config.mode = "GKE_METADATA"`,
  `oauth_scopes = ["https://www.googleapis.com/auth/cloud-platform"]`, the
  dedicated node service account, Shielded VM secure boot, and
  `auto_repair = true` / `auto_upgrade = true`.
- Keep node pool labels stable:

```text
system: node-type=system
```

```hcl
resource "google_container_cluster" "this" {
  name     = var.cluster_name
  location = var.gcp_region

  network    = var.network_id
  subnetwork = var.subnetwork_id

  remove_default_node_pool = true
  initial_node_count       = 1
  deletion_protection      = var.deletion_protection

  release_channel {
    channel = var.release_channel
  }
  min_master_version = var.kubernetes_version # null = channel default

  networking_mode   = "VPC_NATIVE"
  datapath_provider = "ADVANCED_DATAPATH"
  ip_allocation_policy {
    cluster_secondary_range_name  = var.pods_range_name
    services_secondary_range_name = var.services_range_name
  }

  private_cluster_config {
    enable_private_nodes    = true
    enable_private_endpoint = false
  }

  dynamic "master_authorized_networks_config" {
    for_each = length(var.master_authorized_cidrs) > 0 ? [1] : []
    content {
      dynamic "cidr_blocks" {
        for_each = var.master_authorized_cidrs
        content {
          cidr_block   = cidr_blocks.value
          display_name = "allow-${replace(cidr_blocks.value, "/[./]/", "-")}"
        }
      }
    }
  }

  workload_identity_config {
    workload_pool = "${var.gcp_project_id}.svc.id.goog"
  }

  addons_config {
    gce_persistent_disk_csi_driver_config {
      enabled = true
    }
    gcs_fuse_csi_driver_config {
      enabled = var.enable_gcs_fuse_csi
    }
  }

  node_config {
    service_account = var.node_service_account_email
    oauth_scopes    = ["https://www.googleapis.com/auth/cloud-platform"]
  }

  resource_labels = local.common_labels

  lifecycle {
    ignore_changes = [node_config, initial_node_count]
  }
}

resource "google_container_node_pool" "system" {
  name           = "system"
  cluster        = google_container_cluster.this.id
  location       = var.gcp_region
  node_locations = var.system_zones

  # Per zone (see the regional-cluster note above). Defaults 1 / 1 / 2.
  initial_node_count = var.system_initial_node_count
  autoscaling {
    min_node_count = var.system_min_node_count
    max_node_count = var.system_max_node_count
  }
  management {
    auto_repair  = true
    auto_upgrade = true
  }

  node_config {
    machine_type    = var.system_machine_type
    image_type      = "COS_CONTAINERD"
    disk_type       = var.system_disk_type # hyperdisk-balanced for n4/c4; pd-balanced for n2/e2
    disk_size_gb    = 100
    service_account = var.node_service_account_email
    oauth_scopes    = ["https://www.googleapis.com/auth/cloud-platform"]
    labels = {
      "node-type"                                       = "system"
      "cloud.google.com/gke-metrics-agent-scaling-level" = "100"
    }
    resource_labels = local.common_labels

    workload_metadata_config {
      mode = "GKE_METADATA"
    }
    shielded_instance_config {
      enable_secure_boot          = true
      enable_integrity_monitoring = true
    }
  }

  lifecycle {
    ignore_changes = [initial_node_count]
  }
}
```

Expose cluster outputs for later scripts:

```hcl
output "cluster_name" {
  value = google_container_cluster.this.name
}

output "cluster_location" {
  value = google_container_cluster.this.location
}

output "cluster_endpoint" {
  value     = google_container_cluster.this.endpoint
  sensitive = true
}

output "workload_identity_pool" {
  value = "${var.gcp_project_id}.svc.id.goog"
}
```

## Apply Handoff

After Terraform apply succeeds, fetch credentials and give the context the same
short alias the EKS and AKS skills use. `kubectl` needs the
`gke-gcloud-auth-plugin` (`gcloud components install gke-gcloud-auth-plugin`):

```bash
gcloud container clusters get-credentials "$CLUSTER_NAME" \
  --region "$GCP_REGION" --project "$GCP_PROJECT_ID"
kubectl config delete-context "$CLUSTER_NAME" >/dev/null 2>&1 || true
kubectl config rename-context \
  "gke_${GCP_PROJECT_ID}_${GCP_REGION}_${CLUSTER_NAME}" "$CLUSTER_NAME"
kubectl --context "$CLUSTER_NAME" get nodes -L node-type
```

## Name Collision Check

Before creating a fresh cluster, check for an existing one:

```bash
gcloud container clusters describe "$CLUSTER_NAME" \
  --region "$GCP_REGION" --project "$GCP_PROJECT_ID" --format='value(status)'
```

If the cluster exists, stop and ask whether to adopt, clean up, or choose a new
cluster name.

## Validation Checklist

- [ ] Cluster is GKE Standard, regional, and VPC-native on the
      `gcp-iam-vpc` subnet and secondary ranges.
- [ ] Private nodes are enabled; authorized networks are set or the open
      endpoint is called out.
- [ ] Workload Identity pool is `<project>.svc.id.goog` and node pools use
      `GKE_METADATA`.
- [ ] Dataplane V2 and the PD CSI addon are enabled.
- [ ] Neither the bootstrap pool nor the system pool uses the default compute
      service account.
- [ ] System pool uses the stable `node-type=system` label across three zones,
      plus `cloud.google.com/gke-metrics-agent-scaling-level=100`.
- [ ] System pool disk type matches its machine family (Hyperdisk for N4/C4).
- [ ] `deletion_protection` defaults to `true`.
- [ ] Kubeconfig handoff renames the context to `$CLUSTER_NAME`.
- [ ] No compute/GPU node pools, Helm releases, image mirrors, or runtime
      components are created here.
