"""Find CPU-LLM-generated hypotheses in the combined electricity corpus."""
import json
from pathlib import Path
import sys
from uuid import uuid4

from cpu_llm.documents import SourceDocument
from cpu_llm.pipeline import Appliance
from cpu_llm.results import hypotheses, lead_status, require_complete

ROOT = Path(__file__).resolve().parent


def save(name, reply):
    suffix = "-focused" if "--focused" in sys.argv else ""
    if "--compare" in sys.argv:
        suffix += "-comparison"
    if "--bottlenecks" in sys.argv:
        suffix += "-bottlenecks"
    if "--history" in sys.argv:
        suffix += "-history"
    if "--specs" in sys.argv:
        suffix += "-specs"
    if "--hybrids" in sys.argv:
        suffix += "-hybrids"
    if "--fields" in sys.argv:
        suffix += "-fields"
    if "--design" in sys.argv:
        suffix += "-design"
    if "--replay" in sys.argv:
        suffix += "-replay"
    (ROOT / f"{name}{suffix}.json").write_text(
        json.dumps(reply, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(name, reply.get("answer_status"), flush=True)
    return require_complete(reply, allow_partial=True)


def run_all_routes(app):
    cases = (
        ("hydropower", "hydropower turbine efficiency and net head",
         "Net head may increase electrical power through hydraulic power"),
        ("pumped-storage", "pumped storage cycle electricity losses",
         "Pumping electricity may increase recovered electricity through stored gravitational potential energy"),
        ("tides", "astronomical tides and tidal barrage operation",
         "Astronomical tides may affect tidal electricity through water level differences"),
        ("field-strength", "Earth magnetic field strength and loaded induction power",
         "Geomagnetic field strength may increase tether electrical power through motional electromotive force"),
        ("observations", "geomagnetic observatory measurements and storm induction",
         "Time-varying magnetic flux may induce conductor voltage through geoelectric fields"),
        ("tether", "electrodynamic tether electrical power and orbital drag",
         "Tether current may reduce orbital mechanical energy through electromagnetic drag"),
        ("earth-rotation", "stationary Earth rotation electricity and magnetic diffusion",
         "Magnetic diffusion may produce a measurable electromotive force through a hollow shell co-rotating with Earth"),
    )
    for label, subject, claim in cases:
        if "--observations-only" in sys.argv and label != "observations":
            continue
        session = uuid4().hex
        prefix = f"all-routes-{label}"
        frontier = save(f"{prefix}-frontier", app.ask(
            f"Frontier: {subject}.", frontier={"screen": True}, session_id=session
        ))
        candidates = hypotheses(frontier)
        if candidates:
            index = next((i for i, item in enumerate(candidates, 1)
                          if lead_status(item) == "testable"), 1)
            save(f"{prefix}-deepen-frontier", app.ask(f"Deepen idea {index}", session_id=session))
        if label == "observations":
            save(f"{prefix}-deepen-supplied", app.ask(
                "Examine this.",
                deepen={"pattern": "chain", "text": claim,
                        "anchors": ["time-varying magnetic flux", "conductor voltage"],
                        "via": ["geoelectric fields"]},
            ))
        else:
            save(f"{prefix}-deepen-supplied", app.ask(f"Check this hypothesis: {claim}."))
        save(f"{prefix}-innovation", app.ask(f"Create a new concept from {subject}.", invent=True))
        save(f"{prefix}-research", app.ask(f"Research {subject}."))


def main():
    documents = []
    collections = ("physics", "chemistry")
    if "--focused" not in sys.argv:
        collections = ("sources", "dispatch-studies", *collections)
    if "--history" in sys.argv:
        collections = (*collections, "generation-history")
    if "--specs" in sys.argv:
        collections = (*collections, "generation-specifications")
    if "--hybrids" in sys.argv:
        collections = ("hybrid-systems",) if "--focused" in sys.argv else (*collections, "hybrid-systems")
    if "--fields" in sys.argv:
        collections = (*collections, "gravity-geomagnetism")
    for collection in collections:
        rows = json.loads((ROOT / f"{collection}.json").read_text(encoding="utf-8"))
        for title, url, paragraphs in rows:
            if isinstance(paragraphs, str):
                paragraphs = [paragraphs]
            documents.append(SourceDocument(
                f"{collection} {title}",
                tuple(f"{paragraph} Publisher source: {url}" for paragraph in paragraphs),
            ))
    topics = {
        "baseline": "Frontier: salinity gradient, membrane resistance and low-grade heat for electricity generation."
    }
    if "--compare" in sys.argv:
        topics.update({
            "membranes": "Frontier: feedwater chemistry, ion transport, membrane resistance and power density in reverse electrodialysis.",
            "thermal": "Frontier: low-grade heat, thermal regeneration, salinity gradient and electricity production in reverse electrodialysis.",
            "hydro": "Frontier: floating photovoltaic generation, reservoir storage, hydropower dispatch and curtailment during dry periods.",
        })
    if "--bottlenecks" in sys.argv:
        topics = {
            "net-power": "Frontier: What intervention could increase net electrical power in natural-water reverse electrodialysis when multivalent ions increase membrane resistance and pumping consumes gross electrical output?",
            "fouling": "Frontier: What intervention could sustain net electrical power in reverse electrodialysis when membrane fouling raises hydraulic pressure drop and consumes more pumping power?",
            "heat-recovery": "Frontier: What intervention could increase net electricity per unit of low-grade heat in thermolytic reverse electrodialysis when thermal regeneration consumes heat to restore the salinity gradient?",
        }
    if "--history" in sys.argv:
        topics["scale-up"] = "Frontier: What mechanism demonstrated during electricity generation scale-up could increase net electrical output from a reverse electrodialysis pilot limited by pumping power or regeneration heat?"
    if "--specs" in sys.argv:
        topics["conditioning"] = "Frontier: What change to electrical load or DC power conditioning could increase net electrical power in reverse electrodialysis after pumping and conversion losses?"
    if "--hybrids" in sys.argv:
        topics = {
            "export": "Frontier: What hybrid power system design could reduce curtailed MWh at a shared grid connection constrained by simultaneous generation and limited export capacity?",
            "flexibility": "Frontier: What combination of fast storage and water storage could reduce shortfall hours when wind or floating solar output drops and pumping or hydro response is constrained?",
            "thermal-hybrid": "Frontier: What existing cross-technology integration mechanism could increase net electrical output when solar heat and geothermal heat are available at different times?",
        }
    if "--fields" in sys.argv:
        prior_topics = topics.copy()
        topics = {
            "induction": "Frontier: What conversion mechanism could increase loaded electrical power from geomagnetic induction when changing flux, orbital drag, or conductor motion limits power?",
            "gravity": "Frontier: What design could increase net electrical energy per tidal or gravity storage cycle when head, flow, pumping energy and generator losses constrain output?",
        }
        if "--replay" in sys.argv:
            topics = {
                "original": "Frontier: electricity generation from solar, wind, hydropower and geothermal resources, with opportunities in existing reservoirs, co-produced fluids and grid flexibility.",
                "original-science": "Frontier: salinity gradient, membrane resistance and low-grade heat for electricity generation.",
                "net-power": "Frontier: What intervention could increase net electrical power in natural-water reverse electrodialysis when multivalent ions increase membrane resistance and pumping consumes gross electrical output?",
                "fouling": "Frontier: What intervention could sustain net electrical power in reverse electrodialysis when membrane fouling raises hydraulic pressure drop and consumes more pumping power?",
                "heat-recovery": "Frontier: What intervention could increase net electricity per unit of low-grade heat in thermolytic reverse electrodialysis when thermal regeneration consumes heat to restore the salinity gradient?",
                "conditioning": "Frontier: What change to electrical load or DC power conditioning could increase net electrical power in reverse electrodialysis after pumping and conversion losses?",
                **prior_topics,
                **topics,
            }
    with Appliance(namespace=f"electricity-science-{uuid4().hex[:12]}", state_dir=ROOT / "state") as app:
        app.ingest(documents)
        if "--verify-two" in sys.argv:
            for label, (source, outcome, bridge) in {
                "solar-pumping": ("surplus renewable electricity", "later hydroelectric generation", "pumped storage"),
                "hydro-constraints": ("net head and water flow", "hydroelectric power", "hydraulic power"),
            }.items():
                save(f"verify-two-{label}", app.ask(
                    "Examine this.",
                    deepen={"pattern": "chain", "anchors": [source, outcome], "via": [bridge],
                            "text": f"{source} may increase {outcome} through {bridge}."},
                ))
            return
        if "--research-two" in sys.argv:
            for label, subject in {
                "solar-pumping": "floating photovoltaic DC output, surplus renewable electricity and pumped storage pumping",
                "hydro-constraints": "hydropower turbine capacity, hydraulic head and reservoir inflow constraints on net electricity generation",
            }.items():
                save(f"research-two-{label}", app.ask(f"Research {subject}."))
            return
        if "--all-routes" in sys.argv:
            run_all_routes(app)
            return
        if "--design" in sys.argv:
            source_rows = json.loads((ROOT / "gravity-geomagnetism.json").read_text(encoding="utf-8"))
            answer_rows = [source_rows[index] for index in (0, 1, 2, 4, 6, 10, 11, 13, 14)]
            for label, subject in {
                "gravity": "tidal power and gravity storage",
                "geomagnetism": "geomagnetic induction and electrodynamic tethers",
            }.items():
                app.ingest([
                    SourceDocument(f"Invention brief {subject}", tuple(
                        f"{title}. {' '.join(facts)} Source {url}"
                        for title, url, facts in answer_rows
                    ))
                ])
                save(f"invention-{label}", app.ask(
                    f"Create a new concept from {subject}.",
                    invent=True,
                ))
        if "--questions" in sys.argv:
            questions = {
                "hydropower": "How does falling water generate electricity in a hydroelectric plant?",
                "pumped-storage": "How does pumped storage use and recover gravitational potential energy?",
                "tides": "What causes astronomical tides?",
                "field-strength": "What is the intensity of Earth's magnetic field?",
                "observations": "What measured data does the USGS geomagnetic observatory API provide?",
                "tether": "What supplies the energy when a NASA electrodynamic tether generates electricity?",
                "earth-rotation": "What evidence supports or challenges generating electricity from Earth's rotation with a device stationary on Earth's surface?",
            }
            for label, question in questions.items():
                save(f"question-{label}", app.ask(
                    question, strict_evidence="--focused" in sys.argv
                ))
            return
        for name, topic in topics.items():
            session = uuid4().hex
            compare(app, name, topic, session)


def compare(app, label, topic, session):
    for mode, screen in (("screened", True), ("exploratory", False)):
        named_run = any(flag in sys.argv for flag in ("--compare", "--bottlenecks", "--hybrids", "--fields"))
        name = f"{label}-{mode}" if named_run else mode
        reply = save(f"frontier-science-{name}", app.ask(
            topic, frontier={"screen": screen}, session_id=session
        ))
        candidates = hypotheses(reply)
        if candidates:
            indexes = sorted(
                range(len(candidates)),
                key=lambda index: lead_status(candidates[index]) != "testable",
            )
            for index in indexes[:3]:
                name = f"{label}-{index + 1}" if named_run else str(index + 1)
                save(f"deepen-science-{name}", app.ask(
                    f"Deepen idea {index + 1}", session_id=session
                ))
            break


if __name__ == "__main__":
    main()
