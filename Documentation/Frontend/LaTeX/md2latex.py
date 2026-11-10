#!/usr/bin/env python3
# fichier: Documentation/Frontend/LaTeX/md2latex.py
# Génère les chapitres LaTeX et les figures TikZ à partir des sources Markdown.
# Usage : python3 md2latex.py frontend | system   (depuis n'importe quel dossier)
import math
import os
import re
import sys

LATEX_HERE = os.path.dirname(os.path.abspath(__file__))
DOC_ROOT = os.path.abspath(os.path.join(LATEX_HERE, "..", ".."))

PROJECTS = {
    "backend": {
        "md_dir": os.path.join(DOC_ROOT, "Backend", "Markdown"),
        "out_dir": os.path.join(DOC_ROOT, "Backend", "LaTeX"),
        "sources": [
            ("01-Introduction.md", "01-introduction", "be-01"),
            ("02-Architecture.md", "02-architecture", "be-02"),
            ("03-Data-Model.md", "03-data-model", "be-03"),
            ("04-Authentication.md", "04-authentication", "be-04"),
            ("05-Document-Ingestion.md", "05-document-ingestion", "be-05"),
            ("06-RAG-Pipeline.md", "06-rag-pipeline", "be-06"),
            ("07-REST-API.md", "07-rest-api", "be-07"),
            ("08-Installation.md", "08-installation", "be-08"),
        ],
    },
    "frontend": {
        "md_dir": os.path.join(DOC_ROOT, "Frontend", "Markdown"),
        "out_dir": os.path.join(DOC_ROOT, "Frontend", "LaTeX"),
        "sources": [
            ("01-Introduction.md", "01-introduction", "fe-01"),
            ("02-Architecture.md", "02-architecture", "fe-02"),
            ("03-Project-Structure.md", "03-project-structure", "fe-03"),
            ("04-Pages-and-Components.md", "04-pages-and-components", "fe-04"),
            ("05-State-and-Data-Management.md", "05-state-and-data-management", "fe-05"),
            ("06-Backend-Integration.md", "06-backend-integration", "fe-06"),
            ("07-Installation.md", "07-installation", "fe-07"),
        ],
    },
    "system": {
        "md_dir": os.path.join(DOC_ROOT, "System"),
        "out_dir": os.path.join(DOC_ROOT, "System", "LaTeX"),
        "sources": [
            ("System-Architecture.md", "01-system-architecture", "sys-01"),
            ("Workflow.md", "02-workflow", "sys-02"),
        ],
    },
}

LANG_ENV = {
    "python": "pycode", "py": "pycode", "bash": "bashcode", "sh": "bashcode",
    "sql": "sqlcode", "json": "jsoncode", "http": "httpcode", "dotenv": "dotenvcode",
}

UNICODE_TEX = {
    "→": r"$\rightarrow$", "←": r"$\leftarrow$", "≥": r"$\geq$", "≤": r"$\leq$",
    "…": r"\ldots{}", "’": "'", "✓": "OK", "×": r"$\times$",
}

BOX_CHARS = {"├──": "|--", "└──": "`--", "│": "|", "─": "-", "…": "..."}


def esc(s):
    s = s.replace("\\", "\x00")
    for ch, rep in [("&", r"\&"), ("%", r"\%"), ("$", r"\$"), ("#", r"\#"),
                    ("_", r"\_"), ("{", r"\{"), ("}", r"\}"),
                    ("~", r"\textasciitilde{}"), ("^", r"\textasciicircum{}")]:
        s = s.replace(ch, rep)
    s = s.replace("\x00", r"\textbackslash{}")
    for k, v in UNICODE_TEX.items():
        s = s.replace(k, v)
    return s


