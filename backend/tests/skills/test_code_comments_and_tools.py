"""Tests for what the held-out made-up repos showed (M18.6): commented-out code in every kind
of file, starter files of more tools, HQL, tools with no import to see (Prometheus, Apache,
dbt, Arduino...), connection strings and notebooks. No network, no database."""

import pytest

from app.skills.code_text import read_code
from app.skills.index import SkillIndex
from tests.skills.test_code_finder import by_skill, code, find, repo_of
from tests.skills.test_code_services_and_templates import judged


@pytest.fixture(scope="module")
def index() -> SkillIndex:
    return SkillIndex.from_csv()


# --- commented-out content ----------------------------------------------------------------------

TERRAFORM = 'resource "aws_s3_bucket" "files" {\n  bucket = "files"\n}'
PIPELINE = "jobs:\n  test:\n    steps:\n      - run: pytest"
MANIFEST = "apiVersion: apps/v1\nkind: Deployment\nmetadata:\n  name: web"
COMPOSE = "services:\n  web:\n    image: nginx\n    ports:"
DOCKERFILE = "FROM python:3.12\nCOPY . .\nRUN pip install ."
NGINX = "server {\n  listen 80;\n  location / {\n  }\n}"
JENKINS = "pipeline {\n  stages {\n    stage('Test') {\n      sh 'make'\n    }\n  }\n}"
SQL = "SELECT id\nFROM users\nWHERE id = 1;"
PRISMA = "model User {\n  id Int\n}"
SCRAPE = "scrape_configs:\n  - job_name: api\n    static_configs:"
SKETCH = "void setup() {\n  pinMode(4, OUTPUT);\n}\nvoid loop() {\n  digitalWrite(4, HIGH);\n}"
APACHE = "<VirtualHost *:80>\n  DocumentRoot /var/www\n</VirtualHost>"
DAO = 'var q = "SELECT id FROM users";\nvar r = 2;\nvar s = 3;\nvar t = 4;\nvar u = 5;\nvar v = 6;'


def each_line(start: str, text: str) -> str:
    return "\n".join(f"{start} {line}" for line in text.split("\n"))


COMMENTED = [
    ("main.tf", each_line("#", TERRAFORM)),
    ("main.tf", each_line("//", TERRAFORM)),
    ("main.tf", f"/*\n{TERRAFORM}\n*/"),
    ("main.tf", f"/* old\n{TERRAFORM}\nnever closed"),
    (".github/workflows/ci.yml", each_line("#", PIPELINE)),
    ("k8s/web.yaml", each_line("#", MANIFEST)),
    ("chart/templates/web.yaml", "{{/*\n" + MANIFEST + "\n*/}}"),
    ("chart/templates/web.yaml", "{{- /*\n" + MANIFEST + "\n*/ -}}"),
    ("docker-compose.yml", each_line("#", COMPOSE)),
    ("monitoring/prometheus.yml", each_line("#", SCRAPE)),
    ("Dockerfile", each_line("#", DOCKERFILE)),
    ("nginx.conf", each_line("#", NGINX)),
    ("site.conf", each_line("#", APACHE)),
    ("templates/site.conf.j2", "{#\n" + APACHE + "\n#}"),
    ("Jenkinsfile", each_line("//", JENKINS)),
    ("Jenkinsfile", f"/*\n{JENKINS}\n*/"),
    ("schema.prisma", each_line("//", PRISMA)),
    ("a.sql", each_line("--", SQL)),
    ("a.sql", each_line("#", SQL)),
    ("a.sql", f"/*\n{SQL}\n*/"),
    ("models/a.sql", "{#\n" + SQL + "\nfrom {{ ref('b') }}\n#}"),
    ("db.ini", "; url = jdbc:oracle:thin:@//db:1521/x\n# url = jdbc:oracle:thin:@//db:1521/x"),
    ("app.properties", "# spring.datasource.url=jdbc:oracle:thin:@//db:1521/x"),
    ("persistence.xml", "<!--\n<property>jdbc:oracle:thin:@//db:1521/x</property>\n-->"),
    ("a.ino", each_line("//", SKETCH)),
    ("a.ino", f"#if 0\n{SKETCH}\n#endif"),
    ("a.cpp", f"/*\n{DAO}\n*/"),
    ("a.rb", f"\n=begin\nq = '{SQL.splitlines()[0]} FROM users'\n{DAO}\n=end\n"),
    ("a.ps1", f"<#\nNew-ADUser -Name x\nNew-ADUser -Name y\n{DAO}\n#>"),
    ("A.kt", f"/* a /* nested */ comment\n{DAO}\n*/"),
    ("a.rs", f"/* a /* nested */ comment\n{DAO}\n*/"),
    ("a.swift", f"/* a /* nested */ comment\n{DAO}\n*/"),
    ("a.m", each_line("%", DAO)),
    ("a.m", "%{\n" + DAO + "\n%}"),
    ("a.r", each_line("#", DAO)),
    ("a.py", f'"""\n{SQL}\n"""\n'),
    ("a.py", f'def f():\n    """\n    {SQL}\n    """\n'),
    ("a.py", f"x = 1\n'''{SQL}'''\n"),
    ("index.php", f"<?php\n/*\n$q = '{SQL}';\n{DAO}\n*/\n?>"),
    (
        "a.blade.php",
        '{{--\n<link href="bootstrap.min.css">\n<a class="btn btn-primary">x</a>\n--}}',
    ),
]


