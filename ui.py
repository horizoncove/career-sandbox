# -*- coding: utf-8 -*-
"""Career Sandbox — 页面与样式（几何构成方向定稿版）。

设计令牌与 dir-3 一致：近黑底 / 暖白字 / 朱红 / 青 / 48px 网格 / 3px 分隔 / 零圆角。
"""

CSS = r"""
:root{
  --paper:#121110; --ink:#EFE9DA; --red:#E4351E; --teal:#45B5A8; --dim:#B4AB96;
  --grid:rgba(239,233,218,.07); --line:rgba(239,233,218,.22);
  --mono:ui-monospace,"SF Mono",Menlo,Consolas,monospace;
  --sans:"Archivo",-apple-system,"Segoe UI","Helvetica Neue",Arial,sans-serif;
}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{margin:0;color:var(--ink);font:400 15px/1.6 var(--sans);background-color:var(--paper);
  background-image:linear-gradient(to right,var(--grid) 1px,transparent 1px),
                   linear-gradient(to bottom,var(--grid) 1px,transparent 1px);
  background-size:48px 48px}
a{color:var(--ink)}
.frame{max-width:1280px;margin:0 auto;padding:0 28px}
.rule{border-top:3px solid var(--ink);margin:0}
.mono{font-family:var(--mono)}
.note{font:400 14px/1.7 var(--mono);color:var(--dim)}
.bad{color:var(--red)} .good{color:var(--teal)}

/* top bar */
.top{display:flex;align-items:stretch;border-bottom:3px solid var(--ink)}
.top .name{flex:1;padding:18px 0 16px 28px}
.top .name b{display:block;font-size:16px;letter-spacing:-.01em}
.top .name span{font:400 14px/1.8 var(--mono);color:var(--dim)}
.top .acts{display:flex;align-items:stretch}
.top .acts a,.top .acts button{display:flex;align-items:center;background:none;border:0;
  border-left:3px solid var(--ink);color:var(--ink);font:600 14px/1 var(--sans);
  padding:0 18px;cursor:pointer;text-decoration:none}
.top .acts a:hover,.top .acts button:hover{background:rgba(239,233,218,.08)}
.top .sq{width:72px;border-left:3px solid var(--ink);background:var(--red)}

/* hero */
.hero{position:relative;padding:54px 0 40px;overflow:hidden}
.hero h1{font-size:clamp(44px,8vw,112px);line-height:.92;letter-spacing:-.05em;font-weight:800;margin:0;max-width:740px}
.hero h1 u{text-decoration:none;color:var(--red)}
.hero p{max-width:430px;margin:26px 0 0;font-size:16px;color:#CDC5B2}
.gapshape{position:absolute;right:6px;top:34px;width:250px;height:250px}
.gapshape .c{position:absolute;inset:0;border-radius:50%;background:var(--red)}
.gapshape .bite{position:absolute;width:145px;height:145px;border-radius:50%;background:var(--paper);right:-16px;top:20px}
.gapshape .num{position:absolute;left:24px;bottom:42px;color:var(--ink);font-weight:800;font-size:44px;letter-spacing:-.05em}
.gapshape .num span{font-size:15px;font-weight:600;color:#000}

/* forms */
label{display:block;font:400 14px/1.3 var(--mono);color:var(--dim);margin:0 0 8px}
input[type=file]{width:100%;border:3px dashed var(--line);background:#1B1917;color:var(--dim);
  padding:14px;font:400 14px/1.5 var(--mono);cursor:pointer}
input[type=file]:hover{border-color:var(--ink);color:var(--ink)}
.mic{display:inline-flex;align-items:center;gap:8px}
.mic.on{background:var(--red);border-color:var(--red);color:#fff}
@media print{
  body{background:#fff;color:#111;background-image:none}
  .top,.stagehead,.rule,footer,.shapes,button,.note{display:none!important}
  .credential{background:#fff;color:#111;border-top:3px solid #111}
  .credential .score .c{background:#E4351E}
  .credential .score .bite{background:#fff}
  .credential p,.credential .split span,.caption{color:#333}
  .quote{border-color:#111;background:#fafafa;color:#111}
}
textarea,input[type=text],input[type=email],input[type=password]{width:100%;border:3px solid var(--ink);
  background:#1B1917;padding:12px;font:400 15px/1.6 var(--sans);color:var(--ink);border-radius:0;resize:vertical}
textarea:focus,input:focus{outline:3px solid var(--teal);outline-offset:-6px}
textarea.mono{font:400 14px/1.7 var(--mono)}
button.big{font:800 15px/1 var(--sans);background:var(--ink);color:var(--paper);border:3px solid var(--ink);
  padding:16px 26px;cursor:pointer}
button.big:hover{background:var(--red);border-color:var(--red);color:#fff}
button.big[disabled]{opacity:.55;cursor:progress}
button.line{background:none;color:var(--ink);border:3px solid var(--ink);font:700 14px/1 var(--sans);
  padding:14px 20px;cursor:pointer}
button.line:hover{background:var(--ink);color:var(--paper)}
.row{display:flex;gap:14px;flex-wrap:wrap;align-items:center}

/* intake / result */
.intake{padding:34px 0 40px;display:grid;grid-template-columns:1fr 1fr;gap:28px}
.go{padding:0 0 48px;display:flex;align-items:center;gap:18px;flex-wrap:wrap}
.result{display:none;padding:0 0 52px}
.result.on{display:block}
table.gaps{width:100%;border-collapse:collapse}
.gaps th{text-align:left;font:400 14px/1.4 var(--mono);color:var(--dim);padding:0 0 10px;border-bottom:3px solid var(--ink)}
.gaps td{padding:15px 0;border-bottom:1px solid var(--line);font-size:16px;vertical-align:top}
.gaps td:last-child{width:120px;text-align:right;font:600 13px/1.4 var(--mono)}
.scorebar{display:flex;align-items:flex-end;gap:16px;margin:0 0 20px}
.scorebar b{font-size:64px;line-height:.85;font-weight:800;letter-spacing:-.05em;min-width:56px;display:inline-block}\n.scorebar b:empty{display:none}

/* stages */
.stagehead{display:flex;align-items:flex-end;justify-content:space-between;gap:20px;padding:26px 0 18px}
.stagehead h2{font-size:clamp(26px,3.2vw,42px);line-height:1;letter-spacing:-.04em;font-weight:800;margin:0}
.stagehead .k{font:400 14px/1.6 var(--mono);color:var(--dim);text-align:right}
.shapes{display:grid;grid-template-columns:repeat(3,1fr);border-top:3px solid var(--ink)}
.shapes button{background:none;border:0;border-right:1px solid var(--ink);padding:18px 16px 16px;text-align:left;
  cursor:pointer;display:grid;grid-template-columns:34px 1fr;gap:12px;align-items:center;color:var(--ink)}
.shapes button:last-child{border-right:0}
.shapes b{display:block;font-size:14px}
.shapes small{font:400 13px/1.6 var(--mono);color:var(--dim)}
.shapes button[aria-selected=true]{background:var(--ink);color:var(--paper)}
.shapes button[aria-selected=true] small{color:#55503F}
.mark-sq{width:26px;height:26px;background:var(--ink)}
.shapes button[aria-selected=true] .mark-sq{background:var(--paper)}
.mark-ci{width:26px;height:26px;border-radius:50%;background:var(--red)}
.mark-tr{width:0;height:0;border-left:13px solid transparent;border-right:13px solid transparent;border-bottom:24px solid var(--teal)}
.panel{display:none;padding:28px 0 40px}
.panel.on{display:block}
.twocol{display:grid;grid-template-columns:1fr 1fr;gap:34px}
.twocol h3{font-size:20px;letter-spacing:-.02em;margin:0 0 10px;font-weight:800}
.twocol p{font-size:15px;color:#CDC5B2;margin:0 0 12px}
.quote{border:3px solid var(--ink);padding:14px 16px;font-size:15px;background:#1B1917}
.after strong{font-weight:800;background:linear-gradient(transparent 60%,rgba(228,53,30,.4) 60%)}
.qa{display:grid;gap:14px;margin-top:8px}
.qa>div{border-left:3px solid var(--ink);padding-left:14px}
.qa b{display:block;font:400 13px/1.8 var(--mono);color:var(--dim)}
.clockrow{display:flex;justify-content:space-between;align-items:baseline;margin-bottom:12px;
  font:400 14px/1.4 var(--mono);color:var(--dim)}
.clockrow b{color:var(--ink);font-size:15px}
.weights{display:grid;grid-template-columns:1fr 1fr;gap:24px;margin-top:18px}
.weights b{font-size:30px;font-weight:800;letter-spacing:-.04em;display:block;line-height:1}
.weights span{font:400 14px/1.6 var(--mono);color:var(--dim)}

/* credential */
.credential{background:#EFE9DA;color:#121110;margin-top:6px}
.credential .inner{max-width:1280px;margin:0 auto;padding:50px 28px 58px;display:grid;
  grid-template-columns:300px 1fr;gap:44px}
.credential .score{position:relative;width:200px;height:200px}
.credential .score .c{position:absolute;inset:0;border-radius:50%;background:var(--red)}
.credential .score .bite{position:absolute;width:114px;height:114px;border-radius:50%;background:#EFE9DA;right:-13px;top:17px}
.credential .score b{position:absolute;left:20px;bottom:38px;font-size:50px;letter-spacing:-.05em;color:#121110}
.credential h3{font-size:26px;letter-spacing:-.03em;margin:0 0 8px;font-weight:800}
.credential p{color:#454034;font-size:15px;margin:0 0 16px;max-width:560px}
.credential .split{display:grid;grid-template-columns:1fr 1fr;gap:24px;max-width:520px}
.credential .split b{display:block;font-size:24px;font-weight:800;letter-spacing:-.03em}
.credential .split span{font:400 13px/1.7 var(--mono);color:#55503F}
button.light{margin-top:22px;border:3px solid #121110;background:transparent;color:#121110;
  font:800 13px/1 var(--sans);padding:13px 20px;cursor:pointer}
button.light:hover{background:#121110;color:#EFE9DA}
.caption{margin-top:16px;font:400 13px/1.7 var(--mono);color:#55503F;max-width:520px}

/* auth card */
.authcard{max-width:520px;margin:48px auto 80px;border:3px solid var(--ink);padding:28px}
.authcard h2{margin:0 0 6px;font-size:26px;letter-spacing:-.03em}
.authcard .field{margin:16px 0}
.authcard .swap{font:400 14px/1.7 var(--mono);color:var(--dim);margin-top:16px}

.gbtn{display:block;text-align:center;border:3px solid var(--ink);padding:14px;margin-top:16px;
  font:800 14px/1 var(--sans);color:var(--ink);text-decoration:none;background:#EFE9DA;color:#121110}
.gbtn:hover{background:var(--red);border-color:var(--red);color:#fff}
.sso-label{font:400 14px/1.3 var(--mono);color:var(--dim);margin:18px 0 8px}
.sso{display:grid;grid-template-columns:1fr 1fr;gap:0;border:3px solid var(--ink)}
.sso a{display:flex;align-items:center;justify-content:center;gap:10px;padding:16px 12px;
  font:800 14px/1 var(--sans);color:var(--ink);text-decoration:none;background:transparent;
  border-right:3px solid var(--ink);border-bottom:3px solid var(--ink)}
.sso a:nth-child(2n){border-right:0}
.sso a:nth-child(n+3){border-bottom:0}
.sso a:hover{background:var(--red);color:#fff}
.sso a svg{width:16px;height:16px;flex:0 0 16px}
.auth-or{text-align:center;margin:18px 0 0;position:relative}
.auth-or span{font:400 14px/1.7 var(--mono);color:var(--dim);background:var(--paper);padding:0 10px;position:relative}
.auth-or:before{content:"";position:absolute;left:0;right:0;top:50%;border-top:1px solid var(--line)}
.pricegrid{display:grid;grid-template-columns:repeat(3,1fr);gap:0;border-top:3px solid var(--ink);
  border-bottom:3px solid var(--ink)}
.pricegrid>div{padding:24px 20px;border-right:1px solid var(--ink)}
.pricegrid>div:last-child{border-right:0}
.pricegrid h3{margin:0 0 6px;font-size:19px;letter-spacing:-.02em}
.pricegrid .amount{font-size:38px;font-weight:800;letter-spacing:-.04em;line-height:1;margin:10px 0 4px}
.pricegrid .amount small{font-size:14px;font-weight:400;letter-spacing:0;color:var(--dim)}
.pricegrid ul{list-style:none;padding:0;margin:14px 0 18px;font-size:14px;color:#CDC5B2}
.pricegrid li{padding:4px 0;border-bottom:1px solid var(--line)}
.mono-input{display:flex;gap:12px;flex-wrap:wrap;margin-top:14px}
.mono-input input{flex:1;min-width:220px}
.codetable{width:100%;border-collapse:collapse;font:400 13px/1.5 var(--mono)}
.codetable th{text-align:left;color:var(--dim);font-weight:400;padding:6px 8px;border-bottom:1px solid var(--line)}
.codetable td{padding:6px 8px;border-bottom:1px solid var(--line)}

/* toast / status */
#toast{position:fixed;left:50%;bottom:28px;transform:translateX(-50%);background:var(--ink);color:var(--paper);
  font:600 14px/1 var(--sans);padding:14px 18px;display:none;z-index:60}
#toast.on{display:block}
footer{max-width:1280px;margin:0 auto;padding:22px 28px 60px;font:400 13px/1.8 var(--mono);color:var(--dim)}

@media(max-width:900px){
  .gapshape{position:relative;margin:28px 0 0;width:190px;height:190px}
  .hero{padding:40px 0 28px}
  .hero h1{font-size:clamp(38px,11vw,64px)}
  .hero p{font-size:15px}
  .intake,.twocol{grid-template-columns:1fr}
  .credential .inner{grid-template-columns:1fr;gap:26px}
  .shapes{grid-template-columns:1fr}
  .shapes button{border-right:0;border-bottom:1px solid var(--ink)}
  .top .acts a,.top .acts button{padding:0 12px;font-size:13px}
  .top .name{padding:14px 0 12px 16px}
  .top .name span{display:none}
  .top .sq{width:36px}
  .frame{padding:0 16px}
  .stagehead{flex-direction:column;align-items:flex-start;gap:8px}
  .stagehead .k{text-align:left}
  .sso{grid-template-columns:1fr}
  .sso a{border-right:0;border-bottom:3px solid var(--ink)}
  .sso a:nth-child(n+3){border-bottom:3px solid var(--ink)}
  .sso a:last-child{border-bottom:0}
}
"""

