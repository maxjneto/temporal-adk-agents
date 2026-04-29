# Contributing to Temporal ADK Agents

Thank you for your interest in contributing! This document provides guidelines for contributing to this project.

## Getting Started

1. Fork the repository
2. Clone your fork:
   ```bash
   git clone https://github.com/<your-username>/temporal-adk-agents.git
   cd temporal-adk-agents
   ```
3. Install in development mode:
   ```bash
   pip install -e ".[dev]"
   ```
4. Create a feature branch:
   ```bash
   git checkout -b feature/my-feature
   ```

## Development Workflow

### Running Tests

```bash
# Unit tests (no external services needed)
make test

# Integration tests (requires Docker Temporal + GOOGLE_API_KEY)
make docker-up
make test-integration
```

### Code Style

This project uses [Ruff](https://docs.astral.sh/ruff/) for linting and formatting:

```bash
make lint      # Check for issues
make format    # Auto-format code
```

Key style rules:
- Line length: 100 characters
- Target: Python 3.12+
- Import sorting: isort-compatible (handled by Ruff)

### Project Structure

- **`src/temporal_adk/models.py`** — Pure dataclasses, no Temporal imports
- **`src/temporal_adk/workflows/base.py`** — Core workflow with callback chaining
- **`src/temporal_adk/workflows/mixins/`** — Composable feature mixins
- **`src/temporal_adk/tools/`** — Activity-backed tools
- **`tests/unit/`** — Fast tests, no external deps
- **`tests/integration/`** — Requires Temporal server + API key

### Adding a New Mixin

1. Create a file in `src/temporal_adk/workflows/mixins/`
2. Define a class with `_init_<name>()` for state initialization
3. Implement `_get_before_tool_callback`, `_get_before_model_callback`, or `_get_after_model_callback` as needed
4. Export from `src/temporal_adk/workflows/mixins/__init__.py`
5. Add the init hook to `AgenticWorkflowBase._MIXIN_INIT_HOOKS`
6. Add tests in `tests/unit/` and optionally `tests/integration/`

### Adding a New Tool

1. Define an `@activity.defn` function in `src/temporal_adk/tools/`
2. Wrap it with `activity_tool(...)` specifying timeout and retry policy
3. Add the activity to `ALL_ACTIVITIES` (for worker registration)
4. Add the wrapped tool to `ALL_TOOLS` (for lookup by name)

## Submitting Changes

1. Ensure all tests pass: `make test`
2. Ensure code is formatted: `make format && make lint`
3. Write clear commit messages
4. Push your branch and open a Pull Request
5. Describe what your change does and why

## Reporting Issues

- Use GitHub Issues for bug reports and feature requests
- Include reproduction steps for bugs
- Include your Python version and OS

## License

By contributing, you agree that your contributions will be licensed under the MIT License.
