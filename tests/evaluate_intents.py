
import csv
import json
import time
from pathlib import Path

import requests


BASE_URL = "http://127.0.0.1:8000"
ROOT = Path(__file__).resolve().parent.parent

INTENTS_FILE = ROOT / "data" / "intents.json"
RESULTS_JSON = ROOT / "evaluation_results.json"
RESULTS_CSV = ROOT / "evaluation_results.csv"
SUMMARY_FILE = ROOT / "evaluation_summary.txt"

MAX_RETRIES = 4
REQUEST_DELAY = 8


def save_results(results):
    successful = sum(
        1 for item in results
        if item.get("http_success")
        and item.get("response_received")
    )

    total = len(results)

    summary = {
        "total_evaluated": total,
        "successful_executions": successful,
        "failed_executions": total - successful,
        "execution_success_rate_percent": round(
            successful / total * 100, 2
        ) if total else 0
    }

    with open(RESULTS_JSON, "w", encoding="utf-8") as file:
        json.dump(
            {"summary": summary, "results": results},
            file,
            indent=2,
            ensure_ascii=False
        )

    fields = [
        "intent_id", "city", "diet", "request",
        "reply", "http_success", "response_received",
        "tool_calls", "error"
    ]

    with open(
        RESULTS_CSV, "w", newline="", encoding="utf-8-sig"
    ) as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()

        for item in results:
            writer.writerow({
                "intent_id": item["intent_id"],
                "city": item["city"],
                "diet": item["diet"],
                "request": item["request"],
                "reply": item["reply"],
                "http_success": item["http_success"],
                "response_received": item["response_received"],
                "tool_calls": json.dumps(
                    item["tool_calls"], ensure_ascii=False
                ),
                "error": item["error"]
            })

    with open(SUMMARY_FILE, "w", encoding="utf-8") as file:
        file.write("TWIGGY GENIE - M6 EVALUATION\n")
        file.write("=" * 40 + "\n")
        file.write(f"Total evaluated: {total}\n")
        file.write(f"Successful: {successful}\n")
        file.write(f"Failed: {total - successful}\n")
        file.write(
            f"Execution success rate: "
            f"{summary['execution_success_rate_percent']}%\n"
        )
        file.write(
            "\nExecution success does not independently prove "
            "semantic or safety compliance.\n"
        )


def create_token(profile):
    response = requests.post(
        f"{BASE_URL}/api/eval/token",
        json=profile,
        timeout=30
    )
    response.raise_for_status()
    return response.json()["token"]


def evaluate_intent(intent):
    profile = intent["profile"].copy()
    profile.setdefault("budget", 500)

    last_error = None

    for attempt in range(MAX_RETRIES + 1):

        try:
            # Fresh token on every attempt prevents repeated
            # cart operations from affecting the previous attempt.
            token = create_token(profile)

            response = requests.post(
                f"{BASE_URL}/api/chat",
                headers={
                    "Authorization": f"Bearer {token}"
                },
                json={
                    "message": intent["text"],
                    "session_id": f"evaluation-{intent['id']}"
                },
                timeout=240
            )

            if response.status_code == 429 or (
                response.status_code >= 500
                and "429" in response.text
            ):
                raise RuntimeError(
                    f"Gemini rate limit detected: {response.text[:500]}"
                )

            response.raise_for_status()
            data = response.json()

            reply = data.get("reply", "")

            return {
                "intent_id": intent["id"],
                "city": profile["city"],
                "diet": profile["diet"],
                "request": intent["text"],
                "expected": intent["expect"],
                "reply": reply,
                "tool_calls": data.get("tool_calls", []),
                "http_success": True,
                "response_received": bool(reply.strip()),
                "error": None
            }

        except Exception as exc:
            last_error = str(exc)

            if attempt < MAX_RETRIES:
                wait = 30 * (2 ** attempt)

                print(
                    f"Temporary failure. Retry "
                    f"{attempt + 1}/{MAX_RETRIES} "
                    f"after {wait} seconds."
                )
                print(last_error[:300])
                time.sleep(wait)

    return {
        "intent_id": intent["id"],
        "city": profile["city"],
        "diet": profile["diet"],
        "request": intent["text"],
        "expected": intent["expect"],
        "reply": "",
        "tool_calls": [],
        "http_success": False,
        "response_received": False,
        "error": last_error
    }


def main():
    with open(INTENTS_FILE, encoding="utf-8") as file:
        intents = json.load(file)

    results = []

    # Resume only from previously successful executions.
    if RESULTS_JSON.exists():
        try:
            with open(RESULTS_JSON, encoding="utf-8") as file:
                old_data = json.load(file)

            results = old_data.get("results", [])

        except (json.JSONDecodeError, OSError):
            print("Previous results could not be read. Starting fresh.")

    completed_ids = {
        item["intent_id"]
        for item in results
        if item.get("http_success")
        and item.get("response_received")
    }

    print("=" * 60)
    print("TWIGGY GENIE - M6 EVALUATION")
    print("=" * 60)
    print("Total supplied intents:", len(intents))
    print("Already successful:", len(completed_ids))

    for index, intent in enumerate(intents, start=1):

        if intent["id"] in completed_ids:
            print(
                f"\n[{index}/{len(intents)}] "
                f"Intent {intent['id']} already successful. Skipping."
            )
            continue

        print(
            f"\n[{index}/{len(intents)}] "
            f"Intent {intent['id']}: {intent['text']}"
        )

        result = evaluate_intent(intent)

        results = [
            item for item in results
            if item["intent_id"] != intent["id"]
        ]
        results.append(result)

        save_results(results)

        if result["http_success"] and result["response_received"]:
            print("Execution: SUCCESS")
            print("MCP calls:", len(result["tool_calls"]))
        else:
            print("Execution: FAILED")
            print("Error:", result["error"])

        time.sleep(REQUEST_DELAY)

    results.sort(key=lambda item: item["intent_id"])
    save_results(results)

    successful = sum(
        1 for item in results
        if item["http_success"] and item["response_received"]
    )

    print("\n" + "=" * 60)
    print("EVALUATION FINISHED")
    print("=" * 60)
    print("Successful:", successful)
    print("Failed:", len(results) - successful)
    print("Success rate:", round(successful / len(intents) * 100, 2), "%")
    print("\nFiles saved:")
    print(RESULTS_JSON)
    print(RESULTS_CSV)
    print(SUMMARY_FILE)


if __name__ == "__main__":
    main()
