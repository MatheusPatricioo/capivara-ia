from src.domain.review import ReviewVerdict


def test_the_supported_share_counts_claims_with_a_real_quote() -> None:
    verdict = ReviewVerdict(supported_claims=3, unsupported_claims=("inventado",))

    assert verdict.supported_share == 0.75


def test_a_discovery_without_factual_claims_is_fully_supported() -> None:
    assert ReviewVerdict(supported_claims=0, unsupported_claims=()).supported_share == 1.0


def test_approves_at_the_minimum_share() -> None:
    verdict = ReviewVerdict(supported_claims=3, unsupported_claims=("inventado",))

    assert verdict.approves(min_supported_share=0.75)


def test_rejects_below_the_minimum_share() -> None:
    verdict = ReviewVerdict(supported_claims=1, unsupported_claims=("inventado",))

    assert not verdict.approves(min_supported_share=0.75)
