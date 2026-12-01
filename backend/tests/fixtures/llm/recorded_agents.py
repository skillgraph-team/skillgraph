"""Recorded answers for every agent of the "Find internships" workflow (M8.3), by task, so
a test can run the whole workflow without a model or the network. Each answer is a fixed
reply built from the message's context, the way a well-behaved model would answer:

- `find_skills` (Profile Agent): every listed skill whose English name is written in the
  source, word for word, as a skills-list finding quoting that name.
- `extract_requirements` (Opportunity Agent): every listed skill whose English name is
  written in the posting, word for word, as a required skill quoting that name.
- `judge_skill` (Evidence Agent): each piece judged like the rules (`judge`, System A).
- `explain_match` (Matching Agent): the rules' groups kept, category `partial`, three
  short sentences.
- `suggest_next_steps` (Development Agent): one recommendation per gap, with the first
  resource offered for it.
- `find_internship_match` (System B's single agent, M8.5): the four answers above in one,
  for its one posting: the requirements read, the weak skills re-checked, the match, and
  a next step for each requirement the rules put in missing or to strengthen.

Sentences are written in the language the fake is made with (en, fr or ar), so a test reads
one language from start to end. `fail_tasks` makes the calls for those tasks fail as an
unavailable model would; `requests` keeps every request's task, in order.
"""

import json
import re
from collections.abc import Iterable, Sequence
from typing import Any

from app.llm.errors import ProviderUnavailableError
from app.llm.types import ChatMessage, Reply
from app.skills.judge import judge

DATA = re.compile(r'<data from="context">\n(.*)\n</data>', re.DOTALL)
TASK = re.compile(r"Task: (\w+)")

SENTENCES = {
    "en": {
        "headline": "Your CV names some of the skills this posting asks for.",
        "explanation": "Matched: the skills listed in your CV. Some others are still missing.",
        "next_step": "Show one missing skill in a small project of your own.",
        "project_idea": "Build a small command-line tool that uses this skill end to end.",
        "how_to_show": "Publish the code with a short README that explains what it does.",
    },
    "fr": {
        "headline": "Votre CV cite une partie des compétences demandées par cette offre.",
        "explanation": "Présentes : les compétences listées dans votre CV. D'autres manquent.",
        "next_step": "Montrez une compétence manquante dans un petit projet personnel.",
        "project_idea": "Réalisez un petit outil en ligne de commande avec cette compétence.",
        "how_to_show": "Publiez le code avec un court README qui explique ce qu'il fait.",
    },
    "ar": {
        "headline": "تذكر سيرتك الذاتية بعض المهارات التي يطلبها هذا العرض.",
        "explanation": "المتوفرة: المهارات المذكورة في سيرتك الذاتية. ما زالت مهارات أخرى مفقودة.",
        "next_step": "أظهر مهارة مفقودة في مشروع شخصي صغير.",
        "project_idea": "أنشئ أداة صغيرة لسطر الأوامر تستخدم هذه المهارة من البداية إلى النهاية.",
        "how_to_show": "انشر الشيفرة مع ملف README قصير يشرح ما تفعله.",
    },
}


class RecordedAgents:
    name = "recorded"
    model = "fixture"

    def __init__(self, language: str = "en", fail_tasks: Iterable[str] = ()) -> None:
        self.words = SENTENCES[language]
        self.fail_tasks = set(fail_tasks)
        self.requests: list[str] = []

    def complete(self, messages: Sequence[ChatMessage]) -> Reply:
        user = messages[1].content
        task = TASK.search(user).group(1)  # type: ignore[union-attr]
        self.requests.append(task)
        if task in self.fail_tasks:
            raise ProviderUnavailableError(self.name, "server_error")
        context = json.loads(DATA.search(user).group(1))  # type: ignore[union-attr]
        answer = getattr(self, task)(context)
        return Reply(
            provider=self.name,
            model=self.model,
            text=json.dumps({"action": "final_answer", "answer": answer}, ensure_ascii=False),
            prompt_tokens=100,
            completion_tokens=20,
            source="cassette",
        )

    def find_skills(self, context: dict[str, Any]) -> dict[str, Any]:
        findings = [
            {"skill_id": skill_id, "evidence_type": "cv_skills_list", "quote": name}
            for skill_id, name in _named(context["skill_list"], context["source"]["text"])
        ]
        return {"findings": findings}

    def extract_requirements(self, context: dict[str, Any]) -> dict[str, Any]:
        skills = [
            {"skill_id": skill_id, "importance": "required", "raw_text": name}
            for skill_id, name in _named(context["skill_list"], context["posting"]["text"])
        ]
        return {"skills": skills, "experience": [], "qualifications": []}

    def judge_skill(self, context: dict[str, Any]) -> dict[str, Any]:
        judgements = []
        for e in context["evidence"]:
            judged = judge(e["type"], e["quote"], e["location"])
            judgements.append(
                {
                    "evidence_id": e["evidence_id"],
                    "judgement": judged.judgement,
                    "reason_code": judged.reason_code,
                }
            )
        return {"skill_id": context["skill_id"], "judgements": judgements}

    def explain_match(self, context: dict[str, Any]) -> dict[str, Any]:
        return {
            "skills": [
                {"skill_id": r["skill_id"], "group": r["rules_group"]}
                for r in context["requirements"]
            ],
            "category": "partial",
            "level_fits": "unknown",
            "headline": self.words["headline"],
            "explanation": self.words["explanation"],
            "next_step": self.words["next_step"],
        }

    def suggest_next_steps(self, context: dict[str, Any]) -> dict[str, Any]:
        return {
            "recommendations": [
                {
                    "skill_id": gap["skill_id"],
                    "project_idea": self.words["project_idea"],
                    "how_to_show": self.words["how_to_show"],
                    "resource_ids": [r["resource_id"] for r in gap["resources"][:1]],
                }
                for gap in context["gaps"]
            ]
        }

    def find_internship_match(self, context: dict[str, Any]) -> dict[str, Any]:
        rechecks = [
            self.judge_skill({"skill_id": s["skill_id"], "evidence": s["evidence"]})
            for s in context["profile"]
            if s["status"] == "unverified" or s["confidence"] == "low"
        ]
        gaps = [
            {"skill_id": r["skill_id"], "resources": context["resources"].get(r["skill_id"], [])}
            for r in context["requirements"]
            if r["rules_group"] != "matched"
        ]
        return {
            "requirements": self.extract_requirements(context),
            "rechecks": rechecks,
            "match": self.explain_match(context),
            "recommendations": self.suggest_next_steps({"gaps": gaps})["recommendations"],
        }


def _named(skill_list: list[str], text: str) -> list[tuple[str, str]]:
    """(id, English name) of each listed skill whose name is in the text, word for word."""
    out = []
    for line in skill_list:
        skill_id, name = line.split(": ", 1)
        if len(name) > 2 and re.search(rf"(?<!\w){re.escape(name)}(?!\w)", text):
            out.append((skill_id, name))
    return out
