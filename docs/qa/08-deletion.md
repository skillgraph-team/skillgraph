# 08 · Deleting data

**Start:** an account with a CV, a GitHub import, profile entries, built skills and a report (scripts 02–07).

| # | Do | Expect |
|---|---|---|
| 1 | Sources: **Delete** a CV, **Yes, delete** | Gone from the list. The Dashboard's **Recent activity** no longer shows it. |
| 2 | Skills: **Build my profile** again | Skills that came only from that CV are gone. |
| 3 | Sources: **Withdraw consent** for GitHub | Every repository is gone; the CV list is unchanged. |
| 4 | Profile: delete an entry | Gone (as in script 04). |
| 5 | **Delete the account with a wrong password.** It isn't on screen yet (USER_GUIDE §12). Stay logged in in the app, open http://localhost:8000/docs in the same browser, and send `POST /account/delete` with a wrong password | 403 `wrong_password`; nothing deleted. |
| 6 | The same with the right password | 204. Back in the app, any page shows **Log in**, and logging in says "Wrong email or password." |
| 7 | Sign up again with the same email | Works: a new, empty account, with nothing from before. |