@pytest.mark.parametrize(("path", "source"), COMMENTED)
def test_commented_out_content_shows_nothing(path: str, source: str, index: SkillIndex) -> None:
    assert judged(index, path, source) == {}


@pytest.mark.parametrize(
    ("path", "source", "skill"),
    [
        ("main.tf", f"# mine\n{TERRAFORM}", "terraform"),
        ("main.tf", f'locals {{\n  a = "http://x/#a"\n}}\n{TERRAFORM}', "s3"),
        ("main.tf", f"locals {{\n  a = <<-EOT\n    /* it's\n  EOT\n}}\n{TERRAFORM}", "terraform"),
        ("k8s/web.yaml", MANIFEST + "\n  annotations: {path: /*}", "kubernetes"),
        ("Jenkinsfile", JENKINS, "jenkins"),
        ("a.sql", SQL + "\nSELECT data #> '{a}' FROM t;", "sql"),
        ("a.py", f'q = """\n{SQL}\n"""\n', "sql"),
        ("a.py", f'conn.execute(\n    """\n{SQL}\n""",\n)\n', "sql"),
        ("a.py", f'def q():\n    return """\n{SQL}\n"""\n', "sql"),
        ("A.kt", f'/* a comment */\nval q = "{SQL.splitlines()[0]} FROM users"\n', "sql"),
    ],
)
def test_the_same_content_not_commented_counts(
    path: str, source: str, skill: str, index: SkillIndex
) -> None:
    assert skill in judged(index, path, source)


def test_a_commented_import_of_react_does_not_make_a_react_repo(index: SkillIndex) -> None:
    source = "// import React from 'react'\nexport const A = () => <div>hello</div>;\n"
    assert "react" not in judged(index, "A.jsx", source)


# --- starter files ------------------------------------------------------------------------------

