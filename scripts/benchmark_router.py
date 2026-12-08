"""
Router benchmark (Results slide): measured accuracy + latency, never hard-coded.

Datasets
  * 200-query set, 10 classes x 20 (tests/test_evaluation_200.py)
  * 100-query held-out set of unseen phrasings (tests/heldout_queries.py)
    -- reported separately because part of the 200-query set is identical to
       the router's own S-BERT samples.

Configurations
  1. Regex/keyword tier only
  2. S-BERT only (all-MiniLM-L6-v2, 384-D, nearest sample)
  3. Cascade S-BERT -> Regex           (no LLM)
  4. Cascade S-BERT -> Llama 3 -> Regex (needs Ollama running; pass --llm)

Writes docs/router_results.md. Fully offline once S-BERT is cached.
Usage:  python scripts/benchmark_router.py [--llm]
"""
import os
import sys
import time
import statistics
from collections import Counter, defaultdict
from unittest.mock import MagicMock

os.environ.setdefault("JARVIS_OFFLINE", "1")
os.environ["JARVIS_ROUTE_LOG"] = "0"
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)

import eel  # noqa: E402
for n in ["senderText", "receiverText", "DisplayMessage", "ShowHood"]:
    if not hasattr(eel, n):
        setattr(eel, n, MagicMock())

from tests.test_evaluation_200 import EVALUATION_DATASET_200  # noqa: E402
from tests.heldout_queries import HELDOUT_QUERIES, CHAT_QUERIES_DEV, CHAT_QUERIES_HELDOUT  # noqa: E402
from engine.semantic_router import get_semantic_router, class_of, INTENT_SAMPLES  # noqa: E402


def evaluate(fn, dataset):
    correct, lat, misses, tiers = 0, [], [], Counter()
    for q, gold in dataset:
        t0 = time.perf_counter()
        pred, tier = fn(q)
        lat.append((time.perf_counter() - t0) * 1000)
        tiers[tier] += 1
        if class_of(pred) == gold:
            correct += 1
        else:
            misses.append((q, gold, pred, tier))
    return {
        "acc": 100.0 * correct / len(dataset), "n": len(dataset), "correct": correct,
        "mean_ms": statistics.mean(lat), "p95_ms": sorted(lat)[int(0.95 * (len(lat) - 1))],
        "misses": misses, "tiers": tiers,
    }


def main():
    use_llm = "--llm" in sys.argv
    r = get_semantic_router()
    if use_llm and not r.llm_available():
        print("Ollama not reachable / no models: Llama 3 tier skipped.")
        use_llm = False

    def regex_only(q):
        i, s = r.route_intent_fast(q)
        return (i if s >= 0.70 else None), "regex"

    def sbert_only(q):
        return r.route_intent_via_transformer(q)[0], "sbert"

    def cascade_no_llm(q):
        res = r.route(q, use_llm=False)
        return res["intent"], res["tier"]

    def cascade_llm(q):
        res = r.route(q, use_llm=True)
        return res["intent"], res["tier"]

    configs = [("Regex / keyword only", regex_only)]
    if r.initialized:
        r.route_intent_via_transformer("warm up")
        configs.append(("S-BERT only (384-D)", sbert_only))
    configs.append(("Cascade S-BERT -> Regex" if r.initialized else "Cascade (regex only: S-BERT missing)", cascade_no_llm))
    if use_llm:
        configs.append(("Cascade S-BERT -> Llama 3 -> Regex", cascade_llm))

    samples = {s.lower() for v in INTENT_SAMPLES.values() for s in v}
    overlap = sum(q.lower() in samples for q, _ in EVALUATION_DATASET_200)

    lines = ["# Router benchmark results", "",
             f"Generated {time.strftime('%Y-%m-%d %H:%M')} on this machine. S-BERT loaded: **{r.initialized}**. "
             f"Llama 3 tier: **{'on' if use_llm else 'off'}**.", "",
             f"Note: {overlap}/200 queries in the 200-query set are identical to router S-BERT samples, "
             "so the held-out set (100 unseen phrasings) is the fairer accuracy figure.", "",
             "| Configuration | 200-query acc | Held-out acc | Chit-chat left to chatbot | Mean latency | p95 latency |",
             "|---|---|---|---|---|---|"]
    chats = CHAT_QUERIES_DEV + CHAT_QUERIES_HELDOUT
    print(f"S-BERT loaded: {r.initialized}   Llama 3 tier: {'on' if use_llm else 'off'}\n")
    detail = []
    for name, fn in configs:
        a = evaluate(fn, EVALUATION_DATASET_200)
        b = evaluate(fn, HELDOUT_QUERIES)
        lat = statistics.mean([a["mean_ms"], b["mean_ms"]])
        p95 = max(a["p95_ms"], b["p95_ms"])
        chat_ok = sum(fn(q)[0] is None for q in chats)
        print(f"{name:<38} 200-set {a['acc']:5.1f}%  held-out {b['acc']:5.1f}%  chat {chat_ok}/{len(chats)}  mean {lat:7.2f} ms  p95 {p95:7.2f} ms")
        lines.append(f"| {name} | {a['acc']:.1f}% ({a['correct']}/200) | {b['acc']:.1f}% ({b['correct']}/100) | {chat_ok}/{len(chats)} | {lat:.2f} ms | {p95:.2f} ms |")
        if name.startswith("Cascade"):
            tiers = a["tiers"] + b["tiers"]
            detail.append(f"\n**{name}: tier usage** — " + ", ".join(f"{k}: {v}" for k, v in tiers.most_common()))
            for label, res in (("200-query", a), ("held-out", b)):
                if res["misses"]:
                    detail.append(f"\nMisses on {label} set:")
                    for q, gold, pred, tier in res["misses"]:
                        detail.append(f"- `{q}` — expected {gold}, got {pred} ({tier})")
    lines += detail

    # Per-class accuracy for the main cascade on the held-out set
    main_fn = configs[-1][1]
    per = defaultdict(lambda: [0, 0])
    for q, gold in HELDOUT_QUERIES:
        per[gold][1] += 1
        per[gold][0] += class_of(main_fn(q)[0]) == gold
    lines += ["", f"### Held-out accuracy per class ({configs[-1][0]})", "", "| Class | Accuracy |", "|---|---|"]
    lines += [f"| {c} | {ok}/{n} |" for c, (ok, n) in sorted(per.items())]

    out = os.path.join(ROOT, "docs", "router_results.md")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print(f"\nWrote {out}")


if __name__ == "__main__":
    main()
