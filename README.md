# audacity-mcp

A token-efficient, zero-dependency **Model Context Protocol (MCP)** server for **Audacity**, supporting both live GUI control over `mod-script-pipe` and headless batch DSP/editing via `ffmpeg`, `ffprobe`, and `sox`.

## Tools (7 Compact Grouped Tools)

- `audacity_status`: Check `audacity`, `mod-script-pipe`, `ffmpeg`, `ffprobe`, and `sox` availability.
- `audacity_pipe`: Send raw Audacity scripting commands (`GetInfo: Type=Tracks`, `Play:`, `Stop:`, `Do:`, etc.) over `mod-script-pipe`.
- `audacity_track`: `probe`, `trim`, `concat`, `mix`, `split_channels`, `generate_tone`, `generate_silence`, `convert`.
- `audacity_effect`: `normalize`, `loudnorm`, `amplify`, `fade`, `noise_reduce`, `eq`, `compress`, `tempo_pitch`, `reverb`, `reverse`.
- `audacity_export`: `export_mp3`, `export_wav`, `export_flac`, `export_ogg`, `extract_audio`.
- `audacity_batch`: Run multiple track, effect, export, or pipe operations in a single MCP call.
- `audacity_launch_gui`: Launch the Audacity desktop GUI, optionally opening an audio or `.aup3` file.

## Installation

```bash
pip install -e .
audacity-mcp
```

## Development

```bash
PYTHONPATH=src pytest -q tests/
bandit -q -ll src/audacity_mcp/server.py
```

## License

MIT — see [LICENSE](LICENSE).
