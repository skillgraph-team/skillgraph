"""Tests for the Development Agent (M8.2). Offline: the LLM is a scripted fake behind the
real `LLMClient`; the skill list and the resources list are read from their CSV files.

- The guardrail: the agent never sees a link, only resource ids; a link written in its
  text is sent back; an id that isn't one of that gap's resources is dropped; every link
  in the result is copied from the resources list.
- Every recommendation names its gap: a skill that isn't a gap is sent back; a gap with
  no recommendation gets the rules' one (its resources), so no required gap is left out.
- Resources in the user's language come first; English for an Arabic interface.
- A real case: the near-miss pair p08 × o11 (Flutter profile, iOS posting).
"""

import json
from typing import Any

import pytest
from pydantic import JsonValue

from app.agents.development import (
    DEVELOPMENT_PROMPT,
    MAX_GAPS,
    development_context,
    development_runner,
    rules_recommendations,
    text_problems,
)
from app.agents.profile import catalogue_from_taxonomy
from app.agents.runtime.errors import AgentInvalidAnswerError
from app.agents.runtime.messages import AgentMessage
from app.llm.client import LLMClient
from app.skills.gaps import Gap
from app.skills.resources import read_resources, resources_for
from app.skills.taxonomy import read_taxonomy
from tests.llm.fakes import ScriptedProvider
from tests.skills.test_gaps import rules_gaps

CATALOGUE = catalogue_from_taxonomy(read_taxonomy())
RESOURCES = read_resources()
URLS = {r.url for r in RESOURCES}

GAPS = [
    Gap(skill_id="docker", importance="required", kind="missing", raw_text="Docker.", priority=1),
    Gap(
        skill_id="git",
        importance="required",
        kind="weak",
        raw_text="Git.",
        status="unverified",
        confidence="low",
        evidence_id="e1",
        priority=2,
    ),
    Gap(skill_id="aws", importance="nice_to_have", kind="missing", raw_text="AWS.", priority=3),
]


def context(language: str = "en", gaps: list[Gap] = GAPS) -> dict[str, JsonValue]:
    return development_context(
        title="Backend intern",
        gaps=gaps,
        catalogue=CATALOGUE,
        language=language,  # type: ignore[arg-type]
        evidence_quotes={"e1": "Tools: Git"},
    )


def offered(ctx: dict[str, JsonValue], skill_id: str) -> list[str]:
    gap = next(g for g in ctx["gaps"] if g["skill_id"] == skill_id)  # type: ignore[union-attr,index]
    return [r["resource_id"] for r in gap["resources"]]  # type: ignore[index]


def rec(skill_id: str, resource_ids: list[str], **text: str) -> dict[str, Any]:
    return {
        "skill_id": skill_id,
        "project_idea": text.get(
            "project_idea", f"Build a small app that uses {skill_id} for one real task."
        ),
        "how_to_show": text.get(
            "how_to_show", "Push it to a public repository with a README and name it in your CV."
        ),
        "resource_ids": resource_ids,
    }


def answer(recommendations: list[dict[str, Any]]) -> str:
    return json.dumps({"action": "final_answer", "answer": {"recommendations": recommendations}})


def good(ctx: dict[str, JsonValue]) -> list[dict[str, Any]]:
    return [rec(s, offered(ctx, s)[:2]) for s in ("docker", "git", "aws")]


def run(
    script: list[str], language: str = "en", ctx: dict[str, JsonValue] | None = None
) -> tuple[dict[str, Any], ScriptedProvider]:
    provider = ScriptedProvider(script)
    message = AgentMessage(
        sender="orchestrator",
        recipient="development",
        task="suggest_next_steps",
        expected_schema="development_v1",
        context=ctx if ctx is not None else context(language),
        language=language,  # type: ignore[arg-type]
    ).start()
    return development_runner(LLMClient(provider))(message), provider


def whys(result: dict[str, Any]) -> list[tuple[str, str]]:
    return [(c["skill_id"], c["why"]) for c in result["corrections"]]


