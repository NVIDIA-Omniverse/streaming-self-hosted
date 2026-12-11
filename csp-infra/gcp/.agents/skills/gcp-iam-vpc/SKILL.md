---
name: gcp-iam-vpc
description: >-
  Generate the GCP network and IAM foundation for a KAS/NVCF GKE deployment: required project APIs, custom-mode VPC, node subnet with pod/service secondary ranges, Cloud Router + Cloud NAT, and the least-privilege GKE node service account. Use as Stage 01 of gcp-infra before gke-cluster.
version: "1.0.0"
author: NVIDIA Omniverse Streaming
tags: ["gcp", "vpc", "iam", "terraform"]
tools: ["Shell", "Read", "Write"]
metadata:
  author: "NVIDIA Omniverse Streaming"
---

<!-- SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved. -->
<!-- SPDX-License-Identifier: CC-BY-4.0 AND Apache-2.0 -->

# GCP IAM + VPC Foundation

## What This Skill Produces

Generate Terraform for the GCP network foundation used by GKE:

- required project APIs
- custom-mode VPC network (no auto subnets)
- one regional node subnet with named secondary ranges for pods and services,
  and Private Google Access enabled
- Cloud Router and Cloud NAT so private nodes can pull from `nvcr.io` and other
  public registries
- dedicated GKE node service account with
  `roles/container.defaultNodeServiceAccount`
- common labels and naming locals

Do not create the GKE cluster, node pools, Artifact Registry, Kubernetes
objects, Helm releases, or mirror jobs here. Do not create project-managed
firewall rules; GKE creates and owns the rules it needs.

## Inputs

Required:

| Input | Notes |
|---|---|
| `GCP_PROJECT_ID` | Must exist and be `ACTIVE`; domain-scoped IDs (`example.com:proj`) are not supported. |
| `GCP_REGION` | Target region. |
| `CLUSTER_NAME` | Stable prefix for network and service account names. Lowercase, starts with a letter, under 20 chars. |
| `OWNER` | Owner/team label (sanitized to a valid GCP label value). |

Defaults when the user does not provide values:

| Input | Default |
|---|---|
| network name | `${CLUSTER_NAME}-vpc` |
| node subnet name / CIDR | `${CLUSTER_NAME}-nodes` / `10.10.0.0/20` |
| pod secondary range | `pods` / `10.20.0.0/16` |
| service secondary range | `services` / `10.30.0.0/20` |
| Cloud Router / NAT names | `${CLUSTER_NAME}-router` / `${CLUSTER_NAME}-nat` |
| node service account ID | `${CLUSTER_NAME}-nodes` (6–30 chars) |
| environment label | `dev` |

The pod range must hold one `/24` per node at the GKE default of 110 pods per
node; a `/16` supports 256 nodes. None of the three ranges may overlap each
other, a peered network, or the corporate ranges that reach the cluster.

## Required Project APIs

Enable with `google_project_service` and `disable_on_destroy = false` so a
destroy never disables APIs that other workloads in the project use:

```text
compute.googleapis.com
container.googleapis.com
artifactregistry.googleapis.com
iam.googleapis.com
iamcredentials.googleapis.com
storage.googleapis.com
cloudresourcemanager.googleapis.com
```

`serviceusage.googleapis.com` must already be enabled to enable the others.
Make every downstream resource depend on the API resources.

## Generation Rules

- Read `gcp-tf-conventions` before generating Terraform.
- Use explicit CIDRs in `terraform.tfvars`; do not pick hidden defaults inside
  modules.
- `auto_create_subnetworks = false`; `routing_mode = "REGIONAL"`.
- Set `private_ip_google_access = true` on the node subnet.
- Cloud NAT: `nat_ip_allocate_option = "AUTO_ONLY"` and
  `source_subnetwork_ip_ranges_to_nat = "ALL_SUBNETWORKS_ALL_IP_RANGES"`.
  Use static NAT IPs only when an upstream allowlist requires them.
  `AUTO_ONLY` addresses (`nat-auto-ip-…`) can change when the router or NAT is
  re-created, which silently breaks an allowlist entry. Before asking any
  external service to allowlist the cluster's egress (for example RC Storage
  for Kit containers), switch to `MANUAL_ONLY` with a reserved
  `google_compute_address` and allowlist that address. The switch briefly drops
  existing outbound connections.
- Bind only `roles/container.defaultNodeServiceAccount` to the node service
  account at project level. Artifact Registry read access is granted on the
  repository by `gar`; GCS access is granted on the bucket by `gke-storage`.