HELM_SERVICE = """apiVersion: v1
kind: Service
metadata:
  name: {{ include "my-chart.fullname" . }}
  labels:
    {{- include "my-chart.labels" . | nindent 4 }}
spec:
  type: {{ .Values.service.type }}
  ports:
    - port: {{ .Values.service.port }}
      targetPort: http
      protocol: TCP
      name: http
  selector:
    {{- include "my-chart.selectorLabels" . | nindent 4 }}
"""
ANDROID_TEST = """package com.fake.app

import org.junit.Test
import org.junit.Assert.*

class ExampleUnitTest {
    @Test
    fun addition_isCorrect() {
        assertEquals(4, 2 + 2)
    }
}
"""
SYMFONY = """<?php
namespace App;

use Symfony\\Bundle\\FrameworkBundle\\Kernel\\MicroKernelTrait;
use Symfony\\Component\\HttpKernel\\Kernel as BaseKernel;

class Kernel extends BaseKernel
{
    use MicroKernelTrait;
}
"""
SYMFONY_CONTROLLER = """<?php
namespace App\\Controller;

use Symfony\\Bundle\\FrameworkBundle\\Controller\\AbstractController;
use Symfony\\Component\\HttpFoundation\\Response;
use Symfony\\Component\\Routing\\Attribute\\Route;

final class HomeController extends AbstractController
{
    #[Route('/home', name: 'app_home')]
    public function index(): Response
    {
        return $this->render('home/index.html.twig', [
            'controller_name' => 'HomeController',
        ]);
    }
}
"""
PROMETHEUS_DEFAULT = """global:
  scrape_interval: 15s
  evaluation_interval: 15s
alerting:
  alertmanagers:
    - static_configs:
        - targets:
          # - alertmanager:9093
rule_files:
  # - "first_rules.yml"
scrape_configs:
  - job_name: "prometheus"
    static_configs:
      - targets: ["localhost:9090"]
"""
STARTERS = [
    ("my-chart/templates/service.yaml", HELM_SERVICE, {"kubernetes", "helm"}),
    ("my-chart/Chart.yaml", "apiVersion: v2\nname: my-chart\nversion: 0.2.0\n", {"helm"}),
    ("app/src/test/java/ExampleUnitTest.kt", ANDROID_TEST, {"junit", "unit-testing"}),
    ("src/Kernel.php", SYMFONY, {"symfony"}),
    ("src/Controller/HomeController.php", SYMFONY_CONTROLLER, {"symfony"}),
    ("prometheus.yml", PROMETHEUS_DEFAULT, {"prometheus"}),
]


@pytest.mark.parametrize(("path", "source", "skills"), STARTERS)
def test_starter_files_of_more_tools_are_weak(
    path: str, source: str, skills: set[str], index: SkillIndex
) -> None:
    found = by_skill(repo_of(code(path, source, None)), index)
    assert skills <= set(found)
    for finding in found.values():
        # The fact itself, so that the agent's guardrail sees it too.
        assert finding.location["uses"] == 0 or finding.location["own_lines"] == 0


@pytest.mark.parametrize(
    ("path", "source", "skill"),
    [
        (
            "c/templates/service.yaml",
            HELM_SERVICE + "  sessionAffinity: ClientIP\n  externalName: {{ .Values.dns }}\n",
            "helm",
        ),
        (
            "k8s/service.yaml",
            "apiVersion: v1\nkind: Service\nmetadata:\nspec:\n  ports:\n",
            "kubernetes",
        ),
        ("app/ExampleUnitTest.kt", ANDROID_TEST.replace("2 + 2", "total(cart)"), "junit"),
        (
            "prometheus.yml",
            PROMETHEUS_DEFAULT + '  - job_name: "api"\n    metrics_path: /m\n',
            "prometheus",
        ),
        ("c/Chart.yaml", "apiVersion: v2\nname: c\ndependencies:\n  - name: redis\n", "helm"),
    ],
)
def test_the_students_own_configuration_counts(
    path: str, source: str, skill: str, index: SkillIndex
) -> None:
    assert judged(index, path, source)[skill] == "supports"


# --- HQL ----------------------------------------------------------------------------------------

HQL = "select l from Loan l join fetch l.book where l.day < current_date"
SPRING = "import org.springframework.data.jpa.repository.*;\n"


