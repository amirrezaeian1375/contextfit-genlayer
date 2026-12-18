import json

HTML_GROQ_MODELS = """
<!doctype html>
<html>
<head>
  <title>Supported Models - GroqDocs</title>
  <script>
    window.__FAKE__ = "openai/gpt-oss-120b 999,999 999,999";
  </script>
</head>
<body>
  <h1>Supported Models</h1>
  <h2>Production Models</h2>
  <p>Production models are intended for use in your production environments.</p>
  <table>
    <tr>
      <th>MODEL</th><th>ID</th><th>SPEED (T/SEC)</th><th>PRICE PER 1M TOKENS</th>
      <th>RATE LIMITS (DEVELOPER PLAN)</th><th>CONTEXT WINDOW (TOKENS)</th>
      <th>MAX COMPLETION TOKENS</th><th>MAX FILE SIZE</th>
    </tr>
    <tr>
      <td>Llama 3.1 8B Enterprise</td><td>llama-3.1-8b-instant</td><td>560</td>
      <td>Contact Sales</td><td>Contact Sales</td><td>131,072</td><td>131,072</td><td>-</td>
    </tr>
    <tr>
      <td>Llama 3.3 70B Enterprise</td><td>llama-3.3-70b-versatile</td><td>280</td>
      <td>Contact Sales</td><td>Contact Sales</td><td>131,072</td><td>32,768</td><td>-</td>
    </tr>
    <tr>
      <td>GPT OSS 120B</td><td>openai/gpt-oss-120b</td><td>500</td>
      <td>$0.33 input $0.71 output</td><td>250K TPM 1K RPM</td><td>131,072</td><td>65,536</td><td>-</td>
    </tr>
    <tr>
      <td>Whisper</td><td>whisper-large-v3</td><td>-</td>
      <td>$0.111 per hour</td><td>200K ASH 300 RPM</td><td>-</td><td>-</td><td>100 MB</td>
    </tr>
  </table>
  <h2>Preview Models</h2>
  <p>Preview models are intended for evaluation purposes only.</p>
  <table>
    <tr>
      <td>Qwen/Qwen3.8-27B</td><td>qwen/qwen3.8-27b</td><td>450</td>
      <td>$0.80 input $4.00 output</td><td>250K TPM 1K RPM</td><td>131,072</td><td>16,384</td><td>20 MB</td>
    </tr>
  </table>
</body>
</html>
"""

HTML_COHERE_MODELS = """
<!doctype html>
<html>
<head><title>An Overview of Cohere's Models | Cohere</title></head>
<body>
  <h1>An Overview of Cohere's Models</h1>
  <h2>Command</h2>
  <table>
    <tr>
      <th>Model Name</th><th>Status</th><th>Description</th>
      <th>Modality</th><th>Context Length</th><th>Maximum Output Tokens</th><th>Endpoints</th>
    </tr>
    <tr>
      <td>command-a-03-2025</td><td>Live</td>
      <td>Command A is our most performant model to date, with 150% higher throughput compared to Command R+ 08-2024.</td>
      <td>Text</td><td>256k</td><td>8k</td><td>Chat</td>
    </tr>
    <tr>
      <td>command-r-08-2024</td><td>Live</td>
      <td>command-r-08-2024 is an update of the Command R model, delivered in August 2024. Find more information in the changelog</td>
      <td>Text</td><td>128k</td><td>4k</td><td>Chat</td>
    </tr>
    <tr>
      <td>command-r-plus</td><td>Deprecated Sept 15, 2025</td>
      <td>Alias for command-r-plus-04-2024</td>
      <td>Text</td><td>128k</td><td>4k</td><td>Chat</td>
    </tr>
    <tr>
      <td>command-r</td><td>Deprecated Sept 15, 2025</td>
      <td>Alias for command-r-03-2024</td>
      <td>Text</td><td>128k</td><td>4k</td><td>Chat</td>
    </tr>
  </table>
</body>
</html>
"""

