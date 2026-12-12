# Smart 5G Network Resource Management System

## Complete Project Blueprint, Software Architecture, Agentic AI Design, and Human-Centered UI/UX Specification

**Project type:** Software-only graduation project\
**Deployment target:** Streamlit Community Cloud --- Free Plan\
**AI provider:** Groq API\
**Execution environment:** Python application with an in-process 5G
network simulator\
**Hardware requirement:** None\
**Real network requirement:** None\
**Document purpose:** A complete implementation guide and product
specification for the development team.

------------------------------------------------------------------------

# 1. Executive Summary

The **Smart 5G Network Resource Management System (S5G-RMS)** is a
software platform that simulates selected 5G network resource-management
scenarios and uses machine learning, mathematical optimization, and
Agentic AI to analyze network conditions and recommend or execute
resource-allocation decisions inside the simulator.

The platform focuses on three major 5G service categories:

-   **eMBB (Enhanced Mobile Broadband):** services requiring high data
    rates, such as high-resolution video streaming and high-speed
    internet.
-   **URLLC (Ultra-Reliable Low-Latency Communications):** services
    requiring very low latency and high reliability, such as industrial
    control and time-critical communications.
-   **mMTC (Massive Machine-Type Communications):** scenarios involving
    large numbers of connected IoT devices, often with modest individual
    traffic requirements.

These service categories have different Quality of Service (QoS) needs.
The platform models those differences and investigates how a limited
pool of simulated radio resources can be allocated while respecting
service constraints.

The system is not a real 5G network controller. It does not connect to
mobile operators, base stations, radio equipment, 5G Core
infrastructure, or physical IoT devices. All network conditions,
traffic, cells, slices, and resource-allocation actions exist within a
Python-based simulation environment.

An Agentic AI layer powered by the Groq API coordinates specialized
software agents. The agents inspect structured simulator data, request
predictions, invoke deterministic optimization tools, validate proposed
allocations, and explain the resulting decisions in understandable
language. The LLM is used for orchestration and explanation; it must not
replace mathematical validation or directly invent resource values.

The final product is a polished, interactive Streamlit application that
allows a user to configure a simulated network, create traffic
scenarios, observe congestion, run AI-assisted resource management,
compare baseline and optimized outcomes, and export experiment reports.

## 1.1 Product Vision

Build an accessible, explainable, and experimentally useful 5G
resource-management laboratory that demonstrates how predictive
analytics, optimization, and coordinated AI agents can improve resource
allocation in a simulated network.

## 1.2 Core Value Proposition

The application should answer five practical questions:

1.  What is happening in the simulated network right now?
2.  Which cells or network slices are approaching congestion or
    violating service targets?
3.  What traffic or resource demand is expected in the next simulation
    interval?
4.  How should the available resources be allocated while respecting QoS
    and SLA constraints?
5.  Did the proposed allocation actually improve the simulated network,
    and what trade-offs were introduced?

------------------------------------------------------------------------

# 2. Project Scope and Boundaries

## 2.1 Included in Scope

The project will include:

-   A configurable Python-based 5G-inspired network simulation.
-   Simulated cells, users/devices, traffic flows, and network slices.
-   Resource modeling, including a simplified Physical Resource Block
    (PRB) budget and bandwidth capacity.
-   Traffic generation using deterministic, stochastic, and
    user-configured scenarios.
-   Network KPI calculation.
-   Traffic-demand prediction using machine learning.
-   Congestion and anomaly detection.
-   Constraint-aware resource allocation using mathematical
    optimization.
-   Multi-agent orchestration using the Groq API.
-   A deterministic validation layer for all proposed allocations.
-   A human-centered Streamlit dashboard.
-   Scenario comparison, experiment history within the active session,
    and report export.
-   Demo scenarios that work without external datasets or hardware.
-   Optional CSV upload for compatible historical or synthetic data.

## 2.2 Explicitly Out of Scope

The project will not:

-   Connect to a real 5G radio access network (RAN).
-   Control physical base stations, antennas, routers, or mobile
    devices.
-   Deploy or operate a real 5G Core.
-   Require SDR hardware, SIM cards, IoT boards, or network test
    equipment.
-   Require Docker, Kubernetes, a private server, or a continuously
    running backend.
-   Claim that simulated KPIs are equivalent to measurements from a
    commercial 5G network.
-   Claim standards compliance or production-grade telecom performance.
-   Allow an LLM to execute arbitrary Python, shell commands, or
    unrestricted code.
-   Depend on a paid database or paid hosting service.

## 2.3 Simulation Disclaimer

All network metrics and outcomes are generated or calculated by the
application's simulator. The simulator is an educational and
experimental abstraction inspired by 5G resource-management concepts. It
is not a complete 3GPP-compliant physical-layer or end-to-end network
simulator.

This distinction must be visible in the application, especially in the
About page and exported reports.

------------------------------------------------------------------------

# 3. Goals and Success Criteria

## 3.1 Functional Goals

The system should:

1.  Let users create and configure a virtual 5G network.
2.  Represent eMBB, URLLC, and mMTC slices with distinct QoS
    requirements.
3.  Generate or import traffic-demand data.
4.  Monitor simulated network KPIs.
5.  Predict near-future demand.
6.  Detect congestion and potential SLA violations.
7.  Calculate feasible resource allocations.
8.  Coordinate the analysis through specialized agents.
9.  Validate every allocation before applying it to the simulator.
10. Compare static, rule-based, and optimized allocation strategies.
11. Explain decisions and trade-offs in plain English.
12. Export reproducible experiment results.

## 3.2 Quality Goals

-   **Reliability:** core simulation and optimization must work even if
    Groq is unavailable.
-   **Transparency:** show the data, constraints, and reasoning behind
    every allocation.
-   **Safety:** the AI layer can only invoke approved tools with
    validated arguments.
-   **Usability:** users should be able to run a meaningful demo without
    reading technical documentation.
-   **Reproducibility:** allow a random seed and preserve scenario
    parameters in exported results.
-   **Deployability:** remain compatible with Streamlit Community Cloud
    Free Plan limitations.
-   **Performance:** keep datasets, models, and computations small
    enough for a shared cloud application.

## 3.3 Suggested Evaluation Metrics

The project should evaluate strategies using a consistent set of
metrics:

  -----------------------------------------------------------------------
  Metric                  Meaning                 Desired direction
  ----------------------- ----------------------- -----------------------
  Average latency         Mean simulated          Lower
                          packet/service delay    

  95th-percentile latency Tail latency            Lower
                          experienced by          
                          higher-delay flows      

  Throughput              Successfully served     Higher
                          traffic per unit time   

  Packet loss rate        Fraction of packets not Lower
                          served within the model 

  PRB utilization         Used PRBs divided by    Balanced, not simply
                          available PRBs          maximized

  SLA violation rate      Share of evaluated      Lower
                          services that violate   
                          their targets           

  Unserved demand         Traffic demand not      Lower
                          accommodated            

  Resource efficiency     Useful served traffic   Higher
                          relative to allocated   
                          resources               

  Jain's fairness index   Fairness of service     Higher
                          allocation across       
                          comparable entities     

  Energy proxy            Modeled energy cost of  Lower, subject to QoS
                          active resource usage   
  -----------------------------------------------------------------------

Do not optimize one metric in isolation. For example, maximizing
utilization can increase latency and SLA violations. The optimization
objective must make trade-offs explicit.

------------------------------------------------------------------------

# 4. Users and Human-Centered Product Design

## 4.1 Primary Users

### Student / Project Demonstrator

Needs a clear way to demonstrate the system, run scenarios, and explain
the AI workflow.

### Network Engineering Learner

Needs to understand how slices, resource limits, traffic demand, and QoS
constraints interact.

### Research-Oriented User

Needs repeatable experiments, strategy comparisons, exportable metrics,
and transparent assumptions.

## 4.2 UX Principles

The interface must feel like a carefully designed engineering product,
not a collection of default Streamlit widgets.

1.  **Clarity before density:** show the most important network
    condition first. Put advanced details behind expandable sections.
2.  **Human-readable language:** explain PRBs, SLA violations, and
    allocation trade-offs with short definitions and contextual help.
3.  **Progressive disclosure:** beginners see a guided workflow;
    advanced users can open detailed configuration and experiment
    settings.
