# Smart Factory Operations

Smart Factory Operations is a Python prototype for monitoring factory machines and coordinating maintenance responses with a set of cooperating AI-style agents. It simulates sensor readings, detects unusual conditions, estimates failure risk, retrieves relevant maintenance notes, recommends an action, and presents incidents in a live dashboard.

The runnable application lives in [`smart-factory-agents/`](smart-factory-agents/). It is designed for demonstrations, learning, and exploring a human-guided factory operations workflow. It does not control real industrial equipment.

## Project overview

The prototype simulates three assets: `CNC-01`, `ROBOT-ARM-02`, and `CONVEYOR-03`. Every second, each asset publishes readings for temperature, vibration, motor current, RPM, and pressure. The readings move through an asynchronous message bus as typed events.

When a reading looks unusual, the monitoring agent emits an anomaly. The predictive agent uses recent readings to estimate risk and remaining useful life. The decision agent applies business rules, looks up relevant maintenance guidance, and can ask an optional NVIDIA NIM Nemotron model to write a concise rationale. The orchestrator creates an incident, requests operator approval for high- and critical-severity actions, and records the outcome. A browser dashboard displays the machine readings, incidents, agent events, and a local OpenUSD factory twin.

## Main capabilities

- **Live machine simulation:** view sensor readings and temperature history for three simulated machines.
- **Anomaly detection:** detect threshold violations and unusual changes against a rolling history.
- **Predictive maintenance demonstration:** calculate a trend, a failure-risk estimate, and an illustrative remaining-useful-life estimate.
- **Maintenance knowledge retrieval:** retrieve relevant Markdown guidance from the local `knowledge_base/` directory using NVIDIA embeddings when configured, with local TF-IDF retrieval as a fallback.
- **Rule-based recommendations:** select a maintenance action from the observed metric and severity. The optional language model supplies a rationale; business rules choose the action.
- **Human-guided response:** send high- and critical-severity recommendations to an operator for approval or rejection.
- **Incident timeline and event feed:** follow each incident through detection, analysis, recommendation, approval, and execution or rejection.
- **Mock factory integrations:** record a maintenance ticket and operator notification, and feed simulated speed-reduction or stop actions back into the simulator.
- **OpenUSD twin:** write machine and incident state to `smart-factory-agents/twin/factory.usda`, using `pxr` when available or an ASCII USDA fallback.
- **Offline demo mode:** run without NVIDIA credentials; the project uses deterministic mock responses and local retrieval.

## Benefits of the project

- **Makes the full workflow easier to understand.** Telemetry, analysis, maintenance guidance, operator approval, and action results appear in one demonstrable flow.
- **Separates responsibilities.** Monitoring, prediction, decision-making, and orchestration are separate agents connected by typed events, so each part can be inspected and extended independently.
- **Shows where maintenance guidance comes from.** Recommendations can include the names of the local reference documents used by retrieval.
- **Keeps people in the decision loop.** High- and critical-severity actions wait for an operator in the prototype dashboard.
- **Supports repeatable experiments.** The simulator and offline mock mode make it possible to demonstrate fault scenarios without factory equipment or hosted model credentials.
- **Provides a visual overview.** The dashboard and OpenUSD stage offer a quick view of machine conditions and incident severity.
- **Gives developers a starting point for integration work.** The mock connected-system adapter illustrates where a CMMS, notification service, or approved control interface could be connected later.

## Example use cases

- Demonstrate a multi-agent predictive-maintenance workflow to students, engineers, or stakeholders.
- Explore how an operator approval step can fit into an automated incident workflow.
- Try anomaly and fault scenarios against synthetic sensor data.
- Prototype dashboard, message-bus, maintenance-knowledge, or digital-twin ideas before building a plant-specific system.
- Exercise a local demo and API without sending data to an external model service.

## How the workflow works

```mermaid
flowchart LR
    SIM[Machine simulator] --> BUS[Async message bus]
    BUS --> MON[Monitoring agent]
    MON -->|Anomaly| BUS
    BUS --> PRED[Predictive agent]
    PRED -->|Risk and trend| BUS
    BUS --> DEC[Decision agent]
    KB[Maintenance notes] --> RAG[Knowledge retrieval]
    RAG --> DEC
    NIM[Optional NVIDIA NIM] -. rationale .-> DEC
    DEC -->|Recommendation| BUS
    BUS --> ORCH[Orchestrator]
    ORCH -->|High or critical| HUMAN[Operator approval]
    HUMAN --> ORCH
    ORCH --> MOCK[Mock factory integrations]
    MOCK --> SIM
    ORCH --> DASH[Dashboard and event stream]
    ORCH --> USD[Local OpenUSD twin]
```

NeMo Agent Toolkit, NeMo Guardrails, NeMo Evaluator, live Omniverse connectivity, and Isaac Sim are possible future extensions; they are not active parts of the current application. More detail is available in [`architecture.md`](smart-factory-agents/docs/architecture.md), [`workflow.md`](smart-factory-agents/docs/workflow.md), and [`technology_mapping.md`](smart-factory-agents/docs/technology_mapping.md).

## Requirements

- Python 3.11 or newer
- Windows PowerShell, macOS Terminal, or a Linux shell
- Internet access only if you need to install Python packages or enable NVIDIA NIM calls

## Installation and startup

Run these commands from the repository root. The application source and requirements file are in the `smart-factory-agents` directory.

### Windows PowerShell

```powershell
cd smart-factory-agents
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python -m app.main
```

