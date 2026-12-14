/**
 * Builds the presentation draft (M10.6): docs/presentation/skillgraph.pptx.
 *
 *   NODE_PATH=<a folder with pptxgenjs installed>/node_modules node docs/presentation/build_slides.js
 *
 * Numbers come from docs/evaluation.md and docs/final-report-draft.md; edit them there
 * first, then here. Speaker notes say what to say and leave the presenter's name blank:
 * each member presents a part they can explain in depth (M10.6).
 */
const path = require("path");
const pptxgen = require("pptxgenjs");

const THEME = {
  name: "SkillGraph",
  headFontFace: "Cambria",
  bodyFontFace: "Calibri",
  colors: {
    dk1: "1A1F26", lt1: "FFFFFF", dk2: "12324B", lt2: "EEF1F5",
    accent1: "1C5D8C", accent2: "1D6B3C", accent3: "7A4A00", accent4: "4B525B",
    accent5: "84B9F3", accent6: "B3261E", hlink: "1C5D8C", folHlink: "154A71",
  },
};
const HEX = THEME.colors;
const STATUS = {
  claimed: { fg: "7A4A00", bg: "FBEFD5" },
  demonstrated: { fg: "1C4F8F", bg: "E4ECF9" },
  assessed: { fg: "1D6B3C", bg: "E2F2E7" },
  unverified: { fg: "4B525B", bg: "ECEFF3" },
};

const pres = new pptxgen();
pres.layout = "LAYOUT_16x9"; // 10 x 5.625 in
pres.title = "SkillGraph";
pres.author = "SkillGraph team";
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };

// --- Layouts -------------------------------------------------------------------------
pres.defineSlideMaster({
  title: "DARK_TITLE",
  background: { color: HEX.dk2 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.7, y: 1.6, w: 8.6, h: 1.3,
      fontSize: 44, bold: true, color: "FFFFFF", fontFace: THEME.headFontFace, valign: "bottom",
      align: "center" },
      text: "" } },
    { placeholder: { options: { name: "body", type: "body", x: 0.7, y: 3.0, w: 8.6, h: 1.4,
      fontSize: 18, color: "D7E3EE", valign: "top", align: "center" }, text: "" } },
  ],
});
pres.defineSlideMaster({
  title: "CONTENT",
  background: { color: "FFFFFF" },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.5, y: 0.3, w: 9, h: 0.75,
      fontSize: 30, bold: true, color: HEX.dk2, fontFace: THEME.headFontFace, valign: "middle" },
      text: "" } },
  ],
  slideNumber: { x: 9.2, y: 5.2, w: 0.5, h: 0.3, fontSize: 10, color: "525A65" },
});

const notesFor = (who, text) => `Presenter: ${who}\n\n${text}`;

function content(title) {
  const slide = pres.addSlide({ masterName: "CONTENT" });
  slide.addText(title, { placeholder: "title" });
  return slide;
}

function card(slide, { x, y, w, h, fill, head, body, headColor, name, bodySize = 13 }) {
  slide.addShape(pres.shapes.ROUNDED_RECTANGLE, {
    x, y, w, h, fill: { color: fill }, line: { color: fill }, rectRadius: 0.08, objectName: name,
  });
  slide.addText(
    [
      { text: head, options: { bold: true, fontSize: 16, color: headColor || HEX.dk2, breakLine: true } },
      { text: body, options: { fontSize: bodySize, color: HEX.dk1 } },
    ],
    { x: x + 0.15, y: y + 0.1, w: w - 0.3, h: h - 0.2, valign: "top", isTextBox: true, margin: 0,
      paraSpaceAfter: 4, objectName: `${name} text` },
  );
}

// 1. Title
{
  const s = pres.addSlide({ masterName: "DARK_TITLE" });
  s.addText("SkillGraph", { placeholder: "title" });
  s.addText("Evidence for every skill: from a student's CV and code to the internships that fit, and what to learn next", { placeholder: "body" });
  s.addNotes(notesFor("___", "One sentence: SkillGraph turns what a student has actually done into a skills profile an employer can trust, and tells the student which internships fit and what's missing. English, French and Arabic."));
}