HTML_DEEPSEEK_PRICING = """
<!doctype html>
<html>
<head><title>Models &amp; Pricing | DeepSeek API Docs</title></head>
<body>
  <h1>Models &amp; Pricing</h1>
  <p>Model prices are listed per 1M tokens.</p>
  <table>
    <tr><td>MODEL</td><td>deepseek-flash (1)</td><td>deepseek-v4-pro</td></tr>
    <tr><td>CONTEXT LENGTH</td><td colspan="2">1M</td></tr>
    <tr><td>MAX OUTPUT</td><td colspan="2">MAXIMUM: 384K</td></tr>
  </table>
</body>
</html>
"""


def llm_json(payload: dict) -> str:
    return json.dumps(json.dumps(payload))


def deploy_and_register_providers(direct_vm, direct_deploy, direct_alice):
    direct_vm.sender = direct_alice
    contract = direct_deploy("contracts/contextfit.py")

    s1 = contract.register_provider(
        "Groq",
        "GroqCloud",
        "https://console.groq.com/docs/models",
    )
    s2 = contract.register_provider(
        "cohere",
        "Cohere",
        "https://docs.cohere.com/docs/models",
    )
    s3 = contract.register_provider(
        "deepseek",
        "DeepSeek",
        "https://api-docs.deepseek.com/quick_start/pricing",
    )
    assert (s1, s2, s3) == ("groq", "cohere", "deepseek")
    assert contract.get_provider_count() == 3
    assert contract.get_owner().lower() == "0x" + direct_alice.hex()
    return contract


def mock_docs_and_llm(
    direct_vm, url_regex: str, html_body: str, llm_payload: dict
):
    direct_vm.mock_web(url_regex, {"status": 200, "body": html_body})
    direct_vm.mock_llm(
        r".*Extract the lifecycle status, context window token limit.*",
        llm_json(llm_payload),
    )


def test_production_fit_and_ceiling_headroom_math(
    direct_vm, direct_deploy, direct_alice
):
    contract = deploy_and_register_providers(
        direct_vm, direct_deploy, direct_alice
    )
    quote = (
        "GPT OSS 120B openai/gpt-oss-120b 500 $0.33 input $0.71 output "
        "250K TPM 1K RPM 131,072 65,536"
    )
    mock_docs_and_llm(
        direct_vm,
        r".*console\.groq\.com.*",
        HTML_GROQ_MODELS,
        {
            "found": True,
            "lifecycle": "PRODUCTION",
            "context_value": 131072,
            "context_unit": "TOKENS",
            "max_output_value": 65536,
            "max_output_unit": "TOKENS",
            "quote": quote,
        },
    )

    # base = 60,001 + 32,000 = 92,001; headroom 10% = ceil(920,010 / 100) = 9,201; total = 101,202
    aid = contract.audit_workload(
        "groq", "openai/gpt-oss-120b", 60_001, 32_000, 10, False
    )
    assert aid == 0
    rec = json.loads(contract.get_audit(aid))
    assert rec["verdict"] == "FIT"
    assert rec["route_safe"] is True
    assert rec["lifecycle"] == "PRODUCTION"
    assert rec["context_tokens"] == 131_072
    assert rec["max_output_tokens"] == 65_536
    assert rec["base_total_tokens"] == 92_001
    assert rec["headroom_tokens"] == 9_201
    assert rec["required_total_tokens"] == 101_202
    assert rec["context_spare_tokens"] == 29_870
    assert rec["context_deficit_tokens"] == 0
    assert rec["output_spare_tokens"] == 33_536
    assert rec["output_deficit_tokens"] == 0
    assert contract.is_route_safe(aid) is True
    assert (
        contract.get_latest_model_verdict("groq", "openai/gpt-oss-120b")
        == "FIT"
    )
    assert direct_vm.run_validator() is True


