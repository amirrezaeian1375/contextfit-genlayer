# v0.4.0
# { "Depends": "py-genlayer:kzybg95x1gn21dw72m7hyg0maaap04n4nx55j9yt6fkdqxtz6bz0" }

import html
import json
import re
from urllib.parse import urlsplit

import genlayer as gl
from genlayer.storage import TreeMap
from genlayer.types import Address, u256

SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,39}$")
MODEL_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/-]{1,79}$")
IPV4_RE = re.compile(r"^\d{1,3}(?:\.\d{1,3}){3}$")

CALENDAR_DATE_RE = re.compile(
    r"\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\.?\s+(?:\d{1,2},?\s+)?\d{4}\b",
    flags=re.I,
)
SHORTHAND_TOKEN_RE = re.compile(
    r"(?<![Pp][Ee][Rr] )(?<![0-9A-Za-z._:/$-])(\d[\d,]*)(?![0-9.,])\s*([kKmM])(?:\s*tokens?)?\b"
    r"(?!\s*(?:TPM|RPM|RPD|RPS|ASH|TPS|B\b|b\b|bps\b|characters?\b|chars?\b|requests?\b))"
)
EXACT_TOKEN_RE = re.compile(
    r"(?<![0-9A-Za-z._:/$-])(\d[\d,]*)(?![0-9A-Za-z._%/-])"
    r"(?!\s*(?:TPM|RPM|RPD|RPS|ASH|TPS|t/s\b|t/sec\b|MB\b|GB\b|TB\b|B\b|bps\b|per\b|input\b|output\b|hours?\b|days?\b|years?\b))",
    flags=re.I,
)

MAX_RAW_HTML_BYTES = 350_000
MAX_EXCERPT_CHARS = 14_000
MIN_PAGE_TEXT_CHARS = 40
MIN_QUOTE_CHARS = 10
MAX_QUOTE_CHARS = 420

MIN_MODEL_TOKENS = 128
MAX_MODEL_TOKENS = 100_000_000
MAX_HEADROOM_PCT = 100

VALID_LIFECYCLES = frozenset({"PRODUCTION", "PREVIEW", "DEPRECATED"})
EXPECTED_LEADER_KEYS = frozenset(
    {"found", "lifecycle", "context_tokens", "max_output_tokens", "quote"}
)

UNIT_ALIASES = {
    "TOKEN": "TOKENS",
    "TOKENS": "TOKENS",
    "EXACT": "TOKENS",
    "INT": "TOKENS",
    "K": "K",
    "KT": "K",
    "KTOK": "K",
    "M": "M",
    "MT": "M",
    "MTOK": "M",
    "NONE": "NONE",
    "": "NONE",
}
UNIT_MULTIPLIERS = {
    "TOKENS": 1,
    "K": 1_000,
    "M": 1_000_000,
}
LIFECYCLE_ALIASES = {
    "PRODUCTION": "PRODUCTION",
    "PROD": "PRODUCTION",
    "LIVE": "PRODUCTION",
    "ACTIVE": "PRODUCTION",
    "GA": "PRODUCTION",
    "PREVIEW": "PREVIEW",
    "BETA": "PREVIEW",
    "EXPERIMENTAL": "PREVIEW",
    "EVALUATION": "PREVIEW",
    "DEPRECATED": "DEPRECATED",
    "RETIRED": "DEPRECATED",
    "DECOMMISSIONED": "DEPRECATED",
    "UNCLEAR": "UNCLEAR",
    "NONE": "UNCLEAR",
    "": "UNCLEAR",
}


def _norm_text(raw: str) -> str:
    cleaned = (
        raw.replace("\u00a0", " ")
        .replace("\u202f", " ")
        .replace("\u2009", " ")
        .replace("\u2011", "-")
    )
    return re.sub(r"\s+", " ", cleaned).strip()


def _html_to_text(raw_html: str) -> str:
    stripped = re.sub(r"<!--.*?-->", " ", raw_html, flags=re.S)
    stripped = re.sub(
        r"<(script|style|noscript|svg)\b[^>]*>.*?</\1>",
        " ",
        stripped,
        flags=re.I | re.S,
    )
    stripped = re.sub(r"<[^>]+>", " ", stripped)
    unescaped = html.unescape(stripped)
    return _norm_text(unescaped)


