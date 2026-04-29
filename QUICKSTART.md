# Quick Start Guide

## Prerequisites

- **Python 3.12+**
- **Docker** (for running the Temporal server)
- **Google API Key** (for Gemini access)

## 1. Clone and install

```bash
git clone https://github.com/maxjneto/temporalio-base-agent.git
cd temporalio-base-agent
pip install -e ".[dev]"
```

Or using make:

```bash
make dev
```

## 2. Configure environment variables

```bash
cp .env.example .env
```

Edit `.env` with your credentials:

| Variable | Description | Default |
|---|---|---|
| `GOOGLE_API_KEY` | Google AI / Gemini API key | *(required)* |
| `TEMPORAL_ADDRESS` | Temporal server address | `localhost:7233` |
| `TEMPORAL_TASK_QUEUE` | Worker task queue name | `adk-agent-queue` |

## 3. Start the Temporal server

```bash
docker-compose up -d
```

This starts PostgreSQL, Temporal Server, and the Temporal UI. Wait ~30 seconds for Temporal to finish initializing.

Verify it's running:

```bash
docker-compose ps
```

The **Temporal UI** will be available at [http://localhost:8080](http://localhost:8080).

## 4. Run the worker

In a terminal:

```bash
python -m temporal_adk.worker
```

You should see:

```
Worker started on task queue: adk-agent-queue
```

### Run as a Docker container (alternative)

```bash
docker-compose up -d --build worker
docker-compose logs -f worker
```

## 5. Run an example

In a second terminal:

### Single-shot agent

```bash
python examples/single_shot.py
```

Starts a workflow, sends a question, prints the response.

### Conversational agent

```bash
python examples/conversational.py
```

Starts a long-running conversation workflow, sends multiple messages, shows how context is preserved across turns.

### Orchestration patterns

```bash
python examples/orchestration.py
```

Demonstrates sequential (researcher→writer→editor), parallel (3 perspectives), and loop (iterative refinement) orchestration.

## 6. Explore in the Temporal UI

Open [http://localhost:8080](http://localhost:8080) to see:
- Workflow executions and their status
- Event history for each workflow
- Child workflows for orchestration patterns
- Query results (state, agent config, status)

## Available Make commands

```
make install             Install the package
make dev                 Install with dev dependencies
make run-worker          Start the Temporal Worker
make run-starter         Run the built-in demo starter
make run-example-single  Run single-shot example
make run-example-conversation  Run conversational example
make run-example-orchestration Run orchestration example
make docker-up           Start Temporal via Docker Compose
make docker-down         Stop Temporal
make docker-logs         Tail Temporal logs
make docker-worker       Build and run the worker container
make test                Run tests
make lint                Lint with ruff
make format              Format with ruff
make clean               Remove temp files
```

## Composing a custom agent

Create your own agent by mixing in capabilities:

```python
from temporalio import workflow
from temporal_adk import (
    AgenticWorkflowBase,
    HumanInTheLoopMixin,
    InputGuardrailsMixin,
    OutputGuardrailsMixin,
    LoggingMixin,
)
from temporal_adk.tools.example_tools import ALL_TOOLS

@workflow.defn
class MyCustomAgent(
    HumanInTheLoopMixin,
    InputGuardrailsMixin,
    OutputGuardrailsMixin,
    LoggingMixin,
    AgenticWorkflowBase,
):
    def _get_tools(self):
        return list(ALL_TOOLS.values())
```

Then register it in your worker:

```python
worker = Worker(
    client,
    task_queue="adk-agent-queue",
    workflows=[MyCustomAgent],
    activities=ALL_ACTIVITIES,
)
```

## Troubleshooting

### Worker can't connect to Temporal
Make sure the Temporal server is running (`docker-compose ps`). The server takes ~30 seconds to initialize after starting.

### Google API errors
Verify your `GOOGLE_API_KEY` is set correctly in `.env` and has access to the Gemini API.

### Import errors
Make sure you installed the package: `pip install -e .` from the project root.