@pytest.mark.parametrize(
    ("path", "source"),
    [
        ("A.java", f'class A {{ void f() {{ session.createQuery("{HQL}", Loan.class); }} }}'),
        (
            "A.java",
            'class A { void f() { s.createQuery("select l from Loan l "\n + "where l.x = 1"); } }',
        ),
        (
            "A.java",
            f'class A {{ void f() {{\n String q = "{HQL}";\n em.createQuery(q).list();\n }} }}',
        ),
        ("A.java", f'{SPRING}interface A {{ @Query("{HQL}") List<Loan> f(); }}'),
        ("A.java", f'{SPRING}interface A {{ @Query(value = "{HQL}") List<Loan> f(); }}'),
        ("A.java", f'@NamedQuery(name = "a", query = "{HQL}") class A {{}}'),
        ("A.kt", f'val a = em.createQuery("""{HQL}""")'),
        ("A.cs", f'var a = session.CreateQuery("{HQL}");'),
        ("a.php", f"<?php\n$q = $em->createQuery('{HQL.upper()}');\n"),
    ],
)
def test_hql_is_not_sql(path: str, source: str, index: SkillIndex) -> None:
    assert "sql" not in judged(index, path, source)


@pytest.mark.parametrize(
    ("path", "source"),
    [
        ("A.java", 'class A { void f() { em.createNativeQuery("SELECT id FROM loans"); } }'),
        (
            "A.java",
            f'{SPRING}interface A {{\n  @Query(value = "SELECT * FROM loans", nativeQuery = true)\n'
            "  List<Loan> f();\n}",
        ),
        (
            "A.java",
            "import androidx.room.Query;\n"
            'interface A { @Query("SELECT * FROM loans") List<Loan> f(); }',
        ),
        (
            "A.java",
            f'class A {{ void f() {{ s.createQuery("{HQL}");\n'
            'c.prepareStatement("SELECT a FROM b"); } }',
        ),
    ],
)
def test_real_sql_next_to_hibernate_counts(path: str, source: str, index: SkillIndex) -> None:
    assert "sql" in judged(index, path, source)


# --- tools without an import to see -------------------------------------------------------------

PAGE = (
    '<link href="https://cdn.x/bootstrap@5.3/bootstrap.min.css">\n<a class="btn btn-primary">x</a>'
)
PAD = "$a = 1;\n$b = 2;\n$c = 3;\n$d = 4;\n$e = 5;\n"


@pytest.mark.parametrize(
    ("path", "source", "skill"),
    [
        ("monitoring/prometheus.yml", SCRAPE, "prometheus"),
        (
            "alerts.yml",
            "groups:\n  - name: a\n    rules:\n      - alert: Down\n        expr: up == 0",
            "prometheus",
        ),
        (
            "a.go",
            'package a\nimport "github.com/prometheus/client_golang/prometheus/promauto"\n'
            "var a = promauto.NewCounter(o)\nvar b = 1\nvar c = 2\nvar d = 3\nvar e = 4",
            "prometheus",
        ),
        (
            "a.js",
            "const client = require('prom-client');\nconst c = new client.Counter(o);\n"
            "c.inc();\nlet a = 1;\nlet b = 2;\nlet d = 3;",
            "prometheus",
        ),
        (
            "grafana/ds.yml",
            "apiVersion: 1\ndatasources:\n  - name: P\n    type: prometheus",
            "grafana",
        ),
        ("sites/shop.conf", APACHE, "apache-http-server"),
        ("templates/shop.conf.j2", APACHE, "apache-http-server"),
        (".htaccess", "RewriteEngine On\nRewriteRule ^a$ b.php [L]", "apache-http-server"),
        (
            "dbt/dbt_project.yml",
            "name: a\nconfig-version: 2\nmodel-paths: [m]\nmodels:\n  a:",
            "dbt",
        ),
        ("models/a.sql", "select\n  id,\n  a,\n  b,\n  c\nfrom {{ ref('b') }}", "dbt"),
        ("node.ino", "int a = 1;\nint b = 2;\n" + SKETCH, "arduino"),
        ("src/main.cpp", "#include <Arduino.h>\nint a = 1;\nint b = 2;\n" + SKETCH, "arduino"),
        (
            "Hero.h",
            '#include "CoreMinimal.h"\nUCLASS()\nclass AHero : public AActor {\n'
            "  GENERATED_BODY()\n  UPROPERTY()\n  float Speed;\n  int A;\n  int B;\n};",
            "unreal-engine",
        ),
        (
            "app/models/a.rb",
            "class A < ApplicationRecord\n  has_many :b\n  has_many :c\n"
            "  has_many :d\n  has_many :e\nend",
            "ruby-on-rails",
        ),
        (
            "functions.php",
            f"<?php\nadd_action('init', 'f');\nwp_enqueue_style('a');\n{PAD}",
            "wordpress",
        ),
        (
            "users.ps1",
            "Import-Module ActiveDirectory\nNew-ADUser -Name $n\n" + PAD,
            "windows-administration",
        ),
        ("index.php", PAGE + "\n<?php\n" + PAD + "?>", "bootstrap"),
        (
            "a.c",
            "#include <sqlite3.h>\nint a;\nint b;\nint c;\nint d;\nint e;\nvoid f() {\n"
            "  sqlite3_open(p, &db);\n}",
            "sqlite",
        ),
        (
            "a.cpp",
            "#include <opencv2/core.hpp>\nint a;\nint b;\nint c;\nint d;\nint e;\n"
            "cv::Mat m = cv::imread(p);",
            "opencv",
        ),
        (
            "A.scala",
            "import org.apache.spark.sql.{DataFrame, SparkSession}\nval s = SparkSession.builder()"
            "\nval a = 1\nval b = 2\nval c = 3\nval d = 4",
            "apache-spark",
        ),
        (
            "a.js",
            "const neo4j = require('neo4j-driver');\nconst d = neo4j.driver(u);\n"
            "let a = 1;\nlet b = 2;\nlet c = 3;\nlet e = 4;",
            "neo4j",
        ),
    ],
)
def test_tools_known_by_an_unmistakable_sign(
    path: str, source: str, skill: str, index: SkillIndex
) -> None:
    assert judged(index, path, source).get(skill) == "supports"


