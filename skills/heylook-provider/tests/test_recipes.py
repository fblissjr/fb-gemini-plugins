"""Executes pure-Python client recipes extracted from client_recipes.md.

Mirrors test_image_recipe.py: compiles the shipped markdown blocks directly
rather than copying helper code into the test file, so prose edits cannot
silently drift from verified behaviour.

Run: uv run pytest skills/heylook-provider/tests/ -q
"""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

import pytest

DOC = (
    Path(__file__).resolve().parents[1]
    / "skills" / "heylook-provider" / "references" / "client_recipes.md"
)


@lru_cache(maxsize=1)
def _python_blocks() -> list[str]:
    return re.findall(r"```python\n(.*?)```", DOC.read_text(), re.S)


def _block_with(needle: str) -> str:
    matches = [b for b in _python_blocks() if needle in b]
    assert len(matches) == 1, f"expected 1 block with {needle!r}, found {len(matches)}"
    return matches[0]


@lru_cache(maxsize=1)
def _preset_sync_resolve_ns() -> dict:
    ns: dict = {}
    exec(
        compile(
            _block_with("def build_preset_sync_body"),
            "client_recipes.md:preset_sync_resolve",
            "exec",
        ),
        ns,
    )
    return ns


@lru_cache(maxsize=1)
def _preset_ns() -> dict:
    ns: dict = {}
    exec(compile(_block_with("def apply_preset_to_request"), "client_recipes.md:preset", "exec"), ns)
    return ns


@lru_cache(maxsize=1)
def _thinking_ns() -> dict:
    ns: dict = {}
    exec(compile(_block_with("def thinking_options"), "client_recipes.md:thinking", "exec"), ns)
    return ns


@lru_cache(maxsize=1)
def _embeddings_ns() -> dict:
    ns: dict = {}
    exec(compile(_block_with("def plan_embedding_batches"), "client_recipes.md:embeddings", "exec"), ns)
    return ns


@lru_cache(maxsize=1)
def _streaming_ns() -> dict:
    ns: dict = {}
    exec(compile(_block_with("def stream_message"), "client_recipes.md:streaming", "exec"), ns)
    return ns


@lru_cache(maxsize=1)
def _audio_ns() -> dict:
    ns: dict = {}
    exec(compile(_block_with("def pick_stt_model"), "client_recipes.md:audio", "exec"), ns)
    return ns


@lru_cache(maxsize=1)
def _warm_ns() -> dict:
    ns: dict = {}
    exec(compile(_block_with("def warm_cache"), "client_recipes.md:warm", "exec"), ns)
    return ns


@lru_cache(maxsize=1)
def _image_detail_ns() -> dict:
    ns: dict = {}
    exec(compile(_block_with("def image_detail_options"), "client_recipes.md:image_detail", "exec"), ns)
    return ns


@lru_cache(maxsize=1)
def _branches_ns() -> dict:
    ns: dict = {}
    exec(compile(_block_with("def build_branches_body"), "client_recipes.md:branches", "exec"), ns)
    return ns