BASE_JS = r"""
const CS_BASE=(window.CS_BASE!==undefined?window.CS_BASE:'');
const go=(p)=>{location.href=CS_BASE+p;};
const $=(s)=>document.querySelector(s), $$=(s)=>document.querySelectorAll(s);
function toast(t){const el=$('#toast');el.textContent=t;el.classList.add('on');
  clearTimeout(window.__tt);window.__tt=setTimeout(()=>el.classList.remove('on'),2600);}
async function api(path,body){
  const r=await fetch(CS_BASE+path,{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify(body||{})});
  const j=await r.json().catch(()=>({}));
  if(!r.ok){const e=new Error(j.error||('HTTP '+r.status));e.status=r.status;throw e;}
  return j;
}
function esc(s){return String(s==null?'':s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));}
function markBold(s){return esc(s).replace(/\*\*(.+?)\*\*/g,'<strong>$1</strong>');}
"""


BASE = ""  # app.main() overwrites with CS_BASE


def href(p: str) -> str:
    if not p.startswith("/"):
        p = "/" + p
    return f"{BASE}{p}"


def _top(logged_in: bool, credits: int = 0, name: str = "") -> str:
    right = (
        f'<a href="{href("/workspace")}">Workspace</a>'
        f'<button onclick="go(\'/logout\')">{esc_attr(name or "Sign out")}</button>'
        if logged_in else
        f'<a href="{href("/login")}">Sign in</a><a href="{href("/register")}">Get 20 credits</a>'
    )
    return f"""<div class="top">
  <div class="name"><b><a href="{href("/")}" style="text-decoration:none">Career Sandbox</a></b>
    <span>work samples, not keywords</span></div>
  <div class="acts">{right}</div>
  <div class="sq"></div>
</div>"""