4.  **Visible system status:** distinguish simulated data, prediction
    output, AI-generated explanation, validated allocation, and applied
    simulation results.
5.  **Explain before action:** show the proposed allocation and its
    expected impact before the user applies it.
6.  **User control:** provide Run, Pause, Reset, Apply, and Compare
    controls with clear outcomes.
7.  **Trust through evidence:** show the inputs, constraints, validation
    result, and before/after KPIs behind each decision.
8.  **Accessible visual design:** readable typography, strong contrast,
    meaningful labels, and no reliance on color alone.
9.  **Consistent interaction:** use the same patterns for filters,
    cards, charts, status indicators, and confirmations.
10. **Useful empty states:** explain what the user can do next instead
    of showing blank charts.

## 4.3 Visual Direction

Use a modern network-operations product aesthetic with a calm,
human-centered visual hierarchy.

**Recommended visual language:**

-   Warm off-white or very light neutral background for the main
    workspace.
-   Deep navy or charcoal for navigation and strong headings.
-   Teal or blue as the primary action color.
-   Muted green for healthy states.
-   Amber for warnings.
-   Red only for critical issues.
-   Soft borders, restrained shadows, rounded cards, and generous
    spacing.
-   Clear chart grids and limited decoration.
-   Consistent icon style.
-   Avoid excessive gradients, neon colors, glassmorphism, and dense
    sci-fi styling.

**Typography:**

-   Use a clean sans-serif typeface.
-   Use clear heading levels and comfortable body text.
-   Use tabular numerals for KPI values where possible.
-   Avoid very small labels and long all-caps headings.

**Layout:**

-   A compact left navigation area.
-   A clear page title and one-sentence explanation at the top of each
    page.
-   A main content area with responsive columns.
-   KPI cards at the top of overview pages.
-   Charts and detailed tables below the KPIs.
-   Contextual help for telecom terminology.

## 4.4 UX Writing Examples

Prefer: - "The URLLC slice is approaching its latency target." - "The
optimizer reserved 18 PRBs to protect the URLLC minimum requirement." -
"The proposed allocation is feasible." - "Apply this allocation to the
simulation?"

Avoid: - "AI magic detected." - "Network fixed." - "Guaranteed zero
latency." - "Real-time 5G optimization" when the application is only
simulating a network.

------------------------------------------------------------------------

# 5. Functional Modules

## Module 1 --- Home and Network Overview

**Purpose:** Give users an immediate understanding of the simulated
network.

### Main elements

-   Network status summary.
-   Number of simulated cells.
-   Number of simulated devices.
-   Total available PRBs.
-   Overall PRB utilization.
-   Aggregate throughput.
-   Average and 95th-percentile latency.
-   Current congestion alerts.
-   Slice-level status cards.
-   Recent simulation events.
-   Quick actions: Load Demo Scenario, Configure Network, Run
    Simulation.

### Interactions

-   Select a scenario.
-   Change the simulation interval.
-   Filter by cell or slice.
-   Navigate to the relevant detailed page from an alert or KPI card.

### Empty state

If no simulation has been run, show a short explanation and a prominent
"Load Demo Scenario" action.

## Module 2 --- Network Configuration

**Purpose:** Let users define the virtual network before running an
experiment.

### Configurable parameters

-   Number of cells.
-   Cell identifiers and labels.
-   Total PRB budget per cell.
-   Available bandwidth.
-   Maximum modeled capacity.
-   Number of devices per slice.
-   Traffic intensity.
-   Simulation duration.
-   Simulation interval.
-   Random seed.
-   Initial resource-allocation strategy.

### Validation

-   All resource budgets must be positive.
-   Slice minimum allocations must not exceed the total resource budget.
-   Device counts must be non-negative integers.
-   Simulation duration must be within an application-defined safe
    range.
-   Invalid configurations must produce actionable error messages.

Provide preset configurations: - Small Network --- suitable for a quick
demonstration. - Urban High-Demand --- multiple cells with heavy and
uneven traffic. - IoT-Dense --- many mMTC devices. - Critical Services
--- increased URLLC demand. - Mixed Traffic --- all three slices with
changing demand.

## Module 3 --- Network Slicing Management

**Purpose:** Display and manage the three modeled service categories.

### Slice attributes

Each slice should have:

-   Slice ID.
-   Slice type.
-   Description.
-   Number of connected simulated devices.
-   Current traffic demand.
-   Allocated PRBs.
-   Minimum and maximum resource constraints.
-   Target latency.
-   Minimum throughput target.
-   Priority or weight.
-   Current SLA status.

### Slice behavior

-   eMBB should emphasize throughput and bandwidth.
-   URLLC should emphasize latency and reliability proxies.
-   mMTC should emphasize device scale and efficient resource use.

The application must clearly label these as simplified modeled service
profiles, not universal values for every real deployment.

## Module 4 --- Traffic Generation and Import

**Purpose:** Create realistic-enough demand variation for controlled
experiments.

### Built-in traffic patterns

-   Constant demand.
-   Daily or periodic demand cycle.
-   Sudden traffic spike.
-   Gradual traffic growth.
-   Random burst traffic.
-   Cell hotspot.
-   Slice-specific overload.
-   Mixed traffic with different patterns per slice.

### Data sources

1.  Built-in synthetic generator.
2.  Included small demo dataset.
3.  Optional user-uploaded CSV.

### CSV upload requirements

The application should provide a downloadable example CSV and a schema
description. Validate required columns, data types, missing values,
timestamps, duplicates, and invalid numeric values before accepting the
file.

Suggested fields:

  Column                Description
  --------------------- --------------------------------
  timestamp             Simulation or observation time
  cell_id               Cell identifier
  slice_type            eMBB, URLLC, or mMTC
  traffic_demand_mbps   Requested traffic
  connected_devices     Number of modeled devices
  available_prbs        Resource budget
  allocated_prbs        Existing allocation
  observed_latency_ms   Optional historical latency
  throughput_mbps       Optional observed throughput

Never assume that an uploaded dataset is real operator data. Let the
user specify its source and describe its limitations.

## Module 5 --- Network Monitoring and Congestion Detection

**Purpose:** Identify where demand exceeds available resources or where
service targets are at risk.

### Monitoring outputs

-   Current demand versus allocated capacity.
-   PRB utilization by cell and slice.
-   Throughput by slice.
-   Latency by slice.
-   Unserved demand.
-   Congestion severity.
-   SLA status.
-   Historical KPI trends.

### Detection logic

Use transparent rules for the initial version. For example:

-   Warning when utilization exceeds a configurable warning threshold.
-   Critical when utilization exceeds a configurable critical threshold.
-   SLA warning when a modeled KPI approaches its target.
-   SLA violation when a modeled KPI crosses its defined limit.

Thresholds should be configurable and documented. The app must
distinguish a rule-based alert from a machine-learning anomaly.

### Optional anomaly detection

A lightweight model such as Isolation Forest may be added if sufficient
observations are available. If there is insufficient history, use
rule-based detection and explain why.

## Module 6 --- Traffic Prediction

**Purpose:** Estimate future demand so the optimizer can plan before
congestion occurs.

### Initial model strategy

Start with robust, lightweight baselines:

1.  Last-value baseline.
2.  Moving-average baseline.
3.  Random Forest Regressor or HistGradientBoostingRegressor.

Only add more complex models if they provide measurable value and fit
the deployment budget.

### Prediction targets

-   Traffic demand per slice.
-   Traffic demand per cell.
-   Optional short-horizon aggregate demand.

### Model evaluation

Use chronological splitting rather than random shuffling for time-series
experiments. Fit preprocessing only on training data. Never use future
observations to predict earlier periods.

Report: - MAE. - RMSE. - MAPE only when target values make it
mathematically appropriate. - Baseline versus model performance. -
Prediction horizon. - Training and evaluation periods.

### Prediction display

Show: - Historical demand. - Predicted demand. - Prediction horizon. -
Model name. - Evaluation metrics. - Uncertainty or limitations, if
available.

The system must fall back to a baseline when the ML model cannot be
trained or when the dataset is too small.

## Module 7 --- Intelligent Resource Optimization

**Purpose:** Calculate a feasible allocation that balances throughput,
latency, fairness, and SLA requirements.

### Decision variables

Let:

