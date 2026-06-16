from app.services.runtime_manifest import runtime_manifest


def test_runtime_manifest_exposes_agent_contract():
    manifest = runtime_manifest()

    assert "inspect_profile" in manifest["tools"]
    assert manifest["prompts"]
    assert "model" in manifest["ai"]