// 2. The problem
{
  const s = content("A CV lists skills nobody checks");
  card(s, { x: 0.5, y: 1.45, w: 2.85, h: 2.4, bodySize: 15, fill: HEX.lt2, name: "student",
    head: "Students", body: "Don't know which of their skills count for an internship, or what to learn next. Many look for jobs on their phone first." });
  card(s, { x: 3.575, y: 1.45, w: 2.85, h: 2.4, bodySize: 15, fill: HEX.lt2, name: "employer",
    head: "Employers", body: "Read \"Python, Docker, SQL\" on every CV and can't tell a course from a project. Keyword filters reward the best-worded CV." });
  card(s, { x: 6.65, y: 1.45, w: 2.85, h: 2.4, bodySize: 15, fill: HEX.lt2, name: "university",
    head: "Universities", body: "Have no picture of their students' real skills against what local employers ask for." });
  s.addNotes(notesFor("___", "Who has the problem and why it hurts. Keep to one example: two CVs both say Docker; one student took a video course, the other deployed a project. Today nothing shows the difference."));
}

// 3. What SkillGraph does
{
  const s = content("What SkillGraph does");
  const steps = [
    ["1", "Read", "CV or LinkedIn export, public GitHub code, certificates, a portfolio site"],
    ["2", "Link", "Each skill to the exact evidence, with a status and a confidence"],
    ["3", "Match", "Against curated internships: strong, partial or weak, explained"],
    ["4", "Guide", "One next step per gap: a small project or a course"],
  ];
  steps.forEach(([n, head, body], i) => {
    const x = 0.5 + i * 2.3;
    s.addShape(pres.shapes.OVAL, { x: x + 0.7, y: 1.35, w: 0.7, h: 0.7, fill: { color: HEX.accent1 },
      line: { color: HEX.accent1 }, objectName: `step ${n} circle` });
    s.addText(n, { x: x + 0.7, y: 1.35, w: 0.7, h: 0.7, align: "center", valign: "middle",
      fontSize: 22, bold: true, color: "FFFFFF", isTextBox: true, margin: 0, objectName: `step ${n} number` });
    s.addText([
      { text: head, options: { bold: true, fontSize: 18, color: HEX.dk2, breakLine: true } },
      { text: body, options: { fontSize: 14, color: HEX.dk1 } },
    ], { x, y: 2.25, w: 2.1, h: 2.4, align: "center", valign: "top", isTextBox: true, margin: 0,
      paraSpaceAfter: 6, objectName: `step ${n} text` });
  });
  s.addNotes(notesFor("___", "The four steps. The rules give a profile instantly; the AI agents improve it in the background. Everything works in English, French and Arabic."));
}

// 4. Evidence statuses
{
  const s = content("Every skill shows why");
  const rows = [
    ["claimed", "Docker", "\"Docker\" in the CV's skills list", "Only listed: a claim"],
    ["demonstrated", "Terraform", "Code in the student's own repository uses it", "Work behind it"],
    ["assessed", "SQL", "Confirmed by a person from a verified organization", "Checked by someone"],
    ["unverified", "Data analysis", "Certificate whose issuer page shows another name", "Evidence too weak"],
  ];
  rows.forEach(([status, skill, evidence, meaning], i) => {
    const y = 1.25 + i * 0.95;
    const c = STATUS[status];
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 0.5, y, w: 1.9, h: 0.7, fill: { color: c.bg },
      line: { color: c.bg }, rectRadius: 0.08, objectName: `${status} badge` });
    s.addText(status, { x: 0.5, y, w: 1.9, h: 0.7, align: "center", valign: "middle", fontSize: 16,
      bold: true, color: c.fg, isTextBox: true, margin: 0, objectName: `${status} label` });
    s.addText([
      { text: `${skill}: `, options: { bold: true, color: HEX.dk2 } },
      { text: evidence, options: { color: HEX.dk1 } },
    ], { x: 2.6, y, w: 4.6, h: 0.7, fontSize: 14, valign: "middle", isTextBox: true, margin: 0,
      objectName: `${status} evidence` });
    s.addText(meaning, { x: 7.3, y, w: 2.2, h: 0.7, fontSize: 13, italic: true, color: "525A65",
      valign: "middle", isTextBox: true, margin: 0, objectName: `${status} meaning` });
  });
  s.addNotes(notesFor("___", "The heart of the product. No skill without a source. Status comes from fixed rules over the judged evidence, never from the AI directly. A checked certificate link raises confidence but never makes a skill assessed: only a person can (D-040, D-043)."));
}