-   (x\_{c,s}) be the PRBs allocated to slice (s) in cell (c).
-   (D\_{c,s}) be the estimated demand.
-   (R_c) be the total available PRBs in cell (c).
-   (L_s) be the minimum required allocation for slice (s).
-   (U_s) be the maximum allowed allocation for slice (s).

### Core constraints

**Resource budget:**

\[ `\sum`{=tex}*s x*{c,s} `\leq `{=tex}R_c \]

**Minimum allocation:**

\[ x\_{c,s} `\geq `{=tex}L_s \]

**Maximum allocation:**

\[ x\_{c,s} `\leq `{=tex}U_s \]

**Non-negative allocation:**

\[ x\_{c,s} `\geq 0`{=tex} \]

For integer PRB allocation, enforce integer decision variables.

Additional constraints may include: - Slice-specific minimum service
guarantees. - Per-cell capacity. - Maximum allocation changes per
interval. - Priority or fairness constraints. - Reserved resources for
critical traffic.

### Objective function

A configurable weighted objective can combine:

-   Unserved demand penalty.
-   SLA violation penalty.
-   Latency penalty.
-   Resource wastage penalty.
-   Allocation-change penalty.
-   Fairness penalty or reward.

A conceptual objective is:

\[ `\min `{=tex}`\left`{=tex}( w_1 P\_{`\text{unserved}`{=tex}} + w_2
P\_{`\text{SLA}`{=tex}} + w_3 P\_{`\text{latency}`{=tex}} + w_4
P\_{`\text{imbalance}`{=tex}} + w_5 P\_{`\text{reconfiguration}`{=tex}}
`\right`{=tex}) \]

The exact objective and its assumptions must be documented. Weights
should be configurable through an Advanced Settings panel.

### Recommended implementation

Use a deterministic optimization engine such as SciPy optimization or
OR-Tools, depending on the final formulation and package compatibility.

The optimizer must return a structured result:

-   Proposed allocation by cell and slice.
-   Objective value.
-   Constraint status.
-   Solver status.
-   Unserved demand estimate.
-   Expected KPI estimates.
-   Explanation of active constraints.
-   Warnings when no feasible allocation exists.

### Baseline strategies

Implement at least:

1.  **Static Allocation:** fixed resource shares.
2.  **Equal Allocation:** equal division subject to feasibility.
3.  **Rule-Based Allocation:** predefined priority and threshold rules.
4.  **Optimization-Based Allocation:** constraint-aware mathematical
    optimization.
5.  **Agentic Orchestrated Allocation:** agents coordinate prediction,
    optimization, validation, and explanation.

Use the same scenario and initial conditions when comparing strategies.

## Module 8 --- Agentic AI Control Center

**Purpose:** Coordinate specialized agents through an auditable
workflow.

### Agent architecture

#### A. Network Monitoring Agent

Responsibilities: - Read current simulator state through approved
tools. - Identify overloaded cells and slices. - Summarize important KPI
deviations. - Produce structured findings.

It must not change network resources.

#### B. Traffic Prediction Agent

Responsibilities: - Inspect available historical observations. - Select
an eligible prediction method. - Call the prediction tool. - Return
demand forecasts and evaluation metadata.

It must not fabricate forecasts or claim confidence values that were not
calculated.

#### C. Resource Optimization Agent

Responsibilities: - Read the forecast and current resource budget. -
Invoke the deterministic optimization tool. - Return the proposed
allocation and solver status.

It must not invent PRB allocations in free-form text.

#### D. SLA Validation Agent

Responsibilities: - Check the proposed allocation against hard
constraints. - Check modeled QoS targets. - Reject invalid or infeasible
allocations. - Return a structured validation report.

This validation must be deterministic Python logic, not an LLM opinion.

#### E. Orchestrator Agent

Responsibilities: - Understand the user's task. - Plan the workflow. -
Call the appropriate approved tools. - Coordinate agent outputs. -
Request a re-optimization when validation fails and a safe retry is
possible. - Summarize the final result and trade-offs.

### Agent workflow

1.  Receive a user request or a configured automation action.
2.  Read the current simulation state.
3.  Ask the monitoring agent to inspect the network.
4.  Request a traffic forecast if enough history is available.
5.  Call the optimization engine.
6.  Send the candidate allocation to the SLA validator.
7.  If valid, show a preview to the user.
8.  Apply the allocation only after explicit user confirmation, unless
    the user has deliberately enabled a clearly labeled automatic
    simulation mode.
9.  Run the next simulation step.
10. Calculate actual simulated KPIs.
11. Compare outcomes and explain the result.

### Example user request

"Analyze the network, identify the most congested slice, predict its
next demand interval, and propose a resource allocation that protects
URLLC latency while improving eMBB throughput."

### Example structured agent response

-   Network status: Warning.
-   Main issue: eMBB demand is higher than its currently served capacity
    in Cell C02.
-   URLLC status: Within target, but with limited resource headroom.
-   Prediction: Demand is expected to increase in the next configured
    interval.
-   Proposed action: Reallocate a feasible number of PRBs from slices
    with available headroom.
-   Validation: Passed.
-   User action: Review and apply.
-   Post-simulation: Compare actual modeled KPIs with the baseline.

### Groq integration requirements

-   Store the API key in Streamlit Secrets, never in source code.
-   Use a supported Groq model configured through application settings.
-   Keep prompts concise and structured.
-   Use tool/function calling where supported by the selected model.
-   Validate every tool name and argument.
-   Limit the number of tool calls per workflow.
-   Handle rate limits, timeouts, malformed responses, and unavailable
    API access.
-   Provide a clear fallback mode when Groq is unavailable.
-   Do not send unnecessary uploaded data or secrets to the LLM.
-   Do not treat LLM-generated text as authoritative network
    measurements.

### Approved tool interface

The LLM should only be able to request a small allowlist of functions,
for example:

-   `get_network_state()`
-   `get_cell_metrics(cell_id)`
-   `get_slice_metrics(slice_type)`
-   `get_recent_traffic_history(cell_id, slice_type, limit)`
-   `forecast_traffic(cell_id, slice_type, horizon)`
-   `detect_congestion(cell_id)`
-   `optimize_allocation(cell_id, objective_profile)`
-   `validate_allocation(cell_id, allocation)`
-   `preview_allocation(cell_id, allocation)`
-   `apply_allocation(cell_id, allocation)`
-   `run_simulation_step()`
-   `compare_strategies(scenario_id)`

These are application functions, not unrestricted code execution. Every
argument must be validated, and every mutating operation must be
protected by application-level permission and confirmation rules.

## Module 9 --- Simulation Lab

**Purpose:** Let users experiment safely with virtual network
conditions.

### Simulation controls

-   Select a preset scenario.
-   Configure simulation duration.
-   Set random seed.
-   Start, pause, step, and reset the simulation.
-   Trigger traffic spikes.
-   Increase device counts.
-   Disable or constrain selected resources.
-   Change slice priorities.
-   Compare strategies under the same conditions.

### Simulation outputs

-   Time-series KPI charts.
-   Per-cell resource allocation.
-   Per-slice resource allocation.
-   Congestion events.
-   SLA violations.
-   Optimizer decisions.
-   Before/after comparison.

The simulator should be event- or step-based rather than a continuously
running real-time service. This is more appropriate for a free shared
hosting environment.

## Module 10 --- Reports and Experiment History

**Purpose:** Make the project useful for demonstrations and academic
evaluation.

### Report contents

-   Experiment name and timestamp.
-   Scenario configuration.
-   Random seed.
-   Data source and description.
-   Strategy used.
-   Model and optimizer configuration.
-   Initial KPI values.
-   Final KPI values.
-   SLA violations.
-   Resource allocation table.
-   Agent workflow summary.
-   Validation results.
-   Limitations and interpretation.

### Export formats

-   CSV for metrics and allocations.
-   JSON for experiment configuration and structured results.
-   Markdown for a readable experiment summary.

PDF export can be considered later only if it remains lightweight and
reliable.

------------------------------------------------------------------------

# 6. System Architecture

## 6.1 High-Level Architecture

