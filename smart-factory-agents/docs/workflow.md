# Incident workflow

```mermaid
sequenceDiagram
    participant M as Machine simulator
    participant B as Async message bus
    participant Mon as Monitoring Agent
    participant Pred as Predictive Agent
    participant Dec as Decision Agent
    participant Rag as RAG retriever
    participant Nim as NVIDIA NIM or mock
    participant Orch as Orchestrator
    participant Human as Operator dashboard
    participant API as Mock factory systems
    participant Twin as OpenUSD twin

    M->>B: sensor.readings · SensorReading
    B->>Mon: SensorReading
    Mon->>Mon: thresholds + rolling z-score + cooldown
    Mon->>B: factory.anomalies · Anomaly
    B->>Pred: Anomaly
    Pred->>Pred: trend slope + failure probability + RUL
    Pred->>B: factory.predictions · PredictionReport
    B->>Dec: PredictionReport
    Dec->>Rag: retrieve metric, severity, and trend context
    Rag-->>Dec: ranked maintenance chunks and source names
    Dec->>Nim: JSON rationale request, if enabled
    Nim-->>Dec: JSON rationale or deterministic mock response
    Dec->>B: factory.recommendations · Recommendation
    B->>Orch: Recommendation with correlation ID
    Orch->>Orch: DETECTED → ANALYSED → RECOMMENDED
    alt high or critical severity
        Orch->>Orch: AWAITING_APPROVAL
        Orch->>B: factory.approvals · ApprovalRequest
        Orch->>B: factory.alerts · Alert
        B-->>Human: SSE incident card and approval buttons
        Human->>Orch: POST approve or reject
        alt approved
            Orch->>API: maintenance ticket + selected action + notification
            API->>M: reduce speed or stop machine
            Orch->>Orch: EXECUTED + audit record
            Orch->>B: factory.actions · ActionResult
            Orch->>B: factory.alerts · Alert
        else rejected
            Orch->>Orch: REJECTED + audit record
            Orch->>B: factory.alerts · Alert
        end
    else low or medium severity
        Orch->>API: automatic action workflow
        Orch->>Orch: EXECUTED + audit record
        Orch->>B: factory.actions · ActionResult
        Orch->>B: factory.alerts · Alert
    end
    Orch->>Twin: update machine attributes + alert marker
    B-->>Human: SSE agent conversation and incident updates
```

The prototype uses a linear regression slope over recent one-second readings. The displayed remaining useful life extrapolates toward a configured metric limit. It is explanatory demo logic, not a validated prognostics model.