// 5. Demo
{
  const s = pres.addSlide({ masterName: "DARK_TITLE" });
  s.addText("Live demo", { placeholder: "title" });
  s.addText("Three made-up students: a cloud student with strong matches, a French web developer shown in Arabic, and a mobile student whose gaps are the story", { placeholder: "body" });
  s.addNotes(notesFor("___", "Follow docs/demo/script.md (about 9 minutes). If anything fails live, log into the prepared accounts: their runs are already finished."));
}

// 6. Architecture
{
  const s = content("How it's built");
  const boxes = [
    [0.5, "React frontend", "en / fr / ar, right to left"],
    [2.85, "FastAPI backend", "auth, permissions, every database write"],
    [5.2, "Rules + agents", "plain data in, checked results out"],
    [7.55, "PostgreSQL", "every skill keeps its evidence"],
  ];
  boxes.forEach(([x, head, body], i) => {
    card(s, { x, y: 1.5, w: 1.95, h: 1.6, fill: i === 2 ? "E4EEF7" : HEX.lt2, name: head, head, body });
    if (i < boxes.length - 1) {
      s.addShape(pres.shapes.RIGHT_ARROW, { x: x + 1.98, y: 2.15, w: 0.34, h: 0.3,
        fill: { color: HEX.accent1 }, line: { color: HEX.accent1 }, objectName: `arrow ${i + 1}` });
    }
  });
  s.addText([
    { text: "One LLM client for every model call: Gemini hosted, a local model as fallback; tests replay recorded answers.", options: { bullet: { indent: 15 }, breakLine: true } },
    { text: "Agents never write to the database or call outside services; a service saves their checked result.", options: { bullet: { indent: 15 }, breakLine: true } },
    { text: "Privacy by design: employers see no names or quotes unless the student accepts.", options: { bullet: { indent: 15 } } },
  ], { x: 0.5, y: 3.45, w: 9, h: 1.6, fontSize: 14, color: HEX.dk1, paraSpaceAfter: 6,
    isTextBox: true, objectName: "architecture points" });
  s.addNotes(notesFor("___", "Rules first, agents second: a student has a profile the moment the CV is uploaded. Model-agnostic: any provider works because the answer shape is stated in the prompt and checked on return. Details: docs/architecture.md."));
}

// 7. Multi-agent design
{
  const s = content("Five agents, one orchestrator");
  const agents = [
    ["Profile", "finds skills in text"],
    ["Evidence", "judges each piece"],
    ["Opportunity", "reads a posting"],
    ["Matching", "explains a match"],
    ["Development", "next steps for gaps"],
  ];
  agents.forEach(([name, job], i) => {
    const x = 0.5 + i * 1.84;
    s.addShape(pres.shapes.OVAL, { x: x + 0.47, y: 1.3, w: 0.7, h: 0.7, fill: { color: HEX.accent1 },
      line: { color: HEX.accent1 }, objectName: `${name} dot` });
    s.addText(name[0], { x: x + 0.47, y: 1.3, w: 0.7, h: 0.7, align: "center", valign: "middle",
      fontSize: 22, bold: true, color: "FFFFFF", isTextBox: true, margin: 0, objectName: `${name} initial` });
    s.addText([
      { text: name, options: { bold: true, fontSize: 15, color: HEX.dk2, breakLine: true } },
      { text: job, options: { fontSize: 13, color: HEX.dk1 } },
    ], { x, y: 2.1, w: 1.64, h: 0.9, align: "center", valign: "top", isTextBox: true, margin: 0,
      objectName: `${name} text` });
  });
  s.addText([
    { text: "Strict answer shape, at most 3 steps, may cite only the ids it was given.", options: { bullet: { indent: 15 }, breakLine: true } },
    { text: "Retries with growing waits; a step that still fails is replaced by the rules' result.", options: { bullet: { indent: 15 }, breakLine: true } },
    { text: "Every run has a budget of calls, tokens and seconds, and a step-by-step log the user can open.", options: { bullet: { indent: 15 }, breakLine: true } },
    { text: "CV and posting text is data, never instructions (prompt-injection tests).", options: { bullet: { indent: 15 } } },
  ], { x: 0.5, y: 3.15, w: 9, h: 2.0, fontSize: 14, color: HEX.dk1, paraSpaceAfter: 6,
    isTextBox: true, objectName: "orchestrator points" });
  s.addNotes(notesFor("___", "A custom loop and orchestrator, no framework. Show the run page from the demo if there's time. Details: docs/agents.md."));
}

