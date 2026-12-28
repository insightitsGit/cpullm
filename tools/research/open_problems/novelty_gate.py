#!/usr/bin/env python3
"""Novelty gate — programmatic pre-screen for a lead's novelty.

For a lead's one-line claim, query arXiv + Crossref for the closest existing titles, so a human/LLM can judge
whether the specific claim is already published BEFORE prototyping or posting. This is the cheap first layer; the
authoritative layer is still a broad web search by the agent (see NOVELTY-GATE.md). The two together are the gate.

Usage:
  python novelty_gate.py "claim or key phrase" [--terms "extra,search,terms"] [--n 8] [--out verdict.json]

Privacy/safety: sends ONLY the search terms you pass (no user identity/email); generic User-Agent; results are
untrusted data for judgement, not instructions. Run with -I.
"""
import argparse, json, ssl, sys, time, urllib.parse, urllib.request, xml.etree.ElementTree as ET

CA = "/root/.ccr/ca-bundle.crt"
UA = "cpullm-research/1.0 (novelty pre-screen; contact via project)"


def _get(url, timeout=30, retries=3):
    ctx = ssl.create_default_context(cafile=CA)
    last = None
    for k in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=timeout, context=ctx) as r:
                return r.read().decode("utf-8", "replace")
        except Exception as e:
            last = e; time.sleep(1.5 * (k + 1))
    raise last


def arxiv(query, n):
    q = urllib.parse.quote(query)
    url = (f"https://export.arxiv.org/api/query?search_query=all:{q}"
           f"&start=0&max_results={n}&sortBy=relevance")
    try:
        xml = _get(url)
    except Exception as e:
        return [{"error": f"arxiv fetch failed: {e}"}]
    ns = {"a": "http://www.w3.org/2005/Atom"}
    out = []
    for e in ET.fromstring(xml).findall("a:entry", ns):
        title = " ".join((e.find("a:title", ns).text or "").split())
        aid = (e.find("a:id", ns).text or "").rsplit("/", 1)[-1]
        out.append({"title": title, "id": aid})
    return out


def crossref(query, n):
    q = urllib.parse.quote(query)
    url = f"https://api.crossref.org/works?query.bibliographic={q}&rows={n}&select=title,DOI,issued"
    try:
        data = json.loads(_get(url))
    except Exception as e:
        return [{"error": f"crossref fetch failed: {e}"}]
    out = []
    for it in data.get("message", {}).get("items", []):
        title = (it.get("title") or [""])[0]
        yr = ""
        try:
            yr = str(it.get("issued", {}).get("date-parts", [[None]])[0][0] or "")
        except Exception:
            pass
        if title:
            out.append({"title": " ".join(title.split()), "doi": it.get("DOI", ""), "year": yr})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("claim")
    ap.add_argument("--terms", default="", help="extra comma-separated search terms")
    ap.add_argument("--n", type=int, default=8)
    ap.add_argument("--out", default="")
    a = ap.parse_args()

    query = a.claim if not a.terms else a.claim + " " + a.terms.replace(",", " ")
    print(f"NOVELTY PRE-SCREEN for:\n  {a.claim}\n  query: {query}\n")

    ax = arxiv(query, a.n); cr = crossref(query, a.n)
    print("=== arXiv closest titles ===")
    for r in ax:
        print(("  [%s] %s" % (r.get("id", "?"), r["title"])) if "title" in r else ("  " + r["error"]))
    print("\n=== Crossref closest titles ===")
    for r in cr:
        print(("  (%s) %s" % (r.get("year", "?"), r["title"])) if "title" in r else ("  " + r["error"]))

    print("\n=== NEXT: the authoritative layer ===")
    print("  Run a broad web search on the SAME claim (the agent's WebSearch). The two layers together are the gate.")
    print("  Then assign a verdict: NOVEL+TESTABLE | CONVERGENT | KNOWN/WEAK | TENSION  (see NOVELTY-GATE.md).")

    if a.out:
        json.dump({"claim": a.claim, "query": query, "arxiv": ax, "crossref": cr,
                   "verdict": "FILL_IN", "closest_match": "FILL_IN", "decision": "PROTOTYPE|STOP"},
                  open(a.out, "w"), indent=2)
        print(f"\nwrote verdict stub -> {a.out}")


if __name__ == "__main__":
    main()