class TestPresetExpansion:
    def test_override_box_leaves_existing_system_prompt_when_preset_prompt_empty(self):
        apply_preset = _preset_ns()["apply_preset_to_request"]
        model_row = {"capabilities": ["chat"]}
        for blank in (None, ""):
            out = apply_preset(
                {"system_prompt": blank, "params": {"temperature": 0.4}},
                model_row,
                {"model": "m1", "system": "Keep me", "messages": [{"role": "user", "content": "hi"}]},
            )
            assert out["system"] == "Keep me"
            assert out["temperature"] == 0.4

    def test_empty_preset_prompt_omits_system_key_when_caller_omits_it(self):
        apply_preset = _preset_ns()["apply_preset_to_request"]
        out = apply_preset(
            {"system_prompt": None, "params": {"top_p": 0.9}},
            {"capabilities": ["chat"]},
            {"model": "m1", "messages": []},
        )
        assert "system" not in out
        assert out["top_p"] == 0.9

    def test_renames_thinking_and_budget_and_merges_into_object(self):
        apply_preset = _preset_ns()["apply_preset_to_request"]
        model_row = {"capabilities": ["chat", "thinking", "thinking_budget"]}
        out = apply_preset(
            {
                "system_prompt": "Be concise.",
                "params": {"enable_thinking": True, "thinking_budget_tokens": 256, "temperature": 0.7},
            },
            model_row,
            {"model": "m1", "messages": []},
        )
        assert out["system"] == "Be concise."
        assert out["thinking"] == {"type": "enabled", "budget_tokens": 256}
        assert "enable_thinking" not in out
        assert "thinking_budget_tokens" not in out

    def test_filters_thinking_loop_guard_by_capability_and_switch(self):
        apply_preset = _preset_ns()["apply_preset_to_request"]
        mlx_row = {"capabilities": ["chat", "thinking", "thinking_loop_guard"]}
        gguf_row = {"capabilities": ["chat", "thinking"]}

        # Forwarded on capable MLX model when thinking is enabled or default.
        out_mlx = apply_preset(
            {"params": {"thinking_loop_guard": "strict", "temperature": 0.7}},
            mlx_row,
            {"model": "m1", "messages": []},
        )
        assert out_mlx["thinking_loop_guard"] == "strict"

        # Dropped on GGUF (lacks thinking_loop_guard capability).
        out_gguf = apply_preset(
            {"params": {"thinking_loop_guard": "strict", "temperature": 0.7}},
            gguf_row,
            {"model": "g1", "messages": []},
        )
        assert "thinking_loop_guard" not in out_gguf

        # Dropped when enable_thinking is explicitly False.
        out_off = apply_preset(
            {"params": {"enable_thinking": False, "thinking_loop_guard": "standard"}},
            mlx_row,
            {"model": "m1", "messages": []},
        )
        assert out_off["thinking"] is False
        assert "thinking_loop_guard" not in out_off

    def test_drops_thinking_keys_when_model_lacks_capabilities(self):
        apply_preset = _preset_ns()["apply_preset_to_request"]
        out = apply_preset(
            {
                "system_prompt": None,
                "params": {"enable_thinking": False, "thinking_budget_tokens": 128, "seed": 42},
            },
            {"capabilities": ["chat"]},
            {"model": "m1", "messages": []},
        )
        assert "thinking" not in out
        assert out["seed"] == 42

    def test_filters_reasoning_effort_against_model_depth(self):
        apply_preset = _preset_ns()["apply_preset_to_request"]
        model_row = {
            "capabilities": ["chat", "reasoning_effort"],
            "engine": {"thinking": {"depth": {
                "values": ["low", "high"],
                "aliases": {"med": "medium"},
                "unknown": "raises",
            }}},
        }
        dropped = apply_preset(
            {"params": {"reasoning_effort": "xhigh"}},
            model_row,
            {"model": "m1", "messages": []},
        )
        assert "reasoning_effort" not in dropped

        kept_alias = apply_preset(
            {"params": {"reasoning_effort": "med"}},
            model_row,
            {"model": "m1", "messages": []},
        )
        assert kept_alias["reasoning_effort"] == "med"

        verbatim_row = {
            "capabilities": ["chat", "reasoning_effort"],
            "engine": {"thinking": {"depth": {"values": ["low"], "unknown": "verbatim"}}},
        }
        kept_verbatim = apply_preset(
            {"params": {"reasoning_effort": "custom_word"}},
            verbatim_row,
            {"model": "m1", "messages": []},
        )
        assert kept_verbatim["reasoning_effort"] == "custom_word"

    def test_caller_fields_win_over_preset(self):
        apply_preset = _preset_ns()["apply_preset_to_request"]
        out = apply_preset(
            {"system_prompt": "Preset system", "params": {"temperature": 0.2}},
            {"capabilities": ["chat"]},
            {"model": "m1", "system": "Caller system", "temperature": 0.8, "messages": []},
        )
        assert out["system"] == "Caller system"
        assert out["temperature"] == 0.8

    def test_preserves_zero_budget_uncap_sentinel_and_drops_budget_when_thinking_disabled(self):
        apply_preset = _preset_ns()["apply_preset_to_request"]
        model_row = {"capabilities": ["chat", "thinking", "thinking_budget"]}
        uncapped = apply_preset(
            {"params": {"thinking_budget_tokens": 0}},
            model_row,
            {"model": "m1", "messages": []},
        )
        assert uncapped["thinking"] == {"budget_tokens": 0}

        disabled = apply_preset(
            {"params": {"enable_thinking": False, "thinking_budget_tokens": 256}},
            model_row,
            {"model": "m1", "messages": []},
        )
        assert disabled["thinking"] is False


