# 🧠 AI Resume Screener Pro
## Complete Step-by-Step Guide — VS Code Setup & Run

---

## What Is Inside This Folder

```
ResumeAI_Pro/
├── app.py                  ← MAIN FILE — entire application (1 file)
├── setup.py                ← Run this ONCE to install everything
├── requirements.txt        ← All Python packages list
├── HOW_TO_RUN.md           ← This guide
├── .streamlit/
│   ├── config.toml         ← App settings
│   └── secrets.toml        ← ADD YOUR API KEY HERE
├── assets/
│   ├── robot.png           ← Voice assistant robot image
│   └── robot_b64.txt       ← Robot image pre-encoded
├── data/
│   └── skills_taxonomy.json ← 150+ skills database
└── lang/
    ├── en.json             ← English UI text
    ├── ta.json             ← Tamil UI text
    └── hi.json             ← Hindi UI text
```

---

## PART 1 — Install Required Software (Do Once)

### Install Python 3.10 or higher
1. Open browser, go to: **https://www.python.org/downloads/**
2. Click the big yellow **"Download Python 3.xx"** button
3. Run the downloaded file
4. ⚠️ IMPORTANT: On the first screen, check the box **"Add Python to PATH"**
5. Click **"Install Now"**
6. Wait for it to finish

**Verify Python installed:**
Open Command Prompt (Windows) or Terminal (Mac/Linux) and type:
```
python --version
```
You should see something like: `Python 3.11.4`

---

### Install Visual Studio Code
1. Open browser, go to: **https://code.visualstudio.com/**
2. Click the big blue **"Download"** button for your OS
3. Run the installer, click through all defaults
4. Launch VS Code

---

### Install Python Extension in VS Code
1. Open VS Code
2. Click the **Extensions icon** on the left sidebar (looks like 4 squares)
3. In the search box, type: **Python**
4. Click the first result (by Microsoft)
5. Click **Install**

---

## PART 2 — Open the Project in VS Code

1. Extract the downloaded zip file
   - Right-click the zip → "Extract All" (Windows)
   - Double-click zip (Mac)
   - You will get a folder called `ResumeAI_Pro`

2. Open VS Code

3. Click **File → Open Folder**

4. Navigate to the `ResumeAI_Pro` folder and click **Select Folder**

5. You should now see all files listed in the left panel

---

## PART 3 — Open the Terminal in VS Code

Press **Ctrl + `** (the backtick key, top-left of keyboard, below Escape)

Or go to: **Terminal → New Terminal** in the top menu

A terminal panel opens at the bottom of VS Code.

---

## PART 4 — Create a Virtual Environment

In the VS Code terminal, type exactly:

**Windows:**
```
python -m venv venv
```

**Mac/Linux:**
```
python3 -m venv venv
```

Wait 10-15 seconds. A new folder called `venv` appears in the file panel.

---

## PART 5 — Activate the Virtual Environment

**Windows (Command Prompt):**
```
venv\Scripts\activate
```

**Windows (PowerShell):**
```
venv\Scripts\Activate.ps1
```

**Mac/Linux:**
```
source venv/bin/activate
```

✅ You will see `(venv)` appear at the start of the terminal line.
This means the virtual environment is active.

⚠️ IMPORTANT: Every time you open VS Code for this project,
you must activate the venv again before running the app.

---

## PART 6 — Select Python Interpreter in VS Code

1. Press **Ctrl + Shift + P**
2. Type: **Python: Select Interpreter**
3. Press Enter
4. Select the interpreter that shows `venv` in the path:
   - Windows: `.\venv\Scripts\python.exe`
   - Mac/Linux: `./venv/bin/python`

---

## PART 7 — Run the Automated Setup Script

With the venv active, type in the terminal:

```
python setup.py
```

This will automatically:
- Upgrade pip
- Install spaCy (without needing a C++ compiler)
- Download the English NLP model
- Install all other packages from requirements.txt
- Test every import and tell you if anything failed

⏱️ This takes 10–20 minutes on first run because PyTorch (the AI framework)
and BERT models are large downloads (~500MB total).

---

## PART 8 — Add Your API Key (Optional but Recommended)

The app works WITHOUT an API key using rule-based feedback.
If you want Claude AI to write smart feedback, add a key.

### How to get a FREE API key:
1. Open browser, go to: **https://console.anthropic.com**
2. Click **"Sign Up"** (free, no credit card needed)
3. After signing in, click **"API Keys"** in the left menu
4. Click **"Create Key"**
5. Copy the key — it starts with `sk-ant-api03-...`

### How to add the key to the app:
1. In VS Code, open the file: `.streamlit/secrets.toml`
2. Find this line:
   ```
   ANTHROPIC_API_KEY = "sk-ant-api03-REPLACE_WITH_YOUR_REAL_KEY"
   ```
3. Replace `sk-ant-api03-REPLACE_WITH_YOUR_REAL_KEY` with your actual key:
   ```
   ANTHROPIC_API_KEY = "sk-ant-api03-xxxxxxxxxxxxxxxxxxxxx"
   ```
4. Save the file (Ctrl + S)

OR — you can paste the key directly in the app's sidebar text box when it's running.
No file editing needed.

---

## PART 9 — Run the Application

With the venv active, type in the terminal:

```
python -m streamlit run app.py
```

The app will start and show:
```
  You can now view your Streamlit app in your browser.
  Local URL: http://localhost:8501
