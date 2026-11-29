from tests.conftest import new_user

ADMIN = {"X-Admin-Token": "test-admin"}


def test_seeded_content(client):
    cats = [c["id"] for c in client.get("/api/categories").json()]
    assert "demogora" in cats and "philosophie" in cats
    assert len(client.get("/api/egoras?category=politique").json()) == 2
    dg = client.get("/api/demogora").json()
    a12 = dg["items"][0]["amendments"][0]
    assert dg["date"] == "2026-11-28" and 58 <= a12["split"]["pour"] <= 64
    assert len(a12["histogram"]) == 5 and a12["avg_gauge"] > 0


def test_off_zone_one_camp_post_is_not_boosted_but_still_public(client):
    feed = client.get("/api/egoras/pl-logement/feed").json()
    low = [p["author"]["pseudo"] for p in feed["not_boosted"]]
    top = [p["author"]["pseudo"] for p in feed["top"]]
    assert "Rage_Urbaine" in low and "Rage_Urbaine" not in top
    classic = client.get("/api/egoras/pl-logement/feed?mode=classic").json()
    assert classic["top"][0]["author"]["pseudo"] == "Rage_Urbaine"   # engagement feed pushes it first
    chrono = client.get("/api/egoras/pl-logement/feed?mode=chrono").json()
    assert "Rage_Urbaine" in [p["author"]["pseudo"] for p in chrono["top"]]


def test_vote_counts_are_hidden(client):
    p = client.get("/api/egoras/pl-logement/feed").json()["top"][0]
    for key in ("likes", "dislikes", "upvotes", "downvotes", "votes", "agreements", "engagement"):
        assert key not in p


def test_post_reply_vote_position_flow(client):
    h = new_user(client)
    r = client.post("/api/egoras/pl-vote16/posts", headers=h,
                    json={"text": "Tous des idiots, quelle HONTE !!!", "gauge": -90})
    assert r.status_code == 201
    post = r.json()
    assert post["mirror"]["level"] == "hot"          # soft friction, but it IS published
    assert client.get("/api/me", headers=h).json()["positions"]["pl-vote16"] == -90
    assert post["gauge"] == -90 and post["stance"] == "contre" and post["gauge_label"] == "Fortement contre"

    rep = client.post(f"/api/posts/{post['id']}/replies", headers=h, json={"text": "Pardon, je reformule : je crains que ce soit trop tôt car l'éducation civique manque."})
    assert rep.status_code == 201 and rep.json()["parent_id"] == post["id"]
    assert client.get(f"/api/posts/{post['id']}/replies").json()["top"][0]["id"] == rep.json()["id"]

    other = new_user(client)
    assert client.put(f"/api/posts/{post['id']}/agreement", headers=other, json={"agreement": 80}).json()["counts_for_bridging"] is False
    client.put("/api/egoras/pl-vote16/position", headers=other, json={"gauge": 45})
    assert client.put(f"/api/posts/{post['id']}/agreement", headers=other, json={"agreement": -60}).json()["counts_for_bridging"] is True
    assert client.get(f"/api/posts/{post['id']}", headers=other).json()["my_agreement"] == -60
    client.delete(f"/api/posts/{post['id']}/agreement", headers=other)
    assert client.get(f"/api/posts/{post['id']}", headers=other).json()["my_agreement"] is None
    assert client.put("/api/egoras/pl-vote16/position", headers=other, json={"gauge": 150}).status_code == 422


def test_bridging_moves_with_votes(client):
    author = new_user(client)
    pid = client.post("/api/egoras/ph-ia-droits/posts", headers=author,
                      json={"text": "Je propose un compromis : une personnalité juridique limitée, car il faut fixer les responsabilités.", "gauge": 30}).json()["id"]
    before = client.get(f"/api/posts/{pid}").json()["bridging"]
    for i in range(8):
        h = new_user(client)
        client.put("/api/egoras/ph-ia-droits/position", headers=h, json={"gauge": [80, -80][i % 2]})
        client.put(f"/api/posts/{pid}/agreement", headers=h, json={"agreement": 90})
    after = client.get(f"/api/posts/{pid}").json()
    assert after["bridging"] > before and after["camps"] == 2


