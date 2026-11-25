"""Masaüstü kontrol paneli: tüm koşuların tek sayfalık özeti (statik HTML, sunucu gerekmez).

`feacheck panel` ile açılır; her rapordan sonra kendiliğinden yenilenir (<kök>/panel.html). Sayfa:
  - özet kutuları (koşu, model, güvenilir oranı, son koşu),
  - aranabilir/sıralanabilir koşu tablosu (karar, tasarım gerilmesi, GCI, LSR, emniyet, el hesabı farkı, süre),
  - model başına tasarım gerilmesinin koşular boyunca değişimi (aynı modelde tekrar edilebilirlik),
  - seçilen iki koşunun yan yana karşılaştırması (fark ve yüzde fark).
Veri sayfaya gömülür; dosya başka bilgisayara taşınsa da açılır (raporlara bağlantılar göreli yoldur).
"""
from __future__ import annotations

import html
import json
from pathlib import Path

from .report import PALETTE, _verdict
from .store import Store


def _f(x):
    try:
        return None if x is None else float(x)
    except (TypeError, ValueError):
        return None


def row(rid: str, res: dict) -> dict:
    """Bir koşunun panel satırı (yalnız sayılar ve kısa metinler)."""
    ds = res.get("design_stress") or {}
    ind = res.get("indicative_stress") or {}
    q = res.get("quantities") or {}
    src = ds.get("source")
    lsr = ((q.get(src) or {}).get("lsr") or {}) if src else {}
    hc = res.get("hand_calc") or {}
    lv = res.get("levels") or []
    state, head, _ = _verdict(res)
    return {
        "id": rid, "ts": str(res.get("timestamp", ""))[:19], "model": str(res.get("model", "?")).split("|")[0].strip(),
        "analysis": str(res.get("analysis") or ""), "state": state, "verdict": head,
        "design": _f(ds.get("value_mpa")), "fine": _f(ds.get("fine_mesh_mpa")) or _f(ind.get("value_mpa")),
        "gci": _f(ds.get("gci_pct")), "lsr": _f(lsr.get("U_pct")), "lsr_ok": bool(lsr.get("reliable")),
        "sf": _f(ds.get("safety_factor")), "yield": _f((res.get("settings") or {}).get("yield_mpa")),
        "hc_diff": _f(hc.get("diff_pct")), "hc_ok": hc.get("ok"),
        "nodes": max([int(x.get("nodes") or 0) for x in lv] or [0]) or None, "levels": len(lv),
        "dur": _f(res.get("duration_s")), "deform": _f(((q.get("max_deformation") or {}).get("values") or [None])[-1]),
        "sing": (res.get("singularity") or {}).get("kind") or "",
        "warn": len(res.get("warnings") or []), "err": len(res.get("errors") or []),
        "report": f".feacheck/runs/{rid}/report.html",
    }


def collect(store: Store) -> list[dict]:
    out = []
    runs = store.dir / "runs"
    if not runs.is_dir():
        return out
    for d in runs.iterdir():
        f = d / "result.json"
        if not f.is_file():
            continue
        try:
            out.append(row(d.name, json.loads(f.read_text(encoding="utf-8"))))
        except (ValueError, OSError, KeyError, TypeError):
            continue
    out.sort(key=lambda r: r["ts"], reverse=True)
    return out


