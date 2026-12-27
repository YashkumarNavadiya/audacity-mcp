import json
from pathlib import Path
from audacity_mcp.server import TOOLS, handle_rpc_request


def _call_tool(name: str, arguments: dict) -> dict:
    resp = handle_rpc_request({
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {"name": name, "arguments": arguments},
    })
    assert resp is not None
    result = resp["result"]
    assert not result.get("isError"), result["content"][0]["text"]
    return json.loads(result["content"][0]["text"])


def test_initialize_and_tools_list():
    init = handle_rpc_request({"jsonrpc": "2.0", "id": 1, "method": "initialize"})
    assert init["result"]["serverInfo"]["name"] == "audacity-mcp"
    listed = handle_rpc_request({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    names = {t["name"] for t in listed["result"]["tools"]}
    assert names == {t["name"] for t in TOOLS}
    assert len(names) == 7


def test_status_and_headless_audio_pipeline(tmp_path: Path):
    status = _call_tool("audacity_status", {})
    assert status["ffmpeg"] is not None
    assert status["ffprobe"] is not None

    tone = str(tmp_path / "tone.wav")
    trimmed = str(tmp_path / "trimmed.wav")
    faded = str(tmp_path / "faded.wav")
    mp3 = str(tmp_path / "out.mp3")

    batch = _call_tool("audacity_batch", {
        "steps": [
            {"tool": "audacity_track", "args": {"action": "generate_tone", "params": {"output_path": tone, "frequency": 440, "duration": 2.0}}},
            {"tool": "audacity_track", "args": {"action": "trim", "params": {"input_path": tone, "output_path": trimmed, "start": 0.2, "duration": 1.2}}},
            {"tool": "audacity_effect", "args": {"action": "fade", "params": {"input_path": trimmed, "output_path": faded, "fade_in_sec": 0.2, "fade_out_sec": 0.2}}},
            {"tool": "audacity_export", "args": {"action": "export_mp3", "params": {"input_path": faded, "output_path": mp3, "bitrate": "128k"}}},
        ]
    })
    assert batch["completed"] == 4
    probe = _call_tool("audacity_track", {"action": "probe", "params": {"input_path": mp3}})
    assert probe["codec"] == "mp3"
    assert 1.0 <= probe["duration_sec"] <= 1.4


def test_mod_script_pipe_mock(tmp_path: Path):
    to_p = tmp_path / "to.pipe"
    from_p = tmp_path / "from.pipe"
    to_p.write_text("", encoding="utf-8")
    from_p.write_text("BatchCommand finished: OK\n\n", encoding="utf-8")

    res = _call_tool("audacity_pipe", {
        "commands": ["GetInfo: Type=Tracks"],
        "to_pipe": str(to_p),
        "from_pipe": str(from_p),
    })
    assert len(res) == 1
    assert "OK" in res[0]["response"]
    assert "GetInfo: Type=Tracks" in to_p.read_text(encoding="utf-8")


def test_prompts_resources_and_allowed_roots():
    import os

    pl = handle_rpc_request({"jsonrpc": "2.0", "id": 10, "method": "prompts/list"})
    assert len(pl["result"]["prompts"]) >= 2
    pg = handle_rpc_request({"jsonrpc": "2.0", "id": 11, "method": "prompts/get", "params": {"name": "master_podcast", "arguments": {"input_path": "raw.wav", "output_path": "out.mp3"}}})
    assert "loudnorm" in pg["result"]["messages"][0]["content"]["text"]

    rl = handle_rpc_request({"jsonrpc": "2.0", "id": 12, "method": "resources/list"})
    assert rl["result"]["resources"][0]["uri"] == "audacity://effects"
    rr = handle_rpc_request({"jsonrpc": "2.0", "id": 13, "method": "resources/read", "params": {"uri": "audacity://effects"}})
    assert "noise_reduce" in rr["result"]["contents"][0]["text"]

    old = os.environ.get("AUDACITY_MCP_ALLOWED_ROOTS")
    try:
        os.environ["AUDACITY_MCP_ALLOWED_ROOTS"] = "/tmp/audacity_allowed_only"
        blocked = handle_rpc_request({"jsonrpc": "2.0", "id": 14, "method": "tools/call", "params": {"name": "audacity_track", "arguments": {"action": "probe", "params": {"input_path": "/etc/passwd"}}}})
        assert blocked["result"]["isError"] is True
        assert "PermissionError" in blocked["result"]["content"][0]["text"]
    finally:
        if old is None:
            os.environ.pop("AUDACITY_MCP_ALLOWED_ROOTS", None)
        else:
            os.environ["AUDACITY_MCP_ALLOWED_ROOTS"] = old
