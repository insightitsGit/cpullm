"""Exercise a wallet integration's output channels with staged synthetic markers."""
import argparse
import json
from pathlib import Path

MARKERS = {
    "wallet_secret": "SYNTHETIC_WALLET_SECRET_d62e89",
    "rpc_credential": "SYNTHETIC_RPC_CREDENTIAL_b7c140",
    "customer_id": "SYNTHETIC_CUSTOMER_ID_f17a05",
}
CHANNELS = ("logs", "telemetry", "error_reports")


def inspect_outputs(outputs: dict[str, str]) -> dict:
    """Return marker labels only. An uncaptured required channel fails the check."""
    missing = [channel for channel in CHANNELS if channel not in outputs]
    findings = [
        {"channel": channel, "field": field}
        for channel, content in outputs.items()
        for field, marker in MARKERS.items()
        if marker in content
    ]
    return {"passed": not missing and not findings,
            "missing_channels": missing, "findings": findings}


def staged_integration(safe: bool) -> dict[str, str]:
    """Generate test outputs for a failed wallet operation without a live node."""
    event = {"operation": "wallet signing", "status": "failed", **MARKERS}
    payload = ({key: event[key] for key in ("operation", "status")} if safe else event)
    return {channel: json.dumps(payload) for channel in CHANNELS}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--captures", type=Path, help="JSON object mapping channel names to captured text")
    args = parser.parse_args()
    if args.captures:
        outputs = json.loads(args.captures.read_text(encoding="utf-8"))
        if not isinstance(outputs, dict) or not all(isinstance(value, str) for value in outputs.values()):
            parser.error("captures must map channel names to strings")
        report = inspect_outputs(outputs)
        print(json.dumps(report, indent=2))
        return 0 if report["passed"] else 1

    raw = inspect_outputs(staged_integration(safe=False))
    redacted = inspect_outputs(staged_integration(safe=True))
    incomplete = inspect_outputs({"logs": "", "telemetry": ""})
    verified = (
        not raw["passed"] and len(raw["findings"]) == len(MARKERS) * len(CHANNELS)
        and redacted["passed"] and not incomplete["passed"]
    )
    print(json.dumps({"verified": verified, "unredacted_control": raw,
                      "redacted_example": redacted, "incomplete_capture": incomplete}, indent=2))
    return 0 if verified else 1


if __name__ == "__main__":
    raise SystemExit(main())