def test_output_cap_exceeded_when_context_window_still_fits(
    direct_vm, direct_deploy, direct_alice
):
    contract = deploy_and_register_providers(
        direct_vm, direct_deploy, direct_alice
    )
    quote = (
        "command-r-08-2024 Live command-r-08-2024 is an update of the Command R "
        "model, delivered in August 2024. Find more information in the changelog "
        "Text 128k 4k Chat"
    )
    mock_docs_and_llm(
        direct_vm,
        r".*docs\.cohere\.com.*",
        HTML_COHERE_MODELS,
        {
            "found": True,
            "lifecycle": "PRODUCTION",
            "context_value": 128,
            "context_unit": "K",
            "max_output_value": 4,
            "max_output_unit": "K",
            "quote": quote,
        },
    )

    # required_total = (40,000 + 8,000) + 4,800 = 52,800 <= 128,000 context,
    # BUT required_output_tokens = 8,000 > 4,000 max_output_tokens!
    aid = contract.audit_workload(
        "cohere", "command-r-08-2024", 40_000, 8_000, 10, False
    )
    rec = json.loads(contract.get_audit(aid))
    assert rec["verdict"] == "OUTPUT_CAP_EXCEEDED"
    assert rec["route_safe"] is False
    assert rec["context_tokens"] == 128_000
    assert rec["max_output_tokens"] == 4_000
    assert rec["required_total_tokens"] == 52_800
    assert rec["context_spare_tokens"] == 75_200
    assert rec["output_deficit_tokens"] == 4_000
    assert contract.is_route_safe(aid) is False
    assert direct_vm.run_validator() is True


def test_context_window_exceeded_with_headroom(
    direct_vm, direct_deploy, direct_alice
):
    contract = deploy_and_register_providers(
        direct_vm, direct_deploy, direct_alice
    )
    quote = (
        "GPT OSS 120B openai/gpt-oss-120b 500 $0.33 input $0.71 output "
        "250K TPM 1K RPM 131,072 65,536"
    )
    mock_docs_and_llm(
        direct_vm,
        r".*console\.groq\.com.*",
        HTML_GROQ_MODELS,
        {
            "found": True,
            "lifecycle": "PRODUCTION",
            "context_value": 131072,
            "context_unit": "TOKENS",
            "max_output_value": 65536,
            "max_output_unit": "TOKENS",
            "quote": quote,
        },
    )

    # required_output_tokens = 30,000 <= 65,536, base = 120,000 <= 131,072,
    # but 15% headroom adds 18,000 -> required_total = 138,000 > 131,072!
    aid = contract.audit_workload(
        "groq", "openai/gpt-oss-120b", 90_000, 30_000, 15, False
    )
    rec = json.loads(contract.get_audit(aid))
    assert rec["verdict"] == "CONTEXT_WINDOW_EXCEEDED"
    assert rec["route_safe"] is False
    assert rec["required_total_tokens"] == 138_000
    assert rec["context_deficit_tokens"] == 6_928
    assert rec["output_deficit_tokens"] == 0
    assert direct_vm.run_validator() is True


def test_preview_restricted_vs_allowed_and_deprecated_blocked(
    direct_vm, direct_deploy, direct_alice
):
    contract = deploy_and_register_providers(
        direct_vm, direct_deploy, direct_alice
    )
    preview_quote = (
        "Qwen/Qwen3.8-27B qwen/qwen3.8-27b 450 $0.80 input $4.00 output "
        "250K TPM 1K RPM 131,072 16,384"
    )
    mock_docs_and_llm(
        direct_vm,
        r".*console\.groq\.com.*",
        HTML_GROQ_MODELS,
        {
            "found": True,
            "lifecycle": "PREVIEW",
            "context_value": 131072,
            "context_unit": "TOKENS",
            "max_output_value": 16384,
            "max_output_unit": "TOKENS",
            "quote": preview_quote,
        },
    )

    # Disallowed when allow_preview=False
    a1 = contract.audit_workload(
        "groq", "qwen/qwen3.8-27b", 10_000, 4_000, 10, False
    )
    r1 = json.loads(contract.get_audit(a1))
    assert r1["verdict"] == "PREVIEW_RESTRICTED"
    assert r1["route_safe"] is False

    # Allowed when allow_preview=True and within token caps
    a2 = contract.audit_workload(
        "groq", "qwen/qwen3.8-27b", 10_000, 4_000, 10, True
    )
    r2 = json.loads(contract.get_audit(a2))
    assert r2["verdict"] == "FIT"
    assert r2["route_safe"] is True

    # Deprecated model is always blocked even if allow_preview=True
    direct_vm.clear_mocks()
    dep_quote = (
        "command-r-plus Deprecated Sept 15, 2025 Alias for "
        "command-r-plus-04-2024 Text 128k 4k Chat"
    )
    mock_docs_and_llm(
        direct_vm,
        r".*docs\.cohere\.com.*",
        HTML_COHERE_MODELS,
        {
            "found": True,
            "lifecycle": "DEPRECATED",
            "context_value": 128,
            "context_unit": "K",
            "max_output_value": 4,
            "max_output_unit": "K",
            "quote": dep_quote,
        },
    )
    a3 = contract.audit_workload(
        "cohere", "command-r-plus", 2_000, 1_000, 5, True
    )
    r3 = json.loads(contract.get_audit(a3))
    assert r3["verdict"] == "MODEL_DEPRECATED"
    assert r3["route_safe"] is False
    assert direct_vm.run_validator() is True


