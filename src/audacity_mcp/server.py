from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any


def _tool(name: str, description: str, properties: dict[str, Any], required: list[str] | None = None) -> dict[str, Any]:
    schema: dict[str, Any] = {"type": "object", "properties": properties}
    if required:
        schema["required"] = required
    return {"name": name, "description": description, "inputSchema": schema}


TOOLS: list[dict[str, Any]] = [
    _tool("audacity_status", "Check audacity GUI, mod-script-pipe, ffmpeg, ffprobe, and sox availability", {}),
    _tool(
        "audacity_pipe",
        "Send raw Audacity mod-script-pipe commands (e.g. 'GetInfo: Type=Tracks', 'Play:', 'Stop:')",
        {
            "commands": {"type": "array", "items": {"type": "string"}},
            "to_pipe": {"type": "string", "description": "Optional override for write pipe path"},
            "from_pipe": {"type": "string", "description": "Optional override for read pipe path"},
        },
        ["commands"],
    ),
    _tool(
        "audacity_track",
        "Audio track & file ops: probe, trim, concat, mix, split_channels, generate_tone, generate_silence, convert",
        {
            "action": {
                "type": "string",
                "enum": ["probe", "trim", "concat", "mix", "split_channels", "generate_tone", "generate_silence", "convert"],
            },
            "params": {"type": "object", "default": {}},
        },
        ["action"],
    ),
    _tool(
        "audacity_effect",
        "Audio DSP & restoration: normalize, loudnorm, amplify, fade, noise_reduce, eq, compress, tempo_pitch, reverb, reverse",
        {
            "action": {
                "type": "string",
                "enum": ["normalize", "loudnorm", "amplify", "fade", "noise_reduce", "eq", "compress", "tempo_pitch", "reverb", "reverse"],
            },
            "params": {"type": "object", "default": {}},
        },
        ["action"],
    ),
    _tool(
        "audacity_export",
        "Export/transcode audio: export_mp3, export_wav, export_flac, export_ogg, extract_audio",
        {
            "action": {"type": "string", "enum": ["export_mp3", "export_wav", "export_flac", "export_ogg", "extract_audio"]},
            "params": {"type": "object", "default": {}},
        },
        ["action"],
    ),
    _tool(
        "audacity_batch",
        "Execute multiple audacity_pipe, audacity_track, audacity_effect, or audacity_export steps in one MCP call",
        {"steps": {"type": "array", "items": {"type": "object"}}},
        ["steps"],
    ),
    _tool(
        "audacity_launch_gui",
        "Launch Audacity desktop GUI, optionally opening an audio or .aup3 file",
        {"file_path": {"type": "string", "default": ""}},
    ),
]


def _default_pipe_paths() -> tuple[str, str]:
    uid = os.getuid() if hasattr(os, "getuid") else 1000
    eol = "" if os.name == "nt" else f".{uid}"
    if os.name == "nt":
        return r"\\.\pipe\ToSrvPipe", r"\\.\pipe\FromSrvPipe"
    return (
        f"/tmp/audacity_script_pipe.to{eol}",  # nosec B108
        f"/tmp/audacity_script_pipe.from{eol}",  # nosec B108
    )


def _require_bin(name: str) -> str:
    path = shutil.which(name)
    if not path:
        raise RuntimeError(f"Required binary '{name}' not found in PATH")
    return path


def _run_cmd(cmd: list[str], timeout: int = 300) -> str:
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)  # nosec B603 - cmd is a validated list without shell=True
    if proc.returncode != 0:
        raise RuntimeError(f"Command failed ({proc.returncode}): {' '.join(cmd)}\n{proc.stderr.strip()}")
    return proc.stdout


def _probe_audio(file_path: str) -> dict[str, Any]:
    p = Path(file_path)
    if not p.is_file():
        raise FileNotFoundError(f"Audio file not found: {file_path}")
    ffprobe = _require_bin("ffprobe")
    out = _run_cmd([
        ffprobe, "-v", "quiet", "-print_format", "json",
        "-show_format", "-show_streams", str(p),
    ])
    data = json.loads(out)
    audio_streams = [s for s in data.get("streams", []) if s.get("codec_type") == "audio"]
    fmt = data.get("format", {})
    stream0 = audio_streams[0] if audio_streams else {}
    return {
        "path": str(p),
        "format": fmt.get("format_name"),
        "duration_sec": float(fmt.get("duration", 0.0)),
        "size_bytes": int(fmt.get("size", 0)),
        "bit_rate": int(fmt.get("bit_rate", 0)) if fmt.get("bit_rate") else None,
        "codec": stream0.get("codec_name"),
        "sample_rate": int(stream0.get("sample_rate", 0)) if stream0.get("sample_rate") else None,
        "channels": stream0.get("channels"),
    }


