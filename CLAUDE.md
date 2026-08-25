# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this repository is

An orchestration layer (bash + a couple of small Python helpers) for a **local LLM stack on a single macOS Apple Silicon machine**. It is not an application with a build step — there is no compiler, package manifest for an app, test suite, or linter configured. The deliverable is `bin/stack`, a Bash script that stands up and tears down three services and wires them together:

- **Open WebUI** (Docker container `mlx-open-webui`, image pinned to `ghcr.io/open-webui/open-webui:v0.10.2`) — the chat frontend, published only on `127.0.0.1`.
- **MLX Textgen** — a native (non-Docker) Python server serving DeepSeek-V3, GPT-OSS, and Mistral via Apple's Metal GPU. Runs from an isolated `.venv` built from `requirements-mlx.lock`.
- **GLM server** — a second, separately-versioned native `mlx_lm.server` process for GLM 5.2 (needs a newer `glm_moe_dsa` architecture not in the pinned MLX Textgen build). Runs from its own `.venv-glm` built from `requirements-glm.lock`. Lazy-loads weights on first request.
- **Ollama** (external app, not managed by this repo) supplies Qwen models to Open WebUI over its native API.

MLX cannot access Metal from Linux containers, which is why the two model servers run natively on the host while only Open WebUI runs in Docker; `bin/stack` is the thing that keeps this split (Docker + host-native processes talking over `host.docker.internal`) consistent.

Because it targets macOS + Apple Silicon + an external `Expansion` drive that holds the model weights, none of this runs (or is meaningfully testable) outside that specific environment — keep that in mind before assuming a command can be verified in this session.

## Primary entry point: `bin/stack`

Everything operational goes through `./bin/stack <command>`:

```bash
./bin/stack setup          # create .env + secrets, install both pinned Python envs (idempotent)
./bin/stack start          # start MLX, GLM, Ollama, then Open WebUI, in that order
./bin/stack open           # start() then open the browser
./bin/stack stop           # stop Open WebUI (docker compose stop) then GLM then MLX; data retained
./bin/stack restart        # stop; start
./bin/stack status         # health-check all three APIs + `docker compose ps`
./bin/stack logs           # tail Open WebUI (docker compose logs) + MLX log + GLM log
./bin/stack doctor         # verify prerequisites, models, venvs, Docker — exit 1 on any failure
./bin/stack backup         # tar the `open-webui` Docker volume into backups/, stopping the container only if it was running
./bin/stack download-glm   # resume the ~418GB GLM weight download via `hf download`
```

