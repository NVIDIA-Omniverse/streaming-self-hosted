---
name: gke-gpu-operator
description: Generate a script that installs the NVIDIA GPU Operator on GKE Standard - Google COS driver-installer DaemonSet, a GPU-node-sized PriorityClass ResourceQuota, and the Helm release with GKE host paths and CDI. Use after gke-nodes and gke-storage, and before gke-validate.
version: "1.0.0"
author: NVIDIA Omniverse Streaming
tags: ["gcp", "gke", "gpu-operator", "helm"]
tools: ["Shell", "Read", "Write"]
metadata:
  author: "NVIDIA Omniverse Streaming"
---

<!-- SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved. -->
<!-- SPDX-License-Identifier: CC-BY-4.0 AND Apache-2.0 -->

# NVIDIA GPU Operator On GKE

## What This Skill Produces

Generate `generated/<cluster-name>-gpu-operator.sh`, a bash script that
installs or upgrades the NVIDIA GPU Operator on an existing GKE Standard
cluster whose GPU pool was created by `gke-nodes`.

Terraform must not install GPU Operator or the driver DaemonSet. Keep both
outside Terraform state.

This skill follows the GKE guide "Manage the GPU stack with the NVIDIA GPU
Operator on GKE".

## Prerequisites

- kubeconfig context works for `CLUSTER_NAME`.
- The GPU pool uses `gpu_driver_version = "INSTALLATION_DISABLED"` and the
  node label `gke-no-default-nvidia-gpu-device-plugin=true`. These cannot be
  patched onto an existing pool; recreate the pool via `gke-nodes`.
- GPU nodes use `COS_CONTAINERD` (default). For `UBUNTU_CONTAINERD`, apply the
  Ubuntu driver-installer DaemonSet that matches the GPU type and GKE node
  version from the GKE GPU docs instead of the COS manifest.
- GKE Standard (Autopilot is not supported). Chart `v26.x` needs
  Kubernetes `>= 1.29`.

## Inputs

| Input | Default | Notes |
|---|---|---|
| `CLUSTER_NAME` | required | Cluster name and kube-context. |
| `GPU_OPERATOR_VERSION` | `v26.3.1` | Minimum on GKE is `v24.6.0`. |
| `GPU_NODE_IMAGE_TYPE` | `COS_CONTAINERD` | |
| `GKE_DRIVER_INSTALLER_REF` | `master` | Git ref of `GoogleCloudPlatform/container-engine-accelerators`. Pin a commit SHA for reproducible installs. |

## GKE Rules

1. Driver: GKE installs nothing. On COS, apply Google's preloaded
   driver-installer DaemonSet; it installs the driver into
   `/home/kubernetes/bin/nvidia`. Wait for its rollout before the Helm install.
2. Device plugin: the node label disables GKE's managed plugin, so GPU
   Operator's plugin owns `nvidia.com/gpu`.
3. GKE admits `system-node-critical` / `system-cluster-critical` pods outside
   `kube-system` only with a matching ResourceQuota. GPU Operator runs about
   10 such pods per GPU node, so size `pods` as
   `max(200, gpu_nodes * 10 + 50)`; a fixed `100` breaks past ~10 GPU nodes.
4. Helm values:

| Value | Setting | Why |
|---|---|---|
| `driver.enabled` | `false` | Google's DaemonSet installs the driver. |
| `hostPaths.driverInstallDir` | `/home/kubernetes/bin/nvidia` | GKE's driver path. |
| `toolkit.installDir` | `/home/kubernetes/bin/nvidia` | Same stateful path for the toolkit. |
| `cdi.enabled`, `cdi.default` | `true` | CDI device injection on GKE. |
| `gfd.env[0]` `RUNTIME_CONFIG_SOURCE=file` | GKE `>= 1.33` only | Stops GPU Feature Discovery from misreading containerd config on newer GKE. |
| `operator.runtimeClass=containerd` and `toolkit.env` `CONTAINERD_CONFIG`, `CONTAINERD_SOCKET`, `RUNTIME_CONFIG_SOURCE` | chart `<= v25.3.x` only | Required by older charts on GKE. |

