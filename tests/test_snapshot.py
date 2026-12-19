# SPDX-FileContributor: Christophe Prud'homme
# SPDX-FileCopyrightText: 2026 Christophe Prud'homme
# SPDX-License-Identifier: MIT

"""Exercise bibliography updates through the installed command handler."""

import json
from pathlib import Path
from unittest.mock import Mock, patch

import pytest
import requests

from article_cli.cli import main
from article_cli.zotero_collections import group_items

BASE = ["bib", "update", "--format", "csl-json", "--lock", "keys.json"]
LOCAL = [*BASE, "--from-csl", "input.json"]
GROUP = [*BASE, "--group-id", "4678293", "--recursive"]
ROOT = [*GROUP, "--collection", "ROOT0001"]
PAPER = {
    "id": "paper",
    "type": "article-journal",
    "title": "Énergie",
    "DOI": "https://doi.org/10.1234/AB%28X%29",
}
OUT = Path("references.csl.json")
LOCK = Path("keys.json")


@pytest.fixture(autouse=True)
def isolated(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("ZOTERO_API_KEY", raising=False)
    monkeypatch.setattr(
        requests, "get", Mock(side_effect=AssertionError("Unexpected network read"))
    )


def write(rows: list) -> None:
    Path("input.json").write_text(json.dumps(rows), encoding="utf-8")


def test_local_zotero_export_preserves_item_identity() -> None:
    uri = "http://zotero.org/groups/4678293/items/ITEM0001"
    write([dict(PAPER, id=uri, **{"citation-key": "original"})])
    assert main(LOCAL) == 0
    write([dict(PAPER, id=uri, **{"citation-key": "renamed"})])
    assert main(LOCAL) == 0
    assert json.loads(LOCK.read_bytes()) == {
        "groups/4678293/items/ITEM0001": "original"
    }
    assert json.loads(OUT.read_bytes())[0]["id"] == "original"


def test_offline_import_and_freshness() -> None:
    rows = [
        dict(
            PAPER, note="private", author=[{"literal": "Auteur", "private": "private"}]
        ),
        {
            "id": "demo",
            "title": "Manual",
            "type": "webpage",
            "URL": "https://docs.example.org/demo",
        },
    ]
    write(rows)
    assert main(LOCAL + ["--dry-run"]) == 0
    assert main(LOCAL + ["--check"]) == 1
    assert not OUT.exists() and not LOCK.exists()
    assert main(LOCAL) == main(BASE + ["--check"]) == 0
    original = OUT.read_bytes()
    demo, paper = json.loads(original)
    assert demo == rows[1] and paper["DOI"] == "10.1234/ab(x)"
    assert b"private" not in original and "Énergie" in original.decode()
    write(rows[::-1])
    assert main(LOCAL) == 0 and OUT.read_bytes() == original
    write([PAPER])
    assert main(LOCAL + ["--check"]) == 1 and OUT.read_bytes() == original


@pytest.mark.parametrize(
    "bad",
    [
        [PAPER, PAPER],
        [PAPER, dict(PAPER, id="other", DOI="doi:10.1234/ab(x)")],
        [dict(PAPER, id="../private")],
        [dict(PAPER, id=None)],
        [dict(PAPER, id=True)],
        [dict(PAPER, author={})],
        [dict(PAPER, issued={})],
        [dict(PAPER, DOI="10.1234/invalid%zz")],
        [dict(PAPER, DOI="10.1234/ab%2528x%2529")],
        [dict(PAPER, DOI="10.1234/ab%FF")],
        [dict(PAPER, DOI="", URL="https://host.org:private/value")],
        [dict(PAPER, DOI="", URL="https://host.org/%zz")],
        [dict(PAPER, DOI="", URL="https://host.org/%ff")],
        [dict(PAPER, DOI="", URL="https://private@host.org")],
        [dict(PAPER, DOI="", URL="https://host.org/?token=private")],
        [dict(PAPER, title="/Users/private/file")],
        [],
        [{}],
    ],
)
def test_failure_preserves_both_files(bad: list, capsys: pytest.CaptureFixture) -> None:
    write([PAPER])
    assert main(LOCAL) == 0
    before = OUT.read_bytes(), LOCK.read_bytes()
    write(bad)
    assert main(LOCAL) == 1
    captured = capsys.readouterr()
    assert "private" not in captured.err + captured.out
    assert (OUT.read_bytes(), LOCK.read_bytes()) == before


def test_local_numeric_id_uses_explicit_editorial_key() -> None:
    """Keep local CSL exports with numeric IDs usable via a citation key."""
    write([dict(PAPER, id=12, **{"citation-key": "study"})])

    assert main(LOCAL) == 0
    assert json.loads(LOCK.read_bytes()) == {"local:study": "study"}
    assert json.loads(OUT.read_bytes())[0]["id"] == "study"
    assert main(BASE + ["--check"]) == 0


@pytest.mark.parametrize(
    "selection",
    [
        ["--group-id", "bad", "--collection", "ROOT0001"],
        ["--group-id", "42", "--collection", "invalid"],
        ["--group-id", "42", "--collection-path", "root//child"],
        ["--group-id", "42", "--collection-path", "/root"],
    ],
)
def test_dry_run_rejects_invalid_selection_without_io(selection: list[str]) -> None:
    assert main([*BASE, *selection, "--dry-run"]) == 1
    assert not OUT.exists() and not LOCK.exists()


def test_group_items_requires_one_selector_before_reading() -> None:
    with pytest.raises(ValueError, match="collection"):
        group_items("42", "ROOT0001", "toolbox", False)


def test_valid_dry_run_needs_no_files_or_zotero() -> None:
    assert main([*ROOT, "--dry-run"]) == 0
    assert main([*LOCAL, "--dry-run"]) == 0
    assert not OUT.exists() and not LOCK.exists()


def test_retry_after_interrupted_snapshot_write(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Keep earlier citations usable if the second replacement fails."""
    write([PAPER])
    assert main(LOCAL) == 0
    before = OUT.read_bytes()
    write([PAPER, dict(PAPER, id="second", DOI="")])
    replace = Path.replace

    def interrupt(source: Path, target: Path) -> Path:
        if target == OUT:
            raise OSError("Interrupted snapshot write")
        return replace(source, target)

    with monkeypatch.context() as context:
        context.setattr(Path, "replace", interrupt)
        assert main(LOCAL) == 1

    assert OUT.read_bytes() == before
    assert json.loads(LOCK.read_bytes()) == {
        "local:paper": "paper",
        "local:second": "second",
    }
    assert set(Path.cwd().iterdir()) == {
        p.resolve() for p in (LOCK, OUT, Path("input.json"))
    }
    assert main([*BASE, "--check"]) == 0
    assert main([*LOCAL, "--check"]) == 1
    assert main(LOCAL) == 0
    assert [r["id"] for r in json.loads(OUT.read_bytes())] == ["paper", "second"]


def test_registry_reserves_a_removed_item_key() -> None:
    """A later Zotero item cannot silently take over a removed citation."""
    original = dict(PAPER, id="groups/42/items/ITEM0001", **{"citation-key": "study"})
    write([original])
    assert main(LOCAL) == 0
    write([dict(PAPER, id="other", DOI="")])
    assert main(LOCAL) == 0
    before = OUT.read_bytes(), LOCK.read_bytes()

    write([dict(original, id="groups/42/items/ITEM0002")])
    assert main(LOCAL) == 1
    assert (OUT.read_bytes(), LOCK.read_bytes()) == before


def collection(key: str, name: str, parent: str | bool = False) -> dict:
    return {"key": key, "data": {"key": key, "parentCollection": parent, "name": name}}


TREE = [
    collection("ROOT0001", "toolbox"),
    collection("CFPDES01", "cfpdes", "ROOT0001"),
    collection("CAHN0001", "cahn-hilliard", "CFPDES01"),
]


def item(key: str, kind: str = "journalArticle", **csl: str) -> dict:
    return {
        "key": key,
        "data": {"key": key, "itemType": kind},
        "csljson": {**PAPER, **csl},
    }


def page(
    rows: list,
    version: int = 7,
    total: int | None = None,
    status: int = 200,
    **headers: str,
) -> Mock:
    response = Mock(
        status_code=status,
        links={},
        headers={
            "Total-Results": str(len(rows) if total is None else total),
            "Last-Modified-Version": str(version),
            **headers,
        },
    )
    response.json.return_value = rows
    return response


def test_recursive_selection_deduplication_and_stable_keys() -> None:
    paper = item("ITEM0001", **{"citation-key": "first"})
    other = item("ITEM0002", DOI="")
    ignored = [
        item(f"SKIP000{i}", k)
        for i, k in enumerate(("note", "annotation", "attachment"))
    ]
    replies = [
        page(TREE[:1], total=3),
        page(TREE[1:], total=3),
        page([paper]),
        page(ignored),
        page([paper], total=2),
        page([other], total=2),
    ]
    with patch("requests.get", side_effect=replies) as get:
        assert main(GROUP + ["--collection-path", "toolbox"]) == 0
        assert [c.kwargs["params"]["start"] for c in get.call_args_list] == [
            "0",
            "1",
            "0",
            "0",
            "0",
            "1",
        ]
        assert get.call_args.args[0].endswith("CAHN0001/items/top")
    assert [r["id"] for r in json.loads(OUT.read_bytes())] == ["first", "zITEM0002"]
    changed = item("ITEM0001", title="Correction", **{"citation-key": "new"})
    with patch(
        "requests.get",
        side_effect=[page([collection("ROOT0001", "new")]), page([changed])],
    ):
        assert main(ROOT) == 0
    assert json.loads(OUT.read_bytes())[0]["id"] == "first"
    assert len(json.loads(LOCK.read_bytes())) == 2
    assert main(BASE + ["--check"]) == 0


@pytest.mark.parametrize(
    "rows,reason",
    [(TREE, "Missing"), (TREE + [collection("ROOT0002", "toolbox")], "Ambiguous")],
)
def test_path_errors(rows: list, reason: str, capsys: pytest.CaptureFixture) -> None:
    with patch("requests.get", return_value=page(rows)):
        assert main(GROUP + ["--collection-path", "toolbox/unknown"]) == 1
    assert reason in capsys.readouterr().err


def test_retry_restarts_whole_library(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ZOTERO_API_KEY", "private")
    responses = [
        page([], status=403),
        page([], status=429, **{"Retry-After": "3"}),
        page(TREE, Backoff="2"),
        page([], version=8),
        page(TREE, version=8),
        page([item("ITEM0001")], version=8),
    ]
    with (
        patch("requests.get", side_effect=responses) as get,
        patch("time.sleep") as sleep,
    ):
        assert main(ROOT[:-1] + ["CAHN0001"]) == 0
        assert [c.args[0] for c in sleep.call_args_list] == [3, 2]
        assert "Zotero-API-Key" not in get.call_args_list[0].kwargs["headers"]
        assert get.call_args_list[1].kwargs["headers"]["Zotero-API-Key"] == "private"
        assert get.call_args_list[4].args[0].endswith("/collections")
    assert b"private" not in OUT.read_bytes() + LOCK.read_bytes()


@pytest.mark.parametrize(
    "responses",
    [
        [page(TREE), page([], total=1)],
        [page(TREE), page([{}])],
        [page(TREE), page([], version=9)] * 3,
        [requests.Timeout("private")] * 3,
        [page([], status=500)] * 3,
        [page(TREE), page([item("ITEM0001"), item("ITEM0002")]), page([]), page([])],
    ],
)
def test_incomplete_or_conflicting_read(
    responses: list, capsys: pytest.CaptureFixture
) -> None:
    OUT.write_bytes(b"previous")
    with patch("requests.get", side_effect=responses), patch("time.sleep"):
        assert main(ROOT) == 1
    assert OUT.read_bytes() == b"previous" and not LOCK.exists()
    assert "private" not in capsys.readouterr().err