There is no build/lint/test command to run — validating a change means exercising the relevant `bin/stack` subcommand against the live macOS environment (or reading the script closely, since this session can't run it).

### How `bin/stack` is structured

Single Bash file, `set -Eeuo pipefail`, organized as small single-purpose functions composed by a handful of top-level actions (`setup`, `start`, `stop`, `status`, `doctor`, `backup`, `download_glm`, `logs`) dispatched from the `case` statement at the bottom. When changing behavior, find the matching helper rather than editing the top-level action:

- **Env/config**: `load_env` (sources `.env`, applies defaults, validates ports/secrets are set) and `write_env` (first-run only — refuses to overwrite an existing `.env`). `render_config` templates `config/model_config.yaml.template` → `.state/model_config.yaml` by substituting `__MODELS_DIR__` / `__MLX_PORT__` / `__MLX_API_KEY__`.
- **Installs**: `install_mlx` / `install_glm` each create an isolated `uv venv --python 3.11` and `uv pip sync` from the matching `.lock` file, but only reinstall if the installed version doesn't match the pin or `uv pip check` fails — treat these as idempotent, not "always reinstall."
- **Model presence**: `check_models` (the three MLX Textgen models) and `glm_model_complete` (checks `config.json`, `model.safetensors.index.json`, `tokenizer_config.json`, and all 91 `model-*-of-00091.safetensors` shards) gate whether a server is allowed to start — GLM is deliberately hidden from Open WebUI until the full snapshot is present, to avoid partial/broken streamed responses.
- **Process lifecycle**: `start_mlx`/`stop_mlx` and `start_glm`/`stop_glm` are near-mirrors. Both launch via `bin/daemonize.py` (double-fork, detach, redirect stdio to a log file, write a PID atomically via rename) and verify liveness with `pid_is_ours`/`glm_pid_is_ours`, which check *both* that the PID is alive and that its command line actually matches the expected process — this guards against a stale PID file pointing at an unrelated recycled PID.
- **Docker side**: `start_webui` computes `OPENAI_API_BASE_URLS`/`OPENAI_API_KEYS` (adding GLM's URL only if `glm_healthy`), and always runs `check_legacy_container` first — this stack intentionally reuses the pre-existing `open-webui` Docker volume from a previous installation, so it refuses to start if another running container is already attached to that same volume (two processes cannot share one SQLite-backed volume safely).
- **Health checks**: `mlx_healthy`, `glm_healthy`, `ollama_healthy`, `docker_ready` — all simple `curl --fail` / `docker info` probes, reused across `start`, `status`, and `doctor`.

### Editing `config/model_config.yaml.template`

This is the source of truth for which MLX models MLX Textgen serves (currently DeepSeek-V3, gpt-oss, Mistral) and their per-model options (`preprocess_batch_size`, `enable_cache`, etc.). `render_config` does plain `sed` substitution of the `__PLACEHOLDER__` tokens — if you add a new placeholder, add the matching `-e "s|...|...|g"` in `render_config` too. `MLX_MODELS_DIR` is validated to reject newlines and `|` before substitution since it flows straight into a `sed` expression.

### `bin/autostart.py` and `bin/daemonize.py`

Two independent, single-purpose Python 3 scripts (no third-party deps, no shared code with `bin/stack` beyond being invoked by it):

- `daemonize.py PID_FILE LOG_FILE COMMAND [ARGS...]` — generic double-fork daemonizer, used identically for both the MLX and GLM servers.
- `autostart.py {install|uninstall|status}` — manages a per-user macOS LaunchAgent (`~/Library/LaunchAgents/local.local-llm-webui.autostart.plist`) that runs `Auto Start Local LLM WebUI.command` at login. This is deliberately a login (Aqua) launch agent, not a pre-login system daemon, because it needs the external `Expansion` volume and Docker Desktop/Ollama.app to be available, which only holds true after user login.

## Configuration (`.env`)

Generated once by `./bin/stack setup` (via `write_env`) with two random 32-byte hex secrets (`MLX_API_KEY`, `WEBUI_SECRET_KEY`) and is never overwritten by subsequent runs. `.env`, `.venv/`, `.venv-glm/`, `.state/`, `backups/`, and `*.log` are all gitignored — never commit generated secrets, the rendered config, or logs. `.env.example` documents the shape but ships with `replace-me` placeholders that `load_env` explicitly rejects.

Key variables: `WEBUI_PORT` (3000), `MLX_PORT` (8090), `GLM_PORT` (8091), `MLX_MODELS_DIR`, `GLM_MODEL_PATH`, `OPEN_WEBUI_VOLUME`, `MLX_TEXTGEN_VERSION`. Changing a port requires editing `.env` only — `compose.yaml` reads `WEBUI_PORT` from the environment, and MLX/GLM read their ports from `.env` via `load_env`.

## Locked dependencies

`requirements-mlx.lock` and `requirements-glm.lock` are fully resolved, machine-specific pins (macOS arm64, Python 3.11) generated with `uv`; `requirements-mlx.txt` is the unresolved source list they were generated from. Treat lock file regeneration as deliberate and separate from ordinary edits — the lock file header comments say so explicitly. The two dependency sets are intentionally isolated into separate venvs because MLX Textgen (pinned) and the GLM runtime (`mlx-lm` 0.31.3, newer `mlx`/`mlx-metal`) need different, currently-incompatible versions of `mlx`.

## Conventions to preserve when editing `bin/stack`

- Every destructive or state-changing action should stay idempotent and safe to re-run (`setup`, `install_mlx`/`install_glm`, `write_env` all early-return when already satisfied).
- Prefer adding a small `_healthy`/`_is_ours`-style predicate function over inlining a new check into a start/stop routine, matching the existing pattern.
- Keep `stop`/`stop_mlx`/`stop_glm` graceful-then-forceful (`kill` first, poll, `kill -KILL` only after a timeout) — don't hard-kill without the graceful path.
- `.state/` holds all runtime artifacts (PID files, logs, rendered config, `uv` cache, the GLM HF cache symlink farm built by `prepare_glm_cache`) — new runtime-generated files belong there, not in the repo root.
