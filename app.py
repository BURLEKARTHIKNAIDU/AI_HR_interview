from flask import Flask, request, render_template, render_template_string
import os
import re
import random
from werkzeug.utils import secure_filename
from docx import Document
import PyPDF2
import google.generativeai as genai

# -------------------- APP CONFIG --------------------
app = Flask(__name__)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER

if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

# -------------------- GEMINI CONFIG --------------------

genai.configure(api_key="GEMINI-API-KEY")

# -------------------- FILE EXTRACTORS --------------------
def extract_text_from_pdf(file_path):
    text = ""
    with open(file_path, "rb") as file:
        reader = PyPDF2.PdfReader(file)
        for page in reader.pages:
            text += page.extract_text() or ""
    return text

def extract_text_from_docx(file_path):
    doc = Document(file_path)
    return "\n".join([para.text for para in doc.paragraphs])

# -------------------- AI GENERATION --------------------
def generate_questions_and_answers(resume_text, difficulty):
    resume_text = resume_text[:2000]

    if not resume_text.strip():
        return "Error: Empty resume text."

    seed = random.randint(10000, 99999)

    prompt = f"""
    Using the resume below, generate 10 HR interview questions with short answers.
    Difficulty level: {difficulty}
    Make them friendly and unique (seed {seed}).

    Format strictly:
    Q1: question
    A1: answer
    ...
    Q10 / A10

    Resume:
    {resume_text}
    """

    try:
        model = genai.GenerativeModel("models/gemini-3-flash-preview")

        response = model.generate_content(prompt)

        if response.text:
            return response.text.strip()

        return "Error: No response from Gemini."

    except Exception as e:
        return f"Error: {str(e)}"

# -------------------- ROUTES --------------------
@app.route("/")
def index():
    return render_template("index.html")

@app.route("/upload", methods=["POST"])
def upload_resume():
    fullname = request.form.get("fullname")
    difficulty = request.form.get("difficulty")
    file = request.files.get("resume")

    if not file or file.filename == "":
        return "No file uploaded."

    filename = secure_filename(file.filename)
    file_path = os.path.join(app.config["UPLOAD_FOLDER"], filename)
    file.save(file_path)

    if filename.lower().endswith(".pdf"):
        resume_text = extract_text_from_pdf(file_path)
    elif filename.lower().endswith(".docx"):
        resume_text = extract_text_from_docx(file_path)
    else:
        return "Unsupported file format."

    qna_text = generate_questions_and_answers(resume_text, difficulty)

    if qna_text.startswith("Error"):
        return render_template_string("<h3>{{msg}}</h3><a href='/'>Go Back</a>", msg=qna_text)

    pattern = r"Q\d+:\s*(.+?)\s*A\d+:\s*(.+?)(?=\s*Q\d+:|$)"
    matches = re.findall(pattern, qna_text, re.DOTALL)

    qna_pairs = [{"question": q.strip(), "answer": a.strip()} for q, a in matches]

    return render_template(
        "result.html",
        fullname=fullname,
        difficulty=difficulty,
        qna_pairs=qna_pairs
    )

if __name__ == "__main__":
    app.run(debug=True)