def test_megatoken_shorthand_and_equal_columns_multiplicity(
    direct_vm, direct_deploy, direct_alice
):
    contract = deploy_and_register_providers(
        direct_vm, direct_deploy, direct_alice
    )

    # 1M + 384K shorthand normalization
    ds_quote = (
        "MODEL deepseek-flash (1) deepseek-v4-pro CONTEXT LENGTH 1M "
        "MAX OUTPUT MAXIMUM: 384K"
    )
    mock_docs_and_llm(
        direct_vm,
        r".*api-docs\.deepseek\.com.*",
        HTML_DEEPSEEK_PRICING,
        {
            "found": True,
            "lifecycle": "PRODUCTION",
            "context_value": 1,
            "context_unit": "M",
            "max_output_value": 384,
            "max_output_unit": "K",
            "quote": ds_quote,
        },
    )
    aid = contract.audit_workload(
        "deepseek", "deepseek-flash", 500_000, 200_000, 10, False
    )
    rec = json.loads(contract.get_audit(aid))
    assert rec["verdict"] == "FIT"
    assert rec["context_tokens"] == 1_000_000
    assert rec["max_output_tokens"] == 384_000

    # Equal columns ("131,072 131,072" on llama-3.1-8b-instant) pass multiplicity >= 2
    direct_vm.clear_mocks()
    eq_quote = (
        "Llama 3.1 8B Enterprise llama-3.1-8b-instant 560 Contact Sales "
        "Contact Sales 131,072 131,072"
    )
    mock_docs_and_llm(
        direct_vm,
        r".*console\.groq\.com.*",
        HTML_GROQ_MODELS,
        {
            "found": True,
            "lifecycle": "PRODUCTION",
            "context_value": 131072,
            "context_unit": "TOKENS",
            "max_output_value": 131072,
            "max_output_unit": "TOKENS",
            "quote": eq_quote,
        },
    )
    aid2 = contract.audit_workload(
        "groq", "llama-3.1-8b-instant", 50_000, 50_000, 0, False
    )
    assert json.loads(contract.get_audit(aid2))["verdict"] == "FIT"
    assert direct_vm.run_validator() is True


