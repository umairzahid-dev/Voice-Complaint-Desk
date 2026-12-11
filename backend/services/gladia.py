from __future__ import annotations

import asyncio
import logging
import time
from typing import Any

import httpx

from core.config import settings


logger = logging.getLogger(__name__)
POLL_INTERVAL_SECONDS = 2
POLL_TIMEOUT_SECONDS = 150


class GladiaError(RuntimeError):
    """A safe, user-facing category for transcription failures."""


async def transcribe_urdu_english(
    *,
    filename: str,
    content_type: str,
    audio_bytes: bytes,
) -> tuple[str, list[str]]:
    api_key_setting = settings.gladia_api_key
    api_key = api_key_setting.get_secret_value().strip() if api_key_setting else ""
    if not api_key:
        raise GladiaError("Voice transcription is not configured. Add GLADIA_API_KEY to backend/.env.")

    base_url = settings.gladia_base_url.rstrip("/")
    headers = {"x-gladia-key": api_key}
    timeout = httpx.Timeout(connect=15, read=45, write=60, pool=15)
    job_id: str | None = None

    async with httpx.AsyncClient(timeout=timeout) as client:
        try:
            upload_response = await client.post(
                f"{base_url}/v2/upload",
                headers=headers,
                files={
                    "audio": (
                        filename,
                        audio_bytes,
                        content_type or "application/octet-stream",
                    )
                },
            )
            upload_response.raise_for_status()
            upload_data: dict[str, Any] = upload_response.json()
            audio_url = upload_data.get("audio_url")
            if not audio_url:
                raise GladiaError("Gladia did not return an uploaded audio reference.")

            job_response = await client.post(
                f"{base_url}/v2/pre-recorded",
                headers=headers,
                json={
                    "audio_url": audio_url,
                    "language_config": {
                        "languages": ["ur", "en"],
                        "code_switching": True,
                    },
                },
            )
            job_response.raise_for_status()
            job_data: dict[str, Any] = job_response.json()
            job_id = job_data.get("id")
            if not job_id:
                raise GladiaError("Gladia did not return a transcription job ID.")

            deadline = time.monotonic() + POLL_TIMEOUT_SECONDS
            while time.monotonic() < deadline:
                result_response = await client.get(
                    f"{base_url}/v2/pre-recorded/{job_id}",
                    headers=headers,
                )
                result_response.raise_for_status()
                result_data: dict[str, Any] = result_response.json()
                status = result_data.get("status")

                if status == "done":
                    transcription = (
                        result_data.get("result", {}).get("transcription", {})
                    )
                    transcript = (transcription.get("full_transcript") or "").strip()
                    if not transcript:
                        raise GladiaError("Gladia returned an empty transcript.")
                    languages = transcription.get("languages") or []
                    return transcript, languages

                if status == "error":
                    error_code = result_data.get("error_code") or "transcription_failed"
                    raise GladiaError(f"Gladia transcription failed ({error_code}).")

                await asyncio.sleep(POLL_INTERVAL_SECONDS)

            raise GladiaError("Gladia transcription timed out. Please try a shorter recording.")

        except GladiaError:
            raise
        except httpx.HTTPStatusError as exc:
            logger.warning(
                "Gladia returned HTTP %s during transcription.",
                exc.response.status_code,
            )
            raise GladiaError(
                f"Gladia transcription request failed (HTTP {exc.response.status_code})."
            ) from exc
        except httpx.TimeoutException as exc:
            raise GladiaError("Gladia did not respond in time. Please try again.") from exc
        except httpx.HTTPError as exc:
            logger.warning("Gladia network request failed (%s).", type(exc).__name__)
            raise GladiaError("Could not reach Gladia. Please try again.") from exc
        finally:
            if job_id:
                try:
                    delete_response = await client.delete(
                        f"{base_url}/v2/pre-recorded/{job_id}",
                        headers=headers,
                    )
                    delete_response.raise_for_status()
                except httpx.HTTPError as exc:
                    logger.warning(
                        "Could not delete Gladia job after transcription (%s).",
                        type(exc).__name__,
                    )
