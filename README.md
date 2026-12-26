<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/banner-dark.svg">
  <img src="docs/assets/banner-light.svg" alt="Brenda: your private files stay on your Mac. So does the AI." width="100%">
</picture>

<br />
<br />

Search contracts, notes and tables with a local model.<br />
See the source passages, and approve chat edits before they're saved.

### [Download for Apple Silicon](https://github.com/Trishanshs/brenda/releases/latest/download/Brenda.dmg)

170 MB app · about 1.75 GB of models on first run · macOS 14+ · free beta

[![CI](https://github.com/Trishanshs/brenda/actions/workflows/ci.yml/badge.svg)](https://github.com/Trishanshs/brenda/actions/workflows/ci.yml)
[![Release](https://img.shields.io/badge/release-v1.0.0-1b1b19)](https://github.com/Trishanshs/brenda/releases/tag/v1.0.0)
[![License: MIT](https://img.shields.io/badge/license-MIT-1b1b19)](LICENSE)
[![Platform](https://img.shields.io/badge/platform-Apple%20Silicon-1b1b19)](#install)

[What it does](#what-it-does) &nbsp;•&nbsp; [Approval flow](#approval-flow) &nbsp;•&nbsp; [Privacy](#what-touches-the-network) &nbsp;•&nbsp; [Benchmarks](#benchmarks) &nbsp;•&nbsp; [Install](#install) &nbsp;•&nbsp; [Docs](#documentation)

</div>

<br />

## What it does

<table>
<tr>
<td width="50%" valign="top">
<h3>Ask your documents</h3>
Search PDF, DOCX, CSV, Markdown and text files, with the source passages shown.
</td>
<td width="50%" valign="top">
<h3>Write</h3>
Draft and edit with version history and comments.
</td>
</tr>
<tr>
<td width="50%" valign="top">
<h3>Query your tables</h3>
Ask in plain language. These queries can read your data but not change it.
</td>
<td width="50%" valign="top">
<h3>Automate with sign-off</h3>
Chain steps into workflows that pause when input comes from documents, the web or connected tools.
</td>
</tr>
</table>

## Why not a cloud chat app?

| | Brenda | Cloud chat apps |
| :--- | :--- | :--- |
| **Where documents are processed** | Your Mac (default local setup) | Provider's servers |
| **Chat changes to your files** | Wait for your approval | Depends on tool and settings |
| **Hardest reasoning** | Weaker | Usually stronger |

## Approval flow

Your own edits save right away. Chat commands that change drafts or tables, and task extraction, wait for you.

```mermaid
flowchart LR
    A[Chat proposes a change] --> B[You see the change]
    B --> C{Approve within<br/>5 minutes?}
    C -- No --> X[Nothing is written]
    C -- Yes --> D{File changed<br/>in the meantime?}
    D -- Yes --> X
    D -- No --> E[Change is saved]
```

> [!IMPORTANT]
> Approval does not stop a wrong edit that you approve. Read the change before you accept it.

Workflows built from trusted input run without a second prompt.

## Security

| Guard | What it does |
| :--- | :--- |
| **Untrusted content tagging** | Content from documents, the web and connected tools is marked untrusted |
| **Stale write check** | A SHA-256 comparison refuses writes to a file that has changed |
| **Read-only table queries** | A single `SELECT` on `v_*` views, 100-row cap, 5 s timeout |
| **SSRF blocking** | Web fetching refuses loopback, link-local, private and non-HTTP(S) addresses |
| **Log redaction** | API keys and bearer tokens are stripped from tool audit logs |
| **Localhost-only APIs** | Bound to `127.0.0.1`, with origin checks and a 256-bit session token |

Details and private vulnerability reporting: [SECURITY.md](SECURITY.md).

## What touches the network

| Connection | When | On by default | What is sent |
| :--- | :--- | :--- | :--- |
| **Model download** | First run | Required | Requests for model files from Hugging Face |
| **Web search (`@web`)** | When you use it | Off | The URL or search query you enter |
| **External MCP servers** | If you connect one | Off | Tool requests to the server you configure |

> [!NOTE]
> If you point Brenda at a remote OpenAI-compatible server, that server receives your prompts and document passages.

## Benchmarks

Measured on a pre-release build on 16 December 2026, on an Apple M4 with 16 GB. Self-reported, and not yet rerun on `v1.0.0`.

| Test | Result | Median latency | Verify |
| :--- | :--- | :--- | :--- |
| **Retrieval**, 32 documents, 100 questions | 97.5% recall@5 · 86.0% correct | 812 ms | [script](evals/eval_32docs_100q.py) · [output](evals/results_20261216_rag/clean_install_32docs_100q.json) |
| **Tool routing**, 100 prompts | 96 right tool · 95 right arguments | 461 ms | [script](evals/bench_tool_calling_100.py) · [output](evals/results_20261216_rag/packaged_routing_100.json) |

<details>
<summary><b>Where it gets things wrong</b></summary>
<br />

| Question type (20 each) | Result |
| :--- | :--- |
| PDF | 100% correct |
| DOCX | 100% correct |
| Markdown | 90% correct |
| CSV | 65% correct |
| Unanswerable | Declined 15 of 20 (75%) |

Check answers against the cited passages, especially for CSV files.

</details>

## Install

**Requirements:** Apple Silicon (M1 or later), macOS 14 or newer, 8 GB RAM minimum. Tested on a 16 GB M4; 8 GB is untested.

1. Download [`Brenda.dmg`](https://github.com/Trishanshs/brenda/releases/latest/download/Brenda.dmg).
2. Verify it. The result must match the hash below.
   ```bash
   shasum -a 256 ~/Downloads/Brenda.dmg
   ```
   ```text
   2f0e868057a9da78b2ee3239c349ab4c40035b6ad1535f0424852ab33559afd9
   ```
3. Drag **Brenda** into **Applications** and open it.

> [!WARNING]
> Brenda is not yet notarized by Apple. If macOS blocks it, open **System Settings → Privacy & Security → Open Anyway**.

<details>
<summary><b>macOS says the app is damaged</b></summary>
<br />

Only after the hash matches, remove the quarantine flag:

```bash
xattr -rd com.apple.quarantine /Applications/Brenda.app
```

</details>

<details>
<summary><b>Build from source</b></summary>
<br />

You need Python 3.11 or 3.12, [Rust](https://rustup.rs) and the Tauri v2 CLI (`cargo install tauri-cli --version "^2"`).

```bash
git clone https://github.com/Trishanshs/brenda.git
cd brenda
./scripts/setup.sh

# Tauri expects these folders, which are not in a fresh clone
mkdir -p desktop/src-tauri/resources/models desktop/src-tauri/resources/brenda-backend
touch desktop/src-tauri/resources/models/placeholder

cd desktop && cargo tauri dev
```

The desktop shell starts the backend on `127.0.0.1:18765`.

</details>

<details>
<summary><b>Uninstall</b></summary>
<br />

Move `/Applications/Brenda.app` to the Trash. Then delete these if you also want to remove your data and models:

- `~/Library/Application Support/Brenda`
- `~/Library/Application Support/com.brenda.desktop`
- `~/.brenda`

</details>

## Architecture

```mermaid
flowchart TB
    UI[Tauri v2 desktop app] --> API[FastAPI backend<br/>127.0.0.1:18765]
    API --> SEC[Agent Security Kernel]
    SEC --> DB[(SQLite)]
    API --> VEC[(ChromaDB)]
    API --> LLM[llama-server<br/>127.0.0.1:8180]
```

**Router model:** fine-tuned from `Qwen2.5-1.5B-Instruct`, 8-bit (`Q8_0`), 1.65 GB. [Weights on Hugging Face](https://huggingface.co/trishansh/brenda-operator-1.5b-4bit) (the `4bit` in the name is a legacy label).

**Also in the repo:** a prompt-to-React site builder, local image generation, revocable API keys and an opt-in MCP bridge.

## Documentation

| Guide | Contents |
| :--- | :--- |
| [Setup](docs/SETUP.md) | Development environment |
| [Usage](docs/USAGE.md) | Using the app |
| [API](docs/API.md) | Local API reference |
| [Architecture](docs/architecture.md) | System design |
| [Benchmarks](docs/benchmarks.md) | Evaluation method |
| [Models](MODELS.md) | Models and their licences |
| [Changelog](CHANGELOG.md) | Release history |

## Contributing

Issues and pull requests are welcome. Read [CONTRIBUTING.md](CONTRIBUTING.md) first.

## License

Application code is released under the [MIT License](LICENSE) © 2026 [Trishansh Srivastava](https://www.linkedin.com/in/trishansh-srivastava/). Model weights follow their own licences; see [MODELS.md](MODELS.md).

Brenda is provided as is, without warranty. AI output can be wrong.
