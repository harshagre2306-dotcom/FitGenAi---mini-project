from flask import Flask, request, render_template, redirect, session, url_for
from model import generate_plan
import time
import mysql.connector
from chatbot import ask_chatbot

app = Flask(__name__)
app.secret_key = "fitgenai_secret"

# Database connection - MySQL
conn = mysql.connector.connect(
    host="localhost",
    user="root",
    password="Harsh@2328",  # Replace with your root password
    database="fitgenai"
)
cursor = conn.cursor(dictionary=True)

# Create tables
cursor.execute("""
CREATE TABLE IF NOT EXISTS users(
id INT AUTO_INCREMENT PRIMARY KEY,
name VARCHAR(255),
email VARCHAR(255) UNIQUE,
password VARCHAR(255)
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS feedback(
id INT AUTO_INCREMENT PRIMARY KEY,
name VARCHAR(255),
email VARCHAR(255),
message TEXT,
submitted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS user_details(
id INT AUTO_INCREMENT PRIMARY KEY,
user_id INT,
age INT,
height FLOAT,
weight FLOAT,
gender VARCHAR(50),
goal VARCHAR(100),
activity VARCHAR(100),
workout_type VARCHAR(100),
FOREIGN KEY (user_id) REFERENCES users(id)
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS chat_history(
id INT AUTO_INCREMENT PRIMARY KEY,
user_id INT,
user_message TEXT,
bot_reply TEXT,
created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
FOREIGN KEY (user_id) REFERENCES users(id)
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS progress_tracking(
id INT AUTO_INCREMENT PRIMARY KEY,
user_id INT,
weight FLOAT,
chest FLOAT,
waist FLOAT,
hips FLOAT,
arms FLOAT,
notes TEXT,
recorded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
FOREIGN KEY (user_id) REFERENCES users(id)
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS progress_reminder(
id INT AUTO_INCREMENT PRIMARY KEY,
user_id INT,
last_reminder_date DATE,
reminder_sent BOOLEAN DEFAULT FALSE,
FOREIGN KEY (user_id) REFERENCES users(id)
)
""")

conn.commit()


# ---------------- LANDING PAGE ----------------
@app.route("/")
def landing():
    return render_template("landingPage.html")


# ---------------- SIGNUP ----------------
@app.route("/signup", methods=["GET","POST"])
def signup():

    if request.method == "POST":

        name = request.form["name"]
        email = request.form["email"]
        password = request.form["password"]

        cursor.execute("SELECT * FROM users WHERE email=%s", (email,))
        existing_user = cursor.fetchone()

        if existing_user:
            return "Email already registered. Please login."

        cursor.execute(
        "INSERT INTO users(name,email,password) VALUES (%s,%s,%s)",
        (name,email,password)
        )

        conn.commit()

        return redirect("/login?email=" + email + "&password=" + password)

    return render_template("signup.html")

# ---------------- LOGIN ----------------
@app.route("/login", methods=["GET","POST"])
def login():

    if request.method == "POST":

        email = request.form["email"]
        password = request.form["password"]

        cursor.execute(
        "SELECT * FROM users WHERE email=%s AND password=%s",
        (email,password)
        )

        user = cursor.fetchone()

        if user:
            session["user"] = email
            return redirect("/profile")

        else:
            return "Invalid Login"

    return render_template("login.html")


# ---------------- USER DETAILS ----------------
@app.route("/user-details")
def user_details():

    if "user" not in session:
        return redirect("/login")

    email = session["user"]
    cursor.execute("SELECT id FROM users WHERE email=%s", (email,))
    user_row = cursor.fetchone()
    user_id = user_row['id'] if user_row else None

    # Get existing user details if available
    existing_details = None
    if user_id:
        cursor.execute("SELECT * FROM user_details WHERE user_id=%s ORDER BY id DESC LIMIT 1", (user_id,))
        existing_details = cursor.fetchone()

    details_dict = None
    if existing_details:
        details_dict = {
            "age": existing_details['age'],
            "height": existing_details['height'],
            "weight": existing_details['weight'],
            "gender": existing_details['gender'],
            "goal": existing_details['goal'],
            "activity": existing_details['activity'],
            "workout_type": existing_details['workout_type']
        }

    return render_template("user-details.html", details=details_dict)


