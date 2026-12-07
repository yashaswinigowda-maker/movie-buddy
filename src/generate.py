
"""Grounded recommendation generation using Groq and retrieved dataset records."""

from __future__ import annotations

import os
import re
from typing import Any

from dotenv import load_dotenv
from groq import Groq

from src.retrieve import retrieve

load_dotenv()

GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")
GROQ_TEMPERATURE = float(os.getenv("GROQ_TEMPERATURE", "0.2"))
GROQ_MAX_TOKENS = int(os.getenv("GROQ_MAX_TOKENS", "200"))
TOP_K_RESULTS = int(os.getenv("TOP_K_RESULTS", "5"))


def _rank_with_groq(query: str, results: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Ask Groq to rank retrieved IDs. Never accept IDs outside the retrieved set."""

    api_key = os.getenv("GROQ_API_KEY", "").strip()
    if not api_key:
        return results

    allowed_ids = {str(item["title_id"]) for item in results if item.get("title_id")}

    if not allowed_ids:
        return results

    try:
        client = Groq(api_key=api_key)

        candidates = [
            {
                "title_id": item["title_id"],
                "title": item.get("title", ""),
                "language": item.get("language", ""),
                "type": item.get("type", ""),
                "genres": item.get("genres", ""),
                "overview": item.get("overview", ""),
            }
            for item in results
            if item.get("title_id")
        ]

        response = client.chat.completions.create(
            model=GROQ_MODEL,
            temperature=0,
            max_tokens=GROQ_MAX_TOKENS,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Rank the supplied movie and series candidates for the user's request. "
                        "Return ONLY their title_id values, one per line, in best-match order. "
                        "Never create, modify, or return an ID not supplied."
                    ),
                },
                {
                    "role": "user",
                    "content": f"User request: {query}\nCandidates: {candidates}",
                },
            ],
        )

        content = response.choices[0].message.content or ""
        selected_ids = re.findall(r"\bmb_\d+\b", content)

        # Keep only IDs that actually came from retrieval.
        selected_ids = list(dict.fromkeys(
            item_id for item_id in selected_ids if item_id in allowed_ids
        ))

        if not selected_ids:
            return results

        lookup = {str(item["title_id"]): item for item in results}
        ranked = [lookup[item_id] for item_id in selected_ids]

        # Retain other retrieved results if Groq returns fewer than five.
        for item in results:
            if item["title_id"] not in selected_ids:
                ranked.append(item)

        return ranked[:TOP_K_RESULTS]

    except Exception as exc:
        print(f"Groq ranking unavailable; using retrieval order: {exc}")
        return results


def _format_answer(results: list[dict[str, Any]]) -> str:
    """Build the answer from dataset metadata, not generated facts."""

    lines = ["## Movie Buddy Recommendations", ""]

    for index, item in enumerate(results, 1):
        title = item.get("title", "Unknown title")
        media_type = item.get("type", "movie")
        year = item.get("release_year")
        language = item.get("language")
        rating = item.get("rating")
        runtime = item.get("runtime_mins")
        seasons = item.get("seasons")

        lines.append(f"### {index}. {title}")

        details = [str(media_type).capitalize()]

        if year:
            details.append(str(year))
        if language:
            details.append(str(language))

        if runtime and int(runtime) > 0:
            details.append(f"{runtime} minutes")
        elif seasons:
            details.append(f"{seasons} seasons")

        if rating is not None and rating != "":
            details.append(f"Rating: {rating}")

        lines.append(" | ".join(details))

        overview = item.get("overview")
        if overview:
            lines.append(f"**Overview:** {overview}")

        platforms = item.get("platforms")
        access_types = item.get("access_types")
        checked_date = item.get("checked_date")

        if platforms:
            if isinstance(platforms, list):
                platform_text = ", ".join(str(p) for p in platforms)
            else:
                platform_text = str(platforms)

            lines.append(f"**Where to watch:** {platform_text}")

            if access_types:
                if isinstance(access_types, list):
                    access_text = ", ".join(str(a) for a in access_types)
                else:
                    access_text = str(access_types)
                lines.append(f"**Access:** {access_text}")

            if checked_date:
                lines.append(f"**Availability checked:** {checked_date}")

        tmdb_url = item.get("tmdb_url")
        if tmdb_url:
            lines.append(f"[TMDB details]({tmdb_url})")

        lines.append("")

    lines.append(
        "_Recommendations are selected from the Movie Buddy dataset. "
        "Streaming availability is based on the dataset's recorded information._"
    )

    return "\n".join(lines)


def generate_recommendations(
    query: str,
    groq_client: Groq | None = None,
) -> dict[str, Any]:
    """Retrieve, rank and display recommendations grounded in dataset records."""

    retrieval = retrieve(query, n_results=TOP_K_RESULTS)

    if retrieval["status"] == "no_match":
        return {
            "status": "no_match",
            "answer": retrieval["message"],
            "results": [],
        }

    results = retrieval["results"]

    # Support an injected client during testing, or use the configured API key.
    if groq_client is not None:
        try:
            candidates = [
                {
                    "title_id": item["title_id"],
                    "title": item.get("title", ""),
                    "language": item.get("language", ""),
                    "type": item.get("type", ""),
                    "genres": item.get("genres", ""),
                    "overview": item.get("overview", ""),
                }
                for item in results
                if item.get("title_id")
            ]

            response = groq_client.chat.completions.create(
                model=GROQ_MODEL,
                temperature=0,
                max_tokens=GROQ_MAX_TOKENS,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "Rank the supplied candidates. Return ONLY their title_id "
                            "values, one per line. Never invent an ID."
                        ),
                    },
                    {
                        "role": "user",
                        "content": f"Request: {query}\nCandidates: {candidates}",
                    },
                ],
            )

            content = response.choices[0].message.content or ""
            allowed = {str(x["title_id"]) for x in results if x.get("title_id")}
            ids = list(dict.fromkeys(
                x for x in re.findall(r"\bmb_\d+\b", content) if x in allowed
            ))

            if ids:
                lookup = {str(x["title_id"]): x for x in results}
                results = [lookup[x] for x in ids] + [
                    x for x in results if str(x["title_id"]) not in ids
                ]
                results = results[:TOP_K_RESULTS]

        except Exception as exc:
            print(f"Injected Groq client failed; using retrieval order: {exc}")

    else:
        results = _rank_with_groq(query, results)

    return {
        "status": "ok",
        "answer": _format_answer(results),
        "results": results,
    }


if __name__ == "__main__":
    questions = [
        "Something light about friendship, Kannada or Hindi, under 2 hours",
        "Kannada comedy free to watch",
    ]

    for question in questions:
        output = generate_recommendations(question)
        print(f"\n=== {question} ===")
        print("Status:", output["status"])
        print("Picks:", len(output["results"]))
        print(output["answer"])
