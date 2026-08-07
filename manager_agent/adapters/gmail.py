"""Gmail adapter: unread threads in the inbox that expect a reply.

Reads unread messages via the Gmail REST API and sends replies as RFC 822
messages in the same thread. A pre-obtained OAuth access token is expected in
the environment; token refresh is out of scope for the adapter and handled by
whatever provisions the credential.

Env:
  GMAIL_ACCESS_TOKEN  — an OAuth 2.0 access token with gmail.modify scope.
"""

from __future__ import annotations

import base64
import os

from manager_agent.adapters.base import RawItem, SourceAdapter
from manager_agent.models import Item
from manager_agent.util import http_json

_API = "https://gmail.googleapis.com/gmail/v1/users/me"


class GmailAdapter(SourceAdapter):
    source = "gmail"
    required_env = ("GMAIL_ACCESS_TOKEN",)

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {os.environ['GMAIL_ACCESS_TOKEN']}",
            "User-Agent": "manager-inbox-agent",
        }

    def fetch(self, since_ms: int) -> list[RawItem]:
        if not self.is_configured():
            return []
        listing = http_json(
            f"{_API}/messages?q=is:unread+in:inbox", headers=self._headers()
        )
        items: list[RawItem] = []
        for ref in listing.get("messages", []):
            msg = http_json(
                f"{_API}/messages/{ref['id']}?format=metadata"
                "&metadataHeaders=Subject&metadataHeaders=From",
                headers=self._headers(),
            )
            headers = {
                h["name"].lower(): h["value"]
                for h in msg.get("payload", {}).get("headers", [])
            }
            items.append(
                RawItem(
                    external_id=msg.get("id", ref["id"]),
                    kind="email",
                    title=headers.get("subject", "(no subject)"),
                    author=headers.get("from", "gmail"),
                    url=f"https://mail.google.com/mail/u/0/#inbox/{ref['id']}",
                    body=msg.get("snippet", ""),
                )
            )
        return items

    def send(self, item: Item) -> str:
        self.require_config()
        raw = base64.urlsafe_b64encode(item.draft.encode("utf-8")).decode("ascii")
        result = http_json(
            f"{_API}/messages/send",
            method="POST",
            headers=self._headers(),
            payload={"raw": raw},
        )
        return result.get("id", item.external_id)