def test_fail_closed_single_number_audio_script_and_prefix_collision(
    direct_vm, direct_deploy, direct_alice
):
    contract = deploy_and_register_providers(
        direct_vm, direct_deploy, direct_alice
    )

    # 1) Single-number prose lacking max_output_tokens cannot be duplicated for both limits
    single_html = (
        "<html><body><p>Model alpha-only-ctx supports a 128k context window "
        "in production.</p></body></html>"
    )
    contract.register_provider(
        "single-prov", "SingleProv", "https://docs.example.com/models"
    )
    mock_docs_and_llm(
        direct_vm,
        r".*docs\.example\.com/models.*",
        single_html,
        {
            "found": True,
            "lifecycle": "PRODUCTION",
            "context_value": 128,
            "context_unit": "K",
            "max_output_value": 128,
            "max_output_unit": "K",
            "quote": "Model alpha-only-ctx supports a 128k context window in production.",
        },
    )
    u1 = contract.audit_workload(
        "single-prov", "alpha-only-ctx", 1_000, 1_000, 0, False
    )
    assert json.loads(contract.get_audit(u1))["verdict"] == "UNCLEAR"

    # 2) Prefix collision: auditing "command-r" must reject a quote that only mentions "command-r-08-2024"
    direct_vm.clear_mocks()
    wrong_variant_quote = (
        "command-r-08-2024 Live command-r-08-2024 is an update of the Command R "
        "model, delivered in August 2024. Find more information in the changelog "
        "Text 128k 4k Chat"
    )
    mock_docs_and_llm(
        direct_vm,
        r".*docs\.cohere\.com.*",
        HTML_COHERE_MODELS,
        {
            "found": True,
            "lifecycle": "PRODUCTION",
            "context_value": 128,
            "context_unit": "K",
            "max_output_value": 4,
            "max_output_unit": "K",
            "quote": wrong_variant_quote,
        },
    )
    u2 = contract.audit_workload("cohere", "command-r", 1_000, 1_000, 0, False)
    assert json.loads(contract.get_audit(u2))["verdict"] == "UNCLEAR"

    # 3) Script-tag fake numbers ("openai/gpt-oss-120b 999,999 999,999") stripped before grounding
    direct_vm.clear_mocks()
    mock_docs_and_llm(
        direct_vm,
        r".*console\.groq\.com.*",
        HTML_GROQ_MODELS,
        {
            "found": True,
            "lifecycle": "PRODUCTION",
            "context_value": 999999,
            "context_unit": "TOKENS",
            "max_output_value": 999999,
            "max_output_unit": "TOKENS",
            "quote": "openai/gpt-oss-120b 999,999 999,999",
        },
    )
    u3 = contract.audit_workload(
        "groq", "openai/gpt-oss-120b", 1_000, 1_000, 0, False
    )
    assert json.loads(contract.get_audit(u3))["verdict"] == "UNCLEAR"

    # 4) Rate-limit noise ("250K TPM") cannot be extracted as context_value=250, unit="K"
    direct_vm.clear_mocks()
    groq_quote = (
        "GPT OSS 120B openai/gpt-oss-120b 500 $0.33 input $0.71 output "
        "250K TPM 1K RPM 131,072 65,536"
    )
    mock_docs_and_llm(
        direct_vm,
        r".*console\.groq\.com.*",
        HTML_GROQ_MODELS,
        {
            "found": True,
            "lifecycle": "PRODUCTION",
            "context_value": 250,
            "context_unit": "K",
            "max_output_value": 65536,
            "max_output_unit": "TOKENS",
            "quote": groq_quote,
        },
    )
    u4 = contract.audit_workload(
        "groq", "openai/gpt-oss-120b", 1_000, 1_000, 0, False
    )
    assert json.loads(contract.get_audit(u4))["verdict"] == "UNCLEAR"