CSS = """
:root{--ink:%(ink)s;--mute:%(mute)s;--rule:%(grid)s;--paper:%(paper)s;--card:#fff;--blue:%(blue)s;
--ok:%(ok)s;--warn:%(warn)s;--bad:%(bad)s;--hl:#EAF0F6}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]){--ink:#E6EDF3;--mute:#9AA7B4;--rule:#33404D;
--paper:#11171D;--card:#18212A;--blue:#7FB0E0;--ok:#5FBF86;--warn:#E0A040;--bad:#F07A6E;--hl:#1F2C3A}}
:root[data-theme=dark]{--ink:#E6EDF3;--mute:#9AA7B4;--rule:#33404D;--paper:#11171D;--card:#18212A;--blue:#7FB0E0;
--ok:#5FBF86;--warn:#E0A040;--bad:#F07A6E;--hl:#1F2C3A}
*{box-sizing:border-box}
body{margin:0;background:var(--paper);color:var(--ink);font:14px/1.5 "Segoe UI",system-ui,sans-serif}
main{max-width:1240px;margin:0 auto;padding:28px 16px 60px}
h1{font-size:26px;margin:0 0 4px} h2{font-size:18px;margin:36px 0 10px;border-top:1.5px solid var(--ink);padding-top:14px}
.sub{color:var(--mute);margin:0 0 12px}
.tiles{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:18px 0}
.tile{background:var(--card);border:1px solid var(--rule);border-radius:6px;padding:12px 14px}
.tile b{display:block;font-size:26px;font-variant-numeric:tabular-nums} .tile span{color:var(--mute);font-size:13px}
.bar{display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin:8px 0 10px}
input[type=search]{font:inherit;padding:6px 10px;border:1px solid var(--rule);border-radius:4px;background:var(--card);color:var(--ink);min-width:260px}
button{font:inherit;padding:6px 12px;border:1px solid var(--ink);border-radius:4px;background:var(--card);color:var(--ink);cursor:pointer}
button:disabled{opacity:.4;cursor:default}
.scroll{overflow-x:auto;background:var(--card);border:1px solid var(--rule);border-radius:6px}
table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}
th,td{padding:6px 9px;border-bottom:1px solid var(--rule);text-align:right;white-space:nowrap}
th{color:var(--mute);font-weight:500;font-size:12.5px;cursor:pointer;user-select:none;position:sticky;top:0;background:var(--card)}
th.l,td.l{text-align:left} tr:hover td{background:var(--hl)} tr.sel td{background:var(--hl);font-weight:600}
.dot{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:6px;vertical-align:1px}
.ok{color:var(--ok)} .warn{color:var(--warn)} .bad{color:var(--bad)} .mute{color:var(--mute)}
a{color:var(--blue)}
.trend{display:grid;grid-template-columns:repeat(auto-fill,minmax(270px,1fr));gap:12px}
.tcard{background:var(--card);border:1px solid var(--rule);border-radius:6px;padding:10px 12px}
.tcard h3{font-size:13.5px;margin:0 0 2px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
svg text{fill:var(--mute);font-size:10.5px}
#cmp table td:first-child{text-align:left;color:var(--mute)}
#tip{position:fixed;pointer-events:none;background:var(--ink);color:var(--paper);padding:4px 8px;border-radius:4px;font-size:12px;display:none}
footer{margin-top:40px;color:var(--mute);font-size:12.5px}
@media(max-width:760px){.tiles{grid-template-columns:1fr 1fr}}
"""

