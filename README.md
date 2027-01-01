# audacity-mcp

[![Audacity MCP server](https://mcprush.com/badge/audacity-mcp/card.svg)](https://mcprush.com/to/audacity-mcp?ref=badge)

[![PyPI](https://img.shields.io/pypi/v/audacity-studio-mcp.svg)](https://pypi.org/project/audacity-studio-mcp/) [![CI](https://github.com/YashkumarNavadiya/audacity-mcp/actions/workflows/ci.yml/badge.svg)](https://github.com/YashkumarNavadiya/audacity-mcp/actions/workflows/ci.yml) [![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE) [![MCP Registry](https://img.shields.io/badge/MCP_Registry-Published-38bdf8.svg)](https://registry.modelcontextprotocol.io/)

Token-efficient Model Context Protocol (MCP) server for Audacity (mod-script-pipe + headless FFmpeg/SoX audio engine)

## Highlights

- **Zero runtime dependencies** — pure Python standard library (`urllib`, `json`, `subprocess`, `ssl`), minimal supply-chain footprint.
- **Token-efficient output** — compact structured JSON responses designed to conserve LLM context.
- **Dual transport** — `stdio` (default for desktop clients) and `--http` (Streamable HTTP on `127.0.0.1:8000/mcp`).

## Quickstart & Client Configuration

### Claude Desktop / Cursor / VS Code (`uvx`)

```json
{
  "mcpServers": {
    "audacity": {
      "command": "uvx",
      "args": [
        "audacity-studio-mcp"
      ],
      "env": {
        "AUDACITY_MCP_ALLOWED_ROOTS": "your-audacity-mcp-allowed-roots"
      }
    }
  }
}
```

### CLI Usage (`pip` / `pipx`)

```bash
pip install audacity-studio-mcp
audacity-studio-mcp           # stdio (default)
audacity-studio-mcp --http    # Streamable HTTP on 127.0.0.1:8000/mcp
```

## Tools (7)

| Tool | Description | Parameters |
|---|---|---|
| `audacity_status` | Check audacity GUI, mod-script-pipe, ffmpeg, ffprobe, and sox availability | — |
| `audacity_pipe` | Send raw Audacity mod-script-pipe commands (e.g. 'GetInfo: Type=Tracks', 'Play:', 'Stop:') | `commands`*, `to_pipe`, `from_pipe` |
| `audacity_track` | Audio track & file ops: probe, trim, concat, mix, split_channels, generate_tone, generate_silence, convert | `action`*, `params` |
| `audacity_effect` | Audio DSP & restoration: normalize, loudnorm, amplify, fade, noise_reduce, eq, compress, tempo_pitch, reverb, reverse | `action`*, `params` |
| `audacity_export` | Export/transcode audio: export_mp3, export_wav, export_flac, export_ogg, extract_audio | `action`*, `params` |
| `audacity_batch` | Execute multiple audacity_pipe, audacity_track, audacity_effect, or audacity_export steps in one MCP call | `steps`* |
| `audacity_launch_gui` | Launch Audacity desktop GUI, optionally opening an audio or .aup3 file | `file_path` |

*Parameters marked with `*` are required.*

## Environment Variables

| Variable | Required | Secret | Description |
|---|---|---|---|
| `AUDACITY_MCP_ALLOWED_ROOTS` | No | No | Optional path-separated list of allowed root directories for audio file access |

## Security & License

- Scanned with `bandit` and tested with `pytest` on every commit via GitHub Actions CI.
- Dependabot vulnerability alerts and automated security updates enabled.
- **License:** MIT — see [LICENSE](LICENSE).

<!-- mcp-name: io.github.YashkumarNavadiya/audacity-mcp -->
