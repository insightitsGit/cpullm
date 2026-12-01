"""Explore technical scenarios for Bitcoin with separate Frontier and Deepen calls."""
import argparse
from hashlib import sha256
import json
import os
import sys

from cpu_llm.documents import SourceDocument, chunks_for
from cpu_llm.pipeline import Appliance
from run_bitcoin_defensive_research import SOURCES
from run_ai_bottlenecks_regression import ROOT, save

OUT = ROOT / "docs/reviews/bitcoin-technical-futures"
NOTES = {
    **SOURCES,
    "lightning": ("https://lightning.network/lightning-network-paper.pdf", (
        "Lightning payment channels allow repeated transfers off the Bitcoin blockchain. Opening and settling channels can require Bitcoin block space.",
        "Payment channels can reduce the number of on-chain transactions per payment. The benefit depends on how many transfers share the on-chain cost of establishing and settling a channel.",
        "Lightning participants commit funds to channels. Payment feasibility depends on usable channel balances along a route, so off-chain payment scaling introduces liquidity management.",
    )),
    "segwit": ("https://github.com/bitcoin/bips/blob/master/bip-0141.mediawiki", (
        "Segregated Witness assigns different weight to witness and non-witness bytes. Bitcoin limits total block weight, so transaction construction affects how much block space each payment consumes.",
        "Segregated Witness changes transaction identifier construction to exclude witness data. Removing third-party witness malleability simplifies unconfirmed transaction chains used by payment channels.",
    )),
    "filters": ("https://github.com/bitcoin/bips/blob/master/bip-0157.mediawiki", (
        "Compact block filters let lightweight Bitcoin clients match wallet interests locally. The client downloads relevant blocks after matching compact filters instead of submitting a wallet-specific filter to peers.",
        "Compact block filters trade bandwidth and local processing for improved query privacy relative to server-side wallet filtering. False positives can require extra block downloads.",
        "A lightweight wallet can use compact block filters without locally validating the complete blockchain. Full nodes independently enforce consensus rules, whereas light-client synchronization offers a different security model.",
    )),
}

TRACKS = {
    "scaling": ("Lightning payment channels, block space, and channel liquidity",
                "Lightning payment channels may reduce on-chain block space per payment through repeated off-chain transfers."),
    "privacy": ("compact block filters, wallet query privacy, and synchronization bandwidth",
                "Compact block filters may improve wallet query privacy through local matching."),
    "nodes": ("Bitcoin full node participation, pruning, and historical block serving",
              "Pruning may reduce full node storage requirements through discarding historical blocks."),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prompt", nargs="?", help="Ask one question and print the answer")
    parser.add_argument("--json", action="store_true", help="Print the full receipt for a single prompt")
    parser.add_argument("--unscreened", action="store_true", help="Disable Frontier's optional screening")
    args = parser.parse_args()
    is_frontier = bool(args.prompt and args.prompt.strip().lower().startswith("frontier:"))
    if args.unscreened and not is_frontier:
        parser.error("--unscreened requires a prompt starting with Frontier:")
    if args.json and args.prompt is None:
        parser.error("--json requires a prompt")
    os.environ.setdefault("VECTORPRISM_PG_DSN", "postgresql://postgres@127.0.0.1:55479/postgres")
    parser_dir = ROOT / "build/cpu-llm-parser"
    if parser_dir.is_dir():
        sys.path.append(str(parser_dir))
        os.environ.setdefault("FRONTIER_PARSER", "en_core_web_lg")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    namespace = "bitcoin_futures_" + sha256(repr(NOTES).encode()).hexdigest()[:10]
    with Appliance(namespace=namespace, state_dir=ROOT / ".chorusgraph") as app:
        rows, _ = app.index.strict_source_rows()
        existing = {row["document_id"]: row["chunk_text"] for row in rows}
        for name, (_, passages) in NOTES.items():
            document = SourceDocument("bitcoin-future-" + name, passages)
            if any(existing.get(chunk_id) != text for chunk_id, text in chunks_for(document)):
                app.ingest(document)
        rows, _ = app.index.strict_source_rows()
        save(OUT / "corpus.json", dict(namespace=namespace, rows=len(rows), sources=NOTES,
                                       content_type="curated source paraphrases and defensive guidance"))
        if args.prompt is not None:
            options = ({"frontier": {"screen": not args.unscreened, "deepen_top": 0}}
                       if is_frontier else {})
            result = app.ask(args.prompt, **options)
            reply = result.get("reply") or {}
            if args.json:
                print(json.dumps(result, ensure_ascii=False, indent=2))
            else:
                print(reply.get("text") or result.get("answer") or result.get("answer_status"))
            return
        research = app.ask("Research Bitcoin scaling with Lightning payment channels, compact block filters, and full node storage.",
                           session_id="bitcoin-future-research")
        save(OUT / "research.json", research)
        for track, (topic, fallback) in TRACKS.items():
            session = "bitcoin-future-" + track
            frontier = app.ask(f"Frontier: {topic}.", frontier={"screen": True, "deepen_top": 0},
                               session_id=session)
            save(OUT / f"{track}-frontier.json", frontier)
            candidates = frontier.get("frontier", {}).get("hypotheses", [])
            for rank, hypothesis in enumerate(candidates[:2] or [fallback], 1):
                label = str(rank) if candidates else "explicit"
                review = app.ask("Check this hypothesis.", deepen={"hypothesis": hypothesis, "novelty": True},
                                 session_id=session)
                save(OUT / f"{track}-deepen-{label}.json", review)
                print(track, len(candidates), label, review.get("deepen", {}).get("lead_status"), flush=True)


if __name__ == "__main__":
    main()