class TestPresetSyncAndResolveRecipes:
    def test_build_preset_sync_body_defaults_to_safe_dry_run_auto_update(self):
        build_sync = _preset_sync_resolve_ns()["build_preset_sync_body"]
        items = [
            {
                "external_key": "writing/editor",
                "name": "Editor",
                "system_prompt": "Edit tightly.",
                "prompt_mode": "append",
            }
        ]
        body = build_sync(items)
        assert body == {
            "presets": items,
            "mode": "dry_run",
            "overwrite": False,
            "auto_update": True,
            "sync_params": False,
            "reset_params": False,
        }

    def test_build_preset_resolve_body_preserves_chain_and_filters_none_params(self):
        build_resolve = _preset_sync_resolve_ns()["build_preset_resolve_body"]
        body = build_resolve(
            ["writing/editor", "creative-sketch"],
            "m1",
            system="Base system.",
            params={"thinking_budget_tokens": 0, "temperature": None, "top_k": 0},
        )
        assert body == {
            "presets": ["writing/editor", "creative-sketch"],
            "model": "m1",
            "system": "Base system.",
            "params": {"thinking_budget_tokens": 0, "top_k": 0},
        }

    def test_sync_and_resolve_recipes_target_server_first_routes(self):
        block = _block_with("def build_preset_sync_body")
        assert "/v1/presets/sync" in block
        assert "/v1/presets/resolve" in block
        assert "quote(id_or_key" in block

    def test_build_preset_resolve_body_supports_inline_media_and_first_user_hoist(self):
        ns = _preset_sync_resolve_ns()
        body = ns["build_preset_resolve_body"](["h3:recipe"], "gemma4", inline_media=False)
        assert body == {"presets": ["h3:recipe"], "model": "gemma4", "inline_media": False}

        hoist = ns["hoist_system_media_to_first_user"]
        img = {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": "AAA"}}
        original = [
            {"role": "assistant", "content": "Ready."},
            {"role": "user", "content": "Describe it."},
            {"role": "user", "content": "Follow-up."},
        ]
        hoisted = hoist(original, [img])
        assert original[1]["content"] == "Describe it."
        assert hoisted[0] == {"role": "assistant", "content": "Ready."}
        assert hoisted[1]["content"] == [img, {"type": "text", "text": "Describe it."}]
        assert hoisted[2] == {"role": "user", "content": "Follow-up."}

        block_msgs = [{"role": "user", "content": [{"type": "text", "text": "Already blocks"}]}]
        assert hoist(block_msgs, [img])[0]["content"] == [img, {"type": "text", "text": "Already blocks"}]


class TestThinkingOptions:
    def test_folds_off_values_and_omits_redundant_on_when_default_active(self):
        thinking_options = _thinking_ns()["thinking_options"]
        row = {
            "engine": {
                "thinking": {
                    "switch": "enable_thinking",
                    "depth": {
                        "values": ["none", "minimal", "high"],
                        "off": ["none"],
                        "default": "minimal",
                    },
                }
            }
        }
        opts = thinking_options(row)
        assert opts == [
            ("Default", {}),
            ("Off", {"thinking": False}),
            ("minimal", {"reasoning_effort": "minimal"}),
            ("high", {"reasoning_effort": "high"}),
        ]

    def test_offers_on_when_default_is_null_or_in_off(self):
        thinking_options = _thinking_ns()["thinking_options"]
        row = {
            "engine": {
                "thinking": {
                    "switch": "enable_thinking",
                    "depth": {"values": ["off", "low"], "off": ["off"], "default": "off"},
                }
            }
        }
        opts = thinking_options(row)
        assert opts == [
            ("Default", {}),
            ("Off", {"thinking": False}),
            ("On", {"thinking": True}),
            ("low", {"reasoning_effort": "low"}),
        ]


class TestEmbeddingBatchPlanner:
    def test_splits_by_item_limit_and_media_budget(self):
        plan = _embeddings_ns()["plan_embedding_batches"]
        limits = {"items": 2, "request_media_bytes": 1000}
        # base64 length 400 -> 300 decoded bytes; 75% of 1000 = 750
        item_300 = {"content": [{"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": "A" * 400}}]}
        item_600 = {"content": [{"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": "A" * 800}}]}
        text_only = {"content": [{"type": "text", "text": "hello"}]}

        batches = plan([text_only, text_only, text_only], limits)
        assert [len(b) for b in batches] == [2, 1]

        media_batches = plan([item_300, item_300, item_600], limits)
        assert [len(b) for b in media_batches] == [2, 1]

    def test_rejects_single_item_exceeding_media_cap(self):
        plan = _embeddings_ns()["plan_embedding_batches"]
        limits = {"items": 16, "request_media_bytes": 100}
        oversized = {"content": [{"type": "video", "source": {"type": "base64", "media_type": "video/mp4", "data": "A" * 200}}]}
        with pytest.raises(ValueError):
            plan([oversized], limits)

    def test_pick_ane_embedding_model_ignores_gpu_rows_and_checks_modalities(self):
        pick_ane = _embeddings_ns()["pick_ane_embedding_model"]
        mlx_row = {
            "id": "embeddinggemma-2-MLX-BF16",
            "capabilities": ["embedding", "text", "image", "audio", "video"],
            "engine": {
                "runtime": {"value": "mlx"},
                "embedding": {"modalities": ["text", "image", "audio", "video"]},
            },
        }
        ane_text_only = {
            "id": "embeddinggemma-2-ane-text",
            "capabilities": ["embedding", "text"],
            "engine": {
                "runtime": {"value": "coreai-ane"},
                "embedding": {"compute": "ane", "modalities": ["text"]},
            },
        }
        ane_vision = {
            "id": "embeddinggemma-2-ane",
            "capabilities": ["embedding", "text", "image", "audio"],
            "engine": {
                "runtime": {"value": "coreai-ane"},
                "embedding": {"compute": "ane", "modalities": ["text", "image", "audio"]},
            },
        }
        assert pick_ane([mlx_row, ane_text_only]) is None
        assert pick_ane([mlx_row, ane_text_only, ane_vision])["id"] == "embeddinggemma-2-ane"
        assert pick_ane([mlx_row, ane_text_only], need_modalities={"text"})["id"] == "embeddinggemma-2-ane-text"


