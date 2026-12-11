"""Server-drawn inline SVG: the evidence path diagram of a reteach group, and the class skill map.

No scripts, no outside files. Every box and line comes from query results passed in by the caller. Colour is never the
only signal: every node also carries its skill code, its name and its pack name as text.
"""
import html

# Okabe-Ito colours (safe for the common kinds of colour blindness); yellow is left out (too light on white).
PACKS = {
    "F": {"name": "fractions", "colour": "#E69F00", "tint": "#FCEFD2"},
    "D": {"name": "decimals", "colour": "#56B4E9", "tint": "#DDF0FB"},
    "P": {"name": "percent", "colour": "#009E73", "tint": "#D2EFE6"},
    "A": {"name": "algebra", "colour": "#0072B2", "tint": "#D5E7F3"},
    "T": {"name": "trig", "colour": "#CC79A7", "tint": "#F5E2EC"},
    "C": {"name": "complex", "colour": "#D55E00", "tint": "#F8DECB"},
}
PACK_ORDER = list(PACKS)
OTHER = {"name": "other", "colour": "#7B8794", "tint": "#EEF1F4"}
INK, MUTED, LINE = "#1f2933", "#52606d", "#9aa5b1"
# Inter is bundled in rootgap/static/fonts (SIL Open Font License 1.1); the rest is the fallback when it cannot load.
FONT_STACK = 'Inter, system-ui, "Segoe UI", Roboto, Helvetica, Arial, sans-serif'
MONO_STACK = 'ui-monospace, "Cascadia Mono", Consolas, monospace'
SVG_FONT = html.escape(FONT_STACK, quote=True)


def esc(v):
    return html.escape(str(v), quote=True)


def pack_info(skill_id):
    return PACKS.get(str(skill_id)[:1], OTHER)


def pack_of(skill_id):
    return pack_info(skill_id)["name"]


def wrap(text, width, lines):
    """Split text into at most `lines` lines of about `width` characters; the last line ends with "..." if cut."""
    out, cur = [], ""
    for w in str(text).split():
        if len(w) > width:
            w = w[:width - 3] + "..."
        if not cur:
            cur = w
        elif len(cur) + 1 + len(w) <= width:
            cur += " " + w
        else:
            out.append(cur)
            cur = w
    if cur:
        out.append(cur)
    if len(out) > lines:
        out = out[:lines]
        last = out[-1]
        out[-1] = (last if len(last) <= width - 3 else last[:width - 3].rstrip()) + "..."
    return out


def legend_html(packs=None):
    keys = [k for k in PACK_ORDER if packs is None or PACKS[k]["name"] in packs]
    items = "".join(f'<li><span class="sw" style="background:{PACKS[k]["tint"]};border-color:{PACKS[k]["colour"]}"></span>'
                    f'{PACKS[k]["name"]}: {k} skills</li>' for k in keys)
    return f'<ul class="legend" aria-label="Legend: pack colours">{items}</ul>'


def _text(x, y, lines, size=13, weight=400, fill=INK, anchor="start", gap=None):
    gap = gap or size + 3
    return "".join(f'<text x="{x}" y="{y + i * gap}" font-size="{size}" font-weight="{weight}" fill="{fill}" '
                   f'text-anchor="{anchor}">{esc(t)}</text>' for i, t in enumerate(lines))


# ------------------------------------------------------------------ 1. evidence path diagram

ANS_W, MIS_W, SK_W, GAP, NODE_H, ROW_GAP, HEAD = 176, 214, 156, 72, 68, 22, 40


