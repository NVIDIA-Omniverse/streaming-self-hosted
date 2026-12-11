#!/usr/bin/env python3
# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
"""Reject the Storage Service chart 1.2.3 repeated-scheme rendering defect.

Read bounded Helm-rendered YAML from stdin; inspect ConfigMap config.toml with
PyYAML SafeLoader and Python 3.11+ tomllib. Install neither dependency here.
Output contains counts and fixed diagnostics only, never rendered values.
This narrow check does not establish backend schema or runtime compatibility.
"""
from __future__ import annotations
import argparse
import json
import re
import sys

MAX_BYTES = 16 * 1024 * 1024
MAX_NODES = 100000
MAX_DEPTH = 80
MAX_DOCUMENTS = 1024
REPEATED_SCHEME = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*://[A-Za-z][A-Za-z0-9+.-]*://")

class InvalidRender(ValueError):
    """Only fixed, non-sensitive messages may be passed to this exception."""


def inspect_render(raw):
    if sys.version_info < (3, 11):
        raise InvalidRender("Python 3.11 or newer is required")
    try:
        import tomllib
        import yaml
    except ImportError:
        raise InvalidRender("Python 3.11+ and the separately installed PyYAML dependency are required") from None
    if len(raw) > MAX_BYTES:
        raise InvalidRender("Rendered input exceeds the 16 MiB limit")

    class BoundedLoader(yaml.SafeLoader):
        def __init__(self, stream):
            super().__init__(stream)
            self.depth = 0
            self.nodes = 0

        def compose_node(self, parent, index):
            if self.check_event(yaml.AliasEvent):
                raise InvalidRender("YAML aliases are unsupported in this rendered-input check")
            self.depth += 1
            self.nodes += 1
            if self.depth > MAX_DEPTH or self.nodes > MAX_NODES:
                raise InvalidRender("Rendered YAML structure exceeds the inspection limit")
            try:
                return super().compose_node(parent, index)
            finally:
                self.depth -= 1

        def construct_mapping(self, node, deep=False):
            keys = set()
            for key_node, _ in node.value:
                key = self.construct_object(key_node, deep=deep)
                if not isinstance(key, str) or key in keys:
                    raise InvalidRender("Rendered YAML has a duplicate or non-string mapping key")
                keys.add(key)
            return super().construct_mapping(node, deep=deep)

    counts = {"config_maps_inspected": 0, "s3_endpoint_keys_inspected": 0,
              "azure_blob_endpoint_keys_inspected": 0}
    failures = []
    identities = set()
    try:
        text = raw.decode("utf-8")
        for number, document in enumerate(yaml.load_all(text, Loader=BoundedLoader), 1):
            if number > MAX_DOCUMENTS:
                raise InvalidRender("Too many rendered YAML documents")
            if document is None:
                continue
            if not isinstance(document, dict):
                raise InvalidRender("Expected rendered Kubernetes object mappings")
            if document.get("kind") != "ConfigMap":
                continue
            data = document.get("data", {})
            if not isinstance(data, dict):
                raise InvalidRender("Malformed rendered ConfigMap data")
            if "config.toml" not in data:
                continue
            metadata = document.get("metadata", {})
            if not isinstance(metadata, dict) or not isinstance(metadata.get("name"), str):
                raise InvalidRender("Rendered configuration ConfigMap identity is missing")
            name, namespace = metadata["name"], metadata.get("namespace", "")
            if not name or not isinstance(namespace, str) or (namespace, name) in identities:
                raise InvalidRender("Rendered configuration ConfigMap identity is invalid or duplicated")
            identities.add((namespace, name))
            counts["config_maps_inspected"] += 1
            try:
                config = tomllib.loads(data["config.toml"])
                storage = config["storage"]
                if not isinstance(storage, dict):
                    raise ValueError()
                for backend in ("s3", "azure_blob"):
                    settings = storage.get(backend, {})
                    if not isinstance(settings, dict):
                        raise ValueError()
                    endpoints = settings.get("endpoints", {})
                    if not isinstance(endpoints, dict):
                        raise ValueError()
                    counts[backend + "_endpoint_keys_inspected"] += len(endpoints)
                    if any(REPEATED_SCHEME.match(key) for key in endpoints):
                        # Neither endpoint strings nor ConfigMap names are printed.
                        failures.append("Repeated URL scheme in storage." + backend + ".endpoints")
            except (tomllib.TOMLDecodeError, TypeError, ValueError, KeyError):
                raise InvalidRender("Cannot inspect the rendered storage TOML tables") from None
    except (UnicodeError, yaml.YAMLError, RecursionError):
        raise InvalidRender("Cannot safely parse the rendered YAML") from None
    if not counts["config_maps_inspected"]:
        raise InvalidRender("Expected ConfigMap config.toml was not found")
    return {"status": "fail" if failures else "pass", "chart_version": "1.2.3",
            "scope": "Repeated URL schemes in rendered S3/Azure endpoint keys only",
            **counts, "failures": sorted(set(failures)), "runtime_compatibility_verified": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chart-version", required=True, choices=["1.2.3"])
    parser.parse_args()
    try:
        result = inspect_render(sys.stdin.buffer.read(MAX_BYTES + 1))
    except InvalidRender as error:
        result = {"status": "fail", "error": str(error), "runtime_compatibility_verified": False}
    except Exception:
        # Untrusted parse failures must not expose input snippets or tracebacks.
        result = {"status": "fail", "error": "Rendered configuration inspection failed",
                  "runtime_compatibility_verified": False}
    print(json.dumps(result, sort_keys=True))
    return 0 if result["status"] == "pass" else 1

if __name__ == "__main__":
    sys.exit(main())
