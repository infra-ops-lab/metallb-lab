#!/usr/bin/env python3
"""Builds docs/traffic-*.svg: the MetalLB traffic flow as SMIL animations (they play on GitHub, no JS)."""
from pathlib import Path

STEP, MOVE = 3.2, 2.0  # seconds per step, seconds a packet travels

STYLE = """
<style>
svg{--bg:#FFFFFF;--ink:#132033;--muted:#556378;--line:#C9D2DE;--node:#F7F9FC;--chip:#E3E9F1;
--req:#2563D9;--rep:#0E8F6A;--arp:#B8740A;--bad:#C93A55;--on:#FFFFFF}
@media (prefers-color-scheme: dark){svg{--bg:#0D1117;--ink:#E4E9F1;--muted:#98A4B7;--line:#2C384B;--node:#161D2A;
--chip:#243044;--req:#6A9BFF;--rep:#3CCB9C;--arp:#E8A940;--bad:#F06A82;--on:#0D1117}}
text{font-family:Inter,"Segoe UI",Helvetica,Arial,sans-serif;fill:var(--ink)}
.bg{fill:var(--bg)} .sm{font-size:12px;fill:var(--muted)} .mono{font-family:ui-monospace,Menlo,Consolas,monospace;font-size:12px;fill:var(--muted)}
.h{font-weight:600;font-size:15px} .box{fill:var(--node);stroke:var(--line)} .chip{fill:var(--chip)}
.wire{stroke:var(--line);stroke-width:2;fill:none} .frame{fill:none;stroke:var(--line);stroke-dasharray:5 5}
.pod{fill:var(--rep);fill-opacity:.16;stroke:var(--rep)} .vip rect{fill:var(--arp)}
.vip text,.tag text{fill:var(--on);font-family:ui-monospace,Menlo,Consolas,monospace;font-size:12px;font-weight:500}
.x{stroke:var(--bad);stroke-width:4} .cap{font-size:15px} .num{font-family:ui-monospace,Menlo,monospace;font-size:13px;fill:var(--muted)}
.c-req{fill:var(--req)} .c-rep{fill:var(--rep)} .c-arp{fill:var(--arp)} .c-bad{fill:var(--bad)}
.s-req{stroke:var(--req)} .s-rep{stroke:var(--rep)} .s-arp{stroke:var(--arp)} .s-bad{stroke:var(--bad)}
</style>"""

def node(y, name, ip, pod=None, nid=""):
    s = (f'<rect class="box" x="470" y="{y}" width="445" height="130" rx="10"/>'
         f'<text class="h" x="490" y="{y+28}">{name}</text><text class="mono" x="{490+len(name)*9+10}" y="{y+28}">{ip}</text>'
         f'<rect class="chip" x="490" y="{y+50}" width="100" height="40" rx="8"/><text x="506" y="{y+75}" font-size="13">speaker</text>'
         f'<rect class="chip" x="606" y="{y+50}" width="116" height="40" rx="8"/><text x="620" y="{y+75}" font-size="13">kube-proxy</text>')
    if pod:
        s += (f'<rect class="pod" x="740" y="{y+46}" width="150" height="48" rx="8"/><text x="754" y="{y+67}" font-size="13">pod web</text>'
              f'<text class="mono" x="754" y="{y+84}">{pod}</text>')
    else:
        s += f'<text class="sm" x="742" y="{y+75}">no app pod here</text>'
    return s

SCENE = (
    '<rect class="box" x="20" y="200" width="160" height="100" rx="10"/>'
    '<text class="h" x="40" y="232">Client</text><text class="mono" x="40" y="254">172.18.0.2</text>'
    '<text class="sm" x="40" y="276">outside the cluster</text>'
    '<rect class="box" x="250" y="222" width="130" height="56" rx="10"/>'
    '<text class="h" x="268" y="246">L2 network</text><text class="sm" x="268" y="266">same subnet</text>'
    '<path class="wire" d="M180 250 H250"/><path class="wire" d="M380 250 C 420 250, 420 115, 470 115"/>'
    '<path class="wire" d="M380 250 H470"/><path class="wire" d="M380 250 C 420 250, 420 405, 470 405"/>'
    '<rect class="frame" x="440" y="14" width="506" height="472" rx="14"/>'
    '<text class="mono" x="458" y="36">kubernetes cluster · MetalLB L2 mode</text>'
    '<path class="wire" d="M915 115 V405" stroke-dasharray="4 4"/>'
    '<text class="sm" transform="translate(936 300) rotate(-90)">pod network</text>'
    + node(50, "worker-1", "172.18.0.9", "10.244.1.3")
    + node(195, "worker-2", "172.18.0.10", "10.244.2.2")
    + node(340, "control-plane", "172.18.0.8")
)

