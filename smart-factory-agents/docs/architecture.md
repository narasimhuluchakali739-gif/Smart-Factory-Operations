# Architecture

```mermaid
flowchart LR
    SIM[Machine simulator\nCNC · Robot · Conveyor] -->|SensorReading| BUS[Async topic message bus]
    BUS --> MON[Monitoring Agent\nthreshold + rolling z-score]
    MON -->|Anomaly| BUS
    BUS --> PRED[Predictive Intelligence Agent\ntrend · failure risk · RUL]
    PRED -->|PredictionReport| BUS
    BUS --> DEC[Decision-Making Agent\nbusiness rules + rationale]
    KB[Markdown maintenance docs] --> RAG[Retriever\nNVIDIA embeddings or TF-IDF]
    RAG --> DEC
    DEC <-->|optional JSON request| NIM[NVIDIA NIM\nNemotron]
    DEC -->|Recommendation| BUS
    BUS --> ORCH[Execution & Orchestration Agent\nincident state machine + audit]
    ORCH -->|critical/high| HUMAN[Human approval API]
    HUMAN --> ORCH
    ORCH -->|approved workflow| API[Mock connected-system adapter]
    API -->|speed / stop feedback| SIM
    ORCH -->|Alert + ActionResult| BUS
    BUS --> SSE[FastAPI SSE + dashboard]
    ORCH -->|incident updates| USD[OpenUSD factory.usda]
    USD -. live deployment path .-> OMNI[Omniverse Kit / Nucleus]
    NE[NeMo Agent Toolkit\nGuardrails · Evaluator] -. proposed .-> ORCH
    ISAAC[Isaac Sim\nproposed simulation upgrade] -. proposed .-> SIM
```

Every bus event is a Pydantic `BusMessage` envelope with an ID, timestamp, sender, receiver, message type, payload, and correlation ID. Domain payloads are also Pydantic models. The in-memory bus keeps a bounded event history and broadcasts messages to the SSE stream.

The four agents are separate asynchronous consumers. Their shared short-term memory is partitioned by machine. A correlation ID links the sensor event through prediction, recommendation, approval, execution, and alert publication.

The diagram distinguishes the running prototype from future NVIDIA ecosystem integrations. The optional NIM client and OpenUSD file writer are implemented. NeMo Agent Toolkit, NeMo Guardrails, NeMo Evaluator, live Omniverse connectivity, and Isaac Sim are proposed.
