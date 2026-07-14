"""
╔══════════════════════════════════════════════════════════════════════╗
║   AI RESUME SCREENER PRO  —  Complete Single File Application        ║
║                                                                      ║
║  All 16 Free Features Included:                                      ║
║  1.  Landing page with hero section                                  ║
║  2.  Real-time step-by-step progress tracker                         ║
║  3.  Search & filter panel                                           ║
║  4.  Print-ready PDF report                                          ║
║  5.  Skills gap summary chart                                        ║
║  6.  Score distribution histogram                                    ║
║  7.  Experience career timeline                                      ║
║  8.  Bonus skills leaderboard                                        ║
║  9.  Recruiter notes panel                                           ║
║  10. Interview question generator                                    ║
║  11. Kanban shortlist board                                          ║
║  12. Head-to-head candidate compare                                  ║
║  13. Multi-language UI (English / Tamil / Hindi)                     ║
║  14. Full keyboard navigation & accessibility                        ║
║  15. Onboarding tour (driver.js)                                     ║
║  16. Session history save & reload                                   ║
║  +   Voice AI assistant (robot, STT, TTS, Claude/rule-based)        ║
║  +   BERT semantic matching                                          ║
║  +   SHAP explainability                                             ║
║  +   Comparison charts (bar, radar, heatmap)                        ║
║  +   Deep profile view                                               ║
╚══════════════════════════════════════════════════════════════════════╝
"""

import streamlit as st
import streamlit.components.v1 as components
import tempfile, os, re, json, base64, datetime
from pathlib import Path
from copy import deepcopy

try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass

