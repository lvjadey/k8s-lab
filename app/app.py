import base64
import io
import os
import random
import time
from threading import Lock

from fastapi import FastAPI
from pydantic import BaseModel
from PIL import Image, ImageDraw
from prometheus_client import Counter, Gauge, Histogram, generate_latest, CONTENT_TYPE_LATEST
from starlette.responses import Response, JSONResponse

app = FastAPI(title="Stable Diffusion Mock API", version="1.0.0")

REQUESTS = Counter("sd_requests_total", "Total SD requests", ["status"])
FAILURES = Counter("sd_failures_total", "Failed SD requests")
INFLIGHT = Gauge("sd_inflight_requests", "In-flight SD requests")
QUEUE = Gauge("sd_queue_depth", "Synthetic queue depth")
LATENCY = Histogram(
    "sd_request_latency_seconds",
    "SD request latency seconds",
    buckets=(0.1, 0.3, 0.5, 1, 2, 3, 5, 8, 13, 21)
)
GEN_TIME = Histogram(
    "sd_generation_seconds",
    "Synthetic image generation seconds",
    buckets=(0.1, 0.3, 0.5, 1, 2, 3, 5, 8, 13, 21)
)

queue_lock = Lock()
queue_depth = 0

class Txt2ImgRequest(BaseModel):
    prompt: str = "a cute corgi astronaut"
    steps: int = 20
    width: int = 512
    height: int = 512
    sampler_name: str = "Euler a"
    cfg_scale: float = 7.0
    batch_size: int = 1

def _make_fake_image(prompt: str, width: int, height: int) -> str:
    width = max(256, min(width, 768))
    height = max(256, min(height, 768))

    img = Image.new("RGB", (width, height), color=(24, 28, 36))
    draw = ImageDraw.Draw(img)
    draw.text((20, 20), "Stable Diffusion Mock", fill=(255, 255, 255))
    draw.text((20, 60), f"Prompt: {prompt[:80]}", fill=(173, 216, 230))
    draw.text((20, 100), f"Size: {width}x{height}", fill=(200, 200, 200))
    draw.text((20, 140), f"TS: {int(time.time())}", fill=(180, 255, 180))

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("utf-8")

@app.get("/healthz")
def healthz():
    return {"ok": True}

@app.get("/")
def root():
    return {
        "service": "sd-mock",
        "status": "running",
        "routes": ["/healthz", "/metrics", "/sdapi/v1/txt2img"]
    }

@app.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

@app.post("/sdapi/v1/txt2img")
def txt2img(req: Txt2ImgRequest):
    global queue_depth
    start = time.time()

    with queue_lock:
        queue_depth += 1
        QUEUE.set(queue_depth)

    INFLIGHT.inc()
    try:
        area_factor = (req.width * req.height) / (512 * 512)
        batch_factor = max(1, req.batch_size)
        step_factor = max(1, req.steps) / 10.0
        jitter = random.uniform(0.1, 0.8)
        simulated = min(18.0, 0.35 * area_factor * batch_factor * step_factor + jitter)

        GEN_TIME.observe(simulated)
        time.sleep(simulated)

        image_b64 = _make_fake_image(req.prompt, req.width, req.height)
        REQUESTS.labels(status="success").inc()

        return JSONResponse({
            "images": [image_b64],
            "parameters": req.model_dump(),
            "info": {
                "synthetic_latency_seconds": round(simulated, 3),
                "pod_name": os.getenv("HOSTNAME", "unknown")
            }
        })

    except Exception as e:
        FAILURES.inc()
        REQUESTS.labels(status="error").inc()
        return JSONResponse({"error": str(e)}, status_code=500)

    finally:
        elapsed = time.time() - start
        LATENCY.observe(elapsed)
        INFLIGHT.dec()
        with queue_lock:
            queue_depth = max(0, queue_depth - 1)
            QUEUE.set(queue_depth)
