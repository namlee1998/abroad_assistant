from app.services.ai_agents import client


print(
    {
        "enabled": client.enabled,
        "model": client.model,
        "key_prefix": client.api_key[:10] if client.api_key else None,
        "key_len": len(client.api_key or ""),
    }
)

try:
    result = client.complete_json(
        system="Return JSON only.",
        user='Return {"ok": true}.',
    )
    print(
        {
            "ok": result.get("ok"),
            "model": result.get("_model"),
            "usage": result.get("_usage"),
            "cost": result.get("_cost"),
        }
    )
except Exception as exc:
    print({"error_type": type(exc).__name__, "error": str(exc)})
