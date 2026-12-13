"""The fixed lists of allowed values stored in the database (D-019: text + CHECK).

This is the one place these lists live. The models turn each list into a CHECK
constraint, and pydantic models can use the `Literal` types. The evidence values
come from docs/design/evidence-model.md (D-006); change them only with the owner.

Changing a list here needs a new migration (autogenerate does NOT notice CHECK changes:
write the `op.drop_constraint` / `op.create_check_constraint` lines by hand).
"""

from typing import Literal, get_args

Language = Literal["en", "fr", "ar"]
"""Languages the app works in (D-012): user's preferred language, agent output."""

SourceLanguage = Literal["en", "fr", "ar", "other"]
"""Detected language of a CV, repo text, quote or posting. Code counts as `other`."""

SourceKind = Literal[
    "cv",
    "github_repo",
    "certificate",
    "manual_project",
    "manual_experience",
    "self_test",
    "confirmation",
    "portfolio",
    "linkedin_pdf",
]
"""`manual_experience`: an experience entry typed into the profile (M4.11, D-033).
`self_test`: one assessment a user took alone, as practice (M11.8, D-040); its evidence
is one record per finished attempt. `confirmation`: a person from a verified
organization confirmed the skill (M11.12, D-040); its one evidence record makes it
`assessed`. `portfolio`: the person's portfolio website; `linkedin_pdf`: an uploaded
LinkedIn profile export, read with the CV types (D-043)."""

CV_KINDS: tuple[str, ...] = ("cv", "linkedin_pdf")
"""Source kinds read as a CV: same finder, same evidence types (D-043)."""

EvidenceType = Literal[
    "cv_skills_list",
    "cv_summary",
    "cv_experience",
    "cv_project",
    "cv_education",
    "certificate",
    "repo_language",
    "repo_dependency",
    "repo_code",
    "repo_readme",
    "manual_project",
    "portfolio_project",
    "user_added",
    "self_test",
    "assessment",
]
"""`self_test`: a self-service quiz or task result, a claim type (D-040). `assessment`:
a person's confirmation, the only way to `assessed` (D-040, M11.12). `portfolio_project`:
a project on the person's portfolio website, a work type (D-043)."""

Judgement = Literal["supports", "weak"]
Status = Literal["unverified", "claimed", "demonstrated", "assessed"]
Confidence = Literal["low", "medium", "high"]

System = Literal["rules", "multi_agent"]
"""Who produced a result: the fixed rules, or the AI agents (the multi-agent system).
The single-agent system was removed (D-041)."""

RunStatus = Literal["running", "succeeded", "failed", "stopped"]
"""`stopped` = a limit (steps, tokens, time) was reached (M5.4)."""

OpportunityKind = Literal["internship", "job"]
Importance = Literal["required", "nice_to_have"]
RequirementKind = Literal["skill", "experience", "qualification"]
"""What a posting's requirement is about (M7.2): a skill from the list, an amount of
experience, or a qualification (degree, year of study, certificate)."""


AssessmentFormat = Literal["quiz", "practical_task"]
"""The two kinds of assessment (D-020, docs/design/assessments.md §1)."""

QuestionDifficulty = Literal["easy", "medium", "hard"]
QuestionStatus = Literal["approved", "pending", "rejected"]
"""Only `approved` questions are ever drawn (M11.9). Bank files are approved by review in
git; Assessment Agent drafts start `pending` until a person approves them."""
QuestionOrigin = Literal["bank", "agent"]
"""`bank`: from app/assessments/data/ (the loader manages these); `agent`: drafted by the
Assessment Agent and reviewed in the app (M11.9)."""
ContentLanguage = Literal["en", "fr"]
"""Assessment content exists in English and French only (D-020)."""


OrganizationKind = Literal["employer", "university", "training_center"]
MemberRole = Literal["admin", "member"]
"""A member's role in an organization (D-023). Platform admin is a flag on the account."""
AuditAction = Literal[
    "organization_created",
    "organization_renamed",
    "organization_verified",
    "organization_unverified",
    "member_added",
    "member_removed",
    "member_role_changed",
    "posting_submitted",
    "posting_edited",
    "posting_withdrawn",
    "posting_approved",
    "posting_rejected",
    "candidates_searched",
    "profile_listed",
    "profile_viewed",
    "cohort_created",
    "cohort_closed",
    "cohort_viewed",
    "skill_confirmed",
    "attempts_viewed",
    "contact_requested",
]
"""Sensitive actions kept in the audit log (D-023; postings M13.3; candidate search and
profile views M14.3, docs/design/sharing.md §4; institution cohorts M15.2)."""

PostingStatus = Literal["pending", "approved", "rejected", "withdrawn"]
"""A posting's moderation status (M13.3). Curated postings are `approved`. Only approved
postings reach students and matching; an approved one whose `closes_on` has passed is
shown as `expired` (computed, app/opportunities/visibility.py)."""
RejectionReason = Literal[
    "spam", "suspected_scam", "not_entry_level", "incomplete", "duplicate", "other"
]
"""Why a platform admin rejected a posting (M13.3); the frontend shows the words."""


SharingLevel = Literal["hidden", "skills", "skills_with_evidence"]
"""What verified employers may see of a student (D-025, docs/design/sharing.md), in
increasing order. `hidden` is the default; the others need the student's consent."""
SHARING_ORDER: tuple[str, ...] = ("hidden", "skills", "skills_with_evidence")


UsageEvent = Literal[
    "signed_up", "source_added", "profile_built", "match_opened", "assessment_finished"
]
"""Product events counted per day, never per person (M16.8)."""


EmailPurpose = Literal["reset_password", "verify_email"]
"""What a one-time email link does (M13.9)."""
EmailKind = Literal["reset_password", "verify_email", "digest"]
"""Every kind of email SkillGraph sends. Unverified addresses get only the first two."""


ContactStatus = Literal["pending", "accepted", "declined", "withdrawn", "cancelled"]
"""A contact request (M14.5, sharing.md §5). The organization sees only pending,
accepted, or "no answer" (declined, expired, withdrawn and cancelled look the same)."""
NotificationKind = Literal["new_match", "contact_request"]
"""What a notification is about (M13.10, M14.5)."""


ProfileChangeKind = Literal["added", "removed", "changed"]
"""One skill's change in one rebuild (M12.7, D-046): `changed` = status or confidence moved."""
ProfileChangeCause = Literal["rebuild", "new_source", "resync", "assessment", "correction"]
"""Why the profile was rebuilt (M12.7): the user asked (`rebuild`), they added or edited a
source (`new_source`), the weekly re-sync (`resync`), a self-test or a person's confirmation
(`assessment`), or they removed a source or its evidence (`correction`)."""


Plan = Literal["free", "premium"]
"""A student's or an organization's plan (M16.1, D-027). Limits: app/services/plans.py."""
CodeAudience = Literal["student", "organization"]
"""Who can redeem an activation code (M16.3, D-028): a student, or an organization's admin."""


def values(literal: object) -> tuple[str, ...]:
    """The allowed strings of one of the types above, e.g. `values(Status)`."""
    return get_args(literal)