def esc_attr(s: str) -> str:
    return (s or "").replace("&", "&amp;").replace('"', "&quot;").replace("<", "&lt;")


def page(title: str, body: str, logged_in: bool = False, name: str = "", extra_js: str = "") -> str:
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc_attr(title)}</title><style>{CSS}</style>
<script>window.CS_BASE="{BASE}";</script></head>
<body>
{_top(logged_in, name=name)}
{body}
<div id="toast"></div>
<script>{BASE_JS}{extra_js}</script>
</body></html>"""


# ---------------------------------------------------------------- landing
LANDING_BODY = """
<div class="frame">
  <section class="hero">
    <h1>Prove you can<br>ship <u>with AI</u>.</h1>
    <p>A resume is a claim. A work sample is evidence. Paste both texts and we draw the distance between
       them — then you get three rounds to close it.</p>
    <div class="gapshape"><div class="c"></div><div class="bite"></div>
      <div class="num" id="heroscore">74<span>/100</span></div></div>
  </section>
</div>
<hr class="rule">
<div class="frame">
  <section class="intake">
    <div><label for="resume">Your resume text</label>
      <textarea id="resume" rows="7" placeholder="Paste it. It stays in your tab until you save a profile."></textarea></div>
    <div><label for="jd">The job description</label>
      <textarea id="jd" rows="7" placeholder="The posting itself, not a summary of it."></textarea></div>
  </section>
  <div class="go">
    <button class="big" id="scan">Draw the gap</button>
    <button class="line" id="sample">Use the sample pair</button>
    <span class="note" id="hint">one free scan per day without an account</span>
  </div>

  <section class="result" id="result">
    <div class="scorebar"><b id="score">—</b><span class="note" id="verdict"></span></div>
    <table class="gaps"><thead><tr><th>What the posting asks for and your lines do not show</th><th>Weight</th></tr></thead>
      <tbody id="gaps"></tbody></table>
    <p class="note" id="src" style="margin-top:14px"></p>
    <div class="row" style="margin-top:26px">
      <button class="big" onclick="go('/workspace')">Open the workspace</button>
      <span class="note">rewrite · pressure round · timed sample</span>
    </div>
  </section>
</div>
<hr class="rule">
<div class="frame">
  <div class="stagehead"><h2>How the three rounds work.</h2>
    <span class="k">about 65 minutes<br>one credential at the end</span></div>
  <div class="twocol" style="padding-bottom:56px">
    <div>
      <h3>Rewrite one bullet</h3>
      <p>We show what the reader cannot see — no owner, no scale, no decision, no result — then you rewrite it and keep the version that survives.</p>
      <h3 style="margin-top:26px">Pressure round</h3>
      <p>Five or six follow-ups that attack your weakest line. The next question starts from what you said last time, not from a script.</p>
    </div>
    <div>
      <h3>Timed sample</h3>
      <p>Thirty to forty-five minutes on a real business task with your own AI stack. What gets scored is the artifact plus the trace of how you drove the model.</p>
      <h3 style="margin-top:26px">The credential</h3>
      <p>Two published weights: deliverable usability 60%, AI orchestration 40%. A public page you can put in a profile — no login needed to open it.</p>
    </div>
  </div>
</div>
<div class="frame">
  <div class="stagehead"><h2>Credits.</h2><span class="k">one scan is free<br>the rest is metered</span></div>
  <div class="pricegrid">
    <div>
      <h3>Start</h3>
      <div class="amount">free</div>
      <p class="note">20 credits when you sign up</p>
      <ul><li>1 free scan / day, no account</li><li>About 6 sniper runs</li><li>Public credential page</li></ul>
      <button class="big" onclick="go('/register')">Create account</button>
    </div>
    <div>
      <h3>Credit pack</h3>
      <div class="amount">60<small> credits</small></div>
      <p class="note">one-off, no subscription</p>
      <ul><li>About 20 sniper runs</li><li>Or 10 pressure rounds</li><li>Never expires</li></ul>
      <button class="big" data-plan="pack" id="buy-pack">Buy pack</button>
    </div>
    <div>
      <h3>Season pass</h3>
      <div class="amount">400<small> credits</small></div>
      <p class="note">for one recruiting season</p>
      <ul><li>Everything above</li><li>Enough for a full search</li><li>Priority on new rounds</li></ul>
      <button class="big" data-plan="pass" id="buy-pass">Buy pass</button>
    </div>
  </div>
  <div style="padding:26px 0 60px">
    <p class="note" id="paynote">Payments switch on once the store is connected — an invite code works today.</p>
    <label for="code">Invite code</label>
    <div class="mono-input">
      <input type="text" id="code" placeholder="CS-XXXXXX">
      <button class="line" id="redeem">Redeem</button>
    </div>
  </div>
