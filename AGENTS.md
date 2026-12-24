# Project instructions for AI agents

## Issue tracking

Issue tracking for this project is in GitHub Issues:

- **Issues:** https://github.com/sameerkanda/geoffrey/issues
- **Repository:** https://github.com/sameerkanda/geoffrey

When the user mentions an issue, bug, task, or feature request (e.g. "issue #12",
"fix the reported bug", or pastes an issue URL):

1. Treat GitHub Issues above as the source of truth — do not invent issue
   numbers, titles, or details.
2. Look up the issue before acting (via the `gh` CLI, e.g.
   `gh issue view <number> --repo sameerkanda/geoffrey`, or by fetching the
   URL). If you cannot access it, say so and ask the user to paste the issue
   text instead of guessing.
3. Reference issues as `#<number>` and link them as
   `https://github.com/sameerkanda/geoffrey/issues/<number>`.
4. When reporting back on work related to an issue, include the issue link.
   Do not create, close, or comment on issues unless the user explicitly asks.

## Project basics

- FastAPI + LangChain (`langchain_ollama` → `gemma4:26b-mlx`); `POST /chat`
  streams Server-Sent Events. See `README.md` for run instructions.

## No tests

- **Never write, add, or modify tests for this project.**
- Do not create test files, test cases, fixtures, or test-only helpers, and
  do not treat passing tests as a requirement or validation step for a
  change.

## Docker only — never run anything on the host

The coding machine must not be bloated with project dependencies. **All**
running and debugging of this project happens inside Docker:

- Do **not** run `python`, `uvicorn`, `pip install`, or any other
  project command on the host — including via `.venv` or a system Python.
  Do not install Python, libraries, or tools on the host for this project.
- Run the app with `docker compose up --build` and run commands inside the
  container, e.g. `docker compose exec app python -m ...`.
- If a needed command/dependency is not available inside the image,
  stop and say so — fix the `Dockerfile`/`docker-compose.yml` instead of
  falling back to the host.
- Exception: Ollama itself runs on the host by design (MLX needs Apple
  Silicon) and is reached via `host.docker.internal:11434`. Do not install
  or replace it; just use it as-is.