def _canonical_slug(raw_slug: str) -> str:
    slug = raw_slug.strip().lower()
    if not SLUG_RE.match(slug):
        raise gl.vm.UserError(
            "provider_id must match ^[a-z0-9][a-z0-9_-]{1,39}$"
        )
    return slug


def _validate_model_id(raw_model_id: str) -> str:
    cleaned = raw_model_id.strip()
    if not MODEL_ID_RE.match(cleaned):
        raise gl.vm.UserError(
            "model_id must match ^[A-Za-z0-9][A-Za-z0-9._:/-]{1,79}$"
        )
    return cleaned


def _validate_label(raw_label: str, field_name: str, max_len: int) -> str:
    cleaned = _norm_text(raw_label)
    if not (2 <= len(cleaned) <= max_len):
        raise gl.vm.UserError(
            f"{field_name} must be between 2 and {max_len} characters"
        )
    if any(ord(ch) < 32 for ch in cleaned):
        raise gl.vm.UserError(f"{field_name} contains control characters")
    return cleaned


def _is_private_or_local_host(host: str) -> bool:
    lowered = host.strip().lower().rstrip(".")
    if not lowered or "." not in lowered:
        return True
    if lowered in {"localhost", "0.0.0.0"}:
        return True
    if lowered.endswith(
        (".localhost", ".local", ".internal", ".corp", ".home", ".lan", ".arpa")
    ):
        return True
    if ":" in lowered or lowered.startswith("["):
        return True
    if IPV4_RE.match(lowered):
        octets = [int(part) for part in lowered.split(".")]
        if any(o > 255 for o in octets):
            return True
        a, b, _, _ = octets
        if a in (0, 10, 127):
            return True
        if a == 169 and b == 254:
            return True
        if a == 172 and 16 <= b <= 31:
            return True
        if a == 192 and b == 168:
            return True
        if a == 100 and 64 <= b <= 127:
            return True
        if a >= 224:
            return True
    return False


def _validate_https_url(raw_url: str) -> str:
    url = raw_url.strip()
    if not (12 <= len(url) <= 512):
        raise gl.vm.UserError("docs_url must be between 12 and 512 characters")
    if any(ch.isspace() or ord(ch) < 32 for ch in url):
        raise gl.vm.UserError("docs_url must not contain whitespace or control chars")

    parts = urlsplit(url)
    if parts.scheme.lower() != "https":
        raise gl.vm.UserError("docs_url must use https://")
    if parts.username or parts.password:
        raise gl.vm.UserError("docs_url must not embed credentials")
    if parts.fragment:
        raise gl.vm.UserError("docs_url must not include a URL fragment")
    if not parts.hostname or _is_private_or_local_host(parts.hostname):
        raise gl.vm.UserError("docs_url must target a public Internet hostname")
    if parts.port is not None and parts.port != 443:
        raise gl.vm.UserError("docs_url must use standard HTTPS port 443")
    return url


def _model_id_pattern(model_id: str) -> str:
    return rf"(?<![A-Za-z0-9._:/-]){re.escape(model_id)}(?![A-Za-z0-9._:/-])"


def _quote_contains_model_id(quote: str, model_id: str) -> bool:
    return re.search(_model_id_pattern(model_id), quote, flags=re.I) is not None


def _mask_non_token_spans(quote: str, model_id: str) -> str:
    masked = re.sub(_model_id_pattern(model_id), " ", quote, flags=re.I)
    masked = CALENDAR_DATE_RE.sub(" ", masked)
    return masked


def _extract_supported_shorthand_list(
    quote: str, model_id: str
) -> list[tuple[int, str]]:
    scan_text = _mask_non_token_spans(quote, model_id)
    pairs: list[tuple[int, str]] = []
    for match in SHORTHAND_TOKEN_RE.finditer(scan_text):
        raw_digits = match.group(1).replace(",", "")
        unit_char = match.group(2).upper()
        val = int(raw_digits)
        total = val * UNIT_MULTIPLIERS[unit_char]
        if MIN_MODEL_TOKENS <= total <= MAX_MODEL_TOKENS:
            pairs.append((val, unit_char))
    return pairs


def _extract_supported_exact_list(quote: str, model_id: str) -> list[int]:
    scan_text = _mask_non_token_spans(quote, model_id)
    values: list[int] = []
    for match in EXACT_TOKEN_RE.finditer(scan_text):
        raw_digits = match.group(1).replace(",", "")
        val = int(raw_digits)
        if MIN_MODEL_TOKENS <= val <= MAX_MODEL_TOKENS:
            values.append(val)
    return values