``` text
                 USER
                  |
                  v
       STREAMLIT PRESENTATION LAYER
                  |
      +-----------+------------+
      |                        |
      v                        v
 USER WORKFLOWS           VISUAL ANALYTICS
      |                        |
      +-----------+------------+
                  |
                  v
          APPLICATION SERVICES
                  |
       +----------+-----------+
       |          |           |
       v          v           v
  SIMULATION   ML ENGINE   OPTIMIZATION
    ENGINE      SERVICE      ENGINE
       |          |           |
       +----------+-----------+
                  |
                  v
          AGENTIC AI SERVICE
                  |
           GROQ API / LLM
                  |
       +----------+-----------+
       |          |           |
       v          v           v
 MONITORING  PREDICTION  OPTIMIZATION
   AGENT       AGENT       AGENT
       |          |           |
       +----------+-----------+
                  |
                  v
          SLA VALIDATION LAYER
                  |
                  v
        SIMULATED ACTION EXECUTION
                  |
                  v
         KPI AND REPORTING ENGINE
```

## 6.2 Architectural Principles

-   Separate presentation, business logic, simulation, ML, optimization,
    and AI orchestration.
-   Keep the simulator independent of Streamlit UI code.
-   Keep optimization deterministic and testable.
-   Treat the LLM as an orchestration component, not as the source of
    truth.
-   Use typed data structures for agent inputs and outputs.
-   Avoid unnecessary services and infrastructure.
-   Keep the application runnable locally with the same core behavior as
    the hosted version.

## 6.3 Suggested Repository Structure

``` text
smart-5g-resource-management/
│
├── app.py
├── requirements.txt
├── README.md
├── .gitignore
│
├── .streamlit/
│   └── config.toml
│
├── pages/
│   ├── 01_Home.py
│   ├── 02_Network_Configuration.py
│   ├── 03_Network_Slicing.py
│   ├── 04_Traffic_Analytics.py
│   ├── 05_Prediction.py
│   ├── 06_Resource_Optimization.py
│   ├── 07_Agentic_AI_Center.py
│   ├── 08_Simulation_Lab.py
│   └── 09_Reports.py
│
├── src/
│   ├── config/
│   │   ├── settings.py
│   │   └── constants.py
│   │
│   ├── core/
│   │   ├── schemas.py
│   │   ├── validators.py
│   │   ├── state_manager.py
│   │   └── exceptions.py
│   │
│   ├── simulation/
│   │   ├── network.py
│   │   ├── cell.py
│   │   ├── slice.py
│   │   ├── traffic_generator.py
│   │   ├── simulator.py
│   │   └── kpi_calculator.py
│   │
│   ├── data/
│   │   ├── demo_data.py
│   │   ├── data_loader.py
│   │   ├── preprocessing.py
│   │   └── csv_validator.py
│   │
│   ├── ml/
│   │   ├── baselines.py
│   │   ├── traffic_predictor.py
│   │   ├── congestion_detector.py
│   │   └── evaluation.py
│   │
│   ├── optimization/
│   │   ├── objectives.py
│   │   ├── constraints.py
│   │   ├── allocation_solver.py
│   │   ├── baseline_strategies.py
│   │   └── allocation_validator.py
│   │
│   ├── agents/
│   │   ├── orchestrator.py
│   │   ├── monitoring_agent.py
│   │   ├── prediction_agent.py
│   │   ├── optimization_agent.py
│   │   ├── sla_agent.py
│   │   ├── tools.py
│   │   └── prompts.py
│   │
│   ├── services/
│   │   ├── groq_service.py
│   │   ├── experiment_service.py
│   │   └── report_service.py
│   │
│   └── ui/
│       ├── components.py
│       ├── charts.py
│       ├── layout.py
│       ├── theme.py
│       └── help_text.py
│
├── assets/
│   ├── logo.svg
│   └── illustrations/
│
├── data/
│   ├── demo/
│   └── examples/
│
└── tests/
    ├── test_simulator.py
    ├── test_kpis.py
    ├── test_optimization.py
    ├── test_validators.py
    ├── test_prediction.py
    ├── test_agent_tools.py
    └── test_data_loader.py
```

This structure is a recommended target. The team can simplify it during
the first prototype, but should preserve the separation of
responsibilities.

------------------------------------------------------------------------

# 7. Data Model and Core Entities

Use explicit schemas rather than passing loosely structured dictionaries
throughout the application.

## 7.1 Network

Represents the complete virtual network.

Suggested attributes: - `network_id` - `name` - `cells` -
`total_simulation_steps` - `current_step` - `random_seed` - `created_at`

## 7.2 Cell

Represents one simulated cell.

Suggested attributes: - `cell_id` - `label` - `total_prbs` -
`available_bandwidth_mbps` - `slice_states` - `current_load` - `status`

## 7.3 Network Slice

Suggested attributes: - `slice_id` - `slice_type` - `device_count` -
`traffic_demand_mbps` - `allocated_prbs` - `minimum_prbs` -
`maximum_prbs` - `latency_target_ms` - `throughput_target_mbps` -
`priority_weight`

## 7.4 Traffic Observation

Suggested attributes: - `timestamp` - `cell_id` - `slice_type` -
`traffic_demand_mbps` - `served_traffic_mbps` - `connected_devices` -
`allocated_prbs` - `observed_latency_ms`

## 7.5 Allocation Result

Suggested attributes: - `allocation_id` - `cell_id` - `strategy` -
`allocation_by_slice` - `objective_value` - `solver_status` -
`is_feasible` - `validation_messages` - `created_at`

## 7.6 Agent Run

Suggested attributes: - `run_id` - `user_request` - `workflow_steps` -
`tool_calls` - `agent_outputs` - `validation_status` - `final_summary` -
`created_at`

Do not store API keys or other secrets in experiment records.

------------------------------------------------------------------------

# 8. Simulation Model

## 8.1 Modeling Approach

Use a transparent abstraction that is simple enough to understand, fast
enough to run in Streamlit, and sufficiently rich to demonstrate
resource-management trade-offs.

Each simulation step should:

1.  Generate or read traffic demand for each cell and slice.
2.  Read the current allocation.
3.  Calculate served traffic based on modeled capacity.
4.  Estimate latency and packet-loss proxies.
5.  Calculate utilization and SLA status.
6.  Record observations.
7.  Advance the simulation clock.

## 8.2 Simplified Capacity Model

A simple initial model can relate allocated PRBs to effective service
capacity:

\[ C\_{c,s} = x\_{c,s} `\times `{=tex}`\eta`{=tex}\_{c,s} \]

Where: - (C\_{c,s}) is modeled capacity for cell (c), slice (s). -
(x\_{c,s}) is allocated PRBs. - (`\eta`{=tex}\_{c,s}) is a configurable
effective capacity per PRB.

The parameter (`\eta`{=tex}) is a simulation parameter, not a universal
physical constant. It may vary by cell or scenario to represent
different spectral-efficiency conditions.

Served traffic can be modeled as:

\[ T\_{c,s}\^{served} = `\min`{=tex}(D\_{c,s}, C\_{c,s}) \]

Unserved demand:

\[ T\_{c,s}\^{unserved} = `\max`{=tex}(0, D\_{c,s} - C\_{c,s}) \]

## 8.3 Illustrative Latency Proxy

A simplified queueing-inspired latency proxy may increase as utilization
approaches capacity:

\[ L\_{c,s} = L\_{0,s} +
`\frac{k_s}{\max(\epsilon, 1-\rho_{c,s})}`{=tex} \]

Where: - (L\_{0,s}) is a baseline delay parameter. - (k_s) controls
congestion sensitivity. - (`\rho`{=tex}\_{c,s}) is modeled utilization,
bounded to avoid division by zero. - (`\epsilon`{=tex}) is a small
positive numerical safeguard.

This is an illustrative model for scenario comparison, not a validated
5G latency formula. The implementation must cap extreme values and
document the assumptions.

## 8.4 Reliability and Packet-Loss Proxy

A simplified packet-loss proxy may be derived from unserved demand or
queue overload. Clearly label it as a modeled proxy rather than a
physical-layer reliability measurement.

## 8.5 Energy Proxy

A simple energy proxy can estimate resource activation cost:

\[ E_c = E\_{idle,c} + `\alpha`{=tex}\_c `\sum`{=tex}*s x*{c,s} \]

This supports educational comparisons but must not be presented as
measured power consumption.

------------------------------------------------------------------------

# 9. Agentic AI Safety and Reliability

The application must be designed so that the AI layer cannot silently
corrupt the simulation.