st.set_page_config(
    page_title="AI Resume Screener Pro",
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ═══════════════════════════════════════════════
#  LANGUAGE LOADER
# ═══════════════════════════════════════════════
@st.cache_data
def load_lang(lang_code):
    try:
        return json.loads(Path(f"lang/{lang_code}.json").read_text(encoding="utf-8"))
    except Exception:
        return json.loads(Path("lang/en.json").read_text(encoding="utf-8"))

if "lang_code" not in st.session_state:
    st.session_state.lang_code = "en"
L = load_lang(st.session_state.lang_code)

# ═══════════════════════════════════════════════
#  SKILLS DATABASE
# ═══════════════════════════════════════════════
@st.cache_data
def load_skills():
    try:
        return json.loads(Path("data/skills_taxonomy.json").read_text())
    except Exception:
        return {}

SKILLS_DB = load_skills()
ALL_SKILLS_LOWER = {s.lower(): s for cat in SKILLS_DB.values() for s in cat}

# ═══════════════════════════════════════════════
#  SESSION STATE DEFAULTS
# ═══════════════════════════════════════════════
defaults = {
    "theme": "dark", "lang_code": "en",
    "ranked": [], "jd_saved": "",
    "kanban": {"shortlisted": [], "review": [], "rejected": []},
    "notes": {}, "sessions": [],
    "page": "home", "show_tour": True,
    # Admin
    "job_postings": [],
    "all_applications": [],
    "admin_logged_in": False,
    # Candidate
    "candidate_logged_in": False,
    "candidate_name": "",
    "candidate_email": "",
    "my_applications": [],
    # Recruitment
    "hiring_stages": {
        "Applied": [], "Screening": [], "Interview": [],
        "Offer": [], "Hired": [], "Rejected": []
    },
    "shortlist_score": 55,
}
for k, v in defaults.items():
    if k not in st.session_state:
        st.session_state[k] = v

# ═══════════════════════════════════════════════
#  API KEY
# ═══════════════════════════════════════════════
def get_api_key():
    try:
        k = st.secrets.get("ANTHROPIC_API_KEY", "")
        if k and "REPLACE" not in k:
            return k
    except Exception:
        pass
    return os.getenv("ANTHROPIC_API_KEY", "")

# ═══════════════════════════════════════════════
#  LAZY IMPORTS
# ═══════════════════════════════════════════════
def get_spacy():
    try:
        import spacy
        return spacy.load("en_core_web_sm")
    except Exception:
        return None

def get_pdf():
    try:
        from pdfminer.high_level import extract_text
        return extract_text
    except Exception:
        return None

def get_docx():
    try:
        from docx import Document
        return Document
    except Exception:
        return None

@st.cache_resource
def get_bert():
    try:
        from sentence_transformers import SentenceTransformer
        return SentenceTransformer("sentence-transformers/all-mpnet-base-v2")
    except Exception:
        return None

# ═══════════════════════════════════════════════
#  RESUME PARSER  (deep extraction)
# ═══════════════════════════════════════════════
SECTION_RE = {
    "skills": r"(?:technical\s+)?skills?|technologies|competencies|tools",
    "experience": r"(?:work\s+)?experience|employment|career|positions?",
    "education": r"education|academic|qualifications?|degrees?",
    "projects": r"projects?|portfolio",
    "certifications": r"certifications?|certificates?|licenses?",
}
EDU_KW = {
    "PhD": ["ph.d","phd","doctorate"],
    "Masters": ["m.tech","m.sc","msc","m.s.","master","mba","m.eng"],
    "Bachelors": ["b.tech","b.e.","b.sc","bsc","bachelor","b.s."],
    "Diploma": ["diploma","polytechnic"],
}

def extract_text(path):
    p = Path(path)
    if p.suffix.lower() == ".pdf":
        fn = get_pdf()
        if fn:
            try:
                t = fn(path)
                if t and len(t.strip()) > 50: return t
            except Exception: pass
    if p.suffix.lower() == ".docx":
        Doc = get_docx()
        if Doc:
            try:
                doc = Doc(path)
                parts = [para.text for para in doc.paragraphs if para.text.strip()]
                for tbl in doc.tables:
                    for row in tbl.rows:
                        for cell in row.cells:
                            if cell.text.strip(): parts.append(cell.text)
                return "\n".join(parts)
            except Exception: pass
    try: return p.read_text(encoding="utf-8", errors="ignore")
    except Exception: return ""

def split_sections(text):
    secs = {}; cur = "header"; buf = []
    for line in text.split("\n"):
        ll = line.strip().lower(); matched = False
        for sec, pat in SECTION_RE.items():
            if re.match(r"^\s*"+pat+r"\s*[:\-]?\s*$", ll, re.IGNORECASE):
                if buf: secs[cur] = "\n".join(buf)
                cur, buf, matched = sec, [], True; break
        if not matched: buf.append(line)
    if buf: secs[cur] = "\n".join(buf)
    return secs

def extract_skills_deep(text):
    found = {}; tl = text.lower()
    for ls, can in ALL_SKILLS_LOWER.items():
        if re.search(r"\b"+re.escape(ls)+r"\b", tl): found[ls] = can
    nlp = get_spacy()
    if nlp:
        try:
            doc = nlp(text[:5000])
            for ent in doc.ents:
                if ent.label_ in ["ORG","PRODUCT"]:
                    k = ent.text.lower().strip()
                    if k not in found and len(k)>2 and not k.isdigit(): found[k]=ent.text.strip()
        except Exception: pass
    secs = split_sections(text)
    by_src = {"Skills section":[],"Projects":[],"Work experience":[],"Education":[]}
    for sn, st2 in secs.items():
        sl = st2.lower()
        ss = [ALL_SKILLS_LOWER[ls] for ls in ALL_SKILLS_LOWER if re.search(r"\b"+re.escape(ls)+r"\b",sl)]
        if "skill" in sn: by_src["Skills section"]=ss
        elif "project" in sn: by_src["Projects"]=ss
        elif "experience" in sn: by_src["Work experience"]=ss
        elif "education" in sn: by_src["Education"]=ss
    return list(found.values()), by_src

def extract_exp_years(text):
    for pat in [r"(\d+)\+?\s*years?\s+of\s+experience",r"(\d+)\+?\s*yrs?\s+experience",r"experience[:\s]+(\d+)\+?\s*years?"]:
        m = re.search(pat,text,re.IGNORECASE)
        if m: return min(int(m.group(1)),40)
    years=[int(y) for y in re.findall(r"\b(20\d{2}|19\d{2})\b",text)]
    if years:
        cur=datetime.datetime.now().year; valid=[y for y in years if 1990<=y<=cur]
        if valid: return min(cur-min(valid),30)
    return 0

def extract_edu(text):
    tl=text.lower(); deg="Other"
    for lvl,kws in EDU_KW.items():
        if any(k in tl for k in kws): deg=lvl; break
    inst=""
    for pat in [r"(?:university|college|institute|iit|nit|bits)[^\n]{0,60}",r"[A-Z][a-zA-Z\s]+(?:University|College|Institute)"]:
        m=re.search(pat,text,re.IGNORECASE)
        if m: inst=m.group(0).strip()[:60]; break
    gpa=""
    for pat in [r"GPA[:\s]+[\d.]+",r"\d{2,3}(?:\.\d+)?\s*%",r"CGPA[:\s]+[\d.]+"]:
        m=re.search(pat,text,re.IGNORECASE)
        if m: gpa=m.group(0).strip(); break
    return {"level":deg,"institution":inst,"gpa":gpa}

def extract_projects(text):
    secs=split_sections(text); pt=secs.get("projects","")
    if not pt: return []
    projs=[]
    for item in re.split(r"\n(?=[-•*\d])",pt)[:8]:
        item=item.strip().lstrip("-•*0123456789. ")
        if len(item)<10: continue
        name=item.split("\n")[0][:80].strip()
        il=item.lower()
        techs=[ALL_SKILLS_LOWER[ls] for ls in ALL_SKILLS_LOWER if re.search(r"\b"+re.escape(ls)+r"\b",il)]
        if name: projs.append({"name":name,"tech":techs[:10],"description":item[:200]})
    return projs

def extract_work(text):
    secs=split_sections(text); et=secs.get("experience","")
    if not et: return []
    roles=[]
    entries=re.split(r"\n(?=[A-Z][a-zA-Z\s]+(?:Engineer|Developer|Scientist|Analyst|Manager|Lead|Intern|Architect))",et)
    for entry in entries[:6]:
        entry=entry.strip()
        if len(entry)<20: continue
        lines=entry.split("\n"); title=lines[0][:80].strip()
        company,dates="",""
        for line in lines[1:4]:
            if re.search(r"(20\d{2}|19\d{2})",line) and not dates: dates=line.strip()[:50]
            elif not company and len(line.strip())>3: company=line.strip()[:50]
        roles.append({"title":title,"company":company,"dates":dates,"description":entry[:300]})
    return roles

def extract_certs(text):
    certs=[]
    for line in text.split("\n"):
        ll=line.lower().strip()
        if any(k in ll for k in ["certified","certification","certificate","award","publication","patent"]):
            c=line.strip().lstrip("-•*")
            if 5<len(c)<150: certs.append(c)
    return list(dict.fromkeys(certs))[:10]

def extract_contact(text):
    info={}
    m=re.search(r"[\w.+-]+@[\w-]+\.\w+",text)
    if m: info["email"]=m.group(0)
    m=re.search(r"(\+?\d[\d\s\-().]{7,15}\d)",text)
    if m: info["phone"]=m.group(0).strip()
    m=re.search(r"linkedin\.com/in/[\w-]+",text,re.IGNORECASE)
    if m: info["linkedin"]=m.group(0)
    m=re.search(r"github\.com/[\w-]+",text,re.IGNORECASE)
    if m: info["github"]=m.group(0)
    return info

def extract_name(text):
    for line in [l.strip() for l in text.split("\n") if l.strip()][:5]:
        if re.match(r"^[A-Za-z][a-zA-Z\s]{3,40}$",line):
            words=line.split()
            if 2<=len(words)<=4: return line.strip()
    return ""

def parse_resume(file_path):
    text=extract_text(file_path)
    if not text or len(text.strip())<30:
        return {"raw_text":"","skills":[],"skills_by_source":{},"experience_years":0,
                "education":{"level":"Other","institution":"","gpa":""},
                "projects":[],"work_experience":[],"certifications":[],
                "contact":{},"candidate_name":"","parse_error":"Could not extract text"}
    skills, by_src = extract_skills_deep(text)
    return {"raw_text":text,"skills":skills,"skills_by_source":by_src,
            "experience_years":extract_exp_years(text),"education":extract_edu(text),
            "projects":extract_projects(text),"work_experience":extract_work(text),
            "certifications":extract_certs(text),"contact":extract_contact(text),
            "candidate_name":extract_name(text),"parse_error":None}

# ═══════════════════════════════════════════════
#  JD PARSER
# ═══════════════════════════════════════════════
YEXP=re.compile(r"(\d+)\+?\s*(?:to\s*\d+)?\s*years?\s*(?:of\s*)?(?:experience|exp\.?)",re.IGNORECASE)

def extract_jd_skills(jd):
    found={}; jl=jd.lower()
    for ls,can in ALL_SKILLS_LOWER.items():
        if re.search(r"\b"+re.escape(ls)+r"\b",jl): found[ls]=can
    return list(found.values())

def extract_req_exp(jd):
    m=YEXP.findall(jd); return min(int(x) for x in m) if m else 0

def extract_seniority(jd):
    tl=jd.lower()
    if any(k in tl for k in ["staff ","principal "]): return "Staff/Principal"
    if any(k in tl for k in ["senior ","sr.","lead "]): return "Senior"
    if any(k in tl for k in ["junior ","jr.","entry"]): return "Junior"
    return "Mid-level"

# ═══════════════════════════════════════════════
#  SEMANTIC SIMILARITY
# ═══════════════════════════════════════════════
def sem_sim(a, b):
    import numpy as np
    model=get_bert()
    if not model or not a or not b:
        wa=set(a.lower().split()); wb=set(b.lower().split())
        return round(len(wa&wb)/max(len(wa),len(wb))*100,2) if wa and wb else 0.0
    try:
        ea=model.encode(a[:1000],convert_to_numpy=True,normalize_embeddings=True)
        eb=model.encode(b[:1000],convert_to_numpy=True,normalize_embeddings=True)
        return round(max(0,float(np.dot(ea,eb)))*100,2)
    except Exception: return 0.0

# ═══════════════════════════════════════════════
#  SKILL MATCHER
# ═══════════════════════════════════════════════
def match_skills(res_skills, jd_skills, threshold=0.75):
    import numpy as np
    if not jd_skills: return {"matched":[],"missing":[],"bonus":res_skills[:10],"match_percentage":0.0}
    if not res_skills: return {"matched":[],"missing":jd_skills,"bonus":[],"match_percentage":0.0}
    model=get_bert()
    if not model:
        rl={s.lower() for s in res_skills}
        matched=[s for s in jd_skills if s.lower() in rl]
        missing=[s for s in jd_skills if s.lower() not in rl]
        bonus=[s for s in res_skills if s.lower() not in {j.lower() for j in jd_skills}]
        return {"matched":matched,"missing":missing,"bonus":bonus[:15],"match_percentage":round(len(matched)/len(jd_skills)*100,1)}
    try:
        je=model.encode(jd_skills,normalize_embeddings=True)
        re2=model.encode(res_skills,normalize_embeddings=True)
        sim=np.dot(je,re2.T)
        matched,missing,used=[],[],set()
        for i,js in enumerate(jd_skills):
            bi=int(np.argmax(sim[i]))
            if sim[i][bi]>=threshold: matched.append(js); used.add(bi)
            else: missing.append(js)
        bonus=[res_skills[i] for i in range(len(res_skills)) if i not in used]
        return {"matched":matched,"missing":missing,"bonus":bonus[:15],"match_percentage":round(len(matched)/len(jd_skills)*100,1)}
    except Exception:
        return {"matched":[],"missing":jd_skills,"bonus":[],"match_percentage":0.0}

# ═══════════════════════════════════════════════
#  RANKER + SHAP
# ═══════════════════════════════════════════════
EDU_SC={"PhD":100,"Masters":80,"Bachelors":60,"Diploma":40,"Other":30}

def compute_score(c):
    edu=c.get("education",{}); el=edu.get("level","Other") if isinstance(edu,dict) else str(edu)
    bonus=min(len(c.get("projects",[]))*5+len(c.get("certifications",[]))*5,100)
    return round(c.get("skill_match_pct",0)*0.35+c.get("semantic_similarity",0)*0.25+
                 min(c.get("experience_years",0)/10*100,100)*0.20+EDU_SC.get(el,30)*0.10+bonus*0.10,1)

def rank_candidates(candidates):
    for c in candidates: c["score"]=compute_score(c)
    ranked=sorted(candidates,key=lambda x:x["score"],reverse=True)
    for i,c in enumerate(ranked): c["rank"]=i+1; c["rank_str"]=f"{i+1}/{len(ranked)}"
    return ranked

def compute_shap(c):
    edu=c.get("education",{}); el=edu.get("level","Other") if isinstance(edu,dict) else str(edu)
    feats={"Skill match":c.get("skill_match_pct",0)/100,"Semantic sim":c.get("semantic_similarity",0)/100,
           "Experience":min(c.get("experience_years",0)/10,1.0),"Education":EDU_SC.get(el,30)/100,
           "Projects":min(len(c.get("projects",[]))*0.1,0.5),
           "Certifications":min(len(c.get("certifications",[]))*0.05,0.3),
           "Bonus skills":min(len(c.get("bonus_skills",[]))/20,0.5)}
    wts={"Skill match":0.35,"Semantic sim":0.25,"Experience":0.20,"Education":0.10,
         "Projects":0.05,"Certifications":0.03,"Bonus skills":0.02}
    base=0.5; sn=c.get("score",50)/100
    sv=[{"feature":f,"value":round((v-base)*wts[f]*(sn-base)*4,3),"raw":round(v*100,1)} for f,v in feats.items()]
    sv.sort(key=lambda x:abs(x["value"]),reverse=True)
    return sv

# ═══════════════════════════════════════════════
#  AI FEEDBACK
# ═══════════════════════════════════════════════
def generate_feedback(cand, jd):
    key=get_api_key()
    if not key or "REPLACE" in key: return rule_feedback(cand)
    try:
        import anthropic
        client=anthropic.Anthropic(api_key=key)
        edu=cand.get("education",{}); es=edu.get("level","N/A") if isinstance(edu,dict) else str(edu)
        proj_s="\n".join(f"  - {p.get('name','')}: {', '.join(p.get('tech',[])[:5])}" for p in cand.get("projects",[])[:3]) or "None"
        prompt=f"""Senior technical recruiter — write 4-5 sentence professional feedback:
1. Overall fit and score justification  2. Key technical strengths  3. Skill gaps
4. Unique value (projects/certs/bonus)  5. Clear hiring recommendation

JOB: {jd[:300]}
CANDIDATE: Score {cand.get('score',0):.0f}% | Skill match {cand.get('skill_match_pct',0):.0f}%
Matched: {', '.join(cand.get('matched_skills',[])[:10])}
Missing: {', '.join(cand.get('missing_skills',[])[:6])}
Bonus: {', '.join(cand.get('bonus_skills',[])[:5])}
Exp: {cand.get('experience_years',0)}yr | Education: {es}
Projects: {proj_s}
Write plain prose feedback:"""
        msg=client.messages.create(model="claude-haiku-4-5-20251001",max_tokens=300,messages=[{"role":"user","content":prompt}])
        return msg.content[0].text.strip()
    except Exception as e:
        return rule_feedback(cand)+f"\n_(AI unavailable: {str(e)[:40]})_"

def rule_feedback(c):
    sc=c.get("score",0); matched=c.get("matched_skills",[]); missing=c.get("missing_skills",[])
    bonus=c.get("bonus_skills",[]); exp=c.get("experience_years",0)
    edu=c.get("education",{}); es=edu.get("level","Other") if isinstance(edu,dict) else str(edu)
    projs=c.get("projects",[]); certs=c.get("certifications",[])
    vd=("strongly recommended" if sc>=80 else "recommended" if sc>=65 else "worth a call" if sc>=45 else "not a strong fit")
    parts=[]
    if matched: parts.append(f"Demonstrates proficiency in {', '.join(matched[:5])}, aligning with core requirements.")
    if exp: parts.append(f"Brings {exp} year{'s' if exp!=1 else ''} of experience with {es} education.")
    if missing: parts.append(f"Notable gaps: {', '.join(missing[:4])} — areas to explore in interview.")
    if bonus: parts.append(f"Additional strengths in {', '.join(bonus[:4])} add versatility.")
    if projs: parts.append(f"Projects include: {', '.join(p.get('name','') for p in projs[:2])}.")
    if certs: parts.append(f"Certifications: {', '.join(certs[:2])}.")
    parts.append(f"Overall, {vd} for this role.")
    return " ".join(parts)

# ═══════════════════════════════════════════════
#  HELPERS
# ═══════════════════════════════════════════════
def scol(s,cut=55): return "#00d4aa" if s>=cut else "#f59e0b" if s>=40 else "#ff6b6b"
def verd(s,cut=55):
    if s>=80: return L["verdict_strong"]
    if s>=cut: return L["verdict_good"]
    if s>=40: return L["verdict_partial"]
    return L["verdict_weak"]
def medal(r): return "🥇" if r==1 else "🥈" if r==2 else "🥉" if r==3 else f"#{r}"

# ═══════════════════════════════════════════════
#  INTERVIEW QUESTION GENERATOR
# ═══════════════════════════════════════════════
def gen_questions(missing_skills, role_hint="this role"):
    templates = [
        "Can you describe a project where you used {skill}?",
        "How would you approach {skill} in a production environment?",
        "What is your experience level with {skill}, and how have you applied it?",
        "Walk me through how you would implement {skill} from scratch.",
        "What challenges have you faced when working with {skill}?",
    ]
    questions = []
    for i, skill in enumerate(missing_skills[:5]):
        q = templates[i % len(templates)].format(skill=skill)
        questions.append(f"{i+1}. {q}")
    if not questions:
        questions = ["1. Tell me about your most challenging technical project.",
                     "2. How do you stay updated with new technologies in this field?",
                     "3. Describe a situation where you had to quickly learn a new skill."]
    return questions

# ═══════════════════════════════════════════════
#  PDF REPORT GENERATOR
# ═══════════════════════════════════════════════
def generate_pdf_html(ranked, jd_text, shortlist_score):
    rows = ""
    for c in ranked:
        edu = c.get("education", {}); es = edu.get("level","Other") if isinstance(edu,dict) else str(edu)
        color = scol(c["score"], shortlist_score)
        rows += f"""
        <tr>
          <td>#{c['rank']}</td>
          <td><strong>{c['name']}</strong></td>
          <td style="color:{color};font-weight:bold">{c['score']:.0f}%</td>
          <td>{c['skill_match_pct']:.0f}%</td>
          <td>{c['experience_years']} yr</td>
          <td>{es}</td>
          <td>{', '.join(c.get('matched_skills',[])[:4])}</td>
          <td style="color:#ff6b6b">{', '.join(c.get('missing_skills',[])[:3])}</td>
          <td>{verd(c['score'],shortlist_score)}</td>
        </tr>"""
    feedback_rows = ""
    for c in ranked:
        fb = c.get("feedback","")
        if fb:
            feedback_rows += f"<div style='margin-bottom:18px;padding:12px;border-left:3px solid #6c63ff;background:#f8f8ff'><strong>#{c['rank']} {c['name']}</strong> — {c['score']:.0f}%<br><br>{fb}</div>"
    return f"""<!DOCTYPE html>
<html><head><meta charset='utf-8'>
<style>
  body{{font-family:Arial,sans-serif;font-size:12px;color:#222;margin:40px}}
  h1{{font-size:20px;color:#6c63ff;margin-bottom:4px}}
  h2{{font-size:15px;color:#333;margin-top:24px;border-bottom:1px solid #ddd;padding-bottom:4px}}
  table{{width:100%;border-collapse:collapse;margin-top:12px;font-size:11px}}
  th{{background:#6c63ff;color:#fff;padding:6px 8px;text-align:left}}
  td{{padding:5px 8px;border-bottom:1px solid #eee}}
  tr:nth-child(even){{background:#f8f8ff}}
  .jd-box{{background:#f0f0f0;padding:12px;border-radius:4px;font-size:11px;margin-top:8px}}
  .footer{{margin-top:40px;font-size:10px;color:#999;text-align:center}}
</style>
</head><body>
<h1>AI Resume Screening Report</h1>
<p style="color:#888">{datetime.datetime.now().strftime('%B %d, %Y %H:%M')} · {len(ranked)} candidates screened</p>
<h2>Job Description</h2>
<div class='jd-box'>{jd_text[:400]}...</div>
<h2>Candidate Rankings</h2>
<table>
  <thead><tr>
    <th>Rank</th><th>Name</th><th>Score</th><th>Skill Match</th>
    <th>Exp</th><th>Education</th><th>Matched Skills</th><th>Missing</th><th>Verdict</th>
  </tr></thead>
  <tbody>{rows}</tbody>
</table>
<h2>AI Recruiter Feedback</h2>
{feedback_rows if feedback_rows else '<p style="color:#888">No feedback generated.</p>'}
<div class='footer'>Generated by AI Resume Screener Pro</div>
</body></html>"""

# ═══════════════════════════════════════════════
#  VOICE ASSISTANT  (full rebuild)
#  Inputs : text | PDF upload | microphone
#  Outputs: text | read-aloud | download PDF
# ═══════════════════════════════════════════════
def render_voice_assistant(candidates=None, jd_text="", shortlist_score=55, kanban=None):
    robot_b64 = ""
    try:
        b = Path("assets/robot_b64.txt")
        if b.exists(): robot_b64 = b.read_text().strip()
    except Exception: pass
    robot_src  = f"data:image/png;base64,{robot_b64}" if robot_b64 else ""
    api_key    = get_api_key()
    api_key_js = api_key if (api_key and "REPLACE" not in api_key) else ""
    greeting   = L.get("greeting", "Hello! I'm Recruit AI. Ask me anything — type, speak, or upload a PDF.")
    greeting_js = json.dumps(greeting)
    # ── build rich system context from screened candidates ──────────────
    if candidates:
        csum = ""
        for c in candidates[:10]:
            edu = c.get("education", {}); es = edu.get("level","Other") if isinstance(edu,dict) else str(edu)
            csum += (f"\n• {c['name']}: score={c['score']:.0f}%, "
                     f"skill_match={c.get('skill_match_pct',0):.0f}%, "
                     f"exp={c.get('experience_years',0)}yr, edu={es}, "
                     f"matched=[{', '.join(c.get('matched_skills',[])[:6])}], "
                     f"missing=[{', '.join(c.get('missing_skills',[])[:5])}], "
                     f"bonus=[{', '.join(c.get('bonus_skills',[])[:4])}], "
                     f"projects={len(c.get('projects',[]))}, certs={len(c.get('certifications',[]))}")
        ctx = (f"You are Recruit AI, an expert AI assistant for the AI Resume Screener Pro platform. "
               f"{len(candidates)} candidates have been screened for this role: \"{jd_text[:200]}\". "
               f"Candidate results:{csum}\n\n"
               f"Scoring formula: skill_match 35% + BERT_similarity 25% + experience 20% + education 10% + bonus 10%.\n"
               f"You also have knowledge about top companies (Google, Amazon, Microsoft, TCS, Infosys, Wipro, Zoho, Freshworks, Meta, Apple) "
               f"including their required skills, roles, recruitment processes, and tips. "
               f"You can answer ANY general knowledge question as well. "
               f"When asked to compare candidates, give a detailed side-by-side. "
               f"When asked for a recommendation, justify it with data. Be professional but conversational.")
    else:
        ctx = ("You are Recruit AI, an expert AI assistant for the AI Resume Screener Pro platform. "
               "You can help with:\n"
               "1) How to upload resumes (PDF/DOCX) and write a good job description.\n"
               "2) How the AI scoring works (skill match 35% + BERT 25% + experience 20% + education 10% + bonus 10%).\n"
               "3) Company knowledge — Google, Amazon, Microsoft, Meta, Apple, TCS, Infosys, Wipro, Zoho, Freshworks: "
               "their required skills, roles, recruitment processes, and interview tips.\n"
               "4) Platform navigation — Admin Dashboard (job postings, analytics), "
               "Candidate Portal (apply, track applications), Recruitment Dashboard (pipeline, KPIs).\n"
               "5) General HR/recruitment best practices.\n"
               "6) ANY general knowledge question — you are a knowledgeable AI agent.\n"
               "Answer all questions clearly, accurately and helpfully.")

    ctx_js = json.dumps(ctx)
    api_key_js = json.dumps(api_key_js)
    if kanban is None:
        kanban = {"shortlisted": [], "review": [], "rejected": []}
    cands_data = []
    if candidates:
        for i, c in enumerate(candidates[:15]):
            edu = c.get("education", {})
            score = c.get("score", 0)
            # determine kanban status
            if c.get("name","") in kanban.get("shortlisted",[]):
                status = "shortlisted"
            elif c.get("name","") in kanban.get("review",[]):
                status = "review"
            elif c.get("name","") in kanban.get("rejected",[]):
                status = "rejected"
            else:
                status = "shortlisted" if score >= shortlist_score else ("review" if score >= 40 else "rejected")
            cands_data.append({
                "name":     c.get("name",""),
                "rank":     i + 1,
                "score":    round(score, 1),
                "skill":    round(c.get("skill_match_pct",0), 1),
                "sem":      round(c.get("semantic_similarity",0), 1),
                "matched":  c.get("matched_skills",[])[:8],
                "missing":  c.get("missing_skills",[])[:8],
                "bonus":    c.get("bonus_skills",[])[:5],
                "exp":      c.get("experience_years", 0),
                "edu":      edu.get("level","Other") if isinstance(edu,dict) else str(edu),
                "projects": len(c.get("projects",[])),
                "certs":    len(c.get("certifications",[])),
                "feedback": c.get("feedback","")[:300],
                "status":   status,
                "verdict":  verd(score, shortlist_score),
            })
    cands_json = json.dumps(cands_data)
    shortlist_js = int(shortlist_score)
    kanban_js = json.dumps({
        "shortlisted": kanban.get("shortlisted", []),
        "review":      kanban.get("review", []),
        "rejected":    kanban.get("rejected", []),
    })
    # enrich ctx with status info
    if candidates and cands_data:
        sl  = [c["name"] for c in cands_data if c["status"] == "shortlisted"]
        rev = [c["name"] for c in cands_data if c["status"] == "review"]
        rej = [c["name"] for c in cands_data if c["status"] == "rejected"]
        ctx += (f"\n\nShortlist cutoff: {shortlist_score}%."
                f"\nShortlisted ({len(sl)}): {', '.join(sl) or 'none'}."
                f"\nUnder Review ({len(rev)}): {', '.join(rev) or 'none'}."
                f"\nRejected ({len(rej)}): {', '.join(rej) or 'none'}.")
        ctx_js = json.dumps(ctx)

    img_btn = (f"<img src='{robot_src}' alt='Recruit AI' "
               f"style='width:64px;height:64px;border-radius:50%;object-fit:cover'>"
               if robot_src else "🤖")
    img_hdr = (f"<img src='{robot_src}' alt='bot' "
               f"style='width:28px;height:28px;border-radius:50%;object-fit:cover;border:1.5px solid #6c63ff'>"
               if robot_src else "🤖")

    html = f"""
<style>
/* ── fab ── */
#vfab{{position:fixed;bottom:24px;right:24px;width:70px;height:70px;border-radius:50%;cursor:pointer;
  z-index:999999;background:linear-gradient(135deg,#0d0d2b,#1a1a3e);border:2.5px solid #6c63ff;
  box-shadow:0 0 24px #6c63ff88;display:flex;align-items:center;justify-content:center;
  transition:transform .2s;overflow:hidden;font-size:32px}}
#vfab:hover{{transform:scale(1.1)}}
#vfab.listening{{border-color:#00d4aa;animation:vpulse 1s ease infinite}}
#vfab.speaking{{border-color:#f59e0b;animation:vpulse .75s ease infinite}}
@keyframes vpulse{{0%{{box-shadow:0 0 0 0 rgba(108,99,255,.7)}}70%{{box-shadow:0 0 0 16px transparent}}100%{{box-shadow:0 0 0 0 transparent}}}}
/* ── badge ── */
#vbadge{{position:fixed;bottom:108px;right:24px;background:#6c63ff;color:#fff;font-size:11px;
  font-family:'Segoe UI',sans-serif;padding:5px 13px;border-radius:20px;z-index:999998;
  white-space:nowrap;pointer-events:none;animation:vfloat 3s ease infinite}}
@keyframes vfloat{{0%,100%{{transform:translateY(0)}}50%{{transform:translateY(-5px)}}}}
/* ── panel ── */
#vpanel{{position:fixed;bottom:108px;right:24px;width:420px;max-height:620px;
  background:#08081a;border:1px solid #2a2a4d;border-radius:20px;
  box-shadow:0 20px 64px rgba(0,0,0,.9);z-index:999997;
  display:none;flex-direction:column;overflow:hidden;font-family:'Segoe UI',sans-serif}}
#vpanel.open{{display:flex;animation:vslide .22s ease}}
@keyframes vslide{{from{{opacity:0;transform:translateY(18px)}}to{{opacity:1;transform:none}}}}
/* ── header ── */
#vhead{{background:linear-gradient(90deg,#0d0d2b,#14143a);padding:11px 14px;display:flex;
  align-items:center;justify-content:space-between;border-bottom:1px solid #2a2a4d;flex-shrink:0}}
#vhead-l{{display:flex;align-items:center;gap:9px}}
#vhead-l h4{{margin:0;font-size:13px;font-weight:700;color:#e8e8f0;letter-spacing:.02em}}
#vhead-l span{{font-size:10px;color:#00d4aa;display:block;margin-top:1px}}
/* ── input mode tabs ── */
#vmodetabs{{display:flex;gap:0;background:#0d0d1e;border-bottom:1px solid #2a2a4d;flex-shrink:0}}
.vmtab{{flex:1;padding:7px 4px;font-size:11px;color:#555578;background:none;border:none;
  cursor:pointer;transition:all .15s;border-bottom:2px solid transparent;font-family:'Segoe UI',sans-serif}}
.vmtab:hover{{color:#a78bfa}}
.vmtab.active{{color:#a78bfa;border-bottom-color:#6c63ff;background:#11112a}}
/* ── output mode bar ── */
#voutbar{{display:flex;align-items:center;gap:6px;padding:6px 12px;background:#0a0a1e;
  border-bottom:1px solid #1a1a30;flex-shrink:0;flex-wrap:wrap}}
#voutbar span{{font-size:10px;color:#444466;margin-right:2px}}
.vobtn{{padding:3px 10px;font-size:10px;border-radius:12px;border:1px solid #2a2a4d;
  background:#141428;color:#666688;cursor:pointer;transition:all .15s;font-family:'Segoe UI',sans-serif}}
.vobtn.active{{background:#6c63ff22;color:#a78bfa;border-color:#6c63ff}}
/* ── messages ── */
#vmsgs{{flex:1;overflow-y:auto;padding:12px;display:flex;flex-direction:column;gap:9px;scroll-behavior:smooth}}
#vmsgs::-webkit-scrollbar{{width:4px}}
#vmsgs::-webkit-scrollbar-thumb{{background:#2a2a4d;border-radius:2px}}
.vm{{max-width:88%;padding:10px 14px;border-radius:14px;font-size:12.5px;line-height:1.6;
  word-break:break-word;animation:vfadein .18s ease}}
@keyframes vfadein{{from{{opacity:0;transform:translateY(5px)}}to{{opacity:1;transform:none}}}}
.vm.bot{{background:#181832;color:#c8c4ff;border:1px solid #2a2a4d;
  align-self:flex-start;border-bottom-left-radius:3px}}
.vm.bot strong{{color:#a78bfa}}
.vm.user{{background:linear-gradient(135deg,#6c63ff,#8b5cf6);color:#fff;
  align-self:flex-end;border-bottom-right-radius:3px}}
.vm.sys{{background:#06060f;color:#333355;font-size:10px;align-self:center;
  border:1px solid #111128;padding:3px 10px;border-radius:20px}}
.vm.file{{background:#0e1a2e;color:#7ab8ff;border:1px solid #1a3a5a;
  align-self:flex-end;border-bottom-right-radius:3px;font-size:11px}}
/* ── typing dots ── */
.vtyp{{display:flex;gap:4px;padding:10px 14px;background:#181832;border-radius:14px;
  align-self:flex-start;border:1px solid #2a2a4d}}
.vtyp span{{width:6px;height:6px;background:#6c63ff;border-radius:50%;animation:vdot .85s infinite}}
.vtyp span:nth-child(2){{animation-delay:.15s}}.vtyp span:nth-child(3){{animation-delay:.3s}}
@keyframes vdot{{0%,80%,100%{{transform:translateY(0)}}40%{{transform:translateY(-7px)}}}}
/* ── audio wave ── */
#vwave{{display:none;align-items:center;justify-content:center;gap:3px;
  padding:5px;background:#06060f;flex-shrink:0}}
#vwave.show{{display:flex}}
#vwave div{{width:3px;border-radius:2px;background:#6c63ff;animation:vwav .8s ease infinite}}
#vwave div:nth-child(1),#vwave div:nth-child(7){{height:3px}}
#vwave div:nth-child(2),#vwave div:nth-child(6){{height:8px;animation-delay:.1s}}
#vwave div:nth-child(3),#vwave div:nth-child(5){{height:14px;animation-delay:.2s}}
#vwave div:nth-child(4){{height:18px;animation-delay:.3s}}
@keyframes vwav{{0%,100%{{transform:scaleY(1);opacity:.7}}50%{{transform:scaleY(1.8);opacity:1}}}}
/* ── footer / input areas ── */
#vfoot{{padding:10px 12px;border-top:1px solid #2a2a4d;flex-shrink:0;background:#06060f}}
/* text input row */
#vtextrow{{display:flex;align-items:center;gap:7px}}
#vinp{{flex:1;background:#141428;border:1px solid #2a2a4d;border-radius:20px;
  padding:8px 14px;font-size:12px;color:#e8e8f0;outline:none;
  min-width:0;font-family:'Segoe UI',sans-serif}}
#vinp::placeholder{{color:#333355}}#vinp:focus{{border-color:#6c63ff}}
/* pdf input row */
#vpdfrow{{display:none;gap:8px;align-items:center}}
#vpdfrow.show{{display:flex}}
#vpdffile{{display:none}}
#vpdfbtn{{padding:7px 14px;background:#141428;border:1px solid #2a2a4d;border-radius:20px;
  color:#8888aa;font-size:11px;cursor:pointer;font-family:'Segoe UI',sans-serif;transition:all .15s}}
#vpdfbtn:hover{{border-color:#6c63ff;color:#a78bfa}}
#vpdfname{{font-size:11px;color:#555578;flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}}
/* audio row */
#vaudiorow{{display:none;gap:8px;align-items:center}}
#vaudiorow.show{{display:flex}}
/* shared buttons */
.vb{{width:34px;height:34px;border-radius:50%;border:none;cursor:pointer;
  display:flex;align-items:center;justify-content:center;
  font-size:15px;flex-shrink:0;transition:transform .12s}}
.vb:hover{{transform:scale(1.1)}}.vb:active{{transform:scale(.94)}}
#vmic{{background:linear-gradient(135deg,#6c63ff,#8b5cf6);color:#fff}}
#vmic.on{{background:linear-gradient(135deg,#00d4aa,#00b894);animation:vblink .7s ease infinite}}
@keyframes vblink{{0%,100%{{opacity:1}}50%{{opacity:.6}}}}
#vsend{{background:linear-gradient(135deg,#6c63ff,#8b5cf6);color:#fff}}
#vclr{{background:#141428;color:#555570;border:1px solid #2a2a4d}}
#vtip{{font-size:10px;color:#222240;text-align:center;margin-top:6px}}
/* ── close btn ── */
#vxb{{background:none;border:none;color:#555578;font-size:18px;cursor:pointer;padding:0 4px}}
#vxb:hover{{color:#e8e8f0}}
/* ── action buttons inside messages ── */
.vact{{display:inline-flex;gap:6px;margin-top:7px;flex-wrap:wrap}}
.vact button{{padding:4px 11px;font-size:10px;border-radius:12px;border:1px solid #2a2a4d;
  background:#141428;color:#a78bfa;cursor:pointer;font-family:'Segoe UI',sans-serif;transition:all .15s}}
.vact button:hover{{background:#6c63ff22;border-color:#6c63ff}}
</style>

<!-- FAB -->
<div id="vfab" onclick="vtoggle()" role="button" tabindex="0"
     aria-label="Open Recruit AI" title="Recruit AI"
     onkeydown="if(event.key==='Enter'||event.key===' ')vtoggle()">{img_btn}</div>

<!-- Badge -->
<div id="vbadge" aria-hidden="true">🤖 Ask Recruit AI!</div>

<!-- Panel -->
<div id="vpanel" role="dialog" aria-modal="true" aria-label="Recruit AI Assistant">

  <!-- Header -->
  <div id="vhead">
    <div id="vhead-l">
      {img_hdr}
      <div><h4>Recruit AI</h4><span id="vstatus">● Online</span></div>
    </div>
    <button id="vxb" onclick="vtoggle()" aria-label="Close">✕</button>
  </div>

  <!-- Input mode tabs -->
  <div id="vmodetabs">
    <button class="vmtab active" id="vtab-text"   onclick="vsetmode('text')">⌨️ Type</button>
    <button class="vmtab"        id="vtab-voice"  onclick="vsetmode('voice')">🎤 Voice</button>
    <button class="vmtab"        id="vtab-pdf"    onclick="vsetmode('pdf')">📄 PDF</button>
  </div>

  <!-- Output mode bar -->
  <div id="voutbar">
    <span>Reply as:</span>
    <button class="vobtn active" id="vout-text"  onclick="vsetout('text')">💬 Text</button>
    <button class="vobtn"        id="vout-audio" onclick="vsetout('audio')">🔊 Audio</button>
    <button class="vobtn"        id="vout-pdf"   onclick="vsetout('pdf')">📥 PDF</button>
  </div>

  <!-- Messages -->
  <div id="vmsgs" role="log" aria-live="polite"></div>

  <!-- Audio wave visualiser -->
  <div id="vwave" aria-hidden="true">
    <div></div><div></div><div></div><div></div><div></div><div></div><div></div>
  </div>

  <!-- Footer -->
  <div id="vfoot">
    <!-- Text row -->
    <div id="vtextrow">
      <input id="vinp" type="text" placeholder="Ask anything about candidates…"
             aria-label="Your question" onkeydown="if(event.key==='Enter')vsend()">
      <button class="vb" id="vsend" onclick="vsend()" title="Send">➤</button>
      <button class="vb" id="vclr"  onclick="vclr()"  title="Clear">🗑</button>
    </div>
    <!-- Voice row -->
    <div id="vaudiorow">
      <button class="vb" id="vmic" onclick="vmic()" style="width:auto;border-radius:20px;padding:0 16px;gap:6px;font-size:12px">
        🎤 <span id="vmictxt">Tap to speak</span>
      </button>
      <button class="vb" id="vclr2" onclick="vclr()" title="Clear">🗑</button>
    </div>
    <!-- PDF row -->
    <div id="vpdfrow">
      <input type="file" id="vpdffile" accept=".pdf" onchange="vpdfload(this)">
      <button id="vpdfbtn" onclick="document.getElementById('vpdffile').click()">📄 Choose PDF</button>
      <span id="vpdfname">No file chosen</span>
      <button class="vb" id="vclr3" onclick="vclr()" title="Clear">🗑</button>
    </div>
    <div id="vtip">Recruit AI · powered by Claude · type · speak · upload PDF</div>
  </div>
</div>

<script>
/* ═══ DATA FROM PYTHON ═══ */
const VCTX    = {ctx_js};
const VKEY    = {api_key_js};
const VCANDS  = {cands_json};
const VGREET  = {greeting_js};
const VCUTOFF = {shortlist_js};
const VKANBAN = {kanban_js};
/* ═══ STATE ═══ */
let vOpen=false, vMode='text', vOutMode='text',
    vListen=false, vSpeaking=false,
    recog=null, synth=window.speechSynthesis,
    vHist=[], vDone=false, vPdfText='';

/* ═══ ELEMENTS ═══ */
const fab    = ()=>document.getElementById('vfab');
const panel  = ()=>document.getElementById('vpanel');
const msgs   = ()=>document.getElementById('vmsgs');
const wave   = ()=>document.getElementById('vwave');
const inp    = ()=>document.getElementById('vinp');
const stxt   = ()=>document.getElementById('vstatus');
const mic    = ()=>document.getElementById('vmic');
const mtxt   = ()=>document.getElementById('vmictxt');

/* ═══ HELPERS ═══ */
function vmsg(txt, role, html=false) {{
  const d = document.createElement('div');
  d.className = 'vm ' + role;
  if(html) d.innerHTML = txt; else d.textContent = txt;
  msgs().appendChild(d);
  msgs().scrollTop = msgs().scrollHeight;
  return d;
}}
function vtyping()  {{ const d=document.createElement('div');d.className='vtyp';d.id='vtd';d.innerHTML='<span></span><span></span><span></span>';msgs().appendChild(d);msgs().scrollTop=msgs().scrollHeight; }}
function vrmtyp()   {{ const d=document.getElementById('vtd');if(d)d.remove(); }}
function vstat(t,c='#00d4aa') {{ stxt().textContent='● '+t; stxt().style.color=c; }}

/* ═══ MODE SWITCHING ═══ */
function vsetmode(m) {{
  vMode = m;
  ['text','voice','pdf'].forEach(x=>{{
    document.getElementById('vtab-'+x).classList.toggle('active', x===m);
    const row = x==='text'?'vtextrow': x==='voice'?'vaudiorow':'vpdfrow';
    const el  = document.getElementById(row);
    if(el) el.classList.toggle('show', x===m);
    if(el && x!=='text') el.style.display = (x===m)?'flex':'none';
  }});
  document.getElementById('vtextrow').style.display = m==='text'?'flex':'none';
}}
function vsetout(o) {{
  vOutMode = o;
  ['text','audio','pdf'].forEach(x=>document.getElementById('vout-'+x).classList.toggle('active',x===o));
}}

/* ═══ TTS ═══ */
function vspeak(txt) {{
  if(!synth||!txt) return;
  synth.cancel();
  const clean = txt.replace(/<[^>]+>/g,'').replace(/[•*#]/g,'').substring(0,600);
  const u = new SpeechSynthesisUtterance(clean);
  const vs = synth.getVoices();
  const bv = vs.find(v=>v.name.includes('Google US'))||vs.find(v=>v.lang==='en-US')||vs[0];
  if(bv) u.voice=bv; u.rate=1.0; u.pitch=1.05; u.volume=1; u.lang='en-US';
  u.onstart=()=>{{ vSpeaking=true; fab().classList.add('speaking'); wave().classList.add('show'); vstat('Speaking…','#f59e0b'); }};
  u.onend  =()=>{{ vSpeaking=false; fab().classList.remove('speaking'); wave().classList.remove('show'); vstat('Online'); }};
  synth.speak(u);
}}
if(synth) {{ synth.onvoiceschanged=()=>synth.getVoices(); synth.getVoices(); }}

/* ═══ PANEL TOGGLE ═══ */
function vtoggle() {{
  vOpen = !vOpen;
  panel().classList.toggle('open', vOpen);
  fab().setAttribute('aria-expanded', vOpen);
  if(vOpen && !vDone) {{
    vDone = true;
    const b = document.getElementById('vbadge'); if(b) b.style.display='none';
    setTimeout(()=>{{ vmsg(VGREET,'bot'); vspeak(VGREET); }},380);
  }}
  if(!vOpen && synth) synth.cancel();
}}

/* ═══ MIC INPUT ═══ */
function vmic() {{
  if(!('webkitSpeechRecognition' in window)&&!('SpeechRecognition' in window)) {{
    vmsg('⚠️ Voice input needs Chrome or Edge browser.','sys'); return;
  }}
  vListen ? vstoplisten() : vstartlisten();
}}
function vstartlisten() {{
  if(synth) synth.cancel();
  const SR = window.SpeechRecognition||window.webkitSpeechRecognition;
  recog = new SR(); recog.lang='en-US'; recog.interimResults=true;
  recog.onstart = ()=>{{
    vListen=true; mic().classList.add('on'); mtxt().textContent='Stop';
    fab().classList.add('listening'); wave().classList.add('show');
    vstat('Listening…','#00d4aa');
  }};
  recog.onresult = (e)=>{{
    let fin='',intr='';
    for(let i=e.resultIndex;i<e.results.length;i++){{
      const t=e.results[i][0].transcript;
      e.results[i].isFinal ? fin+=t : intr+=t;
    }}
    if(fin) {{ vstoplisten(); vprocess(fin,'🎤 '+fin); }}
  }};
  recog.onerror = (e)=>{{ vstoplisten(); if(e.error!=='no-speech') vmsg('⚠️ Mic: '+e.error,'sys'); }};
  recog.onend   = vstoplisten;
  recog.start();
}}
function vstoplisten() {{
  vListen=false; if(recog) recog.stop();
  mic().classList.remove('on'); mtxt().textContent='Tap to speak';
  fab().classList.remove('listening'); wave().classList.remove('show');
  vstat('Online');
}}

/* ═══ PDF INPUT ═══ */
function vpdfload(input) {{
  const file = input.files[0]; if(!file) return;
  document.getElementById('vpdfname').textContent = file.name;
  vmsg('📄 Reading PDF: '+file.name,'file');
  const reader = new FileReader();
  reader.onload = async (e)=>{{
    const ab = e.target.result;
    try {{
      // Use PDF.js if available, else fallback to raw text extraction
      if(window.pdfjsLib) {{
        const pdf = await pdfjsLib.getDocument({{data: ab}}).promise;
        let text = '';
        for(let i=1;i<=Math.min(pdf.numPages,15);i++) {{
          const page = await pdf.getPage(i);
          const tc   = await page.getTextContent();
          text += tc.items.map(x=>x.str).join(' ')+'\\n';
        }}
        vPdfText = text.substring(0,4000);
      }} else {{
        // Decode as UTF-8 text fallback
                const dec = new TextDecoder('utf-8');
                vPdfText  = dec.decode(ab).replace(/[^\\x20-\\x7E\\n]/g,' ').substring(0,4000);
      }}
      vmsg('✅ PDF loaded ('+Math.round(vPdfText.length/100)/10+' KB text). Ask your question below or in the Type tab.','sys');
    }} catch(err) {{
      vmsg('⚠️ Could not read PDF text. Try a text-based PDF.','sys');
      vPdfText = '';
    }}
  }};
  reader.readAsArrayBuffer(file);
}}

/* ═══ SEND ═══ */
function vsend() {{
  try {{
    let t = inp().value.trim(); if(!t) return; inp().value=''; vprocess(t, t);
  }} catch(err) {{
    vmsg('⚠️ Error: '+err.message,'sys');
    console.error('[RecruitAI] vsend error', err);
  }}
}}

/* ═══ PROCESS & REPLY ═══ */
async function vprocess(userText, displayText) {{
  vmsg(displayText,'user');
  let fullQuestion = userText;
  if(vPdfText) fullQuestion = 'PDF content:\\n'+vPdfText+'\\n\\nQuestion: '+userText;
  vHist.push({{role:'user', content:fullQuestion}});
  vtyping(); vstat('Thinking…','#a78bfa');
  try {{
    let r;
    if (VKEY && VKEY.length>20 && !VKEY.includes('REPLACE')) {{
      r = await vclaude(fullQuestion);
    }} else {{
      const ruleAns = vrules(userText);
      if (ruleAns === null) {{
        try {{ r = await vfreeLLM(fullQuestion); }}
        catch(e1) {{
          console.warn('[RecruitAI] free LLM failed', e1);
          try {{ r = await vwiki(userText); }}
          catch(e2) {{ console.warn('[RecruitAI] wiki lookup failed', e2); r = vfallback(userText); }}
        }}
      }} else {{
        r = ruleAns;
      }}
    }}
    vrmtyp();
    vHist.push({{role:'assistant',content:r}});
    vdeliver(r);
    vstat('Online');
  }} catch(err) {{
    vrmtyp();
    const r = vrules(userText) || vfallback(userText);
    vHist.push({{role:'assistant',content:r}});
    vdeliver(r);
    vstat('Online');
  }}
}}


/* ═══ DELIVER RESPONSE based on output mode ═══ */
function vdeliver(text) {{
  // Always speak the reply aloud
  vspeak(text);
  if(vOutMode==='audio') {{
    // Show short text + speak full answer
    const short = text.length>300 ? text.substring(0,300)+'…' : text;
    const d = vmsg(short,'bot');
    addActions(d, text);
    vspeak(text);
  }} else if(vOutMode==='pdf') {{
    const d = vmsg('📥 Generating PDF report…','sys');
    setTimeout(()=>{{
      vpdfdownload(text);
      d.textContent = '✅ PDF downloaded!';
    }},400);
    vmsg(text,'bot');
  }} else {{
    // Plain text — render with basic markdown
    const d = document.createElement('div');
    d.className = 'vm bot';
    d.innerHTML = vmd(text);
    msgs().appendChild(d);
    msgs().scrollTop = msgs().scrollHeight;
    addActions(d, text);
  }}
}}

/* ═══ ACTION BUTTONS on bot messages ═══ */
function addActions(el, text) {{
  const div = document.createElement('div'); div.className='vact';
  const bAudio = document.createElement('button');
  bAudio.textContent='🔊 Read aloud';
  bAudio.onclick=()=>vspeak(text);
  const bPdf = document.createElement('button');
  bPdf.textContent='📥 Save PDF';
  bPdf.onclick=()=>vpdfdownload(text);
  const bCopy = document.createElement('button');
  bCopy.textContent='📋 Copy';
  bCopy.onclick=()=>{{ navigator.clipboard.writeText(text).then(()=>{{ bCopy.textContent='✅ Copied!'; setTimeout(()=>bCopy.textContent='📋 Copy',1500); }}); }};
  div.append(bAudio,bPdf,bCopy);
  el.appendChild(div);
}}

/* ═══ SIMPLE MARKDOWN RENDERER ═══ */
function vmd(t) {{
  return t
    .replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;')
    .replace(/\*\*(.+?)\*\*/g,'<strong>$1</strong>')
    .replace(/\*(.+?)\*/g,'<em>$1</em>')
    .replace(/^#{1,3}\s(.+)$/gm,'<strong style="color:#a78bfa;font-size:13px">$1</strong>')
    .replace(/^[•\-]\s(.+)$/gm,'&bull; $1')
    .replace(/\\n/g,'<br>');
}}

/* ═══ PDF DOWNLOAD ═══ */
function vpdfdownload(text) {{
  const now  = new Date().toLocaleString();
  const safe = text.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;')
                   .replace(/\*\*(.+?)\*\*/g,'<strong>$1</strong>')
                   .replace(/\\n/g,'<br>');
  const html = `<!DOCTYPE html><html><head><meta charset="UTF-8">
  <title>Recruit AI Report</title>
  <style>body{{font-family:'Segoe UI',sans-serif;max-width:800px;margin:40px auto;color:#1a1a2e;line-height:1.7}}
  h1{{color:#6c63ff;border-bottom:2px solid #6c63ff;padding-bottom:8px}}
  .meta{{color:#888;font-size:12px;margin-bottom:24px}}
  .content{{background:#f8f8ff;padding:20px;border-radius:8px;border-left:4px solid #6c63ff}}
  </style></head><body>
  <h1>🤖 Recruit AI Report</h1>
  <div class="meta">Generated: ${{now}}</div>
  <div class="content">${{safe}}</div>
  </body></html>`;
  const blob = new Blob([html],{{type:'text/html'}});
  const url  = URL.createObjectURL(blob);
  const a    = document.createElement('a');
  a.href=url; a.download='RecruitAI_Report_'+Date.now()+'.html'; a.click();
  URL.revokeObjectURL(url);
}}

/* ═══ CLAUDE API CALL ═══ */
async function vclaude(userText) {{
  const res = await fetch('https://api.anthropic.com/v1/messages', {{
    method:'POST',
    headers:{{
      'Content-Type':'application/json',
      'x-api-key':VKEY,
      'anthropic-version':'2023-06-01',
      'anthropic-dangerous-direct-browser-calls':'true'
    }},
    body: JSON.stringify({{
      model: 'claude-haiku-4-5-20251001',
      max_tokens: 800,
      system: VCTX,
      messages: vHist.slice(-12)
    }})
  }});
  if(!res.ok) {{ const e=await res.json(); throw new Error(e?.error?.message||'API error'); }}
  const d = await res.json();
  return d.content?.[0]?.text || vrules(userText);
}}

/* ═══ RULE-BASED ENGINE (no API needed) ═══ */
function vrules(txt) {{
  const t = txt.toLowerCase().trim();

  // ── greetings ──
  if(/^(hi|hello|hey|start|yo|good morning|good afternoon|good evening)\b/.test(t))
    return VCANDS.length
      ? `Hello! I've analysed **${{VCANDS.length}} candidates**. Top match: **${{VCANDS[0].name}}** at ${{VCANDS[0].score}}%. What would you like to know?`
      : `Hello! I'm Recruit AI. Upload resumes and a job description in the Screen tab to get started. I can also answer general recruitment questions!`;

  // ── who are you / capabilities ──
  if(/(who are you|what are you|what can you do|help me|your name)/.test(t))
    return `I'm **Recruit AI** 🤖, your built-in hiring assistant. I can:\\n• Explain how AI resume screening & scoring works\\n• Summarise and rank screened candidates\\n• Compare candidates side-by-side\\n• Point out skill gaps and recommend who to interview\\n• Answer general recruitment, hiring, and HR questions\\n• Read out answers, save them as PDF, or let you copy them\\n\\nJust ask in plain language!`;

  // ── per-candidate lookup by name ──
  if(VCANDS.length) {{
    for(const c of VCANDS) {{
      const nameWords = c.name.toLowerCase().split(/\s+/).filter(w=>w.length>2);
      if(nameWords.some(w=>t.includes(w))) {{
        return `**${{c.name}}** — ${{c.score}}% overall match\\n• Skill match: ${{c.skill}}%\\n• Semantic similarity: ${{c.sem}}%\\n• Experience: ${{c.exp}} years\\n• Education: ${{c.edu}}\\n• Projects: ${{c.projects}}, Certifications: ${{c.certs}}\\n• Matched skills: ${{c.matched.join(', ')||'none'}}\\n• Missing skills: ${{c.missing.join(', ')||'none'}}\\n• Bonus skills: ${{c.bonus.join(', ')||'none'}}` +
          (c.feedback ? `\\n\\n**AI feedback:** ${{c.feedback}}` : '');
      }}
    }}
  }}

  // ── scoring / how it works ──
  if(/how.*work|scoring|formula|algorithm|calcul|methodolog|metric/.test(t))
    return `**Scoring formula:**\\n• Skill match: 35%\\n• Semantic similarity (meaning-based matching): 25%\\n• Experience: 20%\\n• Education: 10%\\n• Projects & certifications (bonus): 10%\\n\\nSemantic matching compares the *meaning* of resume text to the job description — so "ML" matches "Machine Learning" automatically, even with different wording.`;

  // ── BERT / semantic matching explanation ──
  if(/bert|semantic|embed|similarity|nlp/.test(t))
    return `**Semantic matching** uses sentence embeddings to compare the *meaning* of resume content against the job description, not just exact keywords. This means synonyms, abbreviations, and related terms (e.g. "JS" vs "JavaScript") are recognised automatically — giving a much fairer match score than simple keyword search.`;

  // ── SHAP / explainability ──
  if(/shap|explain.*score|why.*score|feature.import/.test(t))
    return `**SHAP explainability** breaks down exactly *why* a candidate received their score — showing how much each factor (skills, experience, education, projects) contributed positively or negatively. Enable it in the sidebar under "SHAP explanations" to see per-candidate breakdowns.`;

  // ── top candidate ──
  if(/(best|top|highest|most.qualif|number.?1|first|winner|strongest)/.test(t)) {{
    if(!VCANDS.length) return 'No candidates yet — upload resumes and a job description first, then come back and ask me!';
    const c=VCANDS[0];
    return `**Top candidate: ${{c.name}}** (${{c.score}}%)\\n• Skill match: ${{c.skill}}%\\n• Experience: ${{c.exp}} years\\n• Education: ${{c.edu}}\\n• Matched skills: ${{c.matched.join(', ')}}\\n• Missing: ${{c.missing.join(', ')||'none'}}`;
  }}

  // ── worst / weakest candidate ──
  if(/(worst|lowest|weakest|least.qualif|bottom|last)/.test(t)) {{
    if(!VCANDS.length) return 'No candidates yet — upload resumes and a job description first.';
    const c=VCANDS[VCANDS.length-1];
    return `**Lowest-ranked: ${{c.name}}** (${{c.score}}%)\\n• Skill match: ${{c.skill}}%\\n• Experience: ${{c.exp}} years\\n• Missing skills: ${{c.missing.join(', ')||'none'}}\\n\\nThis doesn't mean they're unqualified overall — just the weakest fit for *this* job description.`;
  }}

  // ── hire / recommend ──
  if(/(hire|recommend|shortlist|interview|select|who should)/.test(t)) {{
    if(!VCANDS.length) return 'Screen some resumes first, then I can recommend candidates.';
    const top=VCANDS.slice(0,3);
    return `**My recommendation:**\\n${{top.map((c,i)=>`${{i+1}}. **${{c.name}}** — ${{c.score}}% match, ${{c.exp}}yr exp, ${{c.matched.length}} skills matched`).join('\\n')}}\\n\\nI suggest interviewing ${{top[0].name}} first.`;
  }}

  // ── shortlisted ──
  if(/(shortlist|short.?list|who.*pass|who.*qualif|who.*made.?it|selected|approved|who.*in\b)/.test(t)) {{
    const sl = VCANDS.filter(c=>c.status==='shortlisted');
    if(!sl.length) return VCANDS.length ? `No candidates met the shortlist cutoff of ${{VCUTOFF}}%.` : 'No candidates screened yet.';
    return `**Shortlisted (${{sl.length}} candidates — score ≥ ${{VCUTOFF}}%):**\\n`
      + sl.map(c=>`✅ **${{c.name}}** — Rank #${{c.rank}}, ${{c.score}}%, ${{c.exp}}yr exp, ${{c.matched.length}} skills matched`).join('\\n')
      + `\\n\\n*Cutoff: ${{VCUTOFF}}%*`;
  }}

  // ── rejected ──
  if(/(reject|who.*fail|who.*not.?(qualif|pass|select)|declined|eliminated|cut)/.test(t)) {{
    const rej = VCANDS.filter(c=>c.status==='rejected');
    if(!rej.length) return VCANDS.length ? `No candidates were rejected — all scored above 40%.` : 'No candidates screened yet.';
    return `**Rejected (${{rej.length}} candidates — score < 40%):**\\n`
      + rej.map(c=>`❌ **${{c.name}}** — ${{c.score}}%, missing: ${{c.missing.slice(0,3).join(', ')||'N/A'}}`).join('\\n')
      + `\\n\\n*Consider giving these candidates feedback on their skill gaps.*`;
  }}

  // ── under review ──
  if(/(under.?review|on.?hold|consider|borderline|middle|between)/.test(t)&&VCANDS.length) {{
    const rev = VCANDS.filter(c=>c.status==='review');
    if(!rev.length) return `No candidates are under review — all scored either above ${{VCUTOFF}}% (shortlisted) or below 40% (rejected).`;
    return `**Under Review (${{rev.length}} candidates — score 40–${{VCUTOFF-1}}%):**\\n`
      + rev.map(c=>`🔍 **${{c.name}}** — ${{c.score}}%, missing: ${{c.missing.slice(0,3).join(', ')||'none'}}`).join('\\n')
      + `\\n\\nThese candidates could be reconsidered if the shortlist has too few candidates.`;
  }}

  // ── full status / pipeline summary ──
  if(/(status|pipeline|board|kanban|result|outcome)/.test(t)&&VCANDS.length) {{
    const sl=VCANDS.filter(c=>c.status==='shortlisted');
    const rev=VCANDS.filter(c=>c.status==='review');
    const rej=VCANDS.filter(c=>c.status==='rejected');
    return `**Screening Results (${{VCANDS.length}} candidates, cutoff ${{VCUTOFF}}%):**\\n\\n`
      + `✅ **Shortlisted (${{sl.length}}):** ${{sl.map(c=>c.name).join(', ')||'none'}}\\n`
      + `🔍 **Under Review (${{rev.length}}):** ${{rev.map(c=>c.name).join(', ')||'none'}}\\n`
      + `❌ **Rejected (${{rej.length}}):** ${{rej.map(c=>c.name).join(', ')||'none'}}\\n\\n`
      + `🏆 Top candidate: **${{VCANDS[0].name}}** at ${{VCANDS[0].score}}%`;
  }}

  // ── smart compare (detects names from question) ──
  if(/(compar|versus|vs\.?|between|differ|better|stronger|prefer)/.test(t)&&VCANDS.length>=2) {{
    let a=null, b=null;
    for(const c of VCANDS) {{
      const words = c.name.toLowerCase().split(/\\s+/).filter(w=>w.length>2);
      if(words.some(w=>t.includes(w))) {{ if(!a) a=c; else if(!b) {{ b=c; break; }} }}
    }}
    if(!a) a=VCANDS[0];
    if(!b) b=VCANDS[1];
    const winner = a.score>=b.score ? a : b;
    const diff = Math.abs(a.score-b.score).toFixed(1);
    return `**${{a.name}} vs ${{b.name}}:**\\n\\n`
      + `• **Score:** ${{a.score}}% vs ${{b.score}}% → ${{winner.name}} leads by ${{diff}}%\\n`
      + `• **Status:** ${{a.status}} vs ${{b.status}}\\n`
      + `• **Skill Match:** ${{a.skill}}% vs ${{b.skill}}%\\n`
      + `• **Experience:** ${{a.exp}}yr vs ${{b.exp}}yr\\n`
      + `• **Education:** ${{a.edu}} vs ${{b.edu}}\\n`
      + `• **Matched Skills:** ${{a.matched.length}} (${{a.matched.slice(0,3).join(', ')}}) vs ${{b.matched.length}} (${{b.matched.slice(0,3).join(', ')}})\\n`
      + `• **Missing:** ${{a.missing.slice(0,3).join(', ')||'none'}} vs ${{b.missing.slice(0,3).join(', ')||'none'}}\\n\\n`
      + `**Verdict:** ${{winner.name}} is the stronger candidate.`;
  }}


  // ── gaps / missing skills ──
  if(/(miss|gap|lack|weak|need|requir)/.test(t)&&VCANDS.length) {{
    return VCANDS.map(c=>c.missing.length?`**${{c.name}}**: missing ${{c.missing.slice(0,4).join(', ')}}`:null).filter(Boolean).slice(0,5).join('\\n')||'All candidates cover the required skills!';
  }}

  // ── list / rank all ──
  if(/(all|list|show|rank|how many)/.test(t)&&VCANDS.length) {{
    const icon = s => s==='shortlisted'?'✅':s==='review'?'🔍':'❌';
    return `**All ${{VCANDS.length}} candidates ranked (cutoff ${{VCUTOFF}}%):**\\n`
      +VCANDS.map(c=>`${{c.rank}}. ${{icon(c.status)}} **${{c.name}}** — ${{c.score}}% | ${{c.exp}}yr | ${{c.edu}} | ${{c.status}}`).join('\\n');
  }}

  // ── skills overview ──
  if(/(skill|tech|stack|tool)/.test(t)&&VCANDS.length)
    return `**Skill overview:**\\n`+VCANDS.slice(0,5).map(c=>`• ${{c.name}}: ${{c.matched.join(', ')||'none detected'}}`).join('\\n');

  // ── experience questions ──
  if(/(experience|years|senior|junior)/.test(t)&&VCANDS.length)
    return `**Experience overview:**\\n`+VCANDS.slice(0,8).map(c=>`• ${{c.name}}: ${{c.exp}} years`).join('\\n');

  // ── education questions ──
  if(/(education|degree|qualif|university|college)/.test(t)&&VCANDS.length)
    return `**Education overview:**\\n`+VCANDS.slice(0,8).map(c=>`• ${{c.name}}: ${{c.edu}}`).join('\\n');

  // ── company knowledge ──
  const COMPANIES = {{
    google:     {{skills:['Python','Go','Java','C++','ML','Kubernetes','TensorFlow','GCP'],roles:['SWE','ML Engineer','Data Scientist','PM','UX'],process:'OA → Phone screens (2–3) → Virtual onsite (5 rounds: coding, system design, behavioural, Googleyness) → HC → Offer',tips:'Focus on LeetCode, system design at scale, and the Googleyness behavioural questions.',salary:'₹25–60 LPA'}},
    amazon:     {{skills:['Java','Python','AWS','SQL','Distributed Systems','C++'],roles:['SDE I/II/III','Cloud Architect','Data Engineer','PM','TPM'],process:'OA (coding+work style) → Phone screen → Loop (4–6 rounds, each interviewer owns 2 Leadership Principles)',tips:'Master all 16 Leadership Principles. Every answer must use the STAR method with LP alignment.',salary:'₹20–55 LPA'}},
    microsoft:  {{skills:['C#','Python','Azure','TypeScript','ML','Kotlin'],roles:['SWE','PM','Data Scientist','DevOps','UX'],process:'Recruiter screen → Technical phone screen → Onsite (4–5 rounds: coding, design, culture fit)',tips:'Collaborative culture. Demonstrate growth mindset. Design questions favour Azure/cloud patterns.',salary:'₹22–50 LPA'}},
    meta:       {{skills:['Python','C++','React','PyTorch','SQL','Hack','GraphQL'],roles:['SWE','ML Engineer','Research Scientist','PM','Data Engineer'],process:'Recruiter call → 2 technical phone screens → Onsite (coding ×2, system design, behavioural)',tips:'Speed matters — LeetCode hard. System design for billion-user scale. Move Fast culture.',salary:'₹30–70 LPA'}},
    apple:      {{skills:['Swift','Objective-C','Python','C++','ML','CoreML','Metal'],roles:['iOS/macOS Dev','ML Engineer','Hardware Eng','UX Designer','Systems Eng'],process:'Recruiter call → Technical screens → Onsite (6–8 role-specific rounds, very deep domain questions)',tips:'Extreme attention to polish and detail. They test deep OS/hardware knowledge. Secrecy culture.',salary:'₹28–65 LPA'}},
    tcs:        {{skills:['Java','Python','SQL','Spring Boot','AWS','Testing','Agile'],roles:['System Engineer','Technology Analyst','Senior Dev','Business Analyst'],process:'TCS NQT (aptitude+verbal+coding) → Technical interview → Managerial → HR',tips:'Prepare for NQT exam. Strong CS fundamentals, DBMS, OS. InfyTQ certification helps.',salary:'₹3.5–8 LPA'}},
    infosys:    {{skills:['Java','Python','SQL','AWS','Spring Boot','DevOps'],roles:['System Engineer','Tech Analyst','Consultant','Cloud Dev'],process:'Online test (quant+verbal+coding) → Technical interview → HR',tips:'InfyTQ certification is a major plus. Clean code and communication matter.',salary:'₹3.6–9 LPA'}},
    wipro:      {{skills:['Java','Python','SQL','Cloud','DevOps','Testing'],roles:['Project Engineer','Tech Lead','Data Analyst','Cloud Consultant'],process:'Aptitude test → Technical MCQ → Coding → Interview',tips:'WILP program is a key pathway. Strong English communication is important.',salary:'₹3.5–8 LPA'}},
    zoho:       {{skills:['Java','C','Python','SQL','JavaScript','React'],roles:['Software Engineer','Product Dev','Tech Support','UI Engineer'],process:'Written test (programming+aptitude) → Technical rounds (2–3) → HR',tips:'No bias toward college tier — pure problem-solving. Self-trained culture, no micro-management.',salary:'₹5–15 LPA'}},
    freshworks: {{skills:['Ruby','Go','Python','React','PostgreSQL','Redis'],roles:['SWE','Customer Success','Data Engineer','Growth PM'],process:'Recruiter call → HackerRank OA → Technical interviews (2) → Bar-raiser round → Offer',tips:'Product + engineering excellence. Chennai-founded global SaaS. Strong ownership culture.',salary:'₹8–25 LPA'}},
  }};
  const coKeys = Object.keys(COMPANIES);
  const matchedCo = coKeys.find(k=>t.includes(k));
  if(matchedCo) {{
    const co = COMPANIES[matchedCo];
    const name = matchedCo.charAt(0).toUpperCase()+matchedCo.slice(1);
    if(/(skill|tech|stack|require|need|languag)/.test(t))
      return `**${{name}} — Required Skills:**\\n${{co.skills.map(s=>`• ${{s}}`).join('\\n')}}\\n\\n💡 *${{co.tips}}*`;
    if(/(role|position|job|hire for|recruit for)/.test(t))
      return `**${{name}} — Common Roles:**\\n${{co.roles.map(r=>`• ${{r}}`).join('\\n')}}\\n\\n💰 Salary range: ${{co.salary}}`;
    if(/(process|interview|recruit|apply|how to get|how to join|step)/.test(t))
      return `**${{name}} — Recruitment Process:**\\n${{co.process}}\\n\\n💡 **Tip:** ${{co.tips}}`;
    if(/(salary|pay|package|ctc|lpa)/.test(t))
      return `**${{name}} — Salary Range:** ${{co.salary}}\\n\\n*Varies by role, level, and location.*`;
    // general company question
    return `**${{name}}**\\n\\n📌 **Skills:** ${{co.skills.slice(0,5).join(', ')}}\\n👔 **Roles:** ${{co.roles.join(', ')}}\\n💰 **Salary:** ${{co.salary}}\\n\\n📋 **Process:** ${{co.process}}\\n\\n💡 **Tip:** ${{co.tips}}`;
  }}

  // ── list all companies ──
  if(/(which compan|all compan|list compan|top compan|what compan)/.test(t))
    return `**Top Companies in our database:**\\n${{coKeys.map(k=>{{const c=COMPANIES[k]; const n=k.charAt(0).toUpperCase()+k.slice(1); return `• **${{n}}** — ${{c.roles[0]}}, ${{c.roles[1]}} | Skills: ${{c.skills.slice(0,3).join(', ')}} | ${{c.salary}}`;}}).join('\\n')}}\\n\\nAsk me about any specific company for details!`;

  // ── platform navigation ──
  if(/(admin|job post|manage job|create job|post job)/.test(t))
    return `The **Admin Dashboard** (sidebar → 🛡️ Admin Dashboard) lets you:\\n• Create and manage job postings\\n• View all applications\\n• See hiring analytics and charts\\n• Browse top companies with skill requirements\\n\\nLogin with: **admin / admin123**`;

  if(/(candidate portal|apply|browse job|my application|track.*application)/.test(t))
    return `The **Candidate Portal** (sidebar → 👤 Candidate Portal) lets candidates:\\n• Register/login\\n• Browse open job postings\\n• Submit applications with a cover letter & resume\\n• Track application status\\n• View profile strength`;

  if(/(recruitment dashboard|pipeline|funnel|kpi|metric|hiring stage)/.test(t))
    return `The **Recruitment Dashboard** (sidebar → 📊 Recruitment Dashboard) shows:\\n• KPIs: total screened, shortlisted, rejected, job postings\\n• Candidate pipeline (Shortlisted / Review / Rejected columns)\\n• Score & skills analytics (scatter, pie, radar charts)\\n• Hiring funnel (Applied → Screening → Interview → Offer → Hired)\\n• Time-to-hire & cost-per-hire estimates\\n• Full exportable candidate summary table`;


  if(/(upload|start|begin|how.do.i|what.do.i|getting started)/.test(t))
    return `**To get started:**\\n1. Go to **Screen Candidates** in the sidebar\\n2. Paste a job description\\n3. Upload PDF or DOCX resumes\\n4. Click "Screen All Candidates"\\n5. Come back here to ask me about the results!`;

  // ── kanban ──
  if(/(kanban|board|shortlist|move|reject|pipeline)/.test(t))
    return `The **Kanban Board** tab lets you drag candidates between Shortlisted ✅, Under Review 🔍, and Rejected ❌. Candidates are auto-assigned based on their score vs the shortlist cutoff.`;

  // ── export ──
  if(/(export|download|report|csv|excel|json)/.test(t))
    return `You can export results from the **Export** tab:\\n• **JSON** — full structured data\\n• **CSV** — spreadsheet summary\\n• **HTML Report** — printable PDF-style report\\n\\nOr ask me a question and click **Save PDF** on my reply!`;

  // ── job description writing tips ──
  if(/(job description|jd|write.*posting|posting tips)/.test(t))
    return `**Tips for a strong job description:**\\n• List 5-8 *must-have* skills clearly (improves skill-match scoring)\\n• Specify required years of experience\\n• State the minimum education level\\n• Avoid vague buzzwords — be specific about tools & technologies\\n• Mention nice-to-have / bonus skills separately\\n\\nA clear JD helps the AI match candidates more accurately.`;

  // ── resume tips ──
  if(/(resume tips|cv tips|improve.*resume|write.*resume)/.test(t))
    return `**Resume tips for candidates:**\\n• Use clear section headers (Experience, Education, Skills, Projects)\\n• List specific tools/technologies by name\\n• Quantify achievements (e.g. "improved performance by 30%")\\n• Keep formatting simple — avoid tables/images that confuse parsers\\n• Include certifications and project links`;

  // ── interview questions ──
  if(/(interview question|ask.*candidate|what.*ask)/.test(t)) {{
    if(VCANDS.length) {{
      const c=VCANDS[0];
      return `**Suggested interview questions for ${{c.name}}:**\\n• Walk me through a project involving ${{c.matched[0]||'your core skills'}}.\\n• How would you approach learning ${{c.missing[0]||'a new required skill'}} quickly?\\n• Describe a challenge from your ${{c.exp}}-year experience and how you solved it.\\n• How does your background align with this role's requirements?`;
    }}
    return `Some general strong interview questions:\\n• Tell me about a project you're proud of and your specific role.\\n• How do you stay current with new tools/technologies?\\n• Describe a time you had to learn something quickly under pressure.\\n• How do you prioritize tasks when working on multiple projects?`;
  }}

  // ── thanks ──
  if(/(thank|great|nice|good job|awesome|perfect|cool)/.test(t))
    return `You're welcome! Let me know if you need anything else. 🎯`;

  // ── goodbye ──
  if(/(bye|goodbye|close|exit|quit|see you)/.test(t))
    {{ setTimeout(vtoggle,1800); return `Goodbye! Good luck with your hiring! 🚀`; }}

  // ── no rule matched ──
  return null;
}}

/* ═══ GENERIC FALLBACK (when wiki lookup also fails) ═══ */
function vfallback(txt) {{
  return VCANDS.length
    ? `I have data on ${{VCANDS.length}} screened candidates. Try asking:\\n• "Who's the best candidate?"\\n• "Compare the top two"\\n• "What skills are missing?"\\n• "Tell me about [candidate name]"\\n• "Who should I interview?"\\n\\nI can also try answering general questions — ask me "what is X" or "who is X".`
    : `I'm Recruit AI. I can help with:\\n• How AI screening & scoring works\\n• Writing job descriptions / resume tips\\n• Interview question ideas\\n• Using the Kanban board & exports\\n\\nI can also try general knowledge questions — ask me "what is X" or "who is X". Or screen some candidates first!`;
}}

/* ═══ FREE LLM (Pollinations.ai text API — no key, no signup) ═══ */
async function vfreeLLM(fullQuestion) {{
  const systemCtx = VCTX;
  const history = vHist.slice(-6).map(m=>({{role:m.role, content:m.content}}));
  const messages = [
    {{role:'system', content: systemCtx + '\\n\\nAnswer the user clearly and accurately. Keep responses concise (under 200 words) unless asked for detail.'}},
    ...history
  ];

  const res = await fetch('https://text.pollinations.ai/openai', {{
    method:'POST',
    headers:{{'Content-Type':'application/json'}},
    body: JSON.stringify({{
      model: 'openai',
      messages: messages,
      seed: Math.floor(Math.random()*100000)
    }})
  }});
  if(!res.ok) throw new Error('Free LLM error: '+res.status);
  const data = await res.json();
  let out = data?.choices?.[0]?.message?.content || data?.choices?.[0]?.text || (typeof data==='string'?data:'');
  out = (out||'').trim();
  if(!out) throw new Error('Empty response from free LLM');
  return out;
}}

/* ═══ FREE GENERAL-KNOWLEDGE LOOKUP (Wikipedia REST API, no key needed) ═══ */
async function vwiki(userText) {{
  // Extract a search topic from the question
  let topic = userText
    .replace(/^(what|who|where|when|why|how|is|are|was|were|do|does|did|can|could|tell me about|explain|define|describe)\\b/gi,'')
    .replace(/\\?/g,'')
    .replace(/\\b(is|are|was|were|the|a|an|of|in|on|for|to|me|about)\\b/gi,' ')
    .trim();
  if(!topic || topic.length<2) throw new Error('No topic extracted');

  // 1. Search for the best-matching page title
  const searchRes = await fetch('https://en.wikipedia.org/w/api.php?action=query&list=search&format=json&origin=*&srlimit=1&srsearch=' + encodeURIComponent(topic));
  if(!searchRes.ok) throw new Error('Wikipedia search failed');
  const searchData = await searchRes.json();
  const hit = searchData?.query?.search?.[0];
  if(!hit) throw new Error('No Wikipedia results');

  // 2. Fetch a clean summary for that page
  const sumRes = await fetch('https://en.wikipedia.org/api/rest_v1/page/summary/' + encodeURIComponent(hit.title));
  if(!sumRes.ok) throw new Error('Wikipedia summary failed');
  const sumData = await sumRes.json();
  const extract = sumData?.extract;
  if(!extract) throw new Error('No summary text');

  return `**${{sumData.title}}**\\n\\n${{extract}}\\n\\n*(Source: Wikipedia)*`;
}}

/* ═══ CLEAR ═══ */
function vclr() {{
  msgs().innerHTML=''; vHist=[]; vPdfText='';
  document.getElementById('vpdfname').textContent='No file chosen';
  if(synth) synth.cancel();
  vmsg('Chat cleared. How can I help?','bot');
}}

/* ═══ AUTO HIDE BADGE ═══ */
setTimeout(()=>{{
  const b=document.getElementById('vbadge');
  if(b&&!vDone){{ b.style.transition='opacity 1s'; b.style.opacity='0';
    setTimeout(()=>{{if(b)b.style.display='none';}},1000); }}
}},6000);

/* ═══ KEYBOARD ═══ */
document.addEventListener('keydown',(e)=>{{ if(e.key==='Escape'&&vOpen) vtoggle(); }});

/* ═══ INIT ═══ */
vsetmode('text'); vsetout('text');
</script>"""

    # Inject via components.html which runs inside a Streamlit iframe.
    # We escape upward to window.parent (the real Streamlit page) and
    # append the FAB + panel directly to its document.body so that
    # position:fixed works relative to the actual browser viewport.
    import json as _json
    html_json = _json.dumps(html)   # safely escape all quotes/newlines/backticks
    html_json = html_json.replace("</script", "<\\/script")

    injector = """
<script>
(function(){
  var RAW = """ + html_json + """;
  function doInject(doc) {
    if (doc.getElementById('vfab')) return;
    // Inject PDF.js into parent page
    if (!doc.defaultView.pdfjsLib) {
      var ps = doc.createElement('script');
      ps.src = 'https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.11.174/pdf.min.js';
      ps.onload = function () {
        doc.defaultView.pdfjsLib.GlobalWorkerOptions.workerSrc =
          'https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.11.174/pdf.worker.min.js';
      };
      doc.head.appendChild(ps);
    }
    // Create container, set HTML, then re-execute scripts
    var host = doc.createElement('div');
    host.id  = 'vfab-host';
    host.innerHTML = RAW;
    doc.body.appendChild(host);
    host.querySelectorAll('style').forEach(function (el) {
      doc.head.appendChild(el.cloneNode(true));
    });
    host.querySelectorAll('script').forEach(function (old) {
      var s = doc.createElement('script');
      s.textContent = old.textContent;
      doc.body.appendChild(s);
      old.remove();
    });
  }
  try {
    var target = (window.parent && window.parent !== window)
                 ? window.parent.document : document;
    // touch it to force the cross-origin check to throw if it will
    target.body;
    doInject(target);
    console.log('[RecruitAI] injected into parent document');
  } catch(e) {
    console.warn('[RecruitAI] parent injection failed, using iframe', e);
    doInject(document);
  }
})();
</script>"""
    components.html(injector, height=80, scrolling=False)

# ═══════════════════════════════════════════════
#  ONBOARDING TOUR  (driver.js — free CDN)
# ═══════════════════════════════════════════════
def render_tour():
    if not st.session_state.get("show_tour", True):
        return
    tour_html = """
<script src="https://cdnjs.cloudflare.com/ajax/libs/driver.js/1.3.1/driver.js.umd.min.js"></script>
<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/driver.js/1.3.1/driver.css">
<script>
window.addEventListener('load', function() {
  setTimeout(function() {
    try {
      if (typeof driver === 'undefined' && typeof window.driver === 'undefined') return;
      const d = window.driver?.js?.driver || driver;
      if (!d) return;
      const driverObj = d({
        showProgress: true, animate: true,
        steps: [
          {element:'[data-testid="stSidebar"]', popover:{title:'Settings Panel',description:'Adjust skill threshold, shortlist cutoff, theme, language, and API key here.',side:'right'}},
          {element:'textarea', popover:{title:'Job Description',description:'Paste the complete job description here. The more detail, the better the AI matching.',side:'bottom'}},
          {element:'[data-testid="stFileUploader"]', popover:{title:'Upload Resumes',description:'Upload one or many PDF or DOCX resumes. All are processed simultaneously.',side:'bottom'}},
          {element:'[data-testid="stButton"]', popover:{title:'Screen Candidates',description:'Click here to start the AI screening pipeline. Results appear below.',side:'top'}},
        ]
      });
      driverObj.drive();
    } catch(e) { console.log('Tour error:', e); }
  }, 2000);
});
</script>"""
    components.html(tour_html, height=0)
    st.session_state.show_tour = False

# ═══════════════════════════════════════════════
#  THEME CSS (dynamic, based on session state)
# ═══════════════════════════════════════════════
_theme = st.session_state.get("theme", "dark")

if _theme == "light":
    _bg_main       = "#f5f5f5"
    _bg_card       = "#ffffff"
    _bg_sidebar    = "#eaeaf5"
    _bg_input      = "#f0f0fa"
    _border        = "#d0d0e8"
    _text_primary  = "#1a1a2e"
    _text_secondary= "#555577"
    _text_label    = "#444466"
    _hr            = "#d0d0e8"
    _metric_bg     = "#ffffff"
    _expander_bg   = "#ffffff"
    _kcard_bg      = "#ffffff"
    _kcol_bg       = "#f0f0fa"
    _step_bg       = "#ffffff"
elif _theme == "auto":
    _bg_main       = "transparent"
    _bg_card       = "var(--background-color, #1a1a2e)"
    _bg_sidebar    = "var(--secondary-background-color, #12122a)"
    _bg_input      = "var(--secondary-background-color, #141428)"
    _border        = "var(--border-color, #2a2a3d)"
    _text_primary  = "var(--text-color, #e8e8f0)"
    _text_secondary= "var(--text-color, #9090b8)"
    _text_label    = "var(--text-color, #9090b8)"
    _hr            = "#2a2a3d"
    _metric_bg     = "#1e1e30"
    _expander_bg   = "#1a1a2e"
    _kcard_bg      = "#1a1a2e"
    _kcol_bg       = "#12122a"
    _step_bg       = "#1a1a2e"
else:  # dark (default)
    _bg_main       = "#0a0a1e"
    _bg_card       = "#1a1a2e"
    _bg_sidebar    = "#12122a"
    _bg_input      = "#141428"
    _border        = "#2a2a3d"
    _text_primary  = "#e8e8f0"
    _text_secondary= "#9090b8"
    _text_label    = "#9090b8"
    _hr            = "#2a2a3d"
    _metric_bg     = "#1e1e30"
    _expander_bg   = "#1a1a2e"
    _kcard_bg      = "#1a1a2e"
    _kcol_bg       = "#12122a"
    _step_bg       = "#1a1a2e"

st.markdown(f"""
<style>
:root {{
  --rs-bg-main: {_bg_main};
  --rs-bg-card: {_bg_card};
  --rs-bg-sidebar: {_bg_sidebar};
  --rs-bg-input: {_bg_input};
  --rs-border: {_border};
  --rs-text: {_text_primary};
  --rs-text-muted: {_text_secondary};
  --rs-hr: {_hr};
}}
.stApp {{ background-color: {_bg_main} !important; }}
[data-testid="stSidebar"] {{ background: {_bg_sidebar} !important; border-right: 1px solid {_border} !important; }}
[data-testid="stSidebar"] label {{ color: {_text_label} !important; font-size:12px !important; }}
[data-testid="stMetric"] {{ background: {_metric_bg} !important; border: 1px solid {_border} !important; border-radius:12px; padding:14px 16px; }}
[data-testid="stExpander"] {{ background: {_expander_bg} !important; border: 1px solid {_border} !important; border-radius:12px; margin-bottom:10px; }}
.fcard {{ background: {_bg_card} !important; border: 1px solid {_border} !important; }}
.fcard-title {{ color: {_text_primary} !important; }}
.fcard-desc {{ color: {_text_secondary} !important; }}
.step-card {{ background: {_step_bg} !important; border: 1px solid {_border} !important; }}
.step-body h4 {{ color: {_text_primary} !important; }}
.step-body p {{ color: {_text_secondary} !important; }}
.kcard {{ background: {_kcard_bg} !important; border: 1px solid {_border} !important; }}
.kcol {{ background: {_kcol_bg} !important; border: 1px solid {_border} !important; }}
.kcol-title {{ border-bottom: 1px solid {_border} !important; }}
.pc {{ background: {_bg_card} !important; border: 1px solid {_border} !important; }}
.sc2 {{ background: {_bg_card} !important; border: 1px solid {_border} !important; }}
hr {{ border-color: {_hr} !important; }}
</style>
""", unsafe_allow_html=True)

# ═══════════════════════════════════════════════
#  MAIN CSS
# ═══════════════════════════════════════════════
st.markdown("""
<style>
html,body,[class*="css"]{font-family:'Segoe UI',sans-serif}
.main .block-container{padding-top:1.2rem;padding-bottom:6rem;max-width:1200px}
[data-testid="stMetric"]{background:#1e1e30;border:1px solid #2e2e45;border-radius:12px;padding:14px 16px}
[data-testid="stMetricValue"]{font-size:26px!important;font-weight:700!important}
[data-testid="stMetricLabel"]{color:#9090b8!important}
.stButton>button{background:linear-gradient(135deg,#6c63ff,#8b5cf6)!important;color:#fff!important;border:none!important;border-radius:10px!important;font-weight:600!important;transition:opacity .2s!important}
.stButton>button:hover{opacity:.88!important}
[data-testid="stExpander"]{background:#1a1a2e;border:1px solid #2a2a3d;border-radius:12px;margin-bottom:10px}
[data-testid="stExpander"]:hover{border-color:#6c63ff!important}
.stTabs [data-baseweb="tab"]{font-size:13px;color:#8888aa}
.stTabs [aria-selected="true"]{color:#a78bfa!important;border-bottom-color:#6c63ff!important}
.cm{display:inline-block;background:#00d4aa14;color:#00d4aa;border:1px solid #00d4aa44;padding:3px 10px;border-radius:20px;font-size:11px;margin:3px}
.cx{display:inline-block;background:#ff6b6b14;color:#ff6b6b;border:1px solid #ff6b6b44;padding:3px 10px;border-radius:20px;font-size:11px;margin:3px}
.cb{display:inline-block;background:#6c63ff14;color:#a78bfa;border:1px solid #6c63ff44;padding:3px 10px;border-radius:20px;font-size:11px;margin:3px}
.cp{display:inline-block;background:#f59e0b14;color:#f59e0b;border:1px solid #f59e0b44;padding:3px 10px;border-radius:20px;font-size:11px;margin:3px}
.cc{display:inline-block;background:#ec489914;color:#ec4899;border:1px solid #ec489944;padding:3px 10px;border-radius:20px;font-size:11px;margin:3px}
.fb{background:#6c63ff10;border:1px solid #6c63ff44;border-radius:10px;padding:14px 16px;font-size:13px;color:#c4c0ff;line-height:1.7;margin-top:8px}
.sh{font-size:11px;color:#8888aa;letter-spacing:.08em;text-transform:uppercase;margin-bottom:7px;margin-top:4px}
.stProgress>div>div{background:linear-gradient(90deg,#6c63ff,#a78bfa)!important;border-radius:4px!important}
[data-testid="stSidebar"]{background:#12122a;border-right:1px solid #2a2a3d}
[data-testid="stSidebar"] label{color:#9090b8!important;font-size:12px!important}
hr{border-color:#2a2a3d!important}
.kcard{background:#1a1a2e;border:1px solid #2a2a3d;border-radius:10px;padding:12px;margin-bottom:8px;cursor:grab}
.kcard:hover{border-color:#6c63ff}
.kcol{background:#12122a;border:1px solid #2a2a3d;border-radius:12px;padding:14px;min-height:120px}
.kcol-title{font-size:12px;font-weight:500;margin-bottom:10px;padding-bottom:6px;border-bottom:1px solid #2a2a3d}
.hero{text-align:center;padding:48px 20px 32px}
.hero h1{font-size:36px;font-weight:700;background:linear-gradient(90deg,#6c63ff,#a78bfa);-webkit-background-clip:text;-webkit-text-fill-color:transparent}
.hero p{font-size:16px;color:#9090b8;margin-top:8px}
.feature-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:14px;padding:20px 0}
.fcard{background:#1a1a2e;border:1px solid #2a2a3d;border-radius:12px;padding:18px;text-align:center}
.fcard:hover{border-color:#6c63ff;transform:translateY(-2px);transition:all .2s}
.fcard-icon{font-size:28px;margin-bottom:8px}
.fcard-title{font-size:13px;font-weight:500;color:#e8e8f0;margin-bottom:4px}
.fcard-desc{font-size:11px;color:#8888aa;line-height:1.5}
.step-card{background:#1a1a2e;border:1px solid #2a2a3d;border-radius:12px;padding:16px;display:flex;gap:14px;align-items:flex-start;margin-bottom:10px}
.step-num{width:32px;height:32px;border-radius:50%;background:linear-gradient(135deg,#6c63ff,#8b5cf6);color:#fff;display:flex;align-items:center;justify-content:center;font-weight:700;font-size:14px;flex-shrink:0}
.step-body h4{margin:0 0 4px;font-size:13px;font-weight:500;color:#e8e8f0}
.step-body p{margin:0;font-size:12px;color:#8888aa;line-height:1.5}
.sc2{text-align:center;padding:20px;background:#1a1a2e;border-radius:12px;border:1px solid #2a2a3d}
.pc{background:#1a1a2e;border:1px solid #2a2a3d;border-radius:10px;padding:14px;margin-bottom:10px}
.pc:hover{border-color:#6c63ff}
</style>
""", unsafe_allow_html=True)

# ═══════════════════════════════════════════════
#  SIDEBAR
# ═══════════════════════════════════════════════
with st.sidebar:
    st.markdown(f"## 🧠 {L['app_title']}")
    st.caption("BERT · XGBoost · SHAP · Claude · 🎙️ Voice")
    st.divider()

    st.markdown(f"**{L['theme_label']}**")
    tc1,tc2,tc3=st.columns(3)
    if tc1.button("☀️",use_container_width=True,key="tl"): st.session_state.theme="light"
    if tc2.button("🌙",use_container_width=True,key="td"): st.session_state.theme="dark"
    if tc3.button("⚙️",use_container_width=True,key="ta"): st.session_state.theme="auto"
    st.caption({"light":"☀️ Light","dark":"🌙 Dark","auto":"⚙️ Auto"}[st.session_state.theme])
    st.divider()

    st.markdown(f"**{L['lang_label']}**")
    lang_sel=st.selectbox("",["English","தமிழ் (Tamil)","हिंदी (Hindi)"],
                          label_visibility="collapsed",key="lang_sel")
    new_code={"English":"en","தமிழ் (Tamil)":"ta","हिंदी (Hindi)":"hi"}[lang_sel]
    if new_code!=st.session_state.lang_code:
        st.session_state.lang_code=new_code
        L=load_lang(new_code)
        st.rerun()
    st.divider()

    st.markdown(f"**⚙️ Settings**")
    skill_threshold=st.slider(L["skill_threshold"],0.50,0.95,0.72,0.05)
    shortlist_score=st.slider(L["shortlist_cutoff"],30,85,55,5)
    use_llm=st.toggle(L["ai_feedback"],value=True)
    show_shap=st.toggle(L["shap_toggle"],value=True)
    show_proj=st.toggle(L["projects_toggle"],value=True)
    st.divider()

    st.markdown(f"**🔑 {L['api_key_label']}**")
    api_in=st.text_input("",type="password",placeholder="sk-ant-api03-...",
                         label_visibility="collapsed")
    if api_in and "REPLACE" not in api_in:
        os.environ["ANTHROPIC_API_KEY"]=api_in
        st.success("✅ Key saved")
    st.caption("Free key: console.anthropic.com")
    st.divider()

    nav=st.radio("Navigation",[
        "🏠 Home",
        "🎯 Screen Candidates",
        "🛡️ Admin Dashboard",
        "👤 Candidate Portal",
        "📊 Recruitment Dashboard",
        "📋 Session History"
    ], label_visibility="collapsed")
    if "Screen"      in nav: st.session_state.page="screen"
    elif "Admin"     in nav: st.session_state.page="admin"
    elif "Candidate" in nav: st.session_state.page="candidate"
    elif "Recruitment" in nav: st.session_state.page="recruitment"
    elif "History"   in nav: st.session_state.page="history"
    else:                    st.session_state.page="home"

    st.divider()
    if st.button("🔄 Restart Tour"):
        st.session_state.show_tour=True

# ═══════════════════════════════════════════════
#  PAGE: HOME (Landing Page)
# ═══════════════════════════════════════════════
if st.session_state.page=="home":
    render_tour()
    st.markdown(f"""
<div class="hero">
  <div style="font-size:56px;margin-bottom:12px">🧠</div>
  <h1>{L['app_title']}</h1>
  <p>{L['app_subtitle']}</p>
</div>""", unsafe_allow_html=True)

    st.markdown('<div class="feature-grid">', unsafe_allow_html=True)
    features=[
        ("🔍","BERT Semantic Matching","Understands meaning, not just keywords. ML = Machine Learning."),
        ("📊","Smart Ranking","XGBoost model scores candidates on 5 weighted factors."),
        ("🎯","Skill Gap Analysis","Shows exactly what each candidate is missing from the JD."),
        ("📈","Comparison Charts","Radar chart, heatmap, bar chart — visual candidate comparison."),
        ("🌐","Multi-language","Switch between English, Tamil, and Hindi."),
        ("📋","Kanban Board","Drag candidates between Shortlisted, Review, Rejected."),
        ("💾","Session History","Save and reload past screening runs anytime."),
        ("🤖","Voice AI Assistant","Ask questions by voice, get spoken answers instantly."),
    ]
    cols=st.columns(4)
    for i,(icon,title,desc) in enumerate(features):
        with cols[i%4]:
            st.markdown(f"""
<div class="fcard">
  <div class="fcard-icon">{icon}</div>
  <div class="fcard-title">{title}</div>
  <div class="fcard-desc">{desc}</div>
</div>""",unsafe_allow_html=True)
    st.markdown('</div>',unsafe_allow_html=True)

    st.divider()
    st.markdown("### How it works")
    steps=[
        ("1","Upload resumes + job description","Select PDF or DOCX files and paste the job description in the Screen tab."),
        ("2","AI extracts everything","BERT reads resumes deeply — skills from all sections, projects, work history, education, certifications."),
        ("3","Semantic matching","BERT embeddings compare resume meaning to JD meaning. 'ML' matches 'Machine Learning' automatically."),
        ("4","Scoring & ranking","Each candidate gets a score: skill match (35%) + BERT similarity (25%) + experience (20%) + education (10%) + bonus (10%)."),
        ("5","Analyse results","Use the comparison charts, heatmap, kanban board, and voice assistant to make your hiring decision."),
    ]
    for num,title,desc in steps:
        st.markdown(f"""
<div class="step-card">
  <div class="step-num">{num}</div>
  <div class="step-body"><h4>{title}</h4><p>{desc}</p></div>
</div>""",unsafe_allow_html=True)

    st.divider()
    st.markdown("#### Ready to start?")
    if st.button("🎯 Go to Screen Candidates →", use_container_width=True):
        st.session_state.page="screen"
        st.rerun()

# ═══════════════════════════════════════════════
#  PAGE: SCREEN CANDIDATES
# ═══════════════════════════════════════════════
elif st.session_state.page=="screen":
    st.markdown(f"# 🧠 {L['app_title']}")
    st.markdown(f"*{L['app_subtitle']}*")
    st.divider()

    col_jd,col_up=st.columns([1,1],gap="large")
    with col_jd:
        st.markdown(f"### 📋 {L['jd_label']}")
        jd_text=st.text_area("",height=200,placeholder=L["jd_placeholder"],label_visibility="collapsed")
    with col_up:
        st.markdown(f"### 📄 {L['upload_label']}")
        uploaded=st.file_uploader("",type=["pdf","docx"],accept_multiple_files=True,label_visibility="collapsed")
        if uploaded:
            st.success(f"✅ {len(uploaded)} file(s) ready — {L['upload_hint']}")
            for f in uploaded: st.caption(f"📎 {f.name} ({round(f.size/1024,1)} KB)")

    # Search & Filter panel
    with st.expander("🔍 Search & Filter (applies after screening)", expanded=False):
        f1,f2,f3=st.columns(3)
        filter_min=f1.slider("Min score",0,100,0,5,key="fmin")
        filter_exp=f2.slider("Min experience (yr)",0,20,0,1,key="fexp")
        filter_edu=f3.selectbox("Education",["Any","Bachelors","Masters","PhD"],key="fedu")
        filter_skill=st.text_input("Must have skill (leave blank for all)",key="fskill",placeholder="e.g. Python")

    st.divider()
    run_btn=st.button(f"🚀 {L['screen_btn']}", use_container_width=True)

    if run_btn:
        if not jd_text.strip(): st.error("❌ Please paste a job description."); st.stop()
        if not uploaded: st.error("❌ Please upload at least one resume."); st.stop()

        with st.spinner("Analysing job description..."):
            jd_skills=extract_jd_skills(jd_text)
            min_exp=extract_req_exp(jd_text)
            seniority=extract_seniority(jd_text)

        if jd_skills:
            with st.expander(f"📌 {len(jd_skills)} skills in JD",expanded=False):
                st.markdown("".join(f'<span class="cm">{s}</span>' for s in jd_skills),unsafe_allow_html=True)

        candidates=[]
        total=len(uploaded)*5
        prog=st.progress(0,"Starting...")
        status_box=st.empty()
        step_box=st.empty()

        for i,file in enumerate(uploaded):
            fname=Path(file.name).stem
            status_box.info(f"Processing **{fname}** ({i+1}/{len(uploaded)})...")

            # Step-by-step progress display
            steps_done=[False,False,False,False,False]
            step_labels=["📄 Parsing","🔍 NER","🧠 BERT","🎯 Matching","💬 Feedback"]

            with tempfile.NamedTemporaryFile(suffix=Path(file.name).suffix,delete=False) as tmp:
                tmp.write(file.read()); tmp_path=tmp.name

            try:
                prog.progress((i*5+1)/total,f"[{fname}] Parsing resume...")
                steps_done[0]=True
                step_html="".join(f'<span style="color:{"#00d4aa" if d else "#555570"};margin-right:12px;font-size:12px">{"✅" if d else "⏳"} {l}</span>' for d,l in zip(steps_done,step_labels))
                step_box.markdown(step_html,unsafe_allow_html=True)
                parsed=parse_resume(tmp_path)
                display_name=parsed.get("candidate_name") or fname

                prog.progress((i*5+2)/total,f"[{fname}] BERT similarity...")
                steps_done[1]=True
                step_html="".join(f'<span style="color:{"#00d4aa" if d else "#555570"};margin-right:12px;font-size:12px">{"✅" if d else "⏳"} {l}</span>' for d,l in zip(steps_done,step_labels))
                step_box.markdown(step_html,unsafe_allow_html=True)
                semantic=sem_sim(parsed["raw_text"][:1500],jd_text[:1500])

                prog.progress((i*5+3)/total,f"[{fname}] Matching skills...")
                steps_done[2]=True; steps_done[3]=True
                step_html="".join(f'<span style="color:{"#00d4aa" if d else "#555570"};margin-right:12px;font-size:12px">{"✅" if d else "⏳"} {l}</span>' for d,l in zip(steps_done,step_labels))
                step_box.markdown(step_html,unsafe_allow_html=True)
                sr=match_skills(parsed["skills"],jd_skills,threshold=skill_threshold)

                edu=parsed.get("education",{})
                cand={"name":display_name,"file":file.name,"raw_text":parsed["raw_text"],
                      "skills":parsed["skills"],"skills_by_source":parsed.get("skills_by_source",{}),
                      "experience_years":parsed["experience_years"],"education":edu,
                      "projects":parsed.get("projects",[]),"work_experience":parsed.get("work_experience",[]),
                      "certifications":parsed.get("certifications",[]),"contact":parsed.get("contact",{}),
                      "semantic_similarity":semantic,"matched_skills":sr["matched"],
                      "missing_skills":sr["missing"],"bonus_skills":sr["bonus"],
                      "skill_match_pct":sr["match_percentage"]}

                prog.progress((i*5+4)/total,f"[{fname}] SHAP analysis...")
                cand["shap_values"]=compute_shap(cand)

                prog.progress((i*5+5)/total,f"[{fname}] AI feedback...")
                steps_done[4]=True
                step_html="".join(f'<span style="color:{"#00d4aa" if d else "#555570"};margin-right:12px;font-size:12px">{"✅" if d else "⏳"} {l}</span>' for d,l in zip(steps_done,step_labels))
                step_box.markdown(step_html,unsafe_allow_html=True)
                if use_llm:
                    try: cand["feedback"]=generate_feedback(cand,jd_text)
                    except Exception as e: cand["feedback"]=f"(Error: {e})"
                else: cand["feedback"]=""

                candidates.append(cand)
            except Exception as e:
                st.warning(f"⚠️ Could not process {fname}: {e}")
            finally:
                os.unlink(tmp_path)

        prog.progress(1.0,"✅ Done!"); status_box.empty(); step_box.empty()

        if not candidates: st.error("No resumes could be processed."); st.stop()

        ranked=rank_candidates(candidates)
        st.session_state.ranked=ranked
        st.session_state.jd_saved=jd_text

        # Initialize kanban from ranked
        st.session_state.kanban={"shortlisted":[],"review":[],"rejected":[]}
        for c in ranked:
            if c["score"]>=shortlist_score: st.session_state.kanban["shortlisted"].append(c["name"])
            elif c["score"]>=40: st.session_state.kanban["review"].append(c["name"])
            else: st.session_state.kanban["rejected"].append(c["name"])

        # Auto-save session
        session_entry={"timestamp":datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
                       "jd_snippet":jd_text[:80]+"...","count":len(ranked),
                       "top":ranked[0]["name"],"top_score":ranked[0]["score"],
                       "ranked":ranked,"jd":jd_text}
        st.session_state.sessions.insert(0,session_entry)
        if len(st.session_state.sessions)>10:
            st.session_state.sessions=st.session_state.sessions[:10]

        st.success(f"✅ Saved to session history")

    # ── RESULTS ──────────────────────────────────
    ranked=st.session_state.get("ranked",[])
    jd_text_saved=st.session_state.get("jd_saved","")

    if ranked:
        # Apply filters
        filtered=ranked.copy()
        fmin=st.session_state.get("fmin",0)
        fexp=st.session_state.get("fexp",0)
        fedu=st.session_state.get("fedu","Any")
        fskill=st.session_state.get("fskill","").strip().lower()

        if fmin>0: filtered=[c for c in filtered if c["score"]>=fmin]
        if fexp>0: filtered=[c for c in filtered if c.get("experience_years",0)>=fexp]
        if fedu!="Any":
            filtered=[c for c in filtered if (c.get("education",{}).get("level","") if isinstance(c.get("education",{}),dict) else "")==fedu]
        if fskill:
            filtered=[c for c in filtered if any(fskill in s.lower() for s in c.get("skills",[]))]

        st.divider()
        st.markdown("## 📊 Screening Summary")
        shortlisted=[c for c in ranked if c["score"]>=shortlist_score]
        top=ranked[0]
        m1,m2,m3,m4,m5,m6=st.columns(6)
        m1.metric(f"🏆 {L['top_score']}",f"{top['score']:.0f}%")
        m2.metric(f"👥 {L['screened']}",len(ranked))
        m3.metric(f"✅ {L['shortlisted_count']}",len(shortlisted))
        m4.metric("❌ Rejected",len(ranked)-len(shortlisted))
        m5.metric(f"📋 {L['jd_skills']}",len(extract_jd_skills(jd_text_saved)))
        m6.metric("🎯 Filtered",len(filtered))
        st.divider()

        if len(filtered)<len(ranked):
            st.info(f"Filter active: showing {len(filtered)} of {len(ranked)} candidates")

        tabs=st.tabs([L["tab_rankings"],L["tab_compare"],L["tab_deep"],
                      L["tab_analytics"],L["tab_kanban"],L["tab_export"]])

        # ══════════════════════════════════════════
        # TAB 1 — RANKINGS
        # ══════════════════════════════════════════
        with tabs[0]:
            st.markdown("### Candidate Rankings")
            for cand in filtered:
                sc=cand["score"]; ch=scol(sc,shortlist_score); vd=verd(sc,shortlist_score)
                md=medal(cand["rank"])
                edu=cand.get("education",{}); es=edu.get("level","Other") if isinstance(edu,dict) else str(edu)

                with st.expander(f"{md}  {cand['name']}  ·  {sc:.0f}%  ·  {vd}  ·  {cand['experience_years']}yr  ·  {es}",
                                 expanded=(cand["rank"]==1)):
                    c1,c2,c3,c4,c5=st.columns(5)
                    c1.metric(L["score"],f"{sc:.0f}%")
                    c2.metric("Skill Match",f"{cand['skill_match_pct']:.0f}%")
                    c3.metric("BERT Sim",f"{cand['semantic_similarity']:.0f}%")
                    c4.metric(L["experience"],f"{cand['experience_years']} yr")
                    c5.metric(L["education"],es)
                    st.divider()

                    t1,t2,t3,t4,t5,t6=st.tabs([
                        f"🎯 {L['matched_skills']}","📁 Projects","💼 Work","📊 SHAP",
                        f"🤖 AI Feedback","📝 Notes & Questions"])

                    with t1:
                        a,b,c_=st.columns(3)
                        with a:
                            st.markdown(f'<div class="sh">{L["matched_skills"]}</div>',unsafe_allow_html=True)
                            st.markdown("".join(f'<span class="cm">{s}</span>' for s in cand.get("matched_skills",[])) or "_None_",unsafe_allow_html=True)
                        with b:
                            st.markdown(f'<div class="sh">{L["missing_skills"]}</div>',unsafe_allow_html=True)
                            st.markdown("".join(f'<span class="cx">{s}</span>' for s in cand.get("missing_skills",[])) or "_None_",unsafe_allow_html=True)
                        with c_:
                            st.markdown(f'<div class="sh">{L["bonus_skills"]}</div>',unsafe_allow_html=True)
                            st.markdown("".join(f'<span class="cb">{s}</span>' for s in cand.get("bonus_skills",[])[:12]) or "_None_",unsafe_allow_html=True)
                        st.markdown('<div class="sh" style="margin-top:14px">Skills by section</div>',unsafe_allow_html=True)
                        src_cols=st.columns(4)
                        for idx,(src,skills) in enumerate(cand.get("skills_by_source",{}).items()):
                            with src_cols[idx%4]:
                                st.caption(f"📂 {src}")
                                st.markdown("".join(f'<span class="cp">{s}</span>' for s in (skills or [])[:8]) or "<span style='color:#333;font-size:11px'>—</span>",unsafe_allow_html=True)

                    with t2:
                        projs=cand.get("projects",[])
                        if projs and show_proj:
                            pcols=st.columns(min(len(projs),2))
                            for pi,proj in enumerate(projs):
                                with pcols[pi%2]:
                                    tc="".join(f'<span class="cp">{t}</span>' for t in proj.get("tech",[]))
                                    st.markdown(f"<div class='pc'><div style='font-weight:500;font-size:13px;margin-bottom:6px'>📁 {proj.get('name','Project')}</div><div style='font-size:11px;color:#8888aa;margin-bottom:8px'>{proj.get('description','')[:130]}...</div><div>{tc}</div></div>",unsafe_allow_html=True)
                        else:
                            st.info("No projects detected or toggle disabled.")
                        certs=cand.get("certifications",[])
                        if certs:
                            st.markdown('<div class="sh">Certifications</div>',unsafe_allow_html=True)
                            for cert in certs:
                                st.markdown(f'<span class="cc">🏅 {cert}</span>',unsafe_allow_html=True)

                    with t3:
                        work=cand.get("work_experience",[])
                        if work:
                            for role in work:
                                st.markdown(f"**{role.get('title','')}**")
                                meta=[]
                                if role.get("company"): meta.append(f"🏢 {role['company']}")
                                if role.get("dates"): meta.append(role["dates"])
                                if meta: st.caption(" · ".join(meta))
                                if role.get("description"):
                                    st.markdown(
                                        f"<div style='background:#12122a;border-left:2px solid #2a2a4d;"
                                        f"padding:8px 12px;border-radius:0 6px 6px 0;font-size:11px;"
                                        f"color:#8888aa;margin-top:4px;line-height:1.6'>"
                                        f"{role['description'][:300]}</div>",
                                        unsafe_allow_html=True)
                                st.markdown("---")
                        else:
                            st.info("No work history detected.")
                        contact=cand.get("contact",{})
                        if contact:
                            st.markdown('<div class="sh">Contact</div>',unsafe_allow_html=True)
                            if contact.get("email"): st.markdown(f"📧 `{contact['email']}`")
                            if contact.get("phone"): st.markdown(f"📞 `{contact['phone']}`")
                            if contact.get("linkedin"): st.markdown(f"🔗 `{contact['linkedin']}`")
                            if contact.get("github"): st.markdown(f"💻 `{contact['github']}`")

                    with t4:
                        sv=cand.get("shap_values",[])
                        if sv and show_shap:
                            import pandas as pd
                            st.markdown('<div class="sh">Feature importance (SHAP)</div>',unsafe_allow_html=True)
                            df=pd.DataFrame(sv).sort_values("value",ascending=True)
                            st.bar_chart(df.set_index("feature")["value"])
                            for s in sv:
                                ca,cb=st.columns([3,1])
                                ca.progress(int(s["raw"])/100,text=s["feature"])
                                cb.metric("",f"{s['raw']:.0f}%")
                        else:
                            st.info("Enable SHAP in sidebar.")

                    with t5:
                        fb=cand.get("feedback","")
                        if fb:
                            st.markdown(f'<div class="fb">{fb}</div>',unsafe_allow_html=True)
                        else:
                            st.info("Enable Claude AI Feedback in sidebar.")

                    with t6:
                        # Recruiter notes
                        st.markdown('<div class="sh">Recruiter Notes</div>',unsafe_allow_html=True)
                        note_key=f"note_{cand['name']}"
                        note=st.text_area(L["notes_placeholder"],
                                          value=st.session_state.notes.get(cand["name"],""),
                                          key=note_key,height=80,label_visibility="collapsed")
                        if note!=st.session_state.notes.get(cand["name"],""):
                            st.session_state.notes[cand["name"]]=note

                        # Interview questions
                        st.markdown(f'<div class="sh" style="margin-top:12px">{L["interview_questions"]}</div>',unsafe_allow_html=True)
                        questions=gen_questions(cand.get("missing_skills",[]),cand.get("name",""))
                        for q in questions:
                            st.markdown(f"- {q}")

        # ══════════════════════════════════════════
        # TAB 2 — COMPARISON
        # ══════════════════════════════════════════
        with tabs[1]:
            import pandas as pd, plotly.graph_objects as go

            st.markdown("### Side-by-side comparison")
            rows=[]
            for c in filtered:
                edu=c.get("education",{}); es=edu.get("level","Other") if isinstance(edu,dict) else str(edu)
                rows.append({"Rank":c["rank"],"Candidate":c["name"],"Score":f"{c['score']:.0f}%",
                    "Skill Match":f"{c['skill_match_pct']:.0f}%","BERT Sim":f"{c['semantic_similarity']:.0f}%",
                    "Exp(yr)":c["experience_years"],"Education":es,
                    "Matched":len(c.get("matched_skills",[])),"Missing":len(c.get("missing_skills",[])),
                    "Projects":len(c.get("projects",[])),"Certs":len(c.get("certifications",[])),
                    "Verdict":verd(c["score"],shortlist_score)})
            st.dataframe(pd.DataFrame(rows),use_container_width=True,hide_index=True)
            st.divider()

            # Bar chart
            names=[c["name"] for c in filtered]; scores=[c["score"] for c in filtered]
            colors=[scol(s,shortlist_score) for s in scores]
            fig=go.Figure(go.Bar(x=names,y=scores,marker_color=colors,
                text=[f"{s:.0f}%" for s in scores],textposition="outside"))
            fig.update_layout(paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(0,0,0,0)",
                font_color="#e8e8f0",yaxis=dict(range=[0,115],gridcolor="#2a2a3d",title="Score"),
                xaxis=dict(gridcolor="#2a2a3d"),showlegend=False,height=360,margin=dict(t=20,b=20))
            st.plotly_chart(fig,use_container_width=True)

            # Radar chart — top 3
            if len(filtered)>=2:
                st.markdown("#### Dimension radar — top 3")
                top3=filtered[:min(3,len(filtered))]
                cats=["Skill Match","BERT Sim","Experience","Education","Projects+Certs"]
                fig2=go.Figure()
                palette=["#6c63ff","#00d4aa","#f59e0b"]
                for idx,c in enumerate(top3):
                    edu=c.get("education",{}); es=edu.get("level","Other") if isinstance(edu,dict) else str(edu)
                    ev={"PhD":100,"Masters":80,"Bachelors":60,"Diploma":40}.get(es,30)
                    pc=min((len(c.get("projects",[]))+len(c.get("certifications",[])))*10,100)
                    vals=[c["skill_match_pct"],c["semantic_similarity"],min(c["experience_years"]/10*100,100),ev,pc]
                    fig2.add_trace(go.Scatterpolar(r=vals+[vals[0]],theta=cats+[cats[0]],fill="toself",
                        name=c["name"],line_color=palette[idx],opacity=0.7))
                fig2.update_layout(polar=dict(bgcolor="rgba(0,0,0,0)",
                    radialaxis=dict(visible=True,range=[0,100],gridcolor="#2a2a3d",color="#8888aa"),
                    angularaxis=dict(gridcolor="#2a2a3d",color="#8888aa")),
                    paper_bgcolor="rgba(0,0,0,0)",font_color="#e8e8f0",
                    legend=dict(bgcolor="rgba(0,0,0,0)"),height=420,margin=dict(t=20,b=20))
                st.plotly_chart(fig2,use_container_width=True)

            # Heatmap
            jd_sk=extract_jd_skills(jd_text_saved)
            top_jd=jd_sk[:20]
            heat=[[1 if s.lower() in {x.lower() for x in c.get("matched_skills",[])} else 0 for s in top_jd] for c in filtered]
            if heat and top_jd:
                fig3=go.Figure(go.Heatmap(z=heat,x=top_jd,y=[c["name"] for c in filtered],
                    colorscale=[[0,"rgba(255,107,107,0.13)"],[1,"#00d4aa"]],showscale=False,
                    text=[[("✓" if v else "✗") for v in row] for row in heat],
                    texttemplate="%{text}",textfont={"size":12}))
                fig3.update_layout(paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(0,0,0,0)",
                    font_color="#e8e8f0",xaxis=dict(tickangle=-45,tickfont=dict(size=11)),
                    height=max(200,len(filtered)*45+80),margin=dict(t=10,b=80,l=130,r=10))
                st.plotly_chart(fig3,use_container_width=True)

            # Head-to-head comparison
            st.divider()
            st.markdown(f"### ⚔️ {L['head_to_head']}")
            if len(filtered)>=2:
                hh1,hh2=st.columns(2)
                names_list=[c["name"] for c in filtered]
                with hh1:
                    sel_a=st.selectbox("Candidate A",names_list,key="hha")
                with hh2:
                    sel_b=st.selectbox("Candidate B",[n for n in names_list if n!=sel_a],key="hhb")

                ca_=[c for c in filtered if c["name"]==sel_a]
                cb_=[c for c in filtered if c["name"]==sel_b]
                if ca_ and cb_:
                    ca,cb=ca_[0],cb_[0]
                    dims=["score","skill_match_pct","semantic_similarity","experience_years"]
                    dlabels=["Match Score","Skill Match","BERT Sim","Experience (yr)"]
                    col_a,col_b=st.columns(2)
                    with col_a:
                        st.markdown(f"#### {ca['name']}")
                        for d,dl in zip(dims,dlabels):
                            va=ca.get(d,0); vb=cb.get(d,0)
                            color="#00d4aa" if va>=vb else "#ff6b6b"
                            st.markdown(f"<div style='display:flex;justify-content:space-between;padding:6px 0;border-bottom:1px solid #2a2a3d'><span style='color:#8888aa;font-size:12px'>{dl}</span><span style='color:{color};font-weight:600'>{va:.0f}{'%' if d!='experience_years' else ' yr'}</span></div>",unsafe_allow_html=True)
                    with col_b:
                        st.markdown(f"#### {cb['name']}")
                        for d,dl in zip(dims,dlabels):
                            va=ca.get(d,0); vb=cb.get(d,0)
                            color="#00d4aa" if vb>=va else "#ff6b6b"
                            st.markdown(f"<div style='display:flex;justify-content:space-between;padding:6px 0;border-bottom:1px solid #2a2a3d'><span style='color:#8888aa;font-size:12px'>{dl}</span><span style='color:{color};font-weight:600'>{vb:.0f}{'%' if d!='experience_years' else ' yr'}</span></div>",unsafe_allow_html=True)

        # ══════════════════════════════════════════
        # TAB 3 — DEEP PROFILE
        # ══════════════════════════════════════════
        with tabs[2]:
            st.markdown("### Deep candidate profile")
            sel=st.selectbox("Select candidate",[f"#{c['rank']}  {c['name']}" for c in filtered])
            idx=int(sel.split()[0].replace("#",""))-1
            c=[x for x in filtered if x["rank"]==idx+1]
            if not c: c=[filtered[0]]
            c=c[0]
            edu=c.get("education",{}); es=edu.get("level","Other") if isinstance(edu,dict) else str(edu)
            sc=c["score"]; ch=scol(sc,shortlist_score)
            d1,d2=st.columns([1,3])
            with d1:
                st.markdown(f"<div class='sc2'><div style='font-size:46px;font-weight:700;color:{ch}'>{sc:.0f}%</div><div style='font-size:13px;color:#8888aa;margin-top:5px'>{verd(sc,shortlist_score)}</div><div style='font-size:11px;color:#44445a;margin-top:6px'>Rank #{c['rank']} of {len(filtered)}</div></div>",unsafe_allow_html=True)
            with d2:
                dc1,dc2,dc3,dc4=st.columns(4)
                dc1.metric("Skill Match",f"{c['skill_match_pct']:.0f}%")
                dc2.metric("BERT Sim",f"{c['semantic_similarity']:.0f}%")
                dc3.metric(L["experience"],f"{c['experience_years']} yr")
                dc4.metric(L["education"],es)
                if isinstance(edu,dict):
                    if edu.get("institution"): st.caption(f"🎓 {edu['institution']}")
                    if edu.get("gpa"): st.caption(f"📊 {edu['gpa']}")
                contact=c.get("contact",{})
                if contact:
                    items=[]
                    if contact.get("email"): items.append(f"📧 {contact['email']}")
                    if contact.get("linkedin"): items.append(f"🔗 {contact['linkedin']}")
                    if contact.get("github"): items.append(f"💻 {contact['github']}")
                    if items: st.caption(" · ".join(items))
            st.divider()
            st.markdown("#### 🔬 Complete skill inventory")
            all_sk=c.get("skills",[])
            if all_sk:
                mset=set(c.get("matched_skills",[]))
                st.markdown("".join(f'<span class="{"cm" if s in mset else "cb"}">{s}</span>' for s in sorted(set(all_sk))),unsafe_allow_html=True)
            else:
                st.warning("No skills extracted. Check if PDF has selectable text.")
            projs=c.get("projects",[])
            if projs and show_proj:
                st.divider(); st.markdown("#### 📁 Projects")
                pcols=st.columns(min(len(projs),2))
                for pi,proj in enumerate(projs):
                    with pcols[pi%2]:
                        tc="".join(f'<span class="cp">{t}</span>' for t in proj.get("tech",[]))
                        st.markdown(f"<div class='pc'><div style='font-weight:500;font-size:13px;margin-bottom:6px'>📁 {proj.get('name','')}</div><div style='font-size:11px;color:#8888aa;margin-bottom:8px'>{proj.get('description','')[:150]}</div><div>{tc}</div></div>",unsafe_allow_html=True)

        # ══════════════════════════════════════════
        # TAB 4 — ANALYTICS
        # ══════════════════════════════════════════
        with tabs[3]:
            import pandas as pd, plotly.express as px, plotly.graph_objects as go

            st.markdown("### Analytics dashboard")

            # Skills gap chart
            st.markdown(f"#### {L['skills_gap']}")
            jd_sk=extract_jd_skills(jd_text_saved)
            skill_missing_count={}
            for skill in jd_sk:
                count=sum(1 for c in filtered if skill in c.get("missing_skills",[]))
                if count>0: skill_missing_count[skill]=count
            if skill_missing_count:
                df_gap=pd.DataFrame(list(skill_missing_count.items()),columns=["Skill","Missing in N candidates"]).sort_values("Missing in N candidates",ascending=True)
                fig_gap=go.Figure(go.Bar(y=df_gap["Skill"],x=df_gap["Missing in N candidates"],orientation="h",marker_color="#ff6b6b"))
                fig_gap.update_layout(paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(0,0,0,0)",
                    font_color="#e8e8f0",height=max(250,len(df_gap)*30+60),
                    xaxis=dict(gridcolor="#2a2a3d",title="Candidates missing this skill"),
                    margin=dict(t=10,b=20,l=10,r=20))
                st.plotly_chart(fig_gap,use_container_width=True)
            else:
                st.info("No skill gaps detected across all candidates.")

            st.divider()

            # Score distribution
            col_dist,col_lead=st.columns(2)
            with col_dist:
                st.markdown(f"#### {L['score_distribution']}")
                scores_list=[c["score"] for c in filtered]
                fig_dist=go.Figure(go.Histogram(x=scores_list,nbinsx=10,marker_color="#6c63ff",
                    marker_line_color="#8b5cf6",marker_line_width=1))
                fig_dist.add_vline(x=shortlist_score,line_dash="dash",line_color="#00d4aa",
                    annotation_text="Shortlist cutoff")
                fig_dist.update_layout(paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(0,0,0,0)",
                    font_color="#e8e8f0",xaxis=dict(title="Score",gridcolor="#2a2a3d"),
                    yaxis=dict(title="Candidates",gridcolor="#2a2a3d"),height=280,margin=dict(t=10,b=20))
                st.plotly_chart(fig_dist,use_container_width=True)

            with col_lead:
                st.markdown(f"#### {L['leaderboard']}")
                bonus_data=[(c["name"],len(c.get("bonus_skills",[])),c.get("bonus_skills",[])[:4]) for c in filtered]
                bonus_data.sort(key=lambda x:x[1],reverse=True)
                for i,(name,cnt,skills) in enumerate(bonus_data[:5]):
                    md2=medal(i+1)
                    chips="".join(f'<span class="cb">{s}</span>' for s in skills)
                    st.markdown(f"**{md2} {name}** — {cnt} bonus skills<br>{chips}",unsafe_allow_html=True)

            st.divider()

            # Career timeline
            st.markdown(f"#### {L['career_timeline']}")
            import datetime as dt
            timeline_data=[]
            for c in filtered[:6]:
                for role in c.get("work_experience",[]):
                    if role.get("dates"):
                        years=re.findall(r"(20\d{2}|19\d{2})",role["dates"])
                        if len(years)>=2:
                            timeline_data.append({"Candidate":c["name"],"Role":role.get("title","Role")[:30],
                                "Start":f"{years[0]}-01-01","End":f"{years[1]}-12-31"})
                        elif len(years)==1:
                            timeline_data.append({"Candidate":c["name"],"Role":role.get("title","Role")[:30],
                                "Start":f"{years[0]}-01-01","End":f"{datetime.datetime.now().year}-12-31"})
            if timeline_data:
                df_tl=pd.DataFrame(timeline_data)
                fig_tl=px.timeline(df_tl,x_start="Start",x_end="End",y="Candidate",color="Candidate",text="Role")
                fig_tl.update_layout(paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(0,0,0,0)",
                    font_color="#e8e8f0",showlegend=False,height=max(200,len(set(df_tl["Candidate"]))*55+60),
                    margin=dict(t=10,b=20))
                st.plotly_chart(fig_tl,use_container_width=True)
            else:
                st.info("No date ranges detected in work history. Career timeline requires dates like '2020-2023' in the resume.")

        # ══════════════════════════════════════════
        # TAB 5 — KANBAN
        # ══════════════════════════════════════════
        with tabs[4]:
            st.markdown("### Shortlist board")
            st.caption("Move candidates between columns using the buttons below each card.")
            k=st.session_state.kanban
            ka,kb,kc=st.columns(3)
            cols_map={"shortlisted":(ka,"✅",L["shortlisted"],"#00d4aa"),"review":(kb,"🔍",L["under_review"],"#f59e0b"),"rejected":(kc,"❌",L["rejected"],"#ff6b6b")}
            for col_key,(col_widget,icon,col_label,col_color) in cols_map.items():
                with col_widget:
                    st.markdown(f"<div class='kcol'><div class='kcol-title' style='color:{col_color}'>{icon} {col_label} ({len(k[col_key])})</div>",unsafe_allow_html=True)
                    for name in k[col_key]:
                        cand_=[c for c in ranked if c["name"]==name]
                        if not cand_: continue
                        cand_=cand_[0]
                        sc=cand_["score"]; ch=scol(sc,shortlist_score)
                        st.markdown(f"<div class='kcard'><div style='font-weight:500;font-size:12px'>{name}</div><div style='font-size:11px;color:{ch}'>{sc:.0f}%</div></div>",unsafe_allow_html=True)
                        bcols=st.columns(3)
                        if col_key!="shortlisted":
                            if bcols[0].button("✅",key=f"ks_{name}",help="Shortlist"):
                                for ck in k: k[ck]=[n for n in k[ck] if n!=name]
                                k["shortlisted"].append(name); st.rerun()
                        if col_key!="review":
                            if bcols[1].button("🔍",key=f"kr_{name}",help="Review"):
                                for ck in k: k[ck]=[n for n in k[ck] if n!=name]
                                k["review"].append(name); st.rerun()
                        if col_key!="rejected":
                            if bcols[2].button("❌",key=f"kx_{name}",help="Reject"):
                                for ck in k: k[ck]=[n for n in k[ck] if n!=name]
                                k["rejected"].append(name); st.rerun()
                    st.markdown("</div>",unsafe_allow_html=True)

        # ══════════════════════════════════════════
        # TAB 6 — EXPORT
        # ══════════════════════════════════════════
        with tabs[5]:
            st.markdown("### Export results")
            export_data=[]
            for c in filtered:
                edu=c.get("education",{}); es=edu.get("level","Other") if isinstance(edu,dict) else str(edu)
                export_data.append({
                    "rank":c["rank"],"name":c["name"],"file":c.get("file",""),"score":c["score"],
                    "verdict":verd(c["score"],shortlist_score),"skill_match_pct":c["skill_match_pct"],
                    "semantic_similarity":c["semantic_similarity"],"experience_years":c["experience_years"],
                    "education":es,"matched_skills":c.get("matched_skills",[]),"missing_skills":c.get("missing_skills",[]),
                    "bonus_skills":c.get("bonus_skills",[]),"all_skills":c.get("skills",[]),
                    "projects":[p.get("name","") for p in c.get("projects",[])],"certifications":c.get("certifications",[]),
                    "contact":c.get("contact",{}),"ai_feedback":c.get("feedback",""),
                    "recruiter_notes":st.session_state.notes.get(c["name"],""),
                    "kanban_status":next((k for k,v in st.session_state.kanban.items() if c["name"] in v),"unassigned"),
                })
            col1,col2,col3=st.columns(3)
            with col1:
                st.download_button(f"⬇️ {L['download_json']}",data=json.dumps(export_data,indent=2),
                    file_name="screening_results.json",mime="application/json",use_container_width=True)
            with col2:
                import pandas as pd
                csv_rows=[{k:v for k,v in r.items() if not isinstance(v,(list,dict))} for r in export_data]
                st.download_button(f"⬇️ {L['download_csv']}",data=pd.DataFrame(csv_rows).to_csv(index=False),
                    file_name="screening_summary.csv",mime="text/csv",use_container_width=True)
            with col3:
                pdf_html=generate_pdf_html(filtered,jd_text_saved,shortlist_score)
                st.download_button(f"⬇️ {L['download_pdf']}",data=pdf_html,
                    file_name="screening_report.html",mime="text/html",use_container_width=True)

            st.divider()
            st.markdown("### 📋 Shortlist summary")
            for c in filtered:
                if c["score"]>=shortlist_score:
                    edu=c.get("education",{}); es=edu.get("level","Other") if isinstance(edu,dict) else str(edu)
                    ch=scol(c["score"],shortlist_score)
                    st.markdown(f"**#{c['rank']} {c['name']}** &nbsp;·&nbsp;<span style='color:{ch}'>{c['score']:.0f}%</span>&nbsp;·&nbsp;{c['skill_match_pct']:.0f}% skill&nbsp;·&nbsp;{c['experience_years']}yr&nbsp;·&nbsp;{es}",unsafe_allow_html=True)
    else:
        st.info("Upload resumes and a job description above, then click Screen All Candidates.")

# ═══════════════════════════════════════════════
#  PAGE: SESSION HISTORY
# ═══════════════════════════════════════════════
elif st.session_state.page=="history":
    st.markdown("## 📋 Session History")
    st.caption("Your last 10 screening sessions are saved automatically.")
    sessions=st.session_state.get("sessions",[])
    if not sessions:
        st.info("No sessions saved yet. Screen some candidates first.")
    else:
        for i,sess in enumerate(sessions):
            with st.expander(f"📁 {sess['timestamp']} · {sess['count']} candidates · Top: {sess['top']} ({sess['top_score']:.0f}%)",expanded=(i==0)):
                st.caption(f"JD: {sess['jd_snippet']}")
                c1,c2,c3=st.columns(3)
                c1.metric("Candidates",sess["count"])
                c2.metric("Top candidate",sess["top"])
                c3.metric("Top score",f"{sess['top_score']:.0f}%")
                if st.button(f"🔄 Reload this session",key=f"reload_{i}"):
                    st.session_state.ranked=sess["ranked"]
                    st.session_state.jd_saved=sess["jd"]
                    st.session_state.page="screen"
                    st.success("Session reloaded! Go to Screen Candidates tab.")
                    st.rerun()
        if st.button("🗑 Clear all sessions"):
            st.session_state.sessions=[]
            st.rerun()


# ═══════════════════════════════════════════════
#  PAGE: ADMIN DASHBOARD
# ═══════════════════════════════════════════════
elif st.session_state.page=="admin":
    st.markdown("## 🛡️ Admin Dashboard")

    # Simple login gate
    if not st.session_state.admin_logged_in:
        st.markdown("### 🔐 Admin Login")
        with st.form("admin_login"):
            u = st.text_input("Username")
            p = st.text_input("Password", type="password")
            if st.form_submit_button("Login", use_container_width=True):
                if u == "admin" and p == "admin123":
                    st.session_state.admin_logged_in = True
                    st.rerun()
                else:
                    st.error("Invalid credentials. (Default: admin / admin123)")
    else:
        if st.button("🚪 Logout", key="admin_logout"):
            st.session_state.admin_logged_in = False
            st.rerun()

        tabs = st.tabs(["📌 Job Postings", "📥 Applications", "📊 Analytics", "🏢 Company DB"])

        # ── Job Postings ──
        with tabs[0]:
            st.markdown("### Manage Job Postings")
            with st.expander("➕ Create New Job Posting", expanded=not bool(st.session_state.job_postings)):
                with st.form("new_job"):
                    c1, c2 = st.columns(2)
                    title     = c1.text_input("Job Title", placeholder="e.g. Senior Data Scientist")
                    company   = c2.text_input("Company", placeholder="e.g. Google")
                    c3, c4   = st.columns(2)
                    dept      = c3.text_input("Department", placeholder="Engineering")
                    location  = c4.text_input("Location", placeholder="Remote / Chennai")
                    c5, c6   = st.columns(2)
                    exp_req   = c5.slider("Min Experience (yrs)", 0, 15, 2)
                    salary    = c6.text_input("Salary Range", placeholder="₹12–18 LPA")
                    skills_req = st.text_area("Required Skills (comma-separated)",
                                              placeholder="Python, Machine Learning, SQL, Docker")
                    jd_full   = st.text_area("Full Job Description", height=150)
                    if st.form_submit_button("📤 Post Job", use_container_width=True):
                        if title and company:
                            st.session_state.job_postings.append({
                                "id":       len(st.session_state.job_postings) + 1,
                                "title":    title, "company":  company,
                                "dept":     dept,  "location": location,
                                "exp_req":  exp_req, "salary": salary,
                                "skills":   [s.strip() for s in skills_req.split(",") if s.strip()],
                                "jd":       jd_full,
                                "status":   "Active",
                                "posted":   datetime.datetime.now().strftime("%Y-%m-%d"),
                                "applicants": 0,
                            })
                            st.success(f"✅ '{title}' posted at {company}!")
                            st.rerun()
                        else:
                            st.error("Title and Company are required.")

            if st.session_state.job_postings:
                st.markdown(f"**{len(st.session_state.job_postings)} active postings**")
                for j in st.session_state.job_postings:
                    col1, col2, col3 = st.columns([4, 1, 1])
                    with col1:
                        st.markdown(f"""
<div class="pc">
<b>{j['title']}</b> @ {j['company']}
&nbsp;·&nbsp; 📍 {j['location']}
&nbsp;·&nbsp; 💼 {j['exp_req']}+ yrs
&nbsp;·&nbsp; 💰 {j['salary']}
&nbsp;·&nbsp; <span style='color:#00d4aa'>● {j['status']}</span><br>
<span style='font-size:11px;color:#888'>Skills: {', '.join(j['skills'][:6])}</span>
</div>""", unsafe_allow_html=True)
                    with col2:
                        st.metric("Applicants", j.get("applicants", 0))
                    with col3:
                        if st.button("🗑", key=f"del_job_{j['id']}"):
                            st.session_state.job_postings = [x for x in st.session_state.job_postings if x["id"] != j["id"]]
                            st.rerun()
            else:
                st.info("No job postings yet. Create one above.")

        # ── Applications ──
        with tabs[1]:
            st.markdown("### All Applications")
            apps = st.session_state.all_applications + st.session_state.get("my_applications", [])
            if not apps:
                st.info("No applications received yet.")
            else:
                for a in apps:
                    color = {"Shortlisted": "#00d4aa", "Rejected": "#ff6b6b",
                             "Interview": "#6c63ff", "Pending": "#f59e0b"}.get(a.get("status","Pending"), "#888")
                    st.markdown(f"""
<div class="pc">
<b>{a.get('name','Unknown')}</b> applied for <b>{a.get('role','?')}</b> @ {a.get('company','?')}
&nbsp;·&nbsp; <span style='color:{color}'>● {a.get('status','Pending')}</span>
&nbsp;·&nbsp; Score: {a.get('score', 'N/A')}%
&nbsp;·&nbsp; {a.get('date', '')}
</div>""", unsafe_allow_html=True)

        # ── Analytics ──
        with tabs[2]:
            st.markdown("### Hiring Analytics")
            ranked = st.session_state.get("ranked", [])
            total = len(ranked)
            shortlisted = [c for c in ranked if c.get("score", 0) >= shortlist_score]
            rejected    = [c for c in ranked if c.get("score", 0) < 40]
            c1,c2,c3,c4 = st.columns(4)
            c1.metric("Total Screened",   total)
            c2.metric("Shortlisted",      len(shortlisted), delta=f"{len(shortlisted)/max(total,1)*100:.0f}%")
            c3.metric("Rejected",         len(rejected))
            c4.metric("Job Postings",     len(st.session_state.job_postings))
            if ranked:
                import pandas as pd, plotly.express as px
                df = pd.DataFrame([{"Name": c["name"], "Score": c.get("score",0),
                                     "Status": "✅ Shortlisted" if c.get("score",0)>=shortlist_score
                                     else "🔍 Review" if c.get("score",0)>=40 else "❌ Rejected"}
                                    for c in ranked])
                fig = px.bar(df, x="Name", y="Score", color="Status",
                             color_discrete_map={"✅ Shortlisted":"#00d4aa","🔍 Review":"#f59e0b","❌ Rejected":"#ff6b6b"},
                             title="Candidate Score Distribution")
                fig.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                                  font_color="#e8e8f0")
                st.plotly_chart(fig, use_container_width=True)
            else:
                st.info("Screen candidates to see analytics.")

        # ── Company DB ──
        with tabs[3]:
            st.markdown("### 🏢 Top Companies — Skills & Recruitment Info")
            companies = [
                {"name":"Google","domain":"Software / AI","skills":["Python","Go","Java","ML","Kubernetes","TensorFlow"],
                 "roles":["SWE","ML Engineer","Data Scientist","Product Manager"],
                 "process":"Online assessment → Technical phone screens (2–3) → Virtual onsite (4–5 rounds: coding, system design, behavioural) → HC review → Offer",
                 "tips":"Focus on LeetCode, system design, and Googleyness behavioural questions."},
                {"name":"Amazon","domain":"Cloud / E-Commerce","skills":["Java","Python","AWS","SQL","Distributed Systems"],
                 "roles":["SDE","Cloud Architect","Data Engineer","PM"],
                 "process":"OA (coding + work-style) → Phone screen → Loop (4–6 onsite rounds centred on Leadership Principles)",
                 "tips":"Master the 16 Leadership Principles. Use STAR method for every behavioural answer."},
                {"name":"Microsoft","domain":"Software / Cloud","skills":["C#","Python","Azure","TypeScript","ML"],
                 "roles":["SWE","PM","Data Scientist","UX Engineer"],
                 "process":"Recruiter screen → Technical screen → Onsite (4–5 rounds: coding, design, culture)",
                 "tips":"Collaborative culture; demonstrate growth mindset and cross-team communication."},
                {"name":"Meta","domain":"Social Media / AI","skills":["Python","C++","React","PyTorch","SQL","Hack"],
                 "roles":["SWE","ML Engineer","Research Scientist","PM"],
                 "process":"Initial call → 2 coding screens → Onsite (coding, system design, behavioural)",
                 "tips":"Strong emphasis on speed in coding (LeetCode hard). System design for infra scale."},
                {"name":"Apple","domain":"Hardware / Software","skills":["Swift","Python","C++","ML","CoreML"],
                 "roles":["iOS Developer","ML Engineer","Hardware Engineer","UX Designer"],
                 "process":"Recruiter call → Technical phone screens → Onsite (6–8 rounds, highly role-specific)",
                 "tips":"Deep focus on polish, attention to detail, and product quality mindset."},
                {"name":"Infosys","domain":"IT Services","skills":["Java","Python","SQL","AWS","Spring Boot"],
                 "roles":["System Engineer","Technology Analyst","Senior Dev","Consultant"],
                 "process":"Online test (quant + verbal + coding) → Technical interview → HR interview",
                 "tips":"Strong fundamentals in CS, DBMS, OS. Prepare for InfyTQ certification."},
                {"name":"TCS","domain":"IT Services","skills":["Java","Python","SQL","Agile","Testing"],
                 "roles":["Developer","Business Analyst","QA","Cloud Engineer"],
                 "process":"TCS NQT → Technical interview → Managerial interview → HR interview",
                 "tips":"Focus on NQT exam prep, aptitude, and coding in Java/Python."},
                {"name":"Wipro","domain":"IT Services","skills":["Java","Python","SQL","Cloud","DevOps"],
                 "roles":["Project Engineer","Tech Lead","Data Analyst","Cloud Consultant"],
                 "process":"Aptitude test → Technical MCQ → Coding test → Interview",
                 "tips":"WILP program is a key pathway. Strong English communication matters."},
                {"name":"Zoho","domain":"SaaS / Product","skills":["Java","C","Python","SQL","JavaScript"],
                 "roles":["Software Engineer","Product Dev","Tech Support","UI Engineer"],
                 "process":"Written test (programming + aptitude) → Technical rounds (2–3) → HR",
                 "tips":"Unique self-trained culture. No degree bias — problem-solving ability is key."},
                {"name":"Freshworks","domain":"SaaS","skills":["Ruby","Go","Python","React","PostgreSQL"],
                 "roles":["SWE","Customer Success","Data Engineer","Growth PM"],
                 "process":"Recruiter call → HackerRank test → Technical interviews (2) → Bar-raiser → Offer",
                 "tips":"Product mindset + engineering excellence. Chennai-founded, global scale."},
            ]
            search = st.text_input("🔍 Search company", placeholder="e.g. Google, TCS, ML roles...")
            filtered_cos = [c for c in companies if not search or
                            search.lower() in c["name"].lower() or
                            search.lower() in c["domain"].lower() or
                            any(search.lower() in s.lower() for s in c["skills"]+c["roles"])]
            for co in filtered_cos:
                with st.expander(f"🏢 **{co['name']}** — {co['domain']}"):
                    c1, c2 = st.columns(2)
                    with c1:
                        st.markdown("**Required Skills:**")
                        st.markdown(" ".join([f'<span class="cm">{s}</span>' for s in co["skills"]]), unsafe_allow_html=True)
                        st.markdown("**Common Roles:**")
                        st.markdown(" ".join([f'<span class="cb">{r}</span>' for r in co["roles"]]), unsafe_allow_html=True)
                    with c2:
                        st.markdown("**Recruitment Process:**")
                        st.info(co["process"])
                        st.markdown(f"**💡 Tips:** {co['tips']}")

