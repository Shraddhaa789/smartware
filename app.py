from flask import Flask, render_template, request, redirect, session, flash 
import psycopg2
import random
from werkzeug.security import generate_password_hash, check_password_hash
# 🔥 ADD THIS IMPORT AT TOP (ONLY ADDITION)
from datetime import datetime, timedelta

import smtplib
from email.mime.text import MIMEText

app = Flask(__name__)
app.secret_key = "secret"

conn = psycopg2.connect(
    dbname="smartware",
    user="postgres",
    password="pass123",
    host="localhost",
    port="5432"
)

EMAIL_ADDRESS = "emailverifierdontreply@gmail.com"
EMAIL_PASSWORD = "tuos yabb oxxw bqrs"


def send_email_otp(to_email, otp):
    subject = "SmartApp OTP Verification"
    body = f"Your OTP is: {otp}"

    msg = MIMEText(body)
    msg['Subject'] = subject
    msg['From'] = EMAIL_ADDRESS
    msg['To'] = to_email

    with smtplib.SMTP_SSL('smtp.gmail.com', 465) as server:
        server.login(EMAIL_ADDRESS, EMAIL_PASSWORD)
        server.send_message(msg)


@app.route('/')
def home():
    return render_template('index.html')


# ---------------- REGISTER ----------------
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        try:
            name = request.form['name']
            email = request.form['email'].strip().lower()
            role = request.form['role'].strip().lower()

            cur = conn.cursor()

            # ✅ CHECK DUPLICATE EMAIL
            cur.execute("SELECT id FROM users WHERE email=%s", (email,))
            if cur.fetchone():
                return render_template('register.html', error="Email already registered ❌")

            otp = str(random.randint(100000, 999999))

            cur.execute(
                "INSERT INTO otp (email, otp_code) VALUES (%s, %s)",
                (email, otp)
            )
            conn.commit()

            send_email_otp(email, otp)

            session['temp_name'] = name
            session['temp_email'] = email
            session['temp_role'] = role

            return redirect('/verify_email')

        except:
            conn.rollback()  # 🔥 FIX
            return "Something went wrong ❌"

    return render_template('register.html')


@app.route('/verify_email', methods=['GET', 'POST'])
def verify_email():
    if request.method == 'POST':
        user_otp = request.form['otp'].strip()
        email = session.get('temp_email')

        cur = conn.cursor()
        cur.execute("""
            SELECT otp_code FROM otp 
            WHERE email=%s 
            ORDER BY id DESC 
            LIMIT 1
        """, (email,))
        db_otp = cur.fetchone()

        if db_otp and user_otp == str(db_otp[0]):
            return redirect('/set_password')
        else:
            return render_template('verify_email.html', error="Invalid OTP ❌")

    return render_template('verify_email.html')


# ---------------- SET PASSWORD ----------------
@app.route('/set_password', methods=['GET', 'POST'])
def set_password():
    if request.method == 'POST':
        try:
            password = request.form['password']

            name = session.get('temp_name')
            email = session.get('temp_email')
            role = session.get('temp_role', 'user')

            hashed = generate_password_hash(password)

            cur = conn.cursor()

            # ✅ CHECK AGAIN (IMPORTANT)
            cur.execute("SELECT id FROM users WHERE email=%s", (email,))
            if cur.fetchone():
                return redirect('/login')

            cur.execute("""
                INSERT INTO users (name, email, password, email_verified, role)
                VALUES (%s, %s, %s, TRUE, %s)
            """, (name, email, hashed, role))

            conn.commit()

            return redirect('/login')

        except:
            conn.rollback()  # 🔥 FIX
            return "Something went wrong ❌"

    return render_template('set_password.html')