@pytest.mark.parametrize(
    ("path", "source", "skill"),
    [
        (
            "a.cpp",
            SKETCH.replace("pinMode", "configure").replace("digitalWrite", "draw"),
            "arduino",
        ),
        ("notes.yml", "models:\n  - a\nmodel-paths: x", "dbt"),
        ("a.sql", "select ref from source;", "dbt"),
        ("app.conf", "ServerName = a", "apache-http-server"),
        ("groups.yml", "groups:\n  - name: a\n    rules: [b]", "prometheus"),
        ("a.php", "<?php\nadd_action($x);\n" + PAD, "wordpress"),
        ("index.php", '<a class="btn btn-primary">x</a>', "bootstrap"),
    ],
)
def test_things_that_only_look_like_a_tool(
    path: str, source: str, skill: str, index: SkillIndex
) -> None:
    assert skill not in judged(index, path, source)


def test_bootstrap_linked_in_another_page_or_from_npm(index: SkillIndex) -> None:
    header = code("header.php", '<link href="css/bootstrap.min.css">\n', "PHP")
    page = code("list.php", '<table>\n<a class="btn btn-primary">x</a>\n</table>\n', "PHP")
    assert "bootstrap" in by_skill(repo_of(header, page), index)
    jsx = 'export const A = () => (\n  <a className="btn btn-primary">x</a>\n);\n'
    assert "bootstrap" in judged(index, "A.jsx", jsx, '{"dependencies": {"bootstrap": "5"}}')
    for other in ('{"dependencies": {"react": "18"}}', '{"scripts": {"bootstrap": "npm ci"}}'):
        assert "bootstrap" not in judged(index, "A.jsx", jsx, other)


# --- Node.js ------------------------------------------------------------------------------------


def test_express_alone_does_not_name_node_but_its_own_api_does(index: SkillIndex) -> None:
    app = "const express = require('express');\nconst app = express();\napp.use(express.json());\n"
    assert "node.js" not in judged(index, "a.js", app)
    assert "node.js" in judged(
        index, "a.js", app + "process.on('SIGINT', () => process.exit(0));\n"
    )


# --- connection strings -------------------------------------------------------------------------

PDO = """<?php
function bdd() {
    $pdo = new PDO(
        'mysql:host=' . DB_HOST . ';dbname=shop',
        DB_USER,
        DB_PASSWORD
    );
    return $pdo;
}
"""


