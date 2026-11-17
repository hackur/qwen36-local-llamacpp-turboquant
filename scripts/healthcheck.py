#!/usr/bin/env python3
"""Bounded local health/model/completion check; preserve native thinking defaults."""
import argparse
import json
import os
import sys
import urllib.error
import urllib.request


def request(base, path, payload=None, timeout=5):
    data = None if payload is None else json.dumps(payload).encode()
    req = urllib.request.Request(base + path, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return json.load(response)


def model_ids(listing):
    ids = []
    for collection in (listing.get("data", []), listing.get("models", [])):
        for item in collection:
            value = item.get("id") or item.get("model") or item.get("name")
            if value and value not in ids:
                ids.append(value)
    return ids


def check(port, model=None, thinking="auto", health_only=False):
    base = f"http://127.0.0.1:{port}"
    print(f"Checking {base}")
    print("health:", json.dumps(request(base, "/health")))
    ids = model_ids(request(base, "/v1/models"))
    if not ids:
        raise ValueError("server advertised no model IDs")
    if model is None:
        if len(ids) != 1:
            raise ValueError("multiple models advertised; select one with --model: " + ", ".join(ids))
        model = ids[0]
    if model not in ids:
        raise ValueError("requested model is not advertised by this server: " + model)
    print("model:", model)
    if health_only:
        return
    payload = {"model": model, "messages": [{"role": "user", "content": "Say hello briefly."}], "max_tokens": 256, "stream": False}
    if thinking != "auto":
        payload["chat_template_kwargs"] = {"enable_thinking": thinking == "on"}
    result = request(base, "/v1/chat/completions", payload, timeout=60)
    message = result["choices"][0]["message"]
    if not message.get("content"):
        raise ValueError("completion returned no final text within 256 tokens; inspect reasoning/context before retrying")
    print("reply:", repr(message["content"]))
    print("finish_reason:", result["choices"][0].get("finish_reason"))
    if result.get("timings"):
        print("single-request timings (not a benchmark):", json.dumps(result["timings"]))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("port", nargs="?", type=int, default=int(os.environ.get("HEALTHCHECK_PORT", "10501")))
    parser.add_argument("--model", help="required when the server advertises multiple model IDs")
    parser.add_argument("--thinking", choices=("auto", "on", "off"), default="auto", help="auto preserves the server/model default")
    parser.add_argument("--health-only", action="store_true", help="inspect health and model IDs without inference")
    args = parser.parse_args(argv)
    try:
        if not 1 <= args.port <= 65535:
            raise ValueError("port must be 1-65535")
        check(args.port, args.model, args.thinking, args.health_only)
        return 0
    except (OSError, ValueError, KeyError, IndexError, TypeError) as error:
        print("health check failed: " + str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
