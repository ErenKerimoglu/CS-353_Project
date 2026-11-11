"""Export the same model to an editable draw.io file (Silberschatz notation)."""
import sys, html
sys.path.insert(0, '/tmp/claude-0/er')
import render as Rn
L = Rn.L
esc = lambda s: html.escape(s, quote=True)
cells = []
def add(xml): cells.append(xml)
ids = {}
def nid(name):
    ids.setdefault(name, 'c%d' % (len(ids) + 2)); return ids[name]

FONT = 'Times New Roman'
def attr_html(a):
    ind = 0
    while a.startswith('>'): ind += 1; a = a[1:]
    pad = '&nbsp;' * 4 * ind
    if a.startswith('!'): return pad + '<b><font color="#c0001a">' + esc(a[1:]) + '</font></b>'
    if a.startswith('_'): return pad + '<u>' + esc(a[1:]) + '</u>'
    if a.startswith('~'): return pad + '<span style="text-decoration: underline; text-decoration-style: dashed;">' + esc(a[1:]) + '</span>'
    return pad + esc(a)

# aggregation boxes first (behind)
for n, a in L.AGG.items():
    add(f'<mxCell id="{nid(n)}" value="" style="rounded=0;whiteSpace=wrap;html=1;fillColor=none;strokeColor=#000000;strokeWidth=1.5;" vertex="1" parent="1"><mxGeometry x="{a["x"]}" y="{a["y"]}" width="{a["w"]}" height="{a["h"]}" as="geometry"/></mxCell>')

for n, e in L.ENT.items():
    x, y, w, h = Rn.ent_box(n)
    fill = '#fde2b8' if e.get('extra') else '#cfe9f7'
    body = '<br>'.join(attr_html(a) for a in e['attrs'])
    base = f'rounded=0;whiteSpace=wrap;html=1;strokeColor=#000000;fontColor=#000000;fontFamily={FONT};'
    if e.get('weak'):
        oid = nid(n)
        add(f'<mxCell id="{oid}" value="" style="{base}fillColor=#ffffff;container=1;collapsible=0;recursiveResize=0;" vertex="1" parent="1"><mxGeometry x="{x-4}" y="{y-4}" width="{w+8}" height="{h+8}" as="geometry"/></mxCell>')
        par, ox = oid, 4
    else:
        par, ox = '1', 0
    eid = nid(n) + ('i' if e.get('weak') else '')
    gx, gy = (ox, ox) if e.get('weak') else (x, y)
    add(f'<mxCell id="{eid}" value="" style="{base}fillColor=#ffffff;container=1;collapsible=0;recursiveResize=0;" vertex="1" parent="{par}"><mxGeometry x="{gx}" y="{gy}" width="{w}" height="{h}" as="geometry"/></mxCell>')
    add(f'<mxCell id="{eid}h" value="{esc(e["label"])}" style="{base}fillColor={fill};fontStyle=2;fontSize=15;" vertex="1" parent="{eid}"><mxGeometry x="0" y="0" width="{w}" height="{Rn.HEAD}" as="geometry"/></mxCell>')
    add(f'<mxCell id="{eid}t" value="{esc(body)}" style="text;html=1;align=left;verticalAlign=top;spacingLeft=8;spacingTop=2;fontStyle=2;fontFamily={FONT};fontSize=14;fontColor=#000000;strokeColor=none;fillColor=none;whiteSpace=wrap;" vertex="1" parent="{eid}"><mxGeometry x="0" y="{Rn.HEAD}" width="{w}" height="{h-Rn.HEAD}" as="geometry"/></mxCell>')

for n, r in L.REL.items():
    fill = '#fff1dc' if r.get('extra') else '#eaf5fb'
    dbl = 'double=1;' if r.get('ident') else ''
    w, h = r.get('w', 110), r.get('h', 56)
    add(f'<mxCell id="{nid(n)}" value="{esc(r.get("label", n))}" style="shape=rhombus;perimeter=rhombusPerimeter;{dbl}whiteSpace=wrap;html=1;fontStyle=2;fontFamily={FONT};fontSize=14;fillColor={fill};strokeColor=#000000;fontColor=#000000;" vertex="1" parent="1"><mxGeometry x="{r["cx"]-w/2}" y="{r["cy"]-h/2}" width="{w}" height="{h}" as="geometry"/></mxCell>')

for n, b in L.ABOX.items():
    x, y, w, h = Rn.abox_geom(n)
    body = esc('<br>'.join(esc(t) for t in b['lines']))
    add(f'<mxCell id="{nid(n)}" value="{body}" style="rounded=0;whiteSpace=wrap;html=1;fillColor=#ffffff;strokeColor=#000000;fontColor=#000000;align=left;verticalAlign=top;spacingLeft=6;fontStyle=2;fontFamily={FONT};fontSize=14;" vertex="1" parent="1"><mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry"/></mxCell>')

def rel_anchor(name, p):
    s = Rn.node_shape(name)
    x, y, w, h = (s[1], s[2], s[3], s[4]) if s[0] == 'rect' else (s[1]-s[3]/2, s[2]-s[4]/2, s[3], s[4])
    return (p[0]-x)/w, (p[1]-y)/h

