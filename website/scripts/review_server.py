"""Local page for checking the text version of questions. Not part of the site.

Usage (from the website folder):
    scripts/.venv/bin/python scripts/review_server.py
    then open http://127.0.0.1:4320/?paper=2000

Shows questions that are not reviewed yet: the original crop on the left and
the text version on the right, the way the site will show it.

Keys:
    A           approve the question (all its parts)
    I           turn the selected part into an image of that line
    X           keep the whole question as the original image
    Up / Down   select a part
    J / K       next / previous question

Decisions are saved straight into data/text/<id>.json.
"""

from __future__ import annotations

import json
import mimetypes
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pymupdf

import crop_paper as cp
import extract_text as et
from parsers.base import PageRaster

ROOT = cp.ROOT
PUBLIC = ROOT / "public"
KATEX = ROOT / "node_modules" / "katex" / "dist"
PORT = 4320


def text_file(paper_id: str) -> Path:
    return et.TEXT_DIR / f"{paper_id}.json"


def load(paper_id: str) -> dict:
    return json.loads(text_file(paper_id).read_text(encoding="utf-8"))


def save(paper_id: str, data: dict):
    cp.write_json(text_file(paper_id), data)


def open_pdf(paper_id: str) -> pymupdf.Document:
    source = cp.load_json(cp.SCRIPTS / "sources.json", {})[paper_id]
    path = cp.SOURCE_DIR / source["pdf"]
    if paper_id in cp.load_json(cp.SCRIPTS / "watermarks.json", {}):
        path = cp.CLEAN_DIR / f"{paper_id}.pdf"
    parser = cp.PARSERS.get(source["parser"])
    # scanned papers: part boxes are on the upright copy of each page
    return cp.open_paper(path, parser, source) if parser else pymupdf.open(path)


def all_parts(question: dict):
    for part in question.get("stem", []):
        yield part
    for option in question.get("options") or []:
        yield from option


def find_part(question: dict, where: list):
    if where[0] == "stem":
        return question["stem"], where[1]
    return question["options"][where[1]], where[2]


def approve(question: dict):
    for part in all_parts(question):
        part["r"] = True
    if question.get("figure"):
        question["figure"]["r"] = True
    question["reviewed"] = True


def to_image(paper_id: str, number: str, question: dict, where: list):
    parts, index = find_part(question, where)
    part = parts[index]
    page, x0, y0, x1, y1 = part["box"]
    box = pymupdf.Rect(x0, y0, x1, y1)
    doc = open_pdf(paper_id)
    writer = et.PartWriter(PageRaster(doc, et.SCALE), paper_id, int(number))
    name = f"m{'-'.join(str(w) for w in where)}"
    src, w, h = writer.crop(page, box, name, transparent=True)
    size = question.get("size", 10)
    parts[index] = {
        "t": "img",
        "src": src,
        "w": w,
        "h": h,
        "em": round(box.height / size, 3),
        "drop": 0.28,
        "r": True,
        "why": ["turned into an image in review"],
        "box": part["box"],
    }
    question["manual"] = True
    question["status"] = "figure" if question.get("figure") else "inline"


