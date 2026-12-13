#!/usr/bin/env python3
"""Independent audit of mp_budavar against COD2_CUSTOM_MAP_PITFALLS_KNOWLEDGE_BASE.md."""
import struct, re, zipfile, os, sys, json, collections, math

ROOT = "/home/antigravity/cod2_budavar"
BSP = f"{ROOT}/iwd_staging/maps/mp/mp_budavar.d3dbsp"
IWD = sys.argv[1] if len(sys.argv) > 1 else f"{ROOT}/zzz_mp_budavar.iwd"
MAPF = f"{ROOT}/map_source/mp_budavar.map"
res = []


def R(item, status, msg):
    res.append((item, status, msg))
    print(f"[{status:4}] {item:6} {msg}")


d = open(BSP, "rb").read()
ident, ver = d[:4], struct.unpack_from("<I", d, 4)[0]
R("II.1", "PASS" if ident == b"IBSP" and ver == 4 else "FAIL", f"ident={ident} version={ver}")
L = [struct.unpack_from("<II", d, 8 + i * 8) for i in range(39)]  # (len, ofs)
bad = [(i, l, o) for i, (l, o) in enumerate(L) if o < 320 or o % 4 or o + l > len(d)]
R("II.2", "FAIL" if bad else "PASS", f"39 lumps, offset>=320 & %4==0 & in-file; bad={bad}")
REC = {0: 72, 2: 8, 3: 24, 4: 16, 5: 8, 6: 4, 7: 16, 8: 68, 9: 2, 25: 36, 26: 36, 27: 4, 28: 4, 35: 48}
badsz = [(i, L[i][0], r) for i, r in REC.items() if L[i][0] % r]
lb_pages = L[1][0] / (4 << 20)
R("II.3a", "FAIL" if badsz or lb_pages != int(lb_pages) else "PASS",
  f"record-size divisibility bad={badsz}; lightbytes={lb_pages} pages")


def lump(i):
    l, o = L[i]
    return d[o:o + l]


mats = [(m[:64].split(b"\0")[0].decode("latin1"),) + struct.unpack_from("<II", m, 64)
        for m in (lump(0)[k:k + 72] for k in range(0, L[0][0], 72))]
matnames = [m[0] for m in mats]
skies = sorted({m for m in matnames if m.startswith("sky")})
R("IV.1", "PASS" if len(mats) < 1024 else "FAIL", f"{len(mats)} BSP materials (<1024 global)")
R("V.4", "PASS" if len(skies) <= 1 else "FAIL", f"sky shaders: {skies}")

soups = [struct.unpack_from("<HBBIHHI", lump(7), k) for k in range(0, L[7][0], 16)]
maxlm = max((s[1] for s in soups if s[1] != 31), default=-1)
R("II.3b", "PASS" if maxlm + 1 == lb_pages else "FAIL", f"lightmap pages={int(lb_pages)} max lm idx={maxlm}")
big = [(i, s[4], s[5]) for i, s in enumerate(soups) if s[5] > 28000 or s[4] > 10000]
R("II.4", "FAIL" if big else "PASS",
  f"{len(soups)} soups, max indexCount={max(s[5] for s in soups)}, max vertCount={max(s[4] for s in soups)}; over={big[:5]}")
