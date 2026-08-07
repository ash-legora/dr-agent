"""GitHub adapter: issues, pull requests, reviews, mentions, and comments.

Uses the notifications API as the attention feed — it already unifies issues,
PRs, review requests, mentions, and comments into one stream. A reply is posted
as a comment on the referenced issue/PR.

Env:
  GITHUB_TOKEN  — a token with `repo` + `notifications` scope.
"""

from __future__ import annotations

import os

from manager_agent.adapters.base import RawItem, SourceAdapter
from manager_agent.models import Item
from manager_agent.util import http_json

_API = "https://api.github.com"


class GitHubAdapter(SourceAdapter):
    source = "github"
    required_env = ("GITHUB_TOKEN",)

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "manager-inbox-agent",
        }

    def fetch(self, since_ms: int) -> list[RawItem]:
        if not self.is_configured():
            return []
        notifications = http_json(
            f"{_API}/notifications?all=false", headers=self._headers()
        )
        items: list[RawItem] = []
        for note in notifications if isinstance(notifications, list) else []:
            subject = note.get("subject", {})
            items.append(
                RawItem(
                    external_id=str(note.get("id")),
                    kind=str(subject.get("type", "notification")).lower(),
                    title=subject.get("title", "(untitled)"),
                    author=note.get("repository", {}).get("full_name", "github"),
                    url=subject.get("latest_comment_url") or subject.get("url", ""),
                    body=note.get("reason", ""),
                )
            )
        return items

    def send(self, item: Item) -> str:
        self.require_config()
        comment_url = item.url.replace("/pulls/", "/issues/") + "/comments"
        result = http_json(
            comment_url,
            method="POST",
            headers=self._headers(),
            payload={"body": item.draft},
        )
        return result.get("html_url", comment_url)
