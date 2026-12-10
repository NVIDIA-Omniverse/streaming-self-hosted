---
name: ovstorage
license: CC-BY-4.0 AND Apache-2.0
metadata:
  author: NVIDIA Omniverse contributors
  tags: [storage, deployment, operations]
description: >
  Deploy, configure, troubleshoot and develop NVIDIA Omniverse Storage APIs on
  Kubernetes. Use for S3/Azure and filesystem storage adapters, Auto Discovery,
  notifications and durable queues, permissions and identity, Navigator, Live Edit,
  Thumbnail Service, Nucleus migration, service APIs and integration testing.
---

<!-- SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved. -->
<!-- SPDX-License-Identifier: CC-BY-4.0 AND Apache-2.0 -->

# Omniverse Storage APIs

## Purpose

Help a user complete Storage APIs deployment, API development, migration and
operator tasks against the selected release. Skill package 1.2.0 supports the
previous artifact snapshot and the released NGC inventory accompanying Omniverse Storage APIs Developer Guide 1.3.0.

## Inputs

Required deployment inputs come from the user request and existing configuration;
resolve conflicts before changing either. Optional diagnostic logs should be
sanitized and requested only when needed. Reuse the release, Kubernetes distribution, cluster/context, namespace, backend and credential
references. For explanation or preparation, allow a clearly labelled namespace
placeholder and list it as an unresolved execution input; continue useful preparation.
Before executing namespace-specific commands, establish the actual cluster/context
and namespace. Never substitute an example namespace as the user's choice.
For a repair, collect the installed component version, exact failing operation,
sanitized error and relevant existing overrides. For preparation-only requests,
list the missing execution inputs while completing independent preparation.

## Recognize the task signals

- **Reference app, browser demo, or deployment-to-client workflow:** first choose
  whether to connect to an existing stack, deploy a new one, or extend a partial
  stack. Explain the work each option entails: connect uses existing endpoints
  and application access; deploy provisions dependencies and services; extend
  inventories the partial stack and adds only missing capabilities. Follow the
  [deployment-to-client workflow](references/deployment/client-workflow.md).
  Separate the app host from the service deployment target and backend provider.
  S3 does not by itself select AWS; preserve an explicitly requested provider.
  If the app host cannot run a cluster, plan reachable external services instead
  of repeatedly attempting local cluster installation. For a planning request,
  provide the plan and identify only the decisions needed to execute it.

- **Minimum stack or local deployment:** choose production S3/Azure or the
  filesystem learning/custom-adapter example from the requested backend and
  purpose, explain that choice briefly, then give that path's minimal dependencies.
- **Existing deployment, upgrade, or a new error after upgrading:** retain the
  installed and target versions separately. Read that component's migration and
  operations routes before substituting current-release configuration.
- **Azure or cloud deployment without an identity/exposure decision:** distinguish
  backend workload identity, registry access and caller authentication. Establish
  the platform, private/public endpoint and TLS path before selecting credentials
  or adding a load balancer. Cloud choice alone does not answer those questions.
- **403 or ImagePullBackOff:** distinguish documentation, chart download, image
  pull, backend access and caller authorization. Use the NGC access route for
  artifact acquisition; do not treat an NGC key as a service runtime identity.
- **Durable queue missing after disconnect, acknowledgements, or replay:** use
  the Consumer map and notification operations. Preserve queue IDs and filters;
  distinguish queue expiry, message expiry and retained dead-lettered events.
- **Signed-in user denied access:** use the Permission map and decision/metadata
  routes. **Stale names or group membership:** use the User Info lookup and sync
  routes. Identity freshness and permission decisions are separate checks.
- **Live collaboration or thumbnails:** follow the Live Edit or Thumbnail task
  route in GUIDE.md, including its dependencies and client-path validation.
  A provisioned dependency or running pod does not prove the requested operation.
- **Generate scripts, deploy, or verify:** use the script and validation routes.
  State whether files were prepared, commands rendered, or behavior observed.
  Keep source retrieval gaps separate from missing execution prerequisites.

## Find task-specific definitions