def _send_pipe_commands(commands: list[str], to_pipe: str | None = None, from_pipe: str | None = None) -> list[dict[str, str]]:
    default_to, default_from = _default_pipe_paths()
    w_path = to_pipe or default_to
    r_path = from_pipe or default_from
    if not Path(w_path).exists() or not Path(r_path).exists():
        raise FileNotFoundError(
            f"Audacity mod-script-pipe not found ({w_path}, {r_path}). "
            "Enable mod-script-pipe in Audacity Preferences -> Modules and restart Audacity."
        )
    eol = "\r\n\0" if os.name == "nt" else "\n"
    results: list[dict[str, str]] = []
    with open(w_path, "w", encoding="utf-8") as wf, open(r_path, "r", encoding="utf-8") as rf:
        for cmd in commands:
            wf.write(cmd.rstrip("\r\n") + eol)
            wf.flush()
            lines: list[str] = []
            while True:
                line = rf.readline()
                if not line or line == "\n":
                    if lines:
                        break
                    if not line:
                        break
                else:
                    lines.append(line.rstrip("\r\n"))
            results.append({"command": cmd, "response": "\n".join(lines)})
    return results


def _handle_track(action: str, params: dict[str, Any]) -> dict[str, Any]:
    if action == "probe":
        return _probe_audio(params["input_path"])

    ffmpeg = _require_bin("ffmpeg")

    if action == "generate_tone":
        out = params["output_path"]
        freq = float(params.get("frequency", 440.0))
        dur = float(params.get("duration", 2.0))
        sr = int(params.get("sample_rate", 44100))
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        _run_cmd([ffmpeg, "-y", "-f", "lavfi", "-i", f"sine=frequency={freq}:sample_rate={sr}:duration={dur}", out])
        return {"output_path": out, "frequency": freq, "duration": dur, "sample_rate": sr}

    if action == "generate_silence":
        out = params["output_path"]
        dur = float(params.get("duration", 2.0))
        sr = int(params.get("sample_rate", 44100))
        ch = int(params.get("channels", 2))
        layout = "stereo" if ch == 2 else "mono"
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        _run_cmd([ffmpeg, "-y", "-f", "lavfi", "-i", f"anullsrc=channel_layout={layout}:sample_rate={sr}", "-t", str(dur), out])
        return {"output_path": out, "duration": dur, "sample_rate": sr, "channels": ch}

    if action == "trim":
        inp, out = params["input_path"], params["output_path"]
        start = float(params.get("start", 0.0))
        cmd = [ffmpeg, "-y", "-ss", str(start), "-i", inp]
        if "end" in params:
            cmd.extend(["-to", str(float(params["end"]) - start)])
        elif "duration" in params:
            cmd.extend(["-t", str(float(params["duration"]))])
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        cmd.append(out)
        _run_cmd(cmd)
        return {"output_path": out, "start": start}

    if action == "concat":
        inputs: list[str] = params["input_paths"]
        out = params["output_path"]
        if not inputs:
            raise ValueError("input_paths must not be empty")
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        cmd = [ffmpeg, "-y"]
        for p in inputs:
            cmd.extend(["-i", p])
        filter_str = "".join(f"[{i}:a]" for i in range(len(inputs))) + f"concat=n={len(inputs)}:v=0:a=1[aout]"
        cmd.extend(["-filter_complex", filter_str, "-map", "[aout]", out])
        _run_cmd(cmd)
        return {"output_path": out, "inputs": len(inputs)}

    if action == "mix":
        inputs = params["input_paths"]
        out = params["output_path"]
        if len(inputs) < 2:
            raise ValueError("mix requires at least 2 input_paths")
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        cmd = [ffmpeg, "-y"]
        for p in inputs:
            cmd.extend(["-i", p])
        duration_mode = params.get("duration", "longest")
        cmd.extend(["-filter_complex", f"amix=inputs={len(inputs)}:duration={duration_mode}:normalize=0", out])
        _run_cmd(cmd)
        return {"output_path": out, "mixed": len(inputs)}

    if action == "split_channels":
        inp = params["input_path"]
        left = params["left_path"]
        right = params["right_path"]
        Path(left).parent.mkdir(parents=True, exist_ok=True)
        Path(right).parent.mkdir(parents=True, exist_ok=True)
        _run_cmd([
            ffmpeg, "-y", "-i", inp,
            "-filter_complex", "channelsplit=channel_layout=stereo[FL][FR]",
            "-map", "[FL]", left, "-map", "[FR]", right,
        ])
        return {"left_path": left, "right_path": right}

    if action == "convert":
        inp, out = params["input_path"], params["output_path"]
        cmd = [ffmpeg, "-y", "-i", inp]
        if "sample_rate" in params:
            cmd.extend(["-ar", str(int(params["sample_rate"]))])
        if "channels" in params:
            cmd.extend(["-ac", str(int(params["channels"]))])
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        cmd.append(out)
        _run_cmd(cmd)
        return {"output_path": out}

    raise ValueError(f"Unknown track action: {action}")


