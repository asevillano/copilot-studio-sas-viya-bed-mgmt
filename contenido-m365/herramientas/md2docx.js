// Convierte un subconjunto de Markdown en .docx profesional (A4) con docx-js.
// Uso:  node md2docx.js entrada.md salida.docx
//       node md2docx.js --dir carpeta_md carpeta_docx
// Soporta: # ## ###, párrafos, - viñetas, 1. numeradas, tablas |..|, **negrita**, *cursiva*, `código`,
// bloques ``` de código, <!-- pagebreak --> y una primera línea opcional <!-- header: texto de cabecera -->.
const fs = require("fs");
const path = require("path");
let docx;
try { docx = require("docx"); } catch {
  const root = require("child_process").execSync("npm root -g").toString().trim();
  docx = require(path.join(root, "docx"));
}
const { Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell, Header, Footer,
  AlignmentType, LevelFormat, HeadingLevel, BorderStyle, WidthType, ShadingType, PageNumber, PageBreak } = docx;

const PAGE_W = 11906, PAGE_H = 16838, MARGIN = 1300, USABLE = PAGE_W - 2 * MARGIN;
const DEFAULT_HEADER = "Documento sintético · Demo · No contiene datos reales";

function runs(text, base = {}) {
  const out = [];
  const re = /(\*\*[^*]+\*\*|`[^`]+`|\*[^*]+\*)/g;
  let last = 0, m;
  while ((m = re.exec(text))) {
    if (m.index > last) out.push(new TextRun({ text: text.slice(last, m.index), ...base }));
    const t = m[0];
    if (t.startsWith("**")) out.push(new TextRun({ text: t.slice(2, -2), bold: true, ...base }));
    else if (t.startsWith("`")) out.push(new TextRun({ text: t.slice(1, -1), ...base, font: "Consolas", color: base.color || "8B1A1A" }));
    else out.push(new TextRun({ text: t.slice(1, -1), italics: true, ...base }));
    last = m.index + t.length;
  }
  if (last < text.length) out.push(new TextRun({ text: text.slice(last), ...base }));
  return out.length ? out : [new TextRun({ text: "", ...base })];
}

function codeBlock(lines) {
  return lines.map((l, i) => new Paragraph({
    keepNext: i < lines.length - 1,
    keepLines: true,
    shading: { fill: "F2F2F2", type: ShadingType.CLEAR },
    spacing: { before: i === 0 ? 120 : 0, after: i === lines.length - 1 ? 160 : 0 },
    indent: { left: 200, right: 200 },
    children: [new TextRun({ text: l.replace(/^ +/, s => "\u00A0".repeat(s.length)) || "\u00A0", font: "Consolas", size: 17 })]
  }));
}

function table(lines) {
  const rows = lines.filter(l => !/^\|\s*:?-{2,}/.test(l))
    .map(l => l.trim().replace(/^\|/, "").replace(/\|$/, "").split("|").map(c => c.trim()));
  const n = Math.max(...rows.map(r => r.length));
  const w = Math.floor(USABLE / n);
  const b = { style: BorderStyle.SINGLE, size: 4, color: "BFBFBF" };
  const borders = { top: b, bottom: b, left: b, right: b };
  return new Table({
    columnWidths: Array(n).fill(w),
    margins: { top: 60, bottom: 60, left: 100, right: 100 },
    rows: rows.map((r, i) => new TableRow({
      tableHeader: i === 0,
      children: Array.from({ length: n }, (_, j) => new TableCell({
        borders, width: { size: w, type: WidthType.DXA },
        shading: i === 0 ? { fill: "1F3864", type: ShadingType.CLEAR } : (i % 2 === 0 ? { fill: "F2F5FA", type: ShadingType.CLEAR } : undefined),
        children: [new Paragraph({ children: runs(r[j] ?? "", i === 0 ? { bold: true, color: "FFFFFF", size: 18 } : { size: 18 }) })]
      }))
    }))
  });
}

