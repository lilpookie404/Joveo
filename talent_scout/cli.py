"""Interactive local run; resume uses the same graph and thread in one process."""

import argparse
import json
from pathlib import Path
from uuid import uuid4

from langgraph.types import Command

from .config import load_model, secret
from .graph import ScoutError, create_graph
from .jobs import AdzunaClient, search_tool
from .reporting import export, markdown


def main():
    parser = argparse.ArgumentParser(description="Generate an evidence-backed talent market brief")
    parser.add_argument("request", help="Role and location, e.g. Data Analyst, Bangalore")
    parser.add_argument("--target", type=int, default=30, help="Relevant-posting target, 1–300")
    parser.add_argument("--output", type=Path, default=Path("runs"))
    args = parser.parse_args()
    if not 1 <= len(args.request.strip()) <= 4000:
        parser.error("Request must contain 1–4000 characters")
    thread = uuid4().hex
    config = {"configurable": {"thread_id": thread}, "recursion_limit": 45}
    try:
        model = load_model()
        tool = search_tool(AdzunaClient(secret("ADZUNA_APP_ID"), secret("ADZUNA_APP_KEY")))
        graph = create_graph(model, tool, target=args.target)
        result = graph.invoke({"original": args.request}, config)
        while result.get("__interrupt__"):
            questions = result["__interrupt__"][0].value["questions"]
            answers = [input(f"{q}\n> ") for q in questions]
            result = graph.invoke(Command(resume=answers), config)
        if result.get("error"):
            raise ScoutError(result["error"])
        brief = result["brief"]
        destination = args.output / thread
        export(brief, destination)
        (destination / "tool_trace.json").write_text(
            json.dumps(result.get("tool_trace", []), indent=2) + "\n"
        )
        print(markdown(brief))
        print(f"Saved JSON and Markdown to {destination}")
    except (ScoutError, ValueError, OSError) as exc:
        parser.exit(1, f"Could not complete run: {exc}\n")
    except (KeyboardInterrupt, EOFError):
        parser.exit(1, "Run cancelled; in-memory checkpoint ends with this process.\n")


if __name__ == "__main__":
    main()