def _handle_effect(action: str, params: dict[str, Any]) -> dict[str, Any]:
    inp = params["input_path"]
    out = params["output_path"]
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    ffmpeg = _require_bin("ffmpeg")

    if action == "normalize":
        sox = shutil.which("sox")
        if sox:
            level = float(params.get("target_db", -1.0))
            _run_cmd([sox, inp, out, "norm", str(level)])
            return {"output_path": out, "engine": "sox", "target_db": level}
        _run_cmd([ffmpeg, "-y", "-i", inp, "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", out])
        return {"output_path": out, "engine": "ffmpeg"}

    if action == "loudnorm":
        i_val = float(params.get("integrated_lufs", -14.0))
        tp_val = float(params.get("true_peak_db", -1.0))
        _run_cmd([ffmpeg, "-y", "-i", inp, "-af", f"loudnorm=I={i_val}:TP={tp_val}:LRA=11", out])
        return {"output_path": out, "integrated_lufs": i_val, "true_peak_db": tp_val}

    if action == "amplify":
        db = float(params.get("gain_db", 0.0))
        _run_cmd([ffmpeg, "-y", "-i", inp, "-af", f"volume={db}dB", out])
        return {"output_path": out, "gain_db": db}

    if action == "fade":
        fade_in = float(params.get("fade_in_sec", 0.0))
        fade_out = float(params.get("fade_out_sec", 0.0))
        filters: list[str] = []
        if fade_in > 0:
            filters.append(f"afade=t=in:st=0:d={fade_in}")
        if fade_out > 0:
            dur = _probe_audio(inp)["duration_sec"]
            st = max(0.0, dur - fade_out)
            filters.append(f"afade=t=out:st={st}:d={fade_out}")
        if not filters:
            raise ValueError("Specify fade_in_sec > 0 or fade_out_sec > 0")
        _run_cmd([ffmpeg, "-y", "-i", inp, "-af", ",".join(filters), out])
        return {"output_path": out, "fade_in_sec": fade_in, "fade_out_sec": fade_out}

    if action == "noise_reduce":
        nr = float(params.get("nr_db", 12.0))
        nf = float(params.get("noise_floor_db", -25.0))
        _run_cmd([ffmpeg, "-y", "-i", inp, "-af", f"afftdn=nr={nr}:nf={nf}", out])
        return {"output_path": out, "nr_db": nr, "noise_floor_db": nf}

    if action == "eq":
        freq = float(params.get("frequency", 1000.0))
        width = float(params.get("width_hz", 200.0))
        gain = float(params.get("gain_db", 0.0))
        _run_cmd([ffmpeg, "-y", "-i", inp, "-af", f"equalizer=f={freq}:width_type=h:width={width}:g={gain}", out])
        return {"output_path": out, "frequency": freq, "gain_db": gain}

    if action == "compress":
        thresh = float(params.get("threshold_db", -20.0))
        ratio = float(params.get("ratio", 4.0))
        _run_cmd([ffmpeg, "-y", "-i", inp, "-af", f"acompressor=threshold={thresh}dB:ratio={ratio}:attack=20:release=250", out])
        return {"output_path": out, "threshold_db": thresh, "ratio": ratio}

    if action == "tempo_pitch":
        tempo = float(params.get("tempo", 1.0))
        pitch_semitones = float(params.get("pitch_semitones", 0.0))
        sox = shutil.which("sox")
        if sox and pitch_semitones != 0.0:
            cents = int(round(pitch_semitones * 100))
            effects = ["pitch", str(cents)]
            if tempo != 1.0:
                effects.extend(["tempo", str(tempo)])
            _run_cmd([sox, inp, out, *effects])
            return {"output_path": out, "engine": "sox", "tempo": tempo, "pitch_semitones": pitch_semitones}
        _run_cmd([ffmpeg, "-y", "-i", inp, "-af", f"atempo={tempo}", out])
        return {"output_path": out, "engine": "ffmpeg", "tempo": tempo}

    if action == "reverb":
        sox = _require_bin("sox")
        reverberance = float(params.get("reverberance", 50.0))
        room_scale = float(params.get("room_scale", 100.0))
        _run_cmd([sox, inp, out, "reverb", str(reverberance), "50", str(room_scale)])
        return {"output_path": out, "reverberance": reverberance, "room_scale": room_scale}

    if action == "reverse":
        _run_cmd([ffmpeg, "-y", "-i", inp, "-af", "areverse", out])
        return {"output_path": out}

    raise ValueError(f"Unknown effect action: {action}")