GPU Operator still installs device plugin, container toolkit, DCGM, GPU
Feature Discovery, NFD, and validators. GKE may place the operator and NFD
master pods on non-GPU nodes; that is expected.

5. OptiX: Google's preloaded driver omits `nvoptix.bin` (the OptiX denoiser
   weights), although its own `NVIDIA-Linux-x86_64-<version>.run` in
   `/home/kubernetes/bin/nvidia` contains it. Without it, CDI mounts
   `libnvoptix.so` but not `/usr/share/nvidia/nvoptix.bin`, and Kit/RTX logs
   `OPTIX_ERROR_INTERNAL_ERROR` on every frame. The `nvidia-optix-bin`
   DaemonSet extracts the file from that `.run` into
   `/home/kubernetes/bin/nvidia/usr/share/nvidia/` (where `nvidia-ctk`
   searches), then restarts the node's device-plugin container so its CDI
   spec includes the file. It re-runs on every new or recreated GPU node.

## Bash Script

```bash
#!/bin/bash
set -euo pipefail

: "${CLUSTER_NAME:?Set CLUSTER_NAME before running}"
GPU_OPERATOR_VERSION="${GPU_OPERATOR_VERSION:-v26.3.1}"
GPU_NODE_IMAGE_TYPE="${GPU_NODE_IMAGE_TYPE:-COS_CONTAINERD}"
GKE_DRIVER_INSTALLER_REF="${GKE_DRIVER_INSTALLER_REF:-master}"
NS=gpu-operator
KCTX=(--context "$CLUSTER_NAME")

for tool in kubectl helm jq; do
  command -v "$tool" >/dev/null 2>&1 || { echo "ERROR: $tool not installed" >&2; exit 1; }
done
kubectl "${KCTX[@]}" get nodes >/dev/null

version_ge() { [[ "$(printf '%s\n%s\n' "$1" "$2" | sort -V | head -1)" == "$2" ]]; }

# Refuse to install on GPU nodes still on GKE's managed device plugin.
GPU_NODES_JSON="$(kubectl "${KCTX[@]}" get nodes -l cloud.google.com/gke-accelerator -o json)"
GPU_NODE_COUNT="$(echo "$GPU_NODES_JSON" | jq '.items | length')"
bad="$(echo "$GPU_NODES_JSON" | jq '[.items[] | select(.metadata.labels["gke-no-default-nvidia-gpu-device-plugin"] != "true")] | length')"
if [[ "$bad" -gt 0 ]]; then
  echo "ERROR: ${bad} GPU node(s) lack gke-no-default-nvidia-gpu-device-plugin=true; recreate the GPU pool via gke-nodes." >&2
  exit 1
fi
echo "==> ${GPU_NODE_COUNT} GPU node(s) detected"

echo "==> Namespace and PriorityClass ResourceQuota"
kubectl "${KCTX[@]}" create namespace "$NS" --dry-run=client -o yaml | kubectl "${KCTX[@]}" apply -f -
QUOTA_PODS=$(( GPU_NODE_COUNT * 10 + 50 ))
(( QUOTA_PODS < 200 )) && QUOTA_PODS=200
kubectl "${KCTX[@]}" apply -n "$NS" -f - <<EOF
apiVersion: v1
kind: ResourceQuota
metadata:
  name: gpu-operator-quota
spec:
  hard:
    pods: "${QUOTA_PODS}"
  scopeSelector:
    matchExpressions:
      - operator: In
        scopeName: PriorityClass
        values:
          - system-node-critical
          - system-cluster-critical
EOF

echo "==> Google NVIDIA driver installer (${GPU_NODE_IMAGE_TYPE}, ref ${GKE_DRIVER_INSTALLER_REF})"
case "$GPU_NODE_IMAGE_TYPE" in
  COS_CONTAINERD)
    kubectl "${KCTX[@]}" apply -f \
      "https://raw.githubusercontent.com/GoogleCloudPlatform/container-engine-accelerators/${GKE_DRIVER_INSTALLER_REF}/nvidia-driver-installer/cos/daemonset-preloaded.yaml"
    ;;
  *)
    echo "ERROR: ${GPU_NODE_IMAGE_TYPE} needs the Ubuntu driver installer for this GPU type/GKE version; see the GKE GPU docs." >&2
    exit 1
    ;;
esac
DRIVER_TIMEOUT=$(( GPU_NODE_COUNT * 30 ))
(( DRIVER_TIMEOUT < 300 )) && DRIVER_TIMEOUT=300
(( DRIVER_TIMEOUT > 1200 )) && DRIVER_TIMEOUT=1200
kubectl "${KCTX[@]}" rollout status daemonset/nvidia-driver-installer -n kube-system \
  --timeout="${DRIVER_TIMEOUT}s" \
  || echo "WARNING: driver installer not ready after ${DRIVER_TIMEOUT}s; check: kubectl -n kube-system get pods -l k8s-app=nvidia-driver-installer"

helm repo add nvidia https://helm.ngc.nvidia.com/nvidia --force-update
helm repo update nvidia

tmpdir="$(mktemp -d)"
trap 'rm -rf "$tmpdir"' EXIT
helm pull nvidia/gpu-operator --version "$GPU_OPERATOR_VERSION" --untar --untardir "$tmpdir"
kubectl "${KCTX[@]}" apply --server-side --force-conflicts -f "$tmpdir/gpu-operator/crds"

helm_args=(
  --set driver.enabled=false
  --set hostPaths.driverInstallDir=/home/kubernetes/bin/nvidia
  --set toolkit.installDir=/home/kubernetes/bin/nvidia
  --set cdi.enabled=true
  --set cdi.default=true
)

# Chart v25.3.x and earlier need explicit containerd settings on GKE.
if ! version_ge "${GPU_OPERATOR_VERSION#v}" "25.10.0"; then
  helm_args+=(
    --set operator.runtimeClass=containerd
    --set 'toolkit.env[0].name=CONTAINERD_CONFIG'
    --set 'toolkit.env[0].value=/etc/containerd/config.toml'
    --set 'toolkit.env[1].name=CONTAINERD_SOCKET'
    --set 'toolkit.env[1].value=/run/containerd/containerd.sock'
    --set 'toolkit.env[2].name=RUNTIME_CONFIG_SOURCE'
    --set 'toolkit.env[2].value=command\, file'
  )
fi

# GKE 1.33+: keep GFD from misconfiguring containerd.
server_minor="$(kubectl "${KCTX[@]}" version -o json | jq -r '.serverVersion.minor' | tr -dc '0-9')"
if [[ -n "$server_minor" && "$server_minor" -ge 33 ]]; then
  helm_args+=(
    --set 'gfd.env[0].name=RUNTIME_CONFIG_SOURCE'
    --set 'gfd.env[0].value=file'
  )
fi

echo "==> helm upgrade --install gpu-operator ${GPU_OPERATOR_VERSION}"
helm upgrade --install gpu-operator nvidia/gpu-operator \
  --kube-context "$CLUSTER_NAME" \
  --namespace "$NS" \
  --version "$GPU_OPERATOR_VERSION" \
  "${helm_args[@]}" \
  --wait \
  --timeout 20m

# OptiX denoiser weights (GKE Rule 5). Reuses the toolkit image (busybox sh/tar/xz).
TOOLKIT_IMAGE="$(kubectl "${KCTX[@]}" get clusterpolicy cluster-policy \
  -o jsonpath='{.spec.toolkit.repository}/{.spec.toolkit.image}:{.spec.toolkit.version}')"
echo "==> nvidia-optix-bin DaemonSet (${TOOLKIT_IMAGE})"
kubectl "${KCTX[@]}" apply -n "$NS" -f - <<EOF
apiVersion: apps/v1
kind: DaemonSet
metadata:
  name: nvidia-optix-bin
  labels: {app: nvidia-optix-bin}
spec:
  selector: {matchLabels: {app: nvidia-optix-bin}}
  template:
    metadata: {labels: {app: nvidia-optix-bin}}
    spec:
      affinity:
        nodeAffinity:
          requiredDuringSchedulingIgnoredDuringExecution:
            nodeSelectorTerms:
              - matchExpressions:
                  - {key: cloud.google.com/gke-accelerator, operator: Exists}
      tolerations: [{operator: Exists}]
      containers:
        - name: optix
          image: ${TOOLKIT_IMAGE}
          command: ["/usr/bin/sh", "-c"]
          args:
            - |
              set -eu
              D=/driver-root; T=\$D/usr/share/nvidia/nvoptix.bin; S=\$D/usr/share/nvidia/.nvoptix-version
              CRI="/gke-bin/crictl --runtime-endpoint unix:///run/containerd/containerd.sock"
              while :; do
                RUN=\$(ls \$D/NVIDIA-Linux-x86_64-*.run 2>/dev/null | head -1 || true)
                if [ -z "\$RUN" ]; then echo "waiting for the GKE driver installer"
                else
                  V=\${RUN##*x86_64-}; V=\${V%.run}
                  if [ ! -s "\$T" ] || [ "\$(cat "\$S" 2>/dev/null)" != "\$V" ]; then
                    echo "installing nvoptix.bin for driver \$V"
                    rm -rf /work/x; sh "\$RUN" --extract-only --target /work/x >/work/extract.log 2>&1
                    mkdir -p \$D/usr/share/nvidia
                    cp /work/x/nvoptix.bin "\$T.tmp"; chmod 0644 "\$T.tmp"; mv "\$T.tmp" "\$T"; echo "\$V" > "\$S"; rm -rf /work/x
                    for id in \$(\$CRI ps -q --label io.kubernetes.container.name=nvidia-device-plugin 2>/dev/null); do
                      echo "restarting device-plugin container \$id to regenerate its CDI spec"; \$CRI stop "\$id" >/dev/null
                    done
                  fi
                fi
                sleep 300
              done
          securityContext: {runAsUser: 0}
          resources:
            requests: {cpu: 10m, memory: 32Mi}
            limits: {memory: 1Gi}
          volumeMounts:
            - {name: driver-root, mountPath: /driver-root}
            - {name: gke-bin, mountPath: /gke-bin, readOnly: true}
            - {name: containerd, mountPath: /run/containerd}
            - {name: work, mountPath: /work}
      volumes:
        - {name: driver-root, hostPath: {path: /home/kubernetes/bin/nvidia, type: DirectoryOrCreate}}
        - {name: gke-bin, hostPath: {path: /home/kubernetes/bin, type: Directory}}
        - {name: containerd, hostPath: {path: /run/containerd, type: Directory}}
        - {name: work, emptyDir: {sizeLimit: 3Gi}}
EOF

gpus=0
if [[ "$GPU_NODE_COUNT" -eq 0 ]]; then
  echo "WARNING: no GPU nodes yet (pool scaled to zero or stocked out); operands will start when a GPU node joins."
  kubectl "${KCTX[@]}" get pods -n "$NS"
  exit 0
fi
echo "==> Waiting for nvidia.com/gpu to be advertised (up to 10 min)"
for _ in $(seq 1 60); do
  gpus="$(kubectl "${KCTX[@]}" get nodes -l cloud.google.com/gke-accelerator -o json \
    | jq '[.items[] | (.status.allocatable["nvidia.com/gpu"] // "0" | tonumber)] | add // 0')"
  [[ "$gpus" -gt 0 ]] && break
  sleep 10
done
echo "    nvidia.com/gpu allocatable on GPU nodes: ${gpus}"
kubectl "${KCTX[@]}" get pods -n "$NS"
if [[ "$gpus" -eq 0 ]]; then
  echo "ERROR: ${GPU_NODE_COUNT} GPU node(s) present but nvidia.com/gpu was not advertised within 10 minutes; check the driver and device-plugin pods above" >&2
  exit 1
fi
```