function convert(src, dst) {
  let lines = fs.readFileSync(src, "utf8").replace(/\r/g, "").split("\n");
  let headerText = DEFAULT_HEADER;
  const hm = lines[0] && lines[0].match(/^<!--\s*header:\s*(.+?)\s*-->/);
  if (hm) { headerText = hm[1]; lines = lines.slice(1); }
  const children = [];
  const numberingConfig = [{ reference: "bullets", levels: [{ level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 720, hanging: 360 } } } }] }];
  let listId = 0, inNumbered = false, para = [];
  const flush = () => { if (para.length) { children.push(new Paragraph({ spacing: { after: 120 }, children: runs(para.join(" ")) })); para = []; } };
  for (let i = 0; i < lines.length; i++) {
    const l = lines[i];
    if (/^\s*```/.test(l)) {
      flush(); const block = [];
      i++;
      while (i < lines.length && !/^\s*```/.test(lines[i])) block.push(lines[i++]);
      children.push(...codeBlock(block)); continue;
    }
    if (/^\s*<!--\s*pagebreak\s*-->/.test(l)) { flush(); children.push(new Paragraph({ children: [new PageBreak()] })); continue; }
    if (/^\s*<!--/.test(l)) continue;
    if (l.trim().startsWith("|")) {
      flush(); const block = [];
      while (i < lines.length && lines[i].trim().startsWith("|")) block.push(lines[i++]);
      i--; children.push(table(block)); children.push(new Paragraph({ children: [] })); continue;
    }
    let m;
    if ((m = l.match(/^(#{1,3})\s+(.*)/))) {
      flush(); inNumbered = false;
      const lvl = [HeadingLevel.TITLE, HeadingLevel.HEADING_1, HeadingLevel.HEADING_2][m[1].length - 1];
      children.push(new Paragraph({ heading: lvl, children: [new TextRun(m[2])] })); continue;
    }
    if ((m = l.match(/^\s*[-*]\s+(.*)/))) { flush(); inNumbered = false; children.push(new Paragraph({ numbering: { reference: "bullets", level: 0 }, children: runs(m[1]) })); continue; }
    if ((m = l.match(/^\s*\d+[.)]\s+(.*)/))) {
      flush();
      if (!inNumbered) {
        listId++; inNumbered = true;
        numberingConfig.push({ reference: `num${listId}`, levels: [{ level: 0, format: LevelFormat.DECIMAL, text: "%1.", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 720, hanging: 360 } } } }] });
      }
      children.push(new Paragraph({ numbering: { reference: `num${listId}`, level: 0 }, children: runs(m[1]) })); continue;
    }
    if (!l.trim()) { flush(); continue; }
    inNumbered = false; para.push(l.trim());
  }
  flush();
  const doc = new Document({
    creator: "Demo de gestión de camas (datos sintéticos)",
    styles: {
      default: { document: { run: { font: "Arial", size: 20 } } },
      paragraphStyles: [
        { id: "Title", name: "Title", basedOn: "Normal", run: { size: 36, bold: true, color: "1F3864", font: "Arial" }, paragraph: { spacing: { after: 240 } } },
        { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true, run: { size: 28, bold: true, color: "1F3864", font: "Arial" }, paragraph: { spacing: { before: 240, after: 120 }, outlineLevel: 0, keepNext: true, keepLines: true } },
        { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true, run: { size: 24, bold: true, color: "2E5597", font: "Arial" }, paragraph: { spacing: { before: 180, after: 100 }, outlineLevel: 1, keepNext: true, keepLines: true } }
      ]
    },
    numbering: { config: numberingConfig },
    sections: [{
      properties: { page: { size: { width: PAGE_W, height: PAGE_H }, margin: { top: MARGIN, right: MARGIN, bottom: MARGIN, left: MARGIN } } },
      headers: { default: new Header({ children: [new Paragraph({ alignment: AlignmentType.RIGHT, children: [new TextRun({ text: headerText, size: 16, color: "7F7F7F" })] })] }) },
      footers: { default: new Footer({ children: [new Paragraph({ alignment: AlignmentType.CENTER, children: [new TextRun({ text: "Página ", size: 16, color: "7F7F7F" }), new TextRun({ children: [PageNumber.CURRENT], size: 16, color: "7F7F7F" }), new TextRun({ text: " de ", size: 16, color: "7F7F7F" }), new TextRun({ children: [PageNumber.TOTAL_PAGES], size: 16, color: "7F7F7F" })] })] }) },
      children
    }]
  });
  fs.mkdirSync(path.dirname(dst), { recursive: true });
  return Packer.toBuffer(doc).then(buf => fs.writeFileSync(dst, buf));
}

(async () => {
  const a = process.argv.slice(2);
  if (a[0] === "--dir") {
    for (const f of fs.readdirSync(a[1]).filter(f => f.endsWith(".md"))) {
      await convert(path.join(a[1], f), path.join(a[2], f.replace(/\.md$/, ".docx")));
      console.log("docx:", f);
    }
  } else if (a.length === 2) { await convert(a[0], a[1]); console.log("docx:", a[1]); }
  else { console.error("Uso: node md2docx.js in.md out.docx | --dir srcDir outDir"); process.exit(1); }
})();
