from app import bridging, ranking
from app.ranking import RankInput


def test_mirror_and_thermometer_use_the_tone_zone():
    assert ranking.mirror(-0.9, 0.95, 0.0, 40)["level"] == "hot"         # far from the zone
    assert ranking.mirror(0.44, 0.5, 0.8, 40)["level"] == "good"         # zone centre, argued
    assert ranking.thermometer_label(0.9) == "constructif" and ranking.thermometer_label(0.1) == "tendu"


def test_argued_disagreement_beats_rant():
    from app import diversity as d
    argued = d.Item(valence=-0.3, arousal=0.4, args=0.85, bridging=0.7, age_hours=3, gauge=-50)
    rant = d.Item(valence=-0.95, arousal=0.95, args=0.0, bridging=0.05, age_hours=0.5, gauge=90)
    assert d.relevance(argued) > d.relevance(rant)
    assert d.gated_out(rant) and not d.gated_out(argued)
    assert ranking.classic_score(RankInput(-0.95, 0.95, 0, 0.05, 0.5, 4000)) > ranking.classic_score(RankInput(-0.3, 0.4, 0.85, 0.7, 3, 40))


def test_bridging_rewards_cross_camp_approval():
    one_camp = [("pour", 1)] * 20 + [("contre", -1)] * 20
    both = [("pour", 1)] * 15 + [("contre", 1)] * 15 + [("abs", 1)] * 5
    assert bridging.bridging_from_votes(both).bridging > 0.7
    assert bridging.bridging_from_votes(one_camp).bridging < 0.3
    assert bridging.bridging_from_votes(both).camps == 3


def test_bridging_ignores_voters_without_position_and_has_prior():
    r = bridging.bridging_from_votes([(None, 1)] * 50)
    assert r.voters == 0 and r.bridging == bridging.PRIOR


def test_note_needs_several_camps():
    only_pour = [("pour", True)] * 10
    cross = [("pour", True)] * 4 + [("contre", True)] * 4
    assert bridging.note_status(only_pour).status == "needs_more_ratings"
    assert bridging.note_status(cross).status == "helpful"
    assert bridging.note_status([("pour", False)] * 3 + [("contre", False)] * 3).status == "not_helpful"


def test_lukewarm_agreement_weighs_less():
    strong = [("pour", 1.0)] * 10 + [("contre", 1.0)] * 10
    lukewarm = [("pour", 0.3)] * 10 + [("contre", 0.3)] * 10
    assert bridging.bridging_from_votes(strong).bridging > bridging.bridging_from_votes(lukewarm).bridging


def test_gauge_camps_and_stance():
    from app import gauge
    assert [gauge.camp_of(g) for g in (-100, -40, 0, 40, 100)] == gauge.CAMP_IDS
    assert gauge.stance_of(-21) == "contre" and gauge.stance_of(20) == "abs" and gauge.stance_of(21) == "pour"
    assert gauge.camp_of(None) is None and gauge.label(-70) == "Fortement contre"
