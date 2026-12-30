"""Offline tests for know_your_corner.store."""

from know_your_corner import store


def test_find_neighborhood_exact_case_and_accents():
    alvalade = store.find_neighborhood("Alvalade")
    assert alvalade is not None
    assert alvalade.id == "alvalade"

    # Case, extra spaces, and missing accents should still match via aliases
    by_alias = store.find_neighborhood("  cidade universitaria  ")
    assert by_alias is not None
    assert by_alias.id == "alvalade"

    by_accentless = store.find_neighborhood("Sao Domingos de Benfica")
    assert by_accentless is not None
    assert by_accentless.id == "sao-domingos-de-benfica"


def test_find_neighborhood_unknown_returns_none():
    assert store.find_neighborhood("Nonexistent Place") is None


def test_find_campuses_single_multiple_and_empty():
    ims = store.find_campuses("NOVA IMS")
    assert len(ims) == 1
    assert "Campolide" in ims[0].name or "IMS" in " ".join(ims[0].schools)

    ist = store.find_campuses("IST")
    assert len(ist) >= 2

    assert store.find_campuses("   ") == []
    assert store.find_campuses("Unknown University") == []


def test_commute_known_and_unknown_pair():
    result = store.commute("arroios", "ulisboa-ist-alameda")
    assert result is not None
    assert isinstance(result["minutes"], int)
    assert result["minutes"] > 0
    assert result["source"]

    assert store.commute("fake-neighborhood", "fake-campus") is None


def test_search_tenant_law_en_pt_article_and_empty():
    deposit = store.search_tenant_law("maximum deposit")
    assert deposit[0]["id"] == "cc-1076-2"

    pt = store.search_tenant_law("recibo financas")
    assert pt[0]["id"] == "nrau-financas-receipts"

    article = store.search_tenant_law("art 1098", limit=1)
    assert len(article) == 1
    assert article[0]["id"] == "cc-1098"

    assert store.search_tenant_law("xyznonexistent") == []
    assert store.search_tenant_law("   ") == []
