"""Provider registry: what can translate, how private it is, and how to test it.

Providers are local-first. ``ollama``, ``llamacpp`` (any OpenAI-compatible server on your
machine), ``argos`` (optional Python package), ``manual`` (external LLM, packets) and
``mock`` (demo) keep text on the device. ``openai`` sends text to the endpoint the user
explicitly configured, including remote cloud APIs.
"""
import importlib.util
import time

from . import backends, profiles

PROVIDERS = {
    "ollama": {
        "id": "ollama", "name": "Ollama", "kind": "local-http", "offline": True, "manual": False,
        "config_key": "ollama", "needs_model": True,
        "privacy": "Local only: requests go to the Ollama URL (default 127.0.0.1:11434).",
        "description": "Runs open models such as Gemma, Qwen or Llama locally through Ollama.",
        "setup": "Install Ollama separately and download a model in a terminal (for example: ollama pull qwen2.5:7b-instruct).",
    },
    "llamacpp": {
        "id": "llamacpp", "name": "llama.cpp server (OpenAI-compatible)", "kind": "local-http",
        "offline": True, "manual": False, "config_key": "llamacpp", "needs_model": True,
        "privacy": "Local only when pointed at 127.0.0.1; check the URL if you change it.",
        "description": "Connect to llama-server or any OpenAI-compatible server you run yourself (LM Studio, vLLM, ...).",
        "setup": "Start the server with your GGUF model, then set the base URL (normally http://127.0.0.1:8080/v1).",
    },
    "openai": {
        "id": "openai", "name": "Remote OpenAI-compatible API", "kind": "remote-http",
        "offline": False, "manual": False, "config_key": "openai", "needs_model": True,
        "privacy": "Text leaves this device and is sent to the endpoint you configured. Your API key is stored locally only.",
        "description": "Any /v1/chat/completions endpoint (cloud providers or a self-hosted gateway).",
        "setup": "Set base URL, model and API key in Settings. Requires internet and may cost money.",
    },
    "argos": {
        "id": "argos", "name": "Argos Translate (optional)", "kind": "local-python", "offline": True,
        "manual": False, "config_key": "argos", "needs_model": False,
        "privacy": "Fully offline; runs in-process if the optional argostranslate package is installed.",
        "description": "Offline neural translation models; weaker on game tone than LLMs, useful as a free baseline.",
        "setup": "Install argostranslate with pip and download the en->fa language package yourself. Not bundled.",
    },
    "manual": {
        "id": "manual", "name": "Manual packets (external LLM)", "kind": "manual", "offline": True,
        "manual": True, "config_key": "manual", "needs_model": False,
        "privacy": "Fully offline: you copy prompt packets into any external chat and paste the JSON answer back.",
        "description": "No local model? Export numbered packets, translate them anywhere, paste answers back.",
        "setup": "Nothing to install. Use the Translation Editor's manual packet tools or the manual CLI.",
    },
    "mock": {
        "id": "mock", "name": "Demo / test (mock)", "kind": "builtin", "offline": True, "manual": False,
        "config_key": "mock", "needs_model": False,
        "privacy": "No network at all. Produces dummy «...» text for demos and tests.",
        "description": "Verifies the workflow without a model. Never use it for a real translation.",
        "setup": "Built in.",
    },
}

ALIASES = {"llama_cpp": "llamacpp", "llama.cpp": "llamacpp", "llama": "llamacpp"}


def canonical(pid):
    pid = str(pid or "ollama").strip().lower()
    return ALIASES.get(pid, pid)


def get_provider(pid):
    key = canonical(pid)
    if key not in PROVIDERS:
        raise ValueError("unknown provider: %s" % pid)
    return dict(PROVIDERS[key])


def list_profiles_brief():
    return [{"id": p["id"], "name_en": p["name_en"], "name_fa": p["name_fa"]} for p in profiles.list_profiles()]


def argos_installed():
    try:
        return importlib.util.find_spec("argostranslate") is not None
    except (ImportError, ValueError):
        return False


def list_providers(cfg=None):
    """Registry entries plus availability for the current configuration."""
    cfg = cfg or {}
    active = canonical(cfg.get("backend", "ollama"))
    out = []
    for pid, meta in PROVIDERS.items():
        p = dict(meta)
        p["active"] = pid == active
        if pid == "argos":
            p["installed"] = argos_installed()
        if pid == "ollama":
            p["configured"] = bool((cfg.get("ollama") or {}).get("url"))
            p["base"] = (cfg.get("ollama") or {}).get("url", "")
        elif pid == "llamacpp":
            p["configured"] = bool((cfg.get("llamacpp") or {}).get("base_url"))
            p["base"] = (cfg.get("llamacpp") or {}).get("base_url", "")
        elif pid == "openai":
            o = cfg.get("openai") or {}
            p["configured"] = bool(o.get("base_url") and o.get("model"))
            p["base"] = o.get("base_url", "")
        else:
            p["configured"] = True
            p["base"] = ""
        out.append(p)
    return out


def provider_config(cfg, pid):
    pid = canonical(pid)
    get_provider(pid)
    c = dict(cfg)
    c["backend"] = pid
    return c


def model_for(cfg, pid):
    pid = canonical(pid)
    if pid == "ollama":
        return (cfg.get("ollama") or {}).get("model", "")
    if pid == "llamacpp":
        return (cfg.get("llamacpp") or {}).get("model", "")
    if pid == "openai":
        return (cfg.get("openai") or {}).get("model", "")
    if pid == "argos":
        return "argos:%s->%s" % ((cfg.get("argos") or {}).get("from_code", "en"), cfg.get("target", "fa"))
    return pid


def list_models(cfg, pid, timeout=6):
    """Ask the provider for its model list. Never downloads anything."""
    pid = canonical(pid)
    get_provider(pid)
    c = provider_config(cfg, pid)
    if pid == "ollama":
        return backends.Ollama(**(c.get("ollama") or {})).list_models(timeout=timeout)
    if pid == "llamacpp":
        return backends.OpenAICompat(**(c.get("llamacpp") or {})).list_models(timeout=timeout)
    if pid == "openai":
        return backends.OpenAICompat(**(c.get("openai") or {})).list_models(timeout=timeout)
    return []


def test_provider(cfg, pid=None, timeout=20):
    """Test a provider with a one-line translation. Returns {ok, provider, model, latency_ms, sample|error}."""
    pid = canonical(pid or cfg.get("backend", "ollama"))
    meta = get_provider(pid)
    c = provider_config(cfg, pid)
    c["timeout"] = timeout
    c["retries"] = 1
    if pid in ("ollama", "llamacpp", "openai"):
        c.setdefault("temperature", 0.2)
    model = model_for(c, pid)
    started = time.time()
    if pid == "manual":
        return {"ok": True, "provider": "manual", "name": meta["name"], "model": "manual", "latency_ms": 0,
                "sample": "", "note": "Manual mode does not call a model. Build and merge packets in a project's "
                                      "Manual tab."}
    try:
        if pid == "argos":
            if not argos_installed():
                raise backends.BackendError("argostranslate is not installed")
        backend = backends.make_backend(c)
        sample = backends.test_backend(backend)
        return {"ok": True, "provider": pid, "name": meta["name"], "model": model,
                "latency_ms": int((time.time() - started) * 1000), "sample": sample}
    except Exception as e:
        return {"ok": False, "provider": pid, "name": meta["name"], "model": model,
                "latency_ms": int((time.time() - started) * 1000), "error": str(e)[:300]}