def path_svg(group_id, details, names, root):
    """Left to right: wrong answer -> misconception -> skill -> earlier skill -> ROOT, one row per evidence path.

    `details` are plan.PathDetail objects (already the strongest first); `names` maps skill id -> name.
    """
    if not details:
        return ""
    cols = max(len(d.path) for d in details)
    sk_x0 = ANS_W + GAP + MIS_W + GAP
    width = sk_x0 + cols * SK_W + (cols - 1) * GAP + 8
    height = HEAD + len(details) * (NODE_H + ROW_GAP)
    mk = f"ah-{esc(group_id)}"
    out = [f'<svg class="paths" role="img" viewBox="0 0 {width} {height}" width="{width}" height="{height}" '
           f'style="max-width:100%;height:auto" aria-labelledby="t-{mk}" font-family="{SVG_FONT}">',
           f'<title id="t-{mk}">Evidence paths down to the root skill {esc(names.get(root, root))} ({esc(root)})</title>',
           f'<defs><marker id="{mk}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="10" markerHeight="10" markerUnits="userSpaceOnUse" orient="auto">'
           f'<path d="M0,0 L10,5 L0,10 z" fill="{INK}"/></marker></defs>',
           _text(0, 14, ["Wrong answer"], 12, 600, MUTED), _text(ANS_W + GAP, 14, ["Misconception it suggests"], 12, 600, MUTED),
           _text(sk_x0, 14, ["Skills, from the one asked down to the root"], 12, 600, MUTED)]

    def arrow(x1, x2, y, cross=False):
        cls = "edge cross" if cross else "edge"
        style = f'stroke="{INK}" stroke-width="3" stroke-dasharray="7 4"' if cross else f'stroke="{INK}" stroke-width="1.5"'
        line = f'<line class="{cls}" x1="{x1}" y1="{y}" x2="{x2 - 2}" y2="{y}" {style} marker-end="url(#{mk})"/>'
        if cross:
            line += _text((x1 + x2) / 2, y - 7, ["cross-pack"], 10, 700, INK, "middle")
        return line

    for row, d in enumerate(details):
        y = HEAD + row * (NODE_H + ROW_GAP)
        mid = y + NODE_H / 2
        ans = [f"{d.question_id}: chose {d.label}"] + wrap(d.answer_text, 24, 2)
        out.append(f'<g class="answer"><title>{esc(d.question_id)}, option {esc(d.label)}: {esc(d.answer_text)}</title>'
                   f'<rect x="1" y="{y}" width="{ANS_W - 2}" height="{NODE_H}" rx="8" fill="#fff" stroke="{LINE}" stroke-width="1.5"/>'
                   + _text(10, y + 20, ans[:1], 13, 700) + _text(10, y + 38, ans[1:], 12, 400, MUTED) + "</g>")
        mis = wrap(d.misconception, 31, 3) if d.misconception else ["no known misconception", "for this option"]
        out.append(f'<g class="misconception"><title>{esc(d.misconception or "No known misconception for this option")}</title>'
                   f'<rect x="{ANS_W + GAP}" y="{y}" width="{MIS_W}" height="{NODE_H}" rx="8" fill="#fff" '
                   f'stroke="{LINE}" stroke-width="1.5" stroke-dasharray="{"" if d.misconception else "4 3"}"/>'
                   + _text(ANS_W + GAP + 10, y + 20, mis, 12, 400, INK if d.misconception else MUTED) + "</g>")
        out.append(arrow(ANS_W, ANS_W + GAP, mid))
        first = cols - len(d.path)
        out.append(arrow(ANS_W + GAP + MIS_W, sk_x0 + first * (SK_W + GAP), mid))
        for i, sid in enumerate(d.path):
            x = sk_x0 + (first + i) * (SK_W + GAP)
            p = pack_info(sid)
            is_root = sid == root
            attrs = f' data-root="{esc(sid)}"' if is_root else ""
            name_lines = wrap(names.get(sid, sid), 21, 2)
            stroke = f'stroke="{INK}" stroke-width="3"' if is_root else f'stroke="{p["colour"]}" stroke-width="2"'
            fill = "#FFF6D6" if is_root else p["tint"]
            out.append(f'<g class="skill{" root" if is_root else ""}" data-skill="{esc(sid)}"{attrs}>'
                       f'<title>{esc(names.get(sid, sid))} ({esc(sid)}), {esc(p["name"])} pack{", the root" if is_root else ""}</title>'
                       f'<rect x="{x}" y="{y}" width="{SK_W}" height="{NODE_H}" rx="8" fill="{fill}" {stroke}/>'
                       f'<rect x="{x}" y="{y}" width="7" height="{NODE_H}" rx="3" fill="{p["colour"]}"/>'
                       + _text(x + 14, y + 19, [sid], 13, 700) + _text(x + SK_W - 8, y + 19, [p["name"]], 11, 600, MUTED, "end")
                       + _text(x + 14, y + 37, name_lines, 12, 400))
            if is_root and row == 0:
                out.append(_text(x + SK_W / 2, y - 6, ["ROOT: reteach first"], 11, 700, INK, "middle"))
            out.append("</g>")
            if i:
                prev = d.path[i - 1]
                out.append(arrow(x - GAP, x, mid, cross=pack_of(prev) != pack_of(sid)))
    out.append("</svg>")
    return "".join(out)


# ------------------------------------------------------------------ 3. class skill map

M_W, M_H, M_COL, M_ROW, M_TOP = 140, 56, 28, 10, 6


def layers(skills, requires):
    """Layer of each skill = length of its longest prerequisite chain (0 = needs nothing)."""
    pre = {s: [] for s in skills}
    for a, b in requires:
        if a in pre and b in pre:
            pre[a].append(b)
    memo = {}

    def depth(s, seen=()):
        if s not in memo:
            if s in seen:
                raise ValueError(f"REQUIRES cycle at {s}")
            memo[s] = 0 if not pre[s] else 1 + max(depth(p, seen + (s,)) for p in pre[s])
        return memo[s]

    return {s: depth(s) for s in skills}