</div>
<footer>Sample numbers until a model is connected · no invented employers, no testimonial wall</footer>
"""

LANDING_JS = r"""
const SAMPLE_RESUME=`Alex Chen - B.S. Computer Science & Economics (2027)
- Built a campus event app with 1,800+ monthly users; improved 7-day retention by 19%.
- Ran user interviews and prioritized the roadmap.
- Wrote marketing posts with two teammates.`;
const SAMPLE_JD=`Associate Product Manager (Growth & Onboarding)
- Partner with engineering and design to reduce onboarding friction
- Run A/B experiments; define activation and retention KPIs
- Query funnels in SQL; translate findings into roadmap bets
- Ship AI-assisted workflows and measure their guardrails`;

$('#sample').onclick=()=>{$('#resume').value=SAMPLE_RESUME;$('#jd').value=SAMPLE_JD;
  $('#hint').textContent='sample pair loaded — press Draw the gap';};

async function buy(plan){
  try{
    const j=await api('/api/stripe/checkout',{plan});
    if(j.url)location.href=j.url; else toast('No checkout url returned');
  }catch(e){
    if(e.status===401){go('/login');return;}
    toast(e.message);
  }
}
$('#buy-pack').onclick=()=>buy('pack');
$('#buy-pass').onclick=()=>buy('pass');

$('#redeem').onclick=async()=>{
  const code=$('#code').value.trim();
  if(!code){toast('Paste the code first');return;}
  try{
    const j=await api('/api/redeem',{code});
    toast('Added '+j.added+' credits — you now have '+j.credits);
    $('#code').value='';
  }catch(e){
    if(e.status===401){go('/login');return;}
    toast(e.message);
  }
};

(async()=>{
  try{
    const f=await (await fetch(CS_BASE+'/api/features')).json();
    if(!f.stripe)$('#paynote').textContent='Card payments are not connected yet — redeem an invite code below.';
    else $('#paynote').textContent='Card payments are on. Credits land the moment Stripe confirms.';
  }catch(e){}
})();

$('#scan').onclick=async()=>{
  const resume=$('#resume').value.trim(), jd=$('#jd').value.trim();
  if(!resume||!jd){$('#hint').textContent='Both sides are needed — a gap is a comparison.';return;}
  const btn=$('#scan'); btn.disabled=true; btn.textContent='Reading both texts…';
  try{
    const j=await api('/api/scan',{resume,jd});
    $('#score').textContent=j.score;
    $('#heroscore').innerHTML=j.score+'<span>/100</span>';
    $('#verdict').textContent=j.verdict||'';
    $('#gaps').innerHTML=(j.gaps||[]).map(g=>`<tr><td>${markBold(g.gap)}</td>
      <td class="${g.weight==='high'?'bad':'good'}">${esc(g.weight)}</td></tr>`).join('');
    $('#src').textContent=j.source||'';
    $('#result').classList.add('on');
    $('#result').scrollIntoView({block:'start'});
  }catch(e){
    $('#hint').textContent=e.status===402?'This browser already used its free scan today — sign in for 20 credits.':('Scan failed: '+e.message);
  }finally{btn.disabled=false;btn.textContent='Draw the gap';}
};
"""


# ---------------------------------------------------------------- workspace
WORKSPACE_BODY = """
<div class="frame">
  <div class="stagehead">
    <h2>Workspace</h2>
    <span class="k" id="credits">20 credits</span>
  </div>
  <div class="shapes">
    <button data-tab="sniper" aria-selected="true"><span class="mark-sq"></span>
      <span><b>Resume sniper</b><small>3 credits · score, gaps, STAR rewrite</small></span></button>
    <button data-tab="mock" aria-selected="false"><span class="mark-ci"></span>
      <span><b>Pressure round</b><small>2 credits · 5–6 follow-ups</small></span></button>
    <button data-tab="sample" aria-selected="false"><span class="mark-tr"></span>
      <span><b>Timed sample</b><small>3 + 5 credits · task, BYOA, credential</small></span></button>
  </div>

  <!-- sniper -->
  <div class="panel on" id="p-sniper">
    <div class="twocol">
      <div>
        <h3>Target job</h3>
        <p>Paste the posting. Your saved resume is used as the other side of the comparison.</p>
        <label for="resume-file">Upload a resume (PDF / DOCX / TXT)</label>
        <input type="file" id="resume-file" accept=".pdf,.docx,.txt">
        <p class="note" id="file-note" style="margin:8px 0 16px">Scanned PDFs have no text layer — if this fails, paste the text.</p>
        <label for="ws-resume">Your resume (saved to your profile)</label>
        <textarea class="mono" id="ws-resume" rows="6" placeholder="Paste your resume text"></textarea>
        <div class="row" style="margin-top:10px">
          <button class="line" id="save-resume">Save resume</button>
          <span class="note" id="resume-note"></span>
        </div>
        <label for="ws-jd" style="margin-top:18px">Job description</label>
        <textarea class="mono" id="ws-jd" rows="7" placeholder="Paste the posting"></textarea>
        <div class="row" style="margin-top:16px">
          <button class="big" id="sniper-run">Run sniper · 3 credits</button>
          <button class="line" id="sniper-sample">Load sample</button>
        </div>
        <p class="note" id="sniper-note" style="margin-top:12px"></p>
      </div>
      <div>
        <h3>Result</h3>
        <div class="scorebar"><b id="sn-score">—</b><span class="note" id="sn-verdict"></span></div>
        <div id="sn-gaps"></div>
        <h3 style="margin-top:24px">Star rewrite</h3>
        <div class="after" id="sn-rewrite"><p class="note">Run the sniper to see rewrites.</p></div>
        <p class="note" id="sn-kw" style="margin-top:12px"></p>
      </div>
    </div>
  </div>

  <!-- mock -->
  <div class="panel" id="p-mock">
    <div class="twocol">
      <div>
        <h3>Pressure round</h3>
        <p>The interviewer reads your target job and your saved weaknesses. One question at a time, no praise.</p>
        <div class="qa" id="mock-log"><div><b>Interviewer</b>Paste a job description in the sniper tab first, then start the round.</div></div>
        <div class="row" style="margin-top:18px">
          <button class="big" id="mock-start">Start round</button>
          <button class="line" id="mock-finish">End &amp; generate debrief</button>
        </div>
        <p class="note" id="mock-note" style="margin-top:12px"></p>
      </div>
      <div>
        <h3>Your answer</h3>
        <label for="mock-answer">One paragraph</label>
        <div class="row" style="margin-bottom:8px">
          <button class="line mic" id="mic" type="button">Speak the answer</button>
        </div>
        <textarea id="mock-answer" rows="6" placeholder="Answer as you would out loud"></textarea>
        <div class="row" style="margin-top:14px">
          <button class="big" id="mock-send">Send answer</button>
        </div>
        <p class="note" id="mock-round" style="margin-top:12px"></p>
        <h3 style="margin-top:24px">Debrief</h3>
        <div id="mock-debrief"><p class="note">No debrief yet.</p></div>
      </div>
    </div>
  </div>

  <!-- sandbox -->
  <div class="panel" id="p-sample">
    <div class="twocol">
      <div>
        <h3>Timed task</h3>
        <p id="task-brief">Start the round to generate a task from your target job.</p>
        <div class="weights">
          <div><b>60%</b><span>deliverable usability</span></div>
          <div><b>40%</b><span>AI orchestration</span></div>
        </div>
        <div class="clockrow" style="margin-top:18px"><span>time limit</span><b id="clock">--:--</b></div>
        <div class="row">
          <button class="big" id="task-start">Start session · 3 credits</button>
        </div>
        <p class="note" id="task-note" style="margin-top:12px"></p>
        <label for="byoa-url" style="margin-top:22px">Your own agent (optional)</label>
        <input type="text" id="byoa-url" placeholder="https://api.openai.com/v1/chat/completions">
        <label for="byoa-model" style="margin-top:12px">Model</label>
        <input type="text" id="byoa-model" placeholder="gpt-4o-mini">
        <label for="byoa-key" style="margin-top:12px">Key (stored encrypted on the server, never shown back)</label>
        <input type="password" id="byoa-key" placeholder="sk-…">
        <div class="row" style="margin-top:12px"><button class="line" id="byoa-save">Save agent config</button></div>
      </div>
      <div>
        <h3>Collab trace</h3>
        <div class="qa" id="byoa-log"><div><b>Log</b>Prompts you send and replies you get are recorded for scoring.</div></div>
        <div class="row" style="margin-top:14px">
          <input type="text" id="byoa-prompt" placeholder="Direct your agent…">
          <button class="big" id="byoa-send">Run</button>
        </div>
        <h3 style="margin-top:24px">Deliverable</h3>
        <label for="deliverable">One-page memo</label>
        <textarea class="mono" id="deliverable" rows="9">Root cause memo
