"""Slack adapter: mentions and direct messages the manager should answer.

Reads unread mentions from the Slack Web API and replies in-thread. A reply is
posted with `chat.postMessage` using the item's external id, which encodes
`channel:thread_ts`.

Env:
  SLACK_BOT_TOKEN  — a bot token (xoxb-...) with the relevant read/write scopes.
"""

from __future__ import annotations

import os

from manager_agent.adapters.base import RawItem, SourceAdapter
from manager_agent.models import Item
from manager_agent.util import http_json

_API = "https://slack.com/api"


class SlackAdapter(SourceAdapter):
    source = "slack"
    required_env = ("SLACK_BOT_TOKEN",)

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {os.environ['SLACK_BOT_TOKEN']}",
            "User-Agent": "manager-inbox-agent",
        }

    def fetch(self, since_ms: int) -> list[RawItem]:
        if not self.is_configured():
            return []
        oldest = f"{since_ms / 1000:.6f}"
        result = http_json(
            f"{_API}/search.messages?query=is:unread&oldest={oldest}",
            headers=self._headers(),
        )
        matches = result.get("messages", {}).get("matches", [])
        items: list[RawItem] = []
        for msg in matches:
            channel = msg.get("channel", {}).get("id", "")
            ts = msg.get("ts", "")
            items.append(
                RawItem(
                    external_id=f"{channel}:{ts}",
                    kind="message",
                    title=msg.get("text", "")[:120],
                    author=msg.get("username", "slack"),
                    url=msg.get("permalink", ""),
                    body=msg.get("text", ""),
                )
            )
        return items

    def send(self, item: Item) -> str:
        self.require_config()
        channel, _, thread_ts = item.external_id.partition(":")
        result = http_json(
            f"{_API}/chat.postMessage",
            method="POST",
            headers=self._headers(),
            payload={"channel": channel, "thread_ts": thread_ts, "text": item.draft},
        )
        return result.get("ts", item.external_id)