JS = r"""
const D = DATA;
const fmt = (x, d=1) => x==null ? '–' : x.toLocaleString('tr-TR',{maximumFractionDigits:d,minimumFractionDigits:d>1?0:0});
const pct = (x) => x==null ? '–' : '%'+fmt(x,2);
const COLS = [
  ['', 'sel', null], ['Tarih','ts','l'], ['Model','model','l'], ['Karar','verdict','l'],
  ['Tasarım [MPa]','design'], ['GCI','gci'], ['LSR U','lsr'], ['Emniyet','sf'], ['El hesabı farkı','hc_diff'],
  ['Düğüm (ince)','nodes'], ['Seviye','levels'], ['Süre [s]','dur'], ['Uyarı','warn'], ['', 'report', null]];
let sortKey='ts', sortDir=-1, q='', sel=[];
function cell(r,k){
  switch(k){
    case 'sel': return `<input type=checkbox aria-label="karşılaştır" ${sel.includes(r.id)?'checked':''} data-id="${r.id}">`;
    case 'verdict': return `<span class="dot" style="background:var(--${r.state})"></span>${esc(r.verdict)}`;
    case 'design': return fmt(r.design);
    case 'gci': return pct(r.gci);
    case 'lsr': return r.lsr==null?'–':pct(r.lsr)+(r.lsr_ok?'':' *');
    case 'sf': return r.sf==null?'–':`<span class="${r.sf<1?'bad':r.sf<1.5?'warn':''}">${fmt(r.sf,2)}</span>`;
    case 'hc_diff': if(r.hc_diff==null&&r.hc_ok!=null) return r.hc_ok?'aralıkta':'<span class=bad>aralık dışı</span>';
      return r.hc_diff==null?'<span class=mute>yok</span>':`<span class="${r.hc_ok?'':'bad'}">${r.hc_diff>0?'+':''}${fmt(r.hc_diff,Math.abs(r.hc_diff)<1?2:1)}%</span>`;
    case 'nodes': return r.nodes==null?'–':r.nodes.toLocaleString('tr-TR');
    case 'dur': return fmt(r.dur,0);
    case 'warn': return r.err?`<span class=bad>${r.err} hata</span>`:(r.warn||'');
    case 'report': return `<a href="${r.report}">rapor</a>`;
    case 'ts': return r.ts.replace('T',' ').slice(0,16);
    default: return esc(String(r[k]??''));
  }
}
function esc(s){return s.replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]))}
function rows(){
  const t=q.toLowerCase();
  let R=D.filter(r=>!t||(r.model+' '+r.verdict+' '+r.analysis).toLowerCase().includes(t));
  R.sort((a,b)=>{const x=a[sortKey],y=b[sortKey]; if(x==null)return 1; if(y==null)return -1; return (x>y?1:x<y?-1:0)*sortDir;});
  return R;
}
function drawTable(){
  const R=rows();
  let h='<table><thead><tr>'+COLS.map(([n,k,a])=>`<th class="${a==='l'?'l':''}" data-k="${k}" ${a===null?'':'tabindex=0'}>${n}${k===sortKey?(sortDir>0?' ▲':' ▼'):''}</th>`).join('')+'</tr></thead><tbody>';
  h+=R.map(r=>`<tr class="${sel.includes(r.id)?'sel':''}">`+COLS.map(([n,k,a])=>`<td class="${a==='l'?'l':''}">${cell(r,k)}</td>`).join('')+'</tr>').join('');
  h+='</tbody></table>';
  document.getElementById('runs').innerHTML=h;
  document.getElementById('count').textContent=`${R.length} / ${D.length} koşu`;
  document.querySelectorAll('#runs th[tabindex]').forEach(th=>{const f=()=>{const k=th.dataset.k; if(k===sortKey)sortDir*=-1; else{sortKey=k;sortDir=(k==='ts'?-1:1);} drawTable();};
    th.onclick=f; th.onkeydown=e=>{if(e.key==='Enter')f();};});
  document.querySelectorAll('#runs input[type=checkbox]').forEach(cb=>cb.onchange=()=>{const id=cb.dataset.id;
    if(cb.checked){sel.push(id); if(sel.length>2) sel.shift();} else sel=sel.filter(x=>x!==id); drawTable(); drawCmp();});
}
function drawCmp(){
  const el=document.getElementById('cmp');
  if(sel.length<2){el.innerHTML='<p class=sub>Tabloda iki koşu işaretle; burada yan yana karşılaştırılır.</p>';return;}
  const [a,b]=sel.map(id=>D.find(r=>r.id===id));
  const M=[['Model','model',0],['Tarih','ts',0],['Karar','verdict',0],['Tasarım gerilmesi [MPa]','design',1],['İnce mesh değeri [MPa]','fine',1],
    ['GCI [%]','gci',1],['LSR U [%]','lsr',1],['Emniyet katsayısı','sf',1],['Akma [MPa]','yield',1],['El hesabı farkı [%]','hc_diff',1],
    ['Maks. deformasyon [mm]','deform',1],['En ince düğüm','nodes',1],['Seviye','levels',1],['Süre [s]','dur',1],['Tekillik','sing',0]];
  let h='<div class=scroll><table><tr><th class=l>Büyüklük</th><th>A</th><th>B</th><th>B − A</th><th>Fark %</th></tr>';
  for(const [n,k,num] of M){const x=a[k],y=b[k];
    let d='',p='';
    if(num&&x!=null&&y!=null){d=fmt(y-x,k==='deform'?5:2); p=x?((y-x)/Math.abs(x)*100):null; p=p==null?'–':(p>0?'+':'')+fmt(p,2)+'%';}
    const show=v=>v==null?'–':(typeof v==='number'?(k==='deform'?fmt(v,5):k==='nodes'?v.toLocaleString('tr-TR'):fmt(v,2)):esc(String(v)));
    h+=`<tr><td>${n}</td><td>${show(x)}</td><td>${show(y)}</td><td>${d}</td><td>${p}</td></tr>`;}
  h+='</table></div>';
  const same=a.model===b.model;
  h+=`<p class=sub>${same?'Aynı model: fark, ayarlar ya da model değişikliği kadar olmalı; ayarlar aynıysa farkın GCI bandı içinde kalması beklenir.':'Farklı modeller: karşılaştırma yalnız bilgi amaçlı.'}</p>`;
  el.innerHTML=h;
}
function drawTrend(){
  const by={}; D.forEach(r=>{if(r.design!=null)(by[r.model]=by[r.model]||[]).push(r);});
  const models=Object.keys(by).filter(m=>by[m].length>=2);
  const el=document.getElementById('trend');
  if(!models.length){el.innerHTML='<p class=sub>Aynı modelin iki ve daha fazla koşusu olduğunda tasarım gerilmesinin koşular boyunca değişimi burada görünür.</p>';return;}
  el.innerHTML='<div class=trend>'+models.map(m=>{
    const R=by[m].slice().sort((a,b)=>a.ts<b.ts?-1:1); const W=250,H=70,pad=6;
    const lo=Math.min(...R.map(r=>r.design*(1-(r.gci||0)/100))), hi=Math.max(...R.map(r=>r.design*(1+(r.gci||0)/100)));
    const sp=(hi-lo)||1, X=i=>pad+(W-2*pad)*(R.length===1?0.5:i/(R.length-1)), Y=v=>H-pad-(H-2*pad)*(v-lo)/sp;
    const band=R.map((r,i)=>`<line x1="${X(i)}" x2="${X(i)}" y1="${Y(r.design*(1+(r.gci||0)/100))}" y2="${Y(r.design*(1-(r.gci||0)/100))}" stroke="var(--rule)" stroke-width="5" stroke-linecap="round"/>`).join('');
    const pts=R.map((r,i)=>`${X(i)},${Y(r.design)}`).join(' ');
    const dots=R.map((r,i)=>`<circle cx="${X(i)}" cy="${Y(r.design)}" r="4" fill="var(--${r.state})" stroke="var(--card)" stroke-width="2" data-t="${esc(r.ts.slice(0,16).replace('T',' '))}: ${fmt(r.design)} MPa ± %${fmt(r.gci||0,2)}"/>`).join('');
    const last=R[R.length-1], first=R[0];
    return `<div class=tcard><h3 title="${esc(m)}">${esc(m)}</h3><span class=sub>${R.length} koşu · son ${fmt(last.design)} MPa · ilk ${fmt(first.design)} MPa</span>
      <svg viewBox="0 0 ${W} ${H}" width="100%" role="img" aria-label="${esc(m)} tasarım gerilmesi">${band}<polyline points="${pts}" fill="none" stroke="var(--blue)" stroke-width="2"/>${dots}</svg></div>`;}).join('')+'</div>';
  const tip=document.getElementById('tip');
  el.querySelectorAll('circle').forEach(c=>{c.onmouseenter=e=>{tip.textContent=c.dataset.t;tip.style.display='block';};
    c.onmousemove=e=>{tip.style.left=(e.clientX+12)+'px';tip.style.top=(e.clientY+12)+'px';}; c.onmouseleave=()=>tip.style.display='none';});
}
function tiles(){
  const models=new Set(D.map(r=>r.model)).size, ok=D.filter(r=>r.state==='ok').length;
  const last=D.slice().sort((a,b)=>a.ts<b.ts?1:-1)[0];
  const T=[[D.length,'koşu'],[models,'model'],[D.length?Math.round(100*ok/D.length)+'%':'–','güvenilir karar'],
           [last?last.ts.replace('T',' ').slice(0,16):'–','son koşu'+(last?' · '+esc(last.model):'')]];
  document.getElementById('tiles').innerHTML=T.map(([b,s])=>`<div class=tile><b>${b}</b><span>${s}</span></div>`).join('');
}
document.getElementById('q').oninput=e=>{q=e.target.value;drawTable();};
tiles(); drawTable(); drawCmp(); drawTrend();
"""


