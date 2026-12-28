# AI Energy Bottlenecks V2 — Source and Query Manifest

**Manifest status:** seed list + retrieval plan. This is not yet the final 80–120-document corpus. Verify each record and populate the retained-source manifest after retrieval.

## Retrieval buckets

Run each query against the arXiv API with the category restrictions below. Target 30–40 abstracts per bucket, then deduplicate across buckets. Use a maximum of 150–180 fetched records to obtain 80–120 unique, on-topic sources.

1. **Inference energy and serving**
   ```
   (all:"large language model" OR all:LLM) AND
   (all:energy OR all:power OR all:efficiency OR all:inference OR all:throughput) AND
   (cat:cs.AI OR cat:cs.LG OR cat:cs.DC OR cat:cs.PF)
   ```
2. **Training power and distributed systems**
   ```
   (all:"large language model" OR all:LLM OR all:GPU) AND
   (all:"power capping" OR all:"power flexibility" OR all:energy OR all:throughput OR all:training) AND
   (cat:cs.LG OR cat:cs.DC OR cat:cs.PF OR cat:eess.SY)
   ```
3. **Memory and data movement**
   ```
   (all:LLM OR all:"large language model") AND
   (all:HBM OR all:"KV cache" OR all:"memory bandwidth" OR all:"high bandwidth flash" OR all:interconnect) AND
   (cat:cs.AR OR cat:cs.DC OR cat:cs.PF OR cat:cs.LG)
   ```
4. **Thermal and facility operations**
   ```
   (all:"AI datacenter" OR all:"data center" OR all:"GPU cluster") AND
   (all:cooling OR all:thermal OR all:power OR all:workload OR all:utilization) AND
   (cat:cs.DC OR cat:eess.SY OR cat:cs.PF)
   ```
5. **Grid and energy supply**
   ```
   (all:"data center" OR all:datacenter OR all:"AI cluster") AND
   (all:grid OR all:interconnection OR all:electricity OR all:"flexible load" OR all:transformer) AND
   (cat:eess.SY OR cat:eess.SP OR cat:cs.CY OR cat:cs.DC)
   ```

The arXiv API syntax must be tested before the full fetch. If a query returns too few results, broaden one term at a time while retaining category restrictions. Keep query text and retrieval date in the run manifest.

## Curated seed sources

ArXiv abstracts are the default ingest unit. The old V1 manifest already documents why arXiv abstract metadata is treated separately from paper full-text licences. Do not download or ingest full PDFs unless the exact licence permits it.