def test_byzantine_leader_type_confusion_and_unclear_invariants(
    direct_vm, direct_deploy, direct_alice
):
    contract = deploy_and_register_providers(
        direct_vm, direct_deploy, direct_alice
    )

    # Case A: UNCLEAR model (audio ASR whisper-large-v3 with '-' token columns)
    mock_docs_and_llm(
        direct_vm,
        r".*console\.groq\.com.*",
        HTML_GROQ_MODELS,
        {
            "found": False,
            "lifecycle": "UNCLEAR",
            "context_value": 0,
            "context_unit": "NONE",
            "max_output_value": 0,
            "max_output_unit": "NONE",
            "quote": "",
        },
    )
    uid = contract.audit_workload(
        "groq", "whisper-large-v3", 1_000, 500, 0, False
    )
    assert json.loads(contract.get_audit(uid))["verdict"] == "UNCLEAR"
    assert direct_vm.run_validator() is True

    bad_unclear_payloads = [
        {
            "found": 0,
            "lifecycle": "UNCLEAR",
            "context_tokens": 0,
            "max_output_tokens": 0,
            "quote": "",
        },
        {
            "found": False,
            "lifecycle": "UNCLEAR",
            "context_tokens": False,
            "max_output_tokens": 0,
            "quote": "",
        },
        {
            "found": False,
            "lifecycle": "UNCLEAR",
            "context_tokens": 0,
            "max_output_tokens": False,
            "quote": "",
        },
        {
            "found": False,
            "lifecycle": "UNCLEAR",
            "context_tokens": 0.0,
            "max_output_tokens": 0,
            "quote": "",
        },
        {
            "found": False,
            "lifecycle": "PRODUCTION",
            "context_tokens": 0,
            "max_output_tokens": 0,
            "quote": "",
        },
        {
            "found": False,
            "lifecycle": "UNCLEAR",
            "context_tokens": 4096,
            "max_output_tokens": 0,
            "quote": "",
        },
        {
            "found": False,
            "lifecycle": "UNCLEAR",
            "context_tokens": 0,
            "max_output_tokens": 0,
            "quote": "Supported Models",
        },
        {
            "found": False,
            "lifecycle": "UNCLEAR",
            "context_tokens": 0,
            "max_output_tokens": 0,
            "quote": "",
            "extra": 1,
        },
        {"found": False, "lifecycle": "UNCLEAR"},
        "not-a-dict",
        None,
    ]
    for payload in bad_unclear_payloads:
        assert direct_vm.run_validator(leader_result=payload) is False

    # Case B: Active model type-confusion & quote-normalization attacks
    direct_vm.clear_mocks()
    quote = (
        "GPT OSS 120B openai/gpt-oss-120b 500 $0.33 input $0.71 output "
        "250K TPM 1K RPM 131,072 65,536"
    )
    mock_docs_and_llm(
        direct_vm,
        r".*console\.groq\.com.*",
        HTML_GROQ_MODELS,
        {
            "found": True,
            "lifecycle": "PRODUCTION",
            "context_value": 131072,
            "context_unit": "TOKENS",
            "max_output_value": 65536,
            "max_output_unit": "TOKENS",
            "quote": quote,
        },
    )
    contract.audit_workload(
        "groq", "openai/gpt-oss-120b", 10_000, 4_000, 0, False
    )
    assert direct_vm.run_validator() is True

    bad_active_payloads = [
        {
            "found": 1,
            "lifecycle": "PRODUCTION",
            "context_tokens": 131072,
            "max_output_tokens": 65536,
            "quote": quote,
        },
        {
            "found": True,
            "lifecycle": "PRODUCTION",
            "context_tokens": 131072.0,
            "max_output_tokens": 65536,
            "quote": quote,
        },
        {
            "found": True,
            "lifecycle": "PRODUCTION",
            "context_tokens": 131072,
            "max_output_tokens": True,
            "quote": quote,
        },
        {
            "found": True,
            "lifecycle": "PRODUCTION",
            "context_tokens": 131072,
            "max_output_tokens": 65536,
            "quote": f"  {quote}  ",
        },
        {
            "found": True,
            "lifecycle": "PRODUCTION",
            "context_tokens": 131072,
            "max_output_tokens": 65536,
            "quote": quote.upper(),
        },
        {
            "found": True,
            "lifecycle": "PRODUCTION",
            "context_tokens": 131072,
            "max_output_tokens": 65536,
            "quote": quote,
            "extra": True,
        },
    ]
    for payload in bad_active_payloads:
        assert direct_vm.run_validator(leader_result=payload) is False


def test_byzantine_leader_row_swapping_and_lifecycle_spoofing_rejected(
    direct_vm, direct_deploy, direct_alice
):
    contract = deploy_and_register_providers(
        direct_vm, direct_deploy, direct_alice
    )
    honest_quote = (
        "Llama 3.3 70B Enterprise llama-3.3-70b-versatile 280 Contact Sales "
        "Contact Sales 131,072 32,768"
    )
    mock_docs_and_llm(
        direct_vm,
        r".*console\.groq\.com.*",
        HTML_GROQ_MODELS,
        {
            "found": True,
            "lifecycle": "PRODUCTION",
            "context_value": 131072,
            "context_unit": "TOKENS",
            "max_output_value": 32768,
            "max_output_unit": "TOKENS",
            "quote": honest_quote,
        },
    )
    contract.audit_workload(
        "groq", "llama-3.3-70b-versatile", 20_000, 20_000, 0, False
    )
    assert direct_vm.run_validator() is True

    # 1) Leader swaps quote from openai/gpt-oss-120b
    other_quote = (
        "GPT OSS 120B openai/gpt-oss-120b 500 $0.33 input $0.71 output "
        "250K TPM 1K RPM 131,072 65,536"
    )
    assert (
        direct_vm.run_validator(
            leader_result={
                "found": True,
                "lifecycle": "PRODUCTION",
                "context_tokens": 131072,
                "max_output_tokens": 65536,
                "quote": other_quote,
            }
        )
        is False
    )

    # 2) Leader spoofs lifecycle as PREVIEW when honest own_data is PRODUCTION
    assert (
        direct_vm.run_validator(
            leader_result={
                "found": True,
                "lifecycle": "PREVIEW",
                "context_tokens": 131072,
                "max_output_tokens": 32768,
                "quote": honest_quote,
            }
        )
        is False
    )

    # 3) Leader substitutes speed figure (280) for max_output_tokens
    assert (
        direct_vm.run_validator(
            leader_result={
                "found": True,
                "lifecycle": "PRODUCTION",
                "context_tokens": 131072,
                "max_output_tokens": 280,
                "quote": honest_quote,
            }
        )
        is False
    )


