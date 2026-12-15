"""Deployment configuration.

Nothing institution-specific is compiled in (SPEC §04). Every deployment-specific value is
configuration with an environment fallback and no default that points at any institution or host:
Canvas base URL, Canvas API token, Ollama endpoint, optional OpenAI-compatible escalation
endpoint. A hardcoded university domain or LAN address anywhere in this package is a bug.

One value here is a *preference* rather than a connection detail: whether Sightline asks Canvas to
build a fresh content export of the course it is reviewing. It lives here as the environment
fallback, and the value in force is resolved by :mod:`sightline.preferences`, which lets a person
set it on the Settings screen.

Constructing :class:`Settings` registers its secret values with :mod:`sightline.redaction`, so
they are scrubbed from logs and error surfaces without any call site opting in. That includes the
Canvas **base URL**, which is treated as a secret because it identifies the institution.

Because the base URL is registered, a connection test that wants to report *which host answered*
renders it deliberately from the credential rather than letting it travel through a log line —
see :meth:`sightline.canvas.client.CanvasClient.test_connection`.

These values are the **environment fallback**. From item 02 the base URL and token are normally
entered on the settings screen and held encrypted by :mod:`sightline.credentials`, which is what
:class:`sightline.credentials.CredentialStore` merges with what is here.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING, Literal
from urllib.parse import urlsplit

from cryptography.fernet import Fernet
from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from .llm.client import DEFAULT_CONTEXT_TOKENS, DEFAULT_TIMEOUT
from .paths import DataPaths
from .redaction import register_header, register_secret

if TYPE_CHECKING:  # imported for annotations only: both modules sit above this one
    from .credentials import CanvasCredentials
    from .preferences import ModelHostPreference, ReviewModelPreference

#: How a status row says where its setting comes from (roadmap item 71). Presence and source only.
FROM_ENVIRONMENT = "from the environment"
SAVED_IN_SETTINGS = "saved in Settings"
NOT_CONFIGURED = "not configured"
CANNOT_BE_READ = "cannot be read"
YOURS_SAVED = "yours: saved"
YOURS_NOT_SAVED = "yours: not saved"

#: How many courses one run may hold. SPEC §09 caps a batch at sixteen; typical batches are one or
#: two courses and the largest expected is eight to fifteen. The number is not an arbitrary limit
#: to be raised when somebody has more courses — the design behind it is that courses are reviewed
#: **one after another** against a single local model host (SPEC §04), so a larger batch buys a
#: longer wait rather than more throughput, and the thing that would change that is distributed
#: execution, which this project has decided against.
DEFAULT_BATCH_CAP = 16

#: The shortest shared secret sign-in mode accepts. A proxy secret is the only thing standing
#: between the identity headers and anybody who can reach the app's port, so a guessable one is
#: refused at startup rather than accepted and regretted. ``secrets.token_urlsafe(32)`` is 43.
SIGNIN_SECRET_MIN = 32

#: Default header names in sign-in mode (roadmap item 44). The identity headers are the ones
#: Authentik's proxy outpost sends; the secret header is Sightline's own name, which the proxy is
#: configured to add. Every one is configuration — nothing in the app is Authentik-specific, and
#: oauth2-proxy in front of Entra ID works by setting these four and the separator.
DEFAULT_SIGNIN_SECRET_HEADER = "X-Sightline-Proxy-Secret"
DEFAULT_SIGNIN_SUBJECT_HEADER = "X-authentik-uid"
DEFAULT_SIGNIN_NAME_HEADER = "X-authentik-name"
DEFAULT_SIGNIN_GROUPS_HEADER = "X-authentik-groups"
DEFAULT_SIGNIN_GROUPS_SEPARATOR = "|"


class Settings(BaseSettings):
    """Runtime configuration, read from the environment and an optional ``.env`` file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
        populate_by_name=True,
        # A refusal at startup prints to the container log, outside every redaction this module
        # registers. Pydantic would otherwise append the raw input to it — a truncated repr of
        # the whole environment, Canvas base URL included, and a malformed key verbatim.
        hide_input_in_errors=True,
    )

    # -- Canvas ------------------------------------------------------------------------------
    canvas_base_url: str | None = Field(default=None, validation_alias="CANVAS_BASE_URL")
    canvas_api_token: SecretStr | None = Field(default=None, validation_alias="CANVAS_API_TOKEN")

    #: Whether to ask Canvas to build a fresh export of each course under review. The fallback
    #: for the preference of the same name; normally set on the Settings screen. Default on —
    #: without an export, every check that reads a document's own bytes has nothing to read.
    request_content_export: bool = Field(
        default=True, validation_alias="SIGHTLINE_REQUEST_CONTENT_EXPORT"
    )

    #: Whether the policy-link check may make outbound requests to addresses a course links to.
    #: **Default off**, and that is a decision rather than caution: it is the only traffic
    #: Sightline generates outside Canvas, a batch review would make it in bulk, and a check that
    #: quietly becomes a few hundred requests is one an institution's network team switches off
    #: rather than us. With it off the check reports which policy links are *present* and claims
    #: nothing about where they go. See :mod:`sightline.detect.links`.
    resolve_links: bool = Field(default=False, validation_alias="SIGHTLINE_RESOLVE_LINKS")

    # -- Working data ------------------------------------------------------------------------
    data_dir: Path = Field(default=Path("./data"), validation_alias="SIGHTLINE_DATA_DIR")

    #: A YAML file overriding entries of the shipped per-defect cost table, same shape as
    #: ``src/sightline/rubric/costs.yaml``. Unset means the shipped, uncalibrated table. The one
    #: way to change what a finding costs without a code change; see :mod:`sightline.rubric.effort`.
    effort_costs: Path | None = Field(default=None, validation_alias="SIGHTLINE_EFFORT_COSTS")

    #: Courses per run. Configurable because a deployment may want *fewer* — a reviewer who wants
    #: results this afternoon sets it to two — and bounded above because the sequential design
    #: behind :data:`DEFAULT_BATCH_CAP` does not stop being true at seventeen.
    batch_cap: int = Field(
        default=DEFAULT_BATCH_CAP, ge=1, le=64, validation_alias="SIGHTLINE_BATCH_CAP"
    )

    # -- Local model host --------------------------------------------------------------------
    #: The environment fallback for the endpoint. Normally set on the Settings screen, and
    #: resolved by :mod:`sightline.preferences` like the export preference above. Unlike the
    #: Canvas base URL it is **not** registered as a secret: it names a machine on the operator's
    #: own network, and every model call logs which host served it on purpose (SPEC §06).
    ollama_base_url: str | None = Field(default=None, validation_alias="OLLAMA_BASE_URL")

    #: Concurrent model calls. Default 1, and the ceiling is deliberately low: an earlier local-AI
    #: pipeline on this network died from 48-way concurrency against capacity that could not
    #: sustain it, and it died silently.
    ollama_concurrency: int = Field(default=1, ge=1, le=8, validation_alias="OLLAMA_CONCURRENCY")

    #: The context window pinned on every model call. Not a tuning knob for output quality — it
    #: is what stops Ollama sizing its allocation from a model's declared window, which on the
    #: target host refuses a 2 GB model for 52.2 GiB. See :mod:`sightline.llm.client`.
    ollama_context_tokens: int = Field(
        default=DEFAULT_CONTEXT_TOKENS, ge=512, le=1_048_576, validation_alias="OLLAMA_NUM_CTX"
    )

    #: Seconds one model call may take, queue time on a shared host included, before the run
    #: treats the host as unreachable and stops (roadmap item 72). Bounded below so a typo cannot
    #: make every call fail, and above so a host that really is gone still stops the batch.
    ollama_timeout_seconds: float = Field(
        default=DEFAULT_TIMEOUT, ge=30, le=7200, validation_alias="OLLAMA_TIMEOUT"
    )

    # -- Optional escalation (OpenAI-compatible) ---------------------------------------------
    escalation_base_url: str | None = Field(
        default=None, validation_alias="SIGHTLINE_ESCALATION_BASE_URL"
    )
    escalation_api_key: SecretStr | None = Field(
        default=None, validation_alias="SIGHTLINE_ESCALATION_API_KEY"
    )

    # -- Credential encryption ---------------------------------------------------------------
    #: Key for the credentials entered on the settings screen. Unset means Sightline manages a
    #: key file under the data root; setting it keeps the key out of the data volume entirely.
    #: See :mod:`sightline.credentials` for what that does and does not protect against.
    #: **Required in sign-in mode** (roadmap item 50): there it is the master key for every
    #: person's Canvas token, and it comes from the host's secret environment, never a file in
    #: the volume a backup copies.
    secret_key: SecretStr | None = Field(default=None, validation_alias="SIGHTLINE_SECRET_KEY")

    #: Absolute path to ``docs/tokens.css``. Empty means "find it" — see :mod:`sightline.assets`.
    tokens_css_path: Path | None = Field(default=None, validation_alias="SIGHTLINE_TOKENS_CSS")

    # -- Sign-in (roadmap item 44) -----------------------------------------------------------
    #: Sign-in mode. **Off by default**: with it off Sightline is the single-user local tool and
    #: the Reviewer setting names the reviewer. With it on, every request must arrive through an
    #: auth proxy carrying the shared secret and a subject, or it is refused before any route
    #: runs. See :mod:`sightline.signin`.
    signin: bool = Field(default=False, validation_alias="SIGHTLINE_SIGNIN")
    #: The secret the proxy adds to every request it forwards. Environment only: it is never
    #: stored under the data root and never shown on the Settings screen.
    signin_secret: SecretStr | None = Field(
        default=None, validation_alias="SIGHTLINE_SIGNIN_SECRET"
    )
    signin_secret_header: str = Field(
        default=DEFAULT_SIGNIN_SECRET_HEADER, validation_alias="SIGHTLINE_SIGNIN_SECRET_HEADER"
    )
    signin_subject_header: str = Field(
        default=DEFAULT_SIGNIN_SUBJECT_HEADER, validation_alias="SIGHTLINE_SIGNIN_SUBJECT_HEADER"
    )
    signin_name_header: str = Field(
        default=DEFAULT_SIGNIN_NAME_HEADER, validation_alias="SIGHTLINE_SIGNIN_NAME_HEADER"
    )
    signin_groups_header: str = Field(
        default=DEFAULT_SIGNIN_GROUPS_HEADER, validation_alias="SIGHTLINE_SIGNIN_GROUPS_HEADER"
    )
    signin_groups_separator: str = Field(
        default=DEFAULT_SIGNIN_GROUPS_SEPARATOR,
        min_length=1,
        validation_alias="SIGHTLINE_SIGNIN_GROUPS_SEPARATOR",
    )
    #: The identity-provider group whose members are admins (roadmap item 45): an admin sees
    #: every run and alone changes the instance settings. Matched exactly against what the proxy
    #: forwards in the groups header — a group *name* from Authentik, an object id from Entra ID.
    #: Unset, nobody signed in is an admin, and the instance settings come from the environment
    #: and whatever was stored before. Local mode ignores it: its one user is the admin.
    signin_admin_group: str | None = Field(
        default=None, validation_alias="SIGHTLINE_SIGNIN_ADMIN_GROUP"
    )
    #: The identity-provider group whose members may use the app at all (roadmap item 51). Set,
    #: a signed-in person in neither this group nor the admin group is refused with 403 and a page
    #: naming this group, before any route runs; the admin group alone admits. Matched exactly, as
    #: the admin group is. Unset, any identity the proxy forwards is admitted (the identity
    #: provider's application policy is then the only gate), and startup logs that. Not required
    #: in sign-in mode; local mode ignores it.
    signin_user_group: str | None = Field(
        default=None, validation_alias="SIGHTLINE_SIGNIN_USER_GROUP"
    )

    # -- Server ------------------------------------------------------------------------------
    host: str = Field(default="127.0.0.1", validation_alias="SIGHTLINE_HOST")
    port: int = Field(default=8000, ge=1, le=65535, validation_alias="SIGHTLINE_PORT")

    # -- Logging -----------------------------------------------------------------------------
    log_level: str = Field(default="INFO", validation_alias="SIGHTLINE_LOG_LEVEL")
    log_format: Literal["json", "console"] = Field(
        default="json", validation_alias="SIGHTLINE_LOG_FORMAT"
    )

    @field_validator("canvas_base_url", "ollama_base_url", "escalation_base_url")
    @classmethod
    def _strip_trailing_slash(cls, value: str | None) -> str | None:
        if value is None:
            return None
        text = value.strip().rstrip("/")
        return text or None

    @field_validator("signin_admin_group", "signin_user_group")
    @classmethod
    def _blank_is_unset(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip() or None

    @field_validator("log_level")
    @classmethod
    def _upper_log_level(cls, value: str) -> str:
        return value.strip().upper()

    @field_validator(
        "signin_secret_header",
        "signin_subject_header",
        "signin_name_header",
        "signin_groups_header",
    )
    @classmethod
    def _header_name(cls, value: str) -> str:
        text = value.strip()
        if not text or not all(ch.isalnum() or ch in "-_" for ch in text):
            raise ValueError(
                f"{value!r} is not a header name: use letters, digits, hyphens and underscores"
            )
        return text

    @model_validator(mode="after")
    def _signin_needs_a_secret(self) -> Settings:
        """Sign-in mode without a strong secret would trust identity headers from anybody."""
        if not self.signin:
            return self
        secret = self.signin_secret.get_secret_value() if self.signin_secret else ""
        if len(secret.strip()) < SIGNIN_SECRET_MIN:
            raise ValueError(
                "SIGHTLINE_SIGNIN is on, so SIGHTLINE_SIGNIN_SECRET must be set to at least "
                f"{SIGNIN_SECRET_MIN} characters: it is how a request proves it came through the "
                "sign-in proxy. Generate one with "
                'python -c "import secrets; print(secrets.token_urlsafe(32))".'
            )
        names = [
            self.signin_secret_header,
            self.signin_subject_header,
            self.signin_name_header,
            self.signin_groups_header,
        ]
        if len({name.lower() for name in names}) != len(names):
            raise ValueError("the four SIGHTLINE_SIGNIN_*_HEADER names must all differ")
        self._signin_master_key()
        return self

    def _signin_master_key(self) -> None:
        """Sign-in mode takes the master key from the environment, never the data volume.

        Roadmap item 50. In local mode an unset key means a key file under the data root, which
        is the one user's own machine. In sign-in mode that file would sit in the volume beside
        every person's encrypted token and travel with every copy of it, so the key must come
        from the host's secret environment. Checked here, at startup, rather than at the first
        token anybody saves, and checked for shape as well as presence: a malformed key would
        otherwise start cleanly and fail in front of the first person to use Settings.
        """
        generate = (
            'python -c "from cryptography.fernet import Fernet; '
            'print(Fernet.generate_key().decode())"'
        )
        key = self.secret_key.get_secret_value() if self.secret_key else ""
        if not key.strip():
            raise ValueError(
                "SIGHTLINE_SIGNIN is on, so SIGHTLINE_SECRET_KEY must be set: it is the master "
                "key that encrypts every person's Canvas token, and in sign-in mode it comes "
                "from the host's secret environment, never from a file in the data volume. "
                f"Generate one with {generate}. Keep it, and back it up apart from the data: "
                "a different key means every person enters their Canvas token again."
            )
        try:
            # The exact value the credential store will be handed, not a trimmed copy of it.
            Fernet(key)
        except (ValueError, TypeError):
            # The exception text is not chained into the message: it can quote the value.
            raise ValueError(
                "SIGHTLINE_SECRET_KEY is set but is not a valid key: it must be 32 bytes, "
                f"urlsafe-base64 encoded (44 characters). Generate one with {generate}."
            ) from None

    def model_post_init(self, _context: object) -> None:
        register_secret(self.canvas_base_url)
        register_secret(_host_of(self.canvas_base_url))
        if self.canvas_api_token is not None:
            register_secret(self.canvas_api_token.get_secret_value())
        if self.escalation_api_key is not None:
            register_secret(self.escalation_api_key.get_secret_value())
        if self.secret_key is not None:
            register_secret(self.secret_key.get_secret_value())
        if self.signin_secret is not None:
            register_secret(self.signin_secret.get_secret_value())
        if self.signin:
            # A header dump — a debug line, an exception repr of a request — keeps the header's
            # name and loses its value, for the secret and for the identity alike.
            for name in (
                self.signin_secret_header,
                self.signin_subject_header,
                self.signin_name_header,
                self.signin_groups_header,
            ):
                register_header(name)

    # -- derived -----------------------------------------------------------------------------

    @property
    def paths(self) -> DataPaths:
        return DataPaths.from_setting(self.data_dir)

    @property
    def canvas_configured(self) -> bool:
        return bool(self.canvas_base_url and self.canvas_api_token)

    @property
    def request_content_export_from_env(self) -> bool | None:
        """The environment's answer, or ``None`` when the environment did not answer.

        A plain ``bool`` cannot carry that difference, and the difference is the whole of the
        precedence rule: an unset variable must fall through to the built-in default rather than
        looking like somebody deliberately chose it. ``model_fields_set`` is what pydantic records
        for exactly this.
        """
        if "request_content_export" not in self.model_fields_set:
            return None
        return self.request_content_export

    @property
    def ollama_configured(self) -> bool:
        return bool(self.ollama_base_url)

    @property
    def escalation_configured(self) -> bool:
        return bool(self.escalation_base_url and self.escalation_api_key)

    def status_rows(
        self,
        *,
        canvas: CanvasCredentials | None = None,
        canvas_unreadable: bool = False,
        model_host: ModelHostPreference | None = None,
        review_model: ReviewModelPreference | None = None,
    ) -> list[dict[str, object]]:
        """Configuration presence, for the status page.

        Reports whether each setting is present, and where the value in force comes from: the
        environment, the Settings screen, or (in sign-in mode) the reader's own token. It never
        reports a value: on a public-repo project the screenshot of a status page is as
        publishable as the repository, so nothing here may carry a hostname or a token.

        ``canvas`` is the credential the reader's own requests would use
        (:meth:`sightline.credentials.CredentialStore.canvas_for`) and ``model_host`` /
        ``review_model`` the preferences in force. Without them the rows read the environment
        alone, which is all a caller with no run store can know. Roadmap item 71: with sign-in on
        the Canvas setting lives in the store, and an environment-only table read *not
        configured* while a run was reading Canvas.
        """

        def present(flag: bool) -> tuple[str, bool]:
            return (FROM_ENVIRONMENT if flag else NOT_CONFIGURED), flag

        def sourced(source: str, *, configured: bool) -> tuple[str, bool]:
            if not configured:
                return NOT_CONFIGURED, False
            if source == "stored":
                return SAVED_IN_SETTINGS, True
            if source == "environment":
                return FROM_ENVIRONMENT, True
            return NOT_CONFIGURED, False

        if canvas_unreadable:
            base_url_state = token_state = (CANNOT_BE_READ, False)
        elif canvas is None:
            base_url_state = present(bool(self.canvas_base_url))
            token_state = present(self.canvas_api_token is not None)
        else:
            base_url_state = sourced(canvas.base_url_source.value, configured=bool(canvas.base_url))
            if canvas.personal:
                token_state = (YOURS_SAVED, True) if canvas.token else (YOURS_NOT_SAVED, False)
            else:
                token_state = sourced(canvas.token_source.value, configured=bool(canvas.token))

        if model_host is None:
            host_state = present(bool(self.ollama_base_url))
        else:
            host_state = sourced(model_host.source.value, configured=model_host.configured)

        token_note = (
            "Read access, plus permission to export course content when Sightline is asked to "
            "build one."
        )
        if canvas is not None and canvas.personal:
            token_note = (
                "Each person's own, saved on the Settings screen; this row is yours. " + token_note
            )
        if canvas_unreadable:
            token_note = (
                "The stored credential cannot be decrypted with the current key; the Settings "
                "screen says what to do. " + token_note
            )

        rows: list[dict[str, object]] = [
            {
                "name": "Canvas base URL",
                "env": "CANVAS_BASE_URL",
                "state": base_url_state[0],
                "ok": base_url_state[1],
                "note": "Treated as a secret: it identifies the institution.",
            },
            {
                "name": "Canvas API token",
                "env": "CANVAS_API_TOKEN",
                "state": token_state[0],
                "ok": token_state[1],
                "note": token_note,
            },
            {
                "name": "Ollama endpoint",
                "env": "OLLAMA_BASE_URL",
                "state": host_state[0],
                "ok": host_state[1],
                "note": (
                    f"Concurrency {self.ollama_concurrency}, "
                    f"{self.ollama_context_tokens:,}-token context pinned on every call, "
                    f"{self.ollama_timeout_seconds:,.0f}-second limit per call."
                ),
            },
        ]
        if review_model is not None:
            rows.append(
                {
                    "name": "Review model",
                    "env": None,
                    "state": SAVED_IN_SETTINGS if review_model.chosen else NOT_CONFIGURED,
                    "ok": review_model.chosen,
                    "note": "Chosen on the Settings screen from the models the host has installed.",
                }
            )
        return rows + [
            {
                "name": "Escalation endpoint",
                "env": "SIGHTLINE_ESCALATION_BASE_URL",
                "state": FROM_ENVIRONMENT if self.escalation_configured else NOT_CONFIGURED,
                "ok": self.escalation_configured,
                "note": "Optional. Sightline runs fully without it.",
            },
            {
                "name": "Sign-in",
                "env": "SIGHTLINE_SIGNIN",
                "state": "on" if self.signin else "off",
                "ok": self.signin,
                "note": (
                    "On: every request must come through the sign-in proxy, the signed-in "
                    "identity is the reviewer, each person sees their own runs and reads Canvas "
                    "with their own token, and members of SIGHTLINE_SIGNIN_ADMIN_GROUP see every "
                    "run and change the instance settings. With SIGHTLINE_SIGNIN_USER_GROUP set, "
                    "only members of that group or the admin group are admitted. Off: a local "
                    "single-user tool."
                ),
            },
        ]


def _host_of(url: str | None) -> str | None:
    if not url:
        return None
    parsed = urlsplit(url if "//" in url else f"//{url}")
    return parsed.hostname


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Process-wide settings. Cached; call :func:`reset_settings_cache` in tests."""
    return Settings()


def reset_settings_cache() -> None:
    get_settings.cache_clear()
