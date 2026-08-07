"""Linear adapter: tickets assigned to or mentioning the manager.

Uses the Linear GraphQL API. A reply is posted as a comment on the issue.

Env:
  LINEAR_API_KEY  — a personal API key.
"""

from __future__ import annotations

import os

from manager_agent.adapters.base import RawItem, SourceAdapter
from manager_agent.models import Item
from manager_agent.util import http_json

_API = "https://api.linear.app/graphql"

_QUERY = """
query {
  viewer {
    assignedIssues(filter: {state: {type: {nin: ["completed", "canceled"]}}}) {
      nodes { id identifier title url description creator { name } }
    }
  }
}
"""


class LinearAdapter(SourceAdapter):
    source = "linear"
    required_env = ("LINEAR_API_KEY",)

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": os.environ["LINEAR_API_KEY"],
            "User-Agent": "manager-inbox-agent",
        }

    def fetch(self, since_ms: int) -> list[RawItem]:
        if not self.is_configured():
            return []
        result = http_json(
            _API, method="POST", headers=self._headers(), payload={"query": _QUERY}
        )
        nodes = (
            result.get("data", {})
            .get("viewer", {})
            .get("assignedIssues", {})
            .get("nodes", [])
        )
        return [
            RawItem(
                external_id=node["id"],
                kind="ticket",
                title=f"{node.get('identifier', '')} {node.get('title', '')}".strip(),
                author=(node.get("creator") or {}).get("name", "linear"),
                url=node.get("url", ""),
                body=node.get("description") or "",
            )
            for node in nodes
        ]

    def send(self, item: Item) -> str:
        self.require_config()
        mutation = (
            "mutation Comment($issueId: String!, $body: String!) {"
            "  commentCreate(input: {issueId: $issueId, body: $body}) {"
            "    success comment { url } } }"
        )
        result = http_json(
            _API,
            method="POST",
            headers=self._headers(),
            payload={
                "query": mutation,
                "variables": {"issueId": item.external_id, "body": item.draft},
            },
        )
        comment = result.get("data", {}).get("commentCreate", {}).get("comment", {})
        return comment.get("url", item.url)
