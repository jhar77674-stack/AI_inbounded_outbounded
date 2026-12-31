from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
import sqlite3, os
from datetime import datetime
from twilio.rest import Client
from twilio.twiml.voice_response import VoiceResponse, Gather
from openai import OpenAI

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "change-this-secret")
DB = os.path.join(os.path.dirname(__file__), "gurukrupa_ai.db")

def db():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    return con

def public_url(path):
    public_base_url = os.getenv("PUBLIC_BASE_URL", "").rstrip("/")
    if public_base_url:
        return public_base_url + path
    return request.url_root.rstrip("/") + path

def init_db():
    with db() as con:
        con.execute("""CREATE TABLE IF NOT EXISTS enquiries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL, phone TEXT NOT NULL, course TEXT,
            status TEXT DEFAULT 'New', notes TEXT,
            created_at TEXT NOT NULL
        )""")
        con.execute("""CREATE TABLE IF NOT EXISTS calls (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            direction TEXT NOT NULL, phone TEXT NOT NULL,
            student_name TEXT, purpose TEXT, status TEXT,
            summary TEXT, created_at TEXT NOT NULL
        )""")
        con.execute("""CREATE TABLE IF NOT EXISTS courses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            duration TEXT,
            fee TEXT,
            eligibility TEXT,
            description TEXT,
            is_active INTEGER DEFAULT 1,
            created_at TEXT NOT NULL
        )""")

def get_courses(active_only=True):
    query = "SELECT * FROM courses"
    if active_only:
        query += " WHERE is_active=1"
    query += " ORDER BY name"
    with db() as con:
        return con.execute(query).fetchall()

def get_course_context():
    courses = get_courses()
    if not courses:
        return "No courses are currently configured. Ask the student to contact the institute for course details."

    parts = []
    for course in courses:
        details = [f"Course: {course['name']}"]
        if course["duration"]:
            details.append(f"Duration: {course['duration']}")
        if course["fee"]:
            details.append(f"Fee: {course['fee']}")
        if course["eligibility"]:
            details.append(f"Eligibility: {course['eligibility']}")
        if course["description"]:
            details.append(f"Details: {course['description']}")
        parts.append("; ".join(details))
    return "Available Gurukrupa Education courses:\n" + "\n".join(parts)

init_db()

@app.route("/")
def dashboard():
    with db() as con:
        students = con.execute("SELECT COUNT(*) FROM enquiries").fetchone()[0]
        inbound = con.execute("SELECT COUNT(*) FROM calls WHERE direction='Inbound'").fetchone()[0]
        outbound = con.execute("SELECT COUNT(*) FROM calls WHERE direction='Outbound'").fetchone()[0]
        interested = con.execute("SELECT COUNT(*) FROM enquiries WHERE status='Interested'").fetchone()[0]
        recent = con.execute("SELECT * FROM calls ORDER BY id DESC LIMIT 6").fetchall()
        leads = con.execute("SELECT * FROM enquiries ORDER BY id DESC LIMIT 6").fetchall()
    return render_template("dashboard.html", students=students, inbound=inbound,
                           outbound=outbound, interested=interested, recent=recent, leads=leads)

@app.route("/enquiries", methods=["GET", "POST"])
def enquiries():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        phone = request.form.get("phone", "").strip()
        if not name or not phone:
            flash("Name and phone are required.", "error")
        else:
            with db() as con:
                con.execute("INSERT INTO enquiries(name,phone,course,status,notes,created_at) VALUES(?,?,?,?,?,?)",
                    (name, phone, request.form.get("course",""), request.form.get("status","New"),
                     request.form.get("notes",""), datetime.now().strftime("%Y-%m-%d %H:%M")))
            flash("Student enquiry saved.", "success")
        return redirect(url_for("enquiries"))
    with db() as con:
        rows = con.execute("SELECT * FROM enquiries ORDER BY id DESC").fetchall()
    return render_template("enquiries.html", rows=rows, courses=get_courses())

