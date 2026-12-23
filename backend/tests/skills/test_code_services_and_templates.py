"""Tests for what the check on made-up repos found missing (M18.6): SQL in strings of
several lines, skills named by a sub-package, a call or a cloud resource, REST routes
outside Express, Tailwind, and starter files nobody changed. No network, no database."""

import pytest

from app.ingestion.github_repos import RepoFile
from app.skills.code_text import read_code
from app.skills.index import SkillIndex
from tests.skills.test_code_finder import by_skill, code, find, repo_of, verdict

LANGUAGES = {
    "py": "Python", "js": "JavaScript", "jsx": "JavaScript", "ts": "TypeScript",
    "tsx": "TypeScript", "java": "Java", "kt": "Kotlin", "cs": "C#", "php": "PHP", "go": "Go",
    "dart": "Dart", "rs": "Rust", "r": "R", "rb": "Ruby", "scala": "Scala", "vue": "Vue",
    "swift": "Swift",
}  # fmt: skip


@pytest.fixture(scope="module")
def index() -> SkillIndex:
    return SkillIndex.from_csv()


def judged(index: SkillIndex, path: str, source: str, package_json: str = "") -> dict[str, str]:
    """Each skill found in the file's code, and `supports` or `weak`."""
    language = LANGUAGES.get(path.rsplit(".", 1)[-1])
    files = [RepoFile(path="package.json", content=package_json)] if package_json else []
    repo = repo_of(code(path, source, language), dependency_files=files)
    return {skill: verdict(f)[0] for skill, f in by_skill(repo, index).items()}


# --- 1. SQL over several lines -----------------------------------------------------------

QUERY = "SELECT id, name\n   FROM users\n  WHERE id = 1"


@pytest.mark.parametrize(
    ("path", "source"),
    [
        ("a.py", f'q = """\n  {QUERY}\n"""\n'),
        ("a.py", f"q = f'''{QUERY}'''\n"),
        ("a.js", f"const q = `\n  {QUERY}`;\n"),
        ("A.java", f'String q = """\n  {QUERY}\n  """;\n'),
        ("A.kt", f'val q = """{QUERY}"""\n'),
        ("a.go", f"package a\nvar q = `{QUERY}`\n"),
        ("a.dart", f"final q = '''\n{QUERY}''';\n"),
        ("a.cs", f'var q = @"{QUERY}";\n'),
        ("a.cs", f'var q = $@"{QUERY} AND p = C:\\ AND n = ""x""";\n'),
        ("a.cs", f'var q = """\n  {QUERY}\n  """;\n'),
        ("a.php", f"<?php\n$q = '{QUERY}';\n"),
        ("a.php", f'<?php\n$q = "\n{QUERY}";\n'),
        ("a.php", f"<?php\n$q = <<<SQL\n{QUERY}\nSQL;\n"),
        ("a.php", f"<p>Don't</p>\n<?php $q = '{QUERY}'; ?>\n<p>It's</p>\n"),
        ("a.rb", f"q = <<~SQL\n  {QUERY}\nSQL\n"),
        ("a.r", f'q <- "{QUERY}"\n'),
        ("a.rs", f'let q = "{QUERY}";\n'),
        ("a.scala", f'val q = """{QUERY}"""\n'),
        ("a.py", f'q = """-- the users\n{QUERY}"""\n'),
    ],
)
def test_sql_in_a_string_of_several_lines(path: str, source: str, index: SkillIndex) -> None:
    repo = repo_of(code(path, source, LANGUAGES[path.rsplit(".", 1)[-1]]))
    assert "SELECT id, name" in by_skill(repo, index)["sql"].quote


def test_code_after_a_string_of_several_lines_is_still_code() -> None:
    for path, source in (
        ("a.cs", 'var p = @"C:\\"; Use(p); // no\nvar q = "x";'),
        ("a.php", "<?php\n$t = <<<EOT\nit's\nEOT;\nUse($t);\n"),
        ("a.php", "it's <?php Use('x'); ?> isn't <?php Use(2); ?>"),
    ):
        text = read_code(path, source)
        assert len(text.code) == len(source)
        assert "Use(" in text.code
        assert "it's\nEOT" not in text.code
    assert " no" not in read_code("a.cs", 'var p = @"C:\\"; Use(p); // no').code


# --- 2, 3 and 4. Skills named by a sub-package, a call or a resource -------------------------


