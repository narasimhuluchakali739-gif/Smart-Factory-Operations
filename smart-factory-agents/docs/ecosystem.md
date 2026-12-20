# Evolving toward a semi-autonomous manufacturing ecosystem

This prototype demonstrates the shape of a manufacturing agent ecosystem. Each specialized agent consumes typed events and publishes findings through a topic-based bus. Machine-partitioned memory gives the monitoring and predictive agents recent context, while markdown maintenance references provide retrieved plant guidance to the decision agent.

The decision and execution boundary is explicit. Business rules select the action, retrieved context supplies relevant procedures, and an optional model provides a concise rationale. High- and critical-severity recommendations wait for an operator. Every recommendation, approval, rejection, and execution result is correlated and recorded in the local audit log.

The mock action adapter shows how an approved workflow can reach connected systems. A production adapter could create CMMS work orders, notify an operator platform, or request a control-system action through approved interfaces. Those systems need their own authentication, idempotency, retries, and safety interlocks.

The local OpenUSD stage reflects machine attributes and incident markers. A later deployment could publish to Omniverse Kit or a Nucleus server so engineering, operations, and maintenance teams inspect the same factory state. Isaac Sim could add more detailed equipment and sensor simulation. Both extensions need a defined synchronization and ownership model for the twin.

NeMo Agent Toolkit tracing and evaluation could help compare agent decisions against a reviewed incident dataset. NeMo Guardrails could check user/model text. Neither capability is active in the current code. Human approval and existing plant safety systems remain essential for any safety-related action.