@app.route("/courses", methods=["GET", "POST"])
def courses():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        if not name:
            flash("Course name is required.", "error")
        else:
            course_id = request.form.get("course_id", "").strip()
            values = (
                name,
                request.form.get("duration", "").strip(),
                request.form.get("fee", "").strip(),
                request.form.get("eligibility", "").strip(),
                request.form.get("description", "").strip(),
                1 if request.form.get("is_active") == "yes" else 0,
            )
            with db() as con:
                if course_id:
                    con.execute(
                        "UPDATE courses SET name=?,duration=?,fee=?,eligibility=?,description=?,is_active=? WHERE id=?",
                        values + (course_id,),
                    )
                    flash("Course updated.", "success")
                else:
                    con.execute(
                        "INSERT INTO courses(name,duration,fee,eligibility,description,is_active,created_at) "
                        "VALUES(?,?,?,?,?,?,?)",
                        values + (datetime.now().strftime("%Y-%m-%d %H:%M"),),
                    )
                    flash("Course added.", "success")
        return redirect(url_for("courses"))
    return render_template("courses.html", courses=get_courses(active_only=False))

@app.route("/courses/delete", methods=["POST"])
def delete_course():
    course_id = request.form.get("course_id", "").strip()
    if course_id:
        with db() as con:
            con.execute("DELETE FROM courses WHERE id=?", (course_id,))
        flash("Course deleted.", "success")
    return redirect(url_for("courses"))

@app.route("/calls")
def calls():
    with db() as con:
        rows = con.execute("SELECT * FROM calls ORDER BY id DESC").fetchall()
    return render_template("calls.html", rows=rows)

@app.route("/chat")
def chat():
    return render_template("chat.html")

@app.route("/api/chat", methods=["POST"])
def api_chat():
    data = request.get_json(silent=True) or {}
    message = str(data.get("message", "")).strip()
    if not message:
        return jsonify({"error": "Message is required"}), 400

    api_key = os.getenv("OPENAI_API_KEY")
    course_context = get_course_context()
    if not api_key:
        return jsonify({
            "reply": (
                "Namaste! Main Gurukrupa AI assistant hoon. "
                f"{course_context} "
                "Admission ya detailed guidance ke liye poochh sakte hain. "
                "OpenAI AI replies ke liye server par OPENAI_API_KEY set karein."
            )
        })

    try:
        client = OpenAI(api_key=api_key)
        result = client.responses.create(
            model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
            instructions=(
                "You are the friendly admission assistant for Gurukrupa Education. "
                "Reply in the same simple language as the user, preferably Hindi or Hinglish. "
                "Answer only from the configured course information below. "
                "Do not invent fees, duration, eligibility or course availability. "
                "If a detail is not configured, say that the exact detail should be confirmed with the institute. "
                "Answer briefly and clearly about courses and admissions.\n\n"
                + course_context
            ),
            input=message,
            max_output_tokens=220,
        )
        return jsonify({"reply": result.output_text or "Main samajh nahi paaya. Kripya dobara batayein."})
    except Exception:
        app.logger.exception("OpenAI browser chat failed")
        return jsonify({"error": "AI abhi reply nahi de pa raha. Kripya thodi der baad try karein."}), 502

@app.route("/simulate-call", methods=["POST"])
def simulate_call():
    direction = request.form.get("direction", "Inbound")
    phone = request.form.get("phone", "").strip()
    name = request.form.get("student_name", "").strip()
    purpose = request.form.get("purpose", "Course enquiry")
    if not phone:
        flash("Please enter a phone number.", "error")
        return redirect(url_for("dashboard"))
    summary = ("Demo call logged. Connect Twilio and an AI voice provider to place or receive real calls. "
               "No real phone call was made.")
    with db() as con:
        con.execute("INSERT INTO calls(direction,phone,student_name,purpose,status,summary,created_at) VALUES(?,?,?,?,?,?,?)",
                    (direction, phone, name, purpose, "Demo - not connected", summary,
                     datetime.now().strftime("%Y-%m-%d %H:%M")))
    flash("Demo call record created. No real call was placed.", "success")
    return redirect(url_for("calls"))

