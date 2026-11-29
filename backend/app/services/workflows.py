"""The workflows `POST /runs` can start (M5.7), by name. Each is a `Workflow`
(app/services/background_runs.py) that runs a plan of agents.

- `build_profile` (M6.4): Profile Agent → Evidence Evaluation Agent → the saved profile
  (app/services/build_profile_workflow.py).
- `find_internships` (M8.3) will add itself here. Tests add fake ones.
"""

from app.services.background_runs import Workflow
from app.services.build_profile_workflow import build_profile_workflow

WORKFLOWS: dict[str, Workflow] = {"build_profile": build_profile_workflow()}
