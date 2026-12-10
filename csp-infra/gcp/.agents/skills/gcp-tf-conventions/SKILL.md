---
name: gcp-tf-conventions
description: Project-specific Terraform rules for the GCP KAS/NVCF GKE foundation. Use when writing or reviewing GCP Terraform for project APIs, VPC, Cloud NAT, GKE, node pools, service accounts, Artifact Registry, GCS, state, labels, provider configuration, or before terraform apply.
version: "1.0.0"
author: NVIDIA Omniverse Streaming
tags: ["gcp", "terraform", "gke", "conventions"]
tools: ["Shell", "Read", "Write"]
metadata:
  author: "NVIDIA Omniverse Streaming"
---

<!-- SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved. -->
<!-- SPDX-License-Identifier: CC-BY-4.0 AND Apache-2.0 -->

# GCP Terraform Conventions

## Purpose

Apply these rules to all GCP foundation Terraform generated for KAS/NVCF on
GKE. This skill owns conventions only; use the component skills for
resource-specific content.

## Terraform Ownership

Terraform owns these resources:

- Required project service (API) enablement
- VPC network, node subnet, and the pod/service secondary ranges
- Cloud Router and Cloud NAT
- The GKE node service account and its project-level IAM bindings
- GKE Standard cluster (regional control plane)
- GKE node pools: `system`, `compute`, and `gpu`
- Artifact Registry Docker repository and its reader binding for the node
  service account
- Optional GCS bucket and its Workload Identity IAM binding
- Optional container-cache resources (`gke-container-cache`): internal IP, private
  Cloud DNS zone/record, CA secret and its node service account IAM. Node pool
  `registryHosts` is applied with `gcloud`, so routed pools must list
  `node_config[0].containerd_config` in `ignore_changes`
- Terraform outputs needed by later skills

Terraform must not own:

- Kubernetes in-cluster objects such as namespaces, services, service accounts,
  RBAC, ConfigMaps, ResourceQuotas, or StorageClasses
- Helm releases or Helmfile environments
- The GKE COS NVIDIA driver-installer DaemonSet
- NVCF control plane, NVCA, LLS, caches, UCC, OVDC, storage APIs, functions, or
  stream validation
- NGC to Artifact Registry image copy jobs
- Secret values, service account keys, or registry auth artifacts
- GPU Operator Helm release state
- Firewall rules, forwarding rules, health checks, or persistent disks that
  GKE controllers create at runtime for Services, Ingress, Gateway, or PVCs

## Project Rules

1. Keep image mirroring separate from infra. Infra may create the Artifact
   Registry repository, but it must not copy NGC images during
   `terraform apply`.
2. Do not hardcode image versions in Terraform.
3. Do not create service account keys (`google_service_account_key`) or any
   other login material with Terraform. Use Workload Identity Federation for
   GKE and the node service account for image pulls.
4. Do not use `null_resource` or `local-exec` for mirror jobs, waiters, or
   imperative Kubernetes work.
5. Use GKE-managed behavior where possible (Dataplane V2, PD CSI addon,
   GKE-managed firewall rules). App ingress belongs to Kubernetes controllers
   after infra.
6. Use explicit per-environment CIDRs for the node subnet and the pod and
   service secondary ranges. Do not auto-select ranges.
7. Keep state safe. Prefer a GCS remote backend for shared work; if local state
   is used, never run concurrent applies against the same env.
8. Add consistent labels to every labelable resource: `cluster`, `owner`,
   `environment`, `managed-by=terraform`, and `workload=kas`. GCP label keys
   and values must be lowercase and may contain only letters, digits, `_`, and
   `-` (max 63 chars). Sanitize `OWNER` (for example `jane.doe@corp` becomes
   `jane_doe_corp`) instead of failing the apply.
9. Use a dedicated, least-privilege node service account with
   `roles/container.defaultNodeServiceAccount`. Never run node pools as the
   Compute Engine default service account.
10. Enable Workload Identity Federation for GKE on the cluster
    (`<project>.svc.id.goog`) and `GKE_METADATA` mode on every node pool.
11. Use private nodes. Nodes reach the internet (for example `nvcr.io`) only
    through Cloud NAT, and Google APIs through Private Google Access.
12. GPU node pools use `gpu_driver_version = "INSTALLATION_DISABLED"` and the
    label `gke-no-default-nvidia-gpu-device-plugin=true`; the NVIDIA GPU
    Operator owns the GPU stack. These cannot be patched onto an existing
    pool - a wrong pool must be recreated.
13. Every node pool carries `cloud.google.com/gke-metrics-agent-scaling-level=100`
    so `gke-metrics-agent` does not OOM on large nodes. Merge it with the
    pool's other labels; never replace them.
14. Match disk types to machine families. G4, N4, and C4 support only
    Hyperdisk (`hyperdisk-balanced`); `pd-*` disk types fail with HTTP 400.
15. Keep Helm releases outside Terraform state.
16. Keep `deletion_protection = true` on the GKE cluster by default. Destroy
    must flip it to `false` with an explicit apply first.
17. Do not use `local-exec` quota probes. Quota and capacity checks are
    preflight shell steps run before `terraform plan`.
18. Do not store secrets in `*.tf`, `*.tfvars`, generated scripts, or Terraform
    state when avoidable.

## Expected Layout

Use a root stack per environment:

```text
terraform/gcp/envs/<cluster>/
├── main.tf
├── providers.tf
├── variables.tf
├── outputs.tf
└── terraform.tfvars
```

When generating review artifacts, prefix the same layout with `generated/`:

```text
generated/terraform/gcp/envs/<cluster>/
```

For promoted code, split into modules only when it removes real complexity:

```text
terraform/gcp/modules/network
terraform/gcp/modules/gke
terraform/gcp/modules/artifact-registry
```

Do not add the community `terraform-google-modules/kubernetes-engine` module
unless a reviewer asks for it; plain provider resources keep the generated
plan readable.

## Provider And Backend

Pin Terraform and the provider, and require explicit project and region input:

```hcl
terraform {
  required_version = ">= 1.5.0"
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = ">= 6.0, < 7.0"
    }
  }
}

variable "gcp_project_id" {
  type = string
}

variable "gcp_region" {
  type = string
}

provider "google" {
  project = var.gcp_project_id
  region  = var.gcp_region
}
```

Terraform authenticates with Application Default Credentials
(`gcloud auth application-default login`), not the `gcloud` CLI session.

Prefer a GCS backend for shared environments:

```hcl
terraform {
  backend "gcs" {
    bucket = "<state-bucket>"
    prefix = "kas/<cluster>"
  }
}
```

If using local state for a single-user validation environment, call that out
in the run instructions and do not run concurrent applies.

## Pre-Apply Checklist

- [ ] `terraform fmt -recursive` has run.
- [ ] `terraform validate` passes.
- [ ] `terraform plan` contains only expected GCP foundation resources.
- [ ] No plan action destroys or replaces a resource without explicit review.
- [ ] Labels are present on all labelable resources and are valid GCP labels.
- [ ] Node pools use the dedicated node service account, not the default one.
- [ ] No service account keys, secrets, or kubeconfig contents appear in
      Terraform files or outputs.
- [ ] GPU Operator, the COS driver installer, NVCF, and image mirroring are
      outside Terraform.
