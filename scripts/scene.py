#!/usr/bin/env python3
"""The static MetalLB diagram (neon style), shared by the animated SVGs and the interactive page.

Coordinates are in a 960 x 500 box. Anchor points used by the packet animations live in ANCHORS,
so the SMIL builder (make_svgs.py) and the interactive page's script stay in sync.
"""

C = dict(bg="#070D1A", panel="#0A1328", box="#0D1830", chip="#14223F", chipLine="#25406E",
         ink="#EAF2FF", muted="#8FA6CC", wire="#3DB2FF", blue="#3DA5FF", violet="#8B5CF6",
         green="#22E584", amber="#FFC531", red="#FF4D6D", req="#38BDF8", rep="#34E89E")

# Packet anchor points (x, y)
ANCHORS = dict(client=(180, 250), sw=(318, 250), swR=(398, 250), in1=(470, 115), in2=(470, 250), in3=(470, 405),
               sp1=(511, 120), sp2=(511, 265), sp3=(511, 410), kp1=(690, 120), kp2=(690, 265),
               pod1=(836, 120), pod2=(836, 265), bus2=(915, 265))

STYLE = f"""
.nx text{{font-family:Inter,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;fill:{C['ink']}}}
.nx .mono{{font-family:"JetBrains Mono",ui-monospace,Menlo,Consolas,monospace;font-size:12.5px;fill:{C['muted']}}}
.nx .sm{{font-size:12px;fill:{C['muted']}}}
.nx .h{{font-weight:700;font-size:16px}}
.nx .lbl{{font-weight:600;font-size:14px}}
.nx .icon{{fill:none;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}}
.nx .x{{stroke:{C['red']};stroke-width:4;stroke-linecap:round;opacity:0}}
.nx .downbox{{opacity:0}}
.nx #n1.down .x,.nx #n1.down .downbox{{opacity:1}}
.nx .vip text{{fill:#1A1200;font-family:"JetBrains Mono",ui-monospace,Menlo,monospace;font-size:12.5px;font-weight:700}}
.nx .tag text{{fill:#06101F;font-family:"JetBrains Mono",ui-monospace,Menlo,monospace;font-size:11.5px;font-weight:700}}
"""

DEFS = f"""
<filter id="nxglow" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="4"/></filter>
<filter id="nxsoft" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="2.2"/></filter>
<radialGradient id="nxhalo" cx="50%" cy="50%" r="50%"><stop offset="0" stop-color="{C['violet']}" stop-opacity=".35"/><stop offset="1" stop-color="{C['violet']}" stop-opacity="0"/></radialGradient>
<marker id="nxarrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0 L10 5 L0 10 z" fill="{C['wire']}"/></marker>
"""

ICONS = {
    "laptop": '<rect x="4" y="5" width="16" height="11" rx="1.5"/><path d="M2 19h20"/>',
    "switch": '<rect x="3" y="4" width="18" height="6" rx="1.5"/><rect x="3" y="14" width="18" height="6" rx="1.5"/><path d="M7 7h.01M10 7h.01M7 17h.01M10 17h.01"/>',
    "speaker": '<path d="M4 9h4l5-4v14l-5-4H4z"/><path d="M16.5 9.5a3.5 3.5 0 0 1 0 5M19 7a7 7 0 0 1 0 10"/>',
    "gear": '<circle cx="12" cy="12" r="3"/><circle cx="12" cy="12" r="7.5" stroke-dasharray="3.1 2.8" stroke-width="3.2"/>',
    "cube": '<path d="M12 2.5l8.5 4.8v9.4L12 21.5l-8.5-4.8V7.3z"/><path d="M3.5 7.3L12 12l8.5-4.7M12 12v9.5"/>',
}

def icon(name, x, y, color, size=22):
    s = size / 24
    return f'<g class="icon" stroke="{color}" transform="translate({x} {y}) scale({s:.3f})">{ICONS[name]}</g>'

def k8s_wheel(cx, cy, r=11):
    import math
    pts = " ".join(f"{cx + r*math.cos(-math.pi/2 + i*2*math.pi/7):.1f},{cy + r*math.sin(-math.pi/2 + i*2*math.pi/7):.1f}" for i in range(7))
    spokes = "".join(f'<path d="M{cx} {cy} L{cx + (r-3.5)*math.cos(-math.pi/2 + i*2*math.pi/7):.1f} {cy + (r-3.5)*math.sin(-math.pi/2 + i*2*math.pi/7):.1f}"/>' for i in range(7))
    return (f'<polygon points="{pts}" fill="#326CE5"/><g stroke="#fff" stroke-width="1.5" stroke-linecap="round">{spokes}</g>'
            f'<circle cx="{cx}" cy="{cy}" r="3.2" fill="none" stroke="#fff" stroke-width="1.5"/>')

def glowbox(x, y, w, h, stroke, fill=None, rx=12, width=1.6, glow=.55):
    fill = fill or C["box"]
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="none" stroke="{stroke}" stroke-width="3" opacity="{glow}" filter="url(#nxglow)"/>'
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-width="{width}"/>')

