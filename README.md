# ContextFit: Grounded LLM Lifecycle, Context-Window and Output-Cap Gate

`ContextFit` is a GenLayer v0.4.0 Intelligent Contract that gates autonomous AI inference routing and escrow-backed compute jobs against live, official AI provider model documentation (`https://console.groq.com/docs/models`, `https://docs.cohere.com/docs/models`, `https://api-docs.deepseek.com/quick_start/pricing`).

Before an on-chain agent or inference router locks payment for a job with known `input_tokens`, `required_output_tokens`, `safety_headroom_pct`, and `allow_preview` policy, `ContextFit` fetches the provider's live model catalog inside GenLayer's `gl.vm.run_nondet` Equivalence Principle, extracts and verifies the target model's lifecycle stage (`PRODUCTION`, `PREVIEW`, `DEPRECATED`) plus both independent token envelopes (`context_tokens` and `max_output_tokens`) grounded in a verbatim substring quote, and executes deterministic integer envelope math to return one of six verdicts: `FIT`, `OUTPUT_CAP_EXCEEDED`, `CONTEXT_WINDOW_EXCEEDED`, `PREVIEW_RESTRICTED`, `MODEL_DEPRECATED`, or `UNCLEAR`.

---

## Live GenLayer Studio (Studionet) Deployment