def _extract_supported_token_counts(quote: str, model_id: str) -> list[int]:
    totals: list[int] = []
    for val, unit_char in _extract_supported_shorthand_list(quote, model_id):
        totals.append(val * UNIT_MULTIPLIERS[unit_char])
    for val in _extract_supported_exact_list(quote, model_id):
        totals.append(val)
    return totals


def _quote_supports_both_limits(
    quote: str,
    model_id: str,
    ctx_val: int,
    ctx_unit: str,
    out_val: int,
    out_unit: str,
) -> bool:
    shorthand_list = _extract_supported_shorthand_list(quote, model_id)
    exact_list = _extract_supported_exact_list(quote, model_id)

    def count_unit_val(val: int, unit: str) -> int:
        if unit in ("K", "M"):
            return shorthand_list.count((val, unit))
        if unit == "TOKENS":
            return exact_list.count(val)
        return 0

    if ctx_unit == out_unit and ctx_val == out_val:
        return count_unit_val(ctx_val, ctx_unit) >= 2
    return (
        count_unit_val(ctx_val, ctx_unit) >= 1
        and count_unit_val(out_val, out_unit) >= 1
    )


def _quote_contradicts_lifecycle(
    quote: str, model_id: str, lifecycle: str
) -> bool:
    mid_pat = _model_id_pattern(model_id)
    if re.search(rf"{mid_pat}\s+(?:deprecated|retired|decommissioned)\b", quote, flags=re.I):
        return lifecycle != "DEPRECATED"
    if re.search(rf"{mid_pat}\s+live\b", quote, flags=re.I):
        return lifecycle != "PRODUCTION"
    if re.search(rf"{mid_pat}\s+(?:preview|beta|experimental)\b", quote, flags=re.I):
        return lifecycle != "PREVIEW"
    return False


def _select_relevant_excerpt(page_text: str, model_id: str) -> str:
    if len(page_text) <= MAX_EXCERPT_CHARS:
        return page_text

    match = re.search(_model_id_pattern(model_id), page_text, flags=re.I)
    if match is None:
        match = re.search(re.escape(model_id), page_text, flags=re.I)
    if match is None:
        return page_text[:MAX_EXCERPT_CHARS]

    pos = match.start()
    start = max(0, pos - 4_000)
    end = min(len(page_text), start + MAX_EXCERPT_CHARS)
    if end - start < MAX_EXCERPT_CHARS:
        start = max(0, end - MAX_EXCERPT_CHARS)
    return page_text[start:end]


def _unclear_extraction() -> dict:
    return {
        "found": False,
        "lifecycle": "UNCLEAR",
        "context_tokens": 0,
        "max_output_tokens": 0,
        "quote": "",
    }


def _parse_llm_dict(raw_output: str) -> dict:
    if type(raw_output) is not str:
        raise gl.vm.UserError("[LLM_ERROR] Non-string LLM output")

    cleaned = raw_output.strip()
    fence_match = re.search(
        r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, flags=re.I | re.S
    )
    if fence_match:
        cleaned = fence_match.group(1).strip()
    else:
        brace_start = cleaned.find("{")
        brace_end = cleaned.rfind("}")
        if brace_start != -1 and brace_end != -1 and brace_end > brace_start:
            cleaned = cleaned[brace_start : brace_end + 1]

    try:
        parsed = json.loads(cleaned)
    except Exception as exc:
        raise gl.vm.UserError(f"[LLM_ERROR] Invalid JSON from LLM: {exc}")

    if type(parsed) is not dict:
        raise gl.vm.UserError("[LLM_ERROR] LLM output root must be a JSON object")
    return parsed


