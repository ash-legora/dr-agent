import pytest

from manager_agent.adapters.base import RawItem, build_item
from manager_agent.models import ItemState
from manager_agent.store import (
    JsonStore,
    SqliteStore,
    TransitionError,
    open_store,
)


def _raw(external_id="1", title="Need your input", body="please review"):
    return RawItem(
        external_id=external_id,
        kind="issue",
        title=title,
        author="octocat",
        url="https://api.github.com/repos/x/y/issues/1",
        body=body,
    )


@pytest.fixture(params=["sqlite", "json"])
def store(request, tmp_path):
    if request.param == "sqlite":
        return SqliteStore(tmp_path / "t.db")
    return JsonStore(tmp_path / "t.json")


def test_open_store_rejects_unknown_kind(tmp_path):
    with pytest.raises(ValueError):
        open_store("postgres", tmp_path / "x")


def test_happy_path_transitions_to_sent_then_done(store):
    item = build_item("github", _raw())
    store.put(item)
    fp = item.fingerprint

    store.transition(fp, ItemState.DRAFTED)  # via needs-response start
    store.attach_draft(fp, "Thanks — taking a look now.")
    assert store.get(fp).draft

    store.transition(fp, ItemState.AWAITING_REVIEW)
    store.approve(fp, "alex")
    approved = store.get(fp)
    assert approved.state == ItemState.APPROVED
    assert approved.is_approved()

    store.transition(fp, ItemState.SENT)
    store.transition(fp, ItemState.DONE)
    assert store.get(fp).state == ItemState.DONE


def test_illegal_transition_is_rejected(store):
    item = build_item("github", _raw())
    store.put(item)
    with pytest.raises(TransitionError):
        store.transition(item.fingerprint, ItemState.SENT)


def test_cannot_approve_without_draft(store):
    item = build_item("github", _raw())
    store.put(item)
    store.transition(item.fingerprint, ItemState.DRAFTED)
    store.transition(item.fingerprint, ItemState.AWAITING_REVIEW)
    with pytest.raises(TransitionError):
        store.approve(item.fingerprint, "alex")


def test_approve_requires_named_approver(store):
    item = build_item("github", _raw())
    store.put(item)
    store.attach_draft(item.fingerprint, "hi")
    store.transition(item.fingerprint, ItemState.AWAITING_REVIEW)
    with pytest.raises(TransitionError):
        store.approve(item.fingerprint, "   ")


def test_done_is_terminal(store):
    item = build_item("github", _raw())
    store.put(item)
    store.transition(item.fingerprint, ItemState.DONE)
    with pytest.raises(TransitionError):
        store.transition(item.fingerprint, ItemState.NEEDS_RESPONSE)
