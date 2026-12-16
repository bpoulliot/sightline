"""Each model call's answer, kept, so a resumed or re-run course asks only what it has not asked.

Roadmap item 80. A resume is per course (:mod:`sightline.batch.runner`, *RESUME IS PER COURSE*),
so a course a restart cut short used to start its extract stage again from the first call. On the
pilot's courses that stage takes 0.4 to 14.9 model-hours, and on 2026-12-16 one was lost part-way
when the host's Ollama restarted. Item 80 keeps each answer, so asking again costs only the calls
that never came back.

**The key is everything that decides the answer, and nothing else.** It is a SHA-256 over:

- the request exactly as :meth:`~sightline.llm.client.OllamaClient.chat` sends it: the model's
  name, the full messages, ``think``, ``format``, ``stream`` and every option (``temperature``
  and ``num_ctx`` among them);
- the model's **digest as the host reports it** in ``/api/tags``. A name is not a model: a re-pull
  under the same tag is different weights, and the digest is the only thing that tells them apart.
  A model whose digest changed misses, and a model the host reports no digest for is not looked
  up at all (:meth:`AnswerStore.for_model` returns ``None``);
- :data:`STORE_VERSION`, bumped when what counts as a usable stored answer changes (the parse or
  the stored fields), so an answer kept under the old rule is never read under the new one.

**Only a complete, parsed, successful answer is kept.** The client never keeps anything: it looks
up, and on a miss it sends and hands back the key it looked under. The extraction loop keeps the
answer (:meth:`ModelAnswers.keep`) once :func:`~sightline.extract.schema.parse_response` has
accepted it. An error, a timeout, a 5xx after its retries, an unparseable reply, and a reply the
host says stopped for any reason other than ``stop`` (``length`` is a truncated answer) are never
kept, so each is asked again next time.

**A kept answer is the answer this exact request got.** It is not a second opinion, and nothing
picks between two (SPEC §01): there is only ever one answer under a key, the first complete one.
A hit hands back the raw answer — ``content``, ``thinking``, ``done_reason`` — and everything
after the model runs on it as on a fresh one: parsing, the quote check against *this* passage,
and location. What a hit does **not** carry is cost: no latency and no token counts are attributed
to it (``reused`` is set on the :class:`~sightline.llm.client.ChatResult` and on the call record),
so a timing or cost measure counts reused calls apart from calls the host answered.

**The 3x router (item 11) never reads this.** Its three runs exist to ask the same question three
times and report how the answers differ; a run answered from another run's kept answer would make
the comparison report agreement it never measured. :mod:`sightline.extract.router` passes no store.

**Where it lives.** ``cache/answers/<two hex>/<key>.json`` under the data root, written through
:meth:`sightline.paths.DataPaths.save_text` (atomic: a kill mid-write leaves a ``.partial``, never a
half answer under the real name). ``cache/`` is left out of backups (SPEC §04): a kept answer
quotes course text, and it can always be asked for again. A file that cannot be read, or whose
recorded key or model does not match, is a miss, logged.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from ..logging import get_logger
from ..paths import DataPathError, DataPaths
from .client import ChatResult

log = get_logger("sightline.llm.answers")

#: Part of every key. Bump it when what counts as a usable stored answer changes.
STORE_VERSION = 1

#: Where under the data root the answers are kept.
STORE_DIRECTORY = ("cache", "answers")

#: The ``done_reason`` a complete answer carries. Anything else the host names (``length``, a
#: truncated generation) is not kept. A host that names none is taken at its parse.
COMPLETE = "stop"


def answer_key(payload: Mapping[str, Any], *, digest: str) -> str:
    """The SHA-256 over the request, the model's digest and :data:`STORE_VERSION`.

    Canonical JSON (sorted keys, no spacing, Unicode kept as itself), so two requests that would
    serialize the same way to the host share a key and two that would not do not.
    """
    canonical = json.dumps(
        {"store": STORE_VERSION, "digest": digest, "request": payload},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def keepable(result: ChatResult) -> bool:
    """Whether a fresh, parsed answer may be kept: it was not reused, and it was not cut short."""
    return (
        not result.reused
        and result.request_key is not None
        and result.done_reason in (None, COMPLETE)
    )


class AnswerStore:
    """Every kept answer under one data root."""

    def __init__(self, paths: DataPaths) -> None:
        self.paths = paths

    def for_model(self, model: str, digest: str | None) -> ModelAnswers | None:
        """The answers for one model at one digest; ``None`` when the host named no digest.

        Without a digest a key cannot tell this model's weights from the next pull's, so the store
        is bypassed rather than keyed on the name alone: every call is asked, as before item 80.
        """
        if not digest:
            log.warning("answer_store_bypassed", model=model, reason="no digest reported")
            return None
        return ModelAnswers(store=self, model=model, digest=digest)

    def _parts(self, key: str) -> tuple[str, ...]:
        return (*STORE_DIRECTORY, key[:2], f"{key}.json")

    def read(self, key: str) -> Mapping[str, Any] | None:
        try:
            path = self.paths.resolve(*self._parts(key))
            if not path.is_file():
                return None
            record = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError, DataPathError) as exc:
            log.warning("stored_answer_unreadable", key=key, error_type=type(exc).__name__)
            return None
        if not isinstance(record, Mapping) or record.get("key") != key:
            log.warning("stored_answer_unreadable", key=key, error_type="KeyMismatch")
            return None
        return record

    def write(self, key: str, record: Mapping[str, Any]) -> bool:
        try:
            self.paths.save_text(*self._parts(key), text=json.dumps(record, ensure_ascii=False))
        except (OSError, DataPathError) as exc:
            # Advisory, like a progress line: an answer that could not be kept costs a call later,
            # never the course now.
            log.warning("answer_not_kept", key=key, error_type=type(exc).__name__)
            return False
        return True


@dataclass(frozen=True, slots=True)
class ModelAnswers:
    """The store, bound to the model name and digest every key here is made with."""

    store: AnswerStore
    model: str
    digest: str

    def key(self, payload: Mapping[str, Any]) -> str | None:
        """The key for this request, or ``None`` if it names another model than this binding."""
        if payload.get("model") != self.model:
            return None
        return answer_key(payload, digest=self.digest)

    def get(
        self, key: str, *, thinking_pinned: bool | None, context_tokens: int
    ) -> ChatResult | None:
        """The kept answer, as a :class:`ChatResult` with ``reused`` set and no cost on it."""
        record = self.store.read(key)
        if record is None:
            return None
        if record.get("model") != self.model or record.get("digest") != self.digest:
            log.warning("stored_answer_unreadable", key=key, error_type="ModelMismatch")
            return None
        content = record.get("content")
        if not isinstance(content, str):
            log.warning("stored_answer_unreadable", key=key, error_type="NoContent")
            return None
        thinking = record.get("thinking")
        done_reason = record.get("done_reason")
        return ChatResult(
            model=str(record.get("served_by") or self.model),
            content=content,
            thinking=thinking if isinstance(thinking, str) else None,
            done_reason=done_reason if isinstance(done_reason, str) else None,
            thinking_pinned=thinking_pinned,
            context_tokens=context_tokens,
            reused=True,
            request_key=key,
        )

    def keep(self, result: ChatResult) -> bool:
        """Keep a fresh answer the caller has parsed. Returns whether it was written.

        The caller's half of "only a complete, parsed, successful answer": this checks the half it
        can see (fresh, keyed, not cut short), and is only ever called after the parse succeeded.
        """
        if not keepable(result) or result.request_key is None:
            return False
        if self.store.read(result.request_key) is not None:
            return False  # the first complete answer under a key is the one kept
        return self.store.write(
            result.request_key,
            {
                "key": result.request_key,
                "store": STORE_VERSION,
                "model": self.model,
                "digest": self.digest,
                "served_by": result.model,
                "content": result.content,
                "thinking": result.thinking,
                "done_reason": result.done_reason,
                "kept_at": datetime.now(UTC).isoformat(timespec="seconds"),
            },
        )


__all__ = [
    "COMPLETE",
    "STORE_DIRECTORY",
    "STORE_VERSION",
    "AnswerStore",
    "ModelAnswers",
    "answer_key",
    "keepable",
]
