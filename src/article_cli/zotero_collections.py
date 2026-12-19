# SPDX-FileContributor: Christophe Prud'homme
# SPDX-FileCopyrightText: 2026 Christophe Prud'homme
# SPDX-License-Identifier: MIT

"""Read one consistent group snapshot through Zotero Web API v3."""

import os
import re
import time
from typing import Any

import requests

KEY = re.compile(r"[A-Z0-9]{8}")


class _Changed(Exception):
    """The library changed between pages."""


class _Reader:
    def __init__(self, group: str) -> None:
        self.base = f"https://api.zotero.org/groups/{group}/"
        self.headers = {"Zotero-API-Version": "3"}
        self.version: str | None = None

    def _get(self, route: str, offset: int) -> requests.Response:
        params = dict(start=str(offset), limit="100", format="json", include="data")
        if route.endswith("/top"):
            params["include"] = "data,csljson"
        for attempt in range(3):
            try:
                response = requests.get(
                    self.base + route,
                    headers=self.headers.copy(),
                    params=params,
                    timeout=30,
                    allow_redirects=False,
                )
            except requests.RequestException:
                if attempt < 2:
                    time.sleep(2**attempt)
                continue
            status = response.status_code
            delays = [response.headers.get(h, "0") for h in ("Backoff", "Retry-After")]
            if not all(value.isdecimal() for value in delays):
                raise ValueError("Invalid Zotero retry interval")
            delay = max(map(int, delays))
            if delay > 120:
                raise RuntimeError("Zotero requested a long pause. Retry later.")
            if delay:
                time.sleep(delay)
            if status == 200:
                return response
            if status in (401, 403) and "Zotero-API-Key" not in self.headers:
                token = os.environ.get("ZOTERO_API_KEY")
                if token:
                    self.headers["Zotero-API-Key"] = token
                    continue
            if status not in (429, 500, 502, 503, 504):
                raise RuntimeError(f"Zotero HTTP {status}")
            if not delay and attempt < 2:
                time.sleep(2**attempt)
        raise RuntimeError("Zotero request failed after retries")

    def read(self, route: str) -> dict[str, Any]:
        records: dict[str, Any] = {}
        total = None
        while total is None or len(records) < total:
            response = self._get(route, len(records))
            version = response.headers["Last-Modified-Version"]
            total_header = response.headers["Total-Results"]
            if not version.isdecimal() or not total_header.isdecimal():
                raise ValueError("Invalid Zotero headers")
            count = int(total_header)
            if self.version is not None and self.version != version:
                raise _Changed
            self.version = version
            if total is not None and total != count:
                raise _Changed
            total = count
            rows = response.json()
            if not isinstance(rows, list) or not rows and len(records) < total:
                raise ValueError("Incomplete Zotero page")
            for row in rows:
                key = row["key"]
                if (
                    not KEY.fullmatch(key)
                    or key in records
                    or row["data"]["key"] != key
                ):
                    raise ValueError("Invalid or repeated Zotero key")
                records[key] = row
            if len(records) > total or (
                "next" in response.links and len(records) == total
            ):
                raise ValueError("Inconsistent Zotero total")
        return records


def validate_selection(group: str, key: str | None, path: str | None) -> None:
    """Raise ValueError for invalid group or collection syntax without network I/O.

    Choose exactly one eight-character key or slash-separated path. Only a
    group read can establish whether that selector exists and is unique.
    """
    if not re.fullmatch(r"[1-9][0-9]*", group):
        raise ValueError("Invalid Zotero group")
    if (key is None) == (path is None):
        raise ValueError("Provide either --collection or --collection-path")
    if key is not None and not KEY.fullmatch(key):
        raise ValueError("Invalid Zotero collection key")
    if path is not None and any(not part.strip() for part in path.split("/")):
        raise ValueError("Empty collection path segment")


def _select(
    tree: dict[str, Any], key: str | None, path: str | None, recursive: bool
) -> list[str]:
    children: dict[str, list[str]] = {}
    for node, row in tree.items():
        parent = row["data"]["parentCollection"]
        if parent is not False and parent not in tree:
            raise ValueError("Incomplete collection hierarchy")
        children.setdefault(parent or "", []).append(node)
    if path:
        key = ""
        for depth, name in enumerate(path.split("/"), 1):
            matches = [
                k for k in children.get(key, []) if tree[k]["data"]["name"] == name
            ]
            if len(matches) != 1:
                reason = "Ambiguous" if matches else "Missing"
                raise ValueError(f"{reason} collection path segment {depth}")
            key = matches[0]
    if not key or key not in tree:
        raise ValueError("Unknown collection key")
    selected = [key]
    if recursive:
        seen = {key}
        for node in selected:
            for child in sorted(children.get(node, [])):
                if child in seen:
                    raise ValueError("Cyclic collection hierarchy")
                seen.add(child)
                selected.append(child)
    return selected


def group_items(
    group: str, key: str | None, path: str | None, recursive: bool
) -> dict[str, Any]:
    """Read top-level CSL items by collection key or exact path.

    Supply the numeric group ID as a string and exactly one selector.
    Include the root and, when recursive, all descendants. Read anonymously
    first and retry denied requests with ZOTERO_API_KEY when available.

    Return one CSL object per Zotero item key. Raise ValueError for invalid
    selectors or incomplete data and RuntimeError for access failures or
    exhausted retries. A version change restarts the entire group read.
    """
    validate_selection(group, key, path)
    for _ in range(3):
        reader = _Reader(group)
        try:
            tree = reader.read("collections")
            items: dict[str, Any] = {}
            for node in _select(tree, key, path, recursive):
                for ident, row in reader.read(f"collections/{node}/items/top").items():
                    data = row["data"]
                    if data["itemType"] in {"attachment", "note", "annotation"}:
                        continue
                    item = row["csljson"]
                    if not isinstance(item, dict) or not data["itemType"]:
                        raise ValueError("Incomplete Zotero item")
                    if ident in items and items[ident] != item:
                        raise ValueError(f"Conflicting Zotero item {ident}")
                    items[ident] = item
            return items
        except _Changed:
            continue
        except (KeyError, TypeError, AttributeError, requests.JSONDecodeError):
            raise ValueError("Incomplete Zotero response") from None
    raise RuntimeError("Zotero library changed repeatedly during export")
