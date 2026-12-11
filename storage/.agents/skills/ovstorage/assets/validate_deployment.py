#!/usr/bin/env python3
# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
"""Bounded, offline checks of observed Discovery and Kubernetes workload JSON.

No network or deployment access. Exit 0=observed check passed, 1=invalid/failed
observation, 2=unsupported or missing local prerequisite. Never print input JSON.
Discovery shapes: deployment/discovery-service.md (schema 1 and 2).
Kubernetes status: https://kubernetes.io/docs/concepts/workloads/controllers/
"""
import argparse
import json
import sys
from urllib.parse import urlsplit

LIMIT = 1024 * 1024


def require(condition):
    if not condition:
        raise ValueError("Observed response does not satisfy the requested check")


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result)
        result[key] = value
    return result


def endpoint(value):
    require(isinstance(value, str) and not any(ord(c) < 33 for c in value))
    parsed = urlsplit(value)
    require(parsed.scheme in {"http", "https", "grpc", "grpcs"} and parsed.hostname
            and not parsed.username and not parsed.password and not parsed.fragment)
    parsed.port


def catalog(data, schema, expected):
    require(isinstance(data, dict) and type(data.get("schema-version")) is int
            and data["schema-version"] == schema)
    services = data.get("services")
    require(isinstance(services, list) and services and expected)
    names = []
    for service in services:
        require(isinstance(service, dict) and isinstance(service.get("name"), str)
                and service["name"].strip())
        names.append(service["name"])
        if schema == 1:
            require(all(isinstance(service.get(k), str) and service[k] for k in ("id", "type")))
        transports = [(k, service[k]) for k in ("rest", "grpc") if k in service]
        require(transports)
        for transport_name, transport in transports:
            if schema == 1:
                endpoint(transport)
            else:
                require(isinstance(transport, dict))
                endpoint(transport.get("url"))
                entries = transport.get("endpoints")
                require(isinstance(entries, list) and entries)
                for entry in entries:
                    require(isinstance(entry, dict))
                    if transport_name == "grpc":
                        require(isinstance(entry.get("service"), str) and entry["service"].strip())
                    else:
                        require(isinstance(entry.get("name"), str) and entry["name"]
                                and isinstance(entry.get("versions"), dict) and entry["versions"])
                        for version, definition in entry["versions"].items():
                            require(isinstance(version, str) and version and isinstance(definition, dict)
                                    and isinstance(definition.get("path"), str) and definition["path"].startswith("/"))
    for name in expected:
        require(names.count(name) == 1)


def number(value):
    require(type(value) is int and value >= 0)
    return value


def workload(data):
    require(isinstance(data, dict) and isinstance(data.get("metadata"), dict))
    require(not data["metadata"].get("deletionTimestamp"))
    kind, spec, status = data.get("kind"), data.get("spec", {}), data.get("status", {})
    require(isinstance(spec, dict) and isinstance(status, dict))
    if kind == "Job":
        conditions = status.get("conditions", [])
        require(not any(c.get("type") == "Failed" and c.get("status") == "True" for c in conditions))
        require(any(c.get("type") == "Complete" and c.get("status") == "True" for c in conditions))
        return
    if kind == "Pod":
        require(status.get("phase") == "Running" and any(
            c.get("type") == "Ready" and c.get("status") == "True" for c in status.get("conditions", [])))
        return
    require(kind in {"Deployment", "StatefulSet", "DaemonSet"})
    require(number(status.get("observedGeneration", 0)) >= number(data["metadata"].get("generation", 1)))
    if kind == "DaemonSet":
        desired = number(status.get("desiredNumberScheduled", 0))
        require(desired > 0 and number(status.get("numberReady", 0)) == desired
                and number(status.get("updatedNumberScheduled", 0)) == desired
                and number(status.get("numberUnavailable", 0)) == 0)
    else:
        desired = number(spec.get("replicas", 1))
        require(desired > 0 and number(status.get("readyReplicas", 0)) == desired
                and number(status.get("replicas", 0)) == desired)
        if kind == "Deployment":
            require(number(status.get("updatedReplicas", 0)) == desired
                    and number(status.get("availableReplicas", 0)) == desired)
        elif spec.get("updateStrategy", {}).get("type", "RollingUpdate") == "RollingUpdate":
            partition = number(spec.get("updateStrategy", {}).get("rollingUpdate", {}).get("partition", 0))
            require(number(status.get("updatedReplicas", 0)) >= max(0, desired - partition))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("catalog", "workload"))
    parser.add_argument("--schema", type=int, choices=(1, 2))
    parser.add_argument("--expected", action="append", default=[])
    args = parser.parse_args()
    if args.mode == "catalog" and (args.schema is None or not args.expected):
        print("BLOCKED: catalog schema and expected service names are required")
        return 2
    try:
        raw = sys.stdin.buffer.read(LIMIT + 1)
        require(raw and len(raw) <= LIMIT)
        data = json.loads(raw, object_pairs_hook=unique)
        if args.mode == "catalog":
            catalog(data, args.schema, args.expected)
        else:
            workload(data)
    except (ValueError, TypeError, KeyError, AttributeError, RecursionError):
        print("FAIL: invalid response, missing expectation, or workload not ready")
        return 1
    print("PASS: observed " + args.mode + " check only; not complete workflow proof")
    return 0


if __name__ == "__main__":
    sys.exit(main())