k = 0
for e in L.EDGES:
    k += 1
    pts = Rn.edge_points(e)
    src, tgt = e['a'], e['b']
    ex, ey = rel_anchor(tgt, pts[-1]); sx, sy = rel_anchor(src, pts[0])
    st = f'rounded=0;html=1;edgeStyle=none;strokeColor=#000000;fontColor=#000000;exitX={sx:.4f};exitY={sy:.4f};exitDx=0;exitDy=0;exitPerimeter=0;entryX={ex:.4f};entryY={ey:.4f};entryDx=0;entryDy=0;entryPerimeter=0;'
    if e.get('total'): st += 'shape=link;width=4;endArrow=none;'
    elif e.get('dashed'): st += 'dashed=1;endArrow=none;'
    elif e.get('arrow'): st += 'endArrow=block;endFill=1;endSize=8;'
    else: st += 'endArrow=none;'
    if e.get('arrow') and e.get('total'): st = st.replace('endArrow=none;', '')
    val = esc(e.get('card', ''))
    wp = ''.join(f'<mxPoint x="{x:.1f}" y="{y:.1f}"/>' for x, y in pts[1:-1])
    arr = f'<Array as="points">{wp}</Array>' if wp else ''
    sid = nid(src) + ('s' if src in L.ENT and L.ENT[src].get('weak') else '') if False else nid(src)
    add(f'<mxCell id="e{k}" value="{val}" style="{st}fontStyle=2;fontFamily={FONT};fontSize=13;labelBackgroundColor=#ffffff;" edge="1" parent="1" source="{nid(src)}" target="{nid(tgt)}"><mxGeometry x="0.6" relative="1" as="geometry">{arr}</mxGeometry></mxCell>')

# ISA
for g in L.ISA:
    sup = g['super']
    sx, sy, sw, sh = Rn.ent_box(sup)
    tipx = g.get('tipx', sx + sw/2); bary = g['bar']
    for kid in g['subs']:
        kx = g.get('kx', {}).get(kid, Rn.ent_box(kid)[0] + Rn.ent_box(kid)[2]/2)
        kb = Rn.ent_box(kid)
        k += 1
        ex = (tipx - sx) / sw
        add(f'<mxCell id="e{k}" value="" style="rounded=0;html=1;edgeStyle=none;strokeColor=#000000;endArrow=block;endFill=0;endSize=14;exitX={(kx-kb[0])/kb[2]:.4f};exitY=0;exitDx=0;exitDy=0;exitPerimeter=0;entryX={ex:.4f};entryY=1;entryDx=0;entryDy=0;entryPerimeter=0;" edge="1" parent="1" source="{nid(kid)}" target="{nid(sup)}"><mxGeometry relative="1" as="geometry"><Array as="points"><mxPoint x="{kx}" y="{bary}"/><mxPoint x="{tipx}" y="{bary}"/></Array></mxGeometry></mxCell>')
    if g.get('total'):
        k += 1
        lx = tipx + g.get('total_dx', 60)
        add(f'<mxCell id="t{k}" value="total" style="text;html=1;fontColor=#000000;fillColor=none;strokeColor=none;fontStyle=2;fontFamily={FONT};fontSize=13;align=left;verticalAlign=middle;" vertex="1" parent="1"><mxGeometry x="{lx}" y="{sy+sh+2}" width="40" height="20" as="geometry"/></mxCell>')
        add(f'<mxCell id="t{k}l" value="" style="endArrow=none;dashed=1;html=1;strokeColor=#000000;" edge="1" parent="1"><mxGeometry relative="1" as="geometry"><mxPoint x="{tipx+6}" y="{sy+sh+10}" as="sourcePoint"/><mxPoint x="{lx}" y="{sy+sh+12}" as="targetPoint"/></mxGeometry></mxCell>')

lg = L.LEGEND
add(f'<mxCell id="lg" value="&lt;span style=&quot;background:#fde2b8;border:1px solid #000&quot;&gt;&amp;nbsp;&amp;nbsp;&amp;nbsp;&amp;nbsp;&amp;nbsp;&amp;nbsp;&lt;/span&gt;&amp;nbsp; Additional functionality (loyalty program, waitlist, price alert)&lt;br&gt;&lt;span style=&quot;background:#cfe9f7;border:1px solid #000&quot;&gt;&amp;nbsp;&amp;nbsp;&amp;nbsp;&amp;nbsp;&amp;nbsp;&amp;nbsp;&lt;/span&gt;&amp;nbsp; Core entities from the project description" style="rounded=0;whiteSpace=wrap;html=1;align=left;spacingLeft=10;fontFamily={FONT};fontSize=14;strokeColor=#999999;fillColor=#ffffff;fontColor=#000000;" vertex="1" parent="1"><mxGeometry x="{lg["x"]}" y="{lg["y"]}" width="560" height="64" as="geometry"/></mxCell>')

W, H = L.CANVAS
xml = (f'<mxfile host="app.diagrams.net"><diagram id="mttbms-er" name="MTTBMS E-R"><mxGraphModel dx="{W}" dy="{H}" grid="1" gridSize="10" guides="1" tooltips="1" connect="1" arrows="1" fold="1" page="1" pageScale="1" pageWidth="{W}" pageHeight="{H}" math="0" shadow="0">'
       '<root><mxCell id="0"/><mxCell id="1" parent="0"/>' + ''.join(cells) + '</root></mxGraphModel></diagram></mxfile>')
open(sys.argv[1], 'w').write(xml)
print('cells', len(cells))