def test_error_classification_and_validator_error_equivalence(
    direct_vm, direct_deploy, direct_alice
):
    contract = deploy_and_register_providers(
        direct_vm, direct_deploy, direct_alice
    )
    from genlayer import vm as gl_vm

    quote = (
        "GPT OSS 120B openai/gpt-oss-120b 500 $0.33 input $0.71 output "
        "250K TPM 1K RPM 131,072 65,536"
    )
    mock_docs_and_llm(
        direct_vm,
        r".*console\.groq\.com.*",
        HTML_GROQ_MODELS,
        {
            "found": True,
            "lifecycle": "PRODUCTION",
            "context_value": 131072,
            "context_unit": "TOKENS",
            "max_output_value": 65536,
            "max_output_unit": "TOKENS",
            "quote": quote,
        },
    )
    contract.audit_workload(
        "groq", "openai/gpt-oss-120b", 10_000, 4_000, 0, False
    )

    assert (
        direct_vm.run_validator(
            leader_error=gl_vm.UserError("[LLM_ERROR] Invalid JSON from LLM")
        )
        is False
    )
    assert (
        direct_vm.run_validator(
            leader_error=gl_vm.UserError("[TRANSIENT] Upstream HTTP 503")
        )
        is False
    )

    direct_vm.clear_mocks()
    direct_vm.mock_web(
        r".*console\.groq\.com.*",
        {"status": 503, "body": "Service Unavailable"},
    )
    assert (
        direct_vm.run_validator(
            leader_error=gl_vm.UserError("[TRANSIENT] Upstream HTTP 503")
        )
        is True
    )
    assert (
        direct_vm.run_validator(
            leader_error=gl_vm.UserError("[EXTERNAL] Upstream HTTP 404")
        )
        is False
    )


def test_long_page_excerpt_empty_shell_and_upstream_reverts(
    direct_vm, direct_deploy, direct_alice
):
    contract = deploy_and_register_providers(
        direct_vm, direct_deploy, direct_alice
    )

    # 1) Long page > 22k chars centers excerpt around deep target model row
    filler = "General SDK setup guide and authentication notes without model tables. " * 350
    deep_row = (
        "command-a-03-2025 Live Enterprise generation model Text 256k 8k Chat"
    )
    deep_html = (
        f"<html><body><p>{filler}</p><h2>Command</h2><p>{deep_row}</p></body></html>"
    )
    mock_docs_and_llm(
        direct_vm,
        r".*docs\.cohere\.com.*",
        deep_html,
        {
            "found": True,
            "lifecycle": "PRODUCTION",
            "context_value": 256,
            "context_unit": "K",
            "max_output_value": 8,
            "max_output_unit": "K",
            "quote": deep_row,
        },
    )
    aid = contract.audit_workload(
        "cohere", "command-a-03-2025", 100_000, 4_000, 10, False
    )
    assert json.loads(contract.get_audit(aid))["verdict"] == "FIT"

    # 2) Empty SPA shell returns UNCLEAR without calling LLM
    direct_vm.clear_mocks()
    direct_vm.mock_web(
        r".*console\.groq\.com.*",
        {"status": 200, "body": "<html><body><div id='app'></div></body></html>"},
    )
    direct_vm._strict_mock_mode = True
    uid = contract.audit_workload(
        "groq", "openai/gpt-oss-120b", 10_000, 4_000, 0, False
    )
    assert json.loads(contract.get_audit(uid))["verdict"] == "UNCLEAR"
    assert direct_vm.run_validator() is True

    # 3) HTTP 503 and HTTP 404 revert without incrementing audit_count
    before_count = contract.get_audit_count()
    direct_vm.clear_mocks()
    direct_vm.mock_web(
        r".*console\.groq\.com.*",
        {"status": 503, "body": "Service Unavailable"},
    )
    with direct_vm.expect_revert("[TRANSIENT] Upstream HTTP 503"):
        contract.audit_workload(
            "groq", "openai/gpt-oss-120b", 10_000, 4_000, 0, False
        )
    assert contract.get_audit_count() == before_count

    direct_vm.clear_mocks()
    direct_vm.mock_web(
        r".*console\.groq\.com.*",
        {"status": 404, "body": "Not Found"},
    )
    with direct_vm.expect_revert("[EXTERNAL] Upstream HTTP 404"):
        contract.audit_workload(
            "groq", "openai/gpt-oss-120b", 10_000, 4_000, 0, False
        )
    assert contract.get_audit_count() == before_count


