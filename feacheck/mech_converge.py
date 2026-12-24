"""Mechanical içinde (IronPython 2.7) çalışan yakınsama scripti.

Kullanıcının kurduğu analize DOKUNMAZ: sadece global eleman boyutunu değiştirir, çözer,
sonuçları okur. Eksik sonuç nesnesi (Equivalent Stress, Total Deformation, Force Reaction)
varsa "FEACHECK_" önekiyle ekler ve sonunda siler.
Sadece ASCII, f-string yok, json modülü yok.
"""

TEMPLATE = r'''
Model = ExtAPI.DataModel.Project.Model   # Project.Open sonrasi global Model eski projeyi gosterir
DataModel = ExtAPI.DataModel
CFG = __CFG_LITERAL__
# CFG_END

# Mechanical konsolu hata ayiklama icin her satiri izler (sys.settrace); bu Python adimlarini ~1000 kat
# yavaslatir (hiz testi 4: dongu turu 0,13 ms -> ~0). Kosu boyunca kapatilir, sonda geri yuklenir.
import sys as _sys
_TRACE = None
try:
    _TRACE = _sys.gettrace()
    _sys.settrace(None)
except Exception:
    pass


def _trace_restore():
    if _TRACE is not None:
        try:
            _sys.settrace(_TRACE)
        except Exception:
            pass

try:
    _STR = basestring
except NameError:
    _STR = str


def _jstr(s):
    out = []
    for ch in s:
        o = ord(ch)
        if ch == '"':
            out.append('\\"')
        elif ch == '\\':
            out.append('\\\\')
        elif o < 32 or o > 126:
            out.append('\\u%04x' % o)
        else:
            out.append(ch)
    return '"' + "".join(out) + '"'


def tojson(o):
    if o is None:
        return "null"
    if o is True:
        return "true"
    if o is False:
        return "false"
    if isinstance(o, _STR):
        return _jstr(o)
    if isinstance(o, dict):
        return "{" + ", ".join([_jstr(str(k)) + ": " + tojson(v) for k, v in o.items()]) + "}"
    if isinstance(o, (list, tuple)):
        return "[" + ", ".join([tojson(v) for v in o]) + "]"
    if isinstance(o, float):
        if o != o or o in (float("inf"), float("-inf")):
            return "null"
        return repr(o)
    if isinstance(o, int):
        return str(o)
    t = type(o).__name__
    if t in ("Int16", "Int64", "UInt16", "UInt32", "UInt64", "long", "Decimal"):
        return str(o)
    if t in ("Single", "Double"):
        return repr(float(str(o).replace(",", ".")))
    return _jstr(str(o))


R = {"ok": False, "errors": [], "warnings": [], "levels": []}


def warn(m):
    R["warnings"].append(m)


def now_s():
    """Saniye cinsinden saat (sure olcumu icin)."""
    try:
        import time
        return time.time()
    except Exception:
        from System import DateTime
        return DateTime.Now.Ticks / 1e7


def solver_messages(n=5):
    """Cozum basarisiz olunca Mechanical'in son hata/uyari mesajlari (rapora tasinir). API surume gore
    degisebildigi icin her adim korumali; okunamazsa bos liste."""
    out = []
    try:
        for m in list(ExtAPI.Application.Messages)[-20:]:
            sev = str(getattr(m, "Severity", ""))
            if "Info" in sev:
                continue
            txt = getattr(m, "DisplayString", None) or getattr(m, "Message", None) or str(m)
            out.append(("%s: %s" % (sev, txt)).strip(": ")[:400])
    except Exception:
        return []
    return out[-n:]


# Simetri duzlemi gibi kullanilan mesnet: tekillik kaynagi degil, disl. bolgesine ve tekillik yuzlerine girmez.
SYMMETRY_TYPES = ("FrictionlessSupport",)
# Duzgun yayili basinc sinirli gerilme uretir (Lame, Boussinesq yamasi); tekil sinir sarti degildir. Kor set (02.12):
# ic basincli silindirde tepe basinc yuzunde -> "mesnet bolgesinde tepe" yanlis alarmi verdi.
SMOOTH_TYPES = ("Pressure", "HydrostaticPressure")
SUPPORT_TYPES = ("FixedSupport", "Displacement", "CylindricalSupport", "FrictionlessSupport",
                 "CompressionOnlySupport", "RemoteDisplacement", "ElasticSupport")
LOAD_TYPES = ("Force", "Pressure", "Moment", "BoltPretension", "RemoteForce", "Bearing")
# Kutle/atalet ve termal yukler: denge kontrolunu atlatir, "yuk yok" uyarisini susturur.
BODY_LOAD_TYPES = ("EarthGravity", "Acceleration", "RotationalVelocity", "ThermalCondition",
                   "HydrostaticPressure", "LineForce")
# Not: Mechanical editoru yakalanan hatalarda bile duruyor; bu yuzden try/except yerine
# once kontrol (getattr, tip adi) kullaniliyor.


def num(x):
    return float(getattr(x, "Value", x))


def q_mm(qv):
    """Quantity -> sayi (aktif birim sistemi NMM)."""
    return float(qv.Value)


def active_analysis():
    """Agacta secili nesnenin ait oldugu analiz NESNESI (ayni isimli analizler karismasin)."""
    o = ExtAPI.DataModel.Tree.FirstActiveObject
    k = 0
    while o is not None and k < 20:
        if type(o).__name__ == "Analysis":
            return o
        o = getattr(o, "Parent", None)
        k += 1
    return None


def _first_number(o, depth=0):
    """Ic ice liste/sozluk icindeki ilk sayiyi ve varsa birim metnini bulur."""
    if depth > 4 or o is None:
        return None, None
    if isinstance(o, (int, float)) and not isinstance(o, bool):
        return float(o), None
    if isinstance(o, _STR):
        return None, o
    items = list(o.values()) if hasattr(o, "values") and hasattr(o, "keys") else (list(o) if hasattr(o, "__iter__") else [])
    unit = None
    for it in items:
        v, u = _first_number(it, depth + 1)
        if u and unit is None:
            unit = u
        if v is not None:
            return v, unit
    return None, unit


# Ansys Engineering Data varsayilan kutuphanesi, Tensile Yield Strength [MPa]
YIELD_LIB = {"Structural Steel": 250.0, "Aluminum Alloy": 280.0, "Titanium Alloy": 930.0,
             "Stainless Steel": 207.0, "Copper Alloy": 280.0}


def read_yield_mpa():
    """Engineering Data'dan 'Tensile Yield Strength' okur (2024R1 Material API). Bulamazsa None."""
    names = []
    for b in Model.Geometry.GetChildren(DataModelObjectCategory.Body, True):
        if not b.Suppressed:
            nm = str(b.Material)
            if nm not in names:
                names.append(nm)
    R["materials"] = names
    getter = getattr(Model.Materials, "GetEngineeringDataMaterial", None)
    matmod = getattr(getattr(Ansys, "Mechanical", None), "Material", None)
    byname = getattr(matmod, "GetMaterialPropertyByName", None) if matmod is not None else None
    if getter is None or byname is None:
        return None
    vals = []
    for nm in names:
        ed = getter(nm)
        if ed is None:
            continue
        prop = byname(ed, "Tensile Yield Strength")
        v, unit = _first_number(prop)
        if v is None:
            continue
        u = (unit or "").strip()
        if u == "Pa" or (not u and v > 1e5):
            v = v * 1e-6
        elif u in ("kPa",):
            v = v * 1e-3
        elif u in ("psi",):
            v = v * 0.00689476
        vals.append(v)
    return min(vals) if vals else None


def pick_analysis():
    name = CFG.get("analysis")
    for a in Model.Analyses:
        if name is None or a.Name == name:
            return a
    return None


def children_of(obj, typename):
    out = []
    for c in obj.Children:
        if type(c).__name__ == typename:
            out.append(c)
    return out


def bc_face_ids(analysis):
    """Mesnet/yuk nesnelerinin geometri yuz kimlikleri (tekillik bolgesi icin)."""
    ids = {}
    for c in analysis.Children:
        t = type(c).__name__
        if t not in SUPPORT_TYPES and t not in LOAD_TYPES:
            continue
        if getattr(c, "Suppressed", False):
            continue
        loc = getattr(c, "Location", None)
        if loc is not None and type(loc).__name__ == "NamedSelection":
            loc = getattr(loc, "Location", None)
        sel_ids = list(getattr(loc, "Ids", None) or []) if loc is not None else []
        for i in sel_ids:
            ids.setdefault(t, []).append(i)
    return ids


def plane_normal(ent):
    """Duz yuzun birim normali (isaret onemsiz). Once API, olmazsa uc koseden capraz carpim; okunamazsa None.
    Surtunmesiz mesnet yalniz normal yonde kuvvet tasir; teget tepki paylasilan kenar dugumlerinin cift sayimidir."""
    n = None
    try:
        n = [float(v) for v in ent.NormalAtParam(0.5, 0.5)]
    except Exception:
        n = None
    if not n or len(n) != 3:
        try:
            pts = [(float(v.X), float(v.Y), float(v.Z)) for v in list(ent.Vertices)[:12]]
            n = None
            for i in range(1, len(pts)):
                for j in range(i + 1, len(pts)):
                    a_ = [pts[i][k] - pts[0][k] for k in range(3)]
                    b_ = [pts[j][k] - pts[0][k] for k in range(3)]
                    c_ = [a_[1] * b_[2] - a_[2] * b_[1], a_[2] * b_[0] - a_[0] * b_[2], a_[0] * b_[1] - a_[1] * b_[0]]
                    if sum(x * x for x in c_) > 1e-12 * (sum(x * x for x in a_) * sum(x * x for x in b_) + 1e-30):
                        n = c_
                        break
                if n:
                    break
        except Exception:
            n = None
    if not n:
        return None
    m = sum(x * x for x in n) ** 0.5
    return [round(x / m, 6) for x in n] if m > 0 else None


def faces_of(loc, sc, geo, limit=20):
    """Bir konum (Location/NamedSelection) icindeki yuzlerin merkezi (mm), alani, yuzey tipi ve kenar yaricaplari."""
    if loc is not None and type(loc).__name__ == "NamedSelection":
        loc = getattr(loc, "Location", None)
    ids = list(getattr(loc, "Ids", None) or []) if loc is not None else []
    faces = []
    for i in ids[:limit]:
        ent = geo.GeoEntityById(i)
        cen = getattr(ent, "Centroid", None) if ent is not None else None
        if cen is None:
            continue
        cl = [float(v) * sc for v in cen]
        if len(cl) != 3:
            continue
        area = getattr(ent, "Area", None)
        rec = {"id": i, "c": [round(v, 2) for v in cl],
               "area_mm2": round(float(area) * sc * sc, 1) if area is not None else None,
               "surface": str(getattr(ent, "SurfaceType", ""))}
        rr = []
        for ed in list(getattr(ent, "Edges", None) or []):
            r = getattr(ed, "Radius", None)
            if r is not None and float(r) > 0:
                rr.append(round(float(r) * sc, 3))
        if rr:
            rec["edge_radii_mm"] = sorted(set(rr))[:4]
        try:
            # Saint-Venant: etki bolgesinin boyu yuzun EN BUYUK boyutudur (kose noktalari arasi en buyuk uzaklik)
            vp = [(float(v.X) * sc, float(v.Y) * sc, float(v.Z) * sc) for v in list(ent.Vertices)[:24]]
            sp = 0.0
            for i_ in range(len(vp)):
                for j_ in range(i_ + 1, len(vp)):
                    sp = max(sp, sum([(vp[i_][k] - vp[j_][k]) ** 2 for k in range(3)]) ** 0.5)
            # Kapali daire kenarli yuz (boru ucu halkasi, mil ucu diski): kose noktasi 0-2 tane, aciklik dikis
            # noktalarindan (ro-ri) okunur. Kor set 2 (02.12): 40/30 boru ucunda 5 mm cikti; gercek boy cap = 2r.
            if rr and len(vp) <= 2:
                sp = max(sp, 2.0 * max(rr))
            if len(vp) <= 2:
                # Kapali dis bukey egri: cevre <= pi * cap (Barbier) -> cevre/pi capin alt siniri. Elips kenarinda
                # Radius yok (kor set 3, 04.12: 60x30 elips milde aciklik sqrt(A) = 37,6 kaldi, cap 60).
                for ed in list(getattr(ent, "Edges", None) or []):
                    ln = getattr(ed, "Length", None)
                    if ln is not None:
                        sp = max(sp, float(ln) * sc / 3.141592653589793)
            if sp > 0:
                rec["span_mm"] = round(sp, 2)
        except Exception:
            pass
        if "Plane" in rec["surface"]:
            nn = plane_normal(ent)
            if nn:
                rec["normal"] = nn
        faces.append(rec)
    return faces


def bc_locations(analysis):
    """Her mesnet/yuk icin secili yuzlerin merkezleri (mm) ve alanlari."""
    sc = length_scale(None)
    geo = DataModel.GeoData
    out = {}
    for c in analysis.Children:
        t = type(c).__name__
        if t not in SUPPORT_TYPES and t not in LOAD_TYPES:
            continue
        out[c.Name] = faces_of(getattr(c, "Location", None), sc, geo)
    return out


def connections_info(n_bodies):
    """Montaj baglantilari: temas bolgeleri (tip, kaynak/hedef yuzler), mafsallar, kiris baglantilari."""
    sc = length_scale(None)
    geo = DataModel.GeoData
    out = {"bodies": n_bodies, "contacts": [], "joints": [], "beams": []}
    conn = getattr(Model, "Connections", None)
    if conn is None:
        return out
    cats = [("contacts", "ContactRegion"), ("joints", "Joint"), ("beams", "Beam")]
    for key, catname in cats:
        cat = getattr(DataModelObjectCategory, catname, None)
        if cat is None:
            continue
        try:
            objs = list(conn.GetChildren(cat, True))
        except Exception:
            continue
        for o in objs[:60]:
            rec = {"name": o.Name, "suppressed": bool(getattr(o, "Suppressed", False))}
            for prop, k in (("ContactType", "contact_type"), ("Type", "joint_type"),
                            ("ConnectionType", "connection_type"), ("Behavior", "behavior")):
                try:
                    v = getattr(o, prop, None)
                    if v is not None:
                        rec[k] = str(v)
                except Exception:
                    pass
            for side, attr in (("source", "SourceLocation"), ("target", "TargetLocation"),
                               ("source", "ReferenceLocation"), ("target", "MobileLocation")):
                if side in rec:
                    continue
                try:
                    loc = getattr(o, attr, None)
                except Exception:
                    loc = None
                if loc is not None:
                    rec[side] = faces_of(loc, sc, geo, 6)
            out[key].append(rec)
    return out


def nodes_of_faces(meshdata, face_ids, limit):
    pts = []
    for fid in face_ids:
        try:
            reg = meshdata.MeshRegionById(fid)
            nids = list(reg.NodeIds)
        except Exception:
            continue
        step = max(1, len(nids) // max(1, limit // max(1, len(face_ids))))
        for k in range(0, len(nids), step):
            n = meshdata.NodeById(nids[k])
            pts.append((n.X, n.Y, n.Z))
    return pts


def min_dist(p, pts):
    best = 1e30
    for q in pts:
        dx = p[0] - q[0]
        dy = p[1] - q[1]
        dz = p[2] - q[2]
        d = dx * dx + dy * dy + dz * dz
        if d < best:
            best = d
    return best ** 0.5


# Izgara: Mechanical konsolunda tek mesafe ~0,5 ms; 3000 dugum x 700 nokta tam tarama 25 dk surer.
# Hucre boyu h ile komsu 27 hucreye bakilir: h icindeki en yakin nokta, tum kumenin en yakinidir.
def grid_add(g, h, q):
    key = (int(q[0] // h), int(q[1] // h), int(q[2] // h))
    if key in g:
        g[key].append(q)
    else:
        g[key] = [q]


def grid_make(pts, h):
    g = {}
    for q in pts:
        grid_add(g, h, q)
    return g


def grid_any(g, h, p):
    """h icinde nokta var mi; ilk bulunanda durur (kendi hucresinden baslar)."""
    cx, cy, cz = int(p[0] // h), int(p[1] // h), int(p[2] // h)
    hh = h * h
    x, y, z = p
    for key in [(cx, cy, cz)] + [(cx + a, cy + b, cz + c) for a in (-1, 0, 1) for b in (-1, 0, 1)
                                 for c in (-1, 0, 1) if a or b or c]:
        cell = g.get(key)
        if cell:
            for q in cell:
                dx = x - q[0]
                dy = y - q[1]
                dz = z - q[2]
                if dx * dx + dy * dy + dz * dz <= hh:
                    return True
    return False


def length_scale(meshdata):
    """Mesh dugum koordinatlarini mm'ye ceviren carpan (govde hacmi karsilastirmasi)."""
    v_mm3 = 0.0
    for b in Model.Geometry.GetChildren(DataModelObjectCategory.Body, True):
        v_mm3 += q_mm(b.Volume)
    v_geo = 0.0
    for asm in DataModel.GeoData.Assemblies:
        for part in asm.Parts:
            for body in part.Bodies:
                v_geo += body.Volume
    if v_geo <= 0 or v_mm3 <= 0:
        return 1.0
    s = (v_mm3 / v_geo) ** (1.0 / 3.0)
    for c in (1000.0, 1.0, 25.4, 10.0, 0.001):
        if abs(s / c - 1.0) < 0.02:
            return c
    return s


def geometry_extent_mm():
    """Yuz merkezlerinin kapladigi kutunun en buyuk kenari (mm); bulunamazsa None."""
    sc = length_scale(None)
    lo, hi = [1e30] * 3, [-1e30] * 3
    n = 0

    def _add(p):
        for i in range(3):
            lo[i] = min(lo[i], float(p[i]) * sc)
            hi[i] = max(hi[i], float(p[i]) * sc)

    # Yuz merkezleri tek basina kutuyu kucuk gosterir (K6 kure diliminde merkezler 0-50 mm, parca 100 mm):
    # yuz koseleri (vertex) de eklenir.
    try:
        for asm in DataModel.GeoData.Assemblies:
            for part in asm.Parts:
                for body in part.Bodies:
                    for f in body.Faces:
                        _add(list(f.Centroid))
                        n += 1
                        for vx in list(getattr(f, "Vertices", None) or []):
                            try:
                                _add((vx.X, vx.Y, vx.Z))
                            except Exception:
                                pass
    except Exception:
        return None
    if n < 2:
        return None
    return max([hi[i] - lo[i] for i in range(3)])


def effective_thickness(v_mm3):
    """Etkin et kalinligi t = 2V/A (ince plakada kalinliga yakin, kompakt parcada buyuk)."""
    sc = length_scale(None)
    a = 0.0
    for asm in DataModel.GeoData.Assemblies:
        for part in asm.Parts:
            for body in part.Bodies:
                for f in body.Faces:
                    a += float(getattr(f, "Area", 0.0) or 0.0)
    a_mm2 = a * sc * sc
    if a_mm2 <= 0 or v_mm3 <= 0:
        return None
    return round(2.0 * v_mm3 / a_mm2, 3)


def material_names():
    names = []
    for b in Model.Geometry.GetChildren(DataModelObjectCategory.Body, True):
        if not b.Suppressed:
            nm = str(b.Material)
            if nm not in names:
                names.append(nm)
    return names


def all_face_ids():
    out = []
    for asm in DataModel.GeoData.Assemblies:
        for part in asm.Parts:
            for body in part.Bodies:
                for f in body.Faces:
                    out.append(f.Id)
    return out


def faces_containing_node(md, node_id):
    out = []
    for fid in all_face_ids():
        try:
            reg = md.MeshRegionById(fid)
            nids = list(reg.NodeIds)
        except Exception:
            continue
        if node_id in nids:
            out.append(fid)
    return out


def _jacobi3(A):
    """Simetrik 3x3 matrisin ozdegerleri ve ozvektorleri (sutunlar), Jacobi donusumu."""
    import math as _m
    a = [list(r) for r in A]
    V = [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]
    for _ in range(50):
        p, q, big = 0, 1, abs(a[0][1])
        for (i, j) in ((0, 2), (1, 2)):
            if abs(a[i][j]) > big:
                p, q, big = i, j, abs(a[i][j])
        if big < 1e-14:
            break
        th = 0.5 * _m.atan2(2.0 * a[p][q], a[q][q] - a[p][p])
        c, s = _m.cos(th), _m.sin(th)
        for k in range(3):
            akp, akq = a[k][p], a[k][q]
            a[k][p], a[k][q] = c * akp - s * akq, s * akp + c * akq
        for k in range(3):
            apk, aqk = a[p][k], a[q][k]
            a[p][k], a[q][k] = c * apk - s * aqk, s * apk + c * aqk
        for k in range(3):
            vkp, vkq = V[k][p], V[k][q]
            V[k][p], V[k][q] = c * vkp - s * vkq, s * vkp + c * vkq
    return [a[0][0], a[1][1], a[2][2]], V


def _solve(M, b):
    n = len(b)
    A = [list(M[i]) + [b[i]] for i in range(n)]
    for i in range(n):
        piv = max(range(i, n), key=lambda r: abs(A[r][i]))
        if abs(A[piv][i]) < 1e-300:
            return None
        A[i], A[piv] = A[piv], A[i]
        for r in range(i + 1, n):
            f = A[r][i] / A[i][i]
            for k in range(i, n + 1):
                A[r][k] -= f * A[i][k]
    x = [0.0] * n
    for i in range(n - 1, -1, -1):
        x[i] = (A[i][n] - sum(A[i][k] * x[k] for k in range(i + 1, n))) / A[i][i]
    return x


def fit_rho(pts, p0):
    """Tepe cevresindeki yuzey dugumlerine yerel kuadratik yuzey (z = ax2 + bxy + cy2 + dx + ey + f) uydurur.
    Donus: (rho_min [mm], bagil uyum hatasi) ya da None. Normal PCA'nin en kucuk ozvektoru (GPT onerisi, 25.12)."""
    import math as _m
    if len(pts) < 8:
        return None
    n = float(len(pts))
    c = [sum(p[k] for p in pts) / n for k in range(3)]
    C = [[sum((p[i] - c[i]) * (p[j] - c[j]) for p in pts) / n for j in range(3)] for i in range(3)]
    w, V = _jacobi3(C)
    order = sorted(range(3), key=lambda k: w[k])
    nn = [V[k][order[0]] for k in range(3)]
    u = [V[k][order[2]] for k in range(3)]
    v = [V[k][order[1]] for k in range(3)]
    rows, zs, span = [], [], 0.0
    for p in pts:
        d = [p[k] - p0[k] for k in range(3)]
        x = sum(d[k] * u[k] for k in range(3))
        y = sum(d[k] * v[k] for k in range(3))
        z = sum(d[k] * nn[k] for k in range(3))
        span = max(span, _m.sqrt(x * x + y * y))
        rows.append([x * x, x * y, y * y, x, y, 1.0])
        zs.append(z)
    M = [[sum(r[i] * r[j] for r in rows) for j in range(6)] for i in range(6)]
    b = [sum(r[i] * z for r, z in zip(rows, zs)) for i in range(6)]
    sol = _solve(M, b)
    if sol is None or span <= 0:
        return None
    a_, b_, c_, d_, e_ = sol[:5]
    res = [z - sum(r[i] * sol[i] for i in range(6)) for r, z in zip(rows, zs)]
    rms = _m.sqrt(sum(x * x for x in res) / n) / span
    g = 1.0 + d_ * d_ + e_ * e_
    tr, det = a_ + c_, a_ * c_ - 0.25 * b_ * b_
    disc = _m.sqrt(max(tr * tr - 4.0 * det, 0.0))
    kmax = max(abs(tr + disc), abs(tr - disc)) / g ** 1.5   # 2a,2c Hessian ozdegeri = tr +- disc
    if kmax < 1e-12:
        return (1e30, rms)
    return (1.0 / kmax, rms)


def face_rho(md, fid, p0, k=20):
    """Yuzun tepeye en yakin k dugumunden (ara dugumler dahil) yerel egrilik yaricapi [mm]."""
    S = length_scale(None)
    reg = md.MeshRegionById(fid)
    pts = []
    for nid in list(reg.NodeIds):
        nd = md.NodeById(nid)
        q = [nd.X * S, nd.Y * S, nd.Z * S]
        pts.append((sum((q[i] - p0[i]) ** 2 for i in range(3)), q))
    pts.sort(key=lambda t: t[0])
    return fit_rho([q for _, q in pts[:k]], p0)


def face_info(fids):
    """Maksimum dugumun bulundugu yuzlerin tipi ve (varsa) dairesel kenar yaricaplari [mm].
    Keskin kosede duzlemsel yuzler, radyusta silindirik yuz beklenir."""
    sc = length_scale(None)
    geo = DataModel.GeoData
    out = []
    for fid in fids[:6]:
        ent = geo.GeoEntityById(fid)
        if ent is None:
            continue
        rec = {"id": fid, "type": str(getattr(ent, "SurfaceType", "")), "radii_mm": []}
        try:
            rec["convexity"] = str(getattr(ent, "IsSurfaceConvexOrConcave", "") or "")
        except Exception:
            pass
        for e in list(getattr(ent, "Edges", None) or []):
            r = getattr(e, "Radius", None)
            if r is not None and float(r) > 0:
                rec["radii_mm"].append(round(float(r) * sc, 4))
        if not rec["radii_mm"] and "Cylinder" in rec["type"]:
            # Kenarlari dogru + B-spline olan radyus (NIST CTC-05, 25.11): yaricap yuzun kendisinden okunur
            try:
                r = getattr(ent, "Radius", None)
                if r is not None and float(r) > 0:
                    rec["radii_mm"].append(round(float(r) * sc, 4))
                    rec["radius_from"] = "yuz"
            except Exception:
                pass
        out.append(rec)
    return out


def user_sizings(mesh):
    """Kullanicinin kendi lokal eleman boyutlari (feacheck bunlari global ile orantili olcekler)."""
    out = []
    for c in mesh.Children:
        if type(c).__name__ != "Sizing" or c.Name.startswith("FEACHECK_"):
            continue
        if getattr(c, "Suppressed", False):
            continue
        es = getattr(c, "ElementSize", None)
        v = q_mm(es) if es is not None else 0.0
        if v > 0:
            out.append((c, v))
        else:
            warn("Lokal mesh kontrolu '%s' eleman boyutu ile tanimli degil; olceklenemedi, yakinsamayi bozabilir." % c.Name)
    return out


CURVED = ("Cylind", "Torus", "Cone")


def radius_target(levels):
    """Son cozulmus seviyede maksimum egri bir yuzdeyse ve radyus uzerinde < 8 eleman varsa
    (yuz kimlikleri, yaricap mm, en ince global boyut) dondurur; yoksa None."""
    solved = [lv for lv in levels if "max_vm" in lv]
    if not solved:
        return None
    last = solved[-1]

    def _curved(faces):
        fids, radii = [], []
        for f in (faces or []):
            t = f.get("type", "")
            if [c for c in CURVED if c in t] and f.get("radii_mm"):
                fids.append(f["id"])
                radii.append(min(f["radii_mm"]))
            elif f.get("rho_fit_mm") and (f.get("rho_fit_rms") or 1.0) <= 0.02 \
                    and f["rho_fit_mm"] < 20.0 * float(last["element_size_mm"]):
                # B-spline/serbest bicimli radyus (Inglis elipsi, 25.12): yaricap yerel uydurmadan
                fids.append(f["id"])
                radii.append(f["rho_fit_mm"])
        return fids, radii

    tol = float(CFG.get("gci_tol_pct", 5.0))

    def _settled(vals):
        # Tepe zaten oturduysa (son adimlar esik/2'nin altinda) yerel seriye gerek yok. K7 burulma (26.11): mil dis
        # yuzeyi silindirik, tepe 114,3 -> 112,4 -> 110,8 iniyordu; seri gereksizdi. Disbukey/icbukey ayrimi
        # kullanilmaz: NIST CTC-05'in kritik radyusu disbukey ve gercekten cozulmemisti.
        v = [x for x in vals if x]
        if len(v) < 3:
            return False
        rel = [abs(v[i + 1] - v[i]) / max(abs(v[i + 1]), 1e-30) * 100.0 for i in range(len(v) - 3, len(v) - 1)]
        return max(rel) <= tol / 2.0

    fids, radii = _curved(last.get("max_faces"))
    src = "global"
    if fids and _settled([lv.get("max_vm") for lv in solved]):
        fids, radii = [], []
    if not fids:
        # Global tepe tekil (mesnet kenari, keskin kose) ve radyusta degilse, tasarim degerinin alinacagi bolge
        # disi tepe bir radyustaysa onu coz (NIST FTC-09, 25.11: R6,35 kanal ucunda 57,8 -> 62,9 -> 66,2 MPa).
        fids, radii = _curved((last.get("max_outside_zone") or {}).get("faces"))
        src = "bolge_disi"
        if fids and _settled([(lv.get("max_outside_zone") or {}).get("value") for lv in solved]):
            fids, radii = [], []
    if not fids:
        return None
    rad = min(radii)
    hf = float(last["element_size_mm"])
    n_arc = rad * 1.5708 / hf
    if n_arc >= 8:
        return None
    return fids, rad, hf, n_arc, src


def peak_node(eqv, md, S, vmax_q):
    """PlotData'dan en yuksek gerilmeli dugum: (deger, xyz_mm, node_id)."""
    pdata = eqv.PlotData
    nodes = list(pdata["Node"])
    vals = [float(x) for x in pdata["Values"]]
    vmax = max(vals)
    k = vmax_q / vmax if vmax > 0 else 1.0
    i = vals.index(vmax)
    n = md.NodeById(int(nodes[i]))
    return vmax * k, [n.X * S, n.Y * S, n.Z * S], int(nodes[i])


def radius_needs_more(vals, tol_pct):
    """Son uc seviyede degisimler gurultu duzeyinde (her adim <= esik/2) ama yon belirsizse
    (salinim ya da son adim bir oncekinden buyuk) bir seviye daha cozmeye deger."""
    if len(vals) < 3:
        return False
    a, b, c = vals[-3], vals[-2], vals[-1]
    d1, d2 = b - a, c - b
    rel = max(abs(d1) / max(abs(b), 1e-30), abs(d2) / max(abs(c), 1e-30)) * 100.0
    if rel > tol_pct / 2.0:
        return False
    if abs(d2) <= 1e-9 * max(abs(c), 1e-30):
        return False   # degisim yok: tam yakinsamis
    return d1 * d2 < 0 or abs(d2) > abs(d1)


def radius_slow(vals, ratio):
    """Son uc seviye ayni yonde ve adimlar yavas kuculuyor: gozlenen mertebe p = ln(d1/d2)/ln(r) < 1."""
    if len(vals) < 3:
        return False
    a, b, c = vals[-3], vals[-2], vals[-1]
    d1, d2 = b - a, c - b
    if d1 * d2 <= 0 or abs(d2) >= abs(d1) or abs(d2) <= 1e-6 * max(abs(c), 1e-30):
        return False
    import math
    return math.log(abs(d1 / d2)) / math.log(ratio) < 1.0


def plan_sizes(mesh, sizes, ratio):
    """Dugum butcesi plani (yalniz mesh, cozum yok): en ince seviye sinira sigmiyorsa butun seri ayni oranla
    buyutulur ki en az uc seviye cozulsun. NIST FTC-09 ince sac (25.11): 2,83 / 1,88 / 1,26 mm serisinde ucuncu
    seviye 178 bin dugumle sinirin ustundeydi, yalniz iki seviye cozuldu ve GCI hesaplanamadi.
    Dugum sayisi h^-e ile degisir (kati parcada e ~ 3, ince sacta ~ 2); e iki mesh'ten olculur."""
    import math
    nmax = float(CFG["max_nodes"])
    target = 0.85 * nmax

    def _nodes(h):
        mesh.ElementSize = Quantity("%s [mm]" % h)
        mesh.GenerateMesh()
        return float(mesh.Nodes)

    try:
        # Kaba seviyeler mesh'i gercekte inceltmiyorsa (kucuk ozelliklerin egrilik/yakinlik boyutlandirmasi global
        # boyu bastiriyor) seri bir seviye ince tarafa kaydirilir. NIST FTC-10 (25.11): 7,17 -> 4,78 mm'de dugum
        # 30 789 -> 32 854 (oran 1,07), ilk adim GCI ve tekillik olcumu icin bilgi tasimiyordu.
        shifted = []
        for _k in range(3):
            n0, n1 = _nodes(sizes[0]), _nodes(sizes[1])
            if n0 <= 0 or n1 / n0 >= 1.3 or n1 > nmax:
                break
            shifted.append((sizes[0], int(n0), int(n1)))
            sizes = sizes[1:] + [round(sizes[-1] / ratio, 4)]
        if shifted:
            R["coarse_shift"] = {"dropped_mm": [x[0] for x in shifted], "nodes": [[x[1], x[2]] for x in shifted]}
            warn("Kaba seviye(ler) mesh'i gercekte inceltmiyordu (%s mm, dugum orani < 1,3); seri ince tarafa "
                 "kaydirildi: %s mm." % ([x[0] for x in shifted], sizes))
        mesh.ElementSize = Quantity("%s [mm]" % sizes[-1])
        mesh.GenerateMesh()
        n_fine = float(mesh.Nodes)
        if n_fine <= nmax:
            return sizes
        mesh.ElementSize = Quantity("%s [mm]" % sizes[-2])
        mesh.GenerateMesh()
        n_mid = float(mesh.Nodes)
        e = math.log(n_fine / max(n_mid, 1.0)) / math.log(ratio) if n_mid > 0 else 3.0
        e = min(max(e, 1.5), 3.5)
        f = (n_fine / target) ** (1.0 / e)
        new = sizes
        for _k in range(3):
            new = [round(x * f, 4) for x in sizes]
            mesh.ElementSize = Quantity("%s [mm]" % new[-1])
            mesh.GenerateMesh()
            n_new = float(mesh.Nodes)
            if n_new <= nmax:
                break
            f *= (n_new / target) ** (1.0 / e)
        R["budget_plan"] = {"from_mm": list(sizes), "to_mm": list(new), "exponent": round(e, 2),
                            "nodes_fine_before": int(n_fine), "nodes_fine_after": int(n_new)}
        warn("En ince seviye %d dugumle sinirin ustundeydi; seri %.2f kat buyutuldu (%s -> %s mm) ki uc seviye "
             "sigsin." % (n_fine, f, sizes, new))
        return new
    except Exception as ex:
        warn("dugum butcesi plani yapilamadi: %s" % ex)
        return sizes


def global_needs_more(levels, tol_pct, max_nodes):
    """Global seri bittiginde: tasarim degeri adaylarindan biri gurultu duzeyinde ama yonu belirsiz
    degisiyorsa ve bir sonraki seviye dugum limitine sigacak gibiyse True. Tekil tepe her adimda
    esik/2'den fazla buyudugu icin bu kurali tetiklemez."""
    sv = [lv for lv in levels if "max_vm" in lv]
    if len(sv) < 3:
        return False
    n2, n3 = float(sv[-2]["nodes"]), float(sv[-1]["nodes"])
    if n2 <= 0 or n3 * (n3 / n2) > max_nodes:
        return False
    for key in ("max_outside_zone", "max_away_from_peak", "probe"):
        vals = [(lv.get(key) or {}).get("value") for lv in sv]
        if None not in vals and radius_needs_more(vals, tol_pct):
            return True
    for key in ("max_vm", "max_def"):
        if radius_needs_more([lv[key] for lv in sv if key in lv], tol_pct):
            return True
    return False


def run_radius_series(mesh, sol, eqv, dfm, fids, rad, hf):
    """Global boyut en ince seviyede sabit; yalnizca radyus yuzune R/4, R/6, R/9 ... yerel boyut.
    Ayni fiziksel noktanin (radyustaki tepe) yerel incelmeyle yakinsamasini olcer."""
    ratio = float(CFG.get("ratio", 1.5))
    nlev = int(CFG.get("radius_levels") or CFG.get("levels", 3))
    s0 = rad / 4.0
    if s0 > hf / ratio:
        s0 = hf / ratio
    sizes = [round(s0 / ratio ** i, 4) for i in range(nlev)]
    RS = {"face_ids": fids, "radius_mm": rad, "global_size_mm": hf, "sizes_mm": sizes, "levels": []}
    R["radius_series"] = RS
    adder = getattr(mesh, "AddSizing", None)
    if adder is None:
        RS["skipped"] = "Mesh.AddSizing yok"
        return
    sel = ExtAPI.SelectionManager.CreateSelectionInfo(SelectionTypeEnum.GeometryEntities)
    sel.Ids = fids
    sz = adder()
    sz.Name = "FEACHECK_RadiusSizing"
    sz.Location = sel
    ST["added"].append(sz)
    # Radyus yuzlerine kapsamli esdeger gerilme: global maksimum baska yerde (tekil mesnet kenari) olabilir
    try:
        eqv_r = sol.AddEquivalentStress()
        eqv_r.Name = "FEACHECK_RadiusEquivalentStress"
        sel2 = ExtAPI.SelectionManager.CreateSelectionInfo(SelectionTypeEnum.GeometryEntities)
        sel2.Ids = fids
        eqv_r.Location = sel2
        ST["added"].append(eqv_r)
        eqv = eqv_r
        RS["scoped"] = True
    except Exception as e:
        warn("radyus yuzune kapsamli gerilme eklenemedi, global maksimum kullanilacak: %s" % e)
    mesh.ElementSize = Quantity("%s [mm]" % hf)
    # Yalniz yuzey incelirse radyusun altindaki hacim kaba kalir ve gerilme gradyani iceri dogru
    # cozulemez (gercek R5 kosusu: tepe 178->180->182->186, hizlanan artis). Buyume oranini dusurmek
    # ince yuzey elemanlarinin hacme yavas buyuyerek gecmesini saglar.
    # Not: "Use Adaptive Sizing = Yes" (Mechanical varsayilani) iken Growth Rate yok sayilir; 15.11 kosusunda
    # ayar hatasiz atandi ama mesh hic degismedi. Bu yuzden once adaptive sizing kapatilir, sonra geri okunur.
    gr = CFG.get("radius_growth_rate", 1.2)
    if gr:
        try:
            if ST.get("orig_adaptive") is None and hasattr(mesh, "UseAdaptiveSizing"):
                ST["orig_adaptive"] = mesh.UseAdaptiveSizing
            if hasattr(mesh, "UseAdaptiveSizing"):
                mesh.UseAdaptiveSizing = False
            if ST.get("orig_growth") is None:
                ST["orig_growth"] = mesh.GrowthRate
            mesh.GrowthRate = float(gr)
            RS["growth_rate_requested"] = float(gr)
            RS["growth_rate"] = float(mesh.GrowthRate)
            RS["adaptive_sizing"] = str(getattr(mesh, "UseAdaptiveSizing", "?"))
        except Exception as e:
            warn("radyus serisinde buyume orani ayarlanamadi: %s" % e)
    # Dugum butcesi (K4 kiyasi 24.11: global 1,51 mm + yerel 1,0 mm = 134 848 > 128 000, seri hic cozulmedi).
    # Uzak alan global seride zaten yakinsadi; en ince yerel seviye limite sigana kadar global boyut buyutulur.
    # Yalniz mesh atilir, cozum yapilmaz: ucuz.
    try:
        hf_try = hf
        for _ in range(4):
            mesh.ElementSize = Quantity("%s [mm]" % hf_try)
            sz.ElementSize = Quantity("%s [mm]" % sizes[-1])
            mesh.GenerateMesh()
            if mesh.Nodes <= CFG["max_nodes"]:
                break
            hf_try = round(hf_try * ratio, 4)
        if hf_try != hf:
            RS["global_coarsened_from_mm"] = hf
            RS["global_size_mm"] = hf_try
            mesh.ElementSize = Quantity("%s [mm]" % hf_try)
        n3 = float(mesh.Nodes)
        if n3 > CFG["max_nodes"] and len(sizes) >= 2:
            # Global boyu buyutmek yetmedi: dugumlerin cogu radyus cevresinde (NIST CTC-05, 25.11: en ince yerel
            # seviye 142 bin, iki seviye cozuldu). Yerel seri ayni oranla buyutulur ki uc seviye sigsin.
            import math
            sz.ElementSize = Quantity("%s [mm]" % sizes[-2])
            mesh.GenerateMesh()
            n2 = float(mesh.Nodes)
            e = math.log(n3 / max(n2, 1.0)) / math.log(ratio) if n2 > 0 else 2.0
            e = min(max(e, 1.0), 3.0)
            f = (n3 / (0.85 * CFG["max_nodes"])) ** (1.0 / e)
            sizes = [round(x * f, 4) for x in sizes]
            RS["sizes_mm"] = sizes
            RS["local_scaled"] = round(f, 3)
            warn("Radyus serisi dugum sinirina sigmiyordu; yerel boylar %.2f kat buyutuldu: %s mm" % (f, sizes))
    except Exception as e:
        warn("radyus serisi dugum butcesi ayarlanamadi: %s" % e)
    for size in sizes:
        if not radius_level(mesh, sol, eqv, dfm, fids, rad, sz, size, RS):
            return
    # Ek seviyeler: yon belirsizse (gurultu) ya da yakinsama yavassa (gozlenen p < 1, GCI Fs = 3 ile genis cikar)
    # ve dugum butcesi yetiyorsa en fazla 3 seviye daha. L-braket R5 (25.11): 4 seviyede 181,9 -> 179,8 -> 182,0 ->
    # 183,6 MPa (p = 0,70, GCI %8); 6 seviyede 185,4 -> 185,0 ile oturdu, dugum 111 bin.
    tol = float(CFG.get("gci_tol_pct", 5.0))
    for _k in range(int(CFG.get("radius_max_extra", 3))):
        vals = [x["max_vm"] for x in RS["levels"] if "max_vm" in x]
        if not CFG.get("radius_extra_level", True) or len(vals) != len(RS["sizes_mm"]):
            break
        why = None
        if radius_needs_more(vals, tol):
            why = "degisim gurultu duzeyinde ama yonu belirsiz"
        elif radius_slow(vals, ratio):
            why = "yakinsama yavas (gozlenen p < 1)"
        if why is None:
            break
        # dugum tahmini yapilmaz (R5: tahmin 142 bin, gercek 111 bin); seviye mesh'lenir, sinir asilirsa
        # radius_level onu 'dugum limiti' diye atlar ve seri durur
        extra = round(RS["sizes_mm"][-1] / ratio, 4)
        RS["sizes_mm"] = RS["sizes_mm"] + [extra]
        RS["extra_level"] = "%s; %d ek seviye cozuldu" % (why, _k + 1)
        if not radius_level(mesh, sol, eqv, dfm, fids, rad, sz, extra, RS):
            break


def radius_level(mesh, sol, eqv, dfm, fids, rad, sz, size, RS):
    """Radyus serisinin tek seviyesi. Devam edilebilirse True."""
    sz.ElementSize = Quantity("%s [mm]" % size)
    _t0 = now_s()
    mesh.GenerateMesh()
    lv = {"element_size_mm": size, "h_eff_mm": size, "nodes": mesh.Nodes, "elements": mesh.Elements,
          "elements_on_arc": round(rad * 1.5708 / size, 1), "t_s": {"mesh": round(now_s() - _t0, 1)}}
    if mesh.Nodes > CFG["max_nodes"]:
        lv["skipped"] = "dugum limiti (%d > %d)" % (mesh.Nodes, CFG["max_nodes"])
        RS["levels"].append(lv)
        return False
    _t1 = now_s()
    sol.Solve(True)
    lv["t_s"]["solve"] = round(now_s() - _t1, 1)
    lv["state"] = str(sol.ObjectState)
    if "Solved" not in lv["state"] or "Not" in lv["state"]:
        lv["messages"] = solver_messages()
        RS["levels"].append(lv)
        warn("radyus serisi %s mm ile cozulemedi (%s)" % (size, lv["state"]))
        return False
    lv["max_vm"] = q_mm(eqv.Maximum)
    lv["max_def"] = q_mm(dfm.Maximum)
    read_s1(lv)
    try:
        md = DataModel.MeshDataByName("Global")
        S = length_scale(md)
        v, xyz, nid = peak_node(eqv, md, S, lv["max_vm"])
        lv["max_location"] = {"value": v, "xyz_mm": xyz, "node_id": nid}
        lv["s1_at_peak"] = s1_at_node(nid)
        if ST.get("bc_mm"):
            lv["max_location"]["dist_to_bc_mm"] = min_dist(xyz, ST["bc_mm"])
        on = faces_containing_node(md, nid)
        lv["on_target"] = len([f for f in on if f in fids]) > 0
    except Exception as e:
        warn("radyus serisinde tepe konumu okunamadi: %s" % e)
    RS["levels"].append(lv)
    return True


ST = {"mesh": None, "orig_size": None, "usz": [], "added": [], "orig_growth": None, "orig_adaptive": None}


def restore_model():
    """Kullanicinin modelini eski haline getirir; run() ortada hata verse bile cagrilir."""
    mesh = ST["mesh"]
    if mesh is not None and ST["orig_size"] is not None:
        mesh.ElementSize = Quantity("%s [mm]" % ST["orig_size"])
    if mesh is not None and ST.get("orig_growth") is not None:
        try:
            mesh.GrowthRate = ST["orig_growth"]
        except Exception:
            pass
    if mesh is not None and ST.get("orig_adaptive") is not None:
        try:
            mesh.UseAdaptiveSizing = ST["orig_adaptive"]
        except Exception:
            pass
    for c, sz0 in ST["usz"]:
        c.ElementSize = Quantity("%s [mm]" % sz0)
    for b in ST.get("suppressed") or []:
        try:
            b.Suppressed = False
        except Exception:
            pass
    ST["suppressed"] = []
    if CFG.get("cleanup", True):
        for o in ST["added"]:
            o.Delete()
    ST["added"] = []


def drop_invalid_bodies(bodies):
    """Ice aktarmada olusan bozuk govdeler (sifir/negatif hacim) kosu boyunca bastirilir, sonda geri acilir.
    NIST CTC-02/04/05 (25.11): parcanin yaninda 'NONE' ya da sifir hacimli ikinci govde, mesh olusmadi
    ('Invalid body with zero volume'). Yalniz en az bir saglam govde kaldiysa yapilir."""
    good, bad = [], []
    ext = geometry_extent_mm()
    vmax = (1.5 * ext) ** 3 if ext else None   # saran kutudan (payli) buyuk hacim fiziksel olamaz
    for b in bodies:
        try:
            v = q_mm(b.Volume)
        except Exception:
            v = 0.0
        (good if v > 0 and (vmax is None or v <= vmax) else bad).append(b)
    if not bad or not good:
        return bodies
    ST.setdefault("suppressed", [])
    for b in bad:
        try:
            b.Suppressed = True
            ST["suppressed"].append(b)
        except Exception:
            pass
    warn("Hacmi sifir/gecersiz %d govde kosu boyunca bastirildi (%s); ice aktarmayi kontrol et. Kosu sonunda geri "
         "acildi." % (len(bad), ", ".join([str(b.Name) for b in bad])))
    return good


def read_s1(lv):
    """En buyuk asal gerilme maksimumu: Peterson/Roark Kt'leri asal (eksenel) gerilmeye gore tanimlidir; cok eksenli
    tepede (mil omzu) von Mises'ten farklidir. El hesabi kiyasinda kullanilir."""
    s1 = ST.get("s1")
    if s1 is None:
        return
    try:
        lv["max_s1"] = q_mm(s1.Maximum)
    except Exception as e:
        warn("en buyuk asal gerilme okunamadi: %s" % e)
        ST["s1"] = None


def s1_at_node(nid):
    """Von Mises tepesinin dugumundeki en buyuk asal gerilme. Global S1 maksimumu baska bir yerde (or. tekil bir
    mesnet kenarinda) olabilir (L-braket R5, 25.11: radyusta vM 185 MPa'da otururken global S1 198 -> 217
    ankastre kenardan buyuyordu); el hesabi kiyasi icin tepe noktasindaki deger gerekir."""
    s1 = ST.get("s1")
    if s1 is None or nid is None:
        return None
    try:
        pd = s1.PlotData
        ns = [int(x) for x in pd["Node"]]
        vs = [float(x) for x in pd["Values"]]
        i = ns.index(int(nid))
        vmax = max(vs)
        k = q_mm(s1.Maximum) / vmax if vmax > 0 else 1.0   # PlotData birimini Maximum'a esitle
        return vs[i] * k
    except Exception as e:
        warn("tepe dugumunde asal gerilme okunamadi: %s" % e)
        return None


def _plot_sum(res):
    tot = 0.0
    n = 0
    for x in res.PlotData["Values"]:
        tot += float(x)
        n += 1
    return tot, n


def zz_level(lv):
    """Enerji normu bagil hatasi (Ansys SEPC tanimi): eta = 100*sqrt(sum SERR / (sum SENE + sum SERR))."""
    pair = ST.get("zz")
    if not pair:
        return
    _t = now_s()
    try:
        zz, sene = pair
        e_sum, ne = _plot_sum(zz)
        rec = {"serr_sum": e_sum, "n_elem": ne, "serr_max": q_mm(zz.Maximum)}
        if sene is not None:
            u_sum, nu = _plot_sum(sene)
            rec["sene_sum"] = u_sum
            if e_sum >= 0 and u_sum + e_sum > 0:
                rec["eta_pct"] = 100.0 * (e_sum / (u_sum + e_sum)) ** 0.5
        lv["zz"] = rec
    except Exception as e:
        warn("enerji normu hata tahmini okunamadi: %s" % e)
        ST["zz"] = None
    lv["t_s"]["zz"] = round(now_s() - _t, 1)


def read_nodes(lv, eqv, size, excl, singular_faces, local):
    """Seviye sonucundan dugum bazli okuma: tepe, bolge disi, tepe disi, sabit nokta. Alt sureler lv["t_s"]."""
    _t2 = now_s()
    md = DataModel.MeshDataByName("Global")
    S = length_scale(md)
    try:
        pdata = eqv.PlotData
        nodes = list(pdata["Node"])
        vals = [float(x) for x in pdata["Values"]]
        vmax = max(vals)
        k = lv["max_vm"] / vmax if vmax > 0 else 1.0   # PlotData birimini Maximum'a esitle
        vals = [x * k for x in vals]
        lv["t_s"]["plot"] = round(now_s() - _t2, 1)
        _ts = now_s()
        order = sorted(range(len(vals)), key=lambda i: -vals[i])
        lv["t_s"]["sort"] = round(now_s() - _ts, 1)
        _ts = now_s()
        top = order[:CFG["top_k"]]
        bc_pts = nodes_of_faces(md, singular_faces, 600)
        first = None
        outside = None
        outside2 = None   # bolge 1.25 kat genisletilince: uc etkisi kalintisinin olcusu
        away = None
        # tepe kumesi: maksimumun %90'i ustundeki dugumler (tekil kenar boyunca, simetrik ikizler dahil)
        peak_pts = []
        # izgara mm cinsinden, hucre = dislama bolgesi (excl > 0 guvencesi: en az 1e-9)
        h = max(excl, 1e-9)
        bc_mm = [(q[0] * S, q[1] * S, q[2] * S) for q in bc_pts]
        ST["bc_mm"] = bc_mm   # radyus serisinde tepenin mesnet/yuk yuzune uzakligi icin
        bc_g = grid_make(bc_mm, h)
        h2 = 1.25 * h
        bc_g2 = grid_make(bc_mm, h2)
        pk_g = {}
        for i in top:
            n = md.NodeById(int(nodes[i]))
            p = (n.X * S, n.Y * S, n.Z * S)
            # yalniz "excl icinde nokta var mi" sorulur (ilk yakin noktada durur); kesin mesafe
            # yalniz kaydedilen dugumlerde (first / outside / away) tam taramayla hesaplanir
            far = (not bc_mm) or not grid_any(bc_g, h, p)
            rec = {"value": float(vals[i]), "xyz_mm": [p[0], p[1], p[2]], "dist_to_bc_mm": None,
                   "node_id": int(nodes[i])}
            if first is None:
                first = rec
            if rec["value"] >= 0.9 * first["value"] and len(peak_pts) < 200:
                peak_pts.append(p)
                grid_add(pk_g, h, p)
            if outside is None and far:
                outside = rec
            if outside2 is None and far and ((not bc_mm) or not grid_any(bc_g2, h2, p)):
                outside2 = rec
            # tepe disi: hem tepe kumesinden hem mesnet/yuk bolgesinden uzak olmali
            if away is None and rec["value"] < 0.9 * first["value"] and far:
                if not grid_any(pk_g, h, p):
                    away = rec
            if rec is first or rec is outside or rec is away or rec is outside2:
                rec["dist_to_bc_mm"] = min_dist(p, bc_mm) if bc_mm else 1e30
            if outside is not None and away is not None and outside2 is not None:
                break
        lv["t_s"]["top"] = round(now_s() - _ts, 1)
        _ts = now_s()
        lv["max_location"] = first
        if first is not None:
            lv["s1_at_peak"] = s1_at_node(first["node_id"])
        if first is not None:
            try:
                lv["max_faces"] = face_info(faces_containing_node(md, first["node_id"]))
                for _f in lv["max_faces"]:
                    _t = _f.get("type", "")
                    if "Plane" in _t or [c for c in CURVED if c in _t]:
                        continue
                    try:
                        _r = face_rho(md, _f["id"], first["xyz_mm"])
                        if _r:
                            _f["rho_fit_mm"], _f["rho_fit_rms"] = round(_r[0], 4), round(_r[1], 5)
                    except Exception as _re:
                        warn("egrilik kestirimi yapilamadi: %s" % _re)
            except Exception as _fe:
                warn("maksimumun yuz bilgisi okunamadi: %s" % _fe)
        if outside is not None and first is not None and outside is not first:
            try:
                outside["faces"] = face_info(faces_containing_node(md, outside["node_id"]))
            except Exception as _fe:
                warn("bolge disi tepenin yuz bilgisi okunamadi: %s" % _fe)
        lv["t_s"]["faces"] = round(now_s() - _ts, 1)
        lv["max_outside_zone"] = outside
        lv["max_outside_zone_125"] = outside2
        lv["max_away_from_peak"] = away
        # ---- sabit nokta (probe): ilk seviyede bolge disi maksimumun yeri, sonra hep orasi
        probe = CFG.get("probe_xyz_mm") or R.get("probe_xyz_mm")
        if probe is None and outside is not None:
            probe = outside["xyz_mm"]
            R["probe_xyz_mm"] = probe
            if local:
                R["hot_faces"] = faces_containing_node(md, outside["node_id"])
        if probe is not None:
            # Tum dugumleri NodeById ile taramak buyuk mesh'te asil darbogazdi (K3 24.11: 116 bin dugumde
            # okuma 1432 s, cozum 10 s). Sabit noktadaki gerilme seviyeden seviyeye az degisir; onceki seviyenin
            # probe degerinin yarisinin altindaki dugumler aday olamaz. Yaricap icinde dugum bulunamazsa tam tarama.
            _tp = now_s()
            rad2 = float(size) ** 2
            prev = [x.get("probe") for x in R["levels"] if x.get("probe")]
            thr = 0.5 * prev[-1]["value"] if prev else None

            def _scan(cands):
                bi_, bd_, best_, nin_ = None, 1e30, None, 0
                for i in cands:
                    n = md.NodeById(int(nodes[i]))
                    d = (n.X * S - probe[0]) ** 2 + (n.Y * S - probe[1]) ** 2 + (n.Z * S - probe[2]) ** 2
                    if d < bd_:
                        bi_, bd_ = i, d
                    if d <= rad2:
                        nin_ += 1
                        if best_ is None or vals[i] > vals[best_]:
                            best_ = i
                return bi_, bd_, best_, nin_
            scanned = "tam"
            if thr is not None:
                cands = [i for i in order if vals[i] >= thr]
                bi, bd, best_in, nin = _scan(cands)
                scanned = "%d/%d dugum (>= %.4g)" % (len(cands), len(nodes), thr)
                if best_in is None:
                    bi, bd, best_in, nin = _scan(range(len(nodes)))
                    scanned = "tam (filtreli taramada yaricap icinde dugum yoktu)"
            else:
                bi, bd, best_in, nin = _scan(range(len(nodes)))
            lv["t_s"]["probe"] = round(now_s() - _tp, 1)
            lv["probe_scan"] = scanned
            kk = best_in if best_in is not None else bi
            if kk is not None:
                lv["probe"] = {"value": vals[kk], "nearest_mm": bd ** 0.5, "radius_mm": float(size),
                               "nodes_in_radius": nin}
        if outside is None:
            warn("ilk %d dugumun hepsi dislama bolgesinde; top_k'yi artir" % CFG["top_k"])
    except Exception as e:
        warn("PlotData okunamadi, sadece maksimum degerler var: %s" % e)
    lv["t_s"]["read"] = round(now_s() - _t2, 1)


def main():
    app = ExtAPI.Application
    old_units = app.ActiveUnitSystem
    app.ActiveUnitSystem = MechanicalUnitSystem.StandardNMM
    try:
        return run()
    finally:
        try:
            restore_model()
        finally:
            app.ActiveUnitSystem = old_units
            R["unit_system_restored"] = str(old_units)


def run():
    if CFG.get("analysis") == "__ACTIVE__":
        analysis = active_analysis()
        if analysis is None:
            R["errors"].append("Agacta bir analiz secili degil. Kontrol edilecek analize (veya altindaki bir nesneye) tikla.")
            return False
    else:
        analysis = pick_analysis()
    if analysis is None:
        R["errors"].append("Analiz bulunamadi: %s" % CFG.get("analysis"))
        return False
    R["analysis"] = analysis.Name
    atype = str(getattr(analysis, "AnalysisType", ""))
    R["analysis_type"] = atype
    ptype = str(getattr(analysis, "PhysicsType", ""))
    R["physics_type"] = ptype
    # Ansys enum: PhysicsType.Mechanical (yapisal), Thermal, Electric, ...
    if ptype and "Mechanical" not in ptype and "Structural" not in ptype:
        R["errors"].append("feacheck yalnizca yapisal (Static Structural) analizi destekler (secilen: %s)." % ptype)
        return False
    if atype and "Static" not in atype:
        R["errors"].append("feacheck yalnizca Static Structural analizini destekler (secilen: %s)." % atype)
        return False
    aset = getattr(analysis, "AnalysisSettings", None)
    nsteps = getattr(aset, "NumberOfSteps", 1) if aset is not None else 1
    if nsteps and int(nsteps) > 1:
        warn("Analiz %d adimli; sonuclar son adimdan okunuyor." % int(nsteps))
    try:
        sysc = analysis.SystemCaption   # Workbench'siz (bagimsiz/arayuzsuz) Mechanical'da istisna atar
    except Exception:
        sysc = None
    if sysc and sysc != analysis.Name:
        R["analysis"] = "%s (%s)" % (analysis.Name, sysc)
    bodies = [b for b in Model.Geometry.GetChildren(DataModelObjectCategory.Body, True) if not b.Suppressed]
    bodies = drop_invalid_bodies(bodies)
    if bodies:
        R["model_name"] = bodies[0].Name + ("" if len(bodies) == 1 else " +%d govde" % (len(bodies) - 1))
    sol = analysis.Solution
    mesh = Model.Mesh
    for o in list(sol.Children) + list(mesh.Children):
        if o.Name.startswith("FEACHECK_"):
            o.Delete()

    # ---- teshis dokumu
    R["tree"] = []
    for c in analysis.Children:
        R["tree"].append({"type": type(c).__name__, "name": c.Name, "state": str(c.ObjectState),
                          "suppressed": bool(getattr(c, "Suppressed", False))})
    try:
        R["bc_locations"] = bc_locations(analysis)
    except Exception as _e:
        R["bc_locations"] = {}
        R["warnings"].append("BC yuz konumlari okunamadi: " + str(_e))
    R["symmetry_bcs"] = [e["name"] for e in R["tree"] if e["type"] in SYMMETRY_TYPES and not e["suppressed"]]
    R["smooth_bcs"] = [e["name"] for e in R["tree"] if e["type"] in SMOOTH_TYPES and not e["suppressed"]]
    for e in R["tree"]:
        if e["name"] in R["bc_locations"]:
            e["faces"] = R["bc_locations"][e["name"]]
    try:
        R["connections"] = connections_info(len(bodies))
    except Exception as _e:
        R["warnings"].append("baglantilar okunamadi: " + str(_e))

    # ---- on kontrol
    bad = []
    n_sup, n_load = 0, 0
    for c in analysis.Children:
        t = type(c).__name__
        if t not in SUPPORT_TYPES and t not in LOAD_TYPES and t not in BODY_LOAD_TYPES:
            continue
        if getattr(c, "Suppressed", False):
            continue
        st = str(c.ObjectState)
        if "UnderDefined" in st or "Error" in st:
            bad.append("%s (%s)" % (c.Name, st))
        if t in SUPPORT_TYPES:
            n_sup += 1
        else:
            n_load += 1
    if bad:
        R["errors"].append("Tanimsiz/hatali sinir sarti: %s. Kapsamini (geometri/named selection) duzelt." % ", ".join(bad))
        return False
    if n_sup == 0:
        R["errors"].append("'%s' analizinde mesnet yok (Fixed Support vb.); model serbest." % R["analysis"])
        return False
    if n_load == 0:
        warn("Analizde yuk yok; sadece zorlanmis deplasman yuklemesi olabilir.")

    # ---- otomatik mesh seviyeleri ve dislama bolgesi (karakteristik boy Lc = V^(1/3))
    v = 0.0
    for b in bodies:
        v += q_mm(b.Volume)
    R["volume_mm3"] = v
    lc = v ** (1.0 / 3.0) if v > 0 else 10.0
    # Saglamlik: Lc = V^(1/3) parcanin en buyuk boyundan buyuk olamaz. Bozuk iceri aktarmada (ters yonlu yuzeyli
    # ikinci govde) hacim anlamsiz cikar; NIST CTC-02 (25.11): eleman boyu 4424 mm hesaplandi, mesh olusmadi.
    ext = geometry_extent_mm()
    R["extent_mm"] = ext
    if ext and (v <= 0 or lc > 1.5 * ext):   # pay: kutu tahmini eksik kalabilir; bozuk hacimler onlarca kat
        warn("Govde hacmi (%.4g mm3) parca boyutlariyla tutarsiz (V^(1/3) = %.0f mm > en buyuk boy %.0f mm): "
             "geometri iceri aktarmasinda bozuk govde olabilir (Geometry altindaki govdeleri kontrol et). "
             "Karakteristik boy en buyuk boyun 1/3'u alindi." % (v, lc, ext))
        lc = ext / 3.0
    nlev = int(CFG.get("levels", 3))
    ratio = float(CFG.get("ratio", 1.5))
    t_eff = effective_thickness(v)
    R["t_eff_mm"] = t_eff
    if not CFG.get("sizes_mm"):
        # Ince cidarda Lc/8 et kalinligindan buyuk cikar; ilk mesh en az ~1 kuadratik
        # eleman kalinlikta olsun diye etkin kalinlik (2V/A) ile sinirlanir.
        h0 = lc / 8.0
        if t_eff and t_eff < h0:
            h0 = t_eff
            R["h0_limited_by_thickness"] = True
        CFG["sizes_mm"] = [round(h0 / ratio ** i, 3) for i in range(nlev)]
    if CFG.get("exclusion_mm") is None:
        # Saint-Venant: karakteristik boy yukun uygulandigi bolgenin en buyuk boyu: max(sqrt(A), yuz acikligi).
        # Alt sinir 2*h0, ust sinir max(Lc/2, L/4) (L = en buyuk boy: iki uc bolgesi parcanin yarisindan fazlasini
        # yutmaz). analysis.exclusion_distance ile ayni kural.
        h0x = float(CFG["sizes_mm"][0])
        ub = max(lc / 2.0, (ext or 0.0) / 4.0)
        areas = []
        for nm in R.get("bc_locations", {}):
            if nm in R.get("symmetry_bcs", []) or nm in R.get("smooth_bcs", []):
                continue
            a = 0.0
            sp = 0.0
            for f in R["bc_locations"][nm]:
                if f.get("area_mm2"):
                    a += float(f["area_mm2"])
                if f.get("span_mm"):
                    sp = max(sp, float(f["span_mm"]))
            if a > 0:
                areas.append(max(a ** 0.5, sp))
        if areas:
            ex = max(areas)
            rule = "max(sqrt(A), aciklik)"
            if ex < 2.0 * h0x:
                ex, rule = 2.0 * h0x, "2*h0"
            if ex > ub:
                ex, rule = ub, "max(Lc/2, L/4)"
        else:
            ex, rule = lc / 2.0, "Lc/2 (alan yok)"
        CFG["exclusion_mm"] = round(ex, 2)
        R["exclusion_rule"] = rule
    R["materials"] = material_names()
    R["yield_mpa"] = read_yield_mpa()
    lib = [YIELD_LIB.get(m) for m in R["materials"]]
    if lib and None not in lib:
        R["yield_lib_mpa"] = min(lib)
    local = bool(CFG.get("local_refine"))
    R["mode"] = "local" if local else "global"
    R["settings_used"] = {"sizes_mm": CFG["sizes_mm"], "exclusion_mm": CFG["exclusion_mm"],
                          "exclusion_rule": R.get("exclusion_rule"),
                          "max_nodes": CFG["max_nodes"], "mode": R["mode"], "lc_mm": round(lc, 3),
                          "t_eff_mm": t_eff}

    added = ST["added"]
    # Kullanicinin sonuc nesneleri tek govdeye/yuze scope'lanmis olabilir: daima kendi nesnemiz
    # (varsayilan scope = tum govdeler, son zaman) eklenir ve sonda silinir.
    eqv = sol.AddEquivalentStress()
    eqv.Name = "FEACHECK_EquivalentStress"
    added.append(eqv)
    dfm = sol.AddTotalDeformation()
    dfm.Name = "FEACHECK_TotalDeformation"
    added.append(dfm)
    try:
        s1 = sol.AddMaximumPrincipalStress()
        s1.Name = "FEACHECK_MaxPrincipalStress"
        added.append(s1)
        ST["s1"] = s1
    except Exception as _se:
        warn("Maximum Principal Stress eklenemedi (%s)." % _se)
    # Ortalamasiz (eleman-dugum) esdeger gerilme: ortalamali tepeyle farki gerilme surekszliginin/cozunurlugun
    # yerel gostergesi (GPT onerisi, 25.12; KOR4 serit: ortalamali tepe tam cozumun %16 ustunde).
    try:
        eqvu = sol.AddEquivalentStress()
        eqvu.Name = "FEACHECK_EquivalentStressUnavg"
        eqvu.DisplayOption = ResultAveragingType.Unaveraged
        added.append(eqvu)
        ST["eqvu"] = eqvu
    except Exception as _ue:
        warn("Ortalamasiz esdeger gerilme eklenemedi (%s)." % _ue)
    # Zienkiewicz-Zhu enerji normu hata tahmini: eleman basina Structural Error (SERR) ve gerinim enerjisi (SENE).
    # Ek bir cozum gerektirmez; API yoksa yalniz uyari verilir.
    # 2024 R1'de Solution.AddStrainEnergy yok (K3 kosusu, 25.11): enerji sonucu varsa kullanilir, yoksa yalniz
    # SERR toplami okunur; azalma hizi ondan da cikar (sum SERR ~ |e|^2 ~ h^2k).
    try:
        zz = sol.AddStructuralError()
        zz.Name = "FEACHECK_StructuralError"
        added.append(zz)
        sene = None
        for _nm in ("AddStrainEnergy", "AddStructuralStrainEnergy"):
            _f = getattr(sol, _nm, None)
            if _f is not None:
                try:
                    sene = _f()
                    sene.Name = "FEACHECK_StrainEnergy"
                    added.append(sene)
                    R["zz_energy_api"] = _nm
                    break
                except Exception:
                    sene = None
        ST["zz"] = (zz, sene)
    except Exception as _ze:
        warn("Structural Error sonucu eklenemedi; enerji normu hata tahmini atlandi (%s)." % _ze)

    bcs = bc_face_ids(analysis)
    R["bc_types"] = dict([(k, len(vv)) for k, vv in bcs.items()])
    singular_faces = []
    for k, vv in bcs.items():
        if k not in SYMMETRY_TYPES and k not in SMOOTH_TYPES:
            singular_faces += vv

    # ---- denge icin: tepkiler ve uygulanan kuvvet
    reactions = []
    R["reaction_supports"] = []
    R["reaction_support_types"] = []
    for c in analysis.Children:
        if type(c).__name__ in SUPPORT_TYPES and not c.Suppressed:
            fr = sol.AddForceReaction()
            fr.Name = "FEACHECK_Reaction"
            added.append(fr)
            try:
                fr.BoundaryConditionSelection = c
            except Exception as _e:
                warn("'%s' icin tepki okunamiyor (%s); denge kontrolu eksik kalabilir." % (c.Name, type(c).__name__))
                R["reaction_incomplete"] = True
                continue
            reactions.append(fr)
            R["reaction_supports"].append(c.Name)
            R["reaction_support_types"].append(type(c).__name__)
    applied = [0.0, 0.0, 0.0]
    vec_mag = 0.0
    n_vec = 0
    for c in analysis.Children:
        if type(c).__name__ == "Force" and not c.Suppressed:
            if "Component" in str(c.DefineBy):
                applied[0] += q_mm(list(c.XComponent.Output.DiscreteValues)[-1])
                applied[1] += q_mm(list(c.YComponent.Output.DiscreteValues)[-1])
                applied[2] += q_mm(list(c.ZComponent.Output.DiscreteValues)[-1])
            else:
                mag = getattr(c, "Magnitude", None)
                if mag is not None:
                    vec_mag += q_mm(list(mag.Output.DiscreteValues)[-1])
                    n_vec += 1
    R["applied_force_n"] = applied
    if n_vec:
        R["applied_force_vector_mag_n"] = vec_mag
        R["applied_force_vector_count"] = n_vec
    others = [type(c).__name__ for c in analysis.Children if not getattr(c, "Suppressed", False)
              and (type(c).__name__ in ("Pressure", "Moment", "RemoteForce", "BoltPretension", "Bearing")
                   or type(c).__name__ in BODY_LOAD_TYPES)]
    if others:
        R["other_loads"] = True
        R["other_load_types"] = sorted(set(others))

    # ---- kullanici mesh kontrolleri
    R["original_element_size_mm"] = q_mm(mesh.ElementSize)
    R["element_order"] = str(getattr(mesh, "ElementOrder", ""))
    ST["mesh"] = mesh
    ST["orig_size"] = R["original_element_size_mm"]
    usz = user_sizings(mesh)
    ST["usz"] = usz
    R["user_sizings"] = [{"name": c.Name, "size_mm": sz} for c, sz in usz]

    excl = float(CFG["exclusion_mm"])
    if not local and CFG.get("budget_plan", True) and not CFG.get("sizes_fixed"):
        CFG["sizes_mm"] = plan_sizes(mesh, CFG["sizes_mm"], float(CFG.get("ratio", 1.5)))
        R["settings_used"]["sizes_mm"] = CFG["sizes_mm"]
    sizes = CFG["sizes_mm"]
    h0 = sizes[0]
    loc_sz = None
    li = -1
    while li + 1 < len(sizes):
        li += 1
        size = sizes[li]
        if local and li > 0 and loc_sz is None:
            fids = R.get("hot_faces") or []
            adder = getattr(mesh, "AddSizing", None)
            if not fids or adder is None:
                warn("Yerel siklastirma yapilamadi (sicak bolge yuzu bulunamadi); global incelmeye gecildi.")
                local = False
                R["mode"] = "global"
                R["settings_used"]["mode"] = "global"
            else:
                sel = ExtAPI.SelectionManager.CreateSelectionInfo(SelectionTypeEnum.GeometryEntities)
                sel.Ids = fids
                loc_sz = adder()
                loc_sz.Name = "FEACHECK_LocalSizing"
                loc_sz.Location = sel
                added.append(loc_sz)
        if local and li > 0:
            mesh.ElementSize = Quantity("%s [mm]" % h0)
            loc_sz.ElementSize = Quantity("%s [mm]" % size)
        else:
            mesh.ElementSize = Quantity("%s [mm]" % size)
            for c, sz0 in usz:
                c.ElementSize = Quantity("%s [mm]" % (sz0 * size / h0))
        _t0 = now_s()
        mesh.GenerateMesh()
        # Zorla incelt: Mechanical boyutu bazen uygulamaz (supurme/egrilik boyutlandirmasi). Kor set 3 (05.12, elips
        # mil): 5,46 -> 3,64 mm'de dugum 4569 -> 5923 (gercek oran 1,09); GCI anlamsizlasti. Gercek oran
        # (N/N_onceki)^(1/3) < 1,2 ise boyut bir oran daha kuculur, en cok iki kez, dugum siniri icinde.
        forced = []
        prev_n = R["levels"][-1].get("nodes") if (R["levels"] and not local) else None
        while (prev_n and len(forced) < 2 and mesh.Nodes < CFG["max_nodes"]
               and (float(mesh.Nodes) / prev_n) ** (1.0 / 3.0) < 1.2):
            forced.append(size)
            size = round(size / float(CFG.get("ratio", 1.5)), 3)
            mesh.ElementSize = Quantity("%s [mm]" % size)
            for c, sz0 in usz:
                c.ElementSize = Quantity("%s [mm]" % (sz0 * size / h0))
            mesh.GenerateMesh()
        if forced:
            sizes[li] = size
            for j in range(li + 1, len(sizes)):   # sonraki seviyeler yeni boyuttan devam etsin
                sizes[j] = min(sizes[j], round(size / float(CFG.get("ratio", 1.5)) ** (j - li), 3))
            warn("Mesh %s mm'de gercekte incelmedi; boyut %s mm'ye dusuruldu (dugum %d)."
                 % (forced[0], size, mesh.Nodes))
        lv = {"element_size_mm": size, "h_eff_mm": size, "nodes": mesh.Nodes, "elements": mesh.Elements}
        if forced:
            lv["forced_from_mm"] = forced[0]
        lv["t_s"] = {"mesh": round(now_s() - _t0, 1)}
        try:
            mesh.MeshMetric = MeshMetricType.ElementQuality
            lv["quality_min"] = num(mesh.Minimum)
            lv["quality_avg"] = num(mesh.Average)
            mesh.MeshMetric = MeshMetricType.Skewness
            lv["skewness_max"] = num(mesh.Maximum)
            lv["skewness_avg"] = num(mesh.Average)
            mesh.MeshMetric = MeshMetricType.AspectRatio
            lv["aspect_max"] = num(mesh.Maximum)
            mesh.MeshMetric = getattr(MeshMetricType, "None")
        except Exception as e:
            warn("mesh metrigi okunamadi: %s" % e)
        if mesh.Nodes > CFG["max_nodes"]:
            lv["skipped"] = "dugum limiti (%d > %d)" % (mesh.Nodes, CFG["max_nodes"])
            R["levels"].append(lv)
            break
        _t1 = now_s()
        sol.Solve(True)
        lv["t_s"]["solve"] = round(now_s() - _t1, 1)
        lv["state"] = str(sol.ObjectState)
        if "Solved" not in lv["state"] or "Not" in lv["state"]:
            lv["messages"] = solver_messages()
            R["levels"].append(lv)
            R["errors"].append("%s mm mesh ile cozum basarisiz (%s). Mechanical mesajlari: %s" % (
                size, lv["state"], " | ".join(lv["messages"]) or "okunamadi, Messages penceresine bak"))
            break
        lv["max_vm"] = q_mm(eqv.Maximum)
        lv["max_def"] = q_mm(dfm.Maximum)
        if ST.get("eqvu") is not None:
            try:
                lv["max_vm_unavg"] = q_mm(ST["eqvu"].Maximum)
            except Exception as _ue:
                warn("ortalamasiz gerilme okunamadi: %s" % _ue)
        read_s1(lv)
        zz_level(lv)

        read_nodes(lv, eqv, size, excl, singular_faces, local)

        _t3 = now_s()
        if reactions:
            try:
                tot = [0.0, 0.0, 0.0]
                per = []
                for k in range(len(reactions)):
                    fr = reactions[k]
                    rx, ry, rz = q_mm(fr.XAxis), q_mm(fr.YAxis), q_mm(fr.ZAxis)
                    tot[0] += rx
                    tot[1] += ry
                    tot[2] += rz
                    per.append({"name": R["reaction_supports"][k], "r_n": [rx, ry, rz],
                                "type": R["reaction_support_types"][k]})
                lv["reaction_n"] = tot
                lv["reactions_by_support"] = per
            except Exception as e:
                warn("mesnet tepkisi okunamadi: %s" % e)
        lv["t_s"]["react"] = round(now_s() - _t3, 1)
        R["levels"].append(lv)
        if li == len(sizes) - 1 and not R.get("extra_level") and not local and \
                CFG.get("global_extra_level", True) and \
                global_needs_more(R["levels"], float(CFG.get("gci_tol_pct", 5.0)), CFG["max_nodes"]):
            sizes.append(round(size / float(CFG.get("ratio", 1.5)), 3))
            R["extra_level"] = "degisim gurultu duzeyinde ama yonu belirsiz; bir global seviye daha cozuldu"

    # ---- radyus serisi: tepe bir radyusta ve global mesh onu cozemiyorsa o yuze yerel siklastirma
    tgt = radius_target(R["levels"]) if CFG.get("radius_refine", True) and not R["errors"] else None
    if tgt and not local:
        fids, rad, hf, n_arc, src = tgt
        R["radius_trigger"] = {"face_ids": fids, "radius_mm": rad, "elements_on_arc": round(n_arc, 1),
                               "source": src}
        run_radius_series(mesh, sol, eqv, dfm, fids, rad, hf)

    return True


R["ok"] = bool(main())
tojson(R)
_trace_restore()
'''
