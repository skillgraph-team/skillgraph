"""The workflows `POST /runs` can start (M5.7), by name. Each is a `Workflow`
(app/services/background_runs.py) that runs a plan of agents.

Empty for now: "build_profile" (M6.4) and "find_internships" (M8.3) add themselves here.
Tests add a fake one.
"""

from app.services.background_runs import Workflow

WORKFLOWS: dict[str, Workflow] = {}