## 9.1 Tool Safety

-   Use a fixed allowlist of tool functions.
-   Validate all identifiers and numeric inputs.
-   Enforce maximum values and array lengths.
-   Reject unknown cell IDs and slice names.
-   Never execute model-generated Python or shell commands.
-   Never allow the model to access environment variables or secrets.
-   Keep read-only tools separate from mutating tools.

## 9.2 Human Approval

Default behavior:

-   Agents may inspect, forecast, optimize, and validate.
-   Agents may generate an allocation preview.
-   The user must explicitly select "Apply to Simulation" before a
    resource-changing action.
-   A clearly labeled optional auto-apply mode may be offered for
    controlled demonstrations only.
-   Reset and destructive actions require confirmation.

## 9.3 Deterministic Validation

Before applying any allocation, verify:

-   All expected slices are present.
-   Values are numeric and non-negative.
-   Integer PRB constraints are respected.
-   Total allocation does not exceed the cell budget.
-   Minimum and maximum slice constraints are satisfied.
-   The allocation belongs to the selected cell and active scenario.
-   The optimization result is feasible.
-   No unexpected keys or values are included.

If validation fails, reject the allocation and show the exact reason.

## 9.4 Failure Handling

If Groq is unavailable: - The dashboard and simulator must continue
working. - Users can run prediction and optimization manually. - The app
should show that AI orchestration is unavailable. - Do not imply that an
agent workflow completed.

If the optimizer is infeasible: - Keep the previous allocation
unchanged. - Explain which constraints conflict. - Offer a safe
configuration adjustment, without silently weakening hard constraints.

If prediction fails: - Use the documented baseline forecast if
possible. - Clearly label the fallback method.

------------------------------------------------------------------------

# 10. Streamlit User Interface Specification

## 10.1 Global Navigation

Recommended navigation:

1.  Overview
2.  Network Setup
3.  Network Slices
4.  Traffic Analytics
5.  Demand Prediction
6.  Resource Optimizer
7.  AI Control Center
8.  Simulation Lab
9.  Reports
10. About & Help

Keep the navigation labels short and consistent.

## 10.2 Overview Page

**Header:** "Network Overview"\
**Subtitle:** "A live view of your simulated 5G environment."

Top KPI cards: - Active Cells - Connected Devices - PRB Utilization -
Average Latency - SLA Status

Main content: - Traffic demand versus served traffic. - Resource
utilization over time. - Slice performance comparison. - Cell health
table. - Alerts and recommended next actions.

The page must show a visible "Simulation" label so users do not confuse
the data with a real operator network.

## 10.3 Network Setup Page

Use a guided form with grouped sections: - Network size. - Cell
resources. - Slice profiles. - Traffic configuration. - Simulation
settings.

Show a live summary of the configuration before the user creates the
scenario.

## 10.4 Network Slices Page

Use one consistent card per slice, with: - Slice name and purpose. -
Current demand. - Allocated PRBs. - Modeled throughput. - Modeled
latency. - SLA state. - "View details" action.

Avoid using color as the only status indicator. Include text such as
Healthy, Warning, or Violated.

## 10.5 Traffic Analytics Page

Include: - Traffic over time. - Traffic by cell. - Traffic by slice. -
Demand distribution. - Spike scenario controls. - Data import and
validation panel.

## 10.6 Demand Prediction Page

Include: - Forecast chart. - Forecast horizon selector. - Model
selector. - Baseline comparison. - Evaluation metrics. - Training-data
summary. - Clear warning when the data is insufficient.

## 10.7 Resource Optimizer Page

Use a guided workflow:

1.  Select the cell or all cells.
2.  Select the objective profile.
3.  Review current resource constraints.
4.  Run the optimizer.
5.  Review the proposed allocation.
6.  Inspect constraint validation.
7.  Compare expected KPI changes.
8.  Apply the proposal to the simulator.

Always show the previous allocation and proposed allocation side by
side.

## 10.8 AI Control Center Page

This should feel like an understandable operations workspace, not a
generic chatbot.

Include: - A task input area with example requests. - Workflow status. -
Agent activity timeline. - Tool-call summaries. - Structured findings. -
Allocation preview. - Validation status. - Final explanation. - Apply
action when approval is required.

Example suggested prompts: - "Analyze the current network and identify
the main bottleneck." - "Predict demand for the next five simulation
steps." - "Optimize Cell C01 while protecting URLLC requirements." -
"Compare static allocation with the optimized strategy." - "Explain why
the latest allocation was rejected."

Do not expose hidden chain-of-thought. Show concise decision summaries,
tool outputs, constraints, and evidence instead.

## 10.9 Simulation Lab Page

Include: - Scenario selector. - Simulation controls. - Traffic event
controls. - Cell and slice selectors. - Current step and progress. - KPI
trends. - Event log. - Reset confirmation.

## 10.10 Reports Page

Include: - Experiment selector. - KPI comparison. - Allocation
comparison. - SLA outcomes. - Agent workflow summary. - Export CSV,
JSON, and Markdown actions.

## 10.11 About & Help Page

Explain: - What the application does. - What it does not do. - The
difference between a simulator and a real 5G network. - Definitions of
eMBB, URLLC, mMTC, PRB, QoS, and SLA. - How the agents work. - Data and
modeling limitations. - How to run a reproducible experiment.

------------------------------------------------------------------------

# 11. Recommended Demo Scenarios

A strong demonstration should include repeatable scenarios that reveal
why intelligent allocation is useful.

## Scenario A --- Balanced Network

-   Moderate demand across all three slices.
-   No major congestion.
-   Compare static and optimized allocations.
-   Demonstrate that optimization should not make unnecessary changes
    when the baseline is already good.

## Scenario B --- eMBB Traffic Surge

-   Increase eMBB demand in one cell.
-   Observe utilization and unserved demand.
-   Predict the next demand interval.
-   Optimize allocation while preserving URLLC minimum resources.
-   Compare throughput and SLA effects.

## Scenario C --- URLLC Protection

-   Increase latency sensitivity or critical traffic demand.
-   Apply a profile with a strict modeled latency target.
-   Show how the optimizer reserves resources to protect the critical
    slice.
-   Explain any trade-off in eMBB throughput.

## Scenario D --- Massive IoT Growth

-   Increase the number of mMTC devices.
-   Generate low-volume traffic across many devices.
-   Compare resource efficiency and fairness.
-   Demonstrate that device count alone does not necessarily imply the
    highest bandwidth demand.

## Scenario E --- Multi-Cell Hotspot

-   Configure several cells with uneven demand.
-   Create a hotspot in one cell.
-   Compare per-cell resource utilization.
-   Demonstrate cell-specific optimization and load imbalance analysis.

## Scenario F --- Infeasible Configuration

-   Set minimum slice requirements so their sum exceeds the cell budget.
-   Run validation.
-   Show a clear infeasibility explanation.
-   Confirm that no invalid allocation is applied.

------------------------------------------------------------------------

# 12. Technology Stack and Dependency Strategy

## 12.1 Core Stack

  -----------------------------------------------------------------------
  Layer                   Recommended technology  Role
  ----------------------- ----------------------- -----------------------
  UI                      Streamlit               Multi-page interactive
                                                  application

  AI provider             Groq API                LLM inference and agent
                                                  orchestration

  Language                Python                  Application and
                                                  simulation logic

  Data handling           Pandas, NumPy           Data processing

  ML                      Scikit-learn            Forecasting and
                                                  optional anomaly
                                                  detection

  Optimization            SciPy or OR-Tools       Constraint-aware
                                                  resource allocation

  Visualization           Plotly                  Interactive charts

  Validation              Pydantic or typed       Input/output validation
                          Python validation       

  Testing                 Pytest                  Automated tests

  Deployment              Streamlit Community     Free hosting target
                          Cloud                   
  -----------------------------------------------------------------------

## 12.2 Dependency Rules

-   Prefer lightweight, commonly supported packages.
-   Pin compatible versions after testing.
-   Avoid large deep-learning frameworks in the initial deployment.
-   Avoid packages that require system-level dependencies unless
    verified on Streamlit Cloud.
-   Do not download large models at application startup.
-   Use caching only for reusable, non-sensitive computations.
-   Keep the first-run experience fast.

The exact package versions should be selected and tested at
implementation time rather than assumed in this specification.

