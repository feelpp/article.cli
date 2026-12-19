# SPDX-FileContributor: Christophe Prud'homme
# SPDX-FileCopyrightText: 2026 Christophe Prud'homme
# SPDX-License-Identifier: MIT

"""Canonical CSL JSON import, group synchronization and offline checks."""

import argparse
import json
import re
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any
from urllib.parse import unquote, urlsplit

from ..reporting import print_info
from ..zotero_collections import group_items, validate_selection

_KEY = re.compile(r"[A-Za-z][A-Za-z0-9._-]*")
_GROUP_ITEM = re.compile(
    r"(?:https?://(?:www\.)?zotero\.org/)?groups/([1-9]\d*)/items/([A-Z0-9]{8})"
)
_PRIVATE = re.compile(
    r"[\x00-\x1f]|(?:file|https?|zotero):|(?:/Users/|/home/|~/|[a-z]:\\)|(?:api[-_]?key|token|password)\s*=",
    re.I,
)


def _text(value: Any) -> str:
    if type(value) is int:
        return str(value)
    if not isinstance(value, str) or not value.strip() or _PRIVATE.search(value):
        raise ValueError("Unsafe or empty CSL text")
    return value.strip()


def _public_url(url: str, key: str) -> str:
    """Validate the URL without echoing parser errors containing input data."""
    try:
        parsed = urlsplit(url)
        host = parsed.hostname or ""
        port = parsed.port
        path = unquote(parsed.path, errors="strict")
    except ValueError:
        raise ValueError(f"Unsafe URL for {key}") from None
    if (
        parsed.scheme != "https"
        or parsed.username is not None
        or port is not None
        or not re.fullmatch(r"(?:[a-z0-9-]+\.)+[a-z]{2,}", host)
        or host.endswith((".local", ".internal", ".localhost", ".test"))
        or re.search(r"[\s\\<>?#]|%(?![0-9a-fA-F]{2})", url)
        or _PRIVATE.search(path)
    ):
        raise ValueError(f"Unsafe URL for {key}")
    return url


def _metadata(row: dict[str, Any], key: str) -> dict[str, Any]:
    item: dict[str, Any] = {
        "id": key,
        "title": _text(row["title"]),
        "type": _text(row["type"]),
    }
    for field in (
        "container-title",
        "publisher",
        "publisher-place",
        "volume",
        "issue",
        "page",
        "edition",
        "ISBN",
        "ISSN",
    ):
        if row.get(field):
            item[field] = _text(row[field])
    for role in ("author", "editor"):
        if role in row:
            if not isinstance(row[role], list):
                raise ValueError(f"Invalid {role} list for {key}")
            names = []
            for name in row[role]:
                parts = {
                    k: _text(name[k])
                    for k in (
                        "family",
                        "given",
                        "literal",
                        "suffix",
                        "non-dropping-particle",
                    )
                    if name.get(k)
                }
                if not ("family" in parts or "literal" in parts):
                    raise ValueError(f"Missing name for {key}")
                names.append(parts)
            item[role] = names
    if "issued" in row:
        dates = row["issued"]["date-parts"]
        if not isinstance(dates, list) or not 1 <= len(dates) <= 2:
            raise ValueError(f"Invalid issued date for {key}")
        date_parts = []
        for date in dates:
            if (
                not isinstance(date, list)
                or not 1 <= len(date) <= 3
                or not all(re.fullmatch(r"-?\d{1,6}", str(n)) for n in date)
            ):
                raise ValueError(f"Invalid issued date for {key}")
            date_parts.append([int(n) for n in date])
        item["issued"] = {"date-parts": date_parts}
    if row.get("DOI"):
        doi = re.sub(
            r"^(?:doi:\s*|https?://(?:dx\.)?doi\.org/)",
            "",
            row["DOI"].strip(),
            flags=re.I,
        )
        # A second import and the renderer must see the same DOI. Reject
        # residual escapes instead of decoding a different identifier later.
        doi = unquote(doi, errors="strict").lower()
        if (
            not re.fullmatch(r"10\.[0-9]{4,9}/[^\s<>?#%\\]+", doi)
            or _PRIVATE.search(doi)
            or any(p in {".", ".."} for p in doi.split("/"))
        ):
            raise ValueError(f"Invalid DOI for {key}")
        item["DOI"] = doi
    elif row.get("URL"):
        item["URL"] = _public_url(row["URL"], key)
    return item


def _unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate JSON field")
    return result


def _read(path: Path) -> Any:
    return json.loads(path.read_bytes(), object_pairs_hook=_unique)


def _canonical(value: Any) -> bytes:
    return (
        json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    ).encode()


def _save(files: dict[Path, bytes], check: bool) -> bool:
    pending: dict[Path, Path] = {}
    try:
        for path, content in files.items():
            if path.exists() and path.read_bytes() == content:
                continue
            if check:
                print_info("Bibliography is missing or out of date.")
                return False
            path.parent.mkdir(parents=True, exist_ok=True)
            with NamedTemporaryFile(dir=path.parent, delete=False) as stream:
                pending[path] = Path(stream.name)
                stream.write(content)
        # Install the append-only registry first. A failed snapshot rename
        # can reserve a new key but never invalidates an existing snapshot.
        for path, temporary in pending.items():
            temporary.replace(path)
        return True
    finally:
        for temporary in pending.values():
            temporary.unlink(missing_ok=True)


