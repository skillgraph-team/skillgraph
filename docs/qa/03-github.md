# 03 · GitHub import

**Start:** logged in, on **Sources**. You need two GitHub usernames:
- one with public repositories (a team member's, with their permission, or a public demo account);
- one with **no** public repositories (an empty test account).

| # | Do | Expect |
|---|---|---|
| 1 | Read the GitHub section | It says what will be read (public repositories, languages, README, dependency files, commit counts) and that no password is asked. |
| 2 | Look for **Import repositories** before allowing | Not available yet: **Allow GitHub import** comes first. |
| 3 | **Allow GitHub import**, enter the username with repositories, **Import repositories** | Each repository appears, linked to its GitHub page. |
| 4 | Import again | The same repositories, updated, no duplicates. |
| 5 | Import the username with no repositories | A clear message (probably "Repositories imported: 0.") and an empty list. No error page. |
| 6 | Import a username that doesn't exist (`zz-no-such-user-1234567`) | "No GitHub user has this name." |
| 7 | **Delete** one repository, then import again | It comes back. |
| 8 | **Withdraw consent**, **Yes, withdraw** | Every repository is gone; the CVs stay. |

If GitHub says "GitHub is limiting requests for now", note the time and try again later. That's expected, not a bug.
