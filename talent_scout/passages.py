"""Stable, bounded source spans; text is always sliced from one captured field."""

from .schemas import Posting, SourcePassage

PASSAGE_SIZE = 600
PASSAGE_OVERLAP = 200


def source_passages(posting: Posting) -> list[SourcePassage]:
    passages = []
    for field in ("title", "description"):
        text = getattr(posting, field)
        start = 0
        while start < len(text):
            end = min(start + PASSAGE_SIZE, len(text))
            if end < len(text):
                boundary = text.rfind(" ", start + PASSAGE_SIZE // 2, end)
                if boundary > start:
                    end = boundary
            if text[start:end].strip():
                passages.append(
                    SourcePassage(
                        passage_id=f"{posting.id}/p1/{field}/{start}-{end}",
                        posting_id=posting.id,
                        field=field,
                        start=start,
                        end=end,
                        text=text[start:end],
                    )
                )
            if end == len(text):
                break
            start = max(start + 1, end - PASSAGE_OVERLAP)
    return passages


def resolve_skill_passages(posting: Posting, name: str, passage_ids: list[str]):
    """Resolve only this posting's known IDs and require literal skill support.

    Returning source spans proves text provenance, not that the skill is a job
    requirement. That distinction remains the semantic reviewer's responsibility.
    """
    if not 1 <= len(passage_ids) <= 3 or len(passage_ids) != len(set(passage_ids)):
        raise ValueError("Approvals require one to three distinct source-passage IDs")
    by_id = {p.passage_id: p for p in source_passages(posting)}
    if any(passage_id not in by_id for passage_id in passage_ids):
        raise ValueError("Unknown or foreign source-passage ID")
    selected = [by_id[passage_id] for passage_id in passage_ids]
    if not any(name.casefold() in p.text.casefold() for p in selected):
        raise ValueError("Selected passages do not contain the claimed skill")
    return sorted(selected, key=lambda p: (p.field == "description", p.start))
