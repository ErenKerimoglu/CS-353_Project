"""Render the MTTBMS E/R model (Silberschatz notation) to SVG/PNG and draw.io XML.
Layout + model live in layout.py."""
import math, sys, html, importlib
sys.path.insert(0, '/tmp/claude-0/er')
import layout as L
importlib.reload(L)

LH = 16          # attribute line height
HEAD = 26        # header height
FONT = "Liberation Serif, Times New Roman, serif"
FS = 14
HEADER_FILL = "#cfe9f7"
DIAMOND_FILL = "#eaf5fb"
EXTRA_FILL = "#fde2b8"
EXTRA_DFILL = "#fff1dc"

# ---------------------------------------------------------------- geometry
def ent_box(name):
    e = L.ENT[name]
    h = HEAD + LH * len(e['attrs']) + 10
    return e['x'], e['y'], e['w'], h

def node_shape(name):
    if name in L.ENT:
        x, y, w, h = ent_box(name)
        if L.ENT[name].get('weak'):
            return ('rect', x - 4, y - 4, w + 8, h + 8)
        return ('rect', x, y, w, h)
    if name in L.REL:
        r = L.REL[name]
        return ('dia', r['cx'], r['cy'], r.get('w', 110), r.get('h', 56))
    if name in L.AGG:
        a = L.AGG[name]
        return ('rect', a['x'], a['y'], a['w'], a['h'])
    if name in L.ABOX:
        x, y, w, h = abox_geom(name)
        return ('rect', x, y, w, h)
    raise KeyError(name)

def center(name):
    s = node_shape(name)
    if s[0] == 'rect':
        return s[1] + s[3] / 2, s[2] + s[4] / 2
    return s[1], s[2]

def clip(name, inside, outside):
    """point where segment inside->outside leaves shape `name`"""
    s = node_shape(name)
    (x0, y0), (x1, y1) = inside, outside
    dx, dy = x1 - x0, y1 - y0
    if s[0] == 'rect':
        _, rx, ry, rw, rh = s
        ts = []
        for t in ([(rx - x0) / dx, (rx + rw - x0) / dx] if dx else []):
            yy = y0 + t * dy
            if 0 <= t <= 1 and ry - 1e-6 <= yy <= ry + rh + 1e-6: ts.append(t)
        for t in ([(ry - y0) / dy, (ry + rh - y0) / dy] if dy else []):
            xx = x0 + t * dx
            if 0 <= t <= 1 and rx - 1e-6 <= xx <= rx + rw + 1e-6: ts.append(t)
        t = min(ts) if ts else 0
        # we want the exit point: largest t such that point still on boundary from inside
        # since inside point is inside rect, the first boundary hit is the exit
        return x0 + t * dx, y0 + t * dy
    _, cx, cy, w, h = s
    # diamond |x-cx|/(w/2)+|y-cy|/(h/2)=1, inside point assumed at center-ish
    lo, hi = 0.0, 1.0
    f = lambda t: abs(x0 + t * dx - cx) / (w / 2) + abs(y0 + t * dy - cy) / (h / 2) - 1
    if f(0) > 0:
        return x0, y0
    for _ in range(50):
        m = (lo + hi) / 2
        if f(m) > 0: hi = m
        else: lo = m
    return x0 + lo * dx, y0 + lo * dy

def edge_points(e):
    a, b = e['a'], e['b']
    pts = [center(a)] + list(e.get('pts', [])) + [center(b)]
    # anchor overrides: e['pa'] / e['pb'] fixed point inside shape
    if 'pa' in e: pts[0] = e['pa']
    if 'pb' in e: pts[-1] = e['pb']
    p0 = clip(a, pts[0], pts[1])
    pn = clip(b, pts[-1], pts[-2])
    return [p0] + pts[1:-1] + [pn]

def abox_geom(name):
    b = L.ABOX[name]
    h = 10 + LH * len(b['lines'])
    return b['x'], b['y'], b['w'], h

# ---------------------------------------------------------------- SVG
def esc(s): return html.escape(s, quote=True)

def attr_svg(x, y, text):
    """text mini-syntax: _pk  ~discriminator  >indent"""
    ind = 0
    while text.startswith('>'):
        ind += 1; text = text[1:]
    under = None
    red = text.startswith('!')
    if red: text = text[1:]
    if text.startswith('_'): under, text = 'solid', text[1:]
    elif text.startswith('~'): under, text = 'dash', text[1:]
    tx = x + 10 + 16 * ind
    col = ' fill="#c0001a" font-weight="bold"' if red else ''
    out = f'<text x="{tx}" y="{y}" font-family="{FONT}" font-size="{FS}" font-style="italic"{col}>{esc(text)}</text>'
    if under:
        wtxt = len(text) * FS * 0.47
        da = ' stroke-dasharray="4,2"' if under == 'dash' else ''
        out += f'<line x1="{tx}" y1="{y+3}" x2="{tx+wtxt:.1f}" y2="{y+3}" stroke="#000" stroke-width="1"{da}/>'
    return out