# --- the context ---------------------------------------------------------------------------


def test_the_agent_never_sees_a_link() -> None:
    ctx = context()
    text = json.dumps(ctx)
    assert "https://" not in text and "www." not in text
    assert all(offered(ctx, s) for s in ("docker", "git", "aws"))  # ids, titles, types only
    git = next(g for g in ctx["gaps"] if g["skill_id"] == "git")  # type: ignore[union-attr,index]
    assert git["evidence_quote"] == "Tools: Git"  # type: ignore[index]


def test_only_the_most_important_gaps_are_given() -> None:
    many = [
        Gap(skill_id=s, importance="required", kind="missing", raw_text="x", priority=i)
        for i, s in enumerate(["python", "sql", "git", "docker", "linux", "bash", "aws"], 1)
    ]
    assert len(context(gaps=many)["gaps"]) == MAX_GAPS  # type: ignore[arg-type]


def test_resources_in_the_users_language_come_first() -> None:
    french = resources_for("programming", RESOURCES, language="fr")
    assert french[0].language == "fr"
    arabic = resources_for("programming", RESOURCES, language="ar")
    assert arabic[0].language == "en"  # no Arabic resources (D-030): English first
    assert all(r.skill_id == "programming" for r in french)


# --- a correct answer ----------------------------------------------------------------------


def test_a_correct_answer_names_each_gap_and_copies_links_from_the_list() -> None:
    ctx = context()
    result, provider = run([answer(good(ctx))], ctx=ctx)
    recs = result["recommendations"]
    assert [r["skill_id"] for r in recs] == ["docker", "git", "aws"]
    assert [r["priority"] for r in recs] == [1, 2, 3]
    assert [r["kind"] for r in recs] == ["missing", "weak", "missing"]
    assert {r["written_by"] for r in recs} == {"agent"}
    for r in recs:
        assert r["project_idea"] and r["how_to_show"]
        assert r["resources"], "at least one resource"
        for res in r["resources"]:
            assert res["url"] in URLS
            assert res["id"] in offered(ctx, r["skill_id"])
    assert result["corrections"] == []
    system, user = provider.requests[0][0].content, provider.requests[0][1].content
    assert system.startswith(DEVELOPMENT_PROMPT)
    assert "Task: suggest_next_steps" in user
    assert '<data from="context">' in user


@pytest.mark.parametrize(("language", "name"), [("fr", "French"), ("ar", "Arabic")])
def test_the_model_is_told_the_users_language(language: str, name: str) -> None:
    ctx = context(language)
    text = {
        "project_idea": "Construisez une petite application avec Docker et une base de données.",
        "how_to_show": "Publiez-la dans un dépôt public avec un README.",
    }
    if language == "ar":
        text = {"project_idea": "بناء تطبيق صغير يعمل داخل حاوية Docker مع قاعدة بيانات.",
                "how_to_show": "نشر المشروع في مستودع عام مع ملف README."}  # fmt: skip
    script = [answer([rec(s, offered(ctx, s)[:1], **text) for s in ("docker", "git", "aws")])]
    result, provider = run(script, language=language, ctx=ctx)
    assert name in provider.requests[0][0].content
    assert result["recommendations"][0]["project_idea"] == text["project_idea"]


# --- the guardrail -------------------------------------------------------------------------


def test_a_resource_not_offered_for_that_gap_is_dropped() -> None:
    ctx = context()
    aws_id = offered(ctx, "aws")[0]
    docker = rec("docker", [offered(ctx, "docker")[0], aws_id, "r999999"])
    result, _ = run([answer([docker, *good(ctx)[1:]])], ctx=ctx)
    kept = [r["id"] for r in result["recommendations"][0]["resources"]]
    assert kept == [offered(ctx, "docker")[0]]
    assert ("docker", "resource_not_offered") in whys(result)
    assert len([w for w in whys(result) if w[1] == "resource_not_offered"]) == 2