# ---------------- LOGIN ----------------
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email'].strip().lower()
        password = request.form['password']
        role = request.form['role'].strip().lower()

        cur = conn.cursor()
        cur.execute("SELECT * FROM users WHERE email=%s", (email,))
        user = cur.fetchone()

        if user and check_password_hash(user[3], password):

            user_role = (user[7] or 'user').strip().lower()
            role = role.strip().lower()

            if user_role != role:
                return render_template('login.html', error="Wrong login type ❌")

            session['user_id'] = user[0]
            session['user_name'] = user[1]

            # ✅ ADD THIS (LAST LOGIN UPDATE)
            cur.execute("""
                UPDATE users 
                SET last_login = CURRENT_TIMESTAMP 
                WHERE id = %s
            """, (user[0],))
            conn.commit()

            if user_role == "business":
                return redirect('/business-dashboard')
            else:
                return redirect('/dashboard')

        else:
            return render_template('login.html', error="Invalid email or password ❌")

    return render_template('login.html')





@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect('/login')

    return render_template('dashboard.html',
                           name=session['user_name'],
                           active="dashboard")


@app.route('/business-dashboard')
def business_dashboard():
    if 'user_id' not in session:
        return redirect('/login')

    conn.rollback()  # 🔥 FIX transaction error

    cur = conn.cursor()
    cur.execute("""
        SELECT name, last_login 
        FROM users 
        WHERE id = %s
    """, (session['user_id'],))

    user = cur.fetchone()

    return render_template('business_dashboard.html',
                           name=user[0],
                           last_login=user[1],
                           active="business")

@app.route('/business-services')
def business_services():
    if 'user_id' not in session:
        return redirect('/login')
    return render_template('business_services.html', active="services")

@app.route('/business-billing')
def business_billing():
    if 'user_id' not in session:
        return redirect('/login')
    return render_template('business_billing.html', active="billing")

@app.route('/business-tickets')
def business_tickets():
    if 'user_id' not in session:
        return redirect('/login')
    return render_template('business_tickets.html', active="tickets")

@app.route('/business_support')
def business_support():
    if 'user_id' not in session:
        return redirect('/login')

    return render_template('business_support.html', active="support")

# 🔽🔽 ADD THIS BELOW YOUR business_support ROUTE 🔽🔽

# ================= BUSINESS SERVICE REQUEST PAGE =================
@app.route('/business_service_request')
def business_service_request():
    if 'user_id' not in session:
        return redirect('/login')

    conn.rollback()  # 🔥 FIX transaction error

    cur = conn.cursor()

    # ✅ FETCH TICKETS
    cur.execute("""
        SELECT title, category, description, status, created_at
        FROM business_service_request
        WHERE user_id=%s
        ORDER BY created_at DESC
    """, (session['user_id'],))
    tickets = cur.fetchall()

    # ✅ FETCH CUSTOM REQUESTS
    cur.execute("""
        SELECT service_type, details, status, created_at
        FROM business_custom_requests
        WHERE user_id=%s
        ORDER BY created_at DESC
    """, (session['user_id'],))
    requests = cur.fetchall()

    return render_template(
        'business_service_request.html',
        tickets=tickets,
        requests=requests,
        active="service"
    )


# ================= ADD BUSINESS TICKET =================
@app.route('/add_business_service_request', methods=['POST'])
def add_business_service_request():
    if 'user_id' not in session:
        return redirect('/login')

    try:
        title = request.form['title']
        category = request.form['category']
        description = request.form['description']

        cur = conn.cursor()
        cur.execute("""
            INSERT INTO business_service_request 
            (user_id, title, category, description, status, created_at)
            VALUES (%s, %s, %s, %s, %s, NOW())
        """, (session['user_id'], title, category, description, 'Pending'))

        conn.commit()

    except Exception as e:
        print("ERROR:", e)
        conn.rollback()

    return redirect('/business_service_request')


# ================= ADD CUSTOM SERVICE REQUEST =================
@app.route('/add_custom_request', methods=['POST'])
def add_custom_request():
    if 'user_id' not in session:
        return redirect('/login')

    try:
        service_type = request.form['service_type']
        details = request.form['details']

        cur = conn.cursor()
        cur.execute("""
            INSERT INTO business_custom_requests 
            (user_id, service_type, details, status, created_at)
            VALUES (%s, %s, %s, %s, NOW())
        """, (session['user_id'], service_type, details, 'Pending'))

        conn.commit()

    except Exception as e:
        print("ERROR:", e)
        conn.rollback()

    return redirect('/business_service_request')




