"""Exercise the review worker with the real SDK and an offline HTTP transport."""

import json
import unittest
from types import SimpleNamespace

import httpx2
from openai import APIConnectionError, AsyncOpenAI
from pydantic import SecretStr

from app.services.ai_review_worker import generate

CLAIM = {
    "base_url": "https://review.invalid/v1",
    "model": "test-model",
    "context": {"items": [{"position": 0, "code": "indicator"}]},
}
ITEM = {
    "position": 0,
    "code": "indicator",
    "explanation": "按快照记录复核",
    "checks": ["核对原始材料"],
}
CONFIG = SimpleNamespace(
    OPENAI_API_KEY=SecretStr("test-key"),
    OPENAI_REASONING_EFFORT=None,
    AI_REVIEW_IDLE_TIMEOUT=5,
    AI_REVIEW_TOTAL_TIMEOUT=10,
    AI_REVIEW_MAX_OUTPUT_TOKENS=128,
)


class InterruptedStream(httpx2.AsyncByteStream):
    async def __aiter__(self):
        yield b": stream opened" + bytes((10, 10))
        raise httpx2.ReadError("simulated interruption")


class AIReviewSDKTest(unittest.IsolatedAsyncioTestCase):
    @staticmethod
    def client_factory(handler):
        def factory(**kwargs):
            return AsyncOpenAI(
                **kwargs,
                http_client=httpx2.AsyncClient(transport=httpx2.MockTransport(handler)),
            )

        return factory

    async def test_responses_stream_returns_validated_output(self):
        payload = json.dumps({"items": [ITEM]}, ensure_ascii=False)
        event = {
            "type": "response.completed",
            "sequence_number": 0,
            "response": {
                "id": "resp_fixture",
                "object": "response",
                "status": "completed",
                "output": [
                    {
                        "id": "msg_fixture",
                        "type": "message",
                        "role": "assistant",
                        "status": "completed",
                        "content": [{"type": "output_text", "text": payload, "annotations": []}],
                    }
                ],
            },
        }

        async def respond(request):
            self.assertEqual(request.method, "POST")
            self.assertEqual(request.url.path, "/v1/responses")
            body = json.loads(request.content)
            self.assertTrue(body["stream"])
            self.assertEqual(body["text"]["format"]["type"], "json_schema")
            return httpx2.Response(
                200,
                headers={"content-type": "text/event-stream"},
                content=f"data: {json.dumps(event)}".encode() + bytes((10, 10)),
            )

        async def publish(_preview):
            return True

        items, usage = await generate(CLAIM, publish, CONFIG, self.client_factory(respond))
        self.assertEqual(items, [ITEM])
        self.assertIsNone(usage)

    async def test_sdk_normalizes_interrupted_stream(self):
        async def respond(_request):
            return httpx2.Response(
                200,
                headers={"content-type": "text/event-stream"},
                stream=InterruptedStream(),
            )

        async def publish(_preview):
            return True

        with self.assertRaises(APIConnectionError):
            await generate(CLAIM, publish, CONFIG, self.client_factory(respond))