def curve(a, b, c, d, n=16):
    out = []
    for i in range(n + 1):
        t = i / n; u = 1 - t
        out.append((u**3*a[0] + 3*u*u*t*b[0] + 3*u*t*t*c[0] + t**3*d[0], u**3*a[1] + 3*u*u*t*b[1] + 3*u*t*t*c[1] + t**3*d[1]))
    return out

P = dict(client=(180, 250), sw=(315, 250), swR=(380, 250), in1=(470, 115), in2=(470, 250), in3=(470, 405),
         sp1=(540, 120), sp2=(540, 265), sp3=(540, 410), kp1=(664, 120), kp2=(664, 265), pod1=(815, 120), pod2=(815, 265),
         bus2=(915, 265))
def to_node(n):
    if n == 1: return curve(P["swR"], (420, 250), (420, 115), P["in1"])
    if n == 3: return curve(P["swR"], (420, 250), (420, 405), P["in3"])
    return [P["swR"], P["in2"]]
cin = lambda n: [P["client"], P["sw"]] + to_node(n)
rev = lambda p: list(reversed(p))
R = dict(arp1=cin(1) + [P["sp1"]], arp2=cin(2) + [P["sp2"]], arp3=cin(3) + [P["sp3"]],
         req1=cin(1) + [P["kp1"]], req2=cin(2) + [P["kp2"]],
         hop12=[P["kp1"], (760, 120), (760, 160), (915, 160), P["bus2"], (890, 265), P["pod2"]],
         local1=[P["kp1"], P["pod1"]])

SCEN = {
  "cluster": ("Default: externalTrafficPolicy Cluster", "172.18.255.200", [
    ("The client asks the whole L2 network: who has 172.18.255.200?", [(R["arp1"], "arp", "ARP who-has .200"), (R["arp2"], "arp", None), (R["arp3"], "arp", None)], {}),
    ("Only worker-1 owns the IP, so only worker-1 answers with its MAC.", [(rev(R["arp1"]), "arp", ".200 is at 9e:7a:fb…")], {}),
    ("The request reaches worker-1. MetalLB's job ends here; kube-proxy takes over.", [(R["req1"], "req", "src 172.18.0.2 → .200:80")], {}),
    ("kube-proxy picks a pod on worker-2 and rewrites the source to worker-1's IP.", [(R["hop12"], "req", "src 172.18.0.9 (SNAT)")], {}),
    ("The pod replies to worker-1. It never saw the real client IP.", [(rev(R["hop12"]), "rep", "reply → 172.18.0.9")], {}),
    ("worker-1 undoes the rewrite and replies to the client from the VIP.", [(rev(R["req1"]), "rep", ".200 → 172.18.0.2")], {}),
  ]),
  "local": ("externalTrafficPolicy Local", "172.18.255.201", [
    ("With Local, only a node that runs a ready pod may announce the IP.", [(R["arp1"], "arp", "ARP who-has .201"), (R["arp2"], "arp", None), (R["arp3"], "arp", None)], {}),
    ("Both workers run a pod; worker-1 wins and answers. The control plane is never picked.", [(rev(R["arp1"]), "arp", ".201 is at 9e:7a:fb…")], {}),
    ("The request arrives at worker-1.", [(R["req1"], "req", "src 172.18.0.2 → .201:80")], {}),
    ("kube-proxy only uses the pod on this node. No hop, no source rewrite.", [(R["local1"], "req", "src 172.18.0.2 kept")], {}),
    ("The pod sees the real client IP, 172.18.0.2, and replies.", [(rev(R["local1"]), "rep", "reply → 172.18.0.2")], {}),
    ("The reply goes straight back to the client.", [(rev(R["req1"]), "rep", ".201 → 172.18.0.2")], {}),
  ]),
  "failover": ("Node failure in L2 mode", "172.18.255.200", [
    ("Normal state: worker-1 owns 172.18.255.200 and traffic flows through it.", [(R["req1"], "req", "src 172.18.0.2 → .200:80")], {}),
    ("worker-1 goes down. Traffic sent to its MAC now goes nowhere.", [(R["req1"][:-3], "bad", "no answer")], {"down": 1}),
    ("The speakers notice worker-1 is gone and pick a new owner: worker-2.", [], {"down": 1, "vip": 2}),
    ("worker-2 sends a gratuitous ARP: .200 now lives at my MAC.", [(rev(cin(2) + [P["sp2"]]), "arp", ".200 is at 22:02:df…")], {"down": 1, "vip": 2}),
    ("New requests go to worker-2 and reach its pod.", [(R["req2"] + [P["pod2"]], "req", "src 172.18.0.2 → .200:80")], {"down": 1, "vip": 2}),
    ("Replies flow again. In my tests the switch took 1–2 seconds after a clean stop.", [(rev(R["req2"] + [P["pod2"]]), "rep", ".200 → 172.18.0.2")], {"down": 1, "vip": 2}),
  ]),
}