@pytest.mark.parametrize(
    ("path", "source", "skill"),
    [
        ("bdd.php", PDO, "mysql"),
        ("bdd.php", PDO.replace("mysql:", "pgsql:"), "postgresql"),
        ("A.java", 'String u = "jdbc:oracle:thin:@//db:1521/x";', "oracle-database"),
        ("A.java", 'String u = "jdbc:sqlserver://db;databaseName=x";', "sql-server"),
        (
            "hibernate.cfg.xml",
            "<property>jdbc:oracle:thin:@//db:1521/x</property>",
            "oracle-database",
        ),
        ("application.properties", "spring.datasource.url=jdbc:mysql://db/x", "mysql"),
        ("a.py", 'URL = os.getenv("DB", "postgresql+psycopg://localhost/x")', "postgresql"),
        ("a.js", "connect('mongodb+srv://' + host)", "mongodb"),
        ("a.go", 'package a\nvar u = "redis://cache:6379/0"', "redis"),
        ("a.php", "<?php\n$r = mysqli_query($c, $q);\n", "mysql"),
    ],
)
def test_a_connection_string_names_its_database(
    path: str, source: str, skill: str, index: SkillIndex
) -> None:
    assert skill in judged(index, path, source)


@pytest.mark.parametrize(
    "source",
    [
        'if (url.startsWith("postgres://")) { }',
        'String s = "see mysql: the manual";',
        'String s = "redis is fast";',
    ],
)
def test_a_database_named_in_a_sentence_is_no_connection(source: str, index: SkillIndex) -> None:
    assert judged(index, "A.java", source) == {}


@pytest.mark.parametrize(
    ("path", "source"),
    [
        ("A.java", 'String u = "jdbc:oracle:thin:scott/tigerpw@db:1521:x";'),
        ("A.java", 'String u = "jdbc:mysql://db/x?user=root&password=tigerpw";'),
        ("application.properties", "url=jdbc:oracle:thin:scott/tigerpw@//db:1521/x"),
        ("application.properties", "url=jdbc:mysql://db/x?user=root&password=tigerpw"),
        ("a.js", "connect('mongodb+srv://me:tigerpw@host/x')"),
        ("a.js", "connect('redis://:tigerpw@host/0')"),
        ("a.php", "<?php\n$p = new PDO('mysql:host=x;dbname=y', 'root', 'tigerpw');\n"),
        (
            "a.php",
            "<?php\n$p = new PDO(\n  'mysql:host=x',\n  'root',\n  'tigerpw'\n);\n$p->query($q);\n",
        ),
    ],
)
def test_a_connection_strings_password_is_never_shown(
    path: str, source: str, index: SkillIndex
) -> None:
    for finding in find(repo_of(code(path, source, None)), index):
        assert "tigerpw" not in finding.quote + finding.location["excerpt"]


# --- notebooks ----------------------------------------------------------------------------------


def test_a_notebook_is_python_without_line_numbers(index: SkillIndex) -> None:
    source = (
        "import pandas as pd\n\ndf = pd.read_csv('a.csv')\n\n# pd\ndf.head()\na = 1\nb = 2\nc = 3\n"
    )
    found = by_skill(repo_of(code("work/My study.ipynb", source, "Python")), index)
    assert set(found) == {"pandas", "jupyter"}
    location = found["pandas"].location
    assert found["pandas"].quote == "df = pd.read_csv('a.csv')"
    assert "lines" not in location
    assert location["url"].endswith("/work/My%20study.ipynb")
    assert location["code_lines"] == 5


def test_a_notebook_in_another_language_and_its_name(index: SkillIndex) -> None:
    assert read_code("a.ipynb", "x <- 'a' # b", "R").suffix == ".r"
    files = [
        code("pandas.ipynb", "import pandas as pd\npd.read_csv('a')\n", "Python"),
        code("a.ipynb", "", None),
    ]
    assert "pandas" in by_skill(repo_of(*files), index)
