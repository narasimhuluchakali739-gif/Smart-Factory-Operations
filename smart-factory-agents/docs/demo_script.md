# Two-to-three-minute demo script

## 0:00–0:30 — Architecture

Show the architecture diagram. Explain that sensor events move through monitoring, prediction, decision, and orchestration agents on a typed asynchronous bus. Point out that the LLM and embedding calls are optional and the offline path is deterministic.

## 0:30–0:55 — Start the prototype

Run `python -m app.main` and open `http://127.0.0.1:8000`. Show the three machines, live temperature charts, MOCK banner, event feed, and top-down twin status.

## 0:55–1:25 — Inject an abnormal condition

Select `CONVEYOR-03` and inject an overcurrent fault. Show the monitoring event and predictive report in the agent feed. Explain that the prediction uses a simple trend slope and risk estimate. Show the decision agent's action and source notes.

## 1:25–1:55 — Human approval and execution

Open the incident card and explain why the high-severity recommendation is waiting. Approve it. Show the incident timeline advance to EXECUTED, then note that the mock adapter records a maintenance ticket, reduces machine speed, and notifies the operator.

## 1:55–2:20 — OpenUSD twin

Show the twin status panel and `twin/factory.usda`. Explain that the machine prim contains status, temperature, vibration, severity, and last action attributes, while each incident adds an alert marker. Open the file in USD Composer to inspect the scene when available.

## 2:20–2:45 — Repository and next steps

Show the tests and documentation. Call out the limits clearly: simulated readings, mock connected systems, local-file twin updates, and optional NIM calls. Mention proposed next steps such as CMMS integration, plant-validated thresholds, NeMo evaluation and guardrails, and live Omniverse or Isaac Sim integration.