def write_panel(store: Store, out: Path | None = None, only: list[str] | None = None, last: bool = False) -> Path:
    """only: model adında bu metinlerden biri geçen koşular; last: her modelin yalnız son koşusu (vitrin)."""
    data = collect(store)
    if only:
        data = [r for r in data if any(o.lower() in r["model"].lower() for o in only)]
    if last:
        seen = set()
        data = [r for r in data if not (r["model"] in seen or seen.add(r["model"]))]
    out = out or (store.root / "panel.html")
    css = CSS
    for k, v in PALETTE.items():
        css = css.replace(f"%({k})s", v)
    js = JS.replace("DATA", json.dumps(data, ensure_ascii=False).replace("</", "<\\/"), 1)
    doc = f"""<!DOCTYPE html><html lang="tr"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>feacheck paneli</title><style>{css}</style>
<main>
<h1>feacheck paneli</h1>
<p class="sub">Tüm doğrulama koşuları: {html.escape(str(store.root))}. Her rapordan sonra kendiliğinden yenilenir.</p>
<div class="tiles" id="tiles"></div>
<h2>Koşular</h2>
<div class="bar"><input type="search" id="q" placeholder="Model ya da karar ara" aria-label="Koşu ara"><span class="sub" id="count"></span></div>
<div class="scroll" id="runs"></div>
<p class="sub">Sütun başlığına tıklayarak sırala. LSR U: dört ve daha fazla seviyede en küçük kareler belirsizliği
(Eça &amp; Hoekstra 2014); * işareti Fs = 3 (veri düzensiz). El hesabı farkı kırmızıysa tolerans dışında.</p>
<h2>Karşılaştırma</h2><div id="cmp"></div>
<h2>Aynı modelin koşuları</h2>
<p class="sub">Nokta tasarım gerilmesi (renk karar), gri çubuk GCI bandı. Ayar değiştirmeden tekrarlanan koşular
aynı bant içinde kalmalı.</p>
<div id="trend"></div>
<footer>feacheck: doğrulama (verification) aracı. Panel yerel bir dosyadır; internete bir şey göndermez.</footer>
</main><div id="tip" role="tooltip"></div>
<script>{js}</script>
</html>"""
    out.write_text(doc, encoding="utf-8")
    return out
