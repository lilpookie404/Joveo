"""Single-user, loopback-only web interface for the Scout graph."""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock
from uuid import uuid4

from langgraph.types import Command
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError, constr

from .config import load_model, secret
from .graph import ScoutError, create_graph
from .jobs import AdzunaClient, search_tool
from .reporting import markdown

STATIC = Path(__file__).with_name("static")
FILES = {
    "/": ("index.html", "text/html"),
    "/app.js": ("app.js", "text/javascript"),
    "/style.css": ("style.css", "text/css"),
}


SAMPLES = STATIC.parents[1] / "samples" / "current"
EXAMPLES = {
    "/examples/bengaluru": SAMPLES / "clear-bangalore",
    "/examples/texas": SAMPLES / "clarified-texas",
}


class Start(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    request: str = Field(min_length=1, max_length=4000)


class Resume(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    token: str = Field(pattern="^[0-9a-f]{32}$")
    answers: list[constr(min_length=1, max_length=2000)] = Field(min_length=1, max_length=3)


payload = TypeAdapter(Start | Resume)


class Sessions:
    """Keep only paused graphs. A resume token can be claimed exactly once."""

    def __init__(self, factory):
        self.factory = factory
        self.paused = {}
        self.lock = Lock()

    def events(self, data):
        if isinstance(data, Start):
            config = {"configurable": {"thread_id": uuid4().hex}, "recursion_limit": 45}
            graph = self.factory()
            entry = {"original": data.request}
        else:
            with self.lock:
                if data.token not in self.paused:
                    raise ScoutError("This session has ended. Start a new search.")
                graph, config, count = self.paused[data.token]
                if len(data.answers) != count:
                    raise ScoutError("Please answer every question.")
                del self.paused[data.token]
            entry = Command(resume=data.answers)

        yield {"status": "Reviewing your request"}
        for mode, event in graph.stream(entry, config, stream_mode=["updates", "custom"]):
            if mode == "custom":
                yield {"status": f"Reviewing batch {event['batch']} of {event['total']}"}
                continue
            for node, update in event.items():
                if node == "__interrupt__":
                    questions = update[0].value["questions"]
                    token = uuid4().hex
                    with self.lock:
                        if len(self.paused) >= 16:
                            del self.paused[next(iter(self.paused))]
                        self.paused[token] = graph, config, len(questions)
                    yield {"questions": questions, "token": token}
                    return
                if update.get("error"):
                    raise ScoutError(update["error"])
                if node == "interpret" and not update["request"].questions:
                    yield {"status": "Planning the search"}
                elif node == "plan":
                    plan = update["plan"]
                    yield {
                        "status": f"Search {len(update['history'])} of up to 3 · {plan.title} in {plan.location} · last {plan.max_days_old} days"
                    }
                elif node == "search":
                    yield {"status": f"{len(update['postings'])} unique postings collected so far"}
                elif node == "analyse":
                    count = sum(e.relevant for e in update["extractions"])
                    yield {"status": f"{count} relevant postings so far"}
                elif node == "metrics":
                    yield {"status": "Checking the brief against the evidence"}
                elif node == "brief":
                    brief = update["brief"]
                    yield {"brief": brief.model_dump(mode="json"), "markdown": markdown(brief)}
                    return


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        # Request bodies and local session details should stay out of terminal logs.
        pass

    def headers_for(self, mime):
        self.send_response(200)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; object-src 'none'",
        )
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()

    def do_GET(self):
        if self.path in EXAMPLES:
            folder = EXAMPLES[self.path]
            try:
                brief = json.loads((folder / "brief.json").read_text(encoding="utf-8"))
                text = (folder / "brief.md").read_text(encoding="utf-8")
            except (OSError, ValueError):
                return self.send_error(500)
            self.headers_for("application/json")
            return self.send_event({"brief": brief, "markdown": text})
        if self.path not in FILES:
            return self.send_error(404)
        name, mime = FILES[self.path]
        self.headers_for(mime)
        self.wfile.write((STATIC / name).read_bytes())

    def do_POST(self):
        host = f"127.0.0.1:{self.server.server_port}"
        if (
            self.path != "/research"
            or self.headers.get("Host") != host
            or self.headers.get("Origin") != "http://" + host
        ):
            return self.send_error(403)
        if self.headers.get_content_type() != "application/json":
            return self.send_error(415)
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 65536:
                return self.send_error(413)
            data = payload.validate_json(self.rfile.read(size))
        except (ValueError, ValidationError):
            return self.send_error(400)
        self.headers_for("application/x-ndjson")
        try:
            for event in self.server.sessions.events(data):
                self.send_event(event)
        except (BrokenPipeError, ConnectionResetError):
            return
        except ScoutError as error:
            self.send_event({"error": str(error)})
        except Exception:
            self.send_event(
                {
                    "error": "Research stopped. Check backend configuration and provider access, then retry."
                }
            )

    def send_event(self, event):
        self.wfile.write((json.dumps(event) + "\n").encode())
        self.wfile.flush()


def main():
    model = load_model()
    tool = search_tool(AdzunaClient(secret("ADZUNA_APP_ID"), secret("ADZUNA_APP_KEY")))
    with ThreadingHTTPServer(("127.0.0.1", 8765), Handler) as server:
        server.sessions = Sessions(lambda: create_graph(model, tool))
        print("Scout is ready at http://127.0.0.1:8765", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