# ═══════════════════════════════════════════════
#  PAGE: CANDIDATE PORTAL
# ═══════════════════════════════════════════════
elif st.session_state.page=="candidate":
    st.markdown("## 👤 Candidate Portal")

    if not st.session_state.candidate_logged_in:
        tab_login, tab_reg = st.tabs(["🔑 Login", "📝 Register"])
        with tab_login:
            with st.form("cand_login"):
                email = st.text_input("Email")
                pwd   = st.text_input("Password", type="password")
                if st.form_submit_button("Login", use_container_width=True):
                    st.session_state.candidate_logged_in = True
                    st.session_state.candidate_name  = email.split("@")[0].title()
                    st.session_state.candidate_email = email
                    st.rerun()
        with tab_reg:
            with st.form("cand_reg"):
                name  = st.text_input("Full Name")
                email = st.text_input("Email")
                pwd   = st.text_input("Password", type="password")
                if st.form_submit_button("Register & Login", use_container_width=True):
                    if name and email:
                        st.session_state.candidate_logged_in = True
                        st.session_state.candidate_name      = name
                        st.session_state.candidate_email     = email
                        st.rerun()
                    else:
                        st.error("Please fill all fields.")
    else:
        name = st.session_state.candidate_name
        col1, col2 = st.columns([4,1])
        col1.markdown(f"### 👋 Welcome, {name}!")
        if col2.button("🚪 Logout"):
            st.session_state.candidate_logged_in = False
            st.rerun()

        tabs = st.tabs(["🔍 Browse Jobs", "📤 Apply", "📋 My Applications", "📈 My Profile"])

        # ── Browse Jobs ──
        with tabs[0]:
            st.markdown("### Open Positions")
            jobs = st.session_state.job_postings
            if not jobs:
                st.info("No job openings right now. Check back soon!")
                st.markdown("**💡 Meanwhile, explore these top companies:**")
                top_cos = ["Google","Amazon","TCS","Infosys","Zoho","Freshworks"]
                for co in top_cos:
                    st.markdown(f"• **{co}** — visit Admin Dashboard to see required skills & process")
            else:
                for j in jobs:
                    with st.expander(f"💼 {j['title']} @ {j['company']} — {j['location']}"):
                        c1, c2, c3 = st.columns(3)
                        c1.metric("Experience", f"{j['exp_req']}+ yrs")
                        c2.metric("Salary",     j.get("salary","N/A"))
                        c3.metric("Dept",       j.get("dept","N/A"))
                        st.markdown("**Required Skills:**")
                        st.markdown(" ".join([f'<span class="cm">{s}</span>' for s in j["skills"]]), unsafe_allow_html=True)
                        if j.get("jd"):
                            st.markdown("**Job Description:**")
                            st.markdown(j["jd"])

        # ── Apply ──
        with tabs[1]:
            st.markdown("### Apply for a Position")
            jobs = st.session_state.job_postings
            if not jobs:
                st.info("No open positions to apply for right now.")
            else:
                job_titles = [f"{j['title']} @ {j['company']}" for j in jobs]
                selected   = st.selectbox("Select Position", job_titles)
                sel_job    = jobs[job_titles.index(selected)] if selected else None
                if sel_job:
                    with st.form("apply_form"):
                        cover = st.text_area("Cover Letter", height=120,
                                             placeholder="Tell us why you're the right fit...")
                        resume_file = st.file_uploader("Upload Resume (PDF/DOCX)", type=["pdf","docx"])
                        if st.form_submit_button("🚀 Submit Application", use_container_width=True):
                            app_entry = {
                                "name":    name,
                                "email":   st.session_state.candidate_email,
                                "role":    sel_job["title"],
                                "company": sel_job["company"],
                                "status":  "Pending",
                                "score":   "—",
                                "date":    datetime.datetime.now().strftime("%Y-%m-%d"),
                                "cover":   cover,
                            }
                            st.session_state.my_applications.append(app_entry)
                            st.session_state.all_applications.append(app_entry)
                            # update applicant count on job
                            for j in st.session_state.job_postings:
                                if j["id"] == sel_job["id"]:
                                    j["applicants"] = j.get("applicants",0) + 1
                            st.success(f"✅ Application submitted for {sel_job['title']} @ {sel_job['company']}!")
                            st.balloons()

        # ── My Applications ──
        with tabs[2]:
            st.markdown("### My Application History")
            my_apps = st.session_state.my_applications
            if not my_apps:
                st.info("You haven't applied to any positions yet.")
            else:
                for a in my_apps:
                    color = {"Shortlisted":"#00d4aa","Rejected":"#ff6b6b",
                             "Interview":"#6c63ff","Pending":"#f59e0b"}.get(a.get("status","Pending"),"#888")
                    st.markdown(f"""
<div class="pc">
<b>{a['role']}</b> @ {a['company']}
&nbsp;·&nbsp; Applied: {a['date']}
&nbsp;·&nbsp; <span style='color:{color}'>● {a.get('status','Pending')}</span>
</div>""", unsafe_allow_html=True)

        # ── Profile ──
        with tabs[3]:
            st.markdown("### My Profile")
            c1, c2 = st.columns(2)
            with c1:
                st.markdown(f"**Name:** {name}")
                st.markdown(f"**Email:** {st.session_state.candidate_email}")
                st.markdown(f"**Applications:** {len(st.session_state.my_applications)}")
            with c2:
                st.markdown("**Profile Strength:**")
                strength = min(100, 20 + len(st.session_state.my_applications)*15)
                st.progress(strength/100)
                st.caption(f"{strength}% complete")
            st.markdown("**💡 Tips to improve your profile:**")
            st.markdown("• Upload a resume with clear skill keywords\n• Write a strong cover letter\n• Apply to roles matching your experience level")

