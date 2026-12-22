# AgencyFlow AI
### Agentic Client Intake, Qualification & Workflow Automation

AgencyFlow AI is a production-inspired, AI-powered client intake and qualification system designed for software agencies.

It automates the process of handling incoming client inquiries — from understanding project requirements and retrieving relevant business knowledge to validating requests, checking existing CRM records, preparing customer responses, and executing approved actions.

The system combines **AI agents, RAG, workflow automation, backend validation, CRM integration, and human-in-the-loop approval** to reduce repetitive operational work while keeping important business decisions under human control.

> **Project Type:** Internal Operator Demo / Production-Inspired Prototype  
> **Deployment:** Local Docker Compose Environment  
> **Data:** Synthetic Demo Data Only

---

## Table of Contents

- [The Problem](#the-problem)
- [Project Goals](#project-goals)
- [Key Features](#key-features)
- [System Architecture](#system-architecture)
- [End-to-End Workflow](#end-to-end-workflow)
- [Agentic Approach](#agentic-approach)
- [RAG and Knowledge Retrieval](#rag-and-knowledge-retrieval)
- [Backend and Business Validation](#backend-and-business-validation)
- [Human-in-the-Loop Approval](#human-in-the-loop-approval)
- [CRM and Email Integration](#crm-and-email-integration)
- [Technology Stack](#technology-stack)
- [Project Structure](#project-structure)
- [Local Setup](#local-setup)
- [Accessing Services](#accessing-services)
- [Security and Demo Limitations](#security-and-demo-limitations)
- [Future Improvements](#future-improvements)

---

## The Problem

Software agencies frequently receive client inquiries through different channels. Processing these inquiries manually involves several repetitive tasks:

- Understanding customer requirements.
- Checking whether the requested services are supported.
- Retrieving relevant company information and pricing guidelines.
- Identifying missing information and preparing clarification questions.
- Checking whether a customer already exists in the CRM.
- Creating and updating lead records.
- Preparing professional customer responses.
- Getting approval before sending external communications or performing important actions.

Handling these steps manually can be time-consuming and inconsistent.

AgencyFlow AI addresses this problem by introducing an agent-driven workflow that can retrieve relevant information, use available tools, validate business requirements, and prepare actions for human approval.

## Project Goals

The main objectives are to:

1. Automate repetitive client intake and qualification tasks.
2. Use an AI agent that can decide which resources or tools are needed.
3. Ground AI-generated decisions in company knowledge through RAG.
4. Keep deterministic business rules outside the LLM.
5. Prevent unnecessary CRM duplicates.
6. Require human approval before important external actions.
7. Maintain a structured and traceable workflow.
8. Run the complete demonstration environment locally through Docker Compose.

## Key Features

| Feature | Description |
|---|---|
| AI-Powered Intake | Understands incoming customer inquiries and project requirements. |
| Agentic Tool Selection | Allows the agent to use relevant resources and tools when needed. |
| RAG Knowledge Retrieval | Retrieves relevant company services and pricing information. |
| Structured AI Output | Normalizes agent responses into a predictable structure. |
| Business Validation | Uses FastAPI for deterministic validation and business rules. |
| Missing Information Detection | Identifies information that may need clarification. |
| Duplicate Detection | Checks existing CRM records before creating new records. |
| Human Approval | Allows an operator to approve or reject proposed actions. |
| CRM Automation | Creates or updates relevant records in EspoCRM. |
| Email Testing | Uses Mailpit to capture local test emails. |
| Local Infrastructure | Runs the services together using Docker Compose. |

---

## System Architecture

The system separates AI reasoning, workflow orchestration, deterministic backend logic, data storage, and external business operations.

```mermaid
flowchart TD
    A["Customer Inquiry"] --> B["Internal Operator Dashboard"]
    B --> C["FastAPI Backend"]
    C --> D["n8n Intake Workflow"]

    D --> E["Input Validation"]
    E --> F["AI Agent"]

    F <--> G["Company Knowledge / RAG"]
    G <--> H["Vector Database"]

    F <--> I["CRM Lookup"]
    F --> J["Structured Agent Output"]

    J --> K["Normalization & Validation"]
    K --> L["FastAPI Business Validation"]

    L --> M["Human Review & Approval"]

    M -->|Approved| N["CRM Operations"]
    M -->|Rejected| O["Stop / Reject Request"]

    N --> P["EspoCRM"]
    N --> Q["Email Workflow"]
    Q --> R["Mailpit"]

    C <--> S["PostgreSQL"]
```

### Architectural Responsibilities

| Component | Responsibility |
|---|---|
| Internal Dashboard | Provides the operator interface for submitting and reviewing inquiries. |
| FastAPI | Handles backend endpoints and deterministic business validation. |
| n8n | Orchestrates the intake, agent, validation, approval, and integration workflows. |
| AI Agent | Understands the inquiry and selects relevant resources or tools. |
| RAG / Vector Store | Retrieves relevant company knowledge. |
| PostgreSQL | Stores application-level records and n8n data in their respective databases. |
| Qdrant | Provides vector database infrastructure. |
| EspoCRM | Manages customer and sales-related CRM records. |
| Mailpit | Captures email messages in the local testing environment. |

---

## End-to-End Workflow

The following sequence describes the intended processing lifecycle.

```mermaid
sequenceDiagram
    actor Operator
    participant UI as Internal Dashboard
    participant API as FastAPI
    participant N8N as n8n
    participant Agent as AI Agent
    participant RAG as Knowledge Retrieval
    participant CRM as EspoCRM
    participant Human as Human Reviewer
    participant Mail as Mailpit

    Operator->>UI: Submit client inquiry
    UI->>API: Send inquiry
    API->>N8N: Trigger intake workflow

    N8N->>N8N: Validate and normalize input
    N8N->>Agent: Process inquiry

    Agent->>RAG: Retrieve relevant knowledge when needed
    RAG-->>Agent: Relevant company information

    Agent->>CRM: Check existing customer when needed
    CRM-->>Agent: CRM lookup result

    Agent-->>N8N: Structured analysis
    N8N->>API: Business validation
    API-->>N8N: Validation result

    N8N->>Human: Present proposed actions
    Human->>N8N: Approve or reject

    alt Approved
        N8N->>CRM: Create or update CRM records
        N8N->>Mail: Capture configured test email
        N8N-->>UI: Return execution result
    else Rejected
        N8N-->>UI: Return rejected status
    end
```

### Workflow Breakdown

**1. Inquiry Submission**

An operator submits a customer inquiry through the internal dashboard. The information can include:

- Customer name
- Email address
- Project requirements
- Optional budget information

**2. Initial Validation**

The request is checked before unnecessary AI processing. This helps identify invalid or incomplete input early.

**3. Agent-Based Analysis**

The AI agent interprets the inquiry, identifies the customer's requirements, and determines which available resources are relevant.

**4. Knowledge Retrieval**

When company information is needed, the agent can retrieve relevant knowledge, such as supported services and pricing guidelines.

**5. CRM Lookup**

The workflow checks for existing customer records to help prevent duplicate CRM entries.

**6. Structured Output and Business Validation**

The AI-generated result is normalized into a structured format and passed through deterministic backend validation.

**7. Human Review**

The operator reviews the analysis, validation results, and proposed customer response.

**8. Approved Execution**

After approval, the workflow proceeds with the configured CRM and email operations.

---

## Agentic Approach

A key architectural decision in AgencyFlow AI is using an agent-driven approach rather than forcing every inquiry through a fixed sequence of AI operations.

A traditional linear workflow might look like:

```mermaid
flowchart TD
    A["Inquiry"] --> B["Always Retrieve Knowledge"]
    B --> C["Always Query CRM"]
    C --> D["Always Generate Response"]
    D --> E["Execute Workflow"]
```

This can introduce unnecessary operations. For example, an inquiry may not require a knowledge retrieval operation or a CRM lookup at every stage.

AgencyFlow AI instead follows an agent-oriented approach:

```mermaid
flowchart TD
    A["Incoming Inquiry"] --> B["AI Agent"]
    B --> C{"What is needed?"}

    C -->|Company Information| D["Knowledge Retrieval"]
    C -->|Existing Customer Check| E["CRM Lookup"]
    C -->|Requirement Analysis| F["Analyze Requirements"]

    D --> G["Combine Relevant Results"]
    E --> G
    F --> G

    G --> H["Structured Output"]
    H --> I["Business Validation"]
```

The agent can use relevant tools according to the task instead of automatically executing every available operation.

### Why This Approach?

- Avoids unnecessary tool calls.
- Makes workflows more adaptable to different inquiry types.
- Separates reasoning from deterministic business operations.
- Helps manage unnecessary LLM usage.
- Keeps important actions behind explicit validation and approval.

**Important:** The AI agent handles reasoning and tool selection, while backend code remains responsible for deterministic business rules and validation.

---

## RAG and Knowledge Retrieval

AgencyFlow AI uses Retrieval-Augmented Generation (RAG) to provide the agent with relevant company-specific information.

Instead of relying entirely on the model's general knowledge, the system can retrieve relevant information from the agency's knowledge base.

### Example Knowledge

- Company services.
- Supported technologies and project types.
- Service availability.
- Pricing guidelines.
- Business-specific information.

### Retrieval Flow

```mermaid
flowchart TD
    A["Company Knowledge"] --> B["Document Processing"]
    B --> C["Text Chunks"]
    C --> D["Embedding Generation"]
    D --> E["Vector Storage"]

    F["Customer Inquiry"] --> G["Retrieval Query"]
    G --> H["Similarity Search"]
    E --> H
    H --> I["Relevant Context"]
    I --> J["AI Agent"]
    J --> K["Grounded Analysis"]
```

### Why RAG?

RAG helps the system:

- Retrieve company-specific information.
- Reduce reliance on unsupported model assumptions.
- Provide more relevant service and pricing information.
- Keep knowledge separate from workflow logic.
- Support updates to the knowledge base without redesigning the entire agent.

Qdrant is included in the local infrastructure for vector database functionality.

---

## Backend and Business Validation

FastAPI provides the custom backend layer for AgencyFlow AI.

The backend is responsible for deterministic operations that should not be left entirely to an LLM.

Examples include:

- Request validation.
- Business rule enforcement.
- Structured data handling.
- Workflow-related API communication.
- Backend persistence and application-level operations.

### Why FastAPI?

The system uses FastAPI because it provides:

- Python-based backend development.
- API endpoints for workflow integration.
- Structured request and response handling.
- Separation between business logic and AI reasoning.
- A clean integration point between n8n and custom backend functionality.

The backend is exposed inside the Docker environment for service-to-service communication.

---

## Human-in-the-Loop Approval

AgencyFlow AI follows a human-in-the-loop approach for important business operations.

AI-generated decisions should not automatically become external business actions without an opportunity for human review.

The operator can review:

- Inquiry classification.
- Retrieved knowledge sources.
- Validation results.
- Missing information.
- Proposed customer response.
- Proposed CRM actions.

The operator can then approve or reject the proposed execution.

```mermaid
flowchart TD
    A["AI Analysis Complete"] --> B["Prepare Proposed Actions"]
    B --> C["Human Review"]

    C --> D{"Approved?"}

    D -->|Yes| E["Execute Configured Actions"]
    D -->|No| F["Reject / Stop Execution"]

    E --> G["Record Execution Result"]
```

This design improves operational control and reduces the risk of unintended external actions.

---

## CRM and Email Integration

### EspoCRM

EspoCRM is used as the CRM platform for managing customer-related records.

The workflow supports CRM operations such as:

- Looking up existing customer records.
- Creating new lead records when appropriate.
- Creating related sales tasks.
- Avoiding duplicate record creation through existing-record checks.

### Mailpit

Mailpit provides a local email testing environment.

Instead of sending demonstration emails to real customers, the local setup captures configured test emails in a dedicated inbox.

This makes it possible to inspect generated email content without using a live email delivery service.

**Note:** Email execution depends on the configured and approved workflow. Mailpit is a local testing tool, not a production email delivery provider.

---

## Technology Stack

| Technology | Purpose |
|---|---|
| Python | Backend and custom application logic |
| FastAPI | Backend API and business validation |
| n8n | Workflow orchestration and agent workflows |
| LLM | Natural-language understanding and agent reasoning |
| RAG | Company knowledge retrieval |
| Embeddings | Semantic representation of knowledge |
| Qdrant | Vector database infrastructure |
| PostgreSQL | Application and workflow data storage |
| EspoCRM | CRM and sales record management |
| MariaDB | EspoCRM database |
| Mailpit | Local email testing |
| Docker Compose | Local multi-service infrastructure |
| HTML | Internal operator demo interface |

### Infrastructure Versions

The local configuration includes:

- n8n `2.50.11`
- PostgreSQL `16.16`
- Qdrant `1.16.3`
- EspoCRM `10.1.6`
- MariaDB `11.4`
- Mailpit `1.27.4`

---

## Project Structure

```text
agencyflow-v2/
│
├── backend/
│   ├── main.py
│   ├── demo_routes.py
│   ├── demo.html
│   ├── Dockerfile
│   └── requirements.txt
│
├── infrastructure/
│   └── init-db.sh
│
├── workflows/
│   └── n8n workflow exports
│
├── compose.yaml
├── .env
└── .gitignore
```

**Note:** The workflow directory contains the n8n workflow exports used by the project. The `.env` file is for local configuration and must not be committed with real credentials or secrets.

---

## Local Setup

AgencyFlow AI is designed to run locally using Docker Compose.

### Prerequisites

- Docker Desktop
- Docker Compose
- Git
- An internet connection for pulling container images and accessing configured AI services

### 1. Clone the Repository

```bash
git clone <YOUR_REPOSITORY_URL>
cd agencyflow-v2
```

### 2. Configure Environment Variables

Create a local `.env` file using the environment variables required by `compose.yaml`.

The configuration includes credentials and keys for services such as:

- PostgreSQL
- n8n
- Qdrant
- FastAPI backend
- Demo operator access
- n8n intake and approval endpoints
- EspoCRM

Use your own credentials and generate strong, unique secrets.

Never commit your real `.env` file to GitHub.

### 3. Validate Docker Configuration

```bash
docker compose config --quiet
```

This checks whether the Docker Compose configuration can be parsed successfully.

### 4. Start the Services

```bash
docker compose up -d --build
```

### 5. Check Running Containers

```bash
docker compose ps
```

### 6. View Backend Logs

```bash
docker compose logs --tail 50 backend
```

To follow logs continuously:

```bash
docker compose logs -f backend
```

### 7. Stop the Environment

```bash
docker compose down
```

To remove persistent volumes as well, use the following command only when you intentionally want to delete the stored local data:

```bash
docker compose down -v
```

---

## Accessing Services

Once the containers are running, the local infrastructure exposes the following services:

| Service | Local Address |
|---|---|
| FastAPI Backend | http://localhost:8000 |
| FastAPI API Documentation | http://localhost:8000/docs |
| n8n | http://localhost:5680 |
| EspoCRM | http://localhost:8080 |
| Mailpit Inbox | http://localhost:8025 |
| Qdrant | http://localhost:6333 |

The operator demo interface is served through the backend's demo routes.

All services are intended for local development and demonstration.

---

## Security and Demo Limitations

AgencyFlow AI is a production-inspired prototype, not a publicly deployed production SaaS application.

The following considerations apply:

- Use synthetic customer information only.
- Keep the operator dashboard private.
- Do not expose local development services publicly.
- Store API keys, passwords, and encryption keys in environment variables.
- Never commit `.env` or other files containing secrets.
- Keep human approval enabled before important external actions.
- Use Mailpit for local email testing rather than real customer delivery.

The Docker Compose configuration binds the exposed service ports to `127.0.0.1`, keeping the intended access local to the host machine.

Additional security hardening, deployment controls, and production monitoring would be required before real-world public deployment.

---

## Future Improvements

Potential next steps include:

- Integration with a production email provider.
- Secure hosted deployment.
- Stronger authentication and role-based access control.
- More comprehensive automated backend and workflow tests.
- Agent evaluation and retrieval-quality measurement.
- Centralized logging and monitoring.
- Better workflow failure handling and retry strategies.
- Improved execution tracing and cost monitoring.
- Additional CRM and third-party integrations.
- Further MCP-based tool integrations where appropriate.

These are planned improvements and should not be confused with features already implemented in the local demo.

---

## Screenshots

Add screenshots of the actual running application and workflow here.

Suggested screenshots:

1. Internal operator dashboard.
2. n8n intake workflow.
3. Agent execution and knowledge retrieval.
4. Human approval screen.
5. EspoCRM lead and task records.
6. Mailpit captured email.

Example Markdown:

```markdown
![AgencyFlow Dashboard](screenshots/dashboard.png)

![n8n Workflow](screenshots/workflow.png)

![Human Approval](screenshots/approval.png)

![CRM Records](screenshots/crm.png)
```

---

## Project Philosophy

AgencyFlow AI demonstrates an approach to building AI-powered business automation systems where:

- AI agents handle flexible reasoning.
- RAG provides access to company-specific knowledge.
- Backend services enforce deterministic business rules.
- Workflow orchestration connects tools and services.
- Human approval controls important business actions.
- Docker Compose brings the local infrastructure together.

**The objective is not simply to add an LLM to an automation workflow. It is to design a system where AI reasoning, business logic, integrations, and human oversight work together.**