```

Your browser should open automatically.
If it doesn't, manually open **Chrome** and go to: **http://localhost:8501**

⚠️ USE CHROME — Voice input (microphone) only works in Chrome browser.

---

## PART 10 — How to Use the App

### Step 1 — Landing page
You see the home screen with feature cards and "How it works" steps.
Click **"Go to Screen Candidates"** or use the sidebar navigation.

### Step 2 — Paste the Job Description
Click on the **Job Description** text box and paste the full JD.
More detail = better matching.

### Step 3 — Upload Resumes
Click **"Browse files"** and select one or many PDF or DOCX resume files.
You can select multiple files at once (hold Ctrl while clicking).

### Step 4 — Adjust Settings (optional)
In the left sidebar:
- Shortlist cutoff score (default 55%) — candidates above this are shortlisted
- Skill match threshold (default 0.72) — how strictly skills must match
- Claude AI feedback toggle — ON to get AI-written feedback
- Language — switch between English, Tamil, Hindi

### Step 5 — Screen Candidates
Click the big purple **"Screen All Candidates"** button.
Watch the real-time step tracker for each resume.
This takes 30 seconds to 3 minutes depending on number of resumes.

### Step 6 — Explore Results
Six tabs appear:
- **Rankings** — All candidates sorted by score. Click any row to expand.
- **Comparison** — Bar chart, radar chart, heatmap, head-to-head compare
- **Deep Profile** — Full detail for one candidate
- **Analytics** — Skills gap chart, score distribution, career timeline, leaderboard
- **Shortlist Board** — Kanban board to move candidates between stages
- **Export** — Download JSON, CSV, or HTML report

### Step 7 — Voice Assistant
Click the **robot icon** in the bottom-right corner.
The robot says "How could I help?"
Click the **🎤 microphone button** and speak your question.
Or type in the chat box and press Enter.

Example questions to ask:
- "Who is the best candidate?"
- "Who should I hire?"
- "Compare the top two candidates"
- "What skills is rank 1 missing?"
- "Summarise all candidates"
- "Explain the scoring formula"

---

## PART 11 — Stopping the App

In the VS Code terminal, press: **Ctrl + C**

---

## PART 12 — Running Again Later

Every time you come back to work on this project:

```
# 1. Open VS Code and open the ResumeAI_Pro folder
# 2. Open the terminal (Ctrl + `)
# 3. Activate venv:

venv\Scripts\activate        (Windows)
source venv/bin/activate     (Mac/Linux)

# 4. Run:
python -m streamlit run app.py
```

---

## Common Errors and Fixes

| Error | What it means | Fix |
|---|---|---|
| `No module named 'spacy'` | venv not active | Run `venv\Scripts\activate` first |
| `Can't find model 'en_core_web_sm'` | Model not downloaded | Run `python -m spacy download en_core_web_sm` |
| `401 invalid x-api-key` | Wrong API key | Open `.streamlit/secrets.toml` and fix the key |
| All scores show same low value | PDF text not extracting | Make sure PDF has selectable text, not scanned image |
| Blank white page | Import crashed | Look at terminal for red error text |
| `Failed to build spacy` | No C++ compiler | Run `pip install spacy --prefer-binary` |
| `Unable to create process` | Wrong Python path | Use `python -m streamlit run app.py` not `streamlit run` |
| BERT slow first run | Model downloading (420MB) | Wait 5 minutes — only happens once |
| Voice not working | Wrong browser | Use Chrome — only browser with voice API |
| `venv\Scripts\Activate.ps1 cannot be loaded` | PowerShell policy | Run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` |

---

## What Every Feature Does (Quick Reference)

| Feature | How to use it |
|---|---|
| Landing page | Default home screen — click Go to Screen Candidates |
| Step tracker | Visible during screening — shows Parse → BERT → Skills → Score → Feedback |
| Search & filter | Expand the filter panel above the Screen button |
| PDF report | Export tab → Download PDF Report button |
| Skills gap chart | Analytics tab → first chart |
| Score histogram | Analytics tab → second chart |
| Career timeline | Analytics tab → bottom chart |
| Bonus skills leaderboard | Analytics tab → right side |
| Recruiter notes | Rankings tab → expand any candidate → Notes & Questions tab |
| Interview questions | Rankings tab → expand any candidate → Notes & Questions tab |
| Kanban board | Shortlist Board tab → move candidates with buttons |
| Head-to-head compare | Comparison tab → scroll down |
| Multi-language | Sidebar → Language dropdown |
| Session history | Sidebar → Session History navigation |
| Voice assistant | Robot icon, bottom-right corner |

---

## Skills Used in This Project (for your resume/portfolio)

- **NLP & AI**: BERT semantic embeddings, sentence transformers, spaCy NER
- **Machine Learning**: XGBoost scoring, feature engineering, SHAP explainability
- **Python**: Full-stack Python, regex, file I/O, async operations
- **Document Processing**: PDF parsing (pdfminer), DOCX parsing (python-docx)
- **Data Visualization**: Plotly charts, radar charts, heatmaps, histograms
- **Web Development**: Streamlit UI, custom HTML/CSS/JavaScript
- **Voice AI**: Web Speech API (STT), Speech Synthesis API (TTS)
- **LLM Integration**: Anthropic Claude API, prompt engineering
- **Software Engineering**: Modular design, error handling, session management
- **Accessibility**: ARIA labels, keyboard navigation, screen reader support
- **Internationalization**: Multi-language UI (English, Tamil, Hindi)