def f(x): return f"{x:.4f}".rstrip("0").rstrip(".")

def opacity_anim(i, n, T):
    return multi_window({i}, n, T)

def multi_window(steps, n, T):
    """discrete opacity on for a set of step indexes"""
    k, v = ["0"], ["1" if 0 in steps else "0"]
    for i in range(1, n):
        k.append(f(i * STEP / T)); v.append("1" if i in steps else "0")
    return f'<animate attributeName="opacity" dur="{T}s" repeatCount="indefinite" calcMode="discrete" keyTimes="{";".join(k)}" values="{";".join(v)}"/>'

def build(key):
    title, vip, steps = SCEN[key]
    n = len(steps); T = round(n * STEP, 2)
    body = [SCENE]
    down = {i for i, s in enumerate(steps) if s[2].get("down")}
    vip2 = {i for i, s in enumerate(steps) if s[2].get("vip") == 2}
    vip1 = set(range(n)) - vip2
    if down:
        body.append(f'<g opacity="0">{multi_window(down, n, T)}<rect x="470" y="50" width="445" height="130" rx="10" fill="none" class="s-bad" stroke-width="2"/>'
                    '<path class="x" d="M480 60 L905 170 M905 60 L480 170"/></g>')
    for pos, idx in ((58, vip1), (203, vip2)):
        if not idx: continue
        anim = "" if len(idx) == n else multi_window(idx, n, T)
        body.append(f'<g class="vip" transform="translate(760 {pos})">{anim}<rect width="140" height="26" rx="13"/>'
                    f'<text x="70" y="17" text-anchor="middle">{vip}</text></g>')
    for i, (say, moves, _) in enumerate(steps):
        a0 = i * STEP / T; a1 = (i * STEP + MOVE) / T
        for pts, col, label in moves:
            d = "M" + " L".join(f"{x:.1f} {y:.1f}" for x, y in pts)
            kp = f'keyPoints="0;0;1;1" keyTimes="0;{f(a0)};{f(a1)};1" calcMode="linear"'
            mv = f'<animateMotion dur="{T}s" repeatCount="indefinite" path="{d}" {kp}/>'
            g = [f'<g opacity="0">{opacity_anim(i, n, T)}',
                 f'<path d="{d}" fill="none" class="s-{col}" stroke-width="2.5" stroke-opacity=".35" stroke-linecap="round" stroke-linejoin="round"/>',
                 f'<g>{mv}<circle r="9" class="c-{col}" opacity=".3"/><circle r="6" class="c-{col}"/>']
            if label:
                w = len(label) * 7.3 + 16
                dx = -w - 14 if max(x for x, _ in pts) > 880 else -w / 2
                g.append(f'<g class="tag" transform="translate({dx:.1f} -34)"><rect width="{w:.1f}" height="20" rx="5" class="c-{col}"/>'
                         f'<text x="8" y="14">{label}</text></g>')
            g.append('</g></g>')
            body.append("".join(g))
        body.append(f'<g opacity="0">{opacity_anim(i, n, T)}<text class="num" x="20" y="530">{i+1} / {n}</text>'
                    f'<text class="cap" x="70" y="530">{say}</text></g>')
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 560" width="960" height="560" role="img">'
           f'<title>MetalLB traffic flow: {title}</title>{STYLE}<rect class="bg" width="960" height="560" rx="12"/>'
           f'<text class="mono" x="20" y="36">{title}</text>' + "".join(body) + '</svg>')
    return svg

if __name__ == "__main__":
    out = Path(__file__).resolve().parent.parent / "docs"
    for k in SCEN:
        (out / f"traffic-{k}.svg").write_text(build(k))
        print("wrote", out / f"traffic-{k}.svg")
