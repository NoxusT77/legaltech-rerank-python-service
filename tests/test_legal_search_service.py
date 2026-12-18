from src.legal_search_service import MatterSearchRequest, rank_matter_work


def test_signed_document_delivery_wins_for_signed_agreement_query(monkeypatch):
    def fixed_rerank(query, candidates, top_k):
        assert query == "the signed agreement still needs delivery"
        assert top_k == 3
        return [
            ("Deliver the signed agreement", 0.98),
            ("Review new matter intake details", 0.31),
            ("Follow up on the filing deadline", 0.22),
        ]

    monkeypatch.setattr("src.legal_search_service.rerank_candidates", fixed_rerank)
    result = rank_matter_work(
        MatterSearchRequest(
            matter_id="matter-1042",
            query="the signed agreement still needs delivery",
        )
    )

    assert result[0].category == "signed_document_delivery"
    assert result[0].title == "Deliver the signed agreement"
