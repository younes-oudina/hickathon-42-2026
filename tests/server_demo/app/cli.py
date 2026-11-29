"""Command line helpers.

    python -m app.cli seed [--reset]   create tables and load the demo content
    python -m app.cli rescore          re-run the active scorer on all posts
    python -m app.cli compare [N]      print the classic vs Egoras top-N comparison
    python -m app.cli score "texte"    score one text with the active scorer
"""
import json
import sys

from sqlmodel import Session

from . import seed as seed_mod
from .db import get_engine, init_db


def main(argv=None) -> None:
    argv = list(sys.argv[1:] if argv is None else argv)
    cmd = argv[0] if argv else "help"
    engine = get_engine()
    if cmd == "seed" and "--reset" in argv:
        from . import models  # noqa: F401
        seed_mod.reset(engine)
    init_db()
    if cmd == "seed":
        with Session(engine) as s:
            if not seed_mod.is_empty(s):
                print("Database is not empty. Use --reset to wipe it first.")
                return
            print(seed_mod.seed(s))
    elif cmd == "rescore":
        from .routers.admin import rescore_all
        from .scoring import get_scorer
        with Session(engine) as s:
            print(f"Rescored {rescore_all(s)} posts with {getattr(get_scorer(), 'name', '')}")
    elif cmd == "compare":
        from .routers.admin import compare_feeds
        top = int(argv[1]) if len(argv) > 1 else 20
        with Session(engine) as s:
            print(json.dumps(compare_feeds(top=top, category=None, per_egora_top=5, session=s), indent=2, ensure_ascii=False))
    elif cmd == "score":
        from . import diversity
        from .services import score_text
        text = " ".join(argv[1:])
        v, a, args, name = score_text(text)
        print(json.dumps({"scorer": name, "valence": v, "arousal": a, "args": args, "zone": diversity.zone_score(v, a)}, indent=2))
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