Use the stable release name `gpu-operator` (not `--generate-name`) so re-runs
upgrade in place and teardown can find the release.

## v26.x Notes

- `useOpenKernelModules` is deprecated in favor of `kernelModuleType`; it does
  not apply here because Google's DaemonSet installs the driver.
- Minimum Kubernetes is `v1.29`.

## Teardown

For stack destroy, remove GPU Operator before Terraform destroys the cluster:

```bash
helm uninstall gpu-operator \
  --kube-context "$CLUSTER_NAME" \
  --namespace gpu-operator \
  --wait --timeout 5m || true
kubectl --context "$CLUSTER_NAME" delete namespace gpu-operator --ignore-not-found
```

The driver-installer DaemonSet lives in `kube-system` and is removed with the
cluster. To remove only GPU Operator from a cluster that stays up, also delete
the DaemonSet with the same manifest URL and ref.

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| Operator pods `forbidden: ... insufficient quota to match these scopes` | Missing or undersized PriorityClass ResourceQuota | Re-run; the script sizes it from the GPU node count. |
| Toolkit or validator CrashLoop: `libnvidia-ml.so` not found | Driver installer not finished, or wrong host paths | Check `nvidia-driver-installer` pods in `kube-system`; confirm `/home/kubernetes/bin/nvidia`. |
| GPU count flaps / two device plugins | GKE managed plugin still running | GPU pool lacks `gke-no-default-nvidia-gpu-device-plugin=true`; recreate it. |
| Driver installer never schedules | Pool created with `gpu-driver-version=default/latest` | Recreate the pool with `INSTALLATION_DISABLED`. |
| GFD crashes or containerd reconfigured on GKE 1.33+ | Missing `gfd.env RUNTIME_CONFIG_SOURCE=file` | Re-run the script; it adds the value for 1.33+. |
| GPU node `Ready` but no `nvidia.com/gpu` | GPU pool scaled to zero, or operands not ready | Scale the GPU pool to at least one node, wait, re-check. |
| Kit: `Could not open optix denoiser weights file /usr/share/nvidia/nvoptix.bin`, `OPTIX_ERROR_INTERNAL_ERROR` | GKE preloaded driver lacks `nvoptix.bin` | Check `kubectl -n gpu-operator logs ds/nvidia-optix-bin` and that `/var/run/cdi/k8s.device-plugin.nvidia.com-gpu.json` lists `nvoptix.bin`; restart the Kit worker. |

## Validation Checklist

- [ ] Helm release `gpu-operator` is installed outside Terraform state.
- [ ] Script refuses GPU nodes without the device-plugin opt-out label.
- [ ] ResourceQuota is sized `max(200, gpu_nodes * 10 + 50)` and applied before
      Helm.
- [ ] COS driver installer is applied from a recorded ref, and its rollout is
      awaited before Helm.
- [ ] `driver.enabled=false`, GKE host paths, and CDI are set.
- [ ] `gfd.env RUNTIME_CONFIG_SOURCE=file` is set on GKE `>= 1.33`.
- [ ] Containerd/toolkit env settings are added only for chart `<= v25.3.x`.
- [ ] CRDs are applied before Helm install/upgrade.
- [ ] `nvidia-optix-bin` runs on every GPU node, and a GPU pod sees
      `/usr/share/nvidia/nvoptix.bin`.
- [ ] Teardown removes the Helm release before Terraform destroy.
