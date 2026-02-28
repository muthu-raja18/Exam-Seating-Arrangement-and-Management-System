from flask import Flask, request, render_template, send_file, session, redirect, url_for, jsonify
import pdfplumber
import pandas as pd
import os
import re
from werkzeug.utils import secure_filename
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph
from reportlab.lib import colors
from reportlab.platypus import Spacer
from reportlab.platypus import SimpleDocTemplate, PageBreak
from reportlab.lib.styles import getSampleStyleSheet

app = Flask(__name__)
app.secret_key = "your_secret_key" 

UPLOAD_FOLDER = "uploads"
if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

USER_CREDENTIALS = {
    "admin": "password123"
}

student_data = []
seating_arrangements = []

@app.route("/", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        if username in USER_CREDENTIALS and USER_CREDENTIALS[username] == password:
            session["user"] = username  
            return redirect(url_for("dashboard"))

        return render_template("login.html", error="Invalid Credentials. Try Again.")

    return render_template("login.html")

@app.route("/dashboard")
def dashboard():
    if "user" not in session:
        return redirect(url_for("login"))
    return render_template("dashboard.html")

@app.route("/get_student_data")
def get_student_data():
    if "user" not in session:
        return jsonify([])
    return jsonify(student_data)

@app.route("/get_seating_data")
def get_seating_data():
    if "user" not in session:
        return jsonify([])
    return jsonify(seating_arrangements)

@app.route("/upload", methods=["GET", "POST"])
def upload_file():
    if "user" not in session:
        return redirect(url_for("login"))

    if request.method == "GET":
        return redirect(url_for("dashboard"))

    if "file" not in request.files:
        return "No file uploaded"

    file = request.files["file"]
    if file.filename == "":
        return "No selected file"

    filename = secure_filename(file.filename)
    file_path = os.path.join(UPLOAD_FOLDER, filename)
    file.save(file_path)

    register_numbers = []
    subjects = []
    branches = []
    sessions = []
    exam_dates = []
    exam_date = None

    with pdfplumber.open(file_path) as pdf: 
        for page in pdf.pages:
            text = page.extract_text()
            if text:
                lines = text.split("\n")

                if exam_date is None:
                    for line in lines:
                        if "Date of Examination" in line:
                            exam_date = line.split(":")[-1].strip()
                            break  

                subject = branch = session_value = None
                for line in lines:
                    if "Subject Code/Name" in line:
                        subject = line.split(":", 1)[-1].strip()
                    if "Branch Code/Name" in line:
                        branch = line.split(":", 1)[-1].split("Session")[0].strip()
                    if "Session" in line:
                        session_value = line.split(":")[-1].strip()

                for line in lines:
                    parts = line.split()
                    if len(parts) > 1 and parts[0].isdigit():
                        register_no = parts[1]
                        register_numbers.append(register_no)
                        subjects.append(subject)
                        branches.append(branch)
                        sessions.append(session_value)
                        exam_dates.append(exam_date)

    global student_data
    student_data = []
    for i in range(len(register_numbers)):
        student_data.append({
            "register_number": register_numbers[i],
            "subject_name": subjects[i],
            "branch_name": branches[i],
            "session": sessions[i],
            "exam_date": exam_dates[i]
        })

    return jsonify({"status": "success", "message": "PDF processed successfully"})

@app.route("/download_seating/<int:arrangement_index>")
def download_seating(arrangement_index):
    if "user" not in session:
        return redirect(url_for("login"))

    try:
        arrangement = seating_arrangements[arrangement_index]
    except IndexError:
        return "Invalid arrangement index", 400

    pdf_filename = f"{arrangement['hallName']}_seating_arrangement.pdf"
    pdf_path = os.path.join(UPLOAD_FOLDER, pdf_filename) 
    doc = SimpleDocTemplate(pdf_path, pagesize=letter)
    elements = []

    styles = getSampleStyleSheet()
    title = Paragraph(f"Seating Arrangement - {arrangement['hallName']}", styles['Title'])
    elements.append(title)

    if 'floor' in arrangement:
        floor_text = Paragraph(f"Floor: {arrangement['floor']}", styles['Normal'])
        elements.append(floor_text)
        elements.append(Spacer(1, 12))

    table_data = []
    header = [""] + [f"Column {col+1}" for col in range(arrangement['columns'])]
    table_data.append(header)

    for row in range(arrangement['rows']):
        row_letter = chr(65 + row)
        row_data = [f"Row {row_letter}"]
        for col in range(arrangement['columns']):
            seat_index = row * arrangement['columns'] + col
            student = arrangement['students'][seat_index]
            seat_id = f"{row_letter}{col+1}"
            if student:
                cell_value = f"{seat_id}\n{student['regNo']}"
            else:
                cell_value = f"{seat_id}\n-"
            row_data.append(cell_value)
        table_data.append(row_data)

    table = Table(table_data)

    style = TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#4361ee")), 
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),          
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),                       
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),            
        ('FONTSIZE', (0, 0), (-1, 0), 10),                           
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),                       
        ('BACKGROUND', (0, 1), (0, -1), colors.HexColor("#f0f0f0")),
        ('FONTNAME', (0, 1), (0, -1), 'Helvetica-Bold'),            
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),               
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),                     
        ('FONTSIZE', (1, 1), (-1, -1), 9),                          
        ('LEADING', (1, 1), (-1, -1), 12),                          
    ])

    bold_cells = [
        (1, 1), (3, 1), (5, 1),
        (2, 2), (4, 2),
        (1, 3), (3, 3), (5, 3),
        (2, 4), (4, 4),
        (1, 5), (3, 5), (5, 5)
    ]
    for col, row in bold_cells:
        style.add('FONTNAME', (col, row), (col, row), 'Helvetica-Bold')

    table.setStyle(style)

    col_width = (doc.width - 50) / (arrangement['columns'] + 1)  
    table._argW = [col_width] * (arrangement['columns'] + 1)

    elements.append(table)
    doc.build(elements)

    return send_file(pdf_path, as_attachment=True)

@app.route("/save_seating", methods=["POST"])
def save_seating():
    if "user" not in session:
        return redirect(url_for("login"))

    data = request.get_json()
    if not data:
        return jsonify({"status": "error", "message": "No data provided"}), 400

    global seating_arrangements
    seating_arrangements = data
    return jsonify({"status": "success", "message": "Seating arrangements saved"})

@app.route("/logout")
def logout():
    session.pop("user", None) 
    return redirect(url_for("login"))

if __name__ == "__main__":
    app.run(debug=True)
