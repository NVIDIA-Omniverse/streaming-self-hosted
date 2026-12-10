# Scale storage and notifications

Use the [Storage Service 1.2.3 reference](https://docs.omniverse.nvidia.com/ovstorage/storage-service/1.2.3/index.html) for current values. Size replicas from request rate, object sizes, metadata/enumeration latency, backend limits and memory; a GPU-to-node ratio alone is not a capacity test.

For a replica change, set the selected chart's `replicaCount` in maintained Helm
values; retain resource requests, disruption budgets and any existing autoscaler.
Measure before choosing the new count. The [1.2.3 cache parameter definitions](https://docs.omniverse.nvidia.com/ovstorage/storage-service/1.2.3/helm/storage-backend-caching.html)
use duration-valued `config.statCache.timeToLive`, `config.listCache.timeToLive`
and `config.smallObjectCache.timeToLive`. Explain which cache is being tuned: stat
results, directory listings or small-object content. Lower TTL reduces stale-read
windows but increases backend work; account for cache capacity in pod memory.
Use the definitions for defaults and supported units rather than inventing a TTL.

Storage replicas with separate caches can return stale latest-version reads. A named subscriber under `config.storageEvents` consumes backing-store events. Multiple replicas on the same queue compete for messages; each replica does not receive every event. Notifications are therefore not a universal single-replica requirement or a guarantee of cross-pod invalidation.

Enable shared Redis/Valkey with `config.redis.enabled`, `config.redis.address`, and a deployment-specific `config.redis.namespace`; enable `l2Enabled` for the relevant small-object, metadata, stat, list and manifest caches. Inspect the pinned values before applying. The shared tier distributes invalidation. Without it, reduce TTL, disable affected caches or use explicit immutable versions. Validate across multiple replicas and after out-of-band writes.

`config.storageEvents` is a map keyed by subscriber name, including multiple subscribers of the same kind. Do not use obsolete fixed paths such as `config.storageEvents.sqs.enabled`. Give independent deployments separate backend queues to avoid stealing each other's messages.

Event Consumer stream packing/readiness, admission caps, fleet broker-memory budget and the separate durable pool require different sizing decisions. Use [notifications operations](notifications.md), keep the default autoscaler's REST metrics available and do not add a competing HPA. Test reconnects during a rolling update, not just healthy pod counts.

Live Edit subscription limits, long-lived streams and Valkey sizing require separate
capacity tests; see [Live Edit operations](live-edit.md).
