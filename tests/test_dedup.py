import pytest

from manager_agent.adapters.base import RawItem, build_item
from manager_agent.dedup import content_hash, fingerprint
from manager_agent.models import ItemState
from manager_agent.store import JsonStore, SqliteStore


def _raw(external_id="1", title="t", body="b"):
    return RawItem(
        external_id=external_id,
        kind="issue",
        title=title,
        author="octocat",
        url="https://example.com/1",
        body=body,
    )


@pytest.fixture(params=["sqlite", "json"])
def store(request, tmp_path):
    if request.param == "sqlite":
        return SqliteStore(tmp_path / "t.db")
    return JsonStore(tmp_path / "t.json")


def test_fingerprint_is_stable_and_source_scoped():
    assert fingerprint("github", "1") == "github:1"
    assert fingerprint("github", "1") != fingerprint("linear", "1")


def test_content_hash_changes_with_content():
    assert content_hash("a", "b") == content_hash("a", "b")
    assert content_hash("a", "b") != content_hash("a", "c")


def test_same_item_seen_twice_is_not_duplicated(store):
    first, is_new_1 = store.upsert_observed(build_item("github", _raw()))
    second, is_new_2 = store.upsert_observed(build_item("github", _raw()))
    assert is_new_1 is True
    assert is_new_2 is False
    assert len(store.list()) == 1
    assert second.last_seen_ms >= first.last_seen_ms


def test_resolved_item_reopens_only_on_new_activity(store):
    item = build_item("github", _raw(body="original"))
    store.upsert_observed(item)
    store.transition(item.fingerprint, ItemState.DONE)

    # Same content re-observed: stays done.
    store.upsert_observed(build_item("github", _raw(body="original")))
    assert store.get(item.fingerprint).state == ItemState.DONE

    # New content (a fresh comment): re-opens for a response.
    store.upsert_observed(build_item("github", _raw(body="new comment")))
    reopened = store.get(item.fingerprint)
    assert reopened.state == ItemState.NEEDS_RESPONSE
    assert reopened.draft == ""
    assert len(store.list()) == 1
