# Design Decisions

## 1. Mixin-based Composition

### Problem
The agentic workflow needs to support HITL, guardrails, MCP, and A2A — but not every agent needs all of them. A monolithic workflow class becomes bloated and hard to test.

### Decision
Use Python mixins to compose optional features into the workflow class.

### How it works
Each mixin is a plain Python class that adds:
- Temporal handlers (`@workflow.signal`, `@workflow.update`, `@workflow.query`)
- Setup logic called from the base workflow's `run()` method
- Internal state (prefixed to avoid collisions)

```python
# Minimal agent — no extras
@workflow.defn
class SimpleAgent(AgenticWorkflowBase):
    ...

# Full-featured agent
@workflow.defn
class FullAgent(HumanInTheLoopMixin, InputGuardrailsMixin, OutputGuardrailsMixin, MCPMixin, LoggingMixin, CachingMixin, AgenticWorkflowBase):
    ...
```

### Mixin contract
Each mixin must:
1. Prefix its internal attributes (e.g., `_hitl_*`, `_input_guardrails_*`, `_output_guardrails_*`, `_mcp_*`)
2. Prefix its handler names to avoid collisions (e.g., `hitl_approve`, `update_dynamic_state`)
3. Expose a setup hook that the base workflow calls if present (e.g., `_init_hitl()`, `_init_mcp()`)
4. Not override `run()` — the base workflow owns the main loop
5. Provide callback factories (`_get_before_model_callback`, etc.) — the base workflow chains them automatically

### Trade-offs
- (+) Clean separation of concerns
- (+) Easy to test each feature in isolation
- (+) Users pick only what they need
- (-) Python MRO can be confusing
- (-) Temporal inspects the final class at decoration time — all handlers must be resolvable

---

## 2. Child Workflows for Orchestration

### Problem
ADK's `SequentialAgent`, `ParallelAgent`, `LoopAgent` run sub-agents in-process. This works but gives no visibility per-agent in Temporal UI and no independent failure handling.

### Decision
Orchestration workflows use `workflow.execute_child_workflow()` to run each sub-agent as a separate Temporal workflow.

### Implications
- Each sub-agent gets its own workflow execution ID, history, and UI entry
- State is passed via input/output (serialized), not shared references
- The parent orchestrator is thin — it only dispatches and collects results
- Sub-agents can have different retry policies, timeouts, and task queues
- Cancellation propagates: cancelling the parent cancels all children

### State passing pattern
```
Orchestrator starts Child A with: AgentInput(state={})
Child A returns: AgentOutput(state={"generated_code": "..."})
Orchestrator starts Child B with: AgentInput(state={"generated_code": "..."})
```
The orchestrator merges child output state into the running state before passing to the next child.

---

## 3. HITL via Signals (not Updates)

### Problem
When a tool call requires human approval, the workflow must pause and wait.

### Decision
Use `@workflow.signal` for approvals, not `@workflow.update`.

### Rationale
- Signals are fire-and-forget — the approver doesn't need to wait for a response
- The workflow already has the tool call context; it just needs a yes/no + optional modified args
- Updates would force the approver to wait until the tool finishes executing, which is unnecessary
- Signals are simpler to send from UIs, CLIs, and external systems

### Flow
```
1. LLM requests tool call with require_confirmation=True
2. Workflow stores pending call, enters wait_condition()
3. External system sends signal: approve(call_id, approved=True/False, modified_args={})
4. Workflow resumes, executes or skips the tool
```

---

## 4. Guardrails via ADK Callbacks (not Activities)

### Problem
Input/output content needs validation before/after LLM calls.

### Decision
Split guardrails into two separate mixins — `InputGuardrailsMixin` (before_model_callback) and `OutputGuardrailsMixin` (after_model_callback) — using ADK's native callback system rather than separate Temporal Activities.

### Rationale
- ADK already has a well-defined callback system for this
- Separating input/output allows users to compose only what they need
- Running guardrails as Activities adds latency and complexity for what are usually fast checks
- Rule-based guardrails (blocked terms, regex) are deterministic and safe to run in workflow code
- LLM-based guardrails naturally use `TemporalModel` (which already runs as an Activity)

