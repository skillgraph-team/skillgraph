# 02 · Upload a CV

**Start:** logged in, on **Sources**. Prepare these files (made-up content only):
- `cv-en.docx` and `cv-fr.pdf`: the CV text of test profiles `p01` (English) and `p12` (French), from `backend/eval/data/profiles/`.
- `scanned.pdf`: a CV with no selectable text. Take a screenshot of a CV and save the picture as a PDF.
- `long.pdf`: a PDF with more than 20 pages (paste the CV text 25 times).
- `photo.jpg` (any picture), and a `.docx` file renamed to `broken.pdf`.

| # | Do | Expect |
|---|---|---|
| 1 | Choose `cv-en.docx`, **Upload CV** | A progress bar, "Reading the CV…", then "CV added.". It shows under **Added so far** with the language English. |
| 2 | Upload `cv-fr.pdf` | Added, language French. |
| 3 | Upload `scanned.pdf` | "No text was found in this file. If it's a scan, upload a version with selectable text." Nothing added. |
| 4 | Upload `long.pdf` | "This file has too many pages. The limit is 20." Nothing added. |
| 5 | Upload `photo.jpg` | "Only PDF and Word (.docx) files can be uploaded." |
| 6 | Upload `broken.pdf` | "This file can't be opened. It may be damaged or password-protected." |
| 7 | Upload `cv-en.docx` again | Added a second time: every upload is kept. |
| 8 | **Delete** the second copy, **Yes, delete** | It disappears from the list. |
| 9 | Reload the page | The list is the same as before the reload. |

**Check:** every message is in the page's language and says what to do; the page never goes blank or freezes.
