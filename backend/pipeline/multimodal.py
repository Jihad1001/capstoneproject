"""Multimodal processor: turn an image / audio input into text the pipeline can search and verify.

Image: fetched safely, described by a vision model.
Audio: hook is in place (transcribe_audio) but no speech-to-text provider is configured yet;
       the API reports this honestly instead of ignoring the audio.
"""
import asyncio
import ipaddress
import logging
import socket
from dataclasses import dataclass, field
from typing import List, Optional
from urllib.parse import urlparse

import httpx

import config
from models import AgentQueryRequest
from pipeline import llm

log = logging.getLogger(__name__)


@dataclass
class ModalityResult:
    extra_text: List[str] = field(default_factory=list)
    notes: List[str] = field(default_factory=list)
    used: bool = False

    def combine(self, query: str) -> str:
        return " ".join([query] + self.extra_text).strip()


async def _assert_public_url(url: str) -> None:
    """Block SSRF: only http(s) URLs that resolve to public IP addresses."""
    p = urlparse(url)
    if p.scheme not in ("http", "https") or not p.hostname:
        raise ValueError("URL must be http(s)")
    infos = await asyncio.get_running_loop().getaddrinfo(p.hostname, p.port or 443, type=socket.SOCK_STREAM)
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
            raise ValueError("URL points to a non-public address")


async def _fetch_image(url: str) -> tuple:
    await _assert_public_url(url)
    async with httpx.AsyncClient(timeout=10, follow_redirects=False) as client:
        async with client.stream("GET", url) as resp:
            resp.raise_for_status()
            media_type = resp.headers.get("content-type", "").split(";")[0].strip().lower()
            if media_type not in config.ALLOWED_IMAGE_TYPES:
                raise ValueError(f"unsupported image type: {media_type or 'unknown'}")
            data = bytearray()
            async for chunk in resp.aiter_bytes():
                data.extend(chunk)
                if len(data) > config.MAX_IMAGE_BYTES:
                    raise ValueError("image is too large")
    return bytes(data), media_type


async def transcribe_audio(url: str) -> Optional[str]:
    """TODO: plug in a speech-to-text provider (e.g. Whisper, Google STT) with Bangla support."""
    return None


async def process_inputs(request: AgentQueryRequest, domain_cfg: dict) -> ModalityResult:
    result = ModalityResult()
    allowed = domain_cfg.get("allowed_inputs", ["text"])

    if request.image_url:
        if "image" not in allowed:
            result.notes.append(f"Image input is not supported for the '{domain_cfg['name']}' domain; it was ignored.")
        else:
            try:
                data, media_type = await _fetch_image(request.image_url)
                desc = await llm.describe_image(data, media_type, domain_cfg.get("image_instruction", "Describe this image."))
            except Exception as e:
                log.warning("image processing failed: %s", e)
                result.notes.append("The image could not be processed, so only the text query was used.")
            else:
                if desc:
                    result.extra_text.append(f"(Image shows: {desc})")
                    result.notes.append(f"Image analysed: {desc}")
                    result.used = True
                else:
                    result.notes.append("Image analysis is unavailable right now, so only the text query was used.")

    if request.audio_url:
        if "audio" not in allowed:
            result.notes.append(f"Audio input is not supported for the '{domain_cfg['name']}' domain; it was ignored.")
        else:
            text = await transcribe_audio(request.audio_url)
            if text:
                result.extra_text.append(text)
                result.notes.append("Audio transcribed.")
                result.used = True
            else:
                result.notes.append("Audio transcription is not configured yet, so the audio was not used.")

    return result
