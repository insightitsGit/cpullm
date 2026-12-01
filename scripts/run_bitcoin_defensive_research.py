"""Ingest public Bitcoin architecture notes and explore defensive controls."""
from hashlib import sha256

from cpu_llm.documents import SourceDocument
from cpu_llm.pipeline import Appliance
from run_ai_bottlenecks_regression import ROOT, save

OUT = ROOT / "docs/reviews/bitcoin-defensive-research"
SOURCES = {
    "transactions": (
        "https://developer.bitcoin.org/devguide/transactions.html",
        ("Bitcoin transaction inputs refer to previous outputs by transaction ID and output index. "
         "Outputs contain an amount in satoshis and a spending condition. Unspent outputs form the UTXO set. "
         "A wallet balance represents spendable outputs rather than an account field on the ledger.",
         "Transaction identifiers and output amounts belong to the public ledger. Wallet-side identities, "
         "labels and private keys are maintained separately. Applications should avoid including private "
         "customer metadata in public transaction data."),
    ),
    "peers": (
        "https://developer.bitcoin.org/devguide/p2p_network.html",
        ("Full nodes independently validate blocks and transactions. Peer networking distributes this data, "
         "while consensus rules determine validity. A pruned node still validates the chain while retaining less historical block data.",),
    ),
    "transport": (
        "https://github.com/bitcoin/bips/blob/master/bip-0324.mediawiki",
        ("BIP324 defines encrypted Bitcoin peer-to-peer transport. Transport encryption protects message "
         "contents against passive observation on a link. It does not remove public ledger data, conceal all "
         "connection metadata, or provide authenticated peer identity.",),
    ),
    "rpc": (
        "https://bitcoincore.org/en/doc/",
        ("Bitcoin Core exposes separate RPC interfaces for node operation and wallet operations. "
         "Applications should treat wallet access, credentials, backups and operational logs as sensitive. "
         "Use synthetic secrets when checking that redaction and access policies are enforced.",),
    ),
}


def main():
    namespace = "bitcoin_defensive_" + sha256(repr(SOURCES).encode()).hexdigest()[:10]
    with Appliance(namespace=namespace, state_dir=ROOT / ".chorusgraph") as app:
        for name, (_, paragraphs) in SOURCES.items():
            app.ingest(SourceDocument("bitcoin-defense-" + name, paragraphs))
        rows, _ = app.index.strict_source_rows()
        save(OUT / "corpus.json", {"namespace": namespace, "rows": len(rows), "sources": SOURCES,
                                   "content_type": "curated notes and clearly identified defensive guidance"})
        for route, prompt, options in (
            ("research", "Research Bitcoin transaction validation, network transport and wallet privacy controls.", {}),
            ("frontier", "Frontier: Bitcoin wallet log redaction, access isolation, and privacy protection.", {"frontier": {"screen": True, "deepen_top": 0}}),
        ):
            result = app.ask(prompt, session_id=f"bitcoin-defense-{route}", **options)
            save(OUT / f"{route}.json", result)
            print(route, result.get("answer_status"),
                  len(result.get("frontier", {}).get("hypotheses", [])), flush=True)


if __name__ == "__main__":
    main()