def test_url_recipes_percent_encode_model_id():
    image_plan_block = _block_with("def image_plan")
    load_block = _block_with("/load")
    assert "quote(model" in image_plan_block
    assert "max_tokens" in image_plan_block
    assert "quote(model" in load_block


def test_warm_cache_recipe_compiles_with_open_turn_support():
    warm = _warm_ns()["warm_cache"]
    assert callable(warm)
    block = _block_with("def warm_cache")
    assert "open_final_user_turn" in block
    assert "/v1/cache/warm" in block


class TestStreamingAuthAndErrorHandling:
    def test_auth_headers_resolves_explicit_then_env_then_empty(self, monkeypatch):
        auth_headers = _streaming_ns()["_auth_headers"]
        monkeypatch.delenv("HEYLOOK_API_KEY", raising=False)
        assert auth_headers() == {}

        monkeypatch.setenv("HEYLOOK_API_KEY", "env-key")
        assert auth_headers() == {"x-api-key": "env-key"}
        assert auth_headers("explicit-key") == {"x-api-key": "explicit-key"}

    def test_http_error_distinguishes_503_overloaded_from_auth_misconfigured(self):
        import httpx

        ns = _streaming_ns()
        http_error = ns["_http_error"]
        overloaded_cls = ns["Overloaded"]

        overloaded_res = httpx.Response(
            503,
            headers={"Retry-After": "4"},
            json={"error": {"code": "model_overloaded", "message": "busy"}},
        )
        err_busy = http_error(overloaded_res)
        assert isinstance(err_busy, overloaded_cls)
        assert err_busy.retry_after == 4.0

        misconf_res = httpx.Response(
            503,
            json={
                "detail": "Key file has mode 0644; run chmod 600",
                "error": {"code": "auth_misconfigured", "message": "Key file has mode 0644"},
            },
        )
        err_misconf = http_error(misconf_res)
        assert not isinstance(err_misconf, overloaded_cls)
        assert "0644" in str(err_misconf)

    def test_http_error_treats_plain_503_oom_as_overloaded(self):
        import httpx

        ns = _streaming_ns()
        http_error = ns["_http_error"]
        overloaded_cls = ns["Overloaded"]

        oom_res = httpx.Response(503, json={"detail": "Metal out of memory"})
        err_oom = http_error(oom_res)
        assert isinstance(err_oom, overloaded_cls)
        assert err_oom.retry_after is None
        assert "Metal out of memory" in str(err_oom)

    def test_stream_message_raises_overloaded_only_for_overloaded_error(self, monkeypatch):
        import json as _json

        ns = _streaming_ns()
        stream_message = ns["stream_message"]
        overloaded_cls = ns["Overloaded"]

        def _make_client(err_type: str, err_msg: str):
            lines = [
                "event: error",
                "data: " + _json.dumps({"type": "error", "error": {"type": err_type, "message": err_msg}}),
                "",
            ]

            class _FakeResp:
                status_code = 200

                def __enter__(self):
                    return self

                def __exit__(self, *args):
                    return False

                def iter_lines(self):
                    return iter(lines)

            class _FakeClient:
                def __init__(self, *args, **kwargs):
                    pass

                def __enter__(self):
                    return self

                def __exit__(self, *args):
                    return False

                def stream(self, method, url, **kwargs):
                    return _FakeResp()

            return _FakeClient

        monkeypatch.setattr(ns["httpx"], "Client", _make_client("overloaded_error", "Metal OOM"))
        with pytest.raises(overloaded_cls, match="Metal OOM"):
            stream_message("http://localhost:8000", "m1", [{"role": "user", "content": "hi"}])

        for non_oom in ("api_error", "invalid_request_error"):
            monkeypatch.setattr(ns["httpx"], "Client", _make_client(non_oom, "boom"))
            with pytest.raises(RuntimeError, match=f"{non_oom}: boom") as exc_info:
                stream_message("http://localhost:8000", "m1", [{"role": "user", "content": "hi"}])
            assert not isinstance(exc_info.value, overloaded_cls)