If PowerShell blocks activation of the virtual environment, use the Python executable directly instead:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -m app.main
```

### macOS or Linux

```bash
cd smart-factory-agents
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
python -m app.main
```

When the server starts, open <http://127.0.0.1:8000>. The interactive API reference is available at <http://127.0.0.1:8000/docs>.

## Using the dashboard

1. Start the application and open the dashboard in your browser.
2. Review the simulated machine cards and live temperature histories.
3. Select a machine and fault type, then choose **Inject fault**. Available faults are `overheating`, `bearing_wear`, and `overcurrent`.
4. Watch the agent conversation and incident panel as the system detects the fault and prepares a recommendation.
5. Approve or reject a high- or critical-severity incident from its incident card. Lower-severity recommendations may execute automatically according to the current rules.
6. Review the resulting incident timeline, machine status, event feed, and digital-twin state.

For a quick demonstration, `CONVEYOR-03` with `overcurrent` produces a high-severity incident that waits for operator approval.

## HTTP API

The FastAPI application also exposes the workflow through these routes:

| Method and route | Purpose |
| --- | --- |
| `GET /` | Serve the dashboard |
| `GET /docs` | Open the interactive API reference |
| `GET /machines` | Read current simulated machine values and actions |
| `POST /faults` | Inject a supported fault |
| `GET /incidents` | List incidents and their timelines |
| `POST /incidents/{incident_id}/approve` | Approve a pending incident |
| `POST /incidents/{incident_id}/reject` | Reject a pending incident |
| `GET /events` | Subscribe to agent events using server-sent events |
| `GET /status` | Check model, embedding, and twin modes |
| `GET /twin` | Read the current twin backend and machine state |

Example PowerShell request to inject a fault:

```powershell
Invoke-RestMethod `
  -Uri http://127.0.0.1:8000/faults `
  -Method Post `
  -ContentType 'application/json' `
  -Body '{"machine_id":"CONVEYOR-03","fault_type":"overcurrent"}'
```

The response includes the machine and fault type. After the agents process the readings, use `GET /incidents` to find an incident ID and then call its approval or rejection route if it is waiting for a decision.

## Configuration

The starter file is `smart-factory-agents/.env.example`. Copy it to `.env` before startup. The starter configuration sets `MOCK_MODE=true`, so the app runs without an NVIDIA API key. The `.env` file is ignored by Git.

| Setting | Purpose |
| --- | --- |
| `NVIDIA_API_KEY` | Optional key for NVIDIA NIM hosted model calls |
| `MOCK_MODE` | Set to `true` for deterministic offline responses; set to `false` to allow NIM calls when a key is configured |
| `LLM_MODEL` | NVIDIA NIM chat model identifier |
| `EMBED_MODEL` | NVIDIA NIM embedding model identifier |
| `TICK_INTERVAL_SECONDS` | Time between simulated telemetry updates |
| `MEMORY_WINDOW` | Number of recent readings retained per machine |
| `ANOMALY_COOLDOWN_SECONDS` | Minimum time before repeating an anomaly for the same machine and metric |
| `LLM_RETRIES` | Number of retries after a failed NIM request |
| `RAG_TOP_K` | Number of maintenance-note chunks returned by retrieval |
| `TWIN_PATH` | Output path for the generated USDA twin file |

To enable NVIDIA NIM, add your key to `.env` and set `MOCK_MODE=false`. The current default model IDs are shown in `.env.example` and can be changed to models enabled for your account. If NIM is unavailable or a request fails, the app falls back to its mock rationale and local TF-IDF retrieval.

## Run the demo and tests

From `smart-factory-agents/`, run the end-to-end HTTP demo in mock mode:

```powershell
python -m scripts.demo_smoke
```

Run the existing test suite with:

```powershell
python -m pytest -q
```

The demo checks the fault-to-approval-to-execution path using the in-process API. Tests cover the message bus, simulator, agents, API, retrieval fallback, incident actions, and twin output.

## Repository structure

```text
.
├── README.md
└── smart-factory-agents/
    ├── app/
    │   ├── agents/          # Monitoring, prediction, decisions, orchestration
    │   ├── llm/             # Optional NVIDIA NIM client and fallback
    │   ├── rag/             # Embeddings and maintenance-note retrieval
    │   ├── simulator/       # Synthetic machines, faults, and action feedback
    │   ├── twin/            # OpenUSD stage writer
    │   ├── bus.py           # Typed asynchronous message bus
    │   ├── config.py        # Environment-based settings
    │   └── main.py          # FastAPI app and runtime setup
    ├── dashboard/           # Browser dashboard
    ├── docs/                # Architecture, workflow, and demo notes
    ├── knowledge_base/      # Maintenance and safety Markdown references
    ├── scripts/             # Runnable demo script
    ├── tests/               # Automated test suite
    ├── twin/                # Generated factory.usda output
    ├── requirements.txt
    └── .env.example
```

## Current limits and safe use

This project is a demonstration prototype. Its readings and faults are synthetic. Anomaly thresholds are examples, and predictive risk and remaining-useful-life values come from simple trend calculations; they have not been validated for real equipment. The connected-system adapter records mock tickets and actions rather than communicating with a CMMS, PLC, SCADA system, or machine controller. The OpenUSD stage is written locally and is not connected to Omniverse or Nucleus.

The dashboard has no authentication or role-based authorization, and incident state is held in application memory. Do not use the current application to operate equipment or make real maintenance or safety decisions. A real deployment would require plant-specific validation, security and access controls, durable storage, tested safety interlocks, production integrations, and review by qualified engineering and operations teams.

## More documentation

- [Architecture](smart-factory-agents/docs/architecture.md)
- [Incident workflow](smart-factory-agents/docs/workflow.md)
- [Technology mapping](smart-factory-agents/docs/technology_mapping.md)
- [Project ecosystem and extension ideas](smart-factory-agents/docs/ecosystem.md)
- [Short demo script](smart-factory-agents/docs/demo_script.md)
