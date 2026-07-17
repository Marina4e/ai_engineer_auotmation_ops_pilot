# Architecture

## Design goals

OpsPilot separates probabilistic suggestions from deterministic authorization. The model may classify, draft and propose; application code validates, authorizes and executes.

## Components

```mermaid
flowchart TB
  subgraph Interface
    UI["Jinja operator UI"]
    API["FastAPI REST API"]
  end
  subgraph Application
    CS["CaseService"]
    WF["WorkflowService"]
    RS["RetrievalService"]
    AS["ApprovalService"]
  end
  subgraph AI
    FP["FakeLLMProvider"]
    RP["OpenAI-compatible provider"]
    PS["Pydantic schemas"]
  end
  subgraph Safety
    PE["Policy engine"]
    TR["Tool registry"]
  end
  subgraph Infrastructure
    PG[("PostgreSQL / SQLite")]
    RD[("Redis")]
    CW["Celery worker"]
  end
  UI --> CS
  API --> CS
  CS --> PG
  API --> RD --> CW --> WF
  WF --> FP
  WF --> RP
  FP --> PS
  RP --> PS
  WF --> RS --> PG
  WF --> PE --> TR --> PG
  AS --> PE
  AS --> TR
```

## Workflow state machine

```mermaid
stateDiagram-v2
  [*] --> RECEIVED
  RECEIVED --> CLASSIFYING
  CLASSIFYING --> RETRIEVING_CONTEXT
  RETRIEVING_CONTEXT --> DRAFTING_RESPONSE
  DRAFTING_RESPONSE --> WAITING_FOR_APPROVAL: risky tool
  DRAFTING_RESPONSE --> EXECUTING_ACTION: safe tool
  WAITING_FOR_APPROVAL --> EXECUTING_ACTION: approved
  WAITING_FOR_APPROVAL --> ESCALATED_TO_HUMAN: rejected
  EXECUTING_ACTION --> COMPLETED
  EXECUTING_ACTION --> ESCALATED_TO_HUMAN: insufficient context
  CLASSIFYING --> FAILED
  RETRIEVING_CONTEXT --> FAILED
  DRAFTING_RESPONSE --> FAILED
  EXECUTING_ACTION --> FAILED
```

State is committed after every transition. Celery can deliver a task again, but `AutomationRun.status` prevents a completed workflow from restarting. Tool execution uses a unique `{run_id}:{tool_name}` idempotency key.

## Retrieval

TXT and text-based PDF documents are sanitized and split into overlapping chunks. The local baseline stores normalized token vectors as JSON and performs cosine similarity in application code. It is intentionally inspectable and dependency-light. A production evolution would store dense embeddings in pgvector and apply metadata filtering in SQL.

## Runtime modes

| Mode | Queue | Database | Intended use |
|---|---|---|---|
| `inline` | none | SQLite | tests and evaluation |
| `background` | FastAPI background task | SQLite | simplest local demo |
| `celery` | Redis + Celery | PostgreSQL | Docker portfolio demo |

