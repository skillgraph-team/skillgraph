# 04 · Profile

**Start:** logged in, on **Profile**.

| # | Do | Expect |
|---|---|---|
| 1 | Fill in **Name** and **Headline**, **Save** | Saved; still there after a reload. |
| 2 | **Add education** and leave a required field (*) empty, **Save** | A message under the empty field. |
| 3 | Add education with an end date before the start date | "The end date is before the start date." |
| 4 | Add a valid education, experience and project | Each appears with month-and-year dates; an entry with no end date shows "present". |
| 5 | Add a project with the link `www.example.com` | A message: the link must start with `http://` or `https://`. |
| 6 | **Edit** an entry, change it, **Cancel** | Unchanged. Then **Edit**, change, **Save**: changed. |
| 7 | **Delete** an entry, **Yes, delete** | Gone. |
| 8 | In the Arabic interface, write a project description in French | The French text shows left to right inside the right-to-left page. |
| 9 | **Change password** with a wrong current password | "That password isn't right." Nothing changes. |
| 10 | Change it with the right one; log out and log in with the new one | Works. |

**Odd inputs:** a 5,000-character description; emoji in the name; a date far in the future.