@pytest.mark.parametrize(
    ("path", "source", "expected"),
    [
        ("A.java", "import org.springframework.kafka.core.KafkaTemplate;\nKafkaTemplate t;\n",
         {"spring", "kafka"}),
        ("A.java", "import org.springframework.data.redis.core.*;\nRedisTemplate t;\n",
         {"spring", "redis"}),
        ("A.java", "import org.springframework.stereotype.Service;\n@Service class A {}\n",
         {"spring"}),
        ("a.php", "<?php\nuse Illuminate\\Support\\Facades\\Redis;\nRedis::get('x');\n",
         {"laravel", "redis"}),
        ("a.php", "<?php\nuse Illuminate\\Support\\Facades\\Cache;\nCache::get('x');\n",
         {"laravel"}),
        ("a.py", "from django.contrib.postgres.fields import ArrayField\nx = ArrayField()\n",
         {"django", "postgresql"}),
        ("a.go", 'package a\nimport "github.com/segmentio/kafka-go"\nvar r = kafka.NewReader(c)\n',
         {"kafka"}),
        ("a.ts", "import { S3Client } from '@aws-sdk/client-s3';\nnew S3Client({});\n",
         {"aws", "s3"}),
        ("a.cs", "o.UseSqlServer(x);\n", {"sql-server"}),
        ("a.cs", "o.UseNpgsql(x); o.UseMySql(x); o.UseSqlite(x);\n",
         {"postgresql", "mysql", "sqlite"}),
        ("a.cs", '// o.UseSqlServer(x)\nvar s = "o.UseNpgsql(x)";\n', set()),
        ("a.py", "import boto3\ns3 = boto3.client('s3')\ns3.list_buckets()\n", {"aws", "s3"}),
        ("a.py", "import boto3\nq = boto3.client('sqs')\n", {"aws"}),
        ("settings.py", "DATABASES = {'default': {'ENGINE': 'django.db.backends.mysql'}}\n",
         {"mysql"}),
        ("main.tf", 'resource "aws_s3_bucket" "b" {\n}\nresource "aws_instance" "web" {\n}\n',
         {"terraform", "aws", "s3", "ec2"}),
        ("main.tf", 'resource "azurerm_kubernetes_cluster" "k" {\n}\n',
         {"terraform", "azure", "kubernetes"}),
        ("main.tf", 'resource "google_bigquery_dataset" "d" {\n}\n',
         {"terraform", "gcp", "bigquery"}),
        # Looked up, not made; any database; a name that looks like a type.
        ("main.tf", 'data "aws_s3_bucket" "b" {\n}\n', {"terraform", "aws"}),
        ("main.tf", 'resource "aws_db_instance" "aws_s3_x" {\n}\n', {"terraform", "aws"}),
    ],
)  # fmt: skip
def test_a_part_of_a_framework_or_cloud_names_its_own_skill(
    path: str, source: str, expected: set[str], index: SkillIndex
) -> None:
    assert set(judged(index, path, source)) - {"orm"} == expected


def test_a_sub_package_never_used_is_weak_for_its_own_skill(index: SkillIndex) -> None:
    source = (
        "import org.springframework.kafka.core.KafkaTemplate;\n"
        "import org.springframework.stereotype.Service;\n@Service\npublic class A {\n"
        "  int a = 1;\n  int b = 2;\n  int c = 3;\n  int d = 4;\n}\n"
    )
    found = judged(index, "A.java", source)
    assert (found["kafka"], found["spring"]) == ("weak", "supports")


# --- 5. Starter files ------------------------------------------------------------------------

VITE_APP = """import { useState } from 'react'
import viteLogo from '/vite.svg'
import './App.css'

function App() {
  const [count, setCount] = useState(0)

  return (
    <>
      <div>
        <a href="https://vite.dev" target="_blank">
          <img src={viteLogo} className="logo" alt="Vite logo" />
        </a>
      </div>
      <h1>Vite + React</h1>
      <div className="card">
        <button onClick={() => setCount((count) => count + 1)}>
          count is {count}
        </button>
      </div>
    </>
  )
}

export default App
"""
CRA_TEST = """import { render, screen } from '@testing-library/react';
import App from './App';

test('renders learn react link', () => {
  render(<App />);
  const linkElement = screen.getByText(/learn react/i);
  expect(linkElement).toBeInTheDocument();
});
"""
SPRING = """package com.example.demo;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class DemoApplication {

\tpublic static void main(String[] args) {
\t\tSpringApplication.run(DemoApplication.class, args);
\t}

}
"""
VUE = """<script setup>
import { ref } from 'vue'

defineProps({
  msg: String,
})

const count = ref(0)
</script>

<template>
  <h1>{{ msg }}</h1>
  <div class="card">
    <button type="button" @click="count++">count is {{ count }}</button>
  </div>
</template>
"""
DOTNET = """using Microsoft.AspNetCore.Builder;

var builder = WebApplication.CreateBuilder(args);

// Add services to the container.
builder.Services.AddControllers();
builder.Services.AddSwaggerGen();

var app = builder.Build();
app.UseHttpsRedirection();
app.UseAuthorization();
app.MapControllers();
app.Run();
"""
REACT_JSON = '{"dependencies": {"react": "19"}}'