class TestAudioRecipes:
    def test_pick_stt_model_prefers_ane_cohere_then_ane_then_mlx(self):
        pick = _audio_ns()["pick_stt_model"]
        rows = [
            {"id": "chat-only", "capabilities": ["chat"], "engine": {"audio": None}},
            {
                "id": "parakeet-mlx",
                "capabilities": ["stt"],
                "engine": {"audio": {"kind": "stt", "architecture": "parakeet"}},
            },
            {
                "id": "parakeet-ane",
                "capabilities": ["stt"],
                "engine": {"audio": {"kind": "stt", "architecture": "coreai_parakeet", "compute": "ane"}},
            },
            {
                "id": "cohere-nano-ane",
                "capabilities": ["stt"],
                "engine": {"audio": {"kind": "stt", "architecture": "coreai_cohere_asr_v2", "compute": "ane"}},
            },
        ]
        assert pick(rows)["id"] == "cohere-nano-ane"
        assert pick(rows[:-1])["id"] == "parakeet-ane"
        assert pick(rows[:2])["id"] == "parakeet-mlx"
        assert pick(rows[:1]) is None

    def test_pick_tts_model_prefers_dual_capable_custom_voice_and_prosody(self):
        pick = _audio_ns()["pick_tts_model"]
        base_clone = {
            "id": "Qwen3-TTS-12Hz-1.7B-Base-bf16",
            "capabilities": ["tts", "tts_streaming", "voice_cloning"],
        }
        custom_06b = {
            "id": "Qwen3-TTS-12Hz-0.6B-CustomVoice-bf16",
            "capabilities": ["tts", "tts_streaming"],
        }
        custom_17b = {
            "id": "Qwen3-TTS-12Hz-1.7B-CustomVoice-bf16",
            "capabilities": ["tts", "tts_streaming", "voice_cloning", "tts_instruct", "tts_prosody"],
        }
        assert pick([base_clone, custom_06b, custom_17b], prefer_voice_cloning=True)["id"] == custom_17b["id"]
        assert pick([custom_06b, base_clone], prefer_voice_cloning=True)["id"] == base_clone["id"]
        assert pick([base_clone, custom_06b, custom_17b])["id"] == custom_17b["id"]

    def test_build_tts_speech_body_omits_instruct_when_prosody_active(self):
        build = _audio_ns()["build_tts_speech_body"]
        # Neutral / zero prosody keeps instruct
        neutral = build("m-tts", "Hello", voice="serena", instruct="Cheerful tone", prosody={"warm": 0.0})
        assert neutral["instruct"] == "Cheerful tone"
        assert "prosody" not in neutral

        # Active prosody strips instruct so cached text instruct does not fight mood
        steered = build("m-tts", "Shh", voice="serena", instruct="Cheerful tone", prosody={"whisper": 1.1, "warm": 0.0})
        assert "instruct" not in steered
        assert steered["prosody"] == {"whisper": 1.1}
        assert "prosody_end" not in steered

        # Trajectory: neutral -> urgent ramp and warm -> neutral decay
        ramp = build("m-tts", "Now", voice="serena", instruct="Cheerful tone", prosody_end={"urgent": 0.85})
        assert "instruct" not in ramp
        assert "prosody" not in ramp
        assert ramp["prosody_end"] == {"urgent": 0.85}

        decay = build("m-tts", "Calm", voice="serena", prosody={"warm": 0.75}, prosody_end={})
        assert decay["prosody"] == {"warm": 0.75}
        assert decay["prosody_end"] == {}
        assert "seed" not in decay

        seeded = build(
            "m-tts",
            "Calm",
            voice="serena",
            temperature=0.8,
            top_k=30,
            subtalker_temperature=0.0,
            seed=42,
        )
        assert seeded["temperature"] == 0.8
        assert seeded["top_k"] == 30
        assert seeded["subtalker_temperature"] == 0.0
        assert seeded["seed"] == 42