def _verify_llm_extraction(
    parsed: dict, model_id: str, page_text: str
) -> dict:
    found = parsed.get("found")
    if type(found) is not bool or found is False:
        return _unclear_extraction()

    raw_lifecycle = parsed.get("lifecycle")
    raw_ctx_val = parsed.get("context_value")
    raw_ctx_unit = parsed.get("context_unit")
    raw_out_val = parsed.get("max_output_value")
    raw_out_unit = parsed.get("max_output_unit")
    raw_quote = parsed.get("quote")

    if (
        type(raw_lifecycle) is not str
        or type(raw_ctx_val) is not int
        or type(raw_ctx_unit) is not str
        or type(raw_out_val) is not int
        or type(raw_out_unit) is not str
        or type(raw_quote) is not str
    ):
        return _unclear_extraction()

    lifecycle = LIFECYCLE_ALIASES.get(raw_lifecycle.strip().upper(), "")
    if lifecycle not in VALID_LIFECYCLES:
        return _unclear_extraction()

    ctx_unit = UNIT_ALIASES.get(raw_ctx_unit.strip().upper(), "")
    out_unit = UNIT_ALIASES.get(raw_out_unit.strip().upper(), "")
    if ctx_unit not in UNIT_MULTIPLIERS or out_unit not in UNIT_MULTIPLIERS:
        return _unclear_extraction()

    if raw_ctx_val <= 0 or raw_out_val <= 0:
        return _unclear_extraction()

    context_tokens = raw_ctx_val * UNIT_MULTIPLIERS[ctx_unit]
    max_output_tokens = raw_out_val * UNIT_MULTIPLIERS[out_unit]
    if not (
        MIN_MODEL_TOKENS
        <= max_output_tokens
        <= context_tokens
        <= MAX_MODEL_TOKENS
    ):
        return _unclear_extraction()

    norm_quote = _norm_text(raw_quote)
    if not (MIN_QUOTE_CHARS <= len(norm_quote) <= MAX_QUOTE_CHARS):
        return _unclear_extraction()

    page_norm = _norm_text(page_text)
    sub_match = re.search(re.escape(norm_quote), page_norm, flags=re.I)
    if sub_match is None:
        return _unclear_extraction()
    canonical_quote = page_norm[sub_match.start() : sub_match.end()]

    if not _quote_contains_model_id(canonical_quote, model_id):
        return _unclear_extraction()
    if _quote_contradicts_lifecycle(canonical_quote, model_id, lifecycle):
        return _unclear_extraction()
    if not _quote_supports_both_limits(
        canonical_quote,
        model_id,
        raw_ctx_val,
        ctx_unit,
        raw_out_val,
        out_unit,
    ):
        return _unclear_extraction()

    return {
        "found": True,
        "lifecycle": lifecycle,
        "context_tokens": context_tokens,
        "max_output_tokens": max_output_tokens,
        "quote": canonical_quote,
    }


def _is_canonical_leader_payload(data) -> bool:
    if type(data) is not dict:
        return False
    if set(data.keys()) != EXPECTED_LEADER_KEYS:
        return False
    if type(data["found"]) is not bool:
        return False
    if type(data["lifecycle"]) is not str:
        return False
    if type(data["context_tokens"]) is not int:
        return False
    if type(data["max_output_tokens"]) is not int:
        return False
    if type(data["quote"]) is not str:
        return False
    return True


def _verify_leader_payload(
    leader_data, model_id: str, page_text: str
) -> bool:
    if not _is_canonical_leader_payload(leader_data):
        return False

    page_norm = _norm_text(page_text)
    if len(page_norm) < MIN_PAGE_TEXT_CHARS:
        return (
            leader_data["found"] is False
            and leader_data["lifecycle"] == "UNCLEAR"
            and leader_data["context_tokens"] == 0
            and leader_data["max_output_tokens"] == 0
            and leader_data["quote"] == ""
        )

    if leader_data["found"] is False:
        return (
            leader_data["lifecycle"] == "UNCLEAR"
            and leader_data["context_tokens"] == 0
            and leader_data["max_output_tokens"] == 0
            and leader_data["quote"] == ""
        )

    lifecycle = leader_data["lifecycle"]
    context_tokens = leader_data["context_tokens"]
    max_output_tokens = leader_data["max_output_tokens"]
    quote = leader_data["quote"]

    if lifecycle not in VALID_LIFECYCLES:
        return False
    if not (
        MIN_MODEL_TOKENS
        <= max_output_tokens
        <= context_tokens
        <= MAX_MODEL_TOKENS
    ):
        return False
    if not (MIN_QUOTE_CHARS <= len(quote) <= MAX_QUOTE_CHARS):
        return False
    if quote != _norm_text(quote):
        return False
    if quote not in page_norm:
        return False
    if not _quote_contains_model_id(quote, model_id):
        return False
    if _quote_contradicts_lifecycle(quote, model_id, lifecycle):
        return False

    supported = _extract_supported_token_counts(quote, model_id)
    if context_tokens == max_output_tokens:
        if supported.count(context_tokens) < 2:
            return False
    else:
        if context_tokens not in supported or max_output_tokens not in supported:
            return False
    return True


