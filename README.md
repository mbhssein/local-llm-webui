# Local LLM WebUI

A stable local stack recovered from the previous installation:

- Open WebUI runs in Docker and is pinned to `v0.10.2`.
- MLX Textgen runs natively on Apple Silicon so it can use Metal.
- The existing Docker volume `open-webui` is reused, preserving accounts and chats.
- The existing MLX models on the Expansion drive and the existing Ollama/Qwen models are reused without copying their weights.

MLX cannot run usefully inside Docker Desktop on macOS because Linux containers do not have access to Apple's Metal GPU. The launcher manages Open WebUI, native MLX, and Ollama as one stack.

Available models are DeepSeek V3, GPT-OSS, and Mistral on the pinned multi-model MLX server; GLM 5.2 runs on a separate current MLX runtime because it requires the newer `glm_moe_dsa` architecture. When its 418 GB snapshot is complete, the GLM process starts at login but loads weights only when selected. Open WebUI also connects to the local Ollama library, including Qwen 3 8B and Qwen 2.5 Coder 7B/32B.

The recovered GLM cache currently contains 57 of 91 weight shards. The launcher deliberately hides GLM until its index, tokenizer, and all shards are present, preventing partial streamed responses. Resume the remaining download explicitly (roughly 150 GB may remain):

```bash
./bin/stack download-glm
./bin/stack restart
```

## First launch

Keep the `Expansion` drive attached, then run:

```bash
./bin/stack setup
./bin/stack open
```

Or double-click **Launch Local LLM WebUI.command** after the first setup. Open WebUI will be available at <http://localhost:3000>.

The first setup creates an isolated Python 3.11 environment from the fully resolved `requirements-mlx.lock` and two persistent random secrets. It does not download or duplicate the model weights.

## Daily commands

```bash
./bin/stack start    # start both services
./bin/stack stop     # stop both services; data is retained
./bin/stack status   # health and container status
./bin/stack logs     # recent logs
./bin/stack doctor   # prerequisite and model checks
./bin/stack backup   # consistent timestamped WebUI data backup
```

Configuration is in `.env`. The generated `.env`, rendered model config, logs, virtual environment, and backups are ignored by Git.

## Existing installation safety

The Compose stack deliberately uses the container name `mlx-open-webui` but attaches the historical volume named `open-webui`. A stopped legacy container named `open-webui` can remain as a fallback. If that legacy container is running, the launcher stops with a clear error instead of allowing two SQLite users to share one volume.

Before changing the pinned Open WebUI version, run `./bin/stack backup`. Then edit the image tag in `compose.yaml`, pull, and restart. Avoid `main` for a stable installation.

## Troubleshooting

- **Models missing:** attach `/Volumes/Expansion` or change `MLX_MODELS_DIR` in `.env`.
- **GLM is absent:** run `./bin/stack download-glm`; an incomplete GLM snapshot is intentionally excluded from Open WebUI.
- **Docker unavailable:** start Docker Desktop, then retry. `start` will also try to open Docker Desktop automatically.
- **Port occupied:** change `WEBUI_PORT` or `MLX_PORT` in `.env`. Keep the Compose and MLX port values together by changing only `.env`.
- **Old WebUI is running:** run `docker stop open-webui`, then start this stack.
- **MLX startup failed:** inspect `.state/mlx-textgen.log`; `./bin/stack doctor` verifies the common causes. The launcher runs MLX as a detached process with a verified PID in `.state`.

The OpenAI-compatible MLX endpoint is protected with a generated API key because it must bind beyond loopback for Docker Desktop to reach it. Open WebUI itself is published only on `127.0.0.1`.

## Automatic startup

The macOS LaunchAgent opens the background startup command after login. It waits up to five minutes for the Expansion drive, starts Docker Desktop and Ollama if needed, then starts MLX and Open WebUI.

```bash
./bin/autostart.py install
./bin/autostart.py status
./bin/autostart.py uninstall
```

macOS user applications and external volumes are available after login, so this is intentionally a login startup rather than a pre-login system daemon.