class TestSharedPrefixBranchesRecipe:
    def test_build_branches_body_validates_arm_count_and_keys(self):
        build = _branches_ns()["build_branches_body"]
        body = build(
            "m1",
            [{"role": "user", "content": "Hello"}],
            [{"temperature": 0.9, "seed": 1}, {"temperature": 1.2, "seed": 2, "min_p": None}],
            system="Be vivid.",
            thinking=False,
        )
        assert body["model"] == "m1"
        assert body["system"] == "Be vivid."
        assert body["thinking"] is False
        assert body["stream"] is True
        assert body["branches"] == [{"temperature": 0.9, "seed": 1}, {"temperature": 1.2, "seed": 2}]

        with pytest.raises(ValueError, match="2..8"):
            build("m1", [], [{"seed": 1}])
        with pytest.raises(ValueError, match="forbidden"):
            build("m1", [], [{"seed": 1}, {"system": "nope"}])

    def test_stream_branches_demuxes_branch_index_and_stops_on_branches_stop(self, monkeypatch):
        import json as _json
        ns = _branches_ns()
        stream_branches = ns["stream_branches"]

        lines = [
            "event: content_block_delta",
            "data: " + _json.dumps({"branch_index": 0, "delta": {"type": "text_delta", "text": "A1"}}),
            "",
            "event: content_block_delta",
            "data: " + _json.dumps({"branch_index": 1, "delta": {"type": "thinking_delta", "thinking": "t"}}),
            "",
            "event: content_block_delta",
            "data: " + _json.dumps({"branch_index": 1, "delta": {"type": "text_delta", "text": "B1"}}),
            "",
            "event: message_delta",
            "data: " + _json.dumps({"branch_index": 0, "delta": {"stop_reason": "end_turn"}, "usage": {"output_tokens": 1}}),
            "",
            "event: branches_stop",
            "data: " + _json.dumps({"usage": {"output_tokens": 2}, "performance": {"generation_tps": 100.0}}),
            "",
        ]

        class _FakeResp:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def raise_for_status(self):
                return None

            def iter_lines(self):
                return iter(lines)

        class _FakeClient:
            def __init__(self, *args, **kwargs):
                pass

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def stream(self, method, url, **kwargs):
                assert method == "POST"
                assert url.endswith("/v1/messages/branches")
                return _FakeResp()

        monkeypatch.setattr(ns["httpx"], "Client", _FakeClient)
        seen = []
        arms, stop = stream_branches(
            "http://localhost:8000",
            "m1",
            [{"role": "user", "content": "Go"}],
            [{"seed": 1}, {"seed": 2}],
            on_text=lambda i, t: seen.append((i, t)),
        )
        assert arms[0]["text"] == "A1"
        assert arms[0]["stop_reason"] == "end_turn"
        assert arms[1]["thinking"] == "t"
        assert arms[1]["text"] == "B1"
        assert seen == [(0, "A1"), (1, "B1")]
        assert stop["usage"]["output_tokens"] == 2


