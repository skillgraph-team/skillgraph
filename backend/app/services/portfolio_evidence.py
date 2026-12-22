"""The skills the rules find in a portfolio website (M12.4, D-043): runs the portfolio
finder on the pages saved in `source.details["pages"]`, so building a profile never fetches
the site again. Nothing is saved here.
"""

from app.db.models import Source
from app.skills.findings import Finding
from app.skills.index import SkillIndex
from app.skills.portfolio_finder import find_in_portfolio


def portfolio_findings(source: Source, index: SkillIndex) -> list[Finding]:
    return find_in_portfolio((source.details or {}).get("pages", []), index)
