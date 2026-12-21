"""Run original authored 3-case control against a checked-out historical engine.

Public corpus bytes are pinned by the existing probe. The 24-case archived
decisions are not input to this control. Never fabricate absent reviewed data.
"""
import argparse
import hashlib
import importlib.util
import json
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--prepare-only",action="store_true")
    args=parser.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    spec=importlib.util.spec_from_file_location("archive_fetch",ROOT/"probe-foundation-24.py")
    archive=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(archive)
    for name,digest in archive.FILES.items():
        archive.fetch(name,digest,args.out)
        target=args.out/("conditionalqa-"+name)
        if target.exists() and archive.blob_sha(target.read_bytes())!=digest:
            raise ValueError("existing corpus file differs from original public hash")
        if not target.exists():
            shutil.copyfile(args.out/name,target)
    if args.prepare_only:
        print("HISTORICAL_PUBLIC_DATA_READY="+json.dumps(archive.FILES),flush=True)
        return
    import cpu_llm
    import reviewed_rule_control as control
    from cpu_llm.documents import SourceDocument,chunks_for
    from native_policy_probe import blocks
    from run_conditionalqa import text_line
    # Validate reviewed source clauses against the original engine's chunker
    # before running the unchanged control. Do not generate new predicates.
    qs={q["id"]:q for q in json.loads((args.out/"conditionalqa-dev.json").read_text())}
    docs={d["url"]:d["contents"] for d in json.loads((args.out/"conditionalqa-documents.json").read_text())}
    references={}
    for cid,_,_,_,line_ids,_,_ in control.REVIEWED:
        lines=docs[qs[cid]["url"]]
        rows=list(chunks_for(SourceDocument("reviewed-control",tuple(blocks(lines)))))
        references[cid]=[]
        for n in line_ids:
            quote=text_line(lines[n-1])
            matches=[(doc,text) for doc,text in rows if quote and quote in text]
            if not matches:
                raise ValueError(f"reviewed source not in original chunk layout: {cid}:{n}")
            doc,text=matches[0]
            references[cid].append(dict(line=n,document_id=doc,
                source_sha256=hashlib.sha256(text.encode()).hexdigest(),start=text.index(quote),end=text.index(quote)+len(quote)))
    control.ROOT=args.out
    control.main()
    cases=json.loads((args.out/"reviewed-rule-control-results.json").read_text())
    result=dict(protocol="original-three-reviewed-predicate-controls-not-24-replay",
        checkout=subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip(),
        engine_module=str(Path(cpu_llm.__file__).resolve()),public_blob_hashes=archive.FILES,
        source_refs=references,cases=len(cases),exact=sum(c["outcome"]==c["expected"] for c in cases),
        full_reviewed_replay_executed=False)
    (args.out/"receipt.json").write_text(json.dumps(result,indent=2)+"\n")
    print("HISTORICAL_REVIEWED_CONTROL_SUMMARY="+json.dumps(result),flush=True)
    assert result["exact"]==result["cases"]==3

if __name__=="__main__":
    main()