def test_community_note_shows_only_with_cross_camp_support(client):
    pid = client.get("/api/egoras/sc-nucleaire/feed").json()["top"][0]["id"]
    writer = new_user(client)
    nid = client.post(f"/api/posts/{pid}/notes", headers=writer, json={"text": "Contexte : chiffre du GIEC, rapport AR5, médiane cycle de vie."}).json()["id"]
    raters = []
    for g in [70, 75, 80, 90]:
        h = new_user(client)
        client.put("/api/egoras/sc-nucleaire/position", headers=h, json={"gauge": g})
        client.put(f"/api/notes/{nid}/rating", headers=h, json={"helpful": True})
        raters.append(h)
    status = {n["id"]: n["status"] for n in client.get(f"/api/posts/{pid}/notes").json()}
    assert status[nid] == "needs_more_ratings"
    for g in [-70, -75, -80]:
        h = new_user(client)
        client.put("/api/egoras/sc-nucleaire/position", headers=h, json={"gauge": g})
        client.put(f"/api/notes/{nid}/rating", headers=h, json={"helpful": True})
    status = {n["id"]: n["status"] for n in client.get(f"/api/posts/{pid}/notes").json()}
    assert status[nid] == "helpful"


def test_score_endpoint_and_auth_required(client):
    s = client.post("/api/score", json={"text": "Merci, c'est une analyse utile et solide, selon le rapport."}).json()
    assert s["mirror"]["level"] == "good" and s["zone"] > 0.3
    assert client.post("/api/egoras/pl-vote16/posts", json={"text": "hello"}).status_code == 401


def test_admin_media_agenda_rescore_and_compare(client):
    assert client.post("/api/admin/media", json={"name": "Le Quotidien"}).status_code == 403
    media = client.post("/api/admin/media", headers=ADMIN, json={"name": "Le Quotidien"}).json()
    r = client.post("/api/egoras/pl-vote16/posts", headers={"Authorization": f"Bearer {media['token']}"},
                    json={"text": "Décryptage : ce que dit le texte, selon le rapport de la commission."})
    assert r.json()["author"]["is_media"] is True

    agenda = {"date": "2026-11-29", "date_label": "Dimanche", "seance": "Séance",
              "items": [{"id": "dg-x", "title": "PJL test", "amendments": [{"id": "dg-x-a1", "num": "Amendement n° 1", "article": "Article 1", "summary": "Test"}]}]}
    assert client.post("/api/admin/demogora", headers=ADMIN, json=agenda).json()["amendment_egoras"] == 1
    assert client.get("/api/demogora").json()["date"] == "2026-11-29"
    assert client.get("/api/egoras/dg-x-a1").json()["category_id"] == "demogora"

    assert client.post("/api/admin/rescore", headers=ADMIN).json()["rescored"] > 30
    cmp = client.get("/api/stats/compare?top=10").json()
    assert cmp["egoras"]["share_off_zone"] < cmp["classic"]["share_off_zone"]


def test_frontend_data_js(client):
    from sqlmodel import Session
    from app import db
    from app.frontend import build_demo_data
    with Session(db.get_engine()) as s:
        d = build_demo_data(s)
    assert {"categories", "egoras", "demogora", "posts", "ads"} <= d.keys()
    p = d["posts"][0]
    assert {"egora", "author", "valence", "arousal", "bridging", "args", "camps", "engagement", "ageH"} <= p.keys()


def test_v2_feed_shows_several_camps_and_keeps_v1_mode(client):
    feed = client.get("/api/egoras/dg-1-a12/feed").json()
    assert feed["mode"] == "egoras"
    assert all("zone" in p["tone"] for p in feed["top"])
    camps = {p["gauge_label"] for p in feed["top"][:3] if p["gauge"] is not None}
    assert len(camps) >= 2
    assert any(r.startswith("Diversité des opinions") for p in feed["top"] for r in p["why"])
    assert client.get("/api/egoras/dg-1-a12/feed?mode=bridging_v1").status_code == 422
    cmp = client.get("/api/stats/compare?top=10").json()
    assert {"classic", "egoras", "per_egora"} <= cmp.keys()
    assert cmp["egoras"]["camp_entropy"] >= cmp["classic"]["camp_entropy"]