1. Where it breaks:
2. The flow I would ship:
3. How I would know it worked:</textarea>
        <div class="row" style="margin-top:14px">
          <button class="big" id="submit-memo">Submit for scoring · 5 credits</button>
        </div>
        <p class="note" id="memo-note" style="margin-top:12px"></p>
      </div>
    </div>
  </div>
</div>
<hr class="rule">
<section class="credential" id="credential" style="display:none">
  <div class="inner">
    <div class="score"><div class="c"></div><div class="bite"></div><b id="cred-score">—</b></div>
    <div>
      <h3>Work sample credential</h3>
      <p id="cred-text"></p>
      <div class="split">
        <div><b id="cred-u">—</b><span>deliverable usability · 60%</span></div>
        <div><b id="cred-o">—</b><span>AI orchestration · 40%</span></div>
      </div>
      <button class="light" id="copy-link">Copy the public link</button>
      <p class="caption" id="cred-caption"></p>
    </div>
  </div>
</section>
<footer>Credits are spent per action · a failed call is not charged</footer>
"""

WORKSPACE_JS = r"""
let state={jd:'',runId:null,round:0,credits:0};
const SAMPLE_JD=`Associate Product Manager (Growth & Onboarding)
- Partner with engineering and design to reduce onboarding friction
- Run A/B experiments; define activation and retention KPIs
- Query funnels in SQL; translate findings into roadmap bets
- Ship AI-assisted workflows and measure their guardrails`;

let resumeLoaded=false;

/* 简历文件 → 文本 */
$('#resume-file').onchange=async(e)=>{
  const f=e.target.files&&e.target.files[0];
  if(!f)return;
  if(f.size>6*1024*1024){toast('File larger than 6MB');return;}
  $('#file-note').textContent='Reading '+f.name+' …';
  try{
    const b64=await new Promise((res,rej)=>{
      const r=new FileReader();
      r.onload=()=>{const s=String(r.result);res(s.slice(s.indexOf(',')+1));};
      r.onerror=rej;r.readAsDataURL(f);
    });
    const j=await api('/api/parse-resume',{filename:f.name,base64:b64});
    $('#ws-resume').value=j.text;
    $('#file-note').textContent='Read '+j.kind+' · '+j.chars+' characters — review it, then Save resume.';
    toast('Resume text extracted');
  }catch(err){
    $('#file-note').textContent='Could not read '+f.name+': '+err.message;
  }
};

/* 语音输入（浏览器支持才出现） */
(function(){
  const SR=window.SpeechRecognition||window.webkitSpeechRecognition;
  const btn=$('#mic');
  if(!SR){btn.textContent='Speech not supported in this browser';btn.disabled=true;return;}
  const rec=new SR();
  rec.lang='en-US';rec.interimResults=true;rec.continuous=false;
  let base='';
  rec.onresult=(e)=>{
    let txt='';
    for(let i=e.resultIndex;i<e.results.length;i++)txt+=e.results[i][0].transcript;
    $('#mock-answer').value=(base+' '+txt).trim();
  };
  rec.onend=()=>{btn.classList.remove('on');btn.textContent='Speak the answer';};
  rec.onerror=()=>{btn.classList.remove('on');btn.textContent='Speak the answer';toast('Speech failed — type it instead');};
  btn.onclick=()=>{
    if(btn.classList.contains('on')){rec.stop();return;}
    base=$('#mock-answer').value;
    try{rec.start();btn.classList.add('on');btn.textContent='Listening… click to stop';}
    catch(e){toast('Could not start the microphone');}
  };
})();
async function loadMe(){
  try{const j=await api('/api/me',{});state.credits=j.credits;
    $('#credits').textContent=j.credits+' credits';
    if(j.byoaUrl)$('#byoa-url').value=j.byoaUrl;
    if(j.byoaModel)$('#byoa-model').value=j.byoaModel;
    if(!resumeLoaded&&j.resume){$('#ws-resume').value=j.resume;resumeLoaded=true;
      $('#resume-note').textContent='saved resume loaded';}
  }catch(e){go('/login');}
}
loadMe();

$('#save-resume').onclick=async()=>{
  const r=$('#ws-resume').value.trim();
  if(r.length<40){toast('That is too short to be a resume');return;}
  try{await api('/api/profile/resume',{resume:r});
    resumeLoaded=true;$('#resume-note').textContent='saved';
    toast('Resume saved to your profile');
  }catch(e){toast(e.message);}
};

