"""Image-generation client with retries. One provider today (OpenAI Images API); the rest of the pipeline only calls generate()."""
import base64, os, random, time
import httpx

class GenerationError(RuntimeError):
    pass

def load_env(path: str = ".env") -> None:
    """Read KEY=VALUE lines from .env into os.environ (python-dotenv if installed, tiny fallback otherwise). Never overrides real env vars."""
    try:
        from dotenv import load_dotenv
        load_dotenv(path); return
    except ImportError:
        pass
    p = os.path.join(os.getcwd(), path)
    if os.path.isfile(p):
        for line in open(p, encoding="utf-8"):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))

def generate(prompt: str, style: dict, quality: str | None = None, transparent: bool = False, log=print) -> bytes:
    """Return PNG bytes. Retries 429 / 5xx / network errors with exponential backoff + jitter (honours Retry-After)."""
    key = os.environ.get("OPENAI_API_KEY")
    if not key:
        raise GenerationError("OPENAI_API_KEY is not set (put it in .env, see .env.example)")
    model = os.environ.get("MASCOT_IMAGE_MODEL") or style["model"]
    body = {"model": model, "prompt": prompt, "size": style["size"], "quality": quality or style["quality"], "n": 1}
    if transparent:
        body["background"] = "transparent"; body["output_format"] = "png"
    tries = int(style["retries"])
    for attempt in range(1, tries + 1):
        wait = None
        try:
            r = httpx.post("https://api.openai.com/v1/images/generations", json=body,
                           headers={"Authorization": f"Bearer {key}"}, timeout=style["request_timeout_seconds"])
            if r.status_code == 200:
                item = r.json()["data"][0]
                if item.get("b64_json"):
                    return base64.b64decode(item["b64_json"])
                if item.get("url"):
                    return httpx.get(item["url"], timeout=60).content
                raise GenerationError("response had no image data")
            if r.status_code in (429, 500, 502, 503, 504):
                ra = r.headers.get("retry-after")
                wait = float(ra) if ra and ra.replace(".", "", 1).isdigit() else None
                reason = f"HTTP {r.status_code}"
            else:   # 400 (bad prompt / policy), 401, 403, ...: retrying will not help
                raise GenerationError(f"HTTP {r.status_code}: {r.text[:400]}")
        except (httpx.TimeoutException, httpx.TransportError) as e:
            reason = f"network error {type(e).__name__}"
        if attempt == tries:
            raise GenerationError(f"gave up after {tries} attempts ({reason})")
        if wait is None:
            wait = min(style["backoff_max_seconds"], style["backoff_base_seconds"] * 2 ** (attempt - 1)) * random.uniform(0.75, 1.25)
        log(f"  {reason}; retry {attempt}/{tries - 1} in {wait:.0f}s")
        time.sleep(wait)
    raise GenerationError("unreachable")