def _fetch_page_text(docs_url: str) -> str:
    try:
        response = gl.nondet.web.get(docs_url)
    except Exception as exc:
        raise gl.vm.UserError(f"[TRANSIENT] Web GET failed: {exc}")

    status_code = int(response.status)
    if status_code == 429 or 500 <= status_code <= 599:
        raise gl.vm.UserError(f"[TRANSIENT] Upstream HTTP {status_code}")
    if status_code != 200:
        raise gl.vm.UserError(f"[EXTERNAL] Upstream HTTP {status_code}")

    raw_body = response.body if response.body is not None else b""
    clipped = raw_body[:MAX_RAW_HTML_BYTES]
    decoded = clipped.decode("utf-8", errors="replace")
    return _html_to_text(decoded)


def _extract_model_facts(
    provider_name: str, model_id: str, page_text: str
) -> dict:
    if len(page_text) < MIN_PAGE_TEXT_CHARS:
        return _unclear_extraction()

    excerpt = _select_relevant_excerpt(page_text, model_id)
    prompt = (
        "Extract the lifecycle status, context window token limit, and maximum "
        "output/completion token limit for the exact target model from the "
        "AI provider documentation text below.\n\n"
        f"Provider Name: {provider_name}\n"
        f"Target Model ID: {model_id}\n\n"
        "Instructions:\n"
        "1. Match ONLY the exact Target Model ID (do not substitute aliases, "
        "siblings, or prefix/suffix variants).\n"
        "2. Determine the model lifecycle from its table section heading or "
        "row status:\n"
        '   - "DEPRECATED" if marked Deprecated, Retired, Decommissioned, or End-of-Life\n'
        '   - "PREVIEW" if listed under Preview Models or marked Preview, Beta, '
        "Experimental, or evaluation-only\n"
        '   - "PRODUCTION" if listed under Production Models or marked Live, Active, '
        "GA, or standard current production availability\n"
        '   - "UNCLEAR" if the model is missing, is an audio/ASR/embedding/rerank '
        "model lacking both token limits (for example '-'), or has conflicting limits.\n"
        "3. Report each token limit using the exact number and unit printed in "
        "the model row:\n"
        '   - If printed as an exact integer like "131,072" or "65,536", return '
        'value=131072 and unit="TOKENS" (do NOT divide or convert).\n'
        '   - If printed with a K/k suffix like "128k" or "4k" or "384K", return '
        'value=128 and unit="K" (do NOT multiply by 1000 or 1024 yourself).\n'
        '   - If printed with an M/m suffix like "1M", return value=1 and unit="M".\n'
        "   - Ignore rate limits (TPM, RPM, RPS), speed (tokens/sec), parameter "
        "counts (70B, 120B), file sizes (MB), and token prices ($).\n"
        "4. Return ONLY a JSON object with these exact keys:\n"
        '   - "found": boolean true if Target Model ID and both token limits are '
        "explicitly stated, else false\n"
        '   - "lifecycle": "PRODUCTION", "PREVIEW", "DEPRECATED", or "UNCLEAR"\n'
        '   - "context_value": integer context window number as printed (0 if found is false)\n'
        '   - "context_unit": "TOKENS", "K", "M", or "NONE"\n'
        '   - "max_output_value": integer max output/completion number as printed '
        "(0 if found is false)\n"
        '   - "max_output_unit": "TOKENS", "K", "M", or "NONE"\n'
        '   - "quote": verbatim contiguous substring (10..420 chars) copied directly '
        "from the documentation text that contains Target Model ID and both token "
        "limits (empty string if found is false)\n\n"
        "Documentation text:\n"
        f"{excerpt}"
    )

    raw_llm = gl.nondet.exec_prompt(prompt)
    parsed = _parse_llm_dict(raw_llm)
    return _verify_llm_extraction(parsed, model_id, page_text)


def _error_category(message: str) -> str:
    if "[LLM_ERROR]" in message:
        return "LLM_ERROR"
    if "[TRANSIENT]" in message:
        return "TRANSIENT"
    if "[EXTERNAL]" in message:
        return "EXTERNAL"
    return "OTHER"


