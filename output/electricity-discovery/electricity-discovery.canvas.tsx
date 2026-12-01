import { Callout, H1, H2, Stack, Text } from "cursor/canvas";

const sources = [
  [
    "IEA Global Energy Review 2026",
    "https://www.iea.org/reports/global-energy-review-2026/electricity-supply/",
    "Renewables and nuclear together supplied 43% of global electricity generation in 2025. Generation shares describe delivered energy over a year. Hourly electricity demand and generator output are needed to evaluate reliability during critical hours."
  ],
  [
    "IRENASTAT",
    "https://pxweb.irena.org/pxweb/en/IRENASTAT/IRENASTAT__Power%20Capacity%20and%20Generation/Region_ELECSTAT_2026_H2_PX.px/",
    "Renewable power capacity measures maximum net generating capacity. Annual generation measures electrical energy produced by a technology. Use IRENASTAT to compare renewable capacity and generation by region, year and technology."
  ],
  [
    "Ember Yearly Electricity Data",
    "https://ember-energy.org/data/yearly-electricity-data/",
    "Ember provides annual electricity generation, capacity, demand and emissions across more than 200 geographies. Compare electricity mixes and long-run changes using consistent units and country coverage."
  ],
  [
    "EIA hourly grid data",
    "https://www.eia.gov/tools/faqs/faq.php?id=100&t=1",
    "The Hourly Electric Grid Monitor reports hourly electricity generation by fuel, electricity demand and transfers between regional balancing authorities. Hourly generation and demand allow analysis of net load and timing of renewable output."
  ],
  [
    "Electricity Annual Technology Baseline",
    "https://atb.nrel.gov/electricity/2024/technologies",
    "The Annual Technology Baseline provides comparable technology cost and performance estimates. Sunlight can drive photovoltaic generation directly or provide heat for concentrating solar power. Land-based and offshore wind turbines convert wind into electricity. Hydropower turbines convert the energy of moving water into electricity. Coal and natural gas are fuel-based generation benchmarks. Uranium fission supplies heat for steam turbine generation. Batteries and pumped storage shift electricity across hours."
  ],
  [
    "DOE geothermal generation",
    "https://www.energy.gov/hgeo/geothermal/geothermal-electricity-generation",
    "Dry steam, flash steam and binary cycle are established geothermal conversion methods. Binary cycle transfers heat from geothermal fluid to a separate working fluid. Enhanced geothermal systems access heat by creating an underground reservoir. Geothermal reservoir temperature determines feasible power conversion methods."
  ],
  [
    "DOE low-temperature geothermal demonstrations",
    "https://www1.eere.energy.gov/geothermal/pdfs/lowtemp_factsheet.pdf",
    "DOE supported power generation demonstrations using co-produced hot fluids from existing wells. Organic Rankine cycle equipment converts heat from these fluids into electricity. Prior demonstrations establish precedent for the conversion method. Site-level fluid flow and temperature determine available heat."
  ],
  [
    "Federal reservoir floating PV assessment",
    "https://www.nrel.gov/docs/fy25osti/89291.pdf",
    "Floating photovoltaic systems produce electricity on reservoir surfaces. Co-location with hydropower offers potential hybrid benefits. Physical suitability depends on site conditions, including reservoir variation and water depth. Technical resource potential is an estimate of possible deployment, with project feasibility requiring local assessment."
  ],
  [
    "IEA integrating solar and wind",
    "https://www.iea.org/reports/integrating-solar-and-wind/executive-summary",
    "Variability of solar and wind generation increases the need for system flexibility. Dispatchable generation, stronger networks, storage and demand response can provide flexibility. Interconnection limits and available flexibility affect how much variable renewable generation can be delivered to demand."
  ],
  [
    "DOE solar operations and maintenance",
    "https://www.energy.gov/cmei/femp/life-cycle-photovoltaic-systems-operate-and-maintain-existing-photovoltaic-system",
    "Photovoltaic operations should include performance monitoring, preventive maintenance and pre-storm preparation. Measure equipment availability and record faults and outages. Routine inspections and maintenance support safe and efficient performance."
  ],
  [
    "EPA AgSTAR project profiles",
    "https://www.epa.gov/agstar/anaerobic-digester-project-profiles",
    "Anaerobic digestion converts organic residues into biogas. Existing livestock digester projects document real deployments and operating status. Combustion of biogas in a generator can supply electricity and recoverable heat."
  ],
  [
    "World Bank renewable resource screening",
    "https://ppp.worldbank.org/sites/default/files/2023-10/Climate%20Toolkits%20For%20Infrastructure%20PPPs%20-%20Renewables%20Sector.pdf",
    "Global Solar Atlas provides solar resource and photovoltaic output potential. Global Wind Atlas provides geographically resolved wind resource estimates. Offshore wind technical potential is screened using wind resources and water depth. Site measurements and practical constraints narrow mapped resource potential."
  ],
  [
    "USGS Water Data",
    "https://api.waterdata.usgs.gov/",
    "Measured streamflow and reservoir conditions for hydro screening."
  ],
  [
    "DOE water power datasets",
    "https://www.energy.gov/cmei/water/water-power-tools-and-datasets",
    "Hydropower asset inventories and marine resource datasets. Tidal-stream turbines and wave converters are options for suitable marine sites."
  ],
  [
    "Marine energy data tools",
    "https://www.nlr.gov/water/data-tools",
    "Marine Energy Atlas and project data for waves and tides."
  ],
  [
    "EIA-860",
    "https://www.eia.gov/electricity/data/eia860/",
    "US generator inventory and capacity."
  ],
  [
    "EIA-923",
    "https://www.eia.gov/electricity/data/eia923/",
    "US plant generation and fuel data."
  ]
];

