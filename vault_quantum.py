import os
import io
import getpass
from flask import Flask, send_file, render_template_string, abort, request, redirect, url_for
from werkzeug.utils import secure_filename
from PIL import Image
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

app = Flask(__name__)

VAULT_DIR = "encrypted_vault"
SALT_FILE = "vault.salt"
os.makedirs(VAULT_DIR, exist_ok=True)

IMAGE_EXTS = {'.jpg', '.jpeg', '.png', '.webp', '.gif'}
VIDEO_EXTS = {'.mp4', '.webm', '.ogg'}

VAULT_KEY = None 

HTML_TEMPLATE = """
<!DOCTYPE html>
<html>
<head><title>Local Vault</title></head>
<body style="background: #121212; color: white; font-family: sans-serif;">
    <h2>Secure Vault</h2>
    
    <div style="margin-bottom: 20px; padding: 15px; border: 1px solid #333; display: inline-block;">
        <h3>Add to Vault</h3>
        <form action="/upload" method="post" enctype="multipart/form-data">
            <input type="file" name="file" required style="color: white;">
            <button type="submit">Encrypt & Store</button>
        </form>
    </div>

    <div style="display: flex; flex-wrap: wrap; gap: 10px;">
        {% for file in files %}
            <div style="border: 1px solid #333; padding: 10px; text-align: center;">
                {% if file.type == 'video' %}
                    <video width="200" controls preload="none">
                        <source src="/file/{{ file.name }}">
                    </video>
                {% elif file.type == 'image' %}
                    <a href="/file/{{ file.name }}" target="_blank">
                        <img src="/thumb/{{ file.name }}" width="200">
                    </a>
                {% else %}
                    <a href="/file/{{ file.name }}" target="_blank" style="color: #4da6ff;">View File</a>
                {% endif %}
                <br>
                <small style="word-break: break-all;">{{ file.name }}</small>
                <br><br>
                <a href="/export/{{ file.name }}" style="color: #00cc66; text-decoration: none; border: 1px solid #00cc66; padding: 2px 5px;">Export</a>
            </div>
        {% endfor %}
    </div>
</body>
</html>
"""

def get_or_create_salt():
    if os.path.exists(SALT_FILE):
        with open(SALT_FILE, "rb") as f:
            return f.read()
    salt = os.urandom(16)
    with open(SALT_FILE, "wb") as f:
        f.write(salt)
    return salt

def derive_key(password: str, salt: bytes) -> bytes:
    kdf = Scrypt(
        salt=salt,
        length=32,
        n=2**14,
        r=8,
        p=1,
    )
    return kdf.derive(password.encode())

def get_decrypted_bytes(filename):
    filepath = os.path.join(VAULT_DIR, filename + ".enc")
    if not os.path.exists(filepath):
        abort(404)
        
    with open(filepath, "rb") as f:
        file_data = f.read()
        
    nonce = file_data[:12]
    ciphertext = file_data[12:]
    
    aesgcm = AESGCM(VAULT_KEY)
    try:
        return aesgcm.decrypt(nonce, ciphertext, None)
    except Exception:
        abort(403) 

@app.route("/")
def index():
    file_list = []
    for f in os.listdir(VAULT_DIR):
        if f.endswith(".enc"):
            original_name = f[:-4]
            ext = os.path.splitext(original_name)[1].lower()
            
            if ext in IMAGE_EXTS:
                ftype = 'image'
            elif ext in VIDEO_EXTS:
                ftype = 'video'
            else:
                ftype = 'other'
                
            file_list.append({'name': original_name, 'type': ftype})
            
    return render_template_string(HTML_TEMPLATE, files=file_list)

@app.route("/upload", methods=["POST"])
def upload_file():
    if 'file' not in request.files:
        abort(400)
    file = request.files['file']
    if file.filename == '':
        abort(400)

    filename = secure_filename(file.filename)
    if filename == '':
        abort(400)  # filename was nothing but unsafe/unsupported characters

    # Read directly into RAM, encrypt, and write. No temp files.
    file_data = file.read()
    aesgcm = AESGCM(VAULT_KEY)
    nonce = os.urandom(12)
    ciphertext = aesgcm.encrypt(nonce, file_data, None)
    
    with open(os.path.join(VAULT_DIR, filename + ".enc"), "wb") as f:
        f.write(nonce + ciphertext)
        
    return redirect(url_for('index'))

@app.route("/export/<filename>")
def export_file(filename):
    try:
        decrypted_data = get_decrypted_bytes(filename)
        # as_attachment=True forces the browser to download the file
        return send_file(io.BytesIO(decrypted_data), download_name=filename, as_attachment=True)
    except Exception:
        abort(500)

@app.route("/file/<filename>")
def serve_file(filename):
    try:
        decrypted_data = get_decrypted_bytes(filename)
        return send_file(io.BytesIO(decrypted_data), download_name=filename)
    except Exception:
        abort(500)

@app.route("/thumb/<filename>")
def serve_thumb(filename):
    try:
        decrypted_data = get_decrypted_bytes(filename)
        image = Image.open(io.BytesIO(decrypted_data))
        image.thumbnail((200, 200))
        
        thumb_io = io.BytesIO()
        image.save(thumb_io, format='WEBP')
        thumb_io.seek(0)
        return send_file(thumb_io, mimetype="image/webp")
    except Exception:
        abort(500)

if __name__ == "__main__":
    salt = get_or_create_salt()
    pwd = getpass.getpass("Enter Vault Password: ")
    
    VAULT_KEY = derive_key(pwd, salt)
    
    print("Vault running at http://127.0.0.1:5000")
    app.run(port=5000)