// 插件抓岗：/workspace?draftId=xxx 自动填 JD
(async()=>{
  const d=new URLSearchParams(location.search).get('draftId');
  if(!d)return;
  try{
    const j=await (await fetch(CS_BASE+'/api/jobs/'+encodeURIComponent(d))).json();
    if(j&&j.jd){$('#ws-jd').value=j.jd;
      if(j.title)$('#sniper-note').textContent='Captured: '+(j.title||'')+(j.company?' · '+j.company:'');
      toast('Job captured from the extension');}
  }catch(e){}
})();

$$('.shapes button').forEach(b=>b.onclick=()=>{
  $$('.shapes button').forEach(x=>x.setAttribute('aria-selected','false'));
  b.setAttribute('aria-selected','true');
  $$('.panel').forEach(p=>p.classList.remove('on'));
  $('#p-'+b.dataset.tab).classList.add('on');
});

function needJd(){ if(!$('#ws-jd').value.trim()){toast('Paste a job description first');return false;} return true; }

/* ---------- sniper ---------- */
$('#sniper-sample').onclick=()=>{$('#ws-jd').value=SAMPLE_JD;toast('Sample job loaded');};
$('#sniper-run').onclick=async()=>{
  if(!needJd())return;
  const btn=$('#sniper-run');btn.disabled=true;btn.textContent='Working…';
  try{
    const j=await api('/api/sniper',{jd:$('#ws-jd').value.trim()});
    state.jd=$('#ws-jd').value.trim();
    $('#sn-score').textContent=j.score;
    $('#sn-verdict').textContent=j.verdict||'';
    $('#sn-gaps').innerHTML=(j.gaps||[]).map(g=>
      `<div style="border-left:3px solid var(--ink);padding-left:12px;margin:10px 0">
        <div>${markBold(g.gap)}</div><div class="note ${g.weight==='high'?'bad':'good'}">${esc(g.weight)}</div></div>`).join('');
    $('#sn-rewrite').innerHTML=(j.rewrites||[]).map(r=>
      `<p><span class="note">before</span><br>${esc(r.before)}</p>
       <p class="after">${markBold(r.after)}</p>`).join('')||'<p class="note">No rewrites returned.</p>';
    $('#sn-kw').textContent=(j.keywords&&j.keywords.missing&&j.keywords.missing.length)
      ? ('Missing keywords: '+j.keywords.missing.join(', ')) : '';
    $('#sniper-note').textContent=j.source||'';
    await loadMe();
  }catch(e){$('#sniper-note').textContent=e.message;}
  finally{btn.disabled=false;btn.textContent='Run sniper · 3 credits';}
};

/* ---------- mock ---------- */
$('#mock-start').onclick=async()=>{
  if(!$('#ws-jd').value.trim()){$('#ws-jd').value=SAMPLE_JD;}
  const btn=$('#mock-start');btn.disabled=true;btn.textContent='Starting…';
  try{
    const j=await api('/api/mock/start',{jd:$('#ws-jd').value.trim()});
    state.runId=j.runId;state.round=1;
    $('#mock-log').innerHTML=`<div><b>Interviewer</b>${esc(j.question)}</div>`;
    $('#mock-round').textContent='Round 1 of about 6';
    $('#mock-debrief').innerHTML='<p class="note">No debrief yet.</p>';
    await loadMe();
  }catch(e){$('#mock-note').textContent=e.message;}
  finally{btn.disabled=false;btn.textContent='Start round';}
};

$('#mock-send').onclick=async()=>{
  const a=$('#mock-answer').value.trim();
  if(!a){toast('Write an answer first');return;}
  if(!state.runId){toast('Start the round first');return;}
  const btn=$('#mock-send');btn.disabled=true;btn.textContent='Sending…';
  try{
    const j=await api('/api/mock/chat',{runId:state.runId,answer:a});
    state.round++;
    $('#mock-log').insertAdjacentHTML('beforeend',
      `<div><b>You</b>${esc(a)}</div><div><b>Follow-up ${state.round}</b>${esc(j.question)}</div>`);
    $('#mock-answer').value='';$('#mock-round').textContent='Round '+state.round+' of about 6';
    $('#mock-log').scrollTop=$('#mock-log').scrollHeight;
    await loadMe();
  }catch(e){$('#mock-note').textContent=e.message;}
  finally{btn.disabled=false;btn.textContent='Send answer';}
};

$('#mock-finish').onclick=async()=>{
  if(!state.runId){toast('Start the round first');return;}
  const btn=$('#mock-finish');btn.disabled=true;btn.textContent='Writing debrief…';
  try{
    const j=await api('/api/mock/finish',{runId:state.runId});
    const r=j.report||{};
    $('#mock-debrief').innerHTML=`
      <p class="note">score ${esc(j.score)} / 100</p>
      <h3 style="margin-top:10px">Verdict</h3><p>${markBold(r.verdict||'')}</p>
      <h3>Highs</h3><ul>${(r.highs||[]).map(x=>'<li>'+esc(x)+'</li>').join('')}</ul>
      <h3>Fatal</h3><ul>${(r.fatal||[]).map(x=>'<li>'+esc(x)+'</li>').join('')}</ul>
      <h3>Better answer</h3><p class="after">${markBold(r.sample||'')}</p>
      <p class="note">Weakness tags updated: ${(j.weakness||[]).join(', ')||'—'}</p>`;
    state.runId=null;
    await loadMe();
  }catch(e){$('#mock-note').textContent=e.message;}
  finally{btn.disabled=false;btn.textContent='End & generate debrief';}
};

/* ---------- sandbox ---------- */
let timer=null;
$('#task-start').onclick=async()=>{
  if(!$('#ws-jd').value.trim())$('#ws-jd').value=SAMPLE_JD;
  const btn=$('#task-start');btn.disabled=true;btn.textContent='Generating task…';
  try{
    const j=await api('/api/sandbox/task',{jd:$('#ws-jd').value.trim()});
    state.runId=j.runId;
    const t=j.task||{};
    $('#task-brief').innerHTML=`<b>${esc(t.title||'Timed task')}</b><br>${esc(t.brief||'')}
      <br><br><span class="note">Deliverable: ${esc(t.deliverable||'')}</span>`;
    let left=(t.minutes||40)*60;
    clearInterval(timer);
    timer=setInterval(()=>{left--;if(left<=0){clearInterval(timer);$('#clock').textContent='00:00';return;}
      $('#clock').textContent=String(Math.floor(left/60)).padStart(2,'0')+':'+String(left%60).padStart(2,'0');},1000);
    $('#task-note').textContent='Session '+j.runId+' started';
    await loadMe();
  }catch(e){$('#task-note').textContent=e.message;}
  finally{btn.disabled=false;btn.textContent='Start session · 3 credits';}
};

$('#byoa-save').onclick=async()=>{
  try{
    await api('/api/byoa',{url:$('#byoa-url').value.trim(),model:$('#byoa-model').value.trim(),key:$('#byoa-key').value});
    $('#byoa-key').value='';toast('Agent config saved');
  }catch(e){toast(e.message);}
};