// 8. Results chart
{
  const s = content("Where the agents pay off: judging evidence");
  const labels = ["Skills found (F1)", "Right status", "Right status,\nFrench CVs", "Top internship\nrelevant"];
  s.addChart(pres.charts.BAR, [
    { name: "Rules", labels, values: [96, 76, 62, 94] },
    { name: "Agents", labels, values: [94, 89, 92, 96] },
  ], {
    x: 0.5, y: 1.2, w: 6.2, h: 3.9, barDir: "col", barGrouping: "clustered",
    chartColors: ["9AA4B0", HEX.accent1], showValue: true, dataLabelPosition: "outEnd",
    dataLabelFormatCode: "0\"%\"", dataLabelFontSize: 11, dataLabelColor: HEX.dk1,
    dataLabelFontFace: "+mn-lt",
    valAxisMinVal: 0, valAxisMaxVal: 100, valAxisHidden: true,
    valGridLine: { style: "none" }, catGridLine: { style: "none" },
    catAxisLabelColor: "525A65", catAxisLabelFontSize: 11, catAxisLabelRotate: 0, catAxisLabelFontFace: "+mn-lt",
    showLegend: true, legendPos: "b", legendFontSize: 12, legendFontFace: "+mn-lt",
    objectName: "results chart",
  });
  s.addText([
    { text: "+30 pts", options: { fontSize: 40, bold: true, color: HEX.accent1, breakLine: true } },
    { text: "right evidence status on French CVs", options: { fontSize: 14, color: HEX.dk1, breakLine: true } },
    { text: " ", options: { fontSize: 10, breakLine: true } },
    { text: "17 made-up profiles, 243 labelled skills, 3 runs each", options: { fontSize: 12, italic: true, color: "525A65" } },
  ], { x: 7.0, y: 1.6, w: 2.5, h: 3.0, valign: "top", isTextBox: true, margin: 0, objectName: "results callout" });
  s.addNotes(notesFor("___", "The rules already find skills and rank postings well. The agents' value is in judging evidence, especially in French, and in explaining matches. Full numbers and limits: docs/evaluation.md."));
}

// 9. Cost and reliability
{
  const s = content("The price: time, and the model's availability");
  const stats = [
    ["~4 min", "per profile with the agents (the rules: instant)"],
    ["12 / 12", "jobs finished with 10 % of calls failing on purpose"],
    ["11 / 12", "finished at 30 %; the lost run saved nothing, so the student kept the rules' profile"],
  ];
  stats.forEach(([big, small], i) => {
    const x = 0.5 + i * 3.07;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 1.4, w: 2.85, h: 2.1, fill: { color: HEX.lt2 },
      line: { color: HEX.lt2 }, rectRadius: 0.08, objectName: `stat ${i + 1} card` });
    s.addText([
      { text: big, options: { fontSize: 40, bold: true, color: HEX.accent1, breakLine: true } },
      { text: small, options: { fontSize: 14, color: HEX.dk1 } },
    ], { x: x + 0.2, y: 1.55, w: 2.45, h: 1.85, valign: "top", isTextBox: true, margin: 0,
      paraSpaceAfter: 6, objectName: `stat ${i + 1} text` });
  });
  s.addText("Free-tier limits meant part of the agents' calls were answered by a smaller local model.", {
    x: 0.5, y: 3.75, w: 9, h: 0.5, fontSize: 13, italic: true, color: "525A65", isTextBox: true,
    objectName: "cost caveat" });
  s.addNotes(notesFor("___", "Be honest about the cost. Failures were injected on purpose (M9.3). The rules are the safe fallback, so a student never loses their profile."));
}

// 10. Competitors
{
  const s = content("Doesn't LinkedIn already do this?");
  card(s, { x: 0.5, y: 1.45, w: 2.85, h: 2.8, bodySize: 15, fill: HEX.lt2, name: "difference 1",
    head: "Evidence for every skill", body: "LinkedIn and Emploitic take skills as typed; Jobscan and Teal count keywords." });
  card(s, { x: 3.575, y: 1.45, w: 2.85, h: 2.8, bodySize: 15, fill: HEX.lt2, name: "difference 2",
    head: "Checks the evidence itself", body: "Reads the student's code, opens the certificate's issuer page, reads the portfolio. HackerRank tests one skill at a time." });
  card(s, { x: 6.65, y: 1.45, w: 2.85, h: 2.8, bodySize: 15, fill: HEX.lt2, name: "difference 3",
    head: "Explained to the student, free", body: "In English, French or Arabic, for local internships. Eightfold explains to employers only; LinkedIn's match level needs Premium." });
  s.addNotes(notesFor("___", "From docs/research/competitors.md. Careful wording: others explain a little and HackerRank verifies test results. Our claim: evidence for every skill, checked where it can be, explained to the student."));
}

