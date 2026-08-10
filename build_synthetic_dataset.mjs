import fs from "node:fs/promises";
import { SpreadsheetFile, Workbook } from "@oai/artifact-tool";

const outputDir = "C:/Users/husna/OneDrive/Documents/ChatGPT/resume agent/outputs/synthetic_resume_dataset";

const roles = [
  {
    title: "Django Developer",
    core: ["Python", "Django", "Django REST Framework", "PostgreSQL", "REST API", "Git"],
    optional: ["Docker", "Redis", "Celery", "pytest", "AWS"],
    project: "designed a multi-tenant REST API for an order-management platform",
  },
  {
    title: "Flutter Developer",
    core: ["Flutter", "Dart", "REST API", "state management", "Git", "mobile UI"],
    optional: ["Firebase", "BLoC", "Riverpod", "CI/CD", "App Store deployment"],
    project: "delivered a cross-platform mobile application for field-service teams",
  },
  {
    title: "Node js developer",
    core: ["Node.js", "JavaScript", "TypeScript", "Express", "REST API", "PostgreSQL"],
    optional: ["NestJS", "Redis", "Docker", "Jest", "AWS"],
    project: "built event-driven backend services for a subscription platform",
  },
  {
    title: "Full Stack Developer",
    core: ["JavaScript", "TypeScript", "React", "Node.js", "REST API", "SQL"],
    optional: ["Next.js", "Docker", "PostgreSQL", "Jest", "CI/CD"],
    project: "implemented customer-facing dashboards and their supporting APIs",
  },
  {
    title: "Machine Learning",
    core: ["Python", "machine learning", "pandas", "scikit-learn", "SQL", "model evaluation"],
    optional: ["PyTorch", "TensorFlow", "MLflow", "Docker", "feature engineering"],
    project: "trained and evaluated a customer-churn prediction pipeline",
  },
  {
    title: "DevOps Engineer",
    core: ["Linux", "Docker", "Kubernetes", "CI/CD", "Git", "cloud infrastructure"],
    optional: ["Terraform", "AWS", "Prometheus", "Grafana", "Ansible"],
    project: "automated container deployments and production monitoring",
  },
  {
    title: "Wordpress Developer",
    core: ["WordPress", "PHP", "HTML", "CSS", "JavaScript", "MySQL"],
    optional: ["WooCommerce", "custom themes", "custom plugins", "SEO", "Git"],
    project: "developed a custom content and commerce website",
  },
  {
    title: "Backend Developer",
    core: ["Python", "FastAPI", "REST API", "PostgreSQL", "Git", "unit testing"],
    optional: ["Docker", "Redis", "Celery", "AWS", "microservices"],
    project: "developed secure backend services for a workflow application",
  },
];

const education = [
  "B.Sc. Computer Engineering",
  "B.Sc. Software Engineering",
  "B.Sc. Computer Science",
  "Associate Degree in Computer Programming",
];

const achievements = [
  "reduced average response time by 31%",
  "increased automated test coverage from 48% to 82%",
  "cut deployment time from 40 minutes to 12 minutes",
  "improved production availability to 99.9%",
  "reduced recurring support incidents by 27%",
];

function profileFor(role, level, index) {
  const strong = level === "strong";
  const partial = level === "partial";
  const years = strong ? 4 + (index % 4) : partial ? 1 + (index % 3) : index % 2;
  const skills = strong
    ? [...role.core, ...role.optional.slice(0, 3 + (index % 3))]
    : partial
      ? [...role.core.slice(0, 3), role.optional[index % role.optional.length]]
      : [role.core[0], "Microsoft Office", "customer communication"];
  const missing = strong ? [] : partial ? role.core.slice(3) : role.core.slice(1);
  const expectedFlag = strong ? "approve" : "reject";
  const score = strong ? 82 + (index % 14) : partial ? 50 + (index % 16) : 22 + (index % 18);
  const profileLabel = strong ? "Senior" : partial ? "Junior" : "Career-transition";
  const summary = `${profileLabel} ${role.title} candidate with ${years} years of relevant experience. Experienced with ${skills.slice(0, 5).join(", ")}.`;
  const experience = strong
    ? `Software Specialist | Synthetic Technology Company | 2020-2026\n- ${role.project}; ${achievements[index % achievements.length]}.\n- Used ${skills.join(", ")} in production delivery.\n- Collaborated with product, QA and operations teams and documented technical decisions.`
    : partial
      ? `Junior Software Specialist | Synthetic Digital Studio | 2023-2026\n- Assisted on a team that ${role.project}.\n- Used ${skills.join(", ")} in supervised project work.\n- Completed code reviews and basic automated tests.`
      : `Operations Assistant | Synthetic Services Company | 2024-2026\n- Supported reporting, documentation and customer requests.\n- Completed an introductory course covering ${skills[0]}.\n- Has not yet demonstrated production experience with the role's remaining required technologies.`;
  const resume = `TARGET ROLE: ${role.title}\n\nPROFESSIONAL SUMMARY\n${summary}\n\nSKILLS\n${skills.join(" | ")}\n\nEXPERIENCE\n${experience}\n\nEDUCATION\n${education[index % education.length]}\n\nPROJECTS\n${strong || partial ? `Portfolio project: ${role.project}.` : `Introductory ${role.core[0]} exercises and documentation samples.`}`;
  const improve = expectedFlag === "approve" ? null : {
    summary: `The CV does not yet demonstrate all core requirements for ${role.title}.`,
    items: missing.slice(0, 3).map((skill) => ({
      area: skill.toLowerCase().replaceAll(/[^a-z0-9]+/g, "_").replaceAll(/^_|_$/g, ""),
      advice: `Add a concrete project or work example demonstrating ${skill}, including responsibilities, duration and measurable results.`,
    })),
  };
  return { years, skills, missing, expectedFlag, score, resume, improve };
}