| Stratum | arXiv ID | Title | Date | Why retain |
|---|---|---|---|---|
| Inference energy | [2601.22076](https://arxiv.org/abs/2601.22076) | Where Do the Joules Go? Diagnosing Inference Energy Consumption | 2026-01 | Multi-model, multi-task H100/B200 measurements; energy, memory, utilization |
| Inference energy | [2608.28044](https://arxiv.org/abs/2608.28044) | Characterization of Request and Token Energy Costs for LLM Inference Workloads on GPU Platforms | 2026-08 | Separates request energy from token energy; batch/context/output-length interactions |
| Inference energy | [2509.20241](https://arxiv.org/abs/2509.20241) | Energy Use of AI Inference: Efficiency Pathways and Test-Time Compute | 2025-09 | Production-scale inference estimates and long-reasoning workload effects |
| Inference energy | [2607.26571](https://arxiv.org/abs/2607.26571) | From Tokens to Watt-hours: Analytical Energy Estimation for LLM Inference on Modern GPUs | 2026-07 | Explicit decomposition of compute, weights, KV writes and attention reads; model-based, not direct measurement |
| Inference energy | [2610.14389](https://arxiv.org/abs/2610.14389) | Measuring the Inference Energy Efficiency of Open-Weight LLMs across Benchmarks, Reasoning Modes, and Hardware | 2026-10 | Direct comparison of capability/energy trade-offs across models and hardware |
| Inference energy | [2605.30571](https://arxiv.org/abs/2605.30571) | Memory-Bound but Not Bandwidth-Limited: The Physical AI Inference Gap in Batch-1 LLM Decode | 2026-05 | Controlled measurements showing memory-bound does not imply peak-bandwidth-limited |
| Inference energy | [2508.06978](https://arxiv.org/abs/2508.06978) | SSD Offloading for LLM Mixture-of-Experts Weights Considered Harmful in Energy Efficiency | 2025-08 | Quantifies energy penalty of SSD offload versus HBM/DDR |
| Training power | [2609.11542](https://arxiv.org/abs/2609.11542) | Characterizing Job Power Elasticity for Power-Flexible AI Training | 2026-09 | 131 H200 runs plus validation; throughput under power reductions |
| Training/facility | [2606.25098](https://arxiv.org/abs/2606.25098) | Power-Flexible AI Data Centers: A New Paradigm for Grid-Responsive Compute | 2026-06 | Real 130 kW cluster deployment; workload orchestration and grid-responsive operation |
| Thermal/facility | [2601.08113](https://arxiv.org/abs/2601.08113) | Coordinated Cooling and Compute Management for AI Datacenters | 2026-01 | Joint GPU scheduling, DVFS and cooling control using real inference traces |
| Memory | [2609.39131](https://arxiv.org/abs/2609.39131) | Characterizing High-Bandwidth Flash for LLM Serving | 2026-09 | HBM/HBF hierarchy, energy and lifetime trade-offs under trace-driven workloads |
| Memory | [2612.17137](https://arxiv.org/abs/2612.17137) | Latency Tolerant Integration of High-Bandwidth Flash for Capacity-Intensive LLM Inference on a Single GPU | 2026-12 | Expert migration between HBF and HBM; memory capacity/bandwidth trade-off |
| Memory | [2609.25782](https://arxiv.org/abs/2609.25782) | Hot-Cold Tiering of HBM and High Bandwidth Flash for Agentic LLM Serving | 2026-09 | Bimodal KV access; power cost of placing hot KV in flash |
| Memory/serving | [2605.23389](https://arxiv.org/abs/2605.23389) | AlignedServe: Orchestrating Prefix-aware Batching to Build a High-throughput and Computing-efficient LLM Serving System | 2026-05 | Prefix-aware batching and KV movement across host/GPU memory |
| Grid/siting | [2605.14714](https://arxiv.org/abs/2605.14714) | Flexibility-Aware Framework for Efficient Planner-Initiated Siting of Data Center | 2026-05 | Grid-aware siting and flexible-load envelopes; synthetic-system model, not field deployment |

## Government, laboratory, standards, and open-journal sources

These are valuable non-arXiv sources. Add them only after recording their exact reuse terms and content mode.

| Source | URL | Evidence type | Ingest guidance |
|---|---|---|---|
| IEA, *Key Questions on Energy and AI* (2026) | https://www.iea.org/reports/key-questions-on-energy-and-ai | System-level energy outlook, supply chain and grid constraints | Metadata and report findings for research review; ingest full text only under verified terms |
| IEA, *Electricity 2026: Grids* | https://www.iea.org/reports/electricity-2026/grids | Grid capacity, upgrade options and lead times | Verify reuse terms before text ingestion |
| NLR, *Measurement of Generative AI Workload Power Profiles for Whole-Facility Data Center Infrastructure Planning* (2026) | https://www.sciencedirect.com/science/article/pii/S2666792426000594 | 0.1-second H100 workload measurements linked to facility models | Check article licence and dataset terms; prefer the public measurement dataset |
| Nature Scientific Data, *Characterization of high-resolution AI data center training workloads on single and multiple GPU nodes* (2026) | https://www.nature.com/articles/s41597-026-07496-6 | 1.8m+ telemetry samples across H100/B200 and RTX 3060 workloads | Verify article and Figshare dataset licence; retain dataset DOI and metadata |
| OECD, *Digital Economy and Society Outlook 2026: Powering AI progress* | https://www.oecd.org/ | Compute, memory, interconnect and power/thermal constraints | Locate exact chapter URL and verify terms before ingestion |
| ITU-T L.1802 (2026) | https://www.itu.int/rec/T-REC-L.1802-202607-P | Energy-saving approaches across compute, storage, network, cooling and power infrastructure | Obtain the recommendation under its official access terms; do not assume full-text redistribution rights |
| ACM SIGEnergy, *Energy Efficient or Exhaustive? Benchmarking Power Consumption of LLM Inference Engines* (2025) | https://doi.org/10.1145/3757892.3757900 | H100 inference engine power decomposition | Abstract/metadata until ACM reuse terms are checked |
| MDPI, *Scalable and Energy-Efficient AI: System-Level Profiling of NVIDIA GPU Clusters for Distributed LLM Training* (2026) | https://www.mdpi.com/2673-2688/7/7/232 | H100/B200 cluster profiling and workload-dependent energy efficiency | Verify CC BY licence on article page before full-text ingest |

## Frozen corpus snapshot

The CI run on 2026-12-28 retrieved 116 unique abstracts, found all 15 curated seed IDs, and retained 105 after the explicit title/abstract screen. The committed snapshot is:

- `fixtures/corpus.json`: exact tuple format consumed by the existing Frontier runner.
- `fixtures/manifest.json`: source metadata, query strings, curated seed IDs, screening reasons, and bucket/category counts.

The retained bucket counts are inference energy 25, training power 17, memory/data movement 25, thermal/facility 22, and grid/supply 20. The snapshot is title/abstract-only. The 11 excluded papers and their reasons are in `manifest.json`; one exclusion rule was not encountered in the capped retrieval batch.

## Exclusions and safeguards

- Do not include general AI governance or training-data supply papers unless they contain a measured or mechanistic energy/power relationship relevant to this experiment.
- Do not treat vendor TDP, FLOPs, GPU-hours, or estimated energy as interchangeable with measured facility energy.
- Mark every record as **measurement**, **simulation**, **analytical model**, **survey**, or **projection**.
- Record hardware generation, workload type, batch/concurrency, context/output length, power boundary (GPU/node/rack/facility), and cooling/PUE assumptions when available.
- Keep contradictory results. Do not average away different measurement boundaries.
- Reserve independent holdout sources outside the indexed corpus. Never leak holdout titles/abstracts into the query corpus.
