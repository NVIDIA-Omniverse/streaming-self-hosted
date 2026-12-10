---
name: gar
description: Generate Terraform for the Google Artifact Registry Docker repository that holds KAS/NVCF images and OCI Helm charts, plus GKE node pull access. Use after gke-nodes and before gar-mirror; this skill creates the repository only and does not mirror images.
version: "1.0.0"
author: NVIDIA Omniverse Streaming
tags: ["gcp", "artifact-registry", "terraform", "registry"]
tools: ["Shell", "Read", "Write"]
metadata:
  author: "NVIDIA Omniverse Streaming"
---

<!-- SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved. -->
<!-- SPDX-License-Identifier: CC-BY-4.0 AND Apache-2.0 -->

# Artifact Registry Repository

## What This Skill Produces

Generate Terraform for one regional Artifact Registry repository in `DOCKER`
format, and grant the GKE node service account `roles/artifactregistry.reader`
on that repository. Docker-format repositories store both container images and
OCI Helm charts.

This skill does not copy images or charts. Use `gar-mirror` for NGC to
Artifact Registry mirroring after the repository exists.

## Inputs

Required:

| Input | Notes |
|---|---|
| `GCP_PROJECT_ID` | Project that owns the registry. |
| `GCP_REGION` | Repository location; same region as the cluster. |
| `CLUSTER_NAME` | Default repository ID. |
| `node_service_account_email` | From `gcp-iam-vpc`. |

Optional:

| Input | Default |
|---|---|
| `TARGET_REPOSITORY` | `${CLUSTER_NAME}`, with trailing slashes removed |
| `GAR_REPOSITORY` | first path segment of `TARGET_REPOSITORY` |
| `TARGET_IMAGE_REPOSITORY` | normalized `${TARGET_REPOSITORY}` |
| `TARGET_CHART_REPOSITORY` | normalized `${TARGET_REPOSITORY}/charts` |
| immutable tags | `false` |
| vulnerability scanning | off (enable `containerscanning.googleapis.com` only if requested; it is billed per image) |

## Repository Contract

Artifact Registry has one repository level; everything below it is an image
path that is created on push. Paths follow:

```text
<GCP_REGION>-docker.pkg.dev/<GCP_PROJECT_ID>/<TARGET_IMAGE_REPOSITORY>/<image>:<tag>
<GCP_REGION>-docker.pkg.dev/<GCP_PROJECT_ID>/<TARGET_CHART_REPOSITORY>/<chart>:<tag>
```

Rules:

- `GAR_REPOSITORY` must be 1-63 chars of lowercase letters, digits, and
  hyphens, starting with a letter.
- The first path segment of both `TARGET_IMAGE_REPOSITORY` and
  `TARGET_CHART_REPOSITORY` must equal `GAR_REPOSITORY`.
- Remove all trailing `/` from the base, image, and chart prefixes. Stop if any
  normalized prefix is empty.
- Keep the image and chart prefixes distinct so equal image/chart names and
  tags cannot overwrite one another.

## Terraform Shape

```hcl
resource "google_artifact_registry_repository" "kas" {
  location      = var.gcp_region
  repository_id = var.gar_repository
  format        = "DOCKER"
  description   = "KAS/NVCF images and OCI Helm charts for ${var.cluster_name}"
  labels        = local.common_labels

  docker_config {
    immutable_tags = false
  }

  depends_on = [google_project_service.this]
}

resource "google_artifact_registry_repository_iam_member" "gke_nodes_reader" {
  location   = google_artifact_registry_repository.kas.location
  repository = google_artifact_registry_repository.kas.name
  role       = "roles/artifactregistry.reader"
  member     = "serviceAccount:${google_service_account.gke_nodes.email}"
}
```

## Pull Permissions

GKE nodes pull from `*-docker.pkg.dev` with the node service account
automatically; no `imagePullSecrets` are needed. The node pools must keep the
`cloud-platform` OAuth scope set by `gke-cluster` and `gke-nodes`.

## Preflight

Check for a collision before creating the repository:

```bash
gcloud artifacts repositories describe "$GAR_REPOSITORY" \
  --location "$GCP_REGION" --project "$GCP_PROJECT_ID" --format='value(name)'
```

If it exists, stop and ask whether to adopt it (`terraform import`), clean it
up, or choose a new repository ID.

## Outputs

```hcl
output "gar_registry" {
  value = "${var.gcp_region}-docker.pkg.dev"
}

output "gar_repository" {
  value = google_artifact_registry_repository.kas.repository_id
}

output "gar_image_repository_prefix" {
  value = "${var.gcp_project_id}/${var.target_image_repository}"
}

output "gar_chart_repository_prefix" {
  value = "${var.gcp_project_id}/${var.target_chart_repository}"
}
```

## Validation Checklist

- [ ] Repository is `DOCKER` format in `GCP_REGION`.
- [ ] Base, image, and chart prefixes are non-empty, have no trailing slash,
      start with `GAR_REPOSITORY`, and differ from each other.
- [ ] The node service account has `roles/artifactregistry.reader` on the
      repository.
- [ ] No NGC credentials, access tokens, or mirror jobs are in Terraform.
- [ ] `gar-mirror` remains the only skill that copies images/charts.