def entity_svg(name):
    e = L.ENT[name]
    x, y, w, h = ent_box(name)
    o = []
    if e.get('weak'):
        o.append(f'<rect x="{x-4}" y="{y-4}" width="{w+8}" height="{h+8}" fill="#fff" stroke="#000" stroke-width="1.2"/>')
    o.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#fff" stroke="#000" stroke-width="1.2"/>')
    o.append(f'<rect x="{x}" y="{y}" width="{w}" height="{HEAD}" fill="{EXTRA_FILL if e.get("extra") else HEADER_FILL}" stroke="#000" stroke-width="1.2"/>')
    o.append(f'<text x="{x+w/2}" y="{y+18}" text-anchor="middle" font-family="{FONT}" font-size="{FS+1}" font-style="italic">{esc(e.get("label", name.lower()))}</text>')
    for i, a in enumerate(e['attrs']):
        o.append(attr_svg(x, y + HEAD + 16 + i * LH, a))
    return '\n'.join(o)

def diamond_pts(cx, cy, w, h, s=0):
    return f'{cx},{cy-h/2+s} {cx+w/2-s*w/h},{cy} {cx},{cy+h/2-s} {cx-w/2+s*w/h},{cy}'

def rel_svg(name):
    r = L.REL[name]
    cx, cy, w, h = r['cx'], r['cy'], r.get('w', 110), r.get('h', 56)
    o = [f'<polygon points="{diamond_pts(cx,cy,w,h)}" fill="{EXTRA_DFILL if r.get("extra") else DIAMOND_FILL}" stroke="#000" stroke-width="1.2"/>']
    if r.get('ident'):
        o.append(f'<polygon points="{diamond_pts(cx,cy,w,h,5)}" fill="none" stroke="#000" stroke-width="1.2"/>')
    o.append(f'<text x="{cx}" y="{cy+5}" text-anchor="middle" font-family="{FONT}" font-size="{FS}" font-style="italic">{esc(r.get("label", name))}</text>')
    return '\n'.join(o)

def path_d(pts): return 'M ' + ' L '.join(f'{x:.1f},{y:.1f}' for x, y in pts)

def edge_svg(e):
    pts = edge_points(e)
    d = path_d(pts)
    o = []
    if e.get('total'):
        o.append(f'<path d="{d}" fill="none" stroke="#000" stroke-width="5"/>')
        o.append(f'<path d="{d}" fill="none" stroke="#fff" stroke-width="2"/>')
    else:
        dash = ' stroke-dasharray="6,4"' if e.get('dashed') else ''
        o.append(f'<path d="{d}" fill="none" stroke="#000" stroke-width="1.2"{dash}/>')
    if e.get('arrow'):
        (x0, y0), (x1, y1) = pts[-2], pts[-1]
        ang = math.atan2(y1 - y0, x1 - x0)
        L_, W = 12, 5
        p1 = (x1 - L_ * math.cos(ang) + W * math.sin(ang), y1 - L_ * math.sin(ang) - W * math.cos(ang))
        p2 = (x1 - L_ * math.cos(ang) - W * math.sin(ang), y1 - L_ * math.sin(ang) + W * math.cos(ang))
        o.append(f'<polygon points="{x1:.1f},{y1:.1f} {p1[0]:.1f},{p1[1]:.1f} {p2[0]:.1f},{p2[1]:.1f}" fill="#000"/>')
    if e.get('card'):
        # label near entity end
        (x0, y0), (x1, y1) = pts[-2], pts[-1]
        t = 0.75
        lx, ly = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
        o.append(f'<text x="{lx:.1f}" y="{ly-6:.1f}" text-anchor="middle" font-family="{FONT}" font-size="{FS-1}" font-style="italic">{esc(e["card"])}</text>')
    if e.get('role'):
        (x0, y0), (x1, y1) = pts[0], pts[1]
        lx, ly = (x0 + x1) / 2, (y0 + y1) / 2
        o.append(f'<text x="{lx:.1f}" y="{ly-6:.1f}" text-anchor="middle" font-family="{FONT}" font-size="{FS-1}" font-style="italic">{esc(e["role"])}</text>')
    return '\n'.join(o)

def abox_svg(name):
    b = L.ABOX[name]
    x, y, w, h = abox_geom(name)
    o = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#fff" stroke="#000" stroke-width="1.1"/>']
    for i, t in enumerate(b['lines']):
        o.append(f'<text x="{x+8}" y="{y+18+i*LH}" font-family="{FONT}" font-size="{FS}" font-style="italic">{esc(t)}</text>')
    return '\n'.join(o)