# ---------------- PROFILE ----------------
@app.route("/profile")
def profile():

    if "user" not in session:
        return redirect("/login")

    email = session["user"]
    cursor.execute("SELECT * FROM users WHERE email=%s", (email,))
    user = cursor.fetchone()

    if not user:
        return redirect("/login")

    # Get user details from database
    cursor.execute("SELECT * FROM user_details WHERE user_id=%s ORDER BY id DESC LIMIT 1", (user['id'],))
    user_details = cursor.fetchone()

    user_data = {
        "id": user['id'],
        "name": user['name'],
        "email": user['email']
    }

    details_data = None
    if user_details:
        details_data = {
            "age": user_details['age'],
            "height": user_details['height'],
            "weight": user_details['weight'],
            "gender": user_details['gender'],
            "goal": user_details['goal'],
            "activity": user_details['activity'],
            "workout_type": user_details['workout_type']
        }

    return render_template("profile.html", user=user_data, details=details_data)


# ---------------- PROCESSING ----------------
@app.route("/processing", methods=["GET", "POST"])
def processing():

    if "user" not in session:
        return redirect("/login")

    if request.method == "POST":
        # Save user details to database
        email = session.get("user")
        cursor.execute("SELECT id FROM users WHERE email=%s", (email,))
        user_row = cursor.fetchone()
        user_id = user_row['id'] if user_row else None
        
        if user_id:
            cursor.execute("DELETE FROM user_details WHERE user_id=%s", (user_id,))
            cursor.execute("""
                INSERT INTO user_details (user_id, age, height, weight, gender, goal, activity, workout_type)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """, (
                user_id,
                int(float(request.form["age"])),
                float(request.form["height"]),
                float(request.form["weight"]),
                request.form["gender"],
                request.form["goal"],
                request.form["activity"],
                request.form["workout_type"]
            ))
            conn.commit()
        
        form_data = request.form.to_dict()
        session["last_form_data"] = form_data
    else:
        # Get data from session if redirected from profile
        form_data = session.get("last_form_data", {})
        
        # If no data in session, redirect to user-details
        if not form_data:
            return redirect(url_for("user_details"))

    return render_template("processing.html", data=form_data)


# ---------------- RESULT ----------------
@app.route("/result", methods=["GET", "POST"])
def result():
    # Get user data for feedback form
    user_data = None
    if "user" in session:
        email = session["user"]
        cursor.execute("SELECT * FROM users WHERE email=%s", (email,))
        user = cursor.fetchone()
        if user:
            user_data = {
                "name": user["name"],
                "email": user["email"]
            }
    
    if request.method == "POST":
        time.sleep(2)

        plan = generate_plan(
            age=int(float(request.form["age"])),
            gender=request.form["gender"],
            height_cm=int(float(request.form["height"])),
            weight_kg=int(float(request.form["weight"])),
            goal=request.form["goal"],
            activity_level=request.form["activity"],
            workout_type=request.form["workout_type"]
        )

        session["plan"] = plan
        return render_template("result.html", data=plan, user=user_data)

    plan = session.get("plan")
    if not plan:
        return redirect(url_for("user_details"))

    return render_template("result.html", data=plan, user=user_data)


# ---------------- FEEDBACK ----------------
@app.route("/feedback", methods=["POST"])
def feedback():

    name = request.form.get("name")
    email = request.form.get("email")
    message = request.form.get("message")

    if not (name and email and message):
        return "All feedback fields are required.", 400

    cursor.execute(
        "INSERT INTO feedback (name, email, message) VALUES (%s, %s, %s)",
        (name, email, message)
    )
    conn.commit()

    return redirect("/user-details")


# ---------------- LOGOUT ----------------
@app.route("/logout")
def logout():

    session.pop("user", None)

    return redirect("/")

@app.route("/chat", methods=["POST"])
def chat():

    user_message = request.json.get("message")
    
    # Get user details if logged in
    user_details = None
    user_id = None
    if "user" in session:
        email = session["user"]
        cursor.execute("SELECT id FROM users WHERE email=%s", (email,))
        user = cursor.fetchone()
        if user:
            user_id = user['id']
            cursor.execute("SELECT * FROM user_details WHERE user_id=%s ORDER BY id DESC LIMIT 1", (user['id'],))
            user_details_row = cursor.fetchone()
            if user_details_row:
                user_details = {
                    "age": user_details_row['age'],
                    "height": user_details_row['height'],
                    "weight": user_details_row['weight'],
                    "gender": user_details_row['gender'],
                    "goal": user_details_row['goal'],
                    "activity": user_details_row['activity'],
                    "workout_type": user_details_row['workout_type']
                }

    reply = ask_chatbot(user_message, user_details)
    
    # Save chat to database if user is logged in
    if user_id:
        cursor.execute(
            "INSERT INTO chat_history (user_id, user_message, bot_reply) VALUES (%s, %s, %s)",
            (user_id, user_message, reply)
        )
        conn.commit()

    return {"reply": reply}

