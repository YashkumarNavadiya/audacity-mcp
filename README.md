# audacity-mcp

[![CI](https://github.com/YashkumarNavadiya/audacity-mcp/actions/workflows/ci.yml/badge.svg)](https://github.com/YashkumarNavadiya/audacity-mcp/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/downloads/)

A token-efficient, zero-dependency **Model Context Protocol (MCP)** server for **Audacity**, supporting both live GUI control over `mod-script-pipe` and headless batch DSP/editing via `ffmpeg`, `ffprobe`, and `sox`.

## Highlights
- **7 Compact Grouped Tools:** Covers live `mod-script-pipe` control, multi-track mixing/trimming, 10 DSP/restoration effects, multi-format export, batch macros, and Audacity GUI launch.
- **MCP Prompts & Resources:** Exposes `audacity://effects` and workflow prompts (`master_podcast`, `clean_voice_recording`).
- **Zero External Python Dependencies:** Pure Python 3.10+ standard library.
- **Optional Directory Sandboxing:** Restrict file access with `AUDACITY_MCP_ALLOWED_ROOTS`.

## Prerequisites
- **Python 3.10+**
- **`ffmpeg` & `ffprobe`** (required for headless track ops, DSP, and export)
- **`sox`** (optional, used for `reverb`, pitch shifting, and peak normalization)
- **Audacity with `mod-script-pipe`** (optional, only needed for live GUI control via `audacity_pipe`):
  1. Open Audacity → **Edit → Preferences → Modules**.
  2. Set **`mod-script-pipe`** to **Enabled**.
  3. Restart Audacity.

## Installation & Quick Setup

### Option 1: Zero-Install with `uvx` (Recommended)
```json
{
  "mcpServers": {
    "audacity": {
      "command": "uvx",
      "args": [
        "--from",
        "git+https://github.com/YashkumarNavadiya/audacity-mcp.git",
        "audacity-mcp"
      ]
    }
  }
}
```

### Option 2: Install with `pip`
```bash
pip install git+https://github.com/YashkumarNavadiya/audacity-mcp.git
```

## Client Configuration Locations
- **Claude Desktop (macOS):** `~/Library/Application Support/Claude/claude_desktop_config.json`
- **Claude Desktop (Windows):** `%APPDATA%\Claude\claude_desktop_config.json`
- **Claude Desktop (Linux):** `~/.config/Claude/claude_desktop_config.json`
- **Cursor / VS Code:** `.cursor/mcp.json` or `.vscode/mcp.json`

### Example with Environment Variables & Sandboxing
```json
{
  "mcpServers": {
    "audacity": {
      "command": "audacity-mcp",
      "env": {
        "AUDACITY_MCP_ALLOWED_ROOTS": "/path/to/audio:/path/to/exports",
        "LOG_LEVEL": "INFO"
      }
    }
  }
}
```

## Environment Variables
| Variable | Description |
| :--- | :--- |
| `AUDACITY_MCP_ALLOWED_ROOTS` | Optional `:` (or `;` on Windows) separated list of allowed directories |
| `AUDACITY_MCP_AUDACITY` | Custom path to `audacity` GUI binary |
| `AUDACITY_MCP_FFMPEG` | Custom path to `ffmpeg` binary |
| `AUDACITY_MCP_FFPROBE` | Custom path to `ffprobe` binary |
| `AUDACITY_MCP_SOX` | Custom path to `sox` binary |
| `LOG_LEVEL` | Diagnostic logging to `stderr` (`DEBUG`, `INFO`, `WARNING`) |

## Tools (7 Compact Grouped Tools)
- `audacity_status`: Check `audacity`, `mod-script-pipe`, `ffmpeg`, `ffprobe`, and `sox` availability.
- `audacity_pipe`: Send raw Audacity scripting commands (`GetInfo: Type=Tracks`, `Play:`, `Stop:`, `Do:`, etc.) over `mod-script-pipe`.
- `audacity_track`: `probe`, `trim`, `concat`, `mix`, `split_channels`, `generate_tone`, `generate_silence`, `convert`.
- `audacity_effect`: `normalize`, `loudnorm`, `amplify`, `fade`, `noise_reduce`, `eq`, `compress`, `tempo_pitch`, `reverb`, `reverse`.
- `audacity_export`: `export_mp3`, `export_wav`, `export_flac`, `export_ogg`, `extract_audio`.
- `audacity_batch`: Run multiple track, effect, export, or pipe operations in a single MCP call.
- `audacity_launch_gui`: Launch the Audacity desktop GUI, optionally opening an audio or `.aup3` file.

## Example Prompts
- *"Master `~/Audio/podcast_raw.wav`: reduce background noise, compress dynamics, normalize to -14 LUFS, and export as 192k MP3."*
- *"Generate a 5-second 440Hz test tone, apply a 0.5s fade-in and fade-out, and probe the output."*

## Troubleshooting
- If `audacity_pipe` reports pipes not found, verify Audacity is running and `mod-script-pipe` is enabled in **Preferences → Modules**.
- Logs go to `stderr` (`LOG_LEVEL=DEBUG` or `--log-level DEBUG`) so `stdout` stays strictly valid JSON-RPC.

## License
MIT — see [LICENSE](LICENSE).

---

*Independent community MCP server; not affiliated with Muse Group or Audacity.*

<!-- mcp-name: io.github.YashkumarNavadiya/audacity-mcp -->
