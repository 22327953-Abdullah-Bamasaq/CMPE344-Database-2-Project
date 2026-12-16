"""
Set (or reset) a user's password from the command line.

    python set_password.py admin@example.com MyNewPassword
    python set_password.py --all MyNewPassword      # every account that has no password yet

Run it from the project folder (it reads the same .env file as app.py).
"""
import os
import sys

from dotenv import load_dotenv
from supabase import create_client
from werkzeug.security import generate_password_hash

load_dotenv()
load_dotenv('.env.txt')

url = os.environ.get("SUPABASE_URL", "")
key = os.environ.get("SUPABASE_KEY", "")
if not url or not key:
    sys.exit("ERROR: SUPABASE_URL / SUPABASE_KEY are missing in your .env file")

if len(sys.argv) != 3:
    sys.exit(__doc__)

target, password = sys.argv[1], sys.argv[2]
if len(password) < 6:
    sys.exit("ERROR: the password must have at least 6 characters")

supabase = create_client(url, key)
hashed = generate_password_hash(password)

if target == "--all":
    rows = supabase.table("profiles").select("profile_id, email").is_("password_hash", "null").execute().data
    for row in rows:
        supabase.table("profiles").update({"password_hash": hashed}).eq("profile_id", row["profile_id"]).execute()
        print("password set for", row["email"])
    print(f"Done: {len(rows)} account(s) updated.")
else:
    res = supabase.table("profiles").update({"password_hash": hashed}).eq("email", target.strip().lower()).execute()
    print("password set for", target) if res.data else sys.exit("ERROR: no user with this email")