$('#byoa-send').onclick=async()=>{
  const p=$('#byoa-prompt').value.trim();
  if(!p){toast('Type a prompt first');return;}
  if(!state.runId){toast('Start the session first');return;}
  const btn=$('#byoa-send');btn.disabled=true;btn.textContent='…';
  try{
    const j=await api('/api/sandbox/chat',{runId:state.runId,prompt:p});
    $('#byoa-log').insertAdjacentHTML('beforeend',
      `<div><b>You</b>${esc(p)}</div><div><b>Agent</b>${esc(j.reply)}</div>`);
    $('#byoa-prompt').value='';
  }catch(e){toast(e.message);}
  finally{btn.disabled=false;btn.textContent='Run';}
};

$('#submit-memo').onclick=async()=>{
  if(!state.runId){toast('Start the session first');return;}
  const out=$('#deliverable').value.trim();
  if(out.length<80){toast('Too short to score');return;}
  const btn=$('#submit-memo');btn.disabled=true;btn.textContent='Scoring…';
  try{
    const j=await api('/api/sandbox/evaluate',{runId:state.runId,output:out});
    $('#credential').style.display='block';
    $('#cred-score').textContent=j.total;
    $('#cred-u').textContent=j.usability;
    $('#cred-o').textContent=j.orchestration;
    $('#cred-text').textContent=j.comment||'';
    $('#cred-caption').textContent='One timed work sample, scored '+j.total+'/100 with published weights. Verify: '+location.origin+j.verifyPath;
    $('#copy-link').onclick=async()=>{
      try{await navigator.clipboard.writeText(location.origin+j.verifyPath);toast('Link copied');}
      catch(e){toast(location.origin+j.verifyPath);}
    };
    $('#memo-note').textContent='Grade '+j.grade+' · credential created';
    $('#credential').scrollIntoView({block:'start'});
    await loadMe();
  }catch(e){$('#memo-note').textContent=e.message;}
  finally{btn.disabled=false;btn.textContent='Submit for scoring · 5 credits';}
};
"""


# ---------------------------------------------------------------- auth
_SSO_ICONS = {
    "google": '<svg viewBox="0 0 16 16" aria-hidden="true"><path fill="currentColor" d="M15.5 8.2c0-.55-.05-1.08-.14-1.59H8.16v3.01h4.13c-.18.96-.72 1.78-1.54 2.32v1.93h2.49c1.46-1.34 2.26-3.32 2.26-5.67z"/><path fill="currentColor" d="M8.16 15.5c2.08 0 3.83-.69 5.1-1.86l-2.49-1.93c-.69.46-1.57.74-2.61.74-2.01 0-3.71-1.36-4.32-3.18H1.26v2l2.54 1.97A7.33 7.33 0 0 0 8.16 15.5z"/><path fill="currentColor" d="M3.84 9.27A4.4 4.4 0 0 1 3.61 8c0-.44.08-.87.23-1.27V4.73H1.26A7.34 7.34 0 0 0 .82 8c0 1.18.28 2.3.44 2.27l2.58-1z"/><path fill="currentColor" d="M8.16 3.55c1.13 0 2.15.39 2.95 1.15l2.21-2.21A7.36 7.36 0 0 0 8.16.5 7.33 7.33 0 0 0 1.26 4.73l2.58 2C4.45 4.91 6.15 3.55 8.16 3.55z"/></svg>',
    "apple": '<svg viewBox="0 0 16 16" aria-hidden="true"><path fill="currentColor" d="M12.6 8.54c-.02-2.16 1.76-3.2 1.84-3.25-1-1.47-2.57-1.67-3.13-1.69-1.33-.14-2.6.79-3.28.79-.68 0-1.73-.77-2.85-.75-1.47.02-2.82.86-3.57 2.18-1.53 2.65-.39 6.57 1.09 8.72.73 1.05 1.6 2.23 2.74 2.19 1.1-.05 1.52-.71 2.85-.71 1.33 0 1.71.71 2.86.69 1.18-.02 1.93-1.07 2.65-2.13.84-1.22 1.18-2.41 1.2-2.47-.03-.01-2.3-.88-2.32-3.49zM10.5 2.9c.61-.74 1.02-1.76.9-2.79-.87.04-1.93.58-2.56 1.32-.56.65-1.05 1.7-.92 2.7.97.07 1.97-.5 2.58-1.23z"/></svg>',
    "linkedin": '<svg viewBox="0 0 16 16" aria-hidden="true"><path fill="currentColor" d="M2.2 14H.16V4.86H2.2zM1.18 3.96C.53 3.96 0 3.42 0 2.73S.53 1.5 1.18 1.5s1.18.54 1.18 1.23-.53 1.23-1.18 1.23zM15.5 14h-2.03V9.55c0-1.06-.02-2.42-1.47-2.42-1.48 0-1.7 1.15-1.7 2.34V14H8.27V4.86h1.95v1.24h.03c.27-.51 1.93-1.47 3.32-1.47 3.55 0 4.2 2.34 4.2 5.38V14z"/></svg>',
    "wechat": '<svg viewBox="0 0 16 16" aria-hidden="true"><path fill="currentColor" d="M6.08 2.3c-2.9 0-5.25 1.96-5.25 4.38 0 1.4.75 2.64 1.92 3.47l-.48 1.45 1.68-.9c.6.17 1.24.27 1.9.27.17 0 .35 0 .52-.02A3.7 3.7 0 0 1 6.1 9.7c0-2.2 2.16-3.98 4.82-3.98.17 0 .33 0 .5.02C11.13 3.88 8.86 2.3 6.08 2.3zm-1.4 2.2a.7.7 0 1 1 0 1.4.7.7 0 0 1 0-1.4zm2.9 0a.7.7 0 1 1 0 1.4.7.7 0 0 1 0-1.4zM10.92 6.4c-2.4 0-4.35 1.6-4.35 3.57 0 1.15.62 2.17 1.6 2.86l-.4 1.2 1.4-.75c.5.14 1.03.22 1.58.22 2.4 0 4.35-1.6 4.35-3.57S13.32 6.4 10.92 6.4zm-1.18 1.86a.58.58 0 1 1 0 1.16.58.58 0 0 1 0-1.16zm2.44 0a.58.58 0 1 1 0 1.16.58.58 0 0 1 0-1.16z"/></svg>',
}


def auth_body(mode: str, providers: dict | None = None) -> str:
    """providers is kept for the features payload; buttons are always shown."""
    reg = mode == "register"
    sso = "\n".join(
        f'    <a href="{href("/auth/" + key)}">{_SSO_ICONS[key]}{label}</a>'
        for key, label in (("google", "Google"), ("apple", "Apple"),
                           ("linkedin", "LinkedIn"), ("wechat", "WeChat"))
    )
    swap_login = f'<a href="{href("/login")}">Sign in</a>'
    swap_reg = f'<a href="{href("/register")}">Create one</a>'
    return f"""
