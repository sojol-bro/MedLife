"""Local Docker demo. Keeps credentials and the Postgres volume across runs."""
import os
from pathlib import Path
import secrets
import subprocess
import shutil

os.chdir(Path(__file__).resolve().parent)
if not shutil.which("docker"):
    raise SystemExit("Start Docker Desktop or follow README.md for manual setup.")
env_path = Path(".env.medlife")
if not env_path.exists():
    with env_path.open("x", encoding="utf8") as file:
        for key in ("SECRET","PASSWORD","DEMO"):
            file.write(f"MEDLIFE_{key}={secrets.token_hex(30 if key=='SECRET' else 10)}\n")
values = dict(line.split("=",1) for line in env_path.read_text().splitlines() if "=" in line and not line.lstrip().startswith("#"))
subprocess.run(["docker","compose","--env-file",str(env_path),"up","--build","-d","--wait"],check=True,env={**os.environ, **{k:v for k,v in values.items() if k.startswith("MEDLIFE_")}})
print("Open http://localhost:5173")
print("Sign in with patient@medlife.test or doctor@medlife.test")
print("Local fictional accounts use this password", values["MEDLIFE_DEMO"])