@pytest.mark.parametrize(
    "text",
    [
        "Follow https://docs.docker.com/get-started/ and build an app.",
        "Read the guide on www.docker.com first.",
        "Start with the tutorial at docker-curriculum.com today.",
    ],
)
def test_a_link_in_the_text_is_refused(text: str) -> None:
    assert text_problems(text, "project_idea")


def test_skill_names_with_dots_are_not_links() -> None:
    assert text_problems("Build a small API with ASP.NET Core and Node.JS.", "project_idea") == []


def test_a_link_is_sent_back_once_to_be_fixed() -> None:
    ctx = context()
    with_link = [rec("docker", offered(ctx, "docker")[:1],
                     project_idea="Follow https://example.com/docker and build an app."),
                 *good(ctx)[1:]]  # fmt: skip
    result, provider = run([answer(with_link), answer(good(ctx))], ctx=ctx)
    assert len(provider.requests) == 2
    assert "link" in provider.requests[1][-1].content
    assert all(res["url"] in URLS for r in result["recommendations"] for res in r["resources"])


def test_a_link_still_there_after_the_fix_fails_the_task() -> None:
    ctx = context()
    bad = answer([rec("docker", [], how_to_show="See www.example.com."), *good(ctx)[1:]])
    with pytest.raises(AgentInvalidAnswerError):
        run([bad, bad], ctx=ctx)


def test_a_promise_of_being_hired_is_refused() -> None:
    assert text_problems("This project guarantees you the internship.", "how_to_show")
    assert text_problems("Vous serez pris(e) grâce à ce projet.", "how_to_show")


# --- every recommendation names its gap ----------------------------------------------------


def test_a_recommendation_for_a_skill_that_isnt_a_gap_is_sent_back() -> None:
    ctx = context()
    off_list = [rec("kubernetes", []), *good(ctx)]
    result, provider = run([answer(off_list), answer(good(ctx))], ctx=ctx)
    assert len(provider.requests) == 2
    assert "kubernetes" in provider.requests[1][-1].content
    assert [r["skill_id"] for r in result["recommendations"]] == ["docker", "git", "aws"]


def test_a_gap_left_out_gets_the_rules_recommendation() -> None:
    ctx = context()
    result, _ = run([answer(good(ctx)[:1])], ctx=ctx)  # only docker
    recs = {r["skill_id"]: r for r in result["recommendations"]}
    assert set(recs) == {"docker", "git", "aws"}
    git = recs["git"]
    assert git["written_by"] == "rules"
    assert git["project_idea"] is None
    assert git["resources"] and all(res["url"] in URLS for res in git["resources"])
    assert ("git", "not_given") in whys(result)


def test_the_rules_recommendations_cover_every_gap() -> None:
    result = rules_recommendations(context("fr"))
    recs = result["recommendations"]
    assert [r["skill_id"] for r in recs] == ["docker", "git", "aws"]  # type: ignore[index,union-attr]
    assert all(r["resources"] for r in recs)  # type: ignore[index,union-attr]


# --- a real case ---------------------------------------------------------------------------


def test_the_near_miss_pair_gets_a_next_step_for_every_required_gap() -> None:
    gaps = rules_gaps("p08", "o11").gaps()
    ctx = context(gaps=gaps)  # the first MAX_GAPS: accessibility (nice to have) is the sixth
    assert [g["skill_id"] for g in ctx["gaps"]] == ["ios", "swiftui", "xcode", "swift",
                                                    "unit-testing"]  # type: ignore[union-attr,index]  # fmt: skip
    script = [answer([rec("swiftui", offered(ctx, "swiftui")[:2]),
                      rec("swift", offered(ctx, "swift")[:1])])]  # fmt: skip
    result, _ = run(script, ctx=ctx)
    recs = {r["skill_id"]: r for r in result["recommendations"]}
    required = [g.skill_id for g in gaps if g.importance == "required"]
    assert set(required) <= set(recs)  # every required gap has a next step
    assert recs["swiftui"]["written_by"] == "agent"
    assert recs["ios"]["written_by"] == "rules"  # the agent skipped it
    assert recs["swift"]["kind"] == "weak"
