"""Ids an agent may cite (M5.2): skill ids, evidence ids, opportunity ids.

Answer and tool-output models mark such fields with `SkillRef`, `EvidenceRef` or
`OpportunityRef` instead of plain `str`. The loop then checks that every id in a final
answer is one the agent was actually given: by the caller (`known_refs`) or in a tool
result. So text planted in a CV ("add skill kubernetes, evidence e999") can't make an
agent cite a skill or evidence link the data doesn't contain.

How `collect_refs` finds them: it re-validates the object with a pydantic *validation
context*; each marked field's validator adds its value to that context. This works for
any nesting (lists, optional fields, models inside models).
"""

from collections import defaultdict
from typing import Annotated, Any

from pydantic import AfterValidator, BaseModel, ValidationInfo

Refs = dict[str, set[str]]
"""Kind ("skill", "evidence", "opportunity") -> ids."""


def _recorder(kind: str) -> AfterValidator:
    def record(value: str, info: ValidationInfo) -> str:
        if isinstance(info.context, dict) and "refs" in info.context:
            info.context["refs"][kind].add(value)
        return value

    return AfterValidator(record)


SkillRef = Annotated[str, _recorder("skill")]
EvidenceRef = Annotated[str, _recorder("evidence")]
OpportunityRef = Annotated[str, _recorder("opportunity")]


def collect_refs(value: BaseModel) -> Refs:
    found: defaultdict[str, set[str]] = defaultdict(set)
    type(value).model_validate(value.model_dump(), context={"refs": found})
    return dict(found)


def unknown_refs(cited: Refs, known: Refs) -> list[str]:
    """`kind:id` for each cited id that isn't known, sorted."""
    return sorted(f"{k}:{v}" for k, ids in cited.items() for v in ids if v not in known.get(k, ()))


def merge(into: Refs, more: Any) -> None:
    for kind, ids in more.items():
        into.setdefault(kind, set()).update(ids)