@app.route("/api/health")
def health():
    return jsonify({"status": "ok", "app": "Gurukrupa AI Calling Demo"})

@app.route("/api/setup-status")
def setup_status():
    public_base_url = os.getenv("PUBLIC_BASE_URL", "").rstrip("/") or request.url_root.rstrip("/")
    return jsonify({
        "openai": "configured" if os.getenv("OPENAI_API_KEY") else "missing",
        "twilio": "configured" if all((
            os.getenv("TWILIO_ACCOUNT_SID"),
            os.getenv("TWILIO_AUTH_TOKEN"),
            os.getenv("TWILIO_PHONE_NUMBER"),
        )) else "missing",
        "public_base_url": "configured" if public_base_url else "missing",
        "browser_chat": "available",
        "course_catalog": "available",
        "real_voice_calls": "configured" if all((
            os.getenv("TWILIO_ACCOUNT_SID"),
            os.getenv("TWILIO_AUTH_TOKEN"),
            os.getenv("TWILIO_PHONE_NUMBER"),
            public_base_url,
        )) else "missing_setup",
    })

@app.route("/voice/inbound", methods=["POST"])
def voice_inbound():
    response = VoiceResponse()
    gather = Gather(
        input="speech",
        language="en-IN",
        speech_timeout="auto",
        action=public_url("/voice/process"),
        method="POST",
    )
    gather.say(
        "Namaste! This is Gurukrupa Education. I can help you with course details and admissions. "
        "Which course would you like to know about?",
        language="en-IN",
        voice="Polly.Aditi",
    )
    response.append(gather)
    response.say("I did not receive a response. Goodbye.", language="en-IN")
    response.hangup()
    return str(response), 200, {"Content-Type": "text/xml"}

def ask_ai(prompt):
    api_key = os.getenv("OPENAI_API_KEY")
    course_context = get_course_context()
    if not api_key:
        return course_context + " OpenAI live reply ke liye exact AI configuration chahiye."
    try:
        client = OpenAI(api_key=api_key)
        result = client.responses.create(
            model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
            instructions=(
                "You are the friendly phone assistant for Gurukrupa Education. "
                "Answer briefly and clearly about courses and admissions. "
                "Use only the configured course information below. "
                "Do not invent fees, duration, eligibility or course availability. "
                "If a detail is missing, say that exact details must be confirmed with the institute. "
                "Ask for the student name and course interest when useful."
                "\n\n" + course_context
            ),
            input=prompt,
            max_output_tokens=180,
        )
        return result.output_text or "I am sorry, could you repeat that?"
    except Exception as exc:
        app.logger.exception("OpenAI voice response failed")
        return "I am sorry, I could not answer right now. Please try again."

@app.route("/voice/process", methods=["POST"])
def process_voice():
    spoken_text = request.form.get("SpeechResult", "").strip()
    phone = request.form.get("From", "").strip()
    ai_answer = ask_ai(spoken_text or "The student did not say anything.")

    if phone:
        with db() as con:
            con.execute(
                "INSERT INTO calls(direction,phone,student_name,purpose,status,summary,created_at) "
                "VALUES(?,?,?,?,?,?,?)",
                ("Inbound", phone, "", "AI voice conversation", "Connected",
                 f"Student: {spoken_text}\nAI: {ai_answer}",
                 datetime.now().strftime("%Y-%m-%d %H:%M")),
            )

    response = VoiceResponse()
    response.say(ai_answer, language="en-IN", voice="Polly.Aditi")
    gather = Gather(
        input="speech",
        language="en-IN",
        speech_timeout="auto",
        action=public_url("/voice/process"),
        method="POST",
    )
    gather.say("Would you like to ask anything else?", language="en-IN", voice="Polly.Aditi")
    response.append(gather)
    response.say("Thank you for calling Gurukrupa Education. Goodbye.", language="en-IN")
    response.hangup()
    return str(response), 200, {"Content-Type": "text/xml"}

