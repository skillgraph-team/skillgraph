# Roles and organizations

**Contract** (D-023, M13.2). **Owner: Rasen.** Code: `backend/app/auth/permissions.py` (the one check), `backend/app/services/organizations.py`, `backend/app/services/audit.py`.

| Who | May do |
|---|---|
| Any signed-in user (a student) | Their own data; create an organization (becomes its admin); see the organizations they belong to |
| Organization member | See the organization and its members; leave it; act for it in later features once it's verified. For a verified employer: submit and edit postings (back to `pending`); withdraw them (any member, final) |
| Organization admin | A member's rights, plus rename it, add existing accounts by email, change roles, remove members. One admin always remains (`last_admin`) |
| Platform admin | List all organizations, verify or un-verify them (never one they belong to), approve or reject submitted postings with a reason code (never their own organization's), read the audit log. Granted only on the server: `python -m app.auth.admins grant <email>` |

- **Organizations** are an employer, a university or a training center. They start **unverified**; features that reach students' data (M14, M15, M11.12) call `require_verified`.
- **Outsiders get 404** for an organization they don't belong to, so its existence isn't revealed; members without the right role get 403 `not_allowed`.
- **Audit log** (`audit_log`): organization created, renamed, verified, un-verified; member added, removed, role changed; posting submitted, edited, withdrawn, approved, rejected (M13.3); candidates searched, profile listed, profile viewed (M14.3); cohort created, closed (M15.2). Codes and data only. Deleting an account or organization keeps its entries and blanks the id. M14 adds profile views.