def esc_tt(s):
    s = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "\x01", s)
    s = s.replace("_", "_\x01").replace("\\", "\x00")
    for ch, rep in [("&", r"\&"), ("%", r"\%"), ("$", r"\$"), ("#", r"\#"),
                    ("_", r"\_"), ("{", r"\{"), ("}", r"\}"), ("~", r"\textasciitilde{}"),
                    ("^", r"\textasciicircum{}")]:
        s = s.replace(ch, rep)
    s = s.replace("/", r"/\allowbreak{}").replace(".", r".\allowbreak{}")
    s = s.replace("\x01", r"\allowbreak{}")
    s = s.replace("\x00", r"\textbackslash{}")
    return s


def inline(text):
    out, bold = [], False
    for i, part in enumerate(re.split(r"(`[^`]+`|\*\*)", text)):
        if part == "**":
            out.append("}" if bold else "\\textbf{")
            bold = not bold
        elif part.startswith("`") and part.endswith("`") and len(part) > 1:
            out.append(r"\texttt{" + esc_tt(part[1:-1]) + "}")
        else:
            t = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", part)
            out.append(esc(t).replace("<br/>", " "))
    if bold:
        out.append("}")
    return "".join(out)


def strip_num(title):
    return re.sub(r"^\d+(\.\d+)*\.?\s+", "", title).strip()


def clean_code(line):
    for k, v in BOX_CHARS.items():
        line = line.replace(k, v)
    return line


def code_block(lang, body):
    env = LANG_ENV.get(lang, "textcode")
    text = "\n".join(clean_code(x) for x in body)
    return "\\begin{%s}\n%s\n\\end{%s}\n" % (env, text, env)