------------------------------------------------------------------------

# 13. Streamlit Community Cloud Free Plan Constraints

The application must be designed around a shared, resource-limited
hosting environment.

## 13.1 Deployment Principles

-   One Streamlit application process.
-   No separate backend server.
-   No persistent worker process.
-   No Docker requirement.
-   No GPU requirement.
-   No hardware connection.
-   Small demo datasets.
-   Small, fast ML models.
-   Short simulation batches.
-   Explicit limits on uploaded file size and simulation duration.
-   API calls only when the user requests an AI workflow.

## 13.2 State Management

Use `st.session_state` for: - Current network configuration. - Current
simulator state. - Current scenario. - Current allocation. - Current
experiment results. - UI selections.

Do not assume session state is permanent. It may be lost when the
session restarts or the application sleeps.

For persistence: - Allow users to download experiment results. -
Optionally support importing a saved JSON experiment. - Do not rely on
local filesystem writes as permanent storage. - Do not store secrets in
downloadable experiment files.

## 13.3 Caching

Use Streamlit caching selectively: - Cache small immutable demo
datasets. - Cache deterministic model training where appropriate. -
Cache static reference information. - Do not cache user-specific mutable
network state as if it were globally shared. - Do not cache secrets or
private uploaded data in shared global caches.

## 13.4 Groq API Usage

-   Keep the API key in Streamlit Secrets.
-   Add timeouts and error handling.
-   Limit prompt size and tool calls.
-   Do not call the LLM on every page rerun.
-   Trigger AI workflows only through explicit user actions.
-   Provide a non-LLM fallback for core functionality.
-   Check current Groq model availability and API limits before
    deployment.

Example secrets configuration:

``` toml
GROQ_API_KEY = "your_api_key_here"
GROQ_MODEL = "your_supported_model_id"
```

This belongs in Streamlit Secrets, not in the Git repository.

## 13.5 Performance Budgets

Set application-level guardrails, for example: - Limit the number of
simulated cells in the hosted demo. - Limit the number of simulation
steps per run. - Limit uploaded CSV size. - Limit prediction horizon. -
Limit agent workflow tool calls. - Limit the number of rows sent to the
LLM. - Provide a reset option to clear large session data.

These are project-defined safeguards and should be adjusted after
measuring actual performance on the deployed app.

------------------------------------------------------------------------

# 14. Security and Privacy

-   Never commit `.streamlit/secrets.toml`.
-   Include `.streamlit/secrets.toml` in `.gitignore`.
-   Validate uploaded CSV files.
-   Avoid loading arbitrary serialized objects from users.
-   Do not execute uploaded scripts or notebooks.
-   Do not expose API keys in error messages or logs.
-   Do not send unnecessary personal or confidential data to Groq.
-   Use safe rendering for user-provided text.
-   Limit tool arguments and execution paths.
-   Keep all AI tools within the application's explicit allowlist.

------------------------------------------------------------------------

# 15. Testing and Quality Assurance

## 15.1 Unit Tests

Test: - Traffic generation. - Capacity calculation. - KPI
calculations. - Latency proxy boundaries. - PRB allocation
constraints. - Infeasible configurations. - CSV schema validation. -
Forecast input preparation. - Tool argument validation. - Agent output
parsing.

## 15.2 Integration Tests

Test: - Full simulation step. - Prediction-to-optimization flow. -
Optimization-to-validation flow. - Valid allocation application. -
Invalid allocation rejection. - Groq unavailable fallback. - Export and
import of experiment configuration.

## 15.3 User Acceptance Tests

A first-time user should be able to:

1.  Open the application.
2.  Load a demo scenario.
3.  Understand the current network state.
4.  Trigger a traffic spike.
5.  Identify the affected slice.
6.  Run a prediction.
7.  Request an AI-assisted optimization.
8.  Review and apply a valid allocation.
9.  Compare before and after results.
10. Export a report.

## 15.4 Acceptance Criteria

The project is ready for demonstration when:

-   All core pages load without errors.
-   The demo scenario works without a Groq API key.
-   The simulator produces repeatable results for a fixed seed.
-   All allocations pass deterministic validation before application.
-   Infeasible allocations are rejected safely.
-   Baseline and optimized strategies can be compared fairly.
-   Agent workflow failures are visible and recoverable.
-   The application runs locally and on Streamlit Community Cloud.
-   The UI clearly identifies all data as simulated or user-provided.
-   Reports include assumptions and limitations.

------------------------------------------------------------------------

# 16. Development Roadmap

Build the system incrementally. Do not start by implementing every agent
and every page at once.

## Phase 1 --- Project Foundation

Deliverables: - Repository structure. - Streamlit shell. - Theme and
navigation. - Core schemas. - Demo scenario. - Basic tests.

**Definition of done:** the app launches locally and displays a working
demo overview.

## Phase 2 --- Simulator

Deliverables: - Network, cell, and slice models. - Traffic generator. -
Simulation-step engine. - KPI calculations. - Scenario presets.

**Definition of done:** users can run and reset a deterministic
simulation.

## Phase 3 --- Monitoring and Visualization

Deliverables: - Overview dashboard. - Slice cards. - Cell health
table. - KPI charts. - Congestion alerts.

**Definition of done:** the user can identify network issues without
using AI.

## Phase 4 --- Prediction

Deliverables: - Baseline forecasting. - ML forecasting. - Chronological
evaluation. - Forecast visualization. - Fallback behavior.

**Definition of done:** demand predictions can be compared with a
baseline and evaluated without data leakage.

## Phase 5 --- Optimization

Deliverables: - Static and rule-based baselines. - Mathematical
optimization. - Constraint validation. - Allocation preview. -
Before/after evaluation.

**Definition of done:** valid allocations can be calculated and
infeasible allocations are safely rejected.

## Phase 6 --- Agentic AI

Deliverables: - Groq service. - Approved tool registry. - Monitoring
agent. - Prediction agent. - Optimization agent. - SLA validation
agent. - Orchestrator. - Workflow timeline. - Human approval.

**Definition of done:** a natural-language request triggers a bounded,
auditable workflow that uses real application tools and returns
validated results.

## Phase 7 --- Simulation Lab and Reporting

Deliverables: - Interactive scenarios. - Strategy comparison. -
Experiment summaries. - CSV, JSON, and Markdown exports.

**Definition of done:** users can reproduce and export a complete
experiment.

## Phase 8 --- UX Polish and Deployment

Deliverables: - Responsive page layouts. - Empty, loading, warning, and
error states. - Accessibility review. - Performance testing. - Secrets
configuration. - Streamlit Community Cloud deployment. - Final README
and demo guide.

**Definition of done:** the application is stable, understandable, and
ready for a project demonstration.

------------------------------------------------------------------------

# 17. Academic and Experimental Evaluation Plan

To make the project more than a software interface, evaluate the
resource-management strategies systematically.

## 17.1 Experimental Questions

1.  Does predictive allocation reduce unserved demand compared with
    static allocation?
2.  Does optimization reduce SLA violations under bursty traffic?
3.  What is the throughput-latency trade-off when URLLC priority
    increases?
4.  Does per-cell optimization improve performance under uneven traffic?
5.  Does the agentic workflow select appropriate tools and respect
    validation constraints?
6.  What is the overhead of the AI orchestration layer compared with
    running the optimizer directly?

## 17.2 Experimental Controls

-   Use identical initial scenarios for competing strategies.
-   Fix random seeds for repeatability.
-   Use multiple seeds for robustness analysis.
-   Separate tuning scenarios from final evaluation scenarios.
-   Report mean and standard deviation where repeated runs are
    performed.
-   Document all model assumptions and optimization weights.
-   Measure application runtime and AI API usage separately from
    simulated network KPIs.

## 17.3 Important Distinction

The optimizer's numerical performance and the LLM's orchestration
quality are two different evaluation dimensions.

**Resource optimization evaluation:** - Feasibility rate. - Objective
value. - SLA violation rate. - Throughput. - Latency proxy. - Resource
efficiency. - Runtime.

**Agentic AI evaluation:** - Task completion rate. - Correct tool
selection. - Tool argument validity. - Invalid action rejection. -
Workflow recovery rate. - Explanation consistency with actual tool
outputs. - API latency and token usage.