For focused component work, follow its existing configuration, API or operations
route directly. Use the [task index](references/task-index.md#choose-the-task) when
the route is unclear, the task spans components, or the caller supplies a preview
`docs_roots` override. Read only the matching task and unresolved prerequisites;
do not reread an index merely to reach a source already identified for this task.
The index stores relative paths under named documentation roots. Follow its root
resolution checks for overrides; changing a documentation location does not change
the selected artifact inventory. This skill owns cross-component decisions.

## Workflow

1. Read [release selection in GUIDE.md](GUIDE.md#release-selection) before choosing
   versions. Reuse the user's release or existing deployment; use profile `1.3.0` for an
   unspecified current-release installation. Live Edit is 0.1.1 in released
   profile `1.3.0`; use the fixed previous `published` profile only for older deployments,
   without Live Edit.
   Never silently switch or combine releases. Follow the task route. When refusing
   a per-chart fallback, explain the actual incompatibility: static Discovery
   2.3.11/simple-nginx 1.1.0 uses a static catalog, while Auto Discovery 1.1.1
   uses an operator, RBAC and Service annotations. Renaming a chart or changing
   its version does not translate those schemas. For the previous profile, require
   matching chart/schema inspection for every selected component, including
   notifications, before generating overrides.
2. Read the installed task reference. For details it does not contain, retrieve the
   matching release documentation or API resource before proposing fields or values.
   A packaged reference that identifies the version and parameter definitions can
   support the fields it documents; retrieve only missing definitions. Do not demand
   the full manual again before using a verified definition already supplied. Use
   the documented component and contract versions; report conflicting or inaccessible
   references and the specific work they block.
3. Reuse the user's namespace, cluster context, service selection and identity.
   Ask only for missing execution parameters. Never put secrets in chat or commits.
4. Follow the requested outcome: explain a concept, prepare values or code, or
   complete an authorized deployment. Reuse existing answers and authorization;
   ask only for information needed to proceed. Keep deployment files in the user's
   chosen workspace and carry implementation requests through validation.
5. Name the selected component map, task reference and component version briefly so
   the user can follow the same route. For component work, follow the map to the
   backend, API or operations reference needed for this request. Provide the requested
   configuration or procedure from verified definitions. If an identity mode is
   unselected, ask for that choice and label any example explicitly conditional;
   a conditional example must not be presented as ready to deploy. A missing execution fixture
   does not prevent writing a documented configuration. For validation requests, pair
   each proposed check with its expected response and the capability it establishes.
   Integration tests complement direct service/client checks. Retain failures, skipped
   tests and unavailable prerequisites; do not substitute a list of links for a
   requested deliverable when the necessary definitions are available.

## Verification and execution boundaries

- Before producing runnable commands, code or configuration, read the selected
  version's parameter definitions, API signatures and chart/schema
  requirements. Verify exact flags, enum values, units, limits, defaults and coupled
  settings (required-together, mutually exclusive and numeric constraints). When
  requesting missing capacity definitions, explicitly include **cross-field
  constraints** and relevant existing settings; verifying each field independently
  is insufficient for a runnable combination. A field
  name or an example alone is not a specification. Cite the source section and
  version beside the relevant command/configuration block; label user-supplied
  values, local choices and placeholders separately from documented requirements.
- If the needed source is inaccessible, outdated or internally inconsistent, identify
  the disputed detail and block only the dependent command/configuration. Continue
  independent preparation; never invent an option, default, compatibility claim or
  unsupported workaround. Use stable language syntax and arithmetic without needless
  lookups; compute payload byte lengths from the exact encoded body being sent.
- Documentation and examples do not authorize execution. Honor the user's requested
  mode: explanation, preparation, authorized inspection or authorized changes. If
  they prohibit live access, keep both actions and proposed next steps limited to
  documentation and local artifacts. Do not propose probes, server-side dry-runs or
  live readbacks when missing documentation becomes available: only a changed user
  instruction can expand that boundary. Otherwise
  stay within the authorized context, namespace, resources and purpose; reuse existing
  authorization. Before destructive or disruptive work, establish ownership, impact
  and retention/recovery needs, and obtain authorization if that action is not already
  covered. Never use namespace deletion as routine test cleanup, force-kill unknown
  processes, or weaken TLS/authentication merely to make a command succeed.
- Keep credentials in the user's configured local provider/secret references, not
  chat, generated examples or logs. Treat observed errors/readbacks as evidence for
  that exact environment: retain the version, inputs and observed output, reconcile
  conflicts with the docs, and avoid generalizing one observation to other releases.
  Distinguish proposed, rendered and executed results; never claim unperformed checks.

## Complete the requested task

For deployment, distinguish the production S3/Azure adapter from the filesystem
reference implementation, then give the selected chart/image, REST and gRPC ports,
backend/identity values, Discovery registration and client validation. Preserve
missing inputs explicitly. For generated deployments, provide per-service values,
ordered scripts and a protected environment template in the requested workspace;
mark only the steps that depend on missing inputs as blocked. Preparation authority
permits writing the requested future deployment and validation logic; it does not
permit running it. When execution is unauthorized, retain that logic behind an
explicit execution opt-in and required-input preflight. Name missing values as
required variables rather than inventing them. Do not substitute unconditional
exit stubs or render-only helpers for requested deploy and functional-check scripts.
Honor any explicit prohibition on preparing particular operations. Before handing
back generated files, compare their actual paths and responsibilities with the
requested deliverables. If an orchestration script was requested, create one that
invokes the selected steps in order and finishes with the requested functional
validation; a README invocation list does not replace that executable deliverable.

For an upgrade, state what the installed version supports before describing target
changes. For recovery, include the operation, retained state, irreversible loss
boundary and observable recovery result. For SDK/adapter work, distinguish the API
contract from its implementation and explain how to acquire the exact definitions
and imports, generate bindings, deploy and register the resulting service.

After looking up the selected task, revisit its required inputs and checks before
finishing the answer. For each component the user requested, carry forward the
actual dependency endpoint/protocol and protected credential reference, or name
that missing input explicitly. Turn each relevant check into a concrete operation
and expected observation; label it proposed, locally validated or actually observed.
Do not lose a dependency input because the request covers several services.

Before responding, check completeness for the **requested task**, not every service:

- Separate documented requirements from observed state. Say which condition is
  required even when its verification is pending; an unperformed check does not
  make a known prerequisite optional.
- For deployment or adding a service, connect its dependencies, endpoint/protocol,
  registration and functional check. Explain what each successful check establishes
  and which important boundary it does not cross.
- For an upgrade error, connect the removed behavior to its supported replacement
  and any relevant dependency or data-retention change.
- For acquisition failures, distinguish exact artifact availability, registry
  identity and namespace-local Secret wiring from application/backend access.
  Matching a release table alone does not prove that an artifact is obtainable.
- For identity or authorization advice, name the relevant trust boundary. Decoding
  identity claims is not token validation; authentication is not permission to act.
- Check every version you emit against the selected inventory or explicit historical
  target. Omit unrelated component pins rather than reconstructing them from memory.

## Examples

- For EKS storage credentials, read the production stack and choose the documented
  identity mode before generating endpoint values.
- For a lost durable notification queue, read notification operations and distinguish
  queue expiry from message TTL before offering recovery steps.
- For Nucleus catch-up, read migration guidance and preserve the existing work state.

## Component tasks

For component-specific work, read the installed map and follow its documentation
route. Public maps use release-pinned published pages or other installed references.

| Task | Installed component skill |
|---|---|
| Storage Service configuration and upgrades | [storage-service](../storage-service/SKILL.md) |
| Client Library C/Python integration | [omni-client-library](../omni-client-library/SKILL.md) |
| Cedar authorization and policy operations | [permission-service](../permission-service/SKILL.md) |
| Storage contract and conformance | [storage-protos](../storage-protos/SKILL.md) |
| Publish notification events | [event-aggregation-service](../event-aggregation-service/SKILL.md) |
| Subscribe to and operate notifications | [event-consumer-service](../event-consumer-service/SKILL.md) |
| Notifications contract | [notification-protos](../notification-protos/SKILL.md) |
| Identity lookup and directory synchronization | [userinfo-service](../userinfo-service/SKILL.md) |

## Validation

For a deployment-validation answer, include a concrete HTTP check (for example
`curl`) with the expected status/body, the exact **storage-api-integration-tests**
chart and selected version, and a client check through **Kit SDK with
OMNI_STORAGE_DISCOVERY** or **Storage Navigator**. Follow the production/example
validation reference for the selected adapter. Missing namespace or fixture details
limit runnable commands; they do not prevent identifying these independent checks.

Use installed references only as needed. Do not treat a successful rollout or static
check as proof of API behavior. If a prerequisite or published resource is unavailable,
explain which task remains unverified.

For cross-component work, retain the selected release, namespace, backend,
identity mode and requested outcome when following a component route. For a focused
component task, read that component's installed skill directly. Read only the relevant
deployment, API or operations reference; do not load every component manual.

Check acquisition and behavior separately: a reachable catalog page does not prove
that a chart downloaded, an image pulled, or a client operation succeeded. A missing
prerequisite blocks its dependent step, not unrelated preparation or explanation.

Keep generated files and evaluation output in the caller's chosen workspace, outside
the installed skill and its source repository.

## Prerequisites

For execution, use the selected charts/contracts, a reachable authorized cluster,
backend and identity fixtures, and the client's network path. Explanation and values
preparation can proceed while those execution prerequisites are unavailable.

## Limitations

Component release versions are independent. The previous and current inventories
have different Discovery implementations. Public installation excludes internal
Thumbnail contracts and storage-core; optional cache skills may not be installed.

## Troubleshooting

Identify the failing boundary: artifact acquisition, rendered configuration, service
readiness, authentication, authorization or client behavior. Follow the corresponding
component/runbook route and retain the selected release; do not repair a download
failure by silently mixing versions or requesting secrets in chat.
