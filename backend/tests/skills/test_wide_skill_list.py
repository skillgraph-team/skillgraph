"""Checks that a long skill list (M22.1) still names the right skill: phrases that hold
another skill's name, ordinary words and people's names, and skills the shorter list missed.
"""

import csv
from pathlib import Path

import pytest

from app.skills.index import SkillIndex
from app.skills.matching import skills_in
from app.skills.normalize import normalize

DATA = Path(__file__).resolve().parents[2] / "app" / "skills" / "data"
NAMED_THINGS = {"language", "framework", "library", "database", "cloud", "devops", "tool"}

# (phrase, the tool inside it that is not meant). Each was read by hand.
DIFFERENT_THINGS = {
    ("visual studio code", "visual-studio"),
    ("visual basic for applications", "visual-basic"),
    ("sap erp", "erp-systems"),
    ("objective c", "c"),
    ("json web tokens", "json"),
    ("json web token", "json"),
    ("oracle cloud", "oracle-database"),
    ("oracle cloud infrastructure", "oracle-database"),
    ("modele vue controleur", "vue"),
    ("expo go", "go"),
    ("red hat openshift", "linux"),
    ("sql injection", "sql"),
    ("llama cpp", "c++"),
    ("github copilot", "github"),
    # From the shorter list (M4.1).
    ("github actions", "github"),
    ("gitlab ci", "gitlab"),
    ("gitlab ci cd", "gitlab"),
    ("cisco ios", "ios"),
    ("angular js", "javascript"),
    ("c sharp", "c"),
}


def read(name: str) -> list[dict[str, str]]:
    with (DATA / name).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


@pytest.fixture(scope="module")
def index() -> SkillIndex:
    return SkillIndex.from_csv()


def found(text: str, index: SkillIndex, *, in_list: bool = False) -> set[str]:
    return {skill_id for skill_id, _ in skills_in(text, index, in_skills_list=in_list)}


def test_a_longer_name_never_hides_a_tool_it_is_not_linked_to(index: SkillIndex) -> None:
    """The longest phrase wins, so "Kafka Streams" as an alias of stream processing would
    make Kafka disappear. The tool inside must be a parent, or listed as another thing."""
    parents: dict[str, set[str]] = {}
    for row in read("relations.csv"):
        parents.setdefault(row["child_id"], set()).add(row["parent_id"])

    def above(skill_id: str) -> set[str]:
        seen: set[str] = set()
        todo = [skill_id]
        while todo:
            for parent in parents.get(todo.pop(), set()) - seen:
                seen.add(parent)
                todo.append(parent)
        return seen

    skills = read("skills.csv")
    category = {r["id"]: r["category"] for r in skills}
    phrases = {(normalize(r[c]), r["id"]) for r in skills for c in ("id", "name_en", "name_fr")}
    phrases |= {(normalize(r["alias"]), r["skill_id"]) for r in read("aliases.csv")}
    hidden = set()
    for phrase, skill_id in phrases:
        words = phrase.split()
        for start in range(len(words)):
            for end in range(start + 1, len(words) + 1):
                inner = index.resolve_key(" ".join(words[start:end]))
                if inner is None or inner == skill_id or category[inner] not in NAMED_THINGS:
                    continue
                if inner not in above(skill_id):
                    hidden.add((phrase, inner))
    assert hidden - DIFFERENT_THINGS == set()


@pytest.mark.parametrize(
    "sentence",
    [
        "Julia Martin, chef de projet chez Dupont SAS",
        "Chef d'équipe, puis stage chez Orange SAS",
        "I learn vite and I like to blender smoothies",
        "J'apprends vite et j'ai quelques notions",
        "The solar eclipse and the electron were on the poster",
        "Student at Télécom Paris, member of the hive of volunteers",
        "Traitement automatique des demandes et flux de clients",
        "Étape 1 : compiler le tout",
        "Barclays PLC, access to the front desk, a remix of songs",
    ],
)
def test_ordinary_words_and_names_are_not_skills(index: SkillIndex, sentence: str) -> None:
    assert found(sentence, index) == set()


@pytest.mark.parametrize(
    ("text", "skill_id"),
    [
        ("Built with Vite", "vite.js"),
        ("Course project: compiler construction", "compilers"),
        ("Text classification of reviews", "text-classification"),
        ("Programmation dynamique et théorie des graphes", "dynamic-programming"),
        ("Programmation dynamique et théorie des graphes", "graph-algorithms"),
        ("Deployed on DynamoDB", "dynamodb"),
        ("Services over gRPC and RabbitMQ", "rabbitmq"),
        ("Trained a CNN and an LSTM", "convolutional-neural-networks"),
        ("Fine-tuning with QLoRA", "fine-tuning"),
        ("Tests d'intégration avec Testcontainers", "integration-testing"),
        ("Rendering with OpenGL and GLSL", "opengl"),
        ("Automated in Maven", "apache-maven"),
        ("Firmware sous FreeRTOS sur STM32", "rtos"),
        ("Participated in CTF events", "capture-the-flag"),
    ],
)
def test_computer_science_skills_are_found(index: SkillIndex, text: str, skill_id: str) -> None:
    assert skill_id in found(text, index)


def test_products_are_not_filed_under_a_competitor(index: SkillIndex) -> None:
    """Knowing Zabbix is not evidence of Nagios: an unlisted product gives nothing."""
    for product in ("Zabbix", "CouchDB", "SolidWorks", "New Relic", "Stata", "Asana"):
        assert index.resolve(product) is None, product
