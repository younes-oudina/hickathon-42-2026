from app import diversity as d


def it(v=0.44, a=0.5, args=0.5, br=0.5, age=1.0, g=0):
    return d.Item(v, a, args, br, age, g)


def test_zone_is_one_inside_the_ellipse_and_decays_outside():
    assert d.zone_score(0.44, 0.5) == 1.0            # centre: valence 0.72 on the 0..1 scale
    assert d.zone_score(0.44, 0.74) == 1.0           # inside, near the arousal edge
    inside, near, far = d.zone_score(0.44, 0.5), d.zone_score(0.0, 0.5), d.zone_score(-0.9, 0.95)
    assert inside > near > far and far < 0.05
    assert d.zone_weight(0.0) == d.ZONE_FLOOR       # off-zone posts are down-weighted, never zeroed


def test_gate_needs_both_off_zone_and_no_cross_camp_support():
    rant = it(v=-0.9, a=0.95, br=0.1)
    assert d.gated_out(rant)
    assert not d.gated_out(it(v=-0.9, a=0.95, br=0.6))   # bridging overrides the tone zone
    assert not d.gated_out(it(br=0.1))                    # in-zone posts are never gated


def test_mmr_interleaves_opinion_camps():
    items = [it(br=0.9, g=80), it(br=0.88, g=85), it(br=0.86, g=90), it(br=0.6, g=-70), it(br=0.55, g=0)]
    pure = sorted(items, key=lambda x: -d.relevance(x))
    div = d.mmr(items, d.relevance, lambda x: x.gauge)
    assert [x.gauge for x in pure[:3]] == [80, 85, 90]
    assert {x.gauge for x in div[:3]} == {80, -70, 0}
    assert d.mmr(items, d.relevance, lambda x: x.gauge, lam=1.0) == pure   # lambda = 1 is pure relevance
    assert d.mmr([], d.relevance, lambda x: x.gauge) == []


def test_list_metrics():
    one_side = d.list_metrics([it(g=80), it(g=90), it(g=70)])
    spread = d.list_metrics([it(g=-80), it(g=-40), it(g=0), it(g=40), it(g=80)])
    assert one_side["camps_represented"] == 1 and one_side["camp_entropy"] == 0 and one_side["pour_contre_balance"] == 0
    assert spread["camps_represented"] == 5 and spread["camp_entropy"] == 1.0 and spread["pour_contre_balance"] == 1.0
    assert spread["intra_list_diversity"] > one_side["intra_list_diversity"]