UNTOUCHED = [
    ("src/App.jsx", VITE_APP, "react", REACT_JSON),
    ("src/App.test.js", CRA_TEST, "unit-testing", REACT_JSON),
    ("src/main/java/com/example/demo/DemoApplication.java", SPRING, "spring-boot", ""),
    ("src/components/HelloWorld.vue", VUE, "vue", ""),
    ("Program.cs", DOTNET, "asp.net", ""),
    ("site/urls.py", "from django.contrib import admin\nfrom django.urls import path\n\n"
     "urlpatterns = [\n    path('admin/', admin.site.urls),\n]\n", "django", ""),
    ("app/page.tsx", 'export default function Home() {\n  return (\n    <div className="x">\n'
     '      <main className="y">\n        <ol>\n          <li>\n            Learn\n'
     "          </li>\n"
     "        </ol>\n      </main>\n    </div>\n  );\n}\n", "react", REACT_JSON),
    ("lib/main.dart", "import 'package:flutter/material.dart';\nvoid main() {\n"
     "  runApp(const MyApp());\n}\nclass MyApp extends StatelessWidget {\n"
     "  const MyApp({super.key});\n  @override\n  Widget build(BuildContext context) {\n"
     "    return MaterialApp(\n      title: 'Mon appli',\n    );\n  }\n}\n", "flutter", ""),
]  # fmt: skip


@pytest.mark.parametrize(("path", "source", "skill", "package_json"), UNTOUCHED)
def test_a_starter_file_nobody_changed_shows_nothing(
    path: str, source: str, skill: str, package_json: str, index: SkillIndex
) -> None:
    found = judged(index, path, source, package_json)
    assert found[skill] == "weak"
    assert set(found.values()) == {"weak"}


@pytest.mark.parametrize(("path", "source", "skill", "package_json"), UNTOUCHED[:3])
def test_a_starter_file_with_the_students_own_code_counts(
    path: str, source: str, skill: str, package_json: str, index: SkillIndex
) -> None:
    """Their lines are left for the Evidence Agent to weigh (`own_lines`)."""
    own = {
        "src/App.jsx": ("<h1>Vite + React</h1>", "<h1>My bookshop</h1>\n<Cart items={items} />"),
        "src/App.test.js": ("render(<App />);", "render(<App />);\n  fireEvent.click(cart());"),
    }.get(path, ("\n}\n", "\n\t@Bean\n\tClock clock() { return Clock.systemUTC(); }\n}\n"))
    assert own[0] in source
    changed = source.replace(*own, 1)
    repo = repo_of(
        code(path, changed, LANGUAGES[path.rsplit(".", 1)[-1]]),
        dependency_files=[RepoFile(path="package.json", content=package_json or "{}")],
    )
    finding = by_skill(repo, index)[skill]
    assert finding.location["own_lines"] > 0
    assert verdict(finding) == ("supports", "code_uses_skill")


def test_a_starter_file_left_in_a_real_app_changes_nothing_else(index: SkillIndex) -> None:
    cart = (
        "import { useState } from 'react'\nexport function Cart({ items }) {\n"
        "  const [open, setOpen] = useState(false)\n  const total = items.length\n"
        "  const free = total > 3\n"
        "  return <p onClick={() => setOpen(!open)}>{total}</p>\n}\n"
    )
    repo = repo_of(
        code("src/App.jsx", VITE_APP, "JavaScript"), code("src/Cart.jsx", cart, "JavaScript")
    )
    pieces = {f.location["path"]: verdict(f) for f in find(repo, index) if f.skill_ids == ["react"]}
    assert pieces["src/App.jsx"] == ("weak", "template_or_trivial_code")
    assert pieces["src/Cart.jsx"] == ("supports", "code_uses_skill")


