# 01 · Sign up, log in, log out

**Start:** logged out, on http://localhost:5173. Pick the language first.

| # | Do | Expect |
|---|---|---|
| 1 | Open any page, e.g. `/skills` | The **Log in** page. |
| 2 | Click **Sign up** | The sign-up form, with the **Your data** notice. |
| 3 | Click **Sign up** with both fields empty | "Enter your email and password." in the page's language. Nothing else happens. |
| 4 | Email `not-an-email`, password `12345678` | "This doesn't look like an email address." |
| 5 | Email `qa-<lang>-1@example.com`, password `1234567` | "The password needs at least 8 characters." |
| 6 | Same email, password `qa-password-1` | Logged in, on the **Dashboard**. The account has the page's language. |
| 7 | **Log out**, then **Sign up** again with the same email | "An account with this email already exists." |
| 8 | **Log in** with the wrong password | "Wrong email or password." It doesn't say which one is wrong. |
| 9 | Log out, open `/profile`, then log in | Taken back to **Profile** after logging in. |
| 10 | Switch the language, log out, open the site in a private window and log in | The interface switches to the account's language. |
| 11 | Stop the backend, try to log in | "SkillGraph can't be reached right now. Try again in a moment." Start the backend again. |

**Odd inputs:** an email with spaces around it; a 200-character password; Arabic letters in the password. Each should either work or give a clear message, never a blank screen.