- Keep app ingress outside this skill.

## Preflight

Include these checks before apply instructions:

```bash
gcloud config get-value account
gcloud projects describe "$GCP_PROJECT_ID" --format='value(lifecycleState)'   # must be ACTIVE
gcloud auth application-default print-access-token >/dev/null                 # Terraform uses ADC
gcloud services list --enabled --project "$GCP_PROJECT_ID" \
  --filter='config.name=serviceusage.googleapis.com' --format='value(config.name)'
gcloud compute zones list --project "$GCP_PROJECT_ID" \
  --filter="region:$GCP_REGION AND status:UP" --format='value(name)'
gcloud compute networks describe "${CLUSTER_NAME}-vpc" --project "$GCP_PROJECT_ID" 2>/dev/null \
  && echo "network already exists: adopt, clean up, or rename"
```

Block if the project is not `ACTIVE`, ADC is missing, or the region has fewer
than three `UP` zones.

## Terraform Shape

```hcl
locals {
  common_labels = {
    cluster     = var.cluster_name
    owner       = var.owner
    environment = var.environment
    managed-by  = "terraform"
    workload    = "kas"
  }
  required_apis = toset([
    "compute.googleapis.com",
    "container.googleapis.com",
    "artifactregistry.googleapis.com",
    "iam.googleapis.com",
    "iamcredentials.googleapis.com",
    "storage.googleapis.com",
    "cloudresourcemanager.googleapis.com",
  ])
}

resource "google_project_service" "this" {
  for_each           = local.required_apis
  service            = each.value
  disable_on_destroy = false
}

resource "google_compute_network" "this" {
  name                    = "${var.cluster_name}-vpc"
  auto_create_subnetworks = false
  routing_mode            = "REGIONAL"
  depends_on              = [google_project_service.this]
}

resource "google_compute_subnetwork" "nodes" {
  name                     = "${var.cluster_name}-nodes"
  region                   = var.gcp_region
  network                  = google_compute_network.this.id
  ip_cidr_range            = var.node_subnet_cidr
  private_ip_google_access = true

  secondary_ip_range {
    range_name    = "pods"
    ip_cidr_range = var.pod_cidr
  }
  secondary_ip_range {
    range_name    = "services"
    ip_cidr_range = var.service_cidr
  }
}

resource "google_compute_router" "this" {
  name    = "${var.cluster_name}-router"
  region  = var.gcp_region
  network = google_compute_network.this.id
}

resource "google_compute_router_nat" "this" {
  name                               = "${var.cluster_name}-nat"
  router                             = google_compute_router.this.name
  region                             = var.gcp_region
  nat_ip_allocate_option             = "AUTO_ONLY"
  source_subnetwork_ip_ranges_to_nat = "ALL_SUBNETWORKS_ALL_IP_RANGES"

  log_config {
    enable = true
    filter = "ERRORS_ONLY"
  }
}

resource "google_service_account" "gke_nodes" {
  account_id   = "${var.cluster_name}-nodes"
  display_name = "GKE nodes for ${var.cluster_name}"
  depends_on   = [google_project_service.this]
}

resource "google_project_iam_member" "gke_nodes_default" {
  project = var.gcp_project_id
  role    = "roles/container.defaultNodeServiceAccount"
  member  = "serviceAccount:${google_service_account.gke_nodes.email}"
}
```

Outputs for later skills:

```hcl
output "network_id"                 { value = google_compute_network.this.id }
output "network_name"               { value = google_compute_network.this.name }
output "subnetwork_id"              { value = google_compute_subnetwork.nodes.id }
output "pods_range_name"            { value = "pods" }
output "services_range_name"        { value = "services" }
output "node_service_account_email" { value = google_service_account.gke_nodes.email }
```

## Validation Checklist

- [ ] Required APIs are enabled with `disable_on_destroy = false`.
- [ ] Node, pod, and service CIDRs are explicit inputs and do not overlap.
- [ ] Network is custom-mode; the node subnet has Private Google Access.
- [ ] Cloud NAT covers all subnet ranges so private nodes have egress.
- [ ] Node service account is dedicated and holds only
      `roles/container.defaultNodeServiceAccount` at project level.
- [ ] No project-managed firewall rules are created.
- [ ] Network and identity outputs are available for `gke-cluster` and
      `gke-nodes`.
- [ ] No GKE, Artifact Registry, Helm, or Kubernetes objects are created here.
