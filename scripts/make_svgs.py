#!/usr/bin/env python3
"""Builds docs/traffic-*.svg: the MetalLB traffic flow as SMIL animations (they play on GitHub, no JS).

Also injects the same static diagram into HTML pages that carry <!-- scene:start --> / <!-- scene:end -->
markers:  python3 scripts/make_svgs.py --inject docs/flow.html
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from scene import scene, vip as vip_badge, C, ANCHORS as P

STEP, MOVE = 3.2, 2.0  # seconds per step, seconds a packet travels
COL = dict(req=C["req"], rep=C["rep"], arp=C["amber"], bad=C["red"])

def curve(a, b, c, d, n=16):
    out = []
    for i in range(n + 1):
        t = i / n; u = 1 - t
        out.append((u**3*a[0] + 3*u*u*t*b[0] + 3*u*t*t*c[0] + t**3*d[0], u**3*a[1] + 3*u*u*t*b[1] + 3*u*t*t*c[1] + t**3*d[1]))
    return out

def to_node(n):
    if n == 1: return curve(P["swR"], (436, 250), (432, 115), P["in1"])
    if n == 3: return curve(P["swR"], (436, 250), (432, 405), P["in3"])
    return [P["swR"], P["in2"]]
cin = lambda n: [P["client"], P["sw"]] + to_node(n)
rev = lambda p: list(reversed(p))
R = dict(arp1=cin(1) + [P["sp1"]], arp2=cin(2) + [P["sp2"]], arp3=cin(3) + [P["sp3"]],
         req1=cin(1) + [P["kp1"]], req2=cin(2) + [P["kp2"]],
         hop12=[P["kp1"], (766, 120), (766, 168), (915, 168), P["bus2"], (900, 265), P["pod2"]],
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
    body = [scene()]
    down = {i for i, s in enumerate(steps) if s[2].get("down")}
    vip2 = {i for i, s in enumerate(steps) if s[2].get("vip") == 2}
    vip1 = set(range(n)) - vip2
    if down:
        body.append(f'<g opacity="0">{multi_window(down, n, T)}<rect x="470" y="50" width="445" height="130" rx="12" fill="{C["red"]}" fill-opacity=".08" stroke="{C["red"]}" stroke-width="2.5"/>'
                    f'<path d="M482 62 L903 168 M903 62 L482 168" stroke="{C["red"]}" stroke-width="4" stroke-linecap="round"/></g>')
    for pos, idx in ((58, vip1), (203, vip2)):
        if not idx: continue
        anim = "" if len(idx) == n else multi_window(idx, n, T)
        badge = vip_badge(760, pos, vip)
        body.append(badge.replace('<rect', anim + '<rect', 1) if anim else badge)
    for i, (say, moves, _) in enumerate(steps):
        a0 = i * STEP / T; a1 = (i * STEP + MOVE) / T
        for pts, col, label in moves:
            c = COL[col]
            d = "M" + " L".join(f"{x:.1f} {y:.1f}" for x, y in pts)
            kp = f'keyPoints="0;0;1;1" keyTimes="0;{f(a0)};{f(a1)};1" calcMode="linear"'
            mv = f'<animateMotion dur="{T}s" repeatCount="indefinite" path="{d}" {kp}/>'
            g = [f'<g opacity="0">{opacity_anim(i, n, T)}',
                 f'<path d="{d}" fill="none" stroke="{c}" stroke-width="5" stroke-opacity=".35" filter="url(#nxsoft)" stroke-linecap="round" stroke-linejoin="round"/>',
                 f'<path d="{d}" fill="none" stroke="{c}" stroke-width="2" stroke-opacity=".8" stroke-dasharray="7 6" stroke-linecap="round" stroke-linejoin="round"/>',
                 f'<g>{mv}<circle r="12" fill="{c}" opacity=".55" filter="url(#nxglow)"/><circle r="6" fill="{c}"/><circle r="2.5" fill="#fff"/>']
            if label:
                w = len(label) * 7.4 + 18
                dx = -w - 14 if max(x for x, _ in pts) > 880 else -w / 2
                g.append(f'<g class="tag" transform="translate({dx:.1f} -36)"><rect width="{w:.1f}" height="22" rx="11" fill="{c}" opacity=".6" filter="url(#nxsoft)"/>'
                         f'<rect width="{w:.1f}" height="22" rx="11" fill="{c}"/><text x="9" y="15.5">{label}</text></g>')
            g.append('</g></g>')
            body.append("".join(g))
        body.append(f'<g opacity="0">{opacity_anim(i, n, T)}'
                    f'<rect x="20" y="512" width="54" height="30" rx="15" fill="{C["chip"]}" stroke="{C["blue"]}"/>'
                    f'<text x="47" y="532" text-anchor="middle" font-weight="700" font-size="14" fill="{C["blue"]}">{i+1} / {n}</text>'
                    f'<text x="88" y="532" font-size="15.5">{say}</text></g>')
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" class="nx" viewBox="0 0 960 560" width="960" height="560" role="img">'
           f'<title>MetalLB traffic flow: {title}</title><rect width="960" height="560" rx="14" fill="{C["bg"]}"/>'
           + "".join(body) +
           f'<text x="20" y="44" font-weight="700" font-size="14" fill="{C["muted"]}">{title.upper()}</text></svg>')
    return svg

def inject(path):
    p = Path(path); s = p.read_text()
    a, b = "<!-- scene:start -->", "<!-- scene:end -->"
    i, j = s.index(a) + len(a), s.index(b)
    p.write_text(s[:i] + scene() + vip_badge(760, 58, "172.18.255.200", gid="vip") + '<g id="fx"></g>' + s[j:])
    print("injected scene into", p)

if __name__ == "__main__":
    if sys.argv[1:2] == ["--inject"]:
        for p in sys.argv[2:]: inject(p)
        sys.exit()
    out = Path(__file__).resolve().parent.parent / "docs"
    for k in SCEN:
        (out / f"traffic-{k}.svg").write_text(build(k))
        print("wrote", out / f"traffic-{k}.svg")