@app.route('/business_profile')
def business_profile():
    if 'user_id' not in session:
        return redirect('/login')

    cur = conn.cursor()

    # user info
    cur.execute("""
        SELECT name, email, mobile, mobile_verified 
        FROM users 
        WHERE id=%s
    """, (session['user_id'],))
    user = cur.fetchone()

    # business details
    cur.execute("""
        SELECT company_name, gst, address, city, state
        FROM business_details
        WHERE user_id=%s
    """, (session['user_id'],))
    business = cur.fetchone()

    return render_template('business_profile.html',
                           user=user,
                           business=business,
                           active="profile")


#businessz

@app.route('/save-business_profile', methods=['POST'])
def save_business_profile():
    if 'user_id' not in session:
        return redirect('/login')

    try:
        company = request.form['company']
        gst = request.form['gst']
        address = request.form['address']
        city = request.form['city']
        state = request.form['state']

        cur = conn.cursor()

        # check if already exists
        cur.execute("SELECT id FROM business_details WHERE user_id=%s", (session['user_id'],))
        exists = cur.fetchone()

        if exists:
            cur.execute("""
                UPDATE business_details
                SET company_name=%s, gst=%s, address=%s, city=%s, state=%s
                WHERE user_id=%s
            """, (company, gst, address, city, state, session['user_id']))
        else:
            cur.execute("""
                INSERT INTO business_details (user_id, company_name, gst, address, city, state)
                VALUES (%s, %s, %s, %s, %s, %s)
            """, (session['user_id'], company, gst, address, city, state))

        conn.commit()

    except:
        conn.rollback()

    return redirect('/business_profile')





@app.route('/buy-plan/<plan>')
def buy_plan(plan):

    if 'user_id' not in session:
        return redirect('/login')

    user_id = session['user_id']
    plan_type = request.args.get('type', 'quarter')

    plans = {
        "starter": ("Starter Plan", {"quarter": "₹2,499", "half": "₹4,799", "annual": "₹8,172"}),
        "business": ("Business Plan", {"quarter": "₹3,499", "half": "₹6,999", "annual": "₹10,212"}),
        "enterprise": ("Enterprise Plan", {"quarter": "₹5,999", "half": "₹11,499", "annual": "₹15,312"})
    }

    plan_name, price_dict = plans[plan]
    price = price_dict[plan_type]

    start_date = datetime.now()

    if plan_type == "quarter":
        end_date = start_date + timedelta(days=90)
    elif plan_type == "half":
        end_date = start_date + timedelta(days=180)
    else:
        end_date = start_date + timedelta(days=365)

    cur = conn.cursor()
    cur.execute("""
        INSERT INTO subscriptions (user_id, plan_name, price, start_date, end_date, status)
        VALUES (%s, %s, %s, %s, %s, %s)
    """, (user_id, plan_name, price, start_date, end_date, "active"))

    conn.commit()

    return redirect('/business-billing')


@app.route('/plans')
def plans():
    if 'user_id' not in session:
        return redirect('/login')

    return render_template('plans.html', active="plans")


@app.route('/kyc')
def kyc():
    if 'user_id' not in session:
        return redirect('/login')

    return render_template('kyc.html', active="ekyc")


@app.route('/location')
def location():
    if 'user_id' not in session:
        return redirect('/login')

    return render_template('location.html', active="location")


@app.route('/tips')
def tips():
    if 'user_id' not in session:
        return redirect('/login')

    return render_template('tips.html', active="tips")


@app.route('/support')
def support():
    if 'user_id' not in session:
        return redirect('/login')

    return render_template('support.html', active="support")