@app.route("/chat-history", methods=["GET"])
def get_chat_history():
    if "user" not in session:
        return {"history": []}
    
    email = session["user"]
    cursor.execute("SELECT id FROM users WHERE email=%s", (email,))
    user = cursor.fetchone()
    
    if not user:
        return {"history": []}
    
    cursor.execute(
        "SELECT user_message, bot_reply, created_at FROM chat_history WHERE user_id=%s ORDER BY created_at ASC",
        (user['id'],)
    )
    history = cursor.fetchall()
    
    return {"history": history}
    
@app.route("/chatbot")
def chatbot_page():
    return render_template("chatbot.html")

# ---------------- PROGRESS TRACKING ----------------
@app.route("/progress", methods=["GET", "POST"])
def progress():
    if "user" not in session:
        return redirect("/login")
    
    email = session["user"]
    cursor.execute("SELECT id, name FROM users WHERE email=%s", (email,))
    user = cursor.fetchone()
    
    if not user:
        return redirect("/login")
    
    user_id = user['id']
    
    if request.method == "POST":
        weight = request.form.get("weight")
        chest = request.form.get("chest")
        waist = request.form.get("waist")
        hips = request.form.get("hips")
        arms = request.form.get("arms")
        notes = request.form.get("notes")
        
        if weight:  # At least weight is required
            cursor.execute("""
                INSERT INTO progress_tracking 
                (user_id, weight, chest, waist, hips, arms, notes) 
                VALUES (%s, %s, %s, %s, %s, %s, %s)
            """, (user_id, weight, chest, waist, hips, arms, notes))
            conn.commit()
            
            # Update reminder status
            cursor.execute("""
                INSERT INTO progress_reminder (user_id, last_reminder_date, reminder_sent)
                VALUES (%s, CURDATE(), TRUE)
                ON DUPLICATE KEY UPDATE last_reminder_date = CURDATE(), reminder_sent = TRUE
            """, (user_id,))
            conn.commit()
    
    # Get all progress records for this user
    cursor.execute("""
        SELECT * FROM progress_tracking 
        WHERE user_id=%s 
        ORDER BY recorded_at DESC
    """, (user_id,))
    progress_records = cursor.fetchall()
    
    # Get weekly progress data for graph (last 8 weeks)
    cursor.execute("""
        SELECT 
            DATE(recorded_at) as date,
            AVG(weight) as avg_weight
        FROM progress_tracking
        WHERE user_id=%s 
        AND recorded_at >= DATE_SUB(CURDATE(), INTERVAL 8 WEEK)
        GROUP BY DATE(recorded_at)
        ORDER BY date ASC
    """, (user_id,))
    weekly_data = cursor.fetchall()
    
    # Get initial weight from user_details
    cursor.execute("SELECT weight FROM user_details WHERE user_id=%s ORDER BY id DESC LIMIT 1", (user_id,))
    initial_weight = cursor.fetchone()
    initial_weight = initial_weight['weight'] if initial_weight else None
    
    # Check if reminder should be shown (no progress in last 7 days)
    cursor.execute("""
        SELECT last_reminder_date FROM progress_reminder 
        WHERE user_id=%s ORDER BY id DESC LIMIT 1
    """, (user_id,))
    last_reminder = cursor.fetchone()
    
    show_reminder = False
    if last_reminder and last_reminder['last_reminder_date']:
        from datetime import datetime, timedelta
        last_date = last_reminder['last_reminder_date']
        if isinstance(last_date, str):
            last_date = datetime.strptime(last_date, '%Y-%m-%d').date()
        days_since = (datetime.now().date() - last_date).days
        show_reminder = days_since >= 7
    else:
        show_reminder = True  # No record yet
    
    return render_template("progress.html", 
                          user=user, 
                          progress_records=progress_records,
                          initial_weight=initial_weight,
                          weekly_data=weekly_data,
                          show_reminder=show_reminder)

# ---------------- RUN SERVER ----------------
if __name__ == "__main__":
    print("Server Starting...")
    app.run(debug=True)