def isa_svg(g):
    sup = g['super']
    sx, sy, sw, sh = ent_box(sup)
    tipx = g.get('tipx', sx + sw / 2)
    tipy = sy + sh
    bary = g['bar']
    o = []
    th, tw = 16, 9
    basey = tipy + th
    kids = g['subs']
    kx = [ent_box(k)[0] + ent_box(k)[2] / 2 if k not in g.get('kx', {}) else g['kx'][k] for k in kids]
    o.append(f'<line x1="{tipx}" y1="{basey}" x2="{tipx}" y2="{bary}" stroke="#000" stroke-width="1.2"/>')
    o.append(f'<line x1="{min(kx+[tipx])}" y1="{bary}" x2="{max(kx+[tipx])}" y2="{bary}" stroke="#000" stroke-width="1.2"/>')
    for k, x in zip(kids, kx):
        ky = ent_box(k)[1] - (4 if L.ENT[k].get('weak') else 0)
        o.append(f'<line x1="{x}" y1="{bary}" x2="{x}" y2="{ky}" stroke="#000" stroke-width="1.2"/>')
    o.append(f'<polygon points="{tipx},{tipy} {tipx+tw},{basey} {tipx-tw},{basey}" fill="#fff" stroke="#000" stroke-width="1.2"/>')
    if g.get('total'):
        lx = tipx + g.get('total_dx', 60)
        ly = tipy + 13
        o.append(f'<line x1="{tipx+5}" y1="{tipy+9}" x2="{lx-4}" y2="{ly-4}" stroke="#000" stroke-width="1" stroke-dasharray="3,2"/>')
        o.append(f'<text x="{lx}" y="{ly}" font-family="{FONT}" font-size="{FS-1}" font-style="italic">total</text>')
    return '\n'.join(o)

def agg_svg(name):
    a = L.AGG[name]
    return f'<rect x="{a["x"]}" y="{a["y"]}" width="{a["w"]}" height="{a["h"]}" fill="none" stroke="#000" stroke-width="1.4"/>'

def note_svg(n):
    o = []
    if n.get('box'):
        o.append(f'<rect x="{n["x"]-8}" y="{n["y"]-18}" width="{n["w"]}" height="{n["h"]}" rx="4" fill="{n.get("fill","none")}" stroke="{n.get("stroke","#888")}" stroke-width="1" stroke-dasharray="{n.get("dash","5,4")}"/>')
    for i, t in enumerate(n['lines']):
        o.append(f'<text x="{n["x"]}" y="{n["y"]+i*17}" font-family="{FONT}" font-size="{n.get("fs",FS)}" font-weight="{n.get("weight","normal")}" fill="{n.get("color","#000")}">{esc(t)}</text>')
    return '\n'.join(o)

def build_svg():
    W, H = L.CANVAS
    body = [f'<rect x="0" y="0" width="{W}" height="{H}" fill="#fff"/>']
    for n in getattr(L, 'NOTES_BG', []): body.append(note_svg(n))
    for a in L.AGG: body.append(agg_svg(a))
    for e in L.EDGES: body.append(edge_svg(e))
    for g in L.ISA: body.append(isa_svg(g))
    for r in L.REL: body.append(rel_svg(r))
    for n in L.ENT: body.append(entity_svg(n))
    for b in L.ABOX: body.append(abox_svg(b))
    for n in getattr(L, 'NOTES', []): body.append(note_svg(n))
    lg = getattr(L, 'LEGEND', None)
    if lg:
        x, y = lg['x'], lg['y']
        body.append(f'<rect x="{x}" y="{y}" width="560" height="88" fill="#fff" stroke="#999" stroke-width="1"/>')
        body.append(f'<text x="{x+14}" y="{y+77}" font-family="{FONT}" font-size="{FS}" font-style="italic" fill="#c0001a" font-weight="bold">attribute</text>')
        body.append(f'<text x="{x+90}" y="{y+77}" font-family="{FONT}" font-size="{FS}">Attribute added in the design stage (see Section 1)</text>')
        body.append(f'<rect x="{x+12}" y="{y+12}" width="34" height="16" fill="{EXTRA_FILL}" stroke="#000"/>')
        body.append(f'<text x="{x+56}" y="{y+25}" font-family="{FONT}" font-size="{FS}">Additional functionality (loyalty program, waitlist, price alert)</text>')
        body.append(f'<rect x="{x+12}" y="{y+38}" width="34" height="16" fill="{HEADER_FILL}" stroke="#000"/>')
        body.append(f'<text x="{x+56}" y="{y+51}" font-family="{FONT}" font-size="{FS}">Core entities from the project description</text>')
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">\n' + '\n'.join(body) + '\n</svg>'

if __name__ == '__main__':
    out = sys.argv[1] if len(sys.argv) > 1 else '/tmp/claude-0/er/er.svg'
    open(out, 'w').write(build_svg())
    print('wrote', out)