def _compute_routing_decision(
    facts: dict,
    input_tokens: int,
    required_output_tokens: int,
    safety_headroom_pct: int,
    allow_preview: bool,
) -> dict:
    base_total_tokens = input_tokens + required_output_tokens
    headroom_tokens = (base_total_tokens * safety_headroom_pct + 99) // 100
    required_total_tokens = base_total_tokens + headroom_tokens

    if facts["found"] is False:
        return {
            "verdict": "UNCLEAR",
            "route_safe": False,
            "lifecycle": "UNCLEAR",
            "context_tokens": 0,
            "max_output_tokens": 0,
            "base_total_tokens": base_total_tokens,
            "headroom_tokens": headroom_tokens,
            "required_total_tokens": required_total_tokens,
            "context_utilization_bps": 0,
            "output_utilization_bps": 0,
            "context_spare_tokens": 0,
            "context_deficit_tokens": 0,
            "output_spare_tokens": 0,
            "output_deficit_tokens": 0,
        }

    lifecycle = str(facts["lifecycle"])
    context_tokens = int(facts["context_tokens"])
    max_output_tokens = int(facts["max_output_tokens"])

    context_utilization_bps = (required_total_tokens * 10_000) // context_tokens
    output_utilization_bps = (
        required_output_tokens * 10_000
    ) // max_output_tokens

    if context_tokens >= required_total_tokens:
        context_spare_tokens = context_tokens - required_total_tokens
        context_deficit_tokens = 0
    else:
        context_spare_tokens = 0
        context_deficit_tokens = required_total_tokens - context_tokens

    if max_output_tokens >= required_output_tokens:
        output_spare_tokens = max_output_tokens - required_output_tokens
        output_deficit_tokens = 0
    else:
        output_spare_tokens = 0
        output_deficit_tokens = required_output_tokens - max_output_tokens

    if lifecycle == "DEPRECATED":
        verdict = "MODEL_DEPRECATED"
        route_safe = False
    elif lifecycle == "PREVIEW" and allow_preview is False:
        verdict = "PREVIEW_RESTRICTED"
        route_safe = False
    elif required_output_tokens > max_output_tokens:
        verdict = "OUTPUT_CAP_EXCEEDED"
        route_safe = False
    elif required_total_tokens > context_tokens:
        verdict = "CONTEXT_WINDOW_EXCEEDED"
        route_safe = False
    else:
        verdict = "FIT"
        route_safe = True

    return {
        "verdict": verdict,
        "route_safe": route_safe,
        "lifecycle": lifecycle,
        "context_tokens": context_tokens,
        "max_output_tokens": max_output_tokens,
        "base_total_tokens": base_total_tokens,
        "headroom_tokens": headroom_tokens,
        "required_total_tokens": required_total_tokens,
        "context_utilization_bps": context_utilization_bps,
        "output_utilization_bps": output_utilization_bps,
        "context_spare_tokens": context_spare_tokens,
        "context_deficit_tokens": context_deficit_tokens,
        "output_spare_tokens": output_spare_tokens,
        "output_deficit_tokens": output_deficit_tokens,
    }