@app.route("/voice/outbound", methods=["POST", "GET"])
def voice_outbound():
    response = VoiceResponse()
    gather = Gather(
        input="speech",
        language="en-IN",
        speech_timeout="auto",
        action=public_url("/voice/process"),
        method="POST",
    )
    gather.say(
        "Namaste, this is Gurukrupa Education. I am your AI admission assistant. "
        "I can explain our configured courses and admission details. "
        "Which course are you interested in?",
        language="en-IN",
        voice="Polly.Aditi",
    )
    response.append(gather)
    response.hangup()
    return str(response), 200, {"Content-Type": "text/xml"}

@app.route("/place-call", methods=["POST"])
def place_call():
    phone = request.form.get("phone", "").strip()
    name = request.form.get("student_name", "").strip()
    purpose = request.form.get("purpose", "Course enquiry")
    consent = request.form.get("consent")
    public_base_url = (
        os.getenv("PUBLIC_BASE_URL", "").rstrip("/")
        or request.url_root.rstrip("/")
    )
    account_sid = os.getenv("TWILIO_ACCOUNT_SID")
    auth_token = os.getenv("TWILIO_AUTH_TOKEN")
    twilio_number = os.getenv("TWILIO_PHONE_NUMBER")

    missing = [
        name for name, value in (
            ("TWILIO_ACCOUNT_SID", account_sid),
            ("TWILIO_AUTH_TOKEN", auth_token),
            ("TWILIO_PHONE_NUMBER", twilio_number),
        ) if not value
    ]
    if not phone:
        flash("Please enter a student phone number.", "error")
    elif consent != "yes":
        flash("Outbound calls require prior student consent.", "error")
    elif missing:
        flash("Missing setup: " + ", ".join(missing), "error")
    else:
        try:
            client = Client(account_sid, auth_token)
            call = client.calls.create(
                to=phone,
                from_=twilio_number,
                url=public_base_url + "/voice/outbound",
                status_callback=public_base_url + "/voice/status",
                status_callback_method="POST",
            )
            with db() as con:
                con.execute(
                    "INSERT INTO calls(direction,phone,student_name,purpose,status,summary,created_at) "
                    "VALUES(?,?,?,?,?,?,?)",
                    ("Outbound", phone, name, purpose, "Dialing",
                     f"Twilio call SID: {call.sid}",
                     datetime.now().strftime("%Y-%m-%d %H:%M")),
                )
            flash("Outbound call initiated through Twilio.", "success")
        except Exception as exc:
            app.logger.exception("Twilio outbound call failed")
            flash("Call could not be started. Check Twilio credentials and phone format.", "error")
    return redirect(url_for("calls"))

@app.route("/voice/status", methods=["POST"])
def voice_status():
    sid = request.form.get("CallSid")
    call_status = request.form.get("CallStatus")
    caller = request.form.get("Caller") or request.form.get("From", "").strip()
    direction = request.form.get("Direction", "").strip()
    if sid:
        with db() as con:
            con.execute(
                "UPDATE calls SET status=? WHERE summary LIKE ?",
                (call_status or "Unknown", f"%{sid}%"),
            )
            updated = con.execute(
                "SELECT changes()",
            ).fetchone()[0]
            if not updated and call_status in {"no-answer", "busy", "failed"}:
                con.execute(
                    "INSERT INTO calls(direction,phone,student_name,purpose,status,summary,created_at) "
                    "VALUES(?,?,?,?,?,?,?)",
                    (
                        "Inbound",
                        caller,
                        "",
                        "Missed/incomplete call",
                        call_status,
                        f"Twilio call SID: {sid}",
                        datetime.now().strftime("%Y-%m-%d %H:%M"),
                    ),
                )
    return jsonify({"status": "ok"})

if __name__ == "__main__":
    init_db()
    app.run(
        debug=os.getenv("FLASK_DEBUG", "0") == "1",
        host="0.0.0.0",
        port=int(os.getenv("PORT", "5000")),
    )