const rows = [];
let sequence = 1;
for (const role of roles) {
  for (const level of ["strong", "partial", "weak"]) {
    for (let i = 0; i < 10; i += 1) {
      const profile = profileFor(role, level, i);
      const id = `SYN${String(sequence).padStart(5, "0")}`;
      rows.push({
        ID: id,
        Resume_str: profile.resume,
        Resume_html: `<pre>${profile.resume.replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;")}</pre>`,
        Category: "INFORMATION-TECHNOLOGY",
        Target_Job_Title: role.title,
        Synthetic_Profile_Level: level,
        Expected_Flag: profile.expectedFlag,
        Expected_Score: profile.score,
        Years_Experience: profile.years,
        Skills: profile.skills.join(" | "),
        Missing_Core_Skills: profile.missing.join(" | "),
        Expected_Improve_JSON: profile.improve === null ? "null" : JSON.stringify(profile.improve),
        Is_Synthetic: true,
      });
      sequence += 1;
    }
  }
}

function csvEscape(value) {
  const text = String(value ?? "");
  return /[",\r\n]/.test(text) ? `"${text.replaceAll('"', '""')}"` : text;
}

const headers = Object.keys(rows[0]);
const csv = [headers.join(","), ...rows.map((row) => headers.map((h) => csvEscape(row[h])).join(","))].join("\r\n");
await fs.mkdir(outputDir, { recursive: true });
await fs.writeFile(`${outputDir}/synthetic_resumes.csv`, `\uFEFF${csv}`, "utf8");

const workbook = Workbook.create();
const summary = workbook.worksheets.add("Summary");
const data = workbook.worksheets.add("Synthetic Resumes");
const profiles = workbook.worksheets.add("Role Profiles");

summary.showGridLines = false;
data.showGridLines = false;
profiles.showGridLines = false;

summary.getRange("A1:F1").merge();
summary.getRange("A1").values = [["Synthetic Resume Dataset Summary"]];
summary.getRange("A1:F1").format = { fill: "#17365D", font: { bold: true, color: "#FFFFFF", size: 16 }, horizontalAlignment: "center", verticalAlignment: "center" };
summary.getRange("A1:F1").format.rowHeight = 30;
summary.getRange("A3:B6").values = [
  ["Metric", "Value"],
  ["Total synthetic resumes", rows.length],
  ["Roles covered", roles.length],
  ["Profiles per role", 30],
];
summary.getRange("A3:B3").format = { fill: "#D9EAF7", font: { bold: true, color: "#17365D" } };
summary.getRange("A8:D8").values = [["Target Job Title", "Total", "Expected Approve", "Expected Reject"]];
summary.getRange("A8:D8").format = { fill: "#4472C4", font: { bold: true, color: "#FFFFFF" } };
summary.getRange(`A9:A${8 + roles.length}`).values = roles.map((role) => [role.title]);
for (let row = 9; row < 9 + roles.length; row += 1) {
  summary.getRange(`B${row}`).formulas = [[`=COUNTIF('Synthetic Resumes'!$E$2:$E$${rows.length + 1},A${row})`]];
  summary.getRange(`C${row}`).formulas = [[`=COUNTIFS('Synthetic Resumes'!$E$2:$E$${rows.length + 1},A${row},'Synthetic Resumes'!$G$2:$G$${rows.length + 1},"approve")`]];
  summary.getRange(`D${row}`).formulas = [[`=COUNTIFS('Synthetic Resumes'!$E$2:$E$${rows.length + 1},A${row},'Synthetic Resumes'!$G$2:$G$${rows.length + 1},"reject")`]];
}
summary.getRange(`A8:D${8 + roles.length}`).format.borders = { preset: "inside", style: "thin", color: "#D9E2F3" };
summary.getRange(`C9:C${8 + roles.length}`).conditionalFormats.add("dataBar", { color: "#70AD47", gradient: true });
summary.getRange(`D9:D${8 + roles.length}`).conditionalFormats.add("dataBar", { color: "#C00000", gradient: true });
summary.getRange("A18:F20").merge(true);
summary.getRange("A18").values = [["Usage note"]];
summary.getRange("A19").values = [["These records are synthetic test fixtures, not real candidates or validated hiring decisions. Expected_Flag and Expected_Score are generated labels for API and evaluation testing. Human-reviewed labels are still required for production accuracy measurement."]];
summary.getRange("A18:F18").format = { fill: "#FFF2CC", font: { bold: true, color: "#7F6000" } };
summary.getRange("A19:F20").format = { fill: "#FFF9E6", font: { color: "#595959" }, wrapText: true, verticalAlignment: "top" };
summary.getRange("A:A").format.columnWidth = 28;
summary.getRange("B:D").format.columnWidth = 18;
summary.freezePanes.freezeRows(1);

const matrix = [headers, ...rows.map((row) => headers.map((h) => row[h]))];
data.getRangeByIndexes(0, 0, matrix.length, headers.length).values = matrix;
data.getRangeByIndexes(0, 0, 1, headers.length).format = { fill: "#17365D", font: { bold: true, color: "#FFFFFF" }, wrapText: true };
data.tables.add(`A1:M${rows.length + 1}`, true, "SyntheticResumesTable");
data.freezePanes.freezeRows(1);
data.freezePanes.freezeColumns(1);
data.getRange("A:A").format.columnWidth = 14;
data.getRange("B:C").format.columnWidth = 52;
data.getRange("D:G").format.columnWidth = 24;
data.getRange("H:I").format.columnWidth = 16;
data.getRange("J:M").format.columnWidth = 34;
data.getRange(`H2:I${rows.length + 1}`).format.numberFormat = "0";
data.getRange(`G2:G${rows.length + 1}`).conditionalFormats.add("containsText", { text: "approve", format: { fill: "#E2F0D9", font: { color: "#375623", bold: true } } });
data.getRange(`G2:G${rows.length + 1}`).conditionalFormats.add("containsText", { text: "reject", format: { fill: "#FCE4D6", font: { color: "#9C0006", bold: true } } });

profiles.getRange("A1:D1").values = [["Target Job Title", "Core Skills", "Optional Skills", "Synthetic Records"]];
profiles.getRange("A1:D1").format = { fill: "#4472C4", font: { bold: true, color: "#FFFFFF" } };
profiles.getRange(`A2:D${roles.length + 1}`).values = roles.map((role) => [role.title, role.core.join(" | "), role.optional.join(" | "), 30]);
profiles.tables.add(`A1:D${roles.length + 1}`, true, "RoleProfilesTable");
profiles.freezePanes.freezeRows(1);
profiles.getRange("A:A").format.columnWidth = 25;
profiles.getRange("B:C").format.columnWidth = 55;
profiles.getRange("D:D").format.columnWidth = 18;
profiles.getRange(`A2:D${roles.length + 1}`).format.wrapText = true;

const preview = await workbook.render({ sheetName: "Summary", range: "A1:F20", scale: 1.5, format: "png" });
await fs.writeFile(`${outputDir}/summary_preview.png`, new Uint8Array(await preview.arrayBuffer()));
const xlsx = await SpreadsheetFile.exportXlsx(workbook);
await xlsx.save(`${outputDir}/synthetic_resume_dataset.xlsx`);

const inspection = await workbook.inspect({ kind: "table", range: "Summary!A1:F20", include: "values,formulas", tableMaxRows: 20, tableMaxCols: 6, maxChars: 7000 });
const errors = await workbook.inspect({ kind: "match", searchTerm: "#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A", options: { useRegex: true, maxResults: 100 }, summary: "formula error scan", maxChars: 3000 });
console.log(JSON.stringify({ rows: rows.length, roles: roles.length, csv: `${outputDir}/synthetic_resumes.csv`, xlsx: `${outputDir}/synthetic_resume_dataset.xlsx` }));
console.log(inspection.ndjson);
console.log(errors.ndjson);