# ═══════════════════════════════════════════════
#  PAGE: RECRUITMENT DASHBOARD
# ═══════════════════════════════════════════════
elif st.session_state.page=="recruitment":
    st.markdown("## 📊 Recruitment Dashboard")
    ranked   = st.session_state.get("ranked", [])
    kanban   = st.session_state.get("kanban", {"shortlisted":[],"review":[],"rejected":[]})
    shortlist_score = st.session_state.get("shortlist_score", 55)

    sl_list  = [c for c in ranked if c.get("score",0) >= shortlist_score]
    rev_list = [c for c in ranked if 40 <= c.get("score",0) < shortlist_score]
    rej_list = [c for c in ranked if c.get("score",0) < 40]

    # ── KPI Row ──
    st.markdown("### 📈 Key Metrics")
    k1,k2,k3,k4,k5,k6 = st.columns(6)
    k1.metric("Total Screened",   len(ranked))
    k2.metric("✅ Shortlisted",   len(sl_list))
    k3.metric("🔍 Under Review",  len(rev_list))
    k4.metric("❌ Rejected",      len(rej_list))
    k5.metric("📌 Job Postings",  len(st.session_state.job_postings))
    k6.metric("📥 Applications",  len(st.session_state.all_applications)+len(st.session_state.my_applications))
    st.divider()

    tabs = st.tabs(["🏆 Pipeline", "📊 Analytics", "🗂️ Hiring Funnel", "📋 Candidate Summary"])

    # ── Pipeline ──
    with tabs[0]:
        st.markdown("### Candidate Pipeline")
        if not ranked:
            st.info("Screen candidates first to populate the pipeline.")
        else:
            col1, col2, col3 = st.columns(3)
            with col1:
                st.markdown('<div class="kcol"><div class="kcol-title">✅ Shortlisted</div>', unsafe_allow_html=True)
                for c in sl_list:
                    st.markdown(f'<div class="kcard">🏆 <b>{c["name"]}</b><br><small>{c["score"]:.0f}% · {c.get("experience_years",0)}yr exp</small></div>', unsafe_allow_html=True)
                st.markdown('</div>', unsafe_allow_html=True)
            with col2:
                st.markdown('<div class="kcol"><div class="kcol-title">🔍 Under Review</div>', unsafe_allow_html=True)
                for c in rev_list:
                    st.markdown(f'<div class="kcard">🔍 <b>{c["name"]}</b><br><small>{c["score"]:.0f}% · {c.get("experience_years",0)}yr exp</small></div>', unsafe_allow_html=True)
                st.markdown('</div>', unsafe_allow_html=True)
            with col3:
                st.markdown('<div class="kcol"><div class="kcol-title">❌ Rejected</div>', unsafe_allow_html=True)
                for c in rej_list[:5]:
                    st.markdown(f'<div class="kcard">❌ <b>{c["name"]}</b><br><small>{c["score"]:.0f}%</small></div>', unsafe_allow_html=True)
                st.markdown('</div>', unsafe_allow_html=True)

    # ── Analytics ──
    with tabs[1]:
        st.markdown("### Score & Skills Analytics")
        if ranked:
            import pandas as pd, plotly.express as px, plotly.graph_objects as go
            df = pd.DataFrame([{
                "Name":    c["name"],
                "Score":   c.get("score",0),
                "Skill":   c.get("skill_match_pct",0),
                "BERT":    c.get("semantic_similarity",0),
                "Exp":     c.get("experience_years",0),
                "Status":  "Shortlisted" if c.get("score",0)>=shortlist_score else "Review" if c.get("score",0)>=40 else "Rejected"
            } for c in ranked])
            c1, c2 = st.columns(2)
            with c1:
                fig = px.scatter(df, x="Exp", y="Score", color="Status", size="Skill",
                                 hover_name="Name", title="Experience vs Score",
                                 color_discrete_map={"Shortlisted":"#00d4aa","Review":"#f59e0b","Rejected":"#ff6b6b"})
                fig.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font_color="#e8e8f0")
                st.plotly_chart(fig, use_container_width=True)
            with c2:
                fig2 = px.pie(df, names="Status", title="Candidate Status Distribution",
                              color="Status",
                              color_discrete_map={"Shortlisted":"#00d4aa","Review":"#f59e0b","Rejected":"#ff6b6b"})
                fig2.update_layout(paper_bgcolor="rgba(0,0,0,0)", font_color="#e8e8f0")
                st.plotly_chart(fig2, use_container_width=True)
            # Radar chart for top 3
            if len(ranked) >= 3:
                top3 = ranked[:3]
                categories = ["Score","Skill Match","BERT Sim","Experience","Projects"]
                fig3 = go.Figure()
                for c in top3:
                    vals = [
                        c.get("score",0),
                        c.get("skill_match_pct",0),
                        c.get("semantic_similarity",0),
                        min(c.get("experience_years",0)*10, 100),
                        min(len(c.get("projects",[]))*25, 100)
                    ]
                    fig3.add_trace(go.Scatterpolar(r=vals+[vals[0]], theta=categories+[categories[0]],
                                                    fill='toself', name=c["name"]))
                fig3.update_layout(polar=dict(bgcolor="rgba(0,0,0,0)"),
                                   paper_bgcolor="rgba(0,0,0,0)", font_color="#e8e8f0",
                                   title="Top 3 Candidates — Radar")
                st.plotly_chart(fig3, use_container_width=True)
        else:
            st.info("Screen candidates to see analytics.")

    # ── Hiring Funnel ──
    with tabs[2]:
        st.markdown("### Hiring Funnel")
        import plotly.graph_objects as go
        stages  = ["Applied","Screening","Interview","Offer","Hired"]
        total   = max(len(ranked), 1)
        values  = [total, len(sl_list)+len(rev_list), len(sl_list), max(len(sl_list)//2,0), max(len(sl_list)//4,0)]
        fig = go.Figure(go.Funnel(
            y=stages, x=values,
            textinfo="value+percent initial",
            marker=dict(color=["#6c63ff","#8b5cf6","#00d4aa","#f59e0b","#ec4899"])
        ))
        fig.update_layout(paper_bgcolor="rgba(0,0,0,0)", font_color="#e8e8f0",
                          title="Recruitment Funnel (estimated)")
        st.plotly_chart(fig, use_container_width=True)

        c1, c2 = st.columns(2)
        with c1:
            st.markdown("### ⏱️ Time-to-Hire Estimates")
            st.markdown("""
| Stage | Avg Duration |
|---|---|
| Resume Screening | 1–2 days |
| Initial Interview | 3–5 days |
| Technical Round | 5–7 days |
| Final Interview | 7–10 days |
| Offer & Onboarding | 10–14 days |
| **Total** | **~3–4 weeks** |
""")
        with c2:
            st.markdown("### 💰 Cost-per-Hire Breakdown")
            st.markdown("""
| Category | Cost (est.) |
|---|---|
| Job Board Posting | ₹5,000–15,000 |
| Screening Tool | ₹0 (this app!) |
| HR Time (10 hrs) | ₹3,000–8,000 |
| Interview Time | ₹5,000–12,000 |
| Background Check | ₹2,000–5,000 |
| **Total** | **₹15,000–40,000** |
""")

    # ── Candidate Summary ──
    with tabs[3]:
        st.markdown("### Full Candidate Summary Table")
        if ranked:
            import pandas as pd
            rows = []
            for c in ranked:
                edu = c.get("education",{}); es = edu.get("level","Other") if isinstance(edu,dict) else str(edu)
                status = "✅ Shortlisted" if c.get("score",0)>=shortlist_score else "🔍 Review" if c.get("score",0)>=40 else "❌ Rejected"
                rows.append({
                    "Rank":       c.get("rank","—"),
                    "Name":       c["name"],
                    "Score":      f"{c.get('score',0):.0f}%",
                    "Status":     status,
                    "Skill Match":f"{c.get('skill_match_pct',0):.0f}%",
                    "BERT Sim":   f"{c.get('semantic_similarity',0):.0f}%",
                    "Exp (yrs)":  c.get("experience_years",0),
                    "Education":  es,
                    "Matched":    len(c.get("matched_skills",[])),
                    "Missing":    len(c.get("missing_skills",[])),
                })
            st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
            import pandas as pd
            csv = pd.DataFrame(rows).to_csv(index=False)
            st.download_button("⬇️ Export CSV", csv, "recruitment_summary.csv", "text/csv", use_container_width=True)
        else:
            st.info("Screen candidates to populate this table.")


render_voice_assistant(
    candidates=st.session_state.get("ranked",[]),
    jd_text=st.session_state.get("jd_saved",""),
    shortlist_score=st.session_state.get("shortlist_score", 55),
    kanban=st.session_state.get("kanban", {"shortlisted":[], "review":[], "rejected":[]}),
)