<div class="frame"><div class="authcard">
  <h2>{'Create your account' if reg else 'Sign in'}</h2>
  <p class="note">{'20 credits on the house. No card.' if reg else 'Your profile, credits and credentials are on this account.'}</p>
  <p class="sso-label">Continue with</p>
  <div class="sso">
{sso}
  </div>
  <p class="auth-or"><span>or use an email and password</span></p>
  <div class="field"><label for="email">Email</label>
    <input type="email" id="email" autocomplete="email"></div>
  {('<div class="field"><label for="name">Name</label><input type="text" id="name"></div>'
    '<div class="field"><label for="uni">University (optional)</label><input type="text" id="uni"></div>') if reg else ''}
  <div class="field"><label for="pw">Password</label>
    <input type="password" id="pw" autocomplete="{'new-password' if reg else 'current-password'}"></div>
  <div class="row" style="margin-top:20px">
    <button class="big" id="go" data-t="{'Create account' if reg else 'Sign in'}">{'Create account' if reg else 'Sign in'}</button>
  </div>
  <p class="swap">{'Already have one? ' + swap_login if reg else 'No account? ' + swap_reg}</p>
</div></div>
"""


AUTH_JS = r"""
(function(){
  const q=new URLSearchParams(location.search);
  const via=q.get('via')||'this method';
  const label={google:'Google',apple:'Apple',linkedin:'LinkedIn',wechat:'WeChat'}[via]||via;
  if(q.get('auth')==='off')toast(label+" isn't connected yet.");
  if(q.get('auth')==='state')toast('Sign-in expired. Try again.');
  if(q.get('auth')==='fail')toast("Couldn't sign in with "+label+". Try another method or email.");
})();
$('#go').onclick=async()=>{
  const email=$('#email').value.trim(), pw=$('#pw').value;
  if(!email||!pw){toast('Email and password required');return;}
  const btn=$('#go');btn.disabled=true;btn.textContent='…';
  try{
    const body={email,password:pw};
    if($('#name'))body.name=$('#name').value.trim();
    if($('#uni'))body.university=$('#uni').value.trim();
    await api(location.pathname.indexOf('register')>=0?'/api/auth/register':'/api/auth/login',body);
    go('/workspace');
  }catch(e){toast(e.message);btn.disabled=false;btn.textContent=btn.dataset.t||'Continue';}
};
"""


# ---------------------------------------------------------------- admin
def admin_body(rows: list, token: str) -> str:
    trs = "".join(
        f"<tr><td>{esc_attr(r.get('code') or '')}</td><td>{esc_attr(str(r.get('credits')))}</td>"
        f"<td>{esc_attr(r.get('note') or '')}</td>"
        f"<td>{'used' if r.get('used_by') else 'unused'}</td>"
        f"<td>{esc_attr(str(r.get('created_at') or '')[:16])}</td></tr>" for r in rows)
    return f"""
<div class="frame">
  <div class="stagehead"><h2>Invite codes</h2><span class="k">admin only<br>one code = one redemption</span></div>
  <div class="twocol" style="padding-bottom:30px">
    <div>
      <label for="ccredits">Credits per code</label><input type="text" id="ccredits" value="60">
      <label for="ccount" style="margin-top:12px">How many</label><input type="text" id="ccount" value="5">
      <label for="cnote" style="margin-top:12px">Note (who it is for)</label><input type="text" id="cnote" placeholder="campus pilot">
      <div class="row" style="margin-top:14px"><button class="big" id="gen">Generate</button></div>
      <p class="note" id="genout" style="margin-top:12px"></p>
    </div>
    <div>
      <label>Latest codes</label>
      <table class="codetable"><thead><tr><th>code</th><th>credits</th><th>note</th><th>state</th><th>made</th></tr></thead>
        <tbody>{trs or '<tr><td colspan=5>No codes yet.</td></tr>'}</tbody></table>
    </div>
  </div>
</div>
<footer>Give a code to one person; it burns on first redemption.</footer>
"""


ADMIN_JS = r"""
const TOKEN=new URLSearchParams(location.search).get('token')||'';
$('#gen').onclick=async()=>{
  const btn=$('#gen');btn.disabled=true;btn.textContent='Generating…';
  try{
    const j=await api('/api/admin/codes',{token:TOKEN,
      credits:parseInt($('#ccredits').value||'60',10),
      count:parseInt($('#ccount').value||'5',10),
      note:$('#cnote').value.trim()});
    $('#genout').textContent='Made: '+j.codes.join(', ')+' — reload to see them in the table.';
  }catch(e){$('#genout').textContent=e.message;}
  finally{btn.disabled=false;btn.textContent='Generate';}
};
"""


# ---------------------------------------------------------------- verify
def verify_body(r: dict) -> str:
    ev = r.get("evaluation") or {}
    total = ev.get("total", "—")
    u = ev.get("usability", "—")
    o = ev.get("orchestration", "—")
    grade = ev.get("grade", "—")
    comment = (ev.get("comment") or "").replace("<", "&lt;")
    return f"""
<div class="frame">
  <div class="stagehead"><h2>Verified work sample</h2>
    <span class="k">public page<br>no login required</span></div>
  <div class="twocol" style="padding-bottom:40px">
    <div>
      <h3>{esc_attr(r.get('job_title') or 'Work sample')}</h3>
      <p class="note">{esc_attr(r.get('job_company') or 'Target role')} · {esc_attr(r.get('user_name') or 'Candidate')}</p>
      <div class="quote" style="margin-top:18px">
        <b class="mono">deliverable quality</b><br>{esc_attr(str(u))} / 100
        <br><br><b class="mono">AI orchestration</b><br>{esc_attr(str(o))} / 100
      </div>
      <p class="note" style="margin-top:16px">Time limit {esc_attr(str(r.get('minutes') or '—'))} min ·
        sampled on {esc_attr(str(r.get('created_at') or '')[:10])}</p>
    </div>
    <div>
      <h3>Evaluator summary</h3>
      <p>{comment or 'No summary.'}</p>
      <h3 style="margin-top:24px">Deliverable (excerpt)</h3>
      <div class="quote mono" style="white-space:pre-wrap;max-height:320px;overflow:auto">{esc_attr((r.get('output') or '')[:1200])}</div>
    </div>
  </div>
</div>
<section class="credential">
  <div class="inner">
    <div class="score"><div class="c"></div><div class="bite"></div><b>{esc_attr(str(total))}</b></div>
    <div>
      <h3>Grade {esc_attr(str(grade))}</h3>
      <p>Published weights: deliverable usability 60%, AI orchestration 40%. This page is the evidence —
         the artifact above and the collaboration trace behind it.</p>
      <p class="caption">Career Sandbox · work sample credential · verify.sandbox</p>
      <button class="light" onclick="window.print()">Print / Save as PDF</button>
    </div>
  </div>
</section>
<footer>This credential was generated from one timed session · no client logos · no invented employers</footer>
"""
