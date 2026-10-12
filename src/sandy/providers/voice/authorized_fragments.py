"""Acoustic fragmentation for cognition-authorized speech units.

This module deliberately contains no eligibility or policy decision.  It can
only subdivide ``AuthorizationUnit`` instances issued by the cognition-owned
PreSpeechSafetyController.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from hashlib import sha256
from typing import Iterable
from uuid import uuid4

from src.sandy.cognition.interaction.speech_authorization import (
    AuthorizationUnit,
    SpeechAuthorizationError,
    SpeechRevocationState,
)


@dataclass(frozen=True)
class AuthorizedSpeechFragment:
    turn_id: str
    epoch: int
    unit_id: str
    fragment_id: str
    ordinal: int
    source_start: int
    source_end: int
    text: str
    unit_text_digest: str
    atomic_sequence: bool = True


def _digest(text: str) -> str:
    return sha256(text.encode("utf-8")).hexdigest()


class AcousticFragmentBuilder:
    """Split one authorized unit into ordered, source-preserving fragments."""

    def __init__(self, *, min_chars: int = 32, max_chars: int = 240) -> None:
        if min_chars < 1 or max_chars < min_chars:
            raise SpeechAuthorizationError("invalid fragment limits")
        self.min_chars = min_chars
        self.max_chars = max_chars

    def build(self, unit: AuthorizationUnit) -> tuple[AuthorizedSpeechFragment, ...]:
        if unit.revocation_state is not SpeechRevocationState.ACTIVE:
            raise SpeechAuthorizationError("cannot fragment a revoked authorization unit")
        if _digest(unit.text) != unit.text_digest:
            raise SpeechAuthorizationError("authorization unit text digest mismatch")
        chunks = tuple(self._split(unit.text))
        if not chunks:
            raise SpeechAuthorizationError("authorization unit has no speakable text")
        fragments: list[AuthorizedSpeechFragment] = []
        cursor = 0
        for ordinal, text in enumerate(chunks, start=1):
            start = unit.text.find(text, cursor)
            if start < 0:
                raise SpeechAuthorizationError("fragment source range cannot be resolved")
            end = start + len(text)
            fragments.append(
                AuthorizedSpeechFragment(
                    turn_id=unit.turn_id,
                    epoch=unit.epoch,
                    unit_id=unit.unit_id,
                    fragment_id=f"speech-fragment-{uuid4().hex}",
                    ordinal=ordinal,
                    source_start=start,
                    source_end=end,
                    text=text,
                    unit_text_digest=unit.text_digest,
                    atomic_sequence=True,
                )
            )
            cursor = end
        self.validate(unit, fragments)
        return tuple(fragments)

    def validate(
        self,
        unit: AuthorizationUnit,
        fragments: Iterable[AuthorizedSpeechFragment],
    ) -> None:
        ordered = tuple(fragments)
        if not ordered:
            raise SpeechAuthorizationError("no fragments")
        previous_end = -1
        for expected, fragment in enumerate(ordered, start=1):
            if (
                fragment.turn_id != unit.turn_id
                or fragment.epoch != unit.epoch
                or fragment.unit_id != unit.unit_id
                or fragment.unit_text_digest != unit.text_digest
                or fragment.ordinal != expected
            ):
                raise SpeechAuthorizationError("fragment authorization identity mismatch")
            if fragment.source_start < previous_end or fragment.source_end <= fragment.source_start:
                raise SpeechAuthorizationError("fragment source ranges are not ordered")
            if unit.text[fragment.source_start:fragment.source_end] != fragment.text:
                raise SpeechAuthorizationError("fragment text does not match authorized source range")
            previous_end = fragment.source_end

    def _split(self, text: str) -> Iterable[str]:
        remaining = text.strip()
        while remaining:
            if len(remaining) <= self.max_chars:
                yield remaining
                return
            cut = self._preferred_cut(remaining)
            if cut is None:
                cut = self._word_cut(remaining)
            if cut is None:
                cut = self._grapheme_safe_cut(remaining, self.max_chars)
            chunk = remaining[:cut].strip()
            if not chunk:
                raise SpeechAuthorizationError("cannot create non-empty safe fragment")
            yield chunk
            remaining = remaining[cut:].lstrip()

    def _preferred_cut(self, text: str) -> int | None:
        limit = min(len(text), self.max_chars)
        matches = list(re.finditer(r"[.!?;:]\s+", text[:limit + 1]))
        if matches:
            end = matches[-1].end()
            if end >= self.min_chars:
                return end
        return None

    def _word_cut(self, text: str) -> int | None:
        upper = min(len(text), self.max_chars)
        cut = text.rfind(" ", self.min_chars, upper + 1)
        return cut + 1 if cut >= self.min_chars else None

    @staticmethod
    def _grapheme_safe_cut(text: str, upper: int) -> int:
        cut = min(upper, len(text))
        while cut > 1:
            previous = text[cut - 1]
            following = text[cut] if cut < len(text) else ""
            if unicodedata.combining(following) or previous == "\u200d" or following == "\u200d":
                cut -= 1
                continue
            return cut
        return cut