def _registry(lock: Path | None) -> tuple[dict[str, str], dict[str, str]]:
    registry = _read(lock) if lock and lock.exists() else {}
    owners: dict[str, str] = {}
    for ident, key in registry.items():
        if (
            not (
                (ident.startswith("groups/") and _GROUP_ITEM.fullmatch(ident))
                or re.fullmatch(r"local:[A-Za-z][A-Za-z0-9._-]*", ident)
            )
            or not _KEY.fullmatch(key)
            or key in owners
        ):
            raise ValueError("Invalid registry or duplicate editorial key")
        owners[key] = ident
    return registry, owners


def _local_identity(
    row: dict[str, Any], owners: dict[str, str] | None, *, offline: bool
) -> tuple[str, str]:
    """Resolve the source identity and suggested key before registry lookup."""
    if type(row["id"]) not in (str, int):
        raise ValueError("Expected a string or integer CSL id")
    ident = str(row["id"])
    match = _GROUP_ITEM.fullmatch(ident)
    if match:
        group, item = match.groups()
        suggested = row.get("citation-key") or "z" + item
        return f"groups/{group}/items/{item}", suggested

    if not offline and not _KEY.fullmatch(ident):
        ident = row.get("citation-key", "")
    if not _KEY.fullmatch(ident):
        raise ValueError("Provide a stable CSL id or Zotero group item URI")
    if offline and owners is not None:
        if ident not in owners:
            raise ValueError(f"Unregistered key {ident}")
        return owners[ident], ident
    return "local:" + ident, ident


def _snapshot(
    args: argparse.Namespace, output: Path, lock: Path | None, check: bool
) -> bool:
    registry, owners = _registry(lock)
    rows = []
    if args.group_id:
        remote = group_items(
            args.group_id, args.collection, args.collection_path, args.recursive
        )
        for zotero_key, row in sorted(remote.items()):
            ident = f"groups/{args.group_id}/items/{zotero_key}"
            rows.append((ident, row, row.get("citation-key") or "z" + zotero_key))
    else:
        source = _read(Path(args.from_csl) if args.from_csl else output)
        if not isinstance(source, list):
            raise ValueError("Expected a CSL JSON array")
        for row in source:
            ident, suggested = _local_identity(
                row, owners if lock else None, offline=not args.from_csl
            )
            rows.append((ident, row, suggested))
    if not rows:
        raise ValueError("Refusing to replace a bibliography with an empty export")

    items: dict[str, Any] = {}
    dois: dict[str, str] = {}
    for ident, row, suggested in rows:
        key = registry.get(ident, suggested)
        if not _KEY.fullmatch(key):
            raise ValueError(f"Invalid editorial key for {ident}")
        if key in items or owners.get(key, ident) != ident:
            raise ValueError(f"Duplicate editorial key {key}")
        registry[ident] = key
        owners[key] = ident
        items[key] = item = _metadata(row, key)
        if doi := item.get("DOI"):
            if doi in dois:
                raise ValueError(f"Duplicate DOI for {dois[doi]} and {key}")
            dois[doi] = key
    files = {lock: _canonical(registry)} if lock else {}
    files[output] = _canonical([items[k] for k in sorted(items)])
    return _save(files, check)


def update_snapshot(args: argparse.Namespace, *, dry_run: bool, check: bool) -> bool:
    """Import, refresh or check a component bibliography.

    Accept the parsed arguments of ``bib update --format csl-json``.
    A dry run checks the plan without reading the bibliography or Zotero.
    A check without a source validates the local snapshot. With a source it
    compares the files with a fresh import. Neither mode writes files.

    Return False for a mismatch and True for a valid plan or successful
    operation. Raise ValueError for invalid data or file errors and
    RuntimeError for unavailable or unstable group reads. Updates replace
    each file atomically, starting with the registry to reserve new keys.
    """
    if any(
        (
            args.user_id,
            args.api_key,
            args.local_file,
            args.include_local,
            args.merged_output,
            args.timestamp,
            args.check_citations,
        )
    ):
        raise ValueError("BibTeX options cannot be used with CSL JSON")
    output = Path(args.output or "references.csl.json")
    lock = Path(args.lock) if args.lock else None
    if args.group_id:
        if not lock or args.from_csl:
            raise ValueError("Group updates require --lock and exclude --from-csl")
        validate_selection(args.group_id, args.collection, args.collection_path)
    elif (
        args.collection
        or args.collection_path
        or args.recursive
        or not (args.from_csl or check)
    ):
        raise ValueError("Provide --group-id, --from-csl or offline --check")
    try:
        paths = [
            p.resolve()
            for p in (output, lock, Path(args.from_csl) if args.from_csl else None)
            if p
        ]
        if len(set(paths)) != len(paths):
            raise ValueError("Use separate source, output and registry files")
        if dry_run:
            print_info("Would check CSL JSON." if check else "Would update CSL JSON.")
            return True
        return _snapshot(args, output, lock, check)
    except (
        OSError,
        UnicodeError,
        json.JSONDecodeError,
        KeyError,
        TypeError,
        AttributeError,
    ) as error:
        raise ValueError("Cannot read or write a complete CSL snapshot") from error
