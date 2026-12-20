# NVIDIA and simulation technology mapping

| Technology | Where it is used | Why it fits | Status |
| --- | --- | --- | --- |
| NVIDIA NIM | `app/llm/client.py` and `app/rag/embedder.py`, using the OpenAI-compatible API | Gives the decision flow an optional hosted inference and embedding path | Implemented |
| Nemotron | Configurable chat model in the decision-agent rationale step, default `nvidia/nemotron-3.5-lightning-30b-a3b` | Provides a natural-language explanation grounded in business rules and retrieved notes | Implemented |
| NVIDIA Embedding Models | Configurable NIM embedding model in the RAG embedder, default `nvidia/nemotron-3.5-embed-1b` | Embeds maintenance-document chunks and user queries for cosine retrieval | Implemented |
| NeMo Agent Toolkit | Could add agent tracing, profiling, orchestration experiments, and evaluation around the four consumers | Helps evaluate agent paths and performance as the prototype becomes a larger system | Proposed |
| NeMo Guardrails | Could validate model responses and constrain action/rationale content before recommendations are emitted | Adds explicit conversational and action-safety policy checks | Proposed |
| NeMo Evaluator | Could measure model and agent quality against labeled incidents and expected safe decisions | Supports repeatable evaluation before deployment | Proposed |
| Omniverse | Could host a live, shared factory visualization and connect the digital twin to operational systems | Provides a collaborative industrial visualization surface | Proposed |
| OpenUSD | `app/twin/usd_twin.py` authors `twin/factory.usda` with machine prims, attributes, colors, and incident markers | Stores an interoperable, inspectable scene representation of the simulated factory | Implemented |
| Isaac Sim | Could replace or augment synthetic telemetry with physics-informed robotic and industrial simulation | Enables richer equipment, sensor, and environment simulation | Proposed |

The NIM and embedding rows describe optional integrations. The automated test suite exercises offline fallback by default. It does not call NVIDIA endpoints. Nemotron model IDs and hosted endpoint access should be checked against the target NVIDIA account before deployment. NVIDIA's current [chat model listing](https://build.nvidia.com/nvidia/nemotron-3.5-lightning-30b-a3b) and [embedding API reference](https://build.nvidia.com/nvidia/nemotron-3_5-embed-1b/apireference) document the configured defaults.