class TestImageDetailOptions:
    def test_gemma4_offers_1120_above_auto_560_and_280(self):
        opts = _image_detail_ns()["image_detail_options"]
        row_280 = {
            "capabilities": ["chat", "vision"],
            "engine": {
                "runtime": {"value": "mlx"},
                "vision": {
                    "max_soft_tokens": 280,
                    "supported_soft_tokens": [70, 140, 280, 560, 1120],
                },
            },
        }
        assert opts(row_280) == (280, [140, 560, 1120])

        # Auto=560 (e.g. image_max_tokens=560) must NOT cap selectable options at 560.
        row_560 = {
            "capabilities": ["chat", "vision"],
            "engine": {
                "runtime": {"value": "mlx"},
                "vision": {
                    "max_soft_tokens": 560,
                    "supported_soft_tokens": [70, 140, 280, 560, 1120],
                },
            },
        }
        assert opts(row_560) == (560, [140, 280, 1120])

    def test_pixel_scaled_mlx_and_gguf_or_text_models(self):
        opts = _image_detail_ns()["image_detail_options"]
        qwen = {
            "capabilities": ["chat", "vision"],
            "engine": {
                "runtime": {"value": "mlx"},
                "vision": {"max_soft_tokens": None, "supported_soft_tokens": None},
            },
        }
        assert opts(qwen) == (None, [256, 512, 1024])

        gguf = {
            "capabilities": ["chat", "vision"],
            "engine": {
                "runtime": {"value": "llama.cpp"},
                "vision": {"max_soft_tokens": None, "supported_soft_tokens": None},
            },
        }
        assert opts(gguf) == (None, [])

        text_only = {
            "capabilities": ["chat"],
            "engine": {"runtime": {"value": "mlx"}, "vision": None},
        }
        assert opts(text_only) == (None, [])