### Configuration
```python
# Separate configs for input and output guardrails
AgentConfig(
    input_guardrail_config=InputGuardrailConfig(blocked_terms=["secret"], patterns=[r"\d{3}-\d{2}-\d{4}"]),
    output_guardrail_config=OutputGuardrailConfig(blocked_terms=["confidential"]),
)
```

### Exception
If a guardrail requires external I/O (database lookup, API call), it should be wrapped as an `activity_tool` and called explicitly — not through the callback system.

---

## 5. Don't Wrap the Official Integration

### Problem
`temporalio[google-adk]` provides `TemporalModel`, `activity_tool`, `GoogleAdkPlugin`, `TemporalMcpToolSet`, etc. We could wrap these in our own abstractions.

### Decision
Use the official integration primitives directly. No wrapper layer.

### Rationale
- The integration is already well-designed and idiomatic
- Wrapping adds indirection without value
- Users familiar with the integration docs can read our code directly
- When the integration updates (it's still experimental), we don't have a wrapper to maintain
- Our value is in the **patterns** (workflow structure, mixins, orchestration), not in wrapping APIs

---

## 6. Models as Plain Dataclasses

### Problem
Workflow inputs/outputs need to be serializable. Pydantic is available (ADK uses it), but adds weight.

### Decision
Use `@dataclass` for workflow I/O models. Let `GoogleAdkPlugin` handle Pydantic serialization for ADK types.

### Rationale
- Dataclasses are stdlib, zero-dependency, and natively supported by Temporal's converter
- Our models are simple config/state carriers — they don't need validation logic
- ADK's own types (Agent, Content, etc.) already use Pydantic; the plugin handles their serialization
- Keeping our models as dataclasses makes the boundary clear: our types are simple, ADK types are rich

---

## 7. Callback Chaining

### Problem
Multiple mixins need the same ADK callback slot (e.g., `InputGuardrailsMixin`, `CachingMixin`, and `LoggingMixin` all want `before_model_callback`). The base workflow previously only wired one callback per slot.

### Decision
The base workflow walks the MRO, collects all callback factories per slot, and chains them:
- **Before-style** (`before_model`, `before_tool`): short-circuit on the first non-None return
- **After-style** (`after_model`): all callbacks run in MRO order; last non-None return wins

### Implications
- Guardrails can block before logging/caching sees the request (short-circuit)
- Logging and expanded results always run (after-style)
- Order depends on MRO — list mixins left-to-right in class definition to control priority

---

## 8. Conversational Agent via Updates

### Problem
Single-shot workflows (AgenticWorkflowBase) don't support multi-turn conversations. A new workflow pattern is needed where the agent stays alive across multiple user messages.

### Decision
`ConversationalAgent` is a long-running workflow that:
- Accepts messages via `@workflow.update send_message()` (returns tracking ID)
- Exposes responses via `@workflow.query get_response(tracking_id)` (polling)
- Terminates via `@workflow.signal end_conversation()`
- Reuses the same ADK InMemoryRunner session to maintain conversation history

### Rationale
- Updates provide synchronous request/response — ideal for returning a tracking ID
- Queries are read-only and instant — ideal for polling
- Signals are fire-and-forget — ideal for termination
- Reusing the ADK session keeps conversation context (the agent "remembers" previous turns)

---

## 9. Expanded HITL (Simple + Advanced)

### Problem
The original HITL mixin only supported a single approval signal format. Some use cases need simple yes/no, others need rich metadata (reason, reviewer ID).

### Decision
Support both:
- `hitl_approve(ApprovalSignal)` — advanced, with `reason`, `reviewer_id`, `modified_args`, `metadata`
- `hitl_approve_simple(SimpleApprovalSignal)` — just `call_id` + `approved: bool`

Both feed into the same internal approval flow. An audit history query (`hitl_history`) records all decisions.