export default function ElectricityDiscovery() {
  return (
    <Stack gap={24}>
      <Stack gap={8}>
        <H1>Electricity from natural resources</H1>
        <Text tone="secondary">Global data for comparison, with U.S. datasets for site screening and hourly analysis.</Text>
        <Text>In 2025, renewables and nuclear supplied 43% of global generation. Project decisions also depend on when a generator can deliver power. <a href={sources[0][1]}>IEA electricity supply</a></Text>
      </Stack>
      <Stack gap={8}>
        <H2>How electricity is generated today</H2>
        <Text>Solar PV converts sunlight directly. Concentrating solar power uses sunlight as heat. Wind and conventional hydropower drive turbines. Geothermal plants use dry steam, flash steam or a binary cycle. Biogas engines and biomass steam plants use organic fuels.</Text>
        <Text>Coal, natural gas and uranium provide comparison cases. Tidal and wave technologies broaden the resource search. Batteries and pumped storage shift electricity across hours. <a href={sources[4][1]}>Technology baseline</a> · <a href={sources[5][1]}>DOE geothermal</a> · <a href={sources[14][1]}>Marine energy data</a></Text>
      </Stack>
      <Stack gap={8}>
        <H2>CPU-LLM discovery results</H2>
        <Text><strong>Frontier.</strong> The expanded corpus produced three candidates. Two reached screening and both were dropped as generic. Zero survived.</Text>
        <Text><strong>Deepen.</strong> The floating solar hypothesis returned a coverage gap. The indexed publisher summaries covered the generation and dispatch terms sparsely and contained no matching evidence on the stated shortfall outcome. A full site analysis needs measured inflow, reservoir rules, hourly output and an explicit delivery target.</Text>
        <Text>Published models already explore shifting hydro output toward hours when solar output falls. The experiment below asks how much that helps at a specific reservoir. <a href="https://www.nrel.gov/docs/fy22osti/83149.pdf">NREL dispatch study</a> · <a href="https://link.springer.com/article/10.1007/s11269-024-03747-6">California reservoir model</a></Text>
      </Stack>
      <Stack gap={8}>
        <H2>First experiment to run</H2>
        <Callout title="Unverified hypothesis">
          At an existing reservoir, coordinating floating solar and hydro releases may reduce delivery shortfalls during high-demand hours. The hybrid architecture already has published precedent. The question is whether coordination helps at a particular site under its real operating constraints.
        </Callout>
        <Text>Compare hydro alone, independently dispatched solar plus hydro, and coordinated dispatch using the same installed capacities, inflows and export limits for both hybrid cases. Hold back a dry year for validation. Track shortfall hours, delivered MWh, water releases and curtailed MWh. Reject the hypothesis for the site if coordination fails to reduce shortfalls or violates water obligations. <a href={sources[7][1]}>Reservoir study</a> · <a href={sources[8][1]}>IEA grid integration</a></Text>
        <Text>A second unverified hypothesis is that operating a binary geothermal unit only when flow and temperature justify it could improve net output at variable-flow wells. Compare against continuous operation using measured heat, pump and cooling loads, and start-up penalties. Prior DOE demonstrations establish precedent for power from co-produced fluids. <a href={sources[6][1]}>DOE demonstrations</a></Text>
      </Stack>
      <Stack gap={8}>
        <H2>Operating and evaluation practices</H2>
        <Text>Use hourly load and resource profiles, dry years and extreme weather. Compare delivered energy, availability and shortfall hours alongside cost. Account for interconnection, plant consumption, maintenance outages and curtailment.</Text>
        <Text>Screen site constraints early. For hydro, include minimum releases and competing water uses. For geothermal, measure sustained temperature and flow. For solar, instrument system performance and schedule inspections and preventive maintenance. <a href={sources[8][1]}>IEA grid integration</a> · <a href={sources[9][1]}>DOE solar maintenance</a></Text>
      </Stack>
      <Stack gap={8}>
        <H2>Data and evidence directory</H2>
        {sources.map(([title, url, description]) => (
          <Text key={title}>{description} <a href={url}>{title}</a></Text>
        ))}
      </Stack>
    </Stack>
  );
}