lmnone = [(i, matnames[s[0]]) for i, s in enumerate(soups) if s[1] == 31 and not matnames[s[0]].startswith("sky")]
R("II.5", "FAIL" if lmnone else "PASS", f"LIGHTMAP_NONE on non-sky soups: {lmnone[:5]}")
oob = [i for i, s in enumerate(soups) if s[3] + s[4] > L[8][0] // 68 or s[6] + s[5] > L[9][0] // 2 or s[0] >= len(mats)]
R("II.3c", "FAIL" if oob else "PASS", f"soup vert/index/material ranges in bounds; bad={oob[:5]}")

# Lightmap alpha: each 4 MiB page = 512x512 RGBA x4 planes? check the byte distribution of every 4th byte
lbb = lump(1)
alpha = lbb[3::4]
cnt255 = alpha.count(255)
R("II.6b", "WARN" if cnt255 == len(alpha) else "PASS", f"lightmap alpha bytes =255: {100*cnt255/len(alpha):.1f}%")

# Lightgrid
lg = lump(2)
ents_lg = [struct.unpack_from("<IBBH", lg, k) for k in range(0, len(lg), 8)]
keys = [(e[0], e[1] & 0xFE) for e in ents_lg]
srt = all(keys[i] <= keys[i + 1] for i in range(len(keys) - 1))
low2 = sum(1 for e in ents_lg if e[1] & 2)
ncol = L[3][0] // 24
badc = sum(1 for e in ents_lg if e[3] >= ncol)
R("II.7", "PASS" if srt and not low2 and not badc and ents_lg else "FAIL",
  f"{len(ents_lg)} pts sorted={srt} low&2={low2} colorIdx-oob={badc} colors={ncol}")
if ncol < 16:
    R("II.7b", "WARN", f"only {ncol} distinct lightgrid colors -> player/weapon lighting is flat (cosmetic)")

# Brushes
planes = [struct.unpack_from("<4f", lump(4), k) for k in range(0, L[4][0], 16)]
brushes = [struct.unpack_from("<HH", lump(6), k) for k in range(0, L[6][0], 4)]
sides_raw = lump(5)
CONT_MASK = ~(0x20000000 | 0x4) & 0xFFFFFFFF
si = 0; bbad = []; thin = []; bboxes = []
for bi, (ns, mid) in enumerate(brushes):
    if ns < 6:
        bbad.append((bi, "ns<6"))
    b = [struct.unpack_from("<f", sides_raw, (si + k) * 8)[0] for k in range(6)]
    # order: -x? CoD2 axial order is minx,maxx,miny,maxy,minz,maxz (cm_load_obj)
    extra = [struct.unpack_from("<i", sides_raw, (si + k) * 8)[0] for k in range(6, ns)]
    if any(p < 0 or p >= len(planes) for p in extra):
        bbad.append((bi, "plane oob"))
    cont = mats[mid][2] & CONT_MASK if mid < len(mats) else 0
    if cont == 0:
        bbad.append((bi, f"contents=0 ({matnames[mid] if mid < len(mats) else mid})"))
    bboxes.append((b, extra, mats[mid][2] if mid < len(mats) else 0, matnames[mid] if mid < len(mats) else "?"))
    si += ns
R("II.8", "FAIL" if bbad or si * 8 != L[5][0] else "PASS",
  f"{len(brushes)} brushes, sides used {si}/{L[5][0]//8}; bad={bbad[:6]}")
# detect axial order
b0 = bboxes[0][0]
order = "minmax-pairs" if b0[0] <= b0[1] and b0[2] <= b0[3] and b0[4] <= b0[5] else "unknown"
def bb(b):
    if order == "minmax-pairs":
        return (b[0], b[2], b[4]), (b[1], b[3], b[5])
    return (b[0], b[1], b[2]), (b[3], b[4], b[5])
inv = [i for i, (b, *_r) in enumerate(bboxes) if any(bb(b)[1][k] - bb(b)[0][k] < 1.0 for k in range(3))]
R("I.6", "FAIL" if inv else "PASS", f"axial order={order}; brushes with AABB dim <1u: {len(inv)} {inv[:5]}")

nn = L[25][0] // 36; nl = L[26][0] // 36
R("I.8", "PASS" if nn <= 32767 and nl <= 32768 else "FAIL", f"nodes={nn} leafs={nl}")
nmodels = L[35][0] // 48
R("VI.models", "PASS" if nmodels <= 1023 else "FAIL", f"inline models={nmodels}")
vis = lump(36)
if len(vis) == 0:
    R("I.10", "PASS", "PVS empty (allowed)")
else:
    nvec, sz = struct.unpack_from("<ii", vis, 0)
    R("I.10", "PASS" if len(vis) == 8 + nvec * sz else "FAIL", f"PVS len={len(vis)} numClusters={nvec} rowBytes={sz}")

# ---------------- Entities -----------------
el = lump(37)
R("III.11a", "PASS" if el.endswith(b"\0") else "WARN", "entity lump NUL terminated")
nonascii = [b for b in el if b > 127]
R("III.11b", "FAIL" if nonascii else "PASS", f"non-ASCII bytes in entities: {len(nonascii)}")
txt = el.rstrip(b"\0").decode("latin1")
blocks = re.findall(r"\{(.*?)\}", txt, re.S)
ents = [re.findall(r'"([^"]*)"\s+"([^"]*)"', b) for b in blocks]
first_ok = ents[0][0] == ("classname", "worldspawn")
cls_first = [i for i, e in enumerate(ents) if not e or e[0][0] != "classname"]
many = [i for i, e in enumerate(ents) if len(e) >= 64]
dup = [i for i, e in enumerate(ents) if len({k for k, _ in e}) != len(e)]
R("III.11c", "PASS" if first_ok and not cls_first and not many and not dup else "FAIL",
  f"worldspawn first={first_ok}; classname-not-first={cls_first[:5]}; >=64 keys={many}; dup keys={dup[:5]}")
E = [dict(e) for e in ents]
cc = collections.Counter(e["classname"] for e in E)
need = ["mp_dm_spawn", "mp_tdm_spawn", "mp_sd_spawn_attacker", "mp_sd_spawn_defender", "mp_ctf_spawn_allied", "mp_ctf_spawn_axis"]
R("III.4", "PASS" if all(cc[n] >= 2 for n in need) else "FAIL", ", ".join(f"{n}={cc[n]}" for n in need))
R("III.5", "PASS" if cc["mp_global_intermission"] >= 1 else "FAIL", f"mp_global_intermission={cc['mp_global_intermission']}")
for tn in ("bombzone", "bombtrigger", "allied_flag", "axis_flag"):
    es = [e for e in E if e.get("targetname") == tn]
    ok = es and all("origin" in e and "model" in e and e["model"].startswith("*") for e in es)
    R("III.7", "PASS" if ok else "FAIL", f"{tn}: n={len(es)} origin+brushmodel={bool(ok)} " +
      "; ".join(f"{e.get('script_label','')}@{e.get('origin')}" for e in es))
models_l = [struct.unpack_from("<6f6I", lump(35), k * 48) for k in range(L[35][0] // 48)]
for e in E:
    m_ = e.get("model", "")
    if m_.startswith("*"):
        mi = int(m_[1:]); mn6 = models_l[mi]
        o = [float(v) for v in e.get("origin", "0 0 0").split()]
        ctr = [(mn6[k] + mn6[k + 3]) / 2 for k in range(3)]
        world = [o[k] + ctr[k] for k in range(3)]
        local_ok = all(mn6[k] - 1 <= 0 <= mn6[k + 3] + 1 for k in range(3)) if any(o) else True
        R("III.7c", "PASS" if local_ok else "FAIL",
          f"{e.get('targetname')} {m_}: origin={o} local bounds={mn6[:3]}..{mn6[3:6]} -> effective world centre={world}")
bz = [e for e in E if e.get("targetname") == "bombzone"]
labels = sorted(e.get("script_label") for e in bz)
R("III.7b", "PASS" if labels == ["A", "B"] else "FAIL", f"bombzone labels={labels}")
zero = [e["classname"] for e in E if e.get("origin", "").split() and all(float(v) == 0 for v in e["origin"].split())]
R("I.2", "FAIL" if zero else "PASS", f"entities at (0,0,0): {zero}")
sp = [e["classname"] for e in E if re.match(r"(node_|actor_|info_player|script_vehicle)", e["classname"])]
R("III.10", "PASS" if not sp and len(E) < 400 else "FAIL", f"{len(E)} map entities; SP node/actor={sp}")
mm = [e for e in E if e["classname"] in ("misc_model", "script_model")]
noprefix = [e.get("model") for e in mm if not e.get("model", "").startswith("xmodel/")]
uniq = sorted({e.get("model") for e in mm})
scale0 = [e.get("model") for e in mm if "modelscale" in e and float(e["modelscale"]) <= 0]
R("V.1", "PASS" if not noprefix else "FAIL", f"{len(mm)} models; missing xmodel/ prefix={noprefix}")
R("III.10b", "PASS" if len(uniq) < 35 and not scale0 else "FAIL", f"unique xmodels={len(uniq)}; modelscale<=0={scale0}")
stock_models = set()
try:
    stock_models = {s.lower() for s in json.load(open(f"{ROOT}/reference_data/cod2_lists/xmodels.json"))} if os.path.exists(f"{ROOT}/reference_data/cod2_lists/xmodels.json") else set()
except Exception:
    pass

# ---------------- spawn clearance vs collision brushes -----------------
solid = []
for b, extra, cflags, mname in bboxes:
    if not (cflags & 1) or (cflags & 0x4 and not cflags & 1):
        continue
    mn, mx = bb(b)
    pl = [planes[p] for p in extra]
    solid.append((mn, mx, pl, mname))


def box_hits(lo, hi):
    hits = []
    for mn, mx, pl, mname in solid:
        if any(hi[k] <= mn[k] or lo[k] >= mx[k] for k in range(3)):
            continue
        out = False
        for nx, ny, nz, dd in pl:
            # minimal projection of the box onto plane normal
            px = lo[0] if nx > 0 else hi[0]
            py = lo[1] if ny > 0 else hi[1]
            pz = lo[2] if nz > 0 else hi[2]
            if nx * px + ny * py + nz * pz - dd >= 0:
                out = True; break
        if not out:
            hits.append((mname, mn, mx))
    return hits

sclasses = need
bad_wall = []; bad_floor = []
for e in E:
    if e["classname"] not in sclasses:
        continue
    x, y, z = map(float, e["origin"].split())
    if box_hits((x - 16, y - 16, z + 1), (x + 16, y + 16, z + 70)):
        bad_wall.append((e["classname"], (x, y, z), box_hits((x - 16, y - 16, z + 1), (x + 16, y + 16, z + 70))[0][0]))
    if not box_hits((x - 4, y - 4, z - 24), (x + 4, y + 4, z + 0.5)):
        bad_floor.append((e["classname"], (x, y, z)))
R("III.6a", "FAIL" if bad_wall else "PASS", f"spawns whose 32x32x70 box (16u clearance) hits solid: {len(bad_wall)} {bad_wall[:6]}")
R("III.6b", "FAIL" if bad_floor else "PASS", f"spawns without collidable floor within 24u below: {len(bad_floor)} {bad_floor[:6]}")
for e in E:
    if "origin" in e and e["classname"] not in ("worldspawn",) and not e.get("model", "").startswith("*"):
        x, y, z = map(float, e["origin"].split())
        if box_hits((x - .1, y - .1, z + .9), (x + .1, y + .1, z + 1.1)) and e["classname"] != "misc_model":
            R("I.2b", "FAIL", f"{e['classname']} origin+1 inside solid @({x},{y},{z})")

# ---------------- .map checks -----------------
mtxt = open(MAPF, encoding="latin1").read()
R("I.7", "PASS" if "patchDef" not in mtxt else "WARN", f"patchDef count={mtxt.count('patchDef')}")
ws_end = mtxt.find("// entity 1")
R("I.9", "PASS" if not re.search(r"\) origin ", mtxt[:ws_end]) else "FAIL",
  f"origin brushes in worldspawn: {len(re.findall(r'[)] origin ', mtxt[:ws_end]))}; in brush entities: {len(re.findall(r'[)] origin ', mtxt[ws_end:]))//6}")

# ---------------- IWD -----------------
z = zipfile.ZipFile(IWD)
names = z.namelist()
nondef = [i.filename for i in z.infolist() if i.compress_type != zipfile.ZIP_DEFLATED and not i.filename.endswith("/")]
upper = [n for n in names if n != n.lower() or " " in n]
R("IV.6", "PASS" if not nondef else "FAIL", f"{len(names)} entries; non-deflate={nondef[:5]}")
R("IV.7", "PASS" if not upper else "FAIL", f"uppercase/space names={upper[:5]}; iwd name={os.path.basename(IWD)}")
stock_dirs = re.compile(r"^(maps/mp/gametypes/|maps/mp/_|animtrees/|mp/gametypes)")
over = [n for n in names if stock_dirs.match(n)]
R("IV.5", "PASS" if not over else "FAIL", f"stock override paths={over}")
long = [n for n in names if n.startswith("images/") and len(n) >= 64]
R("IV.3a", "PASS" if not long else "FAIL", f"image paths >=64 chars: {long}")
badiwi = []
for n in names:
    if not n.endswith(".iwi"):
        continue
    b = z.read(n)
    if b[:3] != b"IWi" or b[3] != 5:
        badiwi.append((n, "hdr")); continue
    fmt, usage, w, h, dep = struct.unpack_from("<BBHHH", b, 4)
    ofs = struct.unpack_from("<4I", b, 12)
    if w & (w - 1) or h & (h - 1):
        badiwi.append((n, f"npot {w}x{h}"))
    if ofs[0] != len(b):
        badiwi.append((n, f"mip0 ofs {ofs[0]} != size {len(b)}"))
R("IV.3b", "PASS" if not badiwi else "FAIL", f"{sum(n.endswith('.iwi') for n in names)} iwi; bad={badiwi[:5]}")
# materials referenced by BSP must exist in iwd or be stock
stock_mat = {x["name"].lower() for x in json.load(open(f"{ROOT}/reference_data/cod2_lists/materials.json")) if isinstance(x, dict) and "name" in x}
missing = [m for m in matnames if f"materials/{m}" not in names and m.lower() not in stock_mat]
R("IV.4", "PASS" if not missing else "WARN", f"BSP materials neither in iwd nor stock list: {missing}")

# techsets used + DX7
techs = collections.Counter()
for n in names:
    if n.startswith("materials/"):
        b = z.read(n)
        for t in ("phong_replace", "phong_blend", "phong_add", "2d", "default", "sky"):
            pass
        ts = re.findall(rb"(phong_[a-z_]+|2d|unlit_[a-z_]+|sky)\x00", b)
        for t in ts:
            techs[t.decode()] += 1
dx7 = open("/tmp/vcod_mat.md", encoding="utf8").read() if os.path.exists("/tmp/vcod_mat.md") else ""
sec = dx7[dx7.find("dx7 fallback"):]
miss7 = [t for t in techs if t not in sec[:40000]]
R("IV.2", "PASS" if not miss7 else "WARN", f"techsets {dict(techs)}; not found in vcod dx7 section: {miss7}")

# ---------------- GSC -----------------
g = z.read("maps/mp/mp_budavar.gsc").decode("latin1")
fx = z.read("maps/mp/mp_budavar_fx.gsc").decode("latin1")
i_fx, i_load = g.find("_fx::main"), g.find("_load::main")
R("III.3", "PASS" if 0 <= i_fx < i_load else "FAIL", "_fx::main() before _load::main()")
loops = re.findall(r"(while\s*\(|for\s*\()", g + fx)
waits = re.findall(r"\bwait\b", g + fx)
R("III.2", "PASS" if not loops or waits else "FAIL", f"loops={len(loops)} waits={len(waits)}")
lfx = re.findall(r'loadfx\s*\(\s*"([^"]+)"', fx, re.I)
burg = open(f"{ROOT}/reference_data/gsc_samples/mp_burgundy_fx.gsc").read()
R("IV.4b", "PASS" if all(f in burg for f in lfx) else "WARN", f"all loadfx used by stock MP mp_burgundy: {[f in burg for f in lfx]}")
R("III.9", "PASS" if len(set(lfx)) < 10 else "FAIL", f"loadfx={lfx}")
lp = re.findall(r"loopfx\s*\(([^;]*)\);", fx)
R("III.11d", "PASS" if all(p.count("(") >= 2 or p.count(",") >= 3 for p in lp) else "FAIL", f"loopfx calls={len(lp)} (4th up-vector arg)")
models_gsc = re.findall(r'(?:precacheModel|setModel)\s*\(\s*"([^"]+)"', g + fx, re.I)
R("V.1b", "PASS" if all(m.startswith("xmodel/") for m in models_gsc) else "FAIL", f"GSC model refs={models_gsc}")
hq = "hq" in g and g.count("spawn(") + g.count("spawn (") >= 5
R("III.8", "PASS" if hq and "hqradio" not in txt else "FAIL", f"HQ radios spawned in GSC={hq}; in BSP={'hqradio' in txt}")
nondefd = re.findall(r"level\.\w+\s*\[", g)
R("III.1", "INFO", f"GSC lines={g.count(chr(10))}; requires in-game test with developer 1/logfile 2")
for n in ("mp/mp_budavar.arena", "sun/mp_budavar.sun", "maps/mp/mp_budavar.csv"):
    b = z.read(n)
    R("IV.8", "PASS" if all(c < 128 for c in b) and b.strip() else "FAIL", f"{n} ascii={all(c<128 for c in b)} size={len(b)}")

print("\nSUMMARY:", collections.Counter(s for _, s, _ in res))