def test_a_students_file_with_a_common_name_is_no_starter_file(index: SkillIndex) -> None:
    source = "import pandas as pd\n\ndef main():\n    df = pd.read_csv('a')\n" + "".join(
        f"    df['c{n}'] = df['b'] * {n}\n" for n in range(6)
    )
    for path in ("settings.py", "manage.py", "models.py"):
        location = by_skill(repo_of(code(path, source)), index)["pandas"].location
        assert "own_lines" not in location


# --- 6. Tailwind -----------------------------------------------------------------------------

CARD = 'export const Card = () => (\n  <p className="flex items-center gap-2 px-4">x</p>\n);\n'


def test_tailwind_needs_its_setup_and_its_classes(index: SkillIndex) -> None:
    tailwind = '{"devDependencies": {"tailwindcss": "4"}}'
    assert "tailwind-css" in judged(index, "Card.tsx", CARD, tailwind)
    assert "tailwind-css" not in judged(index, "Card.tsx", CARD)
    own_classes = CARD.replace("flex items-center gap-2 px-4", "card title main-menu")
    assert "tailwind-css" not in judged(index, "Card.tsx", own_classes, tailwind)
    commented = "// " + CARD.replace("\n", " ") + "\nexport const a = 1;\n"
    assert "tailwind-css" not in judged(index, "Card.tsx", commented, tailwind)


@pytest.mark.parametrize("package", ["bootstrap", "react-bootstrap"])
def test_bootstraps_classes_are_not_tailwind(package: str, index: SkillIndex) -> None:
    both = f'{{"dependencies": {{"tailwindcss": "4", "{package}": "5"}}}}'
    assert "tailwind-css" not in judged(index, "Card.tsx", CARD, both)
    assert "tailwind-css" not in judged(index, "Card.tsx", CARD, f'{{"d": {{"{package}": "5"}}}}')


# --- 7. REST routes --------------------------------------------------------------------------

FASTAPI = "from fastapi import FastAPI\napp = FastAPI()\napp.x()\napp.y()\napp.z()\n"


@pytest.mark.parametrize(
    ("path", "source", "expected"),
    [
        ("a.py", FASTAPI + "@app.get('/health')\ndef h():\n    return 1\n", "weak"),
        ("a.py", FASTAPI + "@app.get('/')\ndef h():\n    return 1\n", "weak"),
        ("a.py", FASTAPI + "@app.get('/books')\ndef h():\n    return 1\n", "supports"),
        ("a.py", FASTAPI + "@app.get('/health')\ndef h(): ...\n@app.post('/')\ndef p(): ...\n",
         "supports"),
        ("a.js", "import Fastify from 'fastify';\nconst app = Fastify();\n"
         "app.get('/books', async () => {\n  const a = 1;\n  const b = 2;\n  return a;\n});\n",
         "supports"),
        ("a.js", "export default async function (fastify) {\n  fastify.post('/books', save);\n"
         "  const a = 1;\n  const b = 2;\n  const c = 3;\n}\n", "supports"),
        ("a.js", "const Router = require('@koa/router');\nconst router = new Router();\n"
         "router.get('/books', async (ctx) => {\n  ctx.body = 1;\n  a();\n  b();\n});\n",
         "supports"),
        ("a.go", 'package a\nimport (\n  "encoding/json"\n  "net/http"\n)\nfunc main() {\n'
         '  mux := http.NewServeMux()\n  mux.HandleFunc("GET /books/{id}", book)\n'
         '  json.NewEncoder(w)\n  a()\n  b()\n}\n', "supports"),
        # Pages, not an API; a client's call; a call that only looks like a route.
        ("a.go", 'package a\nimport "net/http"\nfunc main() {\n  http.HandleFunc("/a", page)\n}\n',
         None),
        ("a.go", 'package a\nimport "github.com/go-chi/chi/v5"\nfunc main() {\n'
         '  http.Get("https://x.org/a")\n}\n', None),
        ("a.js", "import axios from 'axios';\nconst server = axios.create();\n"
         "server.get('/books');\n", None),
    ],
)  # fmt: skip
def test_rest_routes(path: str, source: str, expected: str | None, index: SkillIndex) -> None:
    assert judged(index, path, source).get("rest-api") == expected
