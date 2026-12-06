// Build report/SentraAI_Presentation_Script.docx from report/SentraAI_Presentation_Script.md.
// Usage: node report/build_script_docx.js   (needs the `docx` npm package)
const fs = require("fs");
const path = require("path");
const {
  Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell, WidthType, ShadingType,
  AlignmentType, BorderStyle, LevelFormat, HeadingLevel, Footer, PageNumber,
} = require("docx");

const SRC = path.join(__dirname, "SentraAI_Presentation_Script.md");
const OUT = path.join(__dirname, "SentraAI_Presentation_Script.docx");
const FONT = "Calibri";
const ACCENT = "8C1D18";      // matches the slides' red
const SPOKEN = "1F2937";

// inline markdown: **bold**, *italic*, `code`, [text](url)
function runs(text, base = {}) {
  text = text.replace(/\[([^\]]+)\]\([^)]+\)/g, "$1");
  const out = [];
  const re = /(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)/g;
  let last = 0, m;
  while ((m = re.exec(text))) {
    if (m.index > last) out.push(new TextRun({ text: text.slice(last, m.index), ...base }));
    const t = m[0];
    if (t.startsWith("**")) out.push(new TextRun({ text: t.slice(2, -2), ...base, bold: true }));
    else if (t.startsWith("`")) out.push(new TextRun({ text: t.slice(1, -1), ...base, font: "Consolas", size: (base.size || 22) - 2 }));
    else out.push(new TextRun({ text: t.slice(1, -1), ...base, italics: true }));
    last = m.index + t.length;
  }
  if (last < text.length) out.push(new TextRun({ text: text.slice(last), ...base }));
  return out;
}

const spokenBase = { size: 24, color: SPOKEN };
const quoteBorder = { left: { style: BorderStyle.SINGLE, size: 18, color: ACCENT, space: 10 } };

function para(text, { spoken = false, indent = 0, bullet = null, level = 0, after = 100 } = {}) {
  const opts = {
    children: runs(text, spoken ? spokenBase : {}),
    spacing: { after, line: spoken ? 300 : 264 },
  };
  if (bullet) opts.numbering = { reference: bullet, level };
  if (spoken) {
    opts.border = quoteBorder;
    opts.indent = { left: 360 + indent };
    if (bullet) opts.indent = { left: 360 + indent + 360 * (level + 1), hanging: 280 };
  } else if (indent && !bullet) {
    opts.indent = { left: indent };
  }
  return new Paragraph(opts);
}

function table(rows) {
  const widths = [3100, 1500, 3160, 1600];   // sums to 9360 (6.5")
  const mk = (cells, header) => new TableRow({
    tableHeader: header,
    children: cells.map((c, i) => new TableCell({
      width: { size: widths[i], type: WidthType.DXA },
      shading: header ? { type: ShadingType.CLEAR, fill: ACCENT, color: "auto" } : undefined,
      margins: { top: 60, bottom: 60, left: 100, right: 100 },
      children: [new Paragraph({ children: runs(c, header ? { bold: true, color: "FFFFFF" } : {}) })],
    })),
  });
  return new Table({
    width: { size: 9360, type: WidthType.DXA },
    columnWidths: widths,
    rows: rows.map((r, i) => mk(r, i === 0)),
  });
}

const lines = fs.readFileSync(SRC, "utf8").split(/\r?\n/);
const body = [];
let tableRows = null;
let numberedList = 0;   // a fresh numbering instance per list so each restarts at 1
const numberingConfigs = [];
let currentNum = null;

function newNumbered() {
  const ref = `num${numberedList++}`;
  numberingConfigs.push({
    reference: ref,
    levels: [{ level: 0, format: LevelFormat.DECIMAL, text: "%1.", alignment: AlignmentType.LEFT,
      style: { paragraph: { indent: { left: 720, hanging: 360 } } } }],
  });
  return ref;
}