def _handle_export(action: str, params: dict[str, Any]) -> dict[str, Any]:
    inp = params["input_path"]
    out = params["output_path"]
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    ffmpeg = _require_bin("ffmpeg")

    cmd = [ffmpeg, "-y", "-i", inp]
    if "sample_rate" in params:
        cmd.extend(["-ar", str(int(params["sample_rate"]))])
    if "channels" in params:
        cmd.extend(["-ac", str(int(params["channels"]))])

    if action == "export_mp3":
        bitrate = str(params.get("bitrate", "192k"))
        cmd.extend(["-c:a", "libmp3lame", "-b:a", bitrate, out])
    elif action == "export_wav":
        codec = str(params.get("codec", "pcm_s16le"))
        cmd.extend(["-c:a", codec, out])
    elif action == "export_flac":
        cmd.extend(["-c:a", "flac", out])
    elif action == "export_ogg":
        q = str(params.get("quality", 5))
        cmd.extend(["-c:a", "libvorbis", "-q:a", q, out])
    elif action == "extract_audio":
        cmd.extend(["-vn", out])
    else:
        raise ValueError(f"Unknown export action: {action}")

    _run_cmd(cmd)
    return {"output_path": out, "action": action}


def _dispatch_tool(name: str, args: dict[str, Any]) -> Any:
    if name == "audacity_status":
        to_p, from_p = _default_pipe_paths()
        return {
            "audacity": shutil.which("audacity"),
            "ffmpeg": shutil.which("ffmpeg"),
            "ffprobe": shutil.which("ffprobe"),
            "sox": shutil.which("sox"),
            "mod_script_pipe": {
                "to_pipe": to_p,
                "from_pipe": from_p,
                "ready": Path(to_p).exists() and Path(from_p).exists(),
            },
        }
    if name == "audacity_pipe":
        return _send_pipe_commands(
            args["commands"],
            to_pipe=args.get("to_pipe"),
            from_pipe=args.get("from_pipe"),
        )
    if name == "audacity_track":
        return _handle_track(args["action"], args.get("params", {}))
    if name == "audacity_effect":
        return _handle_effect(args["action"], args.get("params", {}))
    if name == "audacity_export":
        return _handle_export(args["action"], args.get("params", {}))
    if name == "audacity_batch":
        results = []
        for idx, step in enumerate(args.get("steps", [])):
            tool_name = step.get("tool", "")
            if tool_name == "audacity_batch":
                raise ValueError("Nested audacity_batch calls are not allowed")
            results.append({"step": idx, "tool": tool_name, "result": _dispatch_tool(tool_name, step.get("args", {}))})
        return {"completed": len(results), "results": results}
    if name == "audacity_launch_gui":
        audacity_bin = _require_bin("audacity")
        cmd = [audacity_bin]
        fp = args.get("file_path", "")
        if fp:
            cmd.append(fp)
        proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)  # nosec B603 - validated executable
        return {"launched": True, "pid": proc.pid, "file_path": fp or None}
    raise ValueError(f"Unknown tool: {name}")


def handle_rpc_request(req: dict[str, Any]) -> dict[str, Any] | None:
    req_id = req.get("id")
    method = req.get("method")
    if method == "notifications/initialized":
        return None
    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "audacity-mcp", "version": "0.1.0"},
            },
        }
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}
    if method == "tools/call":
        params = req.get("params", {})
        name = params.get("name", "")
        args = params.get("arguments", {})
        try:
            result = _dispatch_tool(name, args)
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {"content": [{"type": "text", "text": json.dumps(result, indent=2)}]},
            }
        except Exception as exc:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "isError": True,
                    "content": [{"type": "text", "text": f"{type(exc).__name__}: {exc}"}],
                },
            }
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Method not found: {method}"}}


def main() -> None:
    for line in sys.stdin:
        raw = line.strip()
        if not raw:
            continue
        try:
            req = json.loads(raw)
        except json.JSONDecodeError as exc:
            sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": str(exc)}}) + "\n")
            sys.stdout.flush()
            continue
        resp = handle_rpc_request(req)
        if resp is not None:
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
