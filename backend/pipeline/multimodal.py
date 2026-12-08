
"""
Multimodal Processor

Purpose:
- Process image inputs using a vision model.
- Prepare image descriptions as text for the search pipeline.
- Provide a speech-to-text integration point for audio input.

Note:
Audio transcription is not configured yet.
The API reports this honestly instead of pretending audio was processed.
"""

import asyncio
import ipaddress
import logging
import socket

from dataclasses import dataclass, field
from typing import List, Optional
from urllib.parse import urlparse

import httpx

# Import config from backend package
from .. import config

# Import request model from backend/models.py
from ..models import AgentQueryRequest

# Import llm.py from the current pipeline package
from . import llm


log = logging.getLogger(__name__)


# ==========================================
# 1. Modality Result
# ==========================================

@dataclass
class ModalityResult:

    extra_text: List[str] = field(default_factory=list)

    notes: List[str] = field(default_factory=list)

    used: bool = False

    def combine(self, query: str) -> str:
        """
        Combine original user query with
        additional text extracted from image/audio.
        """

        return " ".join(
            [query] + self.extra_text
        ).strip()


# ==========================================
# 2. Validate Public Image URL
# ==========================================

async def _assert_public_url(url: str) -> None:
    """
    Security check:
    Only allow HTTP/HTTPS URLs that resolve
    to public IP addresses.

    Private and local network addresses are blocked.
    """

    parsed = urlparse(url)

    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValueError("URL must be a valid HTTP or HTTPS URL.")

    if parsed.username or parsed.password:
        raise ValueError("URLs containing credentials are not allowed.")

    port = parsed.port or (
        443 if parsed.scheme == "https" else 80
    )

    # Resolve hostname into IP addresses.
    infos = await asyncio.get_running_loop().getaddrinfo(
        parsed.hostname,
        port,
        type=socket.SOCK_STREAM,
    )

    if not infos:
        raise ValueError("URL hostname could not be resolved.")

    for info in infos:

        ip_address = ipaddress.ip_address(
            info[4][0].split("%", 1)[0]
        )

        # Reject private, local, reserved and other
        # non-public IP addresses.
        if not ip_address.is_global:
            raise ValueError(
                "URL points to a non-public IP address."
            )


# ==========================================
# 3. Fetch Image Safely
# ==========================================

async def _fetch_image(url: str) -> tuple[bytes, str]:
    """
    Download an image after URL validation.

    Checks:
    - Public HTTP/HTTPS URL
    - Allowed image MIME type
    - Maximum image size
    - Redirects are disabled
    """

    await _assert_public_url(url)

    async with httpx.AsyncClient(
        timeout=10,
        follow_redirects=False,
    ) as client:

        async with client.stream("GET", url) as response:

            response.raise_for_status()

            media_type = (
                response.headers
                .get("content-type", "")
                .split(";")[0]
                .strip()
                .lower()
            )

            if media_type not in config.ALLOWED_IMAGE_TYPES:

                raise ValueError(
                    f"Unsupported image type: "
                    f"{media_type or 'unknown'}"
                )

            data = bytearray()

            async for chunk in response.aiter_bytes():

                data.extend(chunk)

                if len(data) > config.MAX_IMAGE_BYTES:

                    raise ValueError(
                        "Image exceeds the maximum allowed size."
                    )

    return bytes(data), media_type


# ==========================================
# 4. Audio Transcription
# ==========================================

async def transcribe_audio(
    url: str
) -> Optional[str]:

    """
    Convert audio into text.

    TODO:
    Integrate a speech-to-text provider
    with Bangla language support.

    Currently no provider is configured.
    """

    return None


# ==========================================
# 5. Main Multimodal Processing Function
# ==========================================

async def process_inputs(
    request: AgentQueryRequest,
    domain_cfg: dict,
) -> ModalityResult:

    """
    Process image and audio inputs.

    Workflow:

    User Input
        |
        |--- Image ---> Fetch Image ---> Vision Model
        |
        |--- Audio ---> Speech-to-Text
        |
        v
    Extracted Text
        |
        v
    Search Pipeline
    """

    result = ModalityResult()

    allowed = domain_cfg.get(
        "allowed_inputs",
        ["text"]
    )

    # --------------------------------------
    # A. Image Processing
    # --------------------------------------

    if request.image_url:

        if "image" not in allowed:

            result.notes.append(
                f"Image input is not supported "
                f"for the '{domain_cfg['name']}' domain."
            )

        else:

            try:

                # Fetch image
                data, media_type = await _fetch_image(
                    request.image_url
                )

                # Analyze image using vision model
                description = await llm.describe_image(
                    data,
                    media_type,
                    domain_cfg.get(
                        "image_instruction",
                        "Describe this image."
                    ),
                )

            except Exception as error:

                log.warning(
                    "Image processing failed: %s",
                    error,
                )

                result.notes.append(
                    "The image could not be processed. "
                    "Only the text query was used."
                )

            else:

                if description:

                    result.extra_text.append(
                        f"(Image shows: {description})"
                    )

                    result.notes.append(
                        f"Image analysed: {description}"
                    )

                    result.used = True

                else:

                    result.notes.append(
                        "Image analysis is unavailable right now. "
                        "Only the text query was used."
                    )

    # --------------------------------------
    # B. Audio Processing
    # --------------------------------------

    if request.audio_url:

        if "audio" not in allowed:

            result.notes.append(
                f"Audio input is not supported "
                f"for the '{domain_cfg['name']}' domain."
            )

        else:

            text = await transcribe_audio(
                request.audio_url
            )

            if text:

                result.extra_text.append(text)

                result.notes.append(
                    "Audio transcribed successfully."
                )

                result.used = True

            else:

                result.notes.append(
                    "Audio transcription is not configured yet. "
                    "The audio was not used."
                )

    # --------------------------------------
    # C. Return Processing Result
    # --------------------------------------

    return result