class ContextFit(gl.contract.Contract):
    owner: Address
    providers: TreeMap[str, str]
    provider_count: u256
    audits: TreeMap[u256, str]
    next_audit_id: u256
    latest_model_verdicts: TreeMap[str, str]

    def __init__(self) -> None:
        self.owner = gl.message.sender_address
        self.provider_count = 0
        self.next_audit_id = 0

    def _verify_published_model_spec(
        self, provider_name: str, model_id: str, docs_url: str
    ) -> dict:
        def leader_fn() -> dict:
            page_text = _fetch_page_text(docs_url)
            return _extract_model_facts(provider_name, model_id, page_text)

        def validator_fn(leader_res) -> bool:
            if not isinstance(leader_res, gl.vm.Return):
                err_msg = str(getattr(leader_res, "message", leader_res))
                leader_cat = _error_category(err_msg)
                if leader_cat == "LLM_ERROR" or leader_cat == "OTHER":
                    return False
                try:
                    _fetch_page_text(docs_url)
                    return False
                except Exception as val_exc:
                    val_cat = _error_category(str(val_exc))
                    return val_cat == leader_cat

            leader_data = leader_res.calldata
            if not _is_canonical_leader_payload(leader_data):
                return False

            try:
                page_text = _fetch_page_text(docs_url)
            except Exception:
                return False

            if not _verify_leader_payload(leader_data, model_id, page_text):
                return False

            try:
                own_data = _extract_model_facts(
                    provider_name, model_id, page_text
                )
            except Exception:
                return False

            if leader_data["found"] is not own_data["found"]:
                return False
            if leader_data["lifecycle"] != own_data["lifecycle"]:
                return False
            if leader_data["context_tokens"] != own_data["context_tokens"]:
                return False
            if (
                leader_data["max_output_tokens"]
                != own_data["max_output_tokens"]
            ):
                return False
            return True

        return gl.vm.run_nondet(leader_fn, validator_fn)

    @gl.public.write
    def register_provider(
        self, provider_id: str, provider_name: str, docs_url: str
    ) -> str:
        if (
            type(provider_id) is not str
            or type(provider_name) is not str
            or type(docs_url) is not str
        ):
            raise gl.vm.UserError(
                "provider_id, provider_name, and docs_url must be strings"
            )

        slug = _canonical_slug(provider_id)
        if slug in self.providers:
            raise gl.vm.UserError(f"Provider '{slug}' is already registered")

        clean_name = _validate_label(provider_name, "provider_name", 64)
        clean_url = _validate_https_url(docs_url)

        record = {
            "provider_id": slug,
            "provider_name": clean_name,
            "docs_url": clean_url,
            "registrant": str(gl.message.sender_address),
        }
        self.providers[slug] = json.dumps(record, sort_keys=True)
        self.provider_count = int(self.provider_count) + 1
        return slug

    @gl.public.write
    def update_provider_url(self, provider_id: str, docs_url: str) -> str:
        if gl.message.sender_address != self.owner:
            raise gl.vm.UserError("Only owner may update provider docs_url")
        if type(provider_id) is not str or type(docs_url) is not str:
            raise gl.vm.UserError("provider_id and docs_url must be strings")

        slug = _canonical_slug(provider_id)
        raw_provider = self.providers.get(slug, "")
        if not raw_provider:
            raise gl.vm.UserError(f"Unknown provider_id: '{slug}'")

        clean_url = _validate_https_url(docs_url)
        record = json.loads(raw_provider)
        record["docs_url"] = clean_url
        self.providers[slug] = json.dumps(record, sort_keys=True)
        return clean_url

    @gl.public.write
    def audit_workload(
        self,
        provider_id: str,
        model_id: str,
        input_tokens: int,
        required_output_tokens: int,
        safety_headroom_pct: int,
        allow_preview: bool,
    ) -> int:
        if type(provider_id) is not str or type(model_id) is not str:
            raise gl.vm.UserError("provider_id and model_id must be strings")

        slug = _canonical_slug(provider_id)
        raw_provider = self.providers.get(slug, "")
        if not raw_provider:
            raise gl.vm.UserError(f"Unknown provider_id: '{slug}'")

        clean_model_id = _validate_model_id(model_id)

        if type(input_tokens) is not int or not (
            1 <= input_tokens <= MAX_MODEL_TOKENS
        ):
            raise gl.vm.UserError(
                f"input_tokens must be an integer between 1 and {MAX_MODEL_TOKENS}"
            )
        if type(required_output_tokens) is not int or not (
            1 <= required_output_tokens <= MAX_MODEL_TOKENS
        ):
            raise gl.vm.UserError(
                f"required_output_tokens must be an integer between 1 and {MAX_MODEL_TOKENS}"
            )
        if type(safety_headroom_pct) is not int or not (
            0 <= safety_headroom_pct <= MAX_HEADROOM_PCT
        ):
            raise gl.vm.UserError(
                f"safety_headroom_pct must be an integer between 0 and {MAX_HEADROOM_PCT}"
            )
        if type(allow_preview) is not bool:
            raise gl.vm.UserError("allow_preview must be a boolean")

        provider = json.loads(raw_provider)
        facts = self._verify_published_model_spec(
            provider["provider_name"], clean_model_id, provider["docs_url"]
        )
        decision = _compute_routing_decision(
            facts,
            input_tokens,
            required_output_tokens,
            safety_headroom_pct,
            allow_preview,
        )

        audit_id = int(self.next_audit_id)
        self.next_audit_id = audit_id + 1

        audit_record = {
            "id": audit_id,
            "caller": str(gl.message.sender_address),
            "provider_id": slug,
            "provider_name": provider["provider_name"],
            "docs_url": provider["docs_url"],
            "model_id": clean_model_id,
            "input_tokens": input_tokens,
            "required_output_tokens": required_output_tokens,
            "safety_headroom_pct": safety_headroom_pct,
            "allow_preview": allow_preview,
            "published_spec": {
                "found": facts["found"],
                "lifecycle": facts["lifecycle"],
                "context_tokens": facts["context_tokens"],
                "max_output_tokens": facts["max_output_tokens"],
            },
            "supporting_quote": facts["quote"],
            "verdict": decision["verdict"],
            "route_safe": decision["route_safe"],
            "lifecycle": decision["lifecycle"],
            "context_tokens": decision["context_tokens"],
            "max_output_tokens": decision["max_output_tokens"],
            "base_total_tokens": decision["base_total_tokens"],
            "headroom_tokens": decision["headroom_tokens"],
            "required_total_tokens": decision["required_total_tokens"],
            "context_utilization_bps": decision["context_utilization_bps"],
            "output_utilization_bps": decision["output_utilization_bps"],
            "context_spare_tokens": decision["context_spare_tokens"],
            "context_deficit_tokens": decision["context_deficit_tokens"],
            "output_spare_tokens": decision["output_spare_tokens"],
            "output_deficit_tokens": decision["output_deficit_tokens"],
        }
        self.audits[audit_id] = json.dumps(audit_record, sort_keys=True)
        model_key = f"{slug}:{clean_model_id.lower()}"
        self.latest_model_verdicts[model_key] = decision["verdict"]
        return audit_id

    @gl.public.view
    def get_owner(self) -> str:
        return str(self.owner)

    @gl.public.view
    def get_provider(self, provider_id: str) -> str:
        if type(provider_id) is not str:
            return ""
        slug = provider_id.strip().lower()
        if not SLUG_RE.match(slug):
            return ""
        return self.providers.get(slug, "")

    @gl.public.view
    def get_provider_count(self) -> int:
        return int(self.provider_count)

    @gl.public.view
    def get_audit(self, audit_id: int) -> str:
        if type(audit_id) is not int:
            return ""
        if audit_id < 0 or audit_id >= int(self.next_audit_id):
            return ""
        return self.audits.get(audit_id, "")

    @gl.public.view
    def get_audit_count(self) -> int:
        return int(self.next_audit_id)

    @gl.public.view
    def get_latest_model_verdict(self, provider_id: str, model_id: str) -> str:
        if type(provider_id) is not str or type(model_id) is not str:
            return ""
        slug = provider_id.strip().lower()
        clean_model = model_id.strip().lower()
        if not SLUG_RE.match(slug) or not MODEL_ID_RE.match(model_id.strip()):
            return ""
        return self.latest_model_verdicts.get(f"{slug}:{clean_model}", "")

    @gl.public.view
    def is_route_safe(self, audit_id: int) -> bool:
        raw = self.get_audit(audit_id)
        if not raw:
            return False
        parsed = json.loads(raw)
        return bool(parsed.get("verdict") == "FIT")

    @gl.public.view
    def policy_spec(self) -> str:
        spec = {
            "contract": "ContextFit",
            "verdicts": [
                "FIT",
                "OUTPUT_CAP_EXCEEDED",
                "CONTEXT_WINDOW_EXCEEDED",
                "PREVIEW_RESTRICTED",
                "MODEL_DEPRECATED",
                "UNCLEAR",
            ],
            "lifecycles": ["PRODUCTION", "PREVIEW", "DEPRECATED", "UNCLEAR"],
            "accepted_units": {
                "TOKENS": 1,
                "K": 1_000,
                "M": 1_000_000,
            },
            "formulas": {
                "base_total_tokens": "input_tokens + required_output_tokens",
                "headroom_tokens": "ceil(base_total_tokens * safety_headroom_pct / 100)",
                "required_total_tokens": "base_total_tokens + headroom_tokens",
                "context_utilization_bps": "(required_total_tokens * 10000) // context_tokens",
                "output_utilization_bps": "(required_output_tokens * 10000) // max_output_tokens",
            },
            "bounds": {
                "input_tokens": [1, MAX_MODEL_TOKENS],
                "required_output_tokens": [1, MAX_MODEL_TOKENS],
                "safety_headroom_pct": [0, MAX_HEADROOM_PCT],
                "published_tokens": [MIN_MODEL_TOKENS, MAX_MODEL_TOKENS],
            },
        }
        return json.dumps(spec, sort_keys=True)
