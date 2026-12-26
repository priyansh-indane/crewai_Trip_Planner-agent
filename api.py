import json
import queue
import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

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


@app.get("/", response_class=FileResponse)
def home():
    return FileResponse(STATIC_DIR / "index.html")