def split_row(line):
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    return [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", s)]


def table(header, rows, caption=""):
    n = len(header)
    weights = []
    for c in range(n):
        longest = max([len(re.sub(r"[`*\[\]()]", "", r[c])) if c < len(r) else 0
                       for r in [header] + rows] + [6])
        weights.append(min(max(longest, 8), 60) ** 0.9)
    total = sum(weights)
    spec = "".join("P{%.3f\\linewidth}" % (0.93 * w / total) for w in weights)
    lines = ["\\begin{longtable}{@{}%s@{}}" % spec,
             "\\caption{Tableau : %s}\\\\" % esc(caption or "Tableau"), "\\toprule"]
    lines.append(" & ".join("\\textbf{%s}" % inline(h) for h in header) + " \\\\")
    lines.append("\\midrule")
    lines.append("\\endhead")
    for r in rows:
        cells = (r + [""] * n)[:n]
        lines.append(" & ".join(inline(c) for c in cells) + " \\\\")
    lines.append("\\bottomrule")
    lines.append("\\end{longtable}")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------- Mermaid -> TikZ

def wrap(text, width):
    lines, cur = [], ""
    for word in text.split(" "):
        if cur and len(cur) + len(word) + 1 > width:
            lines.append(cur)
            cur = word
        else:
            cur = (cur + " " + word).strip()
    if cur:
        lines.append(cur)
    return lines or [""]


def label_lines(text, width):
    parts = text.replace("<br/>", "\n").replace("<br>", "\n").split("\n")
    lines = []
    for p in parts:
        lines.extend(wrap(p.strip(), width))
    return lines


def tex_label(lines):
    return " \\\\ ".join(re.sub(r"(?<=[a-z])(?=[A-Z])", r"\\-", esc(x)).replace("/", "/\\allowbreak{}") for x in lines)


DEF_RE = re.compile(
    r'(\w+)(?:\[\("(.*?)"\)\]|\(\["(.*?)"\]\)|\["(.*?)"\]|\{"(.*?)"\}|\[(.*?)\]|\{(.*?)\}|\("(.*?)"\))')
EDGE_RE = re.compile(
    r'^\s*(\w+|\[\*\])\s*(-\.[^>]*?\.->|-\.->|--\s*"[^"]*"\s*-->|--[^>"-][^>]*?-->|-->|---)'
    r'\s*(\w+|\[\*\])\s*(?::\s*(.*))?$')


ARROW_SPLIT = re.compile(r'(-\.[^>]*?\.->|-\.->|--\s*"[^"]*"\s*-->|--[^>"-][^>]*?-->|-->|---)')


def expand_lines(lines):
    for line in lines:
        m = ARROW_SPLIT.search(line)
        if m and "&" in line:
            left, arrow, right = line[:m.start()], m.group(1), line[m.end():]
            label = ""
            if ":" in right:
                right, label = right.split(":", 1)
                label = " : " + label.strip()
            for a in left.split("&"):
                for b in right.split("&"):
                    yield "%s %s %s%s" % (a.strip(), arrow, b.strip(), label)
        else:
            yield line


def parse_flow(lines):
    direction = "TB"
    nodes, order, edges = {}, [], []
    star = [0]

    def add(nid, label=None, diamond=False):
        if nid not in nodes:
            nodes[nid] = {"label": label or nid, "diamond": diamond}
            order.append(nid)
        elif label:
            nodes[nid]["label"] = label
            nodes[nid]["diamond"] = nodes[nid]["diamond"] or diamond

    for raw in expand_lines(lines):
        s = raw.strip()
        if not s or s.startswith("%%"):
            continue
        if re.match(r"^(flowchart|graph|stateDiagram)", s):
            m = re.search(r"\b(TB|TD|BT|LR|RL)\b", s)
            if m:
                direction = m.group(1)
            continue
        if re.match(r"^(subgraph|end|direction)\b", s):
            continue
        for m in DEF_RE.finditer(s):
            groups = m.groups()
            label = next((g for g in groups[1:] if g is not None), None)
            diamond = groups[4] is not None or groups[6] is not None
            add(m.group(1), label, diamond)
        stripped = DEF_RE.sub(lambda m: m.group(1), s)
        e = EDGE_RE.match(stripped)
        if not e:
            continue
        src, arrow, dst, state_label = e.group(1), e.group(2), e.group(3), e.group(4)
        if src == "[*]":
            star[0] += 1
            src = "START%d" % star[0]
            add(src, " ", False)
            nodes[src]["start"] = True
        if dst == "[*]":
            star[0] += 1
            dst = "END%d" % star[0]
            add(dst, " ", False)
            nodes[dst]["start"] = True
        add(src)
        add(dst)
        dotted = arrow.startswith("-.")
        label = None
        if dotted:
            label = arrow[2:].rstrip(".->").strip().strip('"')
            label = re.sub(r"\.?->$", "", label).strip().strip('"').strip(".").strip()
        elif arrow.startswith("--") and arrow != "-->" and arrow != "---":
            label = re.sub(r"-->$", "", arrow[2:]).strip().strip('"').strip()
        if state_label:
            label = state_label.strip()
        edges.append((src, dst, label, dotted))
    return direction, nodes, order, edges


def layout_flow(direction, nodes, order, edges):
    adj = {i: [] for i in order}
    for a, b, _, _ in edges:
        if a != b:
            adj[a].append(b)
    state, back = {}, set()

    def dfs(u):
        state[u] = 1
        for v in adj[u]:
            if state.get(v) == 1:
                back.add((u, v))
            elif v not in state:
                dfs(v)
        state[u] = 2

    for u in order:
        if u not in state:
            dfs(u)
    layer = {i: 0 for i in order}
    for _ in range(len(order) + 2):
        changed = False
        for a, b, _, _ in edges:
            if a == b or (a, b) in back:
                continue
            if layer[b] < layer[a] + 1:
                layer[b] = layer[a] + 1
                changed = True
        if not changed:
            break
    sizes = {}
    for nid in order:
        lines = label_lines(nodes[nid]["label"], 24)
        w = max(len(x) for x in lines) * 0.17 + 0.6
        h = len(lines) * 0.42 + 0.35
        if nodes[nid]["diamond"]:
            w, h = max(w * 1.5, 3.0), max(h * 1.8, 1.4)
        sizes[nid] = (max(w, 2.0), h, lines)
    layers = {}
    for nid in order:
        layers.setdefault(layer[nid], []).append(nid)
    vertical = direction in ("TB", "TD", "BT")
    pos = {}
    gap = 0.7
    if vertical:
        ycur, acc = {}, 0.0
        for L in sorted(layers):
            hL = max(sizes[i][1] for i in layers[L])
            ycur[L] = -acc - hL / 2
            acc += hL + 0.7
        vgap = 0
        widest = 0
        for L in sorted(layers):
            ids = layers[L]
            total = sum(sizes[i][0] for i in ids) + gap * (len(ids) - 1)
            widest = max(widest, total)
            x = -total / 2
            for i in ids:
                w = sizes[i][0]
                y = ycur[L]
                pos[i] = (x + w / 2, y)
                x += w + gap
        width, height = widest, acc
    else:
        hgap = max(s[0] for s in sizes.values()) + 1.2
        tallest = 0
        for L in sorted(layers):
            ids = layers[L]
            total = sum(sizes[i][1] for i in ids) + 0.5 * (len(ids) - 1)
            tallest = max(tallest, total)
            y = total / 2
            for i in ids:
                h = sizes[i][1]
                x = L * hgap if direction != "RL" else -L * hgap
                pos[i] = (x, y - h / 2)
                y -= h + 0.5
        width, height = (max(layers) + 1) * hgap, tallest
    return pos, sizes, width, height


def tk(name):
    return "n" + "".join(c if c.isalnum() else "x%dx" % ord(c) for c in name)


def flow_to_tikz(text):
    direction, nodes, order, edges = parse_flow(text.split("\n"))
    pos, sizes, width, height = layout_flow(direction, nodes, order, edges)
    scale = min(1.0, 15.5 / max(width, 1), 24.0 / max(height, 1))
    out = [
        "\\scalebox{%.3f}{%%" % scale,
        "\\begin{tikzpicture}[",
        "  nd/.style={draw=primary, fill=accent, rounded corners=2pt, align=center, font=\\small, inner sep=3pt},",
        "  dm/.style={draw=primary, fill=white, diamond, align=center, font=\\footnotesize, inner sep=1pt},",
        "  st/.style={circle, fill=primary, inner sep=2.5pt},",
        "  arr/.style={->, >=stealth, draw=black!70, line width=0.5pt},",
        "  el/.style={font=\\tiny, fill=white, inner sep=1pt}]",
    ]
    for nid in order:
        x, y = pos[nid]
        n = nodes[nid]
        if n.get("start"):
            out.append("\\node[st] (%s) at (%.2f,%.2f) {};" % (tk(nid), x, y))
            continue
        _, _, lines = sizes[nid]
        style = "dm" if n["diamond"] else "nd"
        out.append("\\node[%s] (%s) at (%.2f,%.2f) {%s};" % (style, tk(nid), x, y, tex_label(lines)))
    for a, b, label, dotted in edges:
        if a == b:
            continue
        opts = "arr, dashed" if dotted else "arr"
        if label:
            out.append("\\draw[%s] (%s) -- node[el] {%s} (%s);" % (opts, tk(a), esc(label.replace("<br/>", " ")), tk(b)))
        else:
            out.append("\\draw[%s] (%s) -- (%s);" % (opts, tk(a), tk(b)))
    out.append("\\end{tikzpicture}}")
    return "\n".join(out) + "\n"


SEQ_MSG = re.compile(r"^\s*(\w+)\s*(-->>|->>|-->|->)\s*(\w+)\s*:\s*(.*)$")


def seq_to_tikz(text):
    parts, names, blocks = [], {}, []
    msgs = []
    for raw in text.split("\n"):
        s = raw.strip()
        if not s or s.startswith("sequenceDiagram") or s.startswith("autonumber"):
            continue
        m = re.match(r"^participant\s+(\w+)(?:\s+as\s+(.*))?$", s)
        if m:
            pid = m.group(1)
            names[pid] = m.group(2) or pid
            if pid not in parts:
                parts.append(pid)
            continue
        m = SEQ_MSG.match(s)
        if m:
            for pid in (m.group(1), m.group(3)):
                if pid not in parts:
                    parts.append(pid)
            msgs.append(("msg", m.group(1), m.group(2), m.group(3), m.group(4)))
            continue
        m = re.match(r"^(alt|else|loop|opt|par|and)\b\s*(.*)$", s)
        if m:
            msgs.append(("block", m.group(1), m.group(2)))
            continue
        if s == "end":
            msgs.append(("end",))
    n = len(parts)
    dx = 3.0 if n <= 5 else 2.55
    offset = 1.7
    xs = {p: offset + i * dx for i, p in enumerate(parts)}
    head_w = dx - 0.3
    head_lines = {p: label_lines(names.get(p, p), 12) for p in parts}
    head_h = max(len(head_lines[p]) for p in parts) * 0.36 + 0.3
    y = -head_h - 0.6
    out = []
    body = []
    for item in msgs:
        if item[0] == "msg":
            _, a, arrow, b, text_ = item
            if a == b:
                continue
            x1, x2 = xs[a], xs[b]
            span = abs(x2 - x1)
            w = max(span - 0.25, 1.9)
            lines = label_lines(text_, int(w * 5.8))
            y_label = y + 0.04
            body.append("\\node[ml, anchor=south, text width=%.2fcm] at (%.2f,%.2f) {%s};" % (
                w, (x1 + x2) / 2, y_label, tex_label(lines)))
            style = "mr" if arrow.endswith(">>") and arrow.startswith("--") else "ma"
            body.append("\\draw[%s] (%.2f,%.2f) -- (%.2f,%.2f);" % (style, x1, y, x2, y))
            step = 0.12 + 0.2 * len(lines) + 0.2
            y -= step
        elif item[0] == "block":
            _, kind, rest = item
            label = (kind + (" : " + rest if rest else "")).strip()
            body.append("\\node[bl] at (%.2f,%.2f) {%s};" % (0.05, y, esc(label)))
            y -= 0.5
        elif item[0] == "end":
            y -= 0.15
    bottom = y + 0.2
    out.append("\\begin{tikzpicture}[")
    out.append("  ph/.style={draw=primary, fill=accent, rounded corners=2pt, align=center, font=\\small, inner sep=3pt},")
    out.append("  ll/.style={dashed, draw=black!40},")
    out.append("  ma/.style={->, >=stealth, draw=black!70, line width=0.5pt},")
    out.append("  mr/.style={->, >=stealth, dashed, draw=black!70, line width=0.5pt},")
    out.append("  ml/.style={font=\\scriptsize, align=center, inner sep=1pt},")
    out.append("  bl/.style={font=\\tiny\\itshape, text=primary, anchor=west}]")
    for p in parts:
        lines = head_lines[p]
        h = len(lines) * 0.36 + 0.3
        out.append("\\node[ph, text width=%.2fcm] (h%s) at (%.2f,%.2f) {%s};" % (
            head_w, tk(p), xs[p], -h / 2 - 0.1, tex_label(lines)))
        out.append("\\draw[ll] (%.2f,%.2f) -- (%.2f,%.2f);" % (xs[p], -head_h - 0.1, xs[p], bottom))
    out.extend(body)
    width = offset + (n - 1) * dx + head_w / 2 if n else 1
    height = -bottom + head_h + 0.2
    scale = min(1.0, 15.5 / max(width, 1), 24.0 / max(height, 1))
    out.append("\\end{tikzpicture}")
    return "\\scalebox{%.3f}{%%\n" % scale + "\n".join(out) + "\n}\n"


ER_REL = re.compile(r'^\s*(\w+)\s+[|o}{]+--[|o}{]+\s+(\w+)\s*:\s*"?([^"]*)"?\s*$')
ER_START = re.compile(r'^\s*(\w+)\s*\{\s*$')
ER_ATTR = re.compile(r'^\s*(\S+)\s+(\w+)(?:\s+(PK|FK|UK)(?:,\s*(PK|FK|UK))?)?')


def er_to_tikz(text):
    entities, order, rels = {}, [], []
    cur = None
    for raw in text.split("\n"):
        s = raw.strip()
        if not s or s.startswith("%%") or s.startswith("erDiagram"):
            continue
        if cur is not None:
            if s == "}":
                cur = None
                continue
            m = ER_ATTR.match(s)
            if m:
                keys = " ".join(k for k in m.groups()[2:] if k)
                entities[cur].append("%s : %s%s" % (m.group(2), m.group(1), (" " + keys) if keys else ""))
            continue
        m = ER_START.match(s)
        if m:
            cur = m.group(1)
            if cur not in entities:
                entities[cur] = []
                order.append(cur)
            continue
        m = ER_REL.match(s)
        if m:
            for e in (m.group(1), m.group(2)):
                if e not in entities:
                    entities[e] = []
                    order.append(e)
            rels.append((m.group(1), m.group(2), m.group(3)))
    sizes = {}
    for e in order:
        lines = [e] + entities[e]
        sizes[e] = (max(len(x) for x in lines) * 0.155 + 0.5, len(lines) * 0.4 + 0.3)
    cols = 3 if len(order) > 4 else 2
    colw = max(s[0] for s in sizes.values()) + 1.2
    pos, y, total_h = {}, 0.0, 0.0
    for r in range(0, len(order), cols):
        row = order[r:r + cols]
        rowh = max(sizes[e][1] for e in row)
        for c, e in enumerate(row):
            pos[e] = (c * colw, -y - rowh / 2)
        y += rowh + 1.0
    total_h = y
    width = colw * cols
    scale = min(1.0, 15.5 / max(width, 1), 24.0 / max(total_h, 1))
    out = [
        "\\scalebox{%.3f}{%%" % scale,
        "\\begin{tikzpicture}[",
        "  ent/.style={draw=primary, fill=accent, rounded corners=2pt, align=left, font=\\scriptsize, inner sep=3pt},",
        "  rel/.style={draw=black!60, line width=0.5pt},",
        "  el/.style={font=\\tiny, fill=white, inner sep=1pt}]",
    ]
    for e in order:
        lines = [e] + entities[e]
        body = " \\\\ ".join(["\\textbf{%s}" % esc(lines[0])] + [esc(x) for x in lines[1:]])
        x, yy = pos[e]
        out.append("\\node[ent] (%s) at (%.2f,%.2f) {%s};" % (tk(e), x, yy, body))
    for a, b, label in rels:
        out.append("\\draw[rel] (%s) -- node[el] {%s} (%s);" % (tk(a), esc(label), tk(b)))
    out.append("\\end{tikzpicture}}")
    return "\n".join(out) + "\n"


def mermaid_to_tikz(text):
    first = text.strip().split("\n")[0].strip()
    if first.startswith("sequenceDiagram"):
        return seq_to_tikz(text)
    if first.startswith("erDiagram"):
        return er_to_tikz(text)
    return flow_to_tikz(text)


# ---------------------------------------------------------------- Markdown -> LaTeX

def convert(md_path, out_tex, fig_dir, prefix):
    with open(md_path, encoding="utf-8") as fh:
        lines = fh.read().split("\n")
    out, para, quote, stack = [], [], [], []
    fig_no, section = 0, ""

    def flush_para():
        if para:
            out.append(inline(" ".join(x.strip() for x in para)) + "\n\n")
            para.clear()

    def close_lists(to=-1):
        popped = False
        while stack and stack[-1][0] > to:
            out.append("\\end{%s}\n" % stack.pop()[1])
            popped = True
        if popped and to < 0:
            out.append("\n")

    def flush_quote():
        if quote:
            body = [inline(q) if q.strip() else "\\par" for q in quote]
            out.append("\\begin{quote}\n" + "\n".join(body) + "\n\\end{quote}\n\n")
            quote.clear()

    def flush_all():
        flush_para()
        close_lists(-1)
        flush_quote()

    i = 0
    while i < len(lines):
        s = lines[i].rstrip()
        if s.startswith("```"):
            flush_all()
            lang = s[3:].strip().lower()
            body = []
            i += 1
            while i < len(lines) and not lines[i].startswith("```"):
                body.append(lines[i])
                i += 1
            i += 1
            if lang == "mermaid":
                fig_no += 1
                name = "%s-%02d" % (prefix, fig_no)
                tikz = mermaid_to_tikz("\n".join(body))
                with open(os.path.join(fig_dir, name + ".tex"), "w", encoding="utf-8") as fh:
                    fh.write("% Généré par md2latex.py à partir d'un diagramme Mermaid.\n" + tikz)
                out.append("\\begin{figure}[H]\n\\centering\n\\input{figures/%s}\n"
                           "\\caption{Diagramme : %s}\n\\end{figure}\n\n" % (name, esc(section)))
            else:
                out.append(code_block(lang, body) + "\n")
            continue
        m = re.match(r"^(#{1,4})\s+(.*)$", s)
        if m:
            flush_all()
            level, title = len(m.group(1)), m.group(2).strip()
            if level == 1:
                out.append("\\chapter{%s}\n\n" % inline(strip_num(title)))
            elif level == 2:
                section = strip_num(title)
                out.append("\\section{%s}\n\n" % inline(section))
            elif level == 3:
                out.append("\\subsection{%s}\n\n" % inline(strip_num(title)))
            else:
                out.append("\\subsubsection{%s}\n\n" % inline(strip_num(title)))
            i += 1
            continue
        if s.startswith("|") and i + 1 < len(lines) and re.match(r"^\|?\s*:?-{3,}", lines[i + 1].strip()):
            flush_all()
            header = split_row(s)
            i += 2
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append(split_row(lines[i]))
                i += 1
            out.append(table(header, rows, section) + "\n")
            continue
        if s.startswith(">"):
            flush_para()
            close_lists(-1)
            quote.append(s[1:].strip())
            i += 1
            continue
        flush_quote()
        if not s.strip():
            flush_para()
            i += 1
            continue
        if re.match(r"^-{3,}$", s.strip()):
            flush_all()
            out.append("\\medskip\\hrule\\medskip\n\n")
            i += 1
            continue
        lm = re.match(r"^(\s*)([-*]|(\d+)\.)\s+(.*)$", s)
        if lm:
            flush_para()
            indent = len(lm.group(1).expandtabs(4))
            ordered = lm.group(3) is not None
            env = "enumerate" if ordered else "itemize"
            close_lists(indent)
            if stack and stack[-1][0] == indent and stack[-1][1] != env:
                out.append("\\end{%s}\n" % stack.pop()[1])
            if not stack or stack[-1][0] < indent:
                opt = "[start=%s]" % lm.group(3) if ordered else ""
                out.append("\\begin{%s}%s\n" % (env, opt))
                stack.append((indent, env))
            out.append("\\item " + inline(lm.group(4)) + "\n")
            i += 1
            continue
        if stack and s.startswith(" "):
            out.append(inline(s.strip()) + "\n")
            i += 1
            continue
        if stack:
            close_lists(-1)
        para.append(s)
        i += 1
    flush_all()
    with open(out_tex, "w", encoding="utf-8") as fh:
        fh.write("%% Généré par md2latex.py à partir de %s. Ne pas modifier à la main.\n" % os.path.basename(md_path))
        fh.write("".join(out))


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in PROJECTS:
        sys.exit("Usage : python3 md2latex.py frontend | system")
    cfg = PROJECTS[sys.argv[1]]
    fig_dir = os.path.join(cfg["out_dir"], "figures")
    chap_dir = os.path.join(cfg["out_dir"], "chapters")
    os.makedirs(fig_dir, exist_ok=True)
    os.makedirs(chap_dir, exist_ok=True)
    for md_name, chapter, prefix in cfg["sources"]:
        convert(os.path.join(cfg["md_dir"], md_name),
                os.path.join(chap_dir, chapter + ".tex"), fig_dir, prefix)
        print("OK", md_name, "->", chapter + ".tex")


if __name__ == "__main__":
    main()
