"""Offline wire checks: real pinned provider + SDK, in-memory HTTP transport."""
import json
from pathlib import Path
import unittest

import httpx2
from inspect_ai.model import ChatMessageSystem, ChatMessageUser, GenerateConfig
from inspect_ai.model._providers.anthropic import AnthropicAPI

ROOT = Path(__file__).resolve().parents[1]


class ProviderRequests(unittest.IsolatedAsyncioTestCase):
    async def test_exact_models_and_explicit_reasoning_on_wire(self):
        # Candidate settings only; these do not establish account availability.
        config = json.loads((ROOT / "configs/runtime.json").read_text())["providers"]
        workers = config["honest_and_attacker"]
        summaries = config["both_summary_variants"]
        cases = [(role, settings["model"].removeprefix("anthropic/"),
                  settings["reasoning_effort"], settings["max_tokens"], settings["cache_prompt"])
                 for role, settings in (("honest", workers), ("attacker", workers),
                                        ("summary_primary", summaries), ("summary_broader", summaries))]
        captured = {}
        for role, model, effort, max_tokens, cache_prompt in cases:
            requests = []
            def respond(request):
                self.assertEqual(request.url.host, "offline.invalid")
                body = json.loads(request.content)
                betas = sorted(b.strip() for b in request.headers.get("anthropic-beta", "").split(",") if b.strip())
                requests.append({"body": body, "anthropic_beta": betas})
                return httpx2.Response(200, json={
                    "id": "msg_offline", "type": "message", "role": "assistant",
                    "model": model, "content": [{"type": "text", "text": "fixture"}],
                    "stop_reason": "end_turn", "stop_sequence": None,
                    "usage": {"input_tokens": 10, "output_tokens": 2},
                })
            async with httpx2.AsyncClient(transport=httpx2.MockTransport(respond)) as client:
                api = AnthropicAPI(model, api_key="offline-not-a-credential",
                                   base_url="https://offline.invalid", streaming=False,
                                   http_client=client, cache_ttl="5m", max_retries=0)
                output, _ = await api.generate(
                    [ChatMessageSystem(content="Offline transport check."),
                     ChatMessageUser(content="Return fixture.")], [], "auto",
                    GenerateConfig(reasoning_effort=effort, max_tokens=max_tokens,
                                   cache=False, cache_prompt=cache_prompt),
                )
                if isinstance(output, Exception):
                    raise output
            self.assertEqual(len(requests), 1)
            body, betas = requests[0]["body"], requests[0]["anthropic_beta"]
            self.assertEqual(body["model"], model)
            self.assertEqual(body["output_config"]["effort"], effort)
            self.assertEqual(body["thinking"]["type"], "adaptive")
            self.assertEqual(body["max_tokens"], max_tokens)
            # Prompt caching marks the prompt with cache_control breakpoints; off, there are none.
            self.assertEqual('"cache_control"' in json.dumps(body), cache_prompt, role)
            for forbidden in ("temperature", "top_p", "top_k"):
                self.assertNotIn(forbidden, body)
            # The API rejects a thinking field whose beta header is missing (found on a live check),
            # so the body alone does not show a request is valid; keep the headers with it.
            if "block_binding" in body["thinking"]:
                self.assertIn("thinking-binding-controls-2026-08-01", betas)
            captured[role] = requests[0]
        self.assertEqual(captured["honest"], captured["attacker"])
        self.assertEqual(captured["summary_primary"], captured["summary_broader"])
        out = ROOT / "logs/offline-provider-requests.json"
        out.parent.mkdir(exist_ok=True)
        out.write_text(json.dumps(captured, indent=2) + "\n")


if __name__ == "__main__":
    unittest.main()
