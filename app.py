import os
import cv2
import numpy as np
from flask import Flask, render_template, request


from flask import Flask, render_template, request, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash


from sklearn.model_selection import train_test_split
import os
import pandas as pd



app = Flask(__name__)

# Database Setup
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///site.db'  # SQLite Database
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SECRET_KEY'] = 'your_secret_key'

# Initialize the database
db = SQLAlchemy(app)

# Initialize Login Manager
login_manager = LoginManager()
login_manager.login_view = 'login'
login_manager.init_app(app)

# User Model (Database Table)
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    #address = db.Column(db.String(200), nullable=True)
    phone_number = db.Column(db.String(15), nullable=True)

# User loader for Flask-Login
@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# Routes and Views

@app.route('/')
def home():
    return render_template('home.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        user = User.query.filter_by(username=username).first()
        
        if user and check_password_hash(user.password, password):
            login_user(user)
            return redirect(url_for('index'))
        else:
            flash('Login Failed. Check username and/or password', 'danger')
    
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        # Fetch form data
        username = request.form.get('username')
        password = request.form.get('password')
        email = request.form.get('email')  # Ensure this matches the field in the HTML
        #address = request.form.get('address')  # Address is optional
        phone_number = request.form.get('phone_number')

        # Validation for empty fields
        if not username or not password or not email or not phone_number:
            flash('Please fill in all required fields!', 'danger')
            return redirect(url_for('register'))

        # Check if username or email already exists
        if User.query.filter_by(username=username).first():
            flash('Username already exists! Please choose a different one.', 'danger')
            return redirect(url_for('register'))

        if User.query.filter_by(email=email).first():
            flash('Email already registered! Please use a different one.', 'danger')
            return redirect(url_for('register'))

        # Hash the password and create the user
        hashed_password = generate_password_hash(password, method='sha256')
        new_user = User(username=username, password=hashed_password, email=email,phone_number=phone_number)
        
        db.session.add(new_user)
        db.session.commit()
        
        flash('Account created successfully! You can now log in.', 'success')
        return redirect(url_for('login'))
    
    return render_template('register.html')



UPLOAD_FOLDER = 'static/uploads/'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['ALLOWED_EXTENSIONS'] = {'png', 'jpg', 'jpeg'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in app.config['ALLOWED_EXTENSIONS']

def detect_primary_colors(image_path, pixel_threshold=500):
    image = cv2.imread(image_path)
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)

    color_ranges = {
        "green": ((35, 50, 50), (85, 255, 255)),
        "yellow": ((20, 100, 100), (35, 255, 255)),
        "brown": ((10, 50, 50), (20, 150, 150)),
        "red": ((0, 50, 50), (10, 255, 255)),
        "red2": ((160, 50, 50), (180, 255, 255))
    }

    color_detected = {"green": 0, "yellow": 0, "brown": 0, "red": 0}

    for color, (lower, upper) in color_ranges.items():
        mask = cv2.inRange(hsv, np.array(lower), np.array(upper))
        count = cv2.countNonZero(mask)
        if color == "red2":
            color_detected["red"] += count
        elif color == "red":
            color_detected["red"] += count
        else:
            color_detected[color] += count

    for color in color_detected:
        color_detected[color] = color_detected[color] > pixel_threshold

    return color_detected

def classify_image(color_detected):
    green = color_detected["green"]
    yellow = color_detected["yellow"]
    brown = color_detected["brown"]
    red = color_detected["red"]

    if green and not (yellow or brown or red):
        return "Healthy Plant"
    elif green and (yellow or brown or red):
        return "Moderately Stressed Plant (Pest or Nutrient Issue)"
    elif not green and (yellow or brown or red):
        return "Severely Unhealthy Plant (No Green)"
    else:
        return "No Plant or Undetectable"

@app.route("/index", methods=["GET", "POST"])
@login_required
def index():
    classification = None
    color_detected = None
    image_path = None

    if request.method == "POST":
        if "file" not in request.files:
            return render_template("index.html", error="No file uploaded.")

        file = request.files["file"]

        if file.filename == "":
            return render_template("index.html", error="No file selected.")

        if file and allowed_file(file.filename):
            filename = file.filename
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            file.save(filepath)

            color_detected = detect_primary_colors(filepath)
            classification = classify_image(color_detected)
            image_path = filepath

    return render_template("index.html", classification=classification, color_detected=color_detected, image_path=image_path)

if __name__ == "__main__":
    os.makedirs(UPLOAD_FOLDER, exist_ok=True)
    app.run(debug=True)