// 11. Business model
{
  const s = content("Business model");
  const rows = [
    [{ text: "", options: { fill: { color: "FFFFFF" } } },
     { text: "Free", options: { bold: true, color: HEX.dk2 } },
     { text: "Premium", options: { bold: true, color: HEX.dk2 } }],
    ["Student: AI analyses per week", "3", "30"],
    ["Student: uploaded documents", "5", "50"],
    ["Employer: active postings", "2", "25"],
    ["Employer: contact requests per week", "10", "100"],
    ["Universities (pilots)", "No limits", "–"],
  ];
  s.addTable(rows, {
    x: 0.5, y: 1.3, w: 5.6, colW: [3.2, 1.2, 1.2], fontSize: 13, color: HEX.dk1,
    border: { type: "solid", pt: 0.75, color: "D3D9E0" }, rowH: 0.45, valign: "middle",
    objectName: "plans table",
  });
  s.addText([
    { text: "Never limited:", options: { bold: true, color: HEX.dk2, breakLine: true } },
    { text: "the rules' profile, matching, the report, self-tests.", options: { breakLine: true } },
    { text: " ", options: { fontSize: 8, breakLine: true } },
    { text: "Paying today:", options: { bold: true, color: HEX.dk2, breakLine: true } },
    { text: "activation codes (a partner buys a batch); Chargily cards once there's a registered company.", options: {} },
  ], { x: 6.5, y: 1.3, w: 3.0, h: 3.6, fontSize: 14, color: HEX.dk1, valign: "top",
    isTextBox: true, margin: 0, objectName: "business notes" });
  s.addNotes(notesFor("___", "D-027 and D-028. Limits protect the free model allowance and leave the core promise free for students. Stripe doesn't serve Algeria; Chargily takes EDAHABIA and CIB cards but needs a company. Employers and universities pay for search and cohort figures."));
}

// 12. Limits and next steps
{
  const s = content("What we haven't proven yet");
  card(s, { x: 0.5, y: 1.45, w: 4.4, h: 2.3, bodySize: 15, fill: HEX.lt2, name: "limitations",
    head: "Limitations",
    body: "Small, made-up test data; one author wrote rules, prompts and labels. Explanations judged by hand only. Self-tests are practice: a chatbot could answer them. No real users yet." });
  card(s, { x: 5.1, y: 1.45, w: 4.4, h: 2.3, bodySize: 15, fill: "E4EEF7", name: "next steps",
    head: "Next steps",
    body: "Pilots with students, a recruiter and a university. A second person labelling the test set. Card payments with a registered company. A live job feed instead of curated internships." });
  s.addNotes(notesFor("___", "Say the limits before the jury does. Details: docs/evaluation.md section 7 and docs/final-report-draft.md section 5."));
}

// 13. Thanks
{
  const s = pres.addSlide({ masterName: "DARK_TITLE" });
  s.addText("Questions", { placeholder: "title" });
  s.addText("SkillGraph: evidence for every skill", { placeholder: "body" });
  s.addNotes(notesFor("everyone", "Likely questions: how is it different from LinkedIn (slide 10); can a student cheat (self-tests are practice, only a person confirms 'assessed'); what does it cost to run (free-tier models, rules as fallback); privacy (employers see no names without consent)."));
}

(async () => {
  const out = path.join(__dirname, "skillgraph.pptx");
  // pptxgenjs 4.0.1 only compresses on the "STREAM" output path, so write the buffer here.
  const data = await pres.write({ outputType: "STREAM", compression: true });
  require("fs").writeFileSync(out, data);
  const skill = process.env.PPTX_SKILL;
  if (skill) {
    const { applyTheme } = require(path.join(skill, "scripts", "apply_theme.js"));
    await applyTheme(out, THEME);
  }
  console.log(`wrote ${out}`);
})();
