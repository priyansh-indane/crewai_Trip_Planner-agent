import base64
import html
import json
import os
import queue
import re
import smtplib
import threading
from email.message import EmailMessage
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from crew import TripRequest, run_trip_crew

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"

app = FastAPI(title="Trip Planner")
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


def format_sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


@app.get("/health")
def health():
    return {"status": "ok"}


# A normal "def" lets FastAPI run the slow crew in a separate thread
@app.post("/plan")
def create_plan(trip: TripRequest):
    try:
        trip_plan = run_trip_crew(trip)
        return {
            "plan": trip_plan.model_dump(),
            "markdown": trip_plan.to_markdown(),
        }
    except Exception as error:
        print(error)
        raise HTTPException(500, "Couldn't create the plan. Check the terminal.")


@app.post("/plan/stream")
def stream_plan(trip: TripRequest):
    event_queue: queue.Queue[tuple[str, dict] | None] = queue.Queue()

    def worker() -> None:
        try:
            trip_plan = run_trip_crew(
                trip,
                on_progress=lambda payload: event_queue.put(("progress", payload)),
            )
            event_queue.put((
                "result",
                {
                    "plan": trip_plan.model_dump(),
                    "markdown": trip_plan.to_markdown(),
                },
            ))
        except Exception as error:
            print(error)
            event_queue.put((
                "error",
                {"detail": "Couldn't create the plan. Check the terminal."},
            ))
        finally:
            event_queue.put(None)

    threading.Thread(target=worker, daemon=True).start()

    def event_generator():
        while True:
            item = event_queue.get()
            if item is None:
                break
            event_name, payload = item
            yield format_sse(event_name, payload)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


class EmailSummaryRequest(BaseModel):
    to_email: str = Field(min_length=5, max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    subject: str = Field(default="Your Trip Plan Summary", min_length=1, max_length=200)
    markdown: str = Field(min_length=1, max_length=100_000)
    pdf_base64: str = Field(default="", max_length=15_000_000)
    pdf_filename: str = Field(default="trip-plan.pdf", max_length=120)


def send_email_summary(req: EmailSummaryRequest) -> None:
    host = os.getenv("SMTP_HOST", "smtp.gmail.com").strip()
    port = int(os.getenv("SMTP_PORT", "587").strip())
    user = os.getenv("SMTP_USER", "").strip()
    password = os.getenv("SMTP_PASSWORD", "").strip()
    sender = os.getenv("SMTP_FROM", user).strip()

    if not user or not password or not sender:
        raise ValueError(
            "SMTP is not configured. Set SMTP_USER, SMTP_PASSWORD, and SMTP_FROM in .env."
        )

    msg = EmailMessage()
    msg["Subject"] = req.subject
    msg["From"] = sender
    msg["To"] = req.to_email

    if req.pdf_base64:
        msg.set_content(
            f"{req.subject}\n\nYour formatted trip plan is attached as a PDF.\n\nSent from AI Trip Planner Agent."
        )
        msg.add_alternative(
            f"""\
            <html>
              <body style="font-family: system-ui, -apple-system, 'Segoe UI', sans-serif; color: #182328; line-height: 1.6; max-width: 600px; margin: 0 auto; padding: 24px;">
                <h2 style="color: #0b6e75; margin-top: 0;">{html.escape(req.subject)}</h2>
                <p>Your formatted trip plan is attached to this email as a PDF.</p>
                <p style="font-size: 12px; color: #5a6b73; margin-top: 24px;">Sent from AI Trip Planner Agent</p>
              </body>
            </html>
            """,
            subtype="html",
        )
        raw_b64 = req.pdf_base64.split(",", 1)[-1]
        pdf_bytes = base64.b64decode(raw_b64)
        safe_name = re.sub(r"[^a-zA-Z0-9._-]+", "-", req.pdf_filename).strip("-") or "trip-plan.pdf"
        if not safe_name.lower().endswith(".pdf"):
            safe_name += ".pdf"
        msg.add_attachment(pdf_bytes, maintype="application", subtype="pdf", filename=safe_name)
    else:
        msg.set_content(req.markdown)
        escaped = html.escape(req.markdown)
        msg.add_alternative(
            f"""\
            <html>
              <body style="font-family: system-ui, -apple-system, 'Segoe UI', sans-serif; color: #182328; line-height: 1.6; max-width: 720px; margin: 0 auto; padding: 24px;">
                <h2 style="color: #0b6e75; margin-top: 0;">{html.escape(req.subject)}</h2>
                <pre style="white-space: pre-wrap; font-family: inherit; background: #f4f7f8; border: 1px solid #dce4e7; border-radius: 10px; padding: 16px;">{escaped}</pre>
                <p style="font-size: 12px; color: #5a6b73; margin-top: 16px;">Sent from AI Trip Planner Agent</p>
              </body>
            </html>
            """,
            subtype="html",
        )

    with smtplib.SMTP(host, port, timeout=20) as server:
        server.starttls()
        server.login(user, password)
        server.send_message(msg)


@app.post("/email")
def email_plan(req: EmailSummaryRequest):
    try:
        send_email_summary(req)
        return {"status": "sent", "to": req.to_email}
    except ValueError as error:
        raise HTTPException(400, str(error))
    except Exception as error:
        print(error)
        raise HTTPException(500, "Couldn't send the email. Check SMTP settings in .env and terminal logs.")


@app.get("/", response_class=FileResponse)
def home():
    return FileResponse(STATIC_DIR / "index.html")
