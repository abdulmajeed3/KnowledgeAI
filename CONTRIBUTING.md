# Contributing

> **Reference only:** this project is published for portfolio evaluation and is not open to outside contributions or pull requests. See [LICENSE](LICENSE). The guidance below documents the author's own development workflow.

Thank you for your interest in contributing to KnowledgeAI.

## Getting Started

1. Fork the repository and clone your fork
2. Follow the setup instructions in `docs/SETUP.md`
3. Create a feature branch: `git checkout -b feature/your-feature-name`
4. Make your changes
5. Run quality checks (see below)
6. Submit a pull request

## Quality Checks

All checks must pass before a PR can be merged.

### Backend
```bash
cd backend
uv run ruff check .
uv run ruff format --check .
uv run mypy app/
uv run pytest tests/ -v
```

### Frontend
```bash
cd frontend
npm run typecheck
npm run lint
npm test
npm run build
```

## Pull Request Guidelines

- Keep PRs focused: one feature or fix per PR
- Write or update tests for any changed behavior
- Update documentation if you change behavior, configuration, or APIs
- Do not include generated files (build artifacts, lockfile changes unless intentional)
- Reference the relevant issue if one exists

## Reporting Bugs

Open a GitHub issue with:
- Steps to reproduce
- Expected behavior
- Actual behavior
- Your environment (OS, Python version, Node version, Docker version)
- Relevant log output (redact any secrets or private content)

## Suggesting Features

Open a GitHub issue describing:
- The use case
- Why it belongs in the core application (vs. a fork or extension)
- Any known trade-offs or implementation concerns

## Code of Conduct

Be respectful. Constructive criticism is welcome; personal attacks are not.