def heat(count, top):
    """Fill and text colour for a node with `count` students (neutral grey-blue scale, never a pack hue)."""
    if count <= 0:
        return "#ffffff", INK
    light = 90 - 58 * (count / max(top, 1))
    return f"hsl(215,25%,{light:.0f}%)", ("#ffffff" if light < 58 else INK)


def map_svg(skills, requires, counts, class_name, link_ids=()):
    """Layered left-to-right map. skills: {id: {"name","anchor"}}; requires: [(skill, prerequisite)];
    counts: {id: students whose likely root is that skill}; link_ids: skills with a group card to jump to."""
    layer = layers(skills, requires)
    edges = [(a, b) for a, b in requires if a in skills and b in skills]
    pre = {s: [b for a, b in edges if a == s] for s in skills}
    n_layers = max(layer.values(), default=0) + 1
    cols, pos = [], {}
    for lv in range(n_layers):
        ids = [s for s in skills if layer[s] == lv]

        def key(s):
            ps = [pos[p] for p in pre[s] if p in pos]
            bary = sum(ps) / len(ps) if ps else 0
            return (PACK_ORDER.index(s[0]) if s[0] in PACKS else 99, bary, s)

        ids.sort(key=key)
        for i, s in enumerate(ids):
            pos[s] = i
        cols.append(ids)
    tallest = max(len(c) for c in cols)
    height = M_TOP * 2 + tallest * (M_H + M_ROW)
    width = n_layers * M_W + (n_layers - 1) * M_COL + 4
    xy = {}
    for lv, ids in enumerate(cols):
        off = (tallest - len(ids)) * (M_H + M_ROW) / 2
        for i, s in enumerate(ids):
            xy[s] = (2 + lv * (M_W + M_COL), M_TOP + off + i * (M_H + M_ROW))
    top = max(counts.values(), default=0)
    out = [f'<svg class="map" role="img" viewBox="0 0 {width} {height:.0f}" width="{width}" height="{height:.0f}" '
           f'style="max-width:100%;height:auto" font-family="{SVG_FONT}" '
           f'aria-label="Skill map for class {esc(class_name)}: earlier skills on the left">']
    for a, b in sorted(edges):
        (ax, ay), (bx, by) = xy[a], xy[b]
        x1, y1, x2, y2 = bx + M_W, by + M_H / 2, ax, ay + M_H / 2
        c = (x2 - x1) / 2
        hot = counts.get(b, 0) > 0
        out.append(f'<path class="req" data-from="{esc(a)}" data-to="{esc(b)}" d="M{x1},{y1:.1f} C{x1 + c},{y1:.1f} '
                   f'{x2 - c},{y2:.1f} {x2},{y2:.1f}" fill="none" stroke="{INK if hot else LINE}" '
                   f'stroke-width="{1.4 if hot else 1}" stroke-opacity="{0.75 if hot else 0.8}"/>')
    for s in skills:
        x, y = xy[s]
        n = counts.get(s, 0)
        fill, ink = heat(n, top)
        p = pack_info(s)
        info = skills[s]
        anchor = f", {info['anchor']}" if info.get("anchor") else ", no curriculum anchor"
        title = f"{info['name']} ({s}){anchor}, {n} student{'s' if n != 1 else ''} in class {class_name} with this likely root"
        node = (f'<g class="node{" hot" if n else ""}" data-skill="{esc(s)}" data-layer="{layer[s]}" data-count="{n}">'
                f"<title>{esc(title)}</title>"
                f'<rect x="{x}" y="{y:.1f}" width="{M_W}" height="{M_H}" rx="7" fill="{fill}" stroke="{p["colour"]}" stroke-width="1.5"/>'
                f'<rect x="{x}" y="{y:.1f}" width="8" height="{M_H}" rx="3" fill="{p["colour"]}"/>'
                + _text(x + 13, y + 16, [f"{s} {p['name']}"], 12, 700, ink)
                + _text(x + 13, y + 32, wrap(info["name"], 20, 2), 11, 400, ink, gap=13)
                + f'<circle cx="{x + M_W - 15}" cy="{y + 13:.1f}" r="10" fill="{"#fff" if n else "none"}" '
                f'stroke="{INK if n else LINE}" stroke-width="1"/>'
                + _text(x + M_W - 15, y + 17, [str(n)], 11, 700, INK if n else MUTED, "middle")
                + "</g>")
        if s in link_ids:
            node = f'<a href="/plan?class={esc(class_name)}#g-{esc(s)}">{node}</a>'
        out.append(node)
    out.append("</svg>")
    return "".join(out)