def chip(x, y, w, ic, label, color):
    return (f'<rect x="{x}" y="{y}" width="{w}" height="40" rx="9" fill="{C["chip"]}" stroke="{C["chipLine"]}"/>'
            + icon(ic, x + 10, y + 9, color) + f'<text class="lbl" x="{x + 40}" y="{y + 25}">{label}</text>')

def node(nid, y, name, ip, pod=None):
    s = [f'<g id="{nid}">', glowbox(470, y, 445, 130, "#2F6BFF", glow=.35, width=1.3),
         f'<text class="h" x="490" y="{y + 30}">{name}</text>',
         f'<text class="mono" x="{490 + len(name) * 9.4 + 14:.0f}" y="{y + 30}">{ip}</text>',
         chip(490, y + 50, 118, "speaker", "speaker", C["blue"]),
         chip(620, y + 50, 140, "gear", "kube-proxy", C["blue"])]
    if pod:
        s += [glowbox(772, y + 46, 128, 48, C["green"], fill="#0C2A24", rx=9, glow=.7),
              icon("cube", 782, y + 59, C["green"]),
              f'<text class="lbl" x="812" y="{y + 66}">pod web</text><text class="mono" x="812" y="{y + 84}">{pod}</text>']
    else:
        s.append(f'<text class="sm" x="776" y="{y + 75}" font-size="13">no app pod here</text>')
    if nid == "n1":
        s.append(f'<rect class="downbox" x="470" y="{y}" width="445" height="130" rx="12" fill="{C["red"]}" fill-opacity=".08" stroke="{C["red"]}" stroke-width="2.5"/>'
                 f'<path class="x" d="M482 {y + 12} L903 {y + 118} M903 {y + 12} L482 {y + 118}"/>')
    s.append('</g>')
    return "".join(s)

def wire(d, arrow=False, dot=None):
    m = ' marker-end="url(#nxarrow)"' if arrow else ""
    s = (f'<path d="{d}" fill="none" stroke="{C["wire"]}" stroke-width="4" opacity=".45" filter="url(#nxsoft)"/>'
         f'<path d="{d}" fill="none" stroke="{C["wire"]}" stroke-width="2"{m}/>')
    if dot:
        s += f'<circle cx="{dot[0]}" cy="{dot[1]}" r="4" fill="{C["wire"]}"/>'
    return s

def scene():
    """Static diagram markup, without the outer <svg> element."""
    return "".join([
        f'<style>{STYLE}</style><defs>{DEFS}</defs>',
        # halo behind the switch
        '<circle cx="318" cy="250" r="110" fill="url(#nxhalo)"/>',
        # client
        glowbox(20, 196, 160, 108, C["blue"], glow=.6),
        icon("laptop", 34, 214, C["blue"], 30),
        '<text class="h" x="74" y="234">Client</text><text class="mono" x="74" y="256">172.18.0.2</text>',
        '<text class="sm" x="34" y="284">outside the cluster</text>',
        # L2 network
        wire("M180 250 H252", arrow=True),
        glowbox(256, 212, 142, 76, C["violet"], fill="#17143A", glow=.8),
        icon("switch", 316, 218, "#B49BFF", 22),
        '<text class="lbl" x="327" y="260" text-anchor="middle">L2 network</text>',
        '<text class="sm" x="327" y="278" text-anchor="middle">same subnet</text>',
        wire("M398 250 C 436 250, 432 115, 470 115", dot=(470, 115)),
        wire("M398 250 H470", dot=(470, 250)),
        wire("M398 250 C 436 250, 432 405, 470 405", dot=(470, 405)),
        # cluster frame
        f'<rect x="440" y="14" width="506" height="472" rx="16" fill="none" stroke="{C["blue"]}" stroke-opacity=".55" stroke-dasharray="6 6"/>',
        k8s_wheel(464, 34, 10),
        '<text class="lbl" x="482" y="39" font-size="13">Kubernetes cluster · MetalLB L2 mode</text>',
        f'<path d="M915 120 V405" stroke="{C["blue"]}" stroke-opacity=".5" stroke-dasharray="4 5" fill="none"/>',
        '<text class="sm" transform="translate(938 300) rotate(-90)">pod network</text>',
        node("n1", 50, "worker-1", "172.18.0.9", "10.244.1.3"),
        node("n2", 195, "worker-2", "172.18.0.10", "10.244.2.2"),
        node("n3", 340, "control-plane", "172.18.0.8"),
    ])

def vip(x, y, text, gid=""):
    i = f' id="{gid}"' if gid else ""
    t = ' id="vipt"' if gid else ""
    return (f'<g class="vip"{i} transform="translate({x} {y})">'
            f'<rect width="140" height="26" rx="13" fill="{C["amber"]}" opacity=".6" filter="url(#nxglow)"/>'
            f'<rect width="140" height="26" rx="13" fill="{C["amber"]}"/>'
            f'<text{t} x="70" y="17.5" text-anchor="middle">{text}</text></g>')
