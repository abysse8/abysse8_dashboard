import os
import json
import uuid
import shutil
import subprocess
import queue
import threading
from pathlib import Path
from datetime import datetime

import paho.mqtt.client as mqtt
from openai import OpenAI

from cv_engine import build_cv_tex

BROKER_HOST = os.environ.get("MQTT_HOST", "localhost")
BROKER_PORT = int(os.environ.get("MQTT_PORT", 1883))
MQTT_USER = os.environ.get("MQTT_USER", "abysse8")
MQTT_PASS = os.environ.get("MQTT_PASS", "")

OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", "")
OPENAI_MODEL = os.environ.get("OPENAI_MODEL", "gpt-4.1-mini")
PDFLATEX = os.environ.get("PDFLATEX_PATH", "pdflatex")

CONTEXT_DIR = Path(os.environ.get("CONTEXT_DIR", Path.home() / "Documents/CoverAi/context"))
WORKDIR = Path(os.environ.get("WORKDIR", "/tmp/coverai_workdir"))
ARTIFACTS_DIR = Path(__file__).resolve().parent.parent.parent / "web" / "artifacts"
ARTIFACTS_URL_BASE = os.environ.get("ARTIFACTS_URL_BASE", "http://192.168.0.198:8080/artifacts")

ASSET_FILENAMES = ["photo.jpg", "logo_cefipa.png", "logo_cesi.png"]
COVERAI_SOURCE = Path.home() / "Documents/CoverAi"

WORKDIR.mkdir(parents=True, exist_ok=True)
ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)

OUTPUT_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "letter":    {"type": "string"},
        "objective": {"type": "string"},
        "apl_items": {"type": "array", "items": {"type": "string"}},
        "skills": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "languages": {"type": "array", "items": {"type": "string"}},
                "embedded":  {"type": "array", "items": {"type": "string"}},
                "tools":     {"type": "array", "items": {"type": "string"}},
            },
            "required": ["languages", "embedded", "tools"],
        },
        "notes": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["letter", "objective", "apl_items", "skills", "notes"],
}

jobs: dict = {}
job_queue: queue.Queue = queue.Queue()
client_openai = OpenAI(api_key=OPENAI_API_KEY) if OPENAI_API_KEY else None


def log(msg: str) -> None:
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


def load_context_text(max_chars: int = 9000) -> list:
    docs = []
    if not CONTEXT_DIR.exists():
        return docs
    try:
        from pypdf import PdfReader
        has_pypdf = True
    except ImportError:
        has_pypdf = False

    for path in sorted(CONTEXT_DIR.iterdir()):
        if not path.is_file() or path.name.startswith("."):
            continue
        try:
            if path.suffix.lower() == ".pdf" and has_pypdf:
                reader = PdfReader(str(path))
                text = "\n\n".join(p.extract_text() or "" for p in reader.pages).strip()
            elif path.suffix.lower() in [".txt", ".md", ".tex", ".json"]:
                text = path.read_text(encoding="utf-8", errors="ignore")
            else:
                continue
            if text.strip():
                docs.append({"filename": path.name, "text": text[:max_chars]})
        except Exception as e:
            log(f"context read error {path.name}: {e}")
    return docs


def copy_assets(job_dir: Path) -> None:
    for filename in ASSET_FILENAMES:
        for base in [COVERAI_SOURCE, CONTEXT_DIR]:
            src = base / filename
            if src.exists():
                shutil.copy(src, job_dir / filename)
                break


def compile_pdf(cv_tex: str, job_id: str) -> Path | None:
    job_dir = WORKDIR / job_id
    job_dir.mkdir(parents=True, exist_ok=True)
    (job_dir / "CV.tex").write_text(cv_tex, encoding="utf-8")
    copy_assets(job_dir)

    cmd = [PDFLATEX, "-interaction=nonstopmode", "CV.tex"]
    subprocess.run(cmd, cwd=job_dir, capture_output=True)
    result = subprocess.run(cmd, cwd=job_dir, capture_output=True)

    pdf = job_dir / "CV.pdf"
    if pdf.exists():
        dest = ARTIFACTS_DIR / f"{job_id}.pdf"
        shutil.copy(pdf, dest)
        return dest

    log(f"pdflatex failed:\n{result.stdout.decode()[-2000:]}")
    return None