# ---------------- TICKETS ----------------
@app.route('/tickets')
def tickets():
    if 'user_id' not in session:
        return redirect('/login')

    cur = conn.cursor()
    cur.execute("""
        SELECT id, subject, category, description, status 
        FROM tickets 
        WHERE user_id=%s 
        ORDER BY id DESC
    """, (session['user_id'],))

    tickets = cur.fetchall()

    return render_template('tickets.html',
                           tickets=tickets,
                           active="tickets")


@app.route('/add_ticket', methods=['POST'])
def add_ticket():
    if 'user_id' not in session:
        return redirect('/login')

    try:
        subject = request.form['title']
        category = request.form['category']
        desc = request.form['description']

        cur = conn.cursor()
        cur.execute("""
            INSERT INTO tickets (user_id, subject, category, description, status)
            VALUES (%s, %s, %s, %s, 'open')
        """, (session['user_id'], subject, category, desc))

        conn.commit()

    except:
        conn.rollback()  # 🔥 FIX

    return redirect('/tickets')


@app.route('/delete_ticket/<int:id>')
def delete_ticket(id):
    if 'user_id' not in session:
        return redirect('/login')

    cur = conn.cursor()
    cur.execute("""
        DELETE FROM tickets 
        WHERE id=%s AND user_id=%s
    """, (id, session['user_id']))
    conn.commit()

    return redirect('/tickets')


@app.route('/profile')
def profile():
    if 'user_id' not in session:
        return redirect('/login')

    cur = conn.cursor()
    cur.execute("""
        SELECT name, email, mobile, mobile_verified 
        FROM users 
        WHERE id=%s
    """, (session['user_id'],))

    user = cur.fetchone()

    return render_template('profile.html',
                           user=user,
                           active="profile")


@app.route('/help')
def help():
    if 'user_id' not in session:
        return redirect('/login')

    return render_template('help.html', active="help")


@app.route('/logout')
def logout():
    session.clear()
    return redirect('/')


@app.route('/send_otp', methods=['POST'])
def send_otp():
    if 'user_id' not in session:
        return redirect('/login')

    mobile = request.form['mobile']
    otp = str(random.randint(100000, 999999))

    cur = conn.cursor()
    cur.execute(
        "INSERT INTO otp (mobile, otp_code) VALUES (%s, %s)",
        (mobile, otp)
    )
    conn.commit()

    session['temp_mobile'] = mobile

    return redirect('/verify_otp')


@app.route('/verify_otp', methods=['GET', 'POST'])
def verify_otp():
    if 'user_id' not in session:
        return redirect('/login')

    if request.method == 'POST':
        user_otp = request.form['otp'].strip()
        mobile = session.get('temp_mobile')

        cur = conn.cursor()
        cur.execute("""
            SELECT otp_code FROM otp 
            WHERE mobile=%s 
            ORDER BY id DESC 
            LIMIT 1
        """, (mobile,))

        db_otp = cur.fetchone()

        if db_otp and user_otp == str(db_otp[0]):
            cur.execute("""
                UPDATE users 
                SET mobile=%s, mobile_verified=TRUE 
                WHERE id=%s
            """, (mobile, session['user_id']))
            conn.commit()

            return redirect('/profile')

        else:
            return "Invalid OTP ❌"

    return render_template('verify_otp.html')


# ---------------- CHANGE PASSWORD ----------------
@app.route('/change_password', methods=['POST'])
def change_password():
    if 'user_id' not in session:
        return redirect('/login')

    try:
        new_password = request.form['new_password']
        confirm_password = request.form['confirm_password']

        if new_password != confirm_password:
            flash("Passwords do not match ❌", "error")
            return redirect('/profile')

        hashed = generate_password_hash(new_password)

        cur = conn.cursor()
        cur.execute("""
            UPDATE users 
            SET password=%s 
            WHERE id=%s
        """, (hashed, session['user_id']))
        conn.commit()

        flash("Password updated successfully ✅", "success")

    except:
        conn.rollback()  # 🔥 FIX
        flash("Something went wrong ❌", "error")

    return redirect('/profile')


if __name__ == '__main__':
    app.run(debug=True)