"""Rank legal work items for a matter-intake route."""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from typing import Any, Callable, Sequence

import requests
from openai import OpenAI
from pydantic import BaseModel, Field


class MatterSearchRequest(BaseModel):
    matter_id: str = Field(min_length=1)
    query: str = Field(min_length=1)
    top_k: int = Field(default=3, ge=1, le=10)


@dataclass(frozen=True)
class RankedWorkItem:
    category: str
    title: str
    score: float


class InfraiError(RuntimeError):
    def __init__(self, code: str, details: Any, status: int) -> None:
        super().__init__(f"Infrai request rejected: {code}")
        self.code = code
        self.details = details
        self.status = status


def _decode_envelope(response: requests.Response) -> dict[str, Any]:
    try:
        envelope = response.json()
    except json.JSONDecodeError as exc:
        raise RuntimeError("Infrai returned non-JSON content") from exc
    if not envelope.get("ok"):
        error = envelope.get("error") or {}
        raise InfraiError(str(error.get("code", "REQUEST_REJECTED")), error, response.status_code)
    return envelope


def rerank_candidates(
    query: str,
    candidates: Sequence[str],
    top_k: int,
    *,
    session: requests.Session | None = None,
    sleep: Callable[[float], None] = time.sleep,
) -> list[tuple[str, float]]:
    """Call the rerank endpoint, decoding its envelope before status handling."""
    api_key = os.environ["INFRAI_API_KEY"]
    client = session or requests.Session()
    payload = {
        "query": query,
        "candidates": list(candidates),
        "top_k": top_k,
        "model": "auto",
        "vendor": "cohere",
    }
    for attempt in range(3):
        response = client.request(
            method="POST",
            url="https://api.infrai.cc/v1/ai/rerank",
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json=payload,
            timeout=20,
        )
        if response.status_code == 429 and attempt < 2:
            retry_after = response.headers.get("Retry-After")
            delay = float(retry_after) if retry_after else 2**attempt
            sleep(delay)
            continue
        envelope = _decode_envelope(response)
        if response.status_code >= 500:
            raise RuntimeError(f"Infrai service returned HTTP {response.status_code}")
        data = envelope.get("data") or {}
        results = data.get("results") or data.get("items") or []
        return [(str(item["text"]), float(item["relevance_score"])) for item in results]
    raise RuntimeError("Rerank request did not complete")


def embed_query(query: str) -> list[float]:
    """Compute the vector required by a later vector query."""
    client = OpenAI(api_key=os.environ["INFRAI_API_KEY"], base_url="https://api.infrai.cc/v1")
    result = client.embeddings.create(model="text-embedding-3-small", input=query)
    return list(result.data[0].embedding)


def candidate_work_items() -> list[dict[str, str]]:
    return [
        {"category": "matter_intake", "title": "Review new matter intake details"},
        {"category": "signed_document_delivery", "title": "Deliver the signed agreement"},
        {"category": "deadline_follow_up", "title": "Follow up on the filing deadline"},
    ]


def rank_matter_work(request: MatterSearchRequest) -> list[RankedWorkItem]:
    items = candidate_work_items()
    texts = [item["title"] for item in items]
    ranked = rerank_candidates(request.query, texts, request.top_k)
    by_title = {item["title"]: item for item in items}
    return [
        RankedWorkItem(by_title[title]["category"], title, score)
        for title, score in ranked
        if title in by_title
    ]


def main() -> None:
    request = MatterSearchRequest(
        matter_id="matter-1042",
        query="the signed agreement still needs delivery",
    )
    for item in rank_matter_work(request):
        print(f"{item.category}: {item.title} ({item.score:.3f})")


if __name__ == "__main__":
    main()

