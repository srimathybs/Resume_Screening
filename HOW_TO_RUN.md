## How to Run (VS Code)

1. Open the project folder in **VS Code**.
2. Open the terminal (`Ctrl + ``).
3. Create and activate a virtual environment:
   ```bash
   python -m venv venv
   venv\Scripts\activate   # Windows
   ```
4. Install the required packages:
   ```bash
   pip install -r requirements.txt
   python -m spacy download en_core_web_sm
   ```
5. Run the application:
   ```bash
   streamlit run app.py
   ```
6. Open **http://localhost:8501** in your browser.
