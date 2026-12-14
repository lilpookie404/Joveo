import json
from threading import Thread

import httpx
import pytest
from test_core import FakeModel, fixture_tool, posting

from talent_scout.graph import create_graph
from talent_scout.web import Handler, Sessions, ThreadingHTTPServer


@pytest.fixture
def server():
    tool, calls = fixture_tool([posting(), posting()])
    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as app:
        app.sessions = Sessions(lambda: create_graph(FakeModel(vague=True), tool))
        thread = Thread(target=app.serve_forever, daemon=True)
        thread.start()
        origin = f"http://127.0.0.1:{app.server_port}"
        try:
            with httpx.Client(
                base_url=origin, headers={"Origin": origin}, trust_env=False
            ) as client:
                yield client, calls
        finally:
            app.shutdown()
            thread.join()


def test_web_resume_and_export(server):
    client, calls = server

    def run(data):
        response = client.post("/research", json=data)
        response.raise_for_status()
        return [json.loads(line) for line in response.text.splitlines()]

    pause = run({"request": "Engineer"})[-1]
    assert pause["questions"] == ["Which discipline?"] and not calls
    answer = {"token": pause["token"], "answers": ["Data Analyst"]}
    events = run(answer)
    assert calls == [30, 60, 90]
    assert any("batch 1 of 1" in e.get("status", "") for e in events)
    result = events[-1]
    assert result["brief"]["questions_and_answers"][0]["answer"] == "Data Analyst"
    assert result["brief"]["metrics"]["relevant"] == 1
    assert "adzuna:1" in result["markdown"]
    assert "error" in run(answer)[-1] and len(calls) == 3


def test_web_boundary(server):
    client, calls = server
    assert client.get("/.env").status_code == 404
    assert client.post("/research", json={"request": "  "}).status_code == 400
    assert (
        client.post(
            "/research", json={"request": "hi"}, headers={"Origin": "https://other.example"}
        ).status_code
        == 403
    )
    assert not calls


def test_saved_examples_without_research(server):
    client, calls = server
    for city, location in [("bengaluru", "Bangalore"), ("texas", "Austin, Texas")]:
        result = client.get(f"/examples/{city}").json()
        assert result["brief"]["request"]["location"] == location
        assert result["brief"]["sources"]
        assert location in result["markdown"]
    assert client.get("/examples/texas/tool_trace.json").status_code == 404
    assert not calls
