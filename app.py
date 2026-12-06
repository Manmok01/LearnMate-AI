import os                                                                       #Creates folders and manages file paths.
import uuid                                                                     #genrates unique identifiers for files.
from werkzeug.utils import secure_filename                                      #sanitizes uploaded filenames to make them safer for storage.
import re                                                                       #used for regular expression operations, such as validating email formats or password strength.
from flask import Flask, render_template, request, session ,redirect, url_for   #used for creating the web application, rendering HTML templates, handling HTTP requests, managing user sessions, and redirecting users to different routes.
from werkzeug.security import generate_password_hash,check_password_hash        #used for securely hashing passwords before storing them in the database and verifying hashed passwords during login.
import sqlite3                                                                  #used for interacting with the SQLite database, allowing the application to store and retrieve user information and other data.
from flask import send_from_directory,abort                                           #used to serve files from a specified directory, allowing users to download or view uploaded documents.


app = Flask(__name__)
app.secret_key = 'learnmate_secret_key'


#upload folder
UPLOAD_FOLDER = os.path.join(app.root_path, 'uploads')         #defines where uploaded files will be stored

ALLOWED_EXTENSIONS = {'pdf', 'docx', 'jpg', 'jpeg', 'png'}     #contains the supported file extensions

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER                    #stores application configuration settiings

app.config['MAX_CONTENT_LENGTH'] = 100 * 1024 * 1024            #limits the upload request size to 100MB can be increased later if needed 

os.makedirs(UPLOAD_FOLDER, exist_ok=True)                      #prevents error if the folder alreadt exists


# home
@app.route('/')  
def home():
    return render_template('home.html')


# login
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']

        conn = sqlite3.connect('learnmate.db')
        cursor = conn.cursor()

        cursor.execute(
            'SELECT id, name, password_hash FROM users WHERE email = ?',
            (email,)
        )

        user = cursor.fetchone()
        conn.close()

        if user and check_password_hash(user[2], password):
            session['user_id'] = user[0]
            session['email'] = email
            session['name'] = user[1]
            return redirect(url_for('dashboard'))

        return render_template(
              'login.html',
              message="Invalid email or password!",
              message_type="error"
          )

    return render_template('login.html')

#Logout
@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

#dashboard
@app.route('/dashboard')
def dashboard():

    if 'email' not in session:
        return redirect(url_for('login'))

    return render_template(
        'dashboard.html',
        name=session.get('name')
    )

# register
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        password = request.form['password']
        confirm_password = request.form['confirm_password']

        pattern = r'^(?=.*[a-z])(?=.*[A-Z])(?=.*[0-9])(?=.*[!@#$%^&*])[A-Za-z0-9!@#$%^&*]{8,}$'

        if not re.fullmatch(pattern, password):
          return render_template(
          'register.html',
          message="Password must contain at least 8 characters, one uppercase letter, one lowercase letter, one number, and one special character.",
        message_type="error"
    )

        if password != confirm_password:
            return render_template(
                'register.html',
                message="Passwords do not match!",
                message_type="error"
            )

        password_hash = generate_password_hash(password)

        conn = sqlite3.connect('learnmate.db')
        cursor = conn.cursor()
   

        password_hash = generate_password_hash(password)

        conn = sqlite3.connect('learnmate.db')
        cursor = conn.cursor()

        try:
            cursor.execute(
                'INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)',
                (name, email, password_hash)
            )

            conn.commit()
            return render_template(
                  'register.html',
                  message="Registered successfully!",
                  message_type="success"
              )

        except sqlite3.IntegrityError:
            return render_template(
                'register.html',
                message="Email already registered!",
                message_type="error"
              )

        finally:
            conn.close()

    return render_template('register.html')


def allowed_file(filename):
    return '.' in filename and \
        filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


#to get the uploaded document on the screen
def get_user_documents(user_id):
    conn = sqlite3.connect('learnmate.db')
    cursor = conn.cursor()

    cursor.execute('''
        SELECT id, original_filename, file_type, upload_date
        FROM documents
        WHERE user_id = ?
        ORDER BY upload_date DESC, id DESC
    ''', (user_id,))

    documents = cursor.fetchall()

    conn.close()

    return documents

#to get the document details for download
def get_document(document_id, user_id):

    conn = sqlite3.connect('learnmate.db')
    cursor = conn.cursor()

    cursor.execute('''
        SELECT original_filename, stored_filename, file_type
        FROM documents
        WHERE id = ? AND user_id = ?
    ''', (document_id, user_id))

    document = cursor.fetchone()

    conn.close()

    return document


#Materials
@app.route('/materials', methods=['GET', 'POST'])
def materials():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    documents = get_user_documents(session['user_id'])

    if request.method == 'POST':

        file = request.files.get('study_file')  #retrieves the uploaded file from HTML form

        if not file or file.filename == '':    #file.filename retreives the original filename
            return render_template(
                'materials.html',
                message="Please select a file.",
                message_type="error",
                documents=documents
            )

        if not allowed_file(file.filename):    #allowed_file() checks whether the extension is supported
            return render_template(
                'materials.html',
                message="Unsupported file format.",
                message_type="error",
                documents=documents
            )

        filename = secure_filename(file.filename)     #secure_filename() sanitizes potentially unsafe filename 

        unique_filename = str(uuid.uuid4()) + '_' + filename   #uuid.uuid4() generats unique identifier

        user_folder = os.path.join(
            app.config['UPLOAD_FOLDER'],
            session['email'].encode().hex()          #session['email'] identifies the currently logged in user
        )                                            #endocode().hex() converts the email into a path-safe representation

        os.makedirs(user_folder, exist_ok=True)

        file_path = os.path.join(user_folder, unique_filename)   #os.path.join() combines folder and file names into a path
        file.save(file_path)                                     # saves the uploaded file to the specified location

        file_type = file.filename.rsplit('.', 1)[1].lower()

        conn = sqlite3.connect('learnmate.db')
        conn.execute("PRAGMA foreign_keys = ON")
        cursor = conn.cursor()

        try:
            cursor.execute('''
                INSERT INTO documents (
                    user_id,
                    original_filename,
                    stored_filename,
                    file_type
                )
                VALUES (?, ?, ?, ?)
            ''', (
                session['user_id'],
                file.filename,
                unique_filename,
                file_type
            ))

            conn.commit()

        except sqlite3.Error:
            conn.rollback()
            os.remove(file_path)

            return render_template(
                'materials.html',
                message="Unable to save document details.",
                message_type="error",
                documents=documents
            )

        finally:
            conn.close()

        return render_template(
            'materials.html',
            message="File uploaded successfully!",
            message_type="success",
            documents=get_user_documents(session['user_id'])
        )

    return render_template('materials.html',
                           documents=documents)


#download document
@app.route('/download/<int:document_id>')
def download_document(document_id):

    if 'user_id' not in session:
        return redirect(url_for('login'))

    document = get_document(
        document_id,
        session['user_id']
    )

    if not document:
        abort(404)

    user_folder = os.path.join(
        app.config['UPLOAD_FOLDER'],
        session['email'].encode().hex()
    )

    return send_from_directory(
        user_folder,
        document[1],
        as_attachment=True,
        download_name=document[0]
    )




if __name__ == '__main__':
    app.run(debug=True)
