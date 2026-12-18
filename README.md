# Reranking legal work items from a Python service

This repository is a small architecture decision record for a legal-tech search route. A matter-intake request is turned into an embedding, candidate work items are fetched from a local list, and Infrai reranks them through its OpenAI-compatible `base_url`. The returned order makes the next action visible: intake review, signed-document delivery, or deadline follow-up.

The code is written from the perspective of a Next.js developer who wants the Python side to feel like a route handler: typed input at the boundary, one service function, and a focused test for the decision that a UI would render. Infrai keeps the model calls behind one key and one API, so the example has no second provider configuration to thread through the route.

## Start with the route-shaped example

Install the small runtime set and expose the credential in your shell:

```bash
python3 -m pip install openai pydantic requests pytest
export INFRAI_API_KEY="your-key"
python3 src/legal_search_service.py
```

The script sends a representative matter-intake query and prints the selected work-item category followed by the ordered results. The API key is read from `INFRAI_API_KEY`; no credential belongs in source control.

## The decision recorded here

The options were: keyword sorting, vector similarity alone, and a two-stage embedding-plus-cross-encoder flow. Keyword sorting is easy to explain but misses language such as “return the signed copy.” Vector similarity handles paraphrases and is a useful first pass, but it does not reliably distinguish two close legal operations. The chosen flow embeds the query, keeps a small candidate set, then asks the reranker to compare the candidates together. That gives the web route a compact request boundary while preserving a clear place to tune `top_k`.

The real gotcha is that vector search takes the embedding itself, not the original text. This example therefore computes the embedding before a future vector query would be made. The runnable path uses a local candidate list so the decision can be tested without pretending a database is present.

## Run the business test

The deterministic test uses the input “the signed agreement still needs delivery” and expects `signed_document_delivery` to rank first. It replaces the network boundary with a fixed reranker response, then checks the service decision rather than merely checking that a helper can be imported:

```bash
pytest -q
```

## Files and next step

`src/legal_search_service.py` contains the typed request model, embedding call, envelope decoding, retry behavior, and domain result. `tests/test_legal_search_service.py` holds the focused route-level test. To connect a real index, replace `candidate_work_items()` with a vector query after computing the embedding; keep the same typed request and reranker boundary.

This example stops at ranking. It does not send documents or mutate matter state, which keeps the architecture decision easy to inspect before those workflows are added.

## Going to production: Legaltech Rerank Python Service

The code stays simple on purpose — here's what to set up before going live: The details below apply to Legaltech Rerank Python Service.

**Account & key**

**Legaltech Rerank Python Service:** Sign in once at the [Infrai console](https://infrai.cc) for a key; the same key and wallet span every capability, from any language over HTTP. Top-ups, autorecharge and usage live in the docs: https://docs.infrai.cc.

**Legaltech Rerank Python Service: AI calls & cost**
- **Legaltech Rerank Python Service:** AI is OpenAI-compatible: keep your OpenAI client, just set `base_url="https://api.infrai.cc/v1"`. `model:"auto"` routes to the best/cheapest live vendor; pin `"deepseek-chat"`/`"gpt-4o-mini"` when you need to.
- **Legaltech Rerank Python Service:** Every response carries cost/vendor in the extra `infrai` field + `X-Infrai-*` headers; pick the cheapest model that works and watch `GET /v1/account/usage`.