- **Network:** GenLayer Studio (`Studionet`, Chain ID `61999`)
- **Contract Address:** [`0xe51fF67773b6065962Cd7cCf894E54020eC768A2`](https://explorer-studio.genlayer.com/address/0xe51fF67773b6065962Cd7cCf894E54020eC768A2)
- **Contract Source (`contracts/contextfit.py`) SHA-256 (LF):** `ddd31b3d89a565d9363491dae03c171321f4bf824d89db1d52b3f54dec5dd240`
- **GenVM SDK Header:** `# v0.4.0` / `py-genlayer:kzybg95x1gn21dw72m7hyg0maaap04n4nx55j9yt6fkdqxtz6bz0`

| Step | Action | Transaction Hash | Status | Consensus |
| :--- | :--- | :--- | :--- | :--- |
| 1 | Deploy `ContextFit` | [`0x3dd3b3097f46ffcbc2fdd99b42e6b0f97b223349326b850afb9410e4610206b3`](https://explorer-studio.genlayer.com/tx/0x3dd3b3097f46ffcbc2fdd99b42e6b0f97b223349326b850afb9410e4610206b3) | `FINALIZED` | `MAJORITY_AGREE` |
| 2 | `register_provider("groq", "GroqCloud", "https://console.groq.com/docs/models")` | [`0x444f5bf7b1e086f2b76347116a188b7cd4da5ae28c22956dc4968d30a7872aba`](https://explorer-studio.genlayer.com/tx/0x444f5bf7b1e086f2b76347116a188b7cd4da5ae28c22956dc4968d30a7872aba) | `FINALIZED` | `MAJORITY_AGREE` |
| 3 | `register_provider("cohere", "Cohere", "https://docs.cohere.com/docs/models")` | [`0xc0b4d798242c1f95aa994a4a9ec8cdd451a966faeebf394f2b63bb6231964fe4`](https://explorer-studio.genlayer.com/tx/0xc0b4d798242c1f95aa994a4a9ec8cdd451a966faeebf394f2b63bb6231964fe4) | `FINALIZED` | `MAJORITY_AGREE` |
| 4 | `audit_workload("groq", "openai/gpt-oss-120b", 60000, 32000, 10, False)` -> **`FIT`** | [`0xe0f143a6f5c9e6e400e7b283379c088383e05e8f8dfd75a7b8aa0ed9bb48c579`](https://explorer-studio.genlayer.com/tx/0xe0f143a6f5c9e6e400e7b283379c088383e05e8f8dfd75a7b8aa0ed9bb48c579) | `FINALIZED` | `MAJORITY_AGREE` |
| 5 | `audit_workload("cohere", "command-r-08-2024", 40000, 8000, 10, False)` -> **`OUTPUT_CAP_EXCEEDED`** | [`0x70b3e4946eca644852ac878fe35f5055c5dcc8d688f74e177c20890154cb1e94`](https://explorer-studio.genlayer.com/tx/0x70b3e4946eca644852ac878fe35f5055c5dcc8d688f74e177c20890154cb1e94) | `FINALIZED` | `MAJORITY_AGREE` |

### Verified On-Chain Audit Outcomes

1. **Audit `#0` (`groq` / `openai/gpt-oss-120b` -> `FIT`):**
   - Live Groq catalog row extracted: `"GPT OSS 120B openai/gpt-oss-120b 500 $0.33 input $0.71 output 250K TPM 1K RPM 131,072 65,536 -"`
   - Normalized spec: `lifecycle = "PRODUCTION"`, `context_tokens = 131,072`, `max_output_tokens = 65,536`
   - Envelope math: `base_total_tokens = 92,000`, `headroom_tokens = 9,200`, `required_total_tokens = 101,200 <= 131,072` (`7,720 bps`), `required_output_tokens = 32,000 <= 65,536` (`4,882 bps`), `route_safe = true`.
2. **Audit `#1` (`cohere` / `command-r-08-2024` -> `OUTPUT_CAP_EXCEEDED`):**
   - Live Cohere catalog row extracted: `"command-r-08-2024 Live command-r-08-2024 is an update of the Command R model, delivered in August 2024. Find more information in the changelog Text 128k 4k Chat"`
   - Normalized spec: `lifecycle = "PRODUCTION"`, `context_tokens = 128,000` (`128k`), `max_output_tokens = 4,000` (`4k`)
   - Envelope math: `required_total_tokens = 52,800 <= 128,000` (`4,125 bps` context utilization fits comfortably), **but** `required_output_tokens = 8,000 > 4,000` (`20,000 bps`, `output_deficit_tokens = 4,000`), blocking completion truncation (`route_safe = false`).

---

## Why an Intelligent Contract Is Required

1. **Unstructured Multi-Format Provider Tables:** AI inference providers publish model catalogs as HTML tables that mix comma-grouped integers (`131,072`, `65,536`), shorthand suffixes (`128k`, `4k`, `1M`, `384K`), section-level lifecycle headers (`Production Models`, `Preview Models`), row-level lifecycle badges (`Live`, `Deprecated Sept 15, 2025`), and distracting numeric noise (`250K TPM`, `1K RPM`, `$0.33`, `500` tokens/sec, `120B` parameters, `20 MB` file limits).
2. **Asymmetric Dual Token Envelopes:** Checking `input_tokens + required_output_tokens <= context_tokens` alone is insufficient in production AI engineering. Many models pair a `128k`-`256k` context window with a `4k`-`32k` completion ceiling (`command-r-08-2024`, `llama-3.3-70b-versatile`), causing long structured outputs to truncate mid-JSON even when total context utilization is below `50%`.
3. **Deterministic Unit Normalization in Python:** Rather than letting LLMs guess `1,000` vs `1,024` multipliers, the LLM reports literal printed `(value, unit)` pairs (`TOKENS`, `K`, `M`) and Python applies conservative decimal multipliers (`TOKENS = 1`, `K = 1,000`, `M = 1,000,000`) so validators never diverge on unit conversion.

---

## Consensus & Byzantine-Leader Hardening (`validator_fn`)

Every `gl.vm.run_nondet(leader_fn, validator_fn)` execution enforces strict custom validator rules:

- **Exact Python Type Guards:** `_is_canonical_leader_payload` verifies `type(data) is dict`, exact 5-key set (`{"found", "lifecycle", "context_tokens", "max_output_tokens", "quote"}`), `type(data["found"]) is bool`, `type(data["context_tokens"]) is int`, `type(data["max_output_tokens"]) is int`, and `type(data["lifecycle"]) is str`, defeating `0 == False`, `1 == True`, `True == 1`, and `0.0 == 0` type-confusion payloads.
- **Canonical Zeroed `UNCLEAR` Invariants:** Whenever `found is False`, `validator_fn` requires `lifecycle == "UNCLEAR"`, `context_tokens == 0`, `max_output_tokens == 0`, and `quote == ""`.
- **Boundary-Safe `model_id` & Verbatim Quote Grounding:** `quote` must be whitespace-normalized (`10..420` chars), appear verbatim in the cleaned live HTML text (after stripping `<script>`, `<style>`, `<noscript>`, `<svg>`, and comments), and contain `model_id` bounded by `(?<![A-Za-z0-9._:/-])...(?![A-Za-z0-9._:/-])` so prefix/alias variants (`command-r` vs `command-r-08-2024`) can never be swapped.
- **Rate-Limit, Price, and Multiplicity Guards:** Regex token extractors mask `model_id` and calendar dates, reject `TPM`/`RPM`/`RPS`/`ASH`/`TPS`/`MB`/`GB`/`B`/`$`/`per 1M` figures, require `128 <= max_output_tokens <= context_tokens <= 100,000,000`, and require multiplicity `>= 2` when `context_tokens == max_output_tokens` so single-number prose lacking an output cap fails closed to `UNCLEAR`.
- **Zero-Divergence Validator Re-Extraction:** After structural and quote grounding checks pass, `validator_fn` independently runs `_extract_model_facts` on its own fetched page and requires exact equality on `found` (`is`), `lifecycle`, `context_tokens`, and `max_output_tokens`.

---

## Deterministic Envelope Formulas & Verdicts

Given verified facts and caller inputs `(input_tokens, required_output_tokens, safety_headroom_pct, allow_preview)`:

- `base_total_tokens = input_tokens + required_output_tokens`
- `headroom_tokens = (base_total_tokens * safety_headroom_pct + 99) // 100`
- `required_total_tokens = base_total_tokens + headroom_tokens`
- `context_utilization_bps = (required_total_tokens * 10000) // context_tokens`
- `output_utilization_bps = (required_output_tokens * 10000) // max_output_tokens`

Verdict priority order:
1. `UNCLEAR` (`route_safe = false`) if `found is False`
2. `MODEL_DEPRECATED` (`route_safe = false`) if `lifecycle == "DEPRECATED"`
3. `PREVIEW_RESTRICTED` (`route_safe = false`) if `lifecycle == "PREVIEW"` and `allow_preview is False`
4. `OUTPUT_CAP_EXCEEDED` (`route_safe = false`) if `required_output_tokens > max_output_tokens`
5. `CONTEXT_WINDOW_EXCEEDED` (`route_safe = false`) if `required_total_tokens > context_tokens`
6. `FIT` (`route_safe = true`) otherwise

---

## Repository Layout

```text
contracts/contextfit.py            # GenLayer v0.4.0 Intelligent Contract
tests/direct/test_contextfit.py    # 11 Direct Mode pytest tests + Byzantine leader fuzzing
evidence/studio_deployment.json    # Live Studionet deployment & finalized tx evidence
requirements.txt                   # Python lint, typecheck, test, and RPC dependencies
README.md                          # Architecture, formulas, and live deployment verification
```

---

## Local Verification

```bash
pip install -r requirements.txt
genvm-lint check contracts/contextfit.py
genvm-lint typecheck contracts/contextfit.py
pytest -v tests/direct/test_contextfit.py
```