def generate_with_openai(payload: dict) -> dict:
    system_prompt = (
        "Tu es CoverAI, un assistant de candidature pour stages en systèmes embarqués et IA appliquée.\n"
        "Tu dois produire uniquement des données sémantiques minimales en JSON.\n"
        "Tu ne dois jamais produire de commande LaTeX.\n"
        "Utilise uniquement les faits présents dans les documents de contexte et dans l'offre.\n"
        "N'invente pas d'expérience, d'école, de diplôme, de date, de compétence ou de projet.\n"
        "La lettre doit être directe, crédible, courte, sans phrases creuses.\n"
        "L'objectif doit tenir en une phrase."
    )
    response = client_openai.responses.create(
        model=OPENAI_MODEL,
        input=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
        ],
        text={"format": {"type": "json_schema", "name": "coverai_output", "schema": OUTPUT_SCHEMA, "strict": True}},
        store=False,
    )
    return json.loads(response.output_text)


def process_job(job_id: str, mqtt_client: mqtt.Client) -> None:
    job = jobs.get(job_id, {})
    offer = job.get("offer", "")
    company = job.get("company", "")
    role = job.get("role", "")
    language = job.get("language", "fr")

    base = f"bus/coverai/jobs/{job_id}"
    pub = lambda topic, msg: mqtt_client.publish(topic, msg, retain=True, qos=1)

    if not offer:
        pub(f"{base}/status", "failed")
        pub(f"{base}/result/error", "no offer text received")
        return

    try:
        log(f"[{job_id}] generating with OpenAI...")
        pub(f"{base}/status", "processing")

        context = load_context_text()
        payload = {
            "company": company,
            "role_title": role,
            "language": language,
            "job_offer_text": offer[:6000],
            "context_documents": context,
        }

        result = generate_with_openai(payload)
        cv_tex = build_cv_tex(result, company, role)

        log(f"[{job_id}] compiling PDF...")
        pdf_path = compile_pdf(cv_tex, job_id)

        if pdf_path:
            url = f"{ARTIFACTS_URL_BASE}/{job_id}.pdf"
            pub(f"{base}/result/pdf_url", url)
            pub(f"{base}/status", "completed")
            log(f"[{job_id}] done → {url}")
        else:
            pub(f"{base}/status", "failed")
            pub(f"{base}/result/error", "pdflatex compilation failed")

    except Exception as e:
        log(f"[{job_id}] error: {e}")
        pub(f"{base}/status", "failed")
        pub(f"{base}/result/error", str(e))

    finally:
        jobs.pop(job_id, None)


def on_connect(client, userdata, flags, rc, properties=None):
    if rc == 0:
        log("connected to broker")
        client.subscribe("bus/coverai/jobs/#", qos=1)
        log("subscribed to bus/coverai/jobs/#")
    else:
        log(f"connection failed rc={rc}")


def on_message(client, userdata, msg):
    topic = msg.topic
    payload = msg.payload.decode("utf-8", errors="ignore").strip()

    parts = topic.split("/")
    # bus/coverai/jobs/<job-id>/<field>
    if len(parts) < 5:
        return

    job_id = parts[3]
    field = parts[4]

    if job_id not in jobs:
        jobs[job_id] = {}

    if field in ("offer", "company", "role", "language"):
        jobs[job_id][field] = payload

    elif field == "status" and payload == "requested":
        log(f"[{job_id}] job requested")
        job_queue.put((job_id, client))


def worker_loop():
    while True:
        job_id, mqtt_client = job_queue.get()
        process_job(job_id, mqtt_client)


if __name__ == "__main__":
    threading.Thread(target=worker_loop, daemon=True).start()

    mqttc = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    mqttc.username_pw_set(MQTT_USER, MQTT_PASS)
    mqttc.on_connect = on_connect
    mqttc.on_message = on_message

    log(f"connecting to {BROKER_HOST}:{BROKER_PORT}...")
    mqttc.connect(BROKER_HOST, BROKER_PORT, keepalive=60)
    mqttc.loop_forever()