Do not claim that the LLM improved network performance merely because it
generated a convincing explanation. Demonstrate that the actual
deterministic allocation and simulation results improved the selected
metrics.

------------------------------------------------------------------------

# 18. Risks and Mitigation

  -----------------------------------------------------------------------
  Risk                    Impact                  Mitigation
  ----------------------- ----------------------- -----------------------
  Groq rate limits or     AI workflow unavailable Core simulator and
  downtime                                        optimizer work without
                                                  LLM

  Streamlit resource      Slow or restarted app   Small workloads,
  limits                                          bounded runs, caching

  Unrealistic simulator   Misleading conclusions  Document model and
  assumptions                                     label outputs as
                                                  simulated

  Infeasible optimization No valid allocation     Constraint validation
                                                  and clear diagnostics

  LLM produces invalid    Unsafe action           Allowlisted tools and
  arguments                                       strict schemas

  Small training dataset  Weak forecasts          Baselines and
                                                  insufficient-data
                                                  warnings

  Session state loss      Experiment progress     Downloadable experiment
                          lost                    files

  UI overload             Poor usability          Progressive disclosure
                                                  and guided workflows

  Excessive API calls     Rate-limit or cost      Explicit user-triggered
                          issues                  workflows and call
                                                  limits
  -----------------------------------------------------------------------

------------------------------------------------------------------------

# 19. Final Demonstration Story

A recommended live demonstration:

1.  Open the application and load the **Urban High-Demand** scenario.
2.  Show the overview dashboard and explain the three network slices.
3.  Trigger an eMBB traffic surge in one cell.
4.  Show how PRB utilization rises and unserved demand appears.
5.  Open the prediction page and forecast upcoming demand.
6.  Open the AI Control Center and ask it to analyze the network.
7.  Show the monitoring and prediction findings.
8.  Let the optimizer propose a new allocation.
9.  Show the SLA validator checking the proposal.
10. Review the allocation preview and explicitly apply it.
11. Run the next simulation interval.
12. Compare baseline and optimized KPIs.
13. Explain any trade-offs, including whether another slice lost
    resources.
14. Export the experiment report.

This story demonstrates monitoring, prediction, optimization, agent
orchestration, validation, user control, and measurable evaluation in
one coherent workflow.

------------------------------------------------------------------------

# 20. Definition of the Final Product

The final product should be a polished Streamlit application with:

-   A professional, human-centered user interface.
-   A configurable software-only 5G-inspired simulator.
-   eMBB, URLLC, and mMTC slice modeling.
-   Traffic generation and optional CSV import.
-   Network monitoring and congestion detection.
-   Lightweight traffic forecasting.
-   Constraint-aware resource optimization.
-   A multi-agent orchestration workflow powered by Groq.
-   Deterministic SLA and allocation validation.
-   Human approval before applying proposed changes.
-   Simulation scenarios and strategy comparisons.
-   Exportable experiment reports.
-   A working fallback mode without Groq.
-   Deployment on Streamlit Community Cloud Free Plan.
-   No hardware, no physical 5G devices, no real network connection, and
    no private server.

## Final Product Positioning

**Smart 5G Network Resource Management System** is a software-based,
Agentic AI-assisted 5G resource-management simulation platform. It
combines predictive traffic analysis, constraint-aware resource
optimization, and coordinated AI agents to investigate how network
resources can be allocated more intelligently under different traffic
and QoS conditions.

Its strongest feature is not simply the use of an LLM. It is the
integration of a working simulator, measurable optimization algorithms,
validated application tools, and an explainable multi-agent workflow in
one accessible application.

------------------------------------------------------------------------

# 21. Implementation Rules for the Development Team

Treat these rules as non-negotiable:

1.  Build a working simulator before building the AI agents.
2.  Keep all core network calculations in deterministic Python
    functions.
3.  Never let the LLM invent or directly apply resource allocations.
4.  Validate every proposed allocation before it changes simulator
    state.
5.  Make the Groq integration optional for core functionality.
6.  Design for Streamlit Community Cloud Free Plan from the beginning.
7.  Do not introduce hardware, real network infrastructure, Docker, or a
    private server as a dependency.
8.  Keep simulation assumptions visible and documented.
9.  Use a human-centered interface with clear status, helpful
    explanations, and consistent interactions.
10. Compare strategies using the same initial conditions.
11. Separate simulated network performance from AI orchestration
    performance.
12. Test every phase before adding the next one.

**Recommended development priority:** Simulator → Monitoring →
Optimization → Prediction → Agentic AI → Reporting → UX polish →
Deployment.


---

# 22. Mandatory Agent Handoff, TODO Tracking, and Project Continuity Protocol

## 22.1 Purpose

This project must be developed in a way that allows work to continue safely when:

- The current AI agent reaches its token or context limit.
- A development session ends unexpectedly.
- The project is handed to a different AI agent or coding assistant.
- A new developer joins the team.
- Work resumes after several days or weeks.

The project must never depend on the previous agent remembering what it did. The repository itself must contain an accurate, current, and verifiable record of project status.

**The AI agent working on the repository is responsible for creating and maintaining the handoff documentation. The human developer should not have to manually write or reconstruct the TODO list.**

## 22.2 Required Handoff Files

Create and maintain the following files in the repository root:

```text
smart-5g-resource-management/
│
├── PROJECT_BLUEPRINT.md
├── AGENT_HANDOFF.md
├── TODO.md
├── CHANGELOG.md
└── README.md
```

If the existing master specification has a different filename, preserve it and link to it from `AGENT_HANDOFF.md`.

### A. `AGENT_HANDOFF.md` — The Main Handoff Document

This is the first file every new AI agent must read before changing the code.

It must contain:

1. Project name and one-paragraph purpose.
2. Non-negotiable project constraints.
3. Current project phase.
4. Overall completion estimate, clearly labeled as a rough estimate.
5. What has actually been implemented.
6. What is currently working.
7. What is partially implemented.
8. What is not implemented yet.
9. The most recent completed task.
10. The exact next recommended task.
11. Current architecture and important design decisions.
12. Repository structure.
13. Important file paths and the responsibility of each file.
14. Commands to install, run, and test the application.
15. Required environment variables and secrets names, but never their values.
16. Known bugs, limitations, and unresolved questions.
17. Test results, including the command used and whether it passed.
18. Deployment status and any known Streamlit Cloud issues.
19. Recent changes and their impact.
20. Any warnings that the next agent must know before editing.

The handoff must describe the **actual repository state**, not the original plan or what the agent intended to implement.

### B. `TODO.md` — The Master Task Board

This file is the single source of truth for remaining work.

Organize tasks by development phase and module. Use Markdown checkboxes and clear statuses.

Recommended status conventions:

- `[ ]` Not started.
- `[x]` Completed and verified.
- `[~]` In progress.
- `[!]` Blocked.
- `[?]` Needs investigation or a decision.

Every task should include, where applicable:

- Task ID, such as `SIM-001`, `OPT-003`, or `AI-002`.
- Task title.
- Short description.
- Priority: Critical, High, Medium, or Low.
- Dependencies.
- Relevant file paths.
- Acceptance criteria.
- Verification command or test.
- Status.
- Notes or blockers.

Example:

```markdown
# Master TODO

## Phase 1 — Project Foundation

- [x] **FOUND-001 — Create the initial repository structure**
  - Priority: High
  - Status: Completed and verified
  - Files: `app.py`, `src/`, `pages/`
  - Verification: Application starts locally.

- [~] **FOUND-002 — Implement the shared application theme**
  - Priority: Medium
  - Status: In progress
  - Files: `src/ui/theme.py`, `.streamlit/config.toml`
  - Acceptance criteria:
    - Consistent typography and spacing.
    - Consistent colors and status indicators.
    - Usable layout across supported screen sizes.
  - Next step: Complete the page-level integration.

- [ ] **SIM-001 — Implement the virtual cell model**
  - Priority: Critical
  - Dependencies: FOUND-001
  - Files: `src/simulation/cell.py`
  - Acceptance criteria:
    - Cell has a validated PRB budget.
    - Invalid resource values are rejected.
    - Unit tests cover valid and invalid inputs.
  - Verification: `pytest tests/test_simulator.py`

## Phase 2 — Simulation

...

## Phase 3 — Monitoring

...

## Phase 4 — Prediction

...

## Phase 5 — Optimization

...

## Phase 6 — Agentic AI

...

## Phase 7 — Simulation Lab and Reporting

...

## Phase 8 — UX, Testing, and Deployment

...
```

