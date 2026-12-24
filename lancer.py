"""Lance l'API et l'interface ensemble. Ctrl+C arrête les deux."""
import os
import socket
import subprocess
import sys
import time
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent
API = "http://127.0.0.1:8000"


def check_port(port: int):
    with socket.socket() as connection:
        connection.settimeout(1)
        if connection.connect_ex(("127.0.0.1", port)) == 0:
            sys.exit(f"Le port {port} est déjà utilisé, sans doute par une autre copie de FraudShield. "
                     "Fermez-la (ou arrêtez Docker), puis recommencez.")


def main():
    check_port(8000)
    check_port(8501)
    env = os.environ | {"PYTHONPATH": str(ROOT / "src"), "FRAUDSHIELD_API": API}
    api = subprocess.Popen([sys.executable, "-m", "uvicorn", "fraudshield.api:app", "--port", "8000",
                            "--log-level", "warning"], cwd=ROOT, env=env)
    interface = None
    try:
        for _ in range(120):
            if api.poll() is not None:
                sys.exit("L'API n'a pas démarré. Lisez le message d'erreur ci-dessus.")
            try:
                urlopen(API + "/sante", timeout=2)
                break
            except (URLError, OSError):
                time.sleep(0.5)
        else:
            sys.exit("L'API met trop de temps à démarrer. Recommencez.")
        print("FraudShield s'ouvre dans le navigateur : http://localhost:8501", flush=True)
        print("Pour arrêter, appuyez sur Ctrl+C.", flush=True)
        interface = subprocess.Popen([sys.executable, "-m", "streamlit", "run",
                                      "src/fraudshield/interface.py"], cwd=ROOT, env=env)
        interface.wait()
    except KeyboardInterrupt:
        pass
    finally:
        for process in (interface, api):
            if process and process.poll() is None:
                process.terminate()


if __name__ == "__main__":
    main()
