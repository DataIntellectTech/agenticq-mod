"""Visual review never needs a live provider."""
import asyncio
import json
from types import SimpleNamespace

import httpx
from starlette.requests import Request

from agenticq.edge.visual import VisualReview


def test_review():
    async def exercise():
        config = SimpleNamespace(vision_model="fixture", vision_url="https://example.invalid",
                                 vision_users="alice", vision_key="")
        reviewer = VisualReview(config)
        assert reviewer.options("bob") == {"images": False, "review": False}
        seen = []

        def mock(request):
            seen.append(request)
            if len(seen) > 2:
                return httpx.Response(503)
            assert str(request.url) == config.vision_url + "/v1/chat/completions"
            assert "authorization" not in request.headers
            assert json.loads(request.content)["model"] == "fixture"
            content = json.dumps({"issues": ["clipping", "download"], "expand": "V2", "description": "x" * 350})
            return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})

        async with httpx.AsyncClient(transport=httpx.MockTransport(mock)) as http:
            async def send(user="alice", **extra):
                data = dict({"scope": "chart", "mode": "review", "consent": True,
                             "image": "data:image/jpeg;base64,/9j//9k="}, **extra)

                async def receive():
                    return {"type": "http.request", "body": json.dumps(data).encode()}

                return await reviewer.handle(Request({"type": "http", "agq.user": user}, receive), http)

            assert (await send("bob")).status_code == 403
            assert (await send(consent=False)).status_code == 400
            assert (await send(image="bad")).status_code == 400
            assert (await send(image="x" * 1_500_000)).status_code == 413
            assert (await send(mode="realtime", image=None)).status_code == 200
            assert not seen
            result = await send()
            assert json.loads(result.body) == {"issues": ["clipping"], "description": "x" * 250}
            assert (await send()).status_code == 429
            reviewer.last.clear()
            board = await send(scope="board")
            assert json.loads(board.body)["expand"] == "V2"
            reviewer.last.clear()
            assert (await send()).status_code == 502
            assert not reviewer.busy

    asyncio.run(exercise())