Do not mark a task complete because code was merely written. Mark it `[x]` only after its acceptance criteria have been checked and the relevant tests or manual verification have passed. If verification has not been performed, keep it in progress or mark it as needing verification.

### C. `CHANGELOG.md` — Verified Work History

Record meaningful project changes in reverse chronological order.

Each entry should include:

- Date.
- Summary of the change.
- Files added, modified, or removed.
- Important implementation decisions.
- Tests and commands executed.
- Test outcomes.
- Known follow-up work.

Do not add speculative entries or claim tests passed if they were not run.

## 22.3 Mandatory Update Protocol After Every Work Session

At the end of every meaningful implementation session, the current AI agent must:

1. Inspect the actual files changed.
2. Run relevant tests, linting, or application checks.
3. Record exactly what was implemented.
4. Record what remains incomplete.
5. Update the relevant task statuses in `TODO.md`.
6. Update `CHANGELOG.md` with verified changes.
7. Update `AGENT_HANDOFF.md` with the current state.
8. Identify blockers and decisions that are still open.
9. Write one precise next action for the next agent.
10. Confirm that the handoff files agree with the repository.

The handoff must be updated **before the agent stops, switches tasks, or reports that the work session is complete**.

If a test cannot be run, state why and record it as unverified. Never hide a failure or convert an unverified result into a successful status.

## 22.4 Mandatory Protocol When Context or Tokens Are Running Low

When the current AI agent detects that its available context or token budget is becoming insufficient, it must stop starting large new tasks and prepare a handoff.

It must:

1. Finish or safely pause the current operation.
2. Avoid leaving partially written or corrupted files.
3. Save all completed work.
4. Update `TODO.md`, `CHANGELOG.md`, and `AGENT_HANDOFF.md`.
5. Record any incomplete implementation and the exact point where work stopped.
6. Record the last successful test and any failing test.
7. Record the exact next command or next coding action, if known.
8. Provide a concise final handoff message pointing to `AGENT_HANDOFF.md`.

Do not attempt to finish an entire phase merely because the context is running low. Preserve a clean, testable state and transfer the remaining work.

## 22.5 Mandatory Instructions for the Next AI Agent

Every new AI agent taking over this repository must follow this sequence:

### Step 1 — Read Before Editing

Read these files first:

1. `AGENT_HANDOFF.md`
2. `TODO.md`
3. `CHANGELOG.md`
4. `PROJECT_BLUEPRINT.md` or the existing master specification.

Then inspect the repository and compare the documentation with the actual code.

### Step 2 — Verify the Current State

Before implementing anything:

- Inspect the current Git status, if Git is available.
- Inspect the relevant source files.
- Check whether the previous agent's claimed implementation exists.
- Run the relevant tests or application checks when practical.
- Identify unfinished or broken work.
- Check for changes made after the last handoff.

Do not trust a TODO checkbox without verifying it when the task is important to the next implementation step.

### Step 3 — Resume, Do Not Restart

- Continue from the latest verified state.
- Do not recreate files that already exist and work.
- Do not overwrite working code without a clear reason.
- Do not repeat completed tasks.
- Preserve established interfaces and data schemas unless a documented change is necessary.
- Avoid broad refactoring unrelated to the current task.
- If the handoff conflicts with the code, treat the repository as the source of truth, investigate, and correct the documentation.

### Step 4 — Select the Next Task

Choose the highest-priority unblocked task whose dependencies are satisfied.

Before implementation:
- State the selected Task ID.
- Read its acceptance criteria.
- Identify the files likely to be affected.
- Check whether another module depends on the expected interface.

If a critical design decision is missing, document the question and choose a conservative, reversible implementation only when appropriate.

### Step 5 — Implement and Verify

- Implement the smallest coherent change.
- Follow the architecture and constraints in the master specification.
- Add or update tests.
- Run relevant checks.
- Fix regressions caused by the change.
- Record actual outcomes.

### Step 6 — Update the Handoff

Before ending the session, update all three tracking files and leave a precise next step for the following agent.

## 22.6 Task Completion Definition

A task is complete only when all applicable conditions are met:

- The implementation exists in the repository.
- It follows the documented architecture.
- Inputs and edge cases are handled.
- Relevant tests have been added or updated.
- Relevant tests have been executed.
- The results are recorded accurately.
- The UI or workflow has been checked when applicable.
- Documentation is updated.
- No known regression introduced by the task remains unresolved.

A feature that is visually present but has no working backend behavior must not be marked complete. A button that does nothing, placeholder chart, mocked agent response, or hardcoded optimizer result is not a completed functional feature.

## 22.7 Definition of Done for an Entire Module

A module may be marked complete only when:

1. Its required functionality is implemented.
2. Its expected inputs and outputs are defined.
3. It integrates with dependent modules.
4. Validation and error handling are implemented.
5. Automated tests pass.
6. The relevant UI workflow is usable.
7. Its limitations are documented.
8. The module's TODO tasks are verified and closed.

## 22.8 Handoff Quality Checklist

Before transferring the project, the current agent must check:

- [ ] `AGENT_HANDOFF.md` exists and reflects the current repository.
- [ ] `TODO.md` contains all known remaining tasks.
- [ ] Completed tasks are verified, not merely attempted.
- [ ] In-progress tasks identify the exact stopping point.
- [ ] Blocked tasks explain the blocker.
- [ ] `CHANGELOG.md` records the latest meaningful work.
- [ ] Run and test commands are documented.
- [ ] Required secret names are documented without secret values.
- [ ] Known bugs and limitations are listed.
- [ ] The next recommended task is specific and actionable.
- [ ] No claim of successful testing is unsupported.
- [ ] The next agent can continue without asking the previous agent what happened.

## 22.9 Reusable Instruction to Give Any AI Coding Agent

Use the following instruction as the persistent development rule when working on this project:

> You are working on the Smart 5G Network Resource Management System repository. Before making any code changes, read `AGENT_HANDOFF.md`, `TODO.md`, `CHANGELOG.md`, and the master project blueprint. Inspect the actual repository and verify the current implementation instead of assuming that the documentation is correct.
>
> Your responsibility includes maintaining project continuity. You must create and keep `AGENT_HANDOFF.md`, `TODO.md`, and `CHANGELOG.md` updated. The human developer must not have to manually maintain the TODO list or explain what previous agents completed.
>
> Work incrementally. Select the highest-priority unblocked task, follow its acceptance criteria, implement it, and run the relevant tests. Do not mark a task complete until its implementation has been verified. Record failed or skipped tests honestly.
>
> At the end of every meaningful session, update the three tracking files with completed work, in-progress work, remaining tasks, blockers, changed files, test results, and one precise next action. If your context or token budget is running low, prepare the handoff immediately rather than starting a large new task.
>
> A future AI agent must be able to read the handoff files, inspect the repository, verify the state, and continue without repeating completed work or relying on conversation history.
>
> Preserve the project's non-negotiable constraints: software-only implementation, no hardware, no real 5G network connection, no private server, Groq API for optional Agentic AI orchestration, and deployment compatibility with Streamlit Community Cloud Free Plan. The simulator, prediction, optimization, validation, and reporting core must remain usable when Groq is unavailable.
>
> Never claim that a feature, test, or deployment works unless you have actually verified it. Keep the repository in a clean, understandable, and transferable state.

## 22.10 Final Handoff Message Format

At the end of a session, the agent should provide a concise summary in this format:

```text
SESSION HANDOFF

Current phase:
[Phase name]

Completed and verified:
- [Task ID] — [Short description]
- [Task ID] — [Short description]

Still in progress:
- [Task ID] — [Exact stopping point]

Not started / remaining:
- [Next important Task ID] — [Description]

Tests:
- Command: [command]
- Result: [passed / failed / not run]
- Notes: [relevant details]

Known blockers:
- [Blocker or None]

Files changed:
- [Path]
- [Path]

Next recommended action:
[One specific action the next agent should perform]

Read first:
- AGENT_HANDOFF.md
- TODO.md
- CHANGELOG.md
- Project blueprint
```

**The handoff files are the project's memory. Conversation history is optional; repository documentation is mandatory.**
