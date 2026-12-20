# Smart Factory Agentic AI Prototype

A runnable Python prototype that streams simulated factory telemetry through four cooperating agents. It detects abnormal readings, estimates failure risk, retrieves maintenance guidance, recommends actions, and puts high- and critical-severity actions behind a human approval gate. A local USD stage reflects incident state.

## Architecture at a glance

The simulator publishes typed Pydantic message envelopes on an asyncio topic bus. Monitoring and predictive agents add machine context to rolling memory. The decision agent applies fixed business rules and retrieves maintenance notes. It can ask an NVIDIA NIM Nemotron model to refine the rationale. The orchestrator tracks each correlation ID, publishes alerts, waits for approval when required, and invokes a mock integration adapter. Machine speed and stop actions feed back into the simulator. The stage writer updates `twin/factory.usda` with machine state and alert markers.

The NIM and embedding integrations are optional. Without a key, with `MOCK_MODE=true`, or after an API failure, the prototype uses deterministic rule-based responses and local TF-IDF retrieval.

## Setup

Python 3.11 or newer is required. From the repository directory run:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

The one-command run step is:

```powershell
python -m app.main
```

Open `http://127.0.0.1:8000` in a browser. The dashboard and three simulated machines start with the API. The generated OpenUSD file is saved to `twin/factory.usda`.

On macOS or Linux, use `source .venv/bin/activate` instead of the PowerShell activation command.

## NVIDIA NIM configuration

The sample `.env` runs in offline mock mode. To enable hosted NVIDIA calls, set `NVIDIA_API_KEY`, set `MOCK_MODE=false`, and select the model IDs available to your account.

```dotenv
NVIDIA_API_KEY=your-key
MOCK_MODE=false
LLM_MODEL=nvidia/nemotron-3.5-lightning-30b-a3b
EMBED_MODEL=nvidia/nemotron-3.5-embed-1b
```

The default chat model identifier is listed on NVIDIA's [Nemotron 3.5 Lightning NIM page](https://build.nvidia.com/nvidia/nemotron-3.5-lightning-30b-a3b). The default embedding identifier and its passage/query modes are documented on the [Nemotron 3.5 Embed API reference](https://build.nvidia.com/nvidia/nemotron-3_5-embed-1b/apireference). Model endpoint availability can vary by account and deployment. A failed call logs the fallback and switches the LLM to deterministic mock logic. Embedding failures switch retrieval to TF-IDF.

Other settings are `TICK_INTERVAL_SECONDS`, `MEMORY_WINDOW`, `ANOMALY_COOLDOWN_SECONDS`, `LLM_MODEL`, `EMBED_MODEL`, `LLM_RETRIES`, `RAG_TOP_K`, and `TWIN_PATH`. Secrets are only read from environment or `.env` and are not committed.

## Demo scenario

1. Start the app in mock mode and open the dashboard.
2. Choose `CONVEYOR-03`, select `Overcurrent`, and press **Inject fault**.
3. Watch the monitoring agent emit an anomaly, the predictive agent estimate risk, and the decision agent cite the overcurrent and safety notes.
4. The incident appears as awaiting approval. Approve it from the dashboard.
5. The orchestrator creates a mock maintenance ticket, reduces machine speed, and records an operator notification. The simulator's next readings reflect the lower speed.
6. The OpenUSD twin shows the machine and incident marker in red for high-severity conditions.

The same workflow can be exercised through `POST /faults`, `GET /incidents`, and `POST /incidents/{id}/approve`.

## API

| Route | Purpose |
| --- | --- |
| `GET /` | Dashboard |
| `GET /machines` | Latest machine readings and controls |
| `POST /faults` | Inject a named fault using `machine_id` and `fault_type` |
| `GET /incidents` | Incident state and timeline |
| `POST /incidents/{id}/approve` | Approve a pending action |
| `POST /incidents/{id}/reject` | Reject a pending action |
| `GET /events` | Server-sent event stream of agent messages |
| `GET /status` | LLM, embedding, and twin modes |
| `GET /twin` | Current digital twin machine state |

## Tests

Run the full suite with:

```powershell
python -m pytest -q
```

Run the full dashboard/API scenario from a terminal in deterministic mock mode with:

```powershell
python -m scripts.demo_smoke
```

Tests cover message exchange, injected sensor values, monitoring and prediction, RAG fallback, mock LLM behavior, human approval and execution, API endpoints, and USD updates. If `pxr` is installed, the twin test opens and inspects the generated stage. `usd-core` is included in `requirements.txt`.

## Project structure

```text
app/agents/       monitoring, predictive, decision, and orchestration agents
app/simulator/    machine baselines, faults, and feedback controls
app/llm/          OpenAI-compatible NVIDIA NIM client
app/rag/          embedding adapter, TF-IDF fallback, and retriever
app/twin/         OpenUSD stage writer
dashboard/        plain HTML, CSS, and JavaScript interface
knowledge_base/   maintenance and safety Markdown notes
tests/            unit, API, and end-to-end tests
docs/             diagrams, technology mapping, and demo script
```

## Limitations and future work

- The connected-system adapter is a local mock. It does not control industrial equipment or create tickets in a CMMS.
- Sensor values and fault progression are synthetic. The trend/RUL estimate is a simple linear extrapolation and is not validated for operational maintenance.
- The default application path uses local memory and a local stage file. It does not connect to a live USD Composer, Omniverse Kit, or Nucleus session.
- NeMo Agent Toolkit evaluation, guardrails, and production observability are proposed extensions. They are not installed or used by this prototype.
- The browser dashboard is a development interface. It has no user authentication, role-based approval authorization, or production deployment hardening.
- A production design needs plant-specific thresholds, validated safety interlocks, secure approval identity, durable storage, monitoring, and engineering review.

See `docs/architecture.md`, `docs/workflow.md`, `docs/technology_mapping.md`, `docs/ecosystem.md`, and `docs/demo_script.md` for more detail.