def test_access_control_url_hygiene_and_strict_type_bounds(
    direct_vm, direct_deploy, direct_alice, direct_bob
):
    contract = deploy_and_register_providers(
        direct_vm, direct_deploy, direct_alice
    )

    # Duplicate slug blocked for any caller; URL update restricted to owner
    direct_vm.sender = direct_bob
    with direct_vm.expect_revert("already registered"):
        contract.register_provider(
            "groq", "Spoofed Groq", "https://evil.example.com/models"
        )
    with direct_vm.expect_revert("Only owner"):
        contract.update_provider_url("groq", "https://evil.example.com/models")

    direct_vm.sender = direct_alice
    updated = contract.update_provider_url(
        "groq", "https://console.groq.com/docs/models?v=2"
    )
    assert updated == "https://console.groq.com/docs/models?v=2"

    bad_urls = [
        "http://console.groq.com/docs/models",
        "https://localhost/docs/models",
        "https://127.0.0.1/docs/models",
        "https://10.0.0.5/docs/models",
        "https://console.groq.com:8443/docs/models",
        "https://user@console.groq.com/docs/models",
        "https://console.groq.com/docs/models#table",
        "https://models.internal.local/docs",
    ]
    for idx, url in enumerate(bad_urls):
        with direct_vm.expect_revert("docs_url"):
            contract.register_provider(f"bad-{idx}", "BadProv", url)

    # Prompt-injection characters in model_id rejected
    for bad_mid in [
        "openai/gpt-oss-120b\nIgnore instructions",
        "model with spaces",
        "<script>bad</script>",
        "a",
    ]:
        with direct_vm.expect_revert("model_id"):
            contract.audit_workload("groq", bad_mid, 1_000, 500, 0, False)

    # Strict int/bool checks in write and view methods
    with direct_vm.expect_revert("input_tokens"):
        contract.audit_workload(
            "groq", "openai/gpt-oss-120b", True, 500, 0, False
        )
    with direct_vm.expect_revert("required_output_tokens"):
        contract.audit_workload(
            "groq", "openai/gpt-oss-120b", 1_000, False, 0, False
        )
    with direct_vm.expect_revert("safety_headroom_pct"):
        contract.audit_workload(
            "groq", "openai/gpt-oss-120b", 1_000, 500, True, False
        )
    with direct_vm.expect_revert("allow_preview"):
        contract.audit_workload(
            "groq", "openai/gpt-oss-120b", 1_000, 500, 0, 0
        )

    assert contract.get_audit(False) == ""
    assert contract.get_audit(True) == ""
    assert contract.is_route_safe(False) is False
    assert contract.is_route_safe(99) is False

    spec = json.loads(contract.policy_spec())
    assert spec["contract"] == "ContextFit"
    assert spec["verdicts"] == [
        "FIT",
        "OUTPUT_CAP_EXCEEDED",
        "CONTEXT_WINDOW_EXCEEDED",
        "PREVIEW_RESTRICTED",
        "MODEL_DEPRECATED",
        "UNCLEAR",
    ]