for (let i = 0; i < lines.length; i++) {
  let line = lines[i];
  if (line.startsWith("|")) {
    const cells = line.split("|").slice(1, -1).map((c) => c.trim());
    if (cells.every((c) => /^-+$/.test(c))) continue;
    (tableRows = tableRows || []).push(cells);
    continue;
  }
  if (tableRows) { body.push(table(tableRows)); body.push(new Paragraph({ children: [], spacing: { after: 60 } })); tableRows = null; }
  if (!line.trim()) continue;

  if (line.startsWith("# ")) {
    body.push(new Paragraph({ heading: HeadingLevel.TITLE, children: runs(line.slice(2)) }));
    continue;
  }
  if (line.startsWith("## ")) {
    const m = line.slice(3).match(/^(.*?)\s*\(([^)]*)\)\s*$/);
    const kids = runs(m ? m[1] : line.slice(3));
    if (m) kids.push(new TextRun({ text: `   ${m[2]}`, size: 22, bold: false, color: "6B7280" }));
    body.push(new Paragraph({ heading: HeadingLevel.HEADING_1, children: kids,
      pageBreakBefore: /^Likely questions/.test(line.slice(3)) }));
    currentNum = null;
    continue;
  }
  if (line.trim() === "---") continue;

  // block quote (spoken text), possibly indented inside a list
  const q = line.match(/^(\s*)>\s?(.*)$/);
  if (q) {
    const ind = q[1].length ? 720 : 0;
    const t = q[2];
    if (!t.trim()) continue;
    const b = t.match(/^- (.*)$/);
    const n = t.match(/^\d+\. (.*)$/);
    if (b) body.push(para(b[1], { spoken: true, indent: ind, bullet: "bullets" }));
    else if (n) { currentNum = currentNum || newNumbered(); body.push(para(n[1], { spoken: true, indent: ind, bullet: currentNum })); }
    else { if (!ind) currentNum = null; body.push(para(t, { spoken: true, indent: ind, after: 140 })); }
    continue;
  }
  const b = line.match(/^(\s*)- (.*)$/);
  if (b) { body.push(para(b[2], { bullet: "bullets", level: b[1].length >= 2 ? 1 : 0, after: 60 })); continue; }
  const n = line.match(/^(\s*)\d+\. (.*)$/);
  if (n) {
    if (n[1].length >= 2) { body.push(para(n[2], { bullet: "bullets", level: 1, after: 60 })); continue; }
    currentNum = currentNum || newNumbered();
    body.push(para(n[2], { bullet: currentNum, after: 60 }));
    continue;
  }
  if (/^\s{2,}\S/.test(line)) { body.push(para(line.trim(), { indent: 720, after: 80 })); continue; }
  currentNum = null;
  body.push(para(line));
}
if (tableRows) body.push(table(tableRows));

const doc = new Document({
  creator: "SentraAI team",
  title: "SentraAI 10-minute presentation script",
  styles: {
    default: { document: { run: { font: FONT, size: 22 } } },
    paragraphStyles: [
      { id: "Title", name: "Title", basedOn: "Normal", run: { font: FONT, size: 40, bold: true, color: ACCENT },
        paragraph: { spacing: { before: 0, after: 200 }, keepNext: true } },
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: FONT, size: 28, bold: true, color: ACCENT },
        paragraph: { spacing: { before: 280, after: 120 }, keepNext: true, outlineLevel: 0,
          border: { bottom: { style: BorderStyle.SINGLE, size: 4, color: "D1D5DB", space: 2 } } } },
    ],
  },
  numbering: {
    config: [
      { reference: "bullets", levels: [
        { level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT,
          style: { paragraph: { indent: { left: 720, hanging: 360 } } } },
        { level: 1, format: LevelFormat.BULLET, text: "–", alignment: AlignmentType.LEFT,
          style: { paragraph: { indent: { left: 1440, hanging: 360 } } } },
      ] },
      ...numberingConfigs,
    ],
  },
  sections: [{
    properties: { page: { size: { width: 12240, height: 15840 }, margin: { top: 1080, bottom: 1080, left: 1440, right: 1440 } } },
    footers: { default: new Footer({ children: [new Paragraph({ alignment: AlignmentType.CENTER,
      children: [new TextRun({ text: "SentraAI presentation script  ·  page ", size: 18, color: "6B7280" }),
        new TextRun({ children: [PageNumber.CURRENT], size: 18, color: "6B7280" })] })] }) },
    children: body,
  }],
});

Packer.toBuffer(doc).then((buf) => { fs.writeFileSync(OUT, buf); console.log("wrote", path.relative(process.cwd(), OUT)); });