PAGE = """<!doctype html>
<meta charset="utf-8">
<title>Review text</title>
<link rel="stylesheet" href="/katex/katex.min.css">
<script src="/katex/katex.min.js"></script>
<style>
  body { margin: 0; font: 14px system-ui, sans-serif; color: #0f172a; background: #f1f5f9; }
  header { padding: 10px 16px; background: #fff; border-bottom: 1px solid #e2e8f0; display: flex; gap: 16px; align-items: center; }
  header b { font-size: 15px; }
  .keys { color: #64748b; }
  main { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; padding: 16px; }
  .panel { background: #fff; border: 1px solid #e2e8f0; border-radius: 12px; padding: 16px; }
  .panel h2 { font-size: 12px; text-transform: uppercase; color: #94a3b8; margin: 0 0 12px; letter-spacing: .5px; }
  .crop img { max-width: 100%; }
  .stem { font-size: 15px; line-height: 1.75; }
  .part { border-radius: 4px; padding: 1px 2px; }
  .part.sel { outline: 2px solid #1a6ef5; background: #e8f0fe; }
  .part.todo { background: #fff7ed; }
  .option { display: flex; gap: 10px; border: 1px solid #e2e8f0; border-radius: 10px; padding: 10px 14px; margin-top: 8px; font-size: 14px; line-height: 1.5; }
  .option .label { width: 26px; height: 26px; border: 1.5px solid #cbd5e1; border-radius: 6px; display: flex; align-items: center; justify-content: center; font-weight: 700; color: #64748b; flex-shrink: 0; }
  .figure { margin-top: 12px; display: inline-block; padding: 6px; background: #fff; border: 1px solid #e2e8f0; border-radius: 8px; }
  .why { color: #64748b; font-size: 12px; margin-top: 12px; }
  .empty { padding: 40px; text-align: center; color: #64748b; }
</style>
<header><b id="title"></b><span id="count"></span>
<span class="keys">A approve · I part to image · X keep original image · ↑↓ part · J/K question</span></header>
<main id="main"></main>
<script>
const paper = new URLSearchParams(location.search).get("paper") || "2000"
let data, list = [], at = 0, sel = 0

function escapeHtml(s) { return s.replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c])) }
function render(v) {
  let html = "", plain = "", italic = false
  const flush = () => { html += escapeHtml(plain); plain = "" }
  for (let i = 0; i < v.length; i++) {
    const c = v[i]
    if (c === "\\\\" && (v[i+1] === "$" || v[i+1] === "*")) { plain += v[++i]; continue }
    if (c === "*") { flush(); html += italic ? "</em>" : "<em>"; italic = !italic; continue }
    if (c === "$") {
      const end = v.indexOf("$", i + 1); flush()
      try { html += katex.renderToString(v.slice(i + 1, end), {throwOnError: true}) }
      catch (e) { html += '<b style="color:red">[formula error]</b>' }
      i = end; continue
    }
    plain += c
  }
  flush(); if (italic) html += "</em>"
  return html
}
function partHtml(p, key) {
  const cls = "part" + (key === sel ? " sel" : "") + (p.r ? "" : " todo")
  if (p.t === "table") return `<span class="${cls}" style="display:block"><table style="border-collapse:collapse;margin:6px 0">${p.rows.map((row, i) => `<tr>${row.map(c => `<td style="border:1px solid #cbd5e1;padding:3px 8px;${p.header && i === 0 ? "font-weight:600" : ""}">${render(c)}</td>`).join("")}</tr>`).join("")}</table></span>`
  if (p.t === "img") return `<span class="${cls}"${p.block ? ' style="display:block"' : ""}><img src="${p.src}" style="height:${p.em * 1.18}em;vertical-align:-${p.drop * 1.18}em"></span>`
  return `<span class="${cls}">${render(p.v)}</span>`
}
function keys(q) {
  const out = []
  q.stem.forEach((p, i) => out.push(["stem", i]))
  ;(q.options || []).forEach((o, n) => o.forEach((p, i) => out.push(["options", n, i])))
  return out
}
function show() {
  const main = document.getElementById("main")
  document.getElementById("title").textContent = "Paper " + paper
  document.getElementById("count").textContent = list.length ? `${at + 1} of ${list.length} to review` : ""
  if (!list.length) { main.innerHTML = '<div class="empty">Nothing left to review.</div>'; return }
  const number = list[at], q = data.questions[number]
  let k = 0
  const stem = q.stem.map(p => partHtml(p, k++)).join(" ")
  const fig = q.figure ? `<div class="figure"><img src="${q.figure.src}" style="width:${q.figure.w / 3 / q.size * 1.18}em; font-size:15px"></div>` : ""
  const labels = data.labels || ["1","2","3","4"]
  const opts = (q.options || []).map((o, n) => `<div class="option"><span class="label">${labels[n]}</span><span>${o.map(p => partHtml(p, k++)).join(" ")}</span></div>`).join("")
  const why = [...new Set([...q.stem, ...(q.options || []).flat()].flatMap(p => p.r ? [] : p.why || []))]
  main.innerHTML = `<div class="panel crop"><h2>Original · Q${number}</h2><img src="/papers/${paper}/q${number}.webp"></div>
    <div class="panel"><h2>Text version</h2><div class="stem">${stem}</div>${fig}${opts}
    <div class="why">Needs a look because: ${why.join(", ") || "figure"}</div></div>`
}
async function post(path, body) {
  const r = await fetch(path, {method: "POST", body: JSON.stringify(body)})
  return r.json()
}
async function load() {
  data = await (await fetch("/api/text/" + paper)).json()
  list = Object.keys(data.questions).filter(n => data.questions[n].status !== "image" && !data.questions[n].reviewed)
    .sort((a, b) => a - b)
  at = Math.min(at, Math.max(0, list.length - 1)); show()
}
document.addEventListener("keydown", async e => {
  if (!list.length) return
  const number = list[at], q = data.questions[number], all = keys(q)
  if (e.key === "j" || e.key === "ArrowRight") { at = Math.min(list.length - 1, at + 1); sel = 0; show() }
  else if (e.key === "k" || e.key === "ArrowLeft") { at = Math.max(0, at - 1); sel = 0; show() }
  else if (e.key === "ArrowDown") { e.preventDefault(); sel = Math.min(all.length - 1, sel + 1); show() }
  else if (e.key === "ArrowUp") { e.preventDefault(); sel = Math.max(0, sel - 1); show() }
  else if (e.key === "a") { data.questions[number] = await post("/api/approve", {paper, number}); sel = 0; await load() }
  else if (e.key === "i") { data.questions[number] = await post("/api/to-image", {paper, number, where: all[sel]}); show() }
  else if (e.key === "x") { await post("/api/full-image", {paper, number}); sel = 0; await load() }
})
load()
</script>
"""


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, body: bytes, kind: str, status: int = 200):
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def send_file(self, path: Path):
        if not path.is_file():
            return self.send(b"not found", "text/plain", 404)
        kind = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        self.send(path.read_bytes(), kind)

    def do_GET(self):
        url = urlparse(self.path)
        if url.path == "/":
            return self.send(PAGE.encode("utf-8"), "text/html; charset=utf-8")
        if url.path.startswith("/api/text/"):
            paper_id = url.path.rsplit("/", 1)[1]
            data = load(paper_id)
            source = cp.load_json(cp.SCRIPTS / "sources.json", {}).get(paper_id, {})
            data["labels"] = source.get("option_labels", cp.DEFAULT_LABELS)
            return self.send(json.dumps(data).encode(), "application/json")
        if url.path.startswith("/katex/"):
            return self.send_file(KATEX / url.path[len("/katex/"):])
        if url.path.startswith("/papers/"):
            return self.send_file(PUBLIC / url.path.lstrip("/"))
        self.send(b"not found", "text/plain", 404)

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(length) or b"{}")
        paper_id, number = body["paper"], str(body["number"])
        data = load(paper_id)
        question = data["questions"][number]
        if self.path == "/api/approve":
            approve(question)
        elif self.path == "/api/to-image":
            to_image(paper_id, number, question, body["where"])
        elif self.path == "/api/full-image":
            question["status"] = "image"
            question["manual"] = True
            question["reviewed"] = False
        else:
            return self.send(b"not found", "text/plain", 404)
        save(paper_id, data)
        self.send(json.dumps(question).encode(), "application/json")


def main() -> int:
    pymupdf.TOOLS.mupdf_display_errors(False)
    server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    print(f"Review page: http://127.0.0.1:{PORT}/?paper=2000")
    server.serve_forever()
    return 0


if __name__ == "__main__":
    sys.exit(main())
