"""Pluggable source adapters. Add a new source by implementing SourceAdapter."""

from manager_agent.adapters.base import RawItem, SourceAdapter, build_item
from manager_agent.adapters.github import GitHubAdapter
from manager_agent.adapters.gmail import GmailAdapter
from manager_agent.adapters.linear import LinearAdapter
from manager_agent.adapters.slack import SlackAdapter

ADAPTERS: dict[str, type[SourceAdapter]] = {
    SlackAdapter.source: SlackAdapter,
    GmailAdapter.source: GmailAdapter,
    GitHubAdapter.source: GitHubAdapter,
    LinearAdapter.source: LinearAdapter,
}

__all__ = [
    "RawItem",
    "SourceAdapter",
    "build_item",
    "ADAPTERS",
    "SlackAdapter",
    "GmailAdapter",
    "GitHubAdapter",
    "LinearAdapter",
]
