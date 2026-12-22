"""Translation backends: Ollama, OpenAI-compatible endpoints, optional Argos, mock.

Everything here uses the Python standard library. Remote calls only happen when the user
explicitly configures a remote endpoint; API keys are never logged and never sent back to
the browser.
"""
import json
import re
import time
import urllib.error
import urllib.request

from . import engine as _engine

_LINE_RE = re.compile(r"^(\d+)\| ?(.*)$", re.M)


class BackendError(Exception):
    pass


def http_json(url, payload=None, headers=None, proxy=None, timeout=600, method=None, direct=False):
    """POST/GET JSON. direct=True ignores any system proxy (used for localhost)."""
    if not str(url).lower().startswith(("http://", "https://")):
        raise BackendError("invalid URL (only http:// and https:// are supported)")
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=data, method=method or ("POST" if data else "GET"))
    req.add_header("Content-Type", "application/json")
    req.add_header("Accept", "application/json")
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    if direct:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    elif proxy:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({"http": proxy, "https": proxy}))
    else:
        opener = urllib.request.build_opener()
    try:
        with opener.open(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")[:300]
        raise BackendError("HTTP %d: %s" % (e.code, body))
    except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as e:
        raise BackendError("connection failed: %s" % e)
    except ValueError as e:
        raise BackendError("server returned invalid JSON: %s" % e)


def _is_local(url):
    u = str(url or "").lower()
    return u.startswith(("http://127.0.0.1", "http://localhost", "http://[::1]", "https://127.0.0.1",
                         "https://localhost", "http://0.0.0.0"))


def _retry(fn, tries=3, delay=1.0):
    tries = max(1, int(tries))
    delay = max(0.05, float(delay))
    for n in range(tries):
        try:
            return fn()
        except BackendError as e:
            msg = str(e)
            # 4xx errors are not transient (except 429); do not retry them.
            if msg.startswith("HTTP 4") and not msg.startswith("HTTP 429"):
                raise
            if n < tries - 1:
                time.sleep(delay)
                delay *= 2
                continue
            raise


class Ollama:
    name = "ollama"

    def __init__(self, url="http://127.0.0.1:11434", model="gemma3:4b", num_ctx=8192,
                 temperature=0.2, timeout=600, retries=3, **_):
        self.url = str(url or "http://127.0.0.1:11434").rstrip("/")
        self.model = model
        self.num_ctx = int(num_ctx or 8192)
        self.temperature = float(temperature if temperature is not None else 0.2)
        self.timeout = float(timeout or 600)
        self.retries = int(retries if retries is not None else 3)

    def chat(self, system, user):
        if not self.model:
            raise BackendError("Ollama model is not set")
        payload = {"model": self.model, "stream": False, "format": "json",
                   "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                   "options": {"temperature": self.temperature, "num_ctx": self.num_ctx}}
        payload["think"] = False  # reasoning output would only slow translation down
        try:
            r = _retry(lambda: http_json(self.url + "/api/chat", payload, timeout=self.timeout, direct=True),
                       self.retries)
        except BackendError as e:
            if "think" not in str(e):
                raise
            payload.pop("think", None)
            r = _retry(lambda: http_json(self.url + "/api/chat", payload, timeout=self.timeout, direct=True),
                       self.retries)
        msg = r.get("message", {}) or {}
        return msg.get("content") or msg.get("thinking") or ""  # some reasoning models fill only "thinking"

    def list_models(self, timeout=6):
        r = http_json(self.url + "/api/tags", timeout=timeout, method="GET", direct=True)
        out = []
        for m in r.get("models") or []:
            if isinstance(m, dict) and m.get("name"):
                out.append({"id": m["name"], "size": m.get("size"), "modified_at": m.get("modified_at", ""),
                            "family": (m.get("details") or {}).get("family", "")})
        return sorted(out, key=lambda m: m["id"])


class OpenAICompat:
    name = "openai"

    def __init__(self, base_url="", api_key="", model="", proxy="", temperature=0.2,
                 timeout=300, retries=3, **_):
        self.base = str(base_url or "").rstrip("/")
        self.key = api_key or ""
        self.model = model
        self.proxy = proxy or None
        self.temperature = float(temperature if temperature is not None else 0.2)
        self.timeout = float(timeout or 300)
        self.retries = int(retries if retries is not None else 3)

    def _headers(self):
        return {"Authorization": "Bearer " + self.key} if self.key else {}

    def chat(self, system, user):
        if not self.base or not self.model:
            raise BackendError("base_url / model not set")
        payload = {"model": self.model, "temperature": self.temperature,
                   "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
        r = _retry(lambda: http_json(self.base + "/chat/completions", payload, self._headers(),
                                     self.proxy, self.timeout), self.retries)
        try:
            return r["choices"][0]["message"]["content"] or ""
        except (KeyError, IndexError, TypeError):
            raise BackendError("unexpected response: %s" % str(r)[:200])

    def list_models(self, timeout=6):
        if not self.base:
            raise BackendError("base_url is not set")
        r = http_json(self.base + "/models", headers=self._headers(), proxy=self.proxy,
                      timeout=timeout, method="GET", direct=_is_local(self.base))
        out = []
        for m in r.get("data") or []:
            if isinstance(m, dict) and m.get("id"):
                out.append({"id": m["id"], "owned_by": m.get("owned_by", "")})
        return sorted(out, key=lambda m: m["id"])


class Argos:
    """Optional offline neural translator using a locally installed argostranslate package."""
    name = "argos"

    def __init__(self, from_code="en", target="fa", **kwargs):
        self.from_code = (from_code or "en").strip().lower()
        self.target = (target or "fa").strip().lower()

    def available(self):
        try:
            from argostranslate import translate  # noqa: F401
            return True
        except Exception:
            return False

    def _translation(self, from_code):
        from argostranslate import translate as at
        if from_code != "auto":
            return at.get_translation_from_codes(from_code, self.target)
        installed = at.get_installed_languages()
        to_lang = next((l for l in installed if getattr(l, "code", "") == self.target), None)
        if to_lang is None:
            raise BackendError("Argos language pack for '%s' is not installed" % self.target)
        for lang in installed:
            if lang.code == self.target:
                continue
            try:
                tr = lang.get_translation(to_lang)
                if tr is not None:
                    return tr
            except Exception:
                continue
        raise BackendError("no installed Argos language pair targets '%s'" % self.target)

    def chat(self, system, user):
        try:
            from argostranslate import translate as _at  # noqa: F401
        except Exception:
            raise BackendError("Argos Translate is not installed. Install it with pip (optional) and download a "
                               "language package; HomiTranslate never installs packages automatically.")
        lines = user.split("### LINES")[-1]
        items = []
        cache = {}
        for m in _LINE_RE.finditer(lines):
            n, text = int(m.group(1)), m.group(2)
            if not text.strip():
                items.append({"id": n, "t": text})
                continue
            if text not in cache:
                try:
                    tr = self._translation(self.from_code)
                    cache[text] = tr.translate(text) or ""
                except BackendError:
                    raise
                except Exception as e:
                    raise BackendError("Argos translation failed: %s" % e)
            items.append({"id": n, "t": cache[text]})
        return json.dumps({"items": items}, ensure_ascii=False)


class Mock:
    """Toy translator for demos/tests: wraps each text in guillemets. Never calls the network."""
    name = "mock"

    def __init__(self, **_):
        pass

    def chat(self, system, user):
        items = []
        for m in _LINE_RE.finditer(user.split("### LINES")[-1]):
            items.append({"id": int(m.group(1)), "t": "«%s»" % m.group(2)})
        return json.dumps({"items": items}, ensure_ascii=False)


def make_backend(cfg):
    kind = str(cfg.get("backend", "ollama") or "ollama").lower()
    temp = cfg.get("temperature", 0.2)
    timeout = cfg.get("timeout", 600)
    retries = cfg.get("retries", 3)
    if kind == "mock":
        return Mock()
    if kind == "argos":
        return Argos(**(cfg.get("argos") or {}), target=cfg.get("target", "fa"))
    if kind in ("llamacpp", "llama_cpp", "llama.cpp"):
        c = dict(cfg.get("llamacpp") or {})
        c.setdefault("temperature", temp)
        c.setdefault("timeout", min(float(timeout or 600), 600))
        c.setdefault("retries", retries)
        return OpenAICompat(**c)
    if kind == "openai":
        c = dict(cfg.get("openai") or {})
        c.setdefault("temperature", temp)
        c.setdefault("timeout", timeout)
        c.setdefault("retries", retries)
        return OpenAICompat(**c)
    c = dict(cfg.get("ollama") or {})
    c.setdefault("temperature", temp)
    c.setdefault("timeout", timeout)
    c.setdefault("retries", retries)
    return Ollama(**c)


def test_backend(backend, timeout_msg=""):
    """Send one tiny translation request to verify a backend works. Returns sample text."""
    system = ("You are a localization translator. Translate each numbered line. "
              'Answer JSON only: {"items":[{"id":1,"t":"..."}]}')
    reply = backend.chat(system, "### LINES\n1| Hello")
    parsed = _engine.parse_items(reply)
    if 1 not in parsed or not str(parsed[1]).strip():
        raise BackendError("model answered, but not in the expected JSON format%s: %s" %
                           (timeout_msg, (reply or "")[:120]))
    return str(parsed[1])
