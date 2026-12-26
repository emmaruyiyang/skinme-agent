from skinme.stores import ingredients as ing
from skinme.stores.ingredients import Product


def p(ingredients: str, **kw) -> Product:
    return Product(id=kw.get("id", 1), title=kw.get("title", "x"), brand="b", category="c", ingredients=ingredients)


def test_parse_inci_keeps_order_and_parentheses():
    got = ing.parse_inci("Water (Aqua), Glycerin, Ceramide NP*, Extract (Rose, Leaf), Glycerin")
    assert got == ["water", "glycerin", "ceramide np", "extract"]


def test_synonyms_match_label_spellings():
    assert ing.contains("water, sodium hyaluronate", "hyaluronic acid")
    assert ing.contains("water, nicotinamide", "niacinamide")
    assert not ing.contains("water, retinyl palmitate", "niacinamide")


def test_word_boundary_avoids_false_hits():
    # "alcohol" must not match "cetearyl alcohol"? It does as a word; but "sulfur" must not match "sulfate"
    assert not ing.contains("sodium lauryl sulfate", "sulfur")


def test_avoid_excludes_any_spelling():
    assert ing.excluded_by(p("water, parfum"), ["fragrance"]) == "fragrance"
    assert ing.excluded_by(p("water, glycerin"), ["fragrance"]) is None


def test_score_counts_each_ingredient():
    prod = p("water, salicylic acid, niacinamide, zinc pca")
    assert ing.score(prod, ["salicylic acid"], ["niacinamide", "zinc"]) == 20


def test_rank_drops_excluded_and_orders_by_score():
    a = p("water, salicylic acid, niacinamide", id=1, title="a")
    b = p("water, salicylic acid", id=2, title="b")
    c = p("water, salicylic acid, niacinamide, parfum", id=3, title="c")
    out = ing.rank([b, c, a], ["salicylic acid"], ["niacinamide"], ["fragrance"])
    assert [x["title"] for x in out] == ["a", "b"]


def test_similarity_rewards_shared_actives():
    orig = ing.parse_inci("Water, Glycerin, Ceramide NP, Niacinamide, Sodium Hyaluronate, Cholesterol")
    close = ing.parse_inci("Water, Ceramide AP, Niacinamide, Hyaluronic Acid, Cholesterol")
    far = ing.parse_inci("Water, Caffeine, Salicylic Acid")
    assert ing.similarity(orig, close)["score"] > 0.8
    assert ing.similarity(orig, far)["score"] < 0.2
