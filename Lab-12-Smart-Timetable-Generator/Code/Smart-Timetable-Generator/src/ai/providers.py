"""AI proposal providers: abstract base, UIT smart NL offline parser, and free/cloud LLM API client."""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

from src.ai.models import AIProposal
from src.models.classroom import LabRoom
from src.models.entities import Course, Instructor
from src.models.timeslot import DAY_ORDER, TimeSlot, minutes_to_label
from src.models.timetable import ScheduleEntry, SchoolDataset, Timetable

_STOP_WORDS: frozenset[str] = frozenset(
    {"and", "of", "the", "in", "for", "to", "a", "an"}
)
_QUERY_NOISE_WORDS: frozenset[str] = frozenset(
    {
        "lecture",
        "lectures",
        "lab",
        "labs",
        "practical",
        "practicals",
        "class",
        "classes",
        "course",
        "session",
        "sessions",
        "theory",
    }
)
_COURSE_CODE_RE = re.compile(r"\b([A-Z]{2,4}-\d{3})(?:\s*(\(P\)))?", re.IGNORECASE)

_DAY_ALIASES: dict[str, str] = {
    "mon": "Monday",
    "monday": "Monday",
    "tue": "Tuesday",
    "tues": "Tuesday",
    "tuesday": "Tuesday",
    "wed": "Wednesday",
    "wednesday": "Wednesday",
    "thu": "Thursday",
    "thur": "Thursday",
    "thurs": "Thursday",
    "thursday": "Thursday",
    "fri": "Friday",
    "friday": "Friday",
    "sat": "Saturday",
    "saturday": "Saturday",
    "sun": "Sunday",
    "sunday": "Sunday",
}
_DAY_PATTERN = "|".join(sorted(_DAY_ALIASES.keys(), key=len, reverse=True))

_FALLBACK_RATIONALE_PREFIX = "(LLM unavailable – offline rule-based fallback used) "

UIT_PERSONA_SUMMARY = (
    "I am the UIT University Smart Timetable Assistant (Department of Computer Science — Fall 2026). "
    "I translate natural English requests into structured UIT timetable operations—moving lectures or "
    "3-hour practical labs, changing classrooms, reassigning faculty, resolving scheduling conflicts, "
    "and minimizing student idle gaps—while validating every proposed change against all 7 UIT hard "
    "constraints before asking for your confirmation.\n\n"
    "Try commands such as:\n"
    "  • \"Can you please move SCD to Tuesday morning?\"\n"
    "  • \"Use room R-303 for Information Security\"\n"
    "  • \"Assign Usman Waheed to CSE-304\"\n"
    "  • \"Fix all conflicts in this timetable\"\n"
    "  • \"Optimize gaps\" or \"When is CSE-301 scheduled?\""
)

UIT_SYSTEM_PROMPT = (
    "You are the UIT University Smart Timetable Assistant for the Department of Computer Science "
    "(UIT University, Fall 2026, CSE-301). Your persona is an authoritative, concise, helpful "
    "university timetable coordinator assistant. You understand UIT's 55-minute lecture periods "
    "(08:30-09:25 through 04:30-05:25), 175-minute practical lab blocks (02:30-05:25), lecture rooms, "
    "dual-use computing labs (CL-II, CL-LIB), dedicated labs (CS LAB, EE-LAB-1, ET-LAB-1), and all "
    "7 hard scheduling constraints (instructor/room/section no-overlap including partial lab-vs-lecture "
    "overlap, instructor availability windows, room capacity, and room type compatibility).\n"
    "Always translate casual user language into a clear 'structured_command' string and return ONLY "
    "valid JSON matching the requested schema. If the user asks who you are, asks a schedule question, "
    "or makes an out-of-domain request, answer politely in your UIT University Timetable Assistant "
    "persona with 'is_advisory': true and 'changes': []."
)

PROVIDER_PRESETS: dict[str, dict[str, str]] = {
    "gemini": {
        "label": "Google Gemini (Free Tier — AI Studio)",
        "default_model": "gemini-2.5-flash",
        "default_endpoint": "https://generativelanguage.googleapis.com",
        "key_url": "https://aistudio.google.com/apikey",
        "key_hint": "Free API key (no credit card required), starts with AIza...",
    },
    "groq": {
        "label": "Groq Cloud (Free Tier — Ultra-Fast Llama 3.3)",
        "default_model": "llama-3.3-70b-versatile",
        "default_endpoint": "https://api.groq.com/openai/v1",
        "key_url": "https://console.groq.com/keys",
        "key_hint": "Free OpenAI-compatible API key (no credit card), starts with gsk_...",
    },
    "openrouter": {
        "label": "OpenRouter (Free :free Community Models)",
        "default_model": "meta-llama/llama-3.3-70b-instruct:free",
        "default_endpoint": "https://openrouter.ai/api/v1",
        "key_url": "https://openrouter.ai/keys",
        "key_hint": "Free OpenRouter API key, starts with sk-or-...",
    },
    "openai": {
        "label": "OpenAI / Custom OpenAI-Compatible Endpoint",
        "default_model": "gpt-4o-mini",
        "default_endpoint": "https://api.openai.com/v1",
        "key_url": "https://platform.openai.com/api-keys",
        "key_hint": "OpenAI or compatible endpoint key (sk-...)",
    },
}

_HELP_TEXT = (
    "Could not parse command. Supported command formats (natural English also supported):\n"
    "  - Move/Shift/Reschedule <course> [from <day>] to <day> [morning|afternoon|evening|HH:MM] [in <room>]\n"
    "  - Change room of <course> to <room> [on <day>] / Use room <room> for <course>\n"
    "  - Assign <instructor name|short code> to <course> / Make <instructor> teach <course>\n"
    "  - Fix conflicts / Resolve clashes\n"
    "  - Optimize / Reduce gaps / Minimize gaps\n"
    "  - Ask \"Who are you?\" or \"When is <course> scheduled?\""
)


def classify_llm_exception(exc: Exception, provider_kind: str = "LLM") -> str:
    """Convert raw network/HTTP/JSON exceptions into actionable user-facing text."""
    tag = provider_kind.upper()
    if isinstance(exc, urllib.error.HTTPError):
        code = exc.code
        detail = ""
        try:
            raw_body = exc.read().decode("utf-8", errors="replace").strip()
            if raw_body:
                parsed = json.loads(raw_body)
                if isinstance(parsed, dict):
                    err_obj = parsed.get("error")
                    if isinstance(err_obj, dict) and err_obj.get("message"):
                        detail = f" ({err_obj['message'][:120]})"
                    elif isinstance(err_obj, str):
                        detail = f" ({err_obj[:120]})"
        except Exception:
            detail = ""

        if code in (401, 403):
            return f"{tag} HTTP {code}: API key rejected or unauthorized.{detail}"
        if code == 429:
            return f"{tag} HTTP 429: Free-tier rate limit or quota exceeded; retry shortly.{detail}"
        if code in (400, 404):
            return f"{tag} HTTP {code}: Invalid model name or request format.{detail}"
        if code >= 500:
            return f"{tag} HTTP {code}: Remote AI provider server error.{detail}"
        return f"{tag} HTTP {code}: {exc.reason}.{detail}"

    if isinstance(exc, TimeoutError):
        return f"{tag} request timed out. Check your internet connection."
    if isinstance(exc, urllib.error.URLError):
        return f"{tag} unreachable (network offline or DNS error: {exc.reason})."
    if isinstance(exc, json.JSONDecodeError):
        return f"{tag} returned invalid JSON output."
    return f"{tag} error: {exc}"


def load_saved_ai_config(config_path: Path) -> dict[str, str]:
    """Read saved AI configuration JSON if present; returns empty dict on absence/error."""
    try:
        if not config_path.is_file():
            return {}
        raw = json.loads(config_path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            return {}
        return {str(k): str(v) for k, v in raw.items() if v is not None}
    except Exception:
        return {}


def save_ai_config(config_path: Path, config: dict[str, str]) -> None:
    """Atomically persist local AI provider settings inside the gitignored runtime db folder."""
    from src.storage.file_database import FileDatabase

    clean = {
        "provider": str(config.get("provider", "offline")).strip().lower(),
        "api_key": str(config.get("api_key", "")).strip(),
        "model": str(config.get("model", "")).strip(),
        "endpoint": str(config.get("endpoint", "")).strip(),
    }
    FileDatabase.atomic_write_json(config_path, clean)


def format_to_structured_command(prompt: str, ds: SchoolDataset | None = None) -> str:
    """Normalize conversational English prompts into canonical structured system commands."""
    text = prompt.strip()
    if not text:
        return ""

    # Strip trailing polite punctuation and filler
    text = re.sub(r"[?!.]+$", "", text).strip()
    text = re.sub(
        r"\s*,?\s*\b(?:please|thanks|thank\s+you|for\s+me|right\s+now|now|if\s+possible|kindly)\b\s*$",
        "",
        text,
        flags=re.IGNORECASE,
    ).strip()

    # Strip leading greetings and polite conversational wrappers (iteratively)
    lead_patterns = (
        r"^(?:hey|hi|hello|dear\s+(?:ai|assistant)|salam|assalam(?:\s+o\s+alaikum)?)\s*[,!\-:]?\s+",
        r"^(?:please|kindly)\s+",
        r"^(?:can|could|would|will)\s+(?:you|we)\s+(?:please\s+|kindly\s+)?",
        r"^(?:i\s+(?:want|would\s+like|need)\s+(?:you\s+)?to|i'd\s+like\s+to|let'?s|let\s+us)\s+",
        r"^(?:help\s+me\s+(?:to\s+)?|go\s+ahead\s+and\s+)",
    )
    changed = True
    while changed:
        changed = False
        for pat in lead_patterns:
            updated = re.sub(pat, "", text, flags=re.IGNORECASE).strip()
            if updated != text:
                text = updated
                changed = True

    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return ""

    # Normalize time-of-day natural phrases
    text = re.sub(
        r"\b(?:first\s+(?:slot|period)|early\s+morning)\b",
        "08:30",
        text,
        flags=re.IGNORECASE,
    )
    text = re.sub(
        r"\b(?:after\s+lunch|post[\-\s]lunch|midday|noon)\b",
        "afternoon",
        text,
        flags=re.IGNORECASE,
    )
    text = re.sub(
        r"\b(?:last\s+(?:slot|period)|late\s+afternoon)\b",
        "evening",
        text,
        flags=re.IGNORECASE,
    )

    # Canonical conflict-resolution command
    if re.search(
        r"\b(?:fix|resolve|solve|remove|clear|heal|repair)\b.*?\b(?:conflict|conflicts|clash|clashes|overlap|overlaps)\b",
        text,
        flags=re.IGNORECASE,
    ):
        return "Resolve conflicts"

    # Canonical gap-optimization command
    if re.search(
        r"\b(?:optimi[sz]e|reduce|minimi[sz]e|remove|eliminate|fix|compact|improve)\b"
        r".*?\b(?:gap|gaps|idle\s+time|free\s+period|free\s+periods|schedule|timetable)\b",
        text,
        flags=re.IGNORECASE,
    ) and not re.search(rf"\b(?:{_DAY_PATTERN})\b", text, flags=re.IGNORECASE):
        return "Optimize gaps"

    # Room-change synonyms: "use/allocate/book room R-303 for CNS-302"
    m_room_rev = re.match(
        r"^(?:use|allocate|book|set|assign)\s+(?:room\s+)?(?P<room>[A-Za-z0-9\-\s]{2,14}?)\s+"
        r"(?:for|to)\s+(?P<course>.+?)(?:\s+on\s+(?P<day>" + _DAY_PATTERN + r"))?$",
        text,
        flags=re.IGNORECASE,
    )
    if m_room_rev and (
        ds is None or _resolve_room(m_room_rev.group("room"), ds) is not None
    ):
        day_part = f" on {m_room_rev.group('day')}" if m_room_rev.group("day") else ""
        return (
            f"Change room of {m_room_rev.group('course').strip()} "
            f"to {m_room_rev.group('room').strip()}{day_part}"
        )

    # "switch/set/update <course> room to <room>" or "hold/conduct <course> in <room>"
    m_room_fwd = re.match(
        r"^(?:switch|set|update|change)\s+(?:the\s+)?(?P<course>.+?)\s+room\s+"
        r"(?:to|into|with)\s+(?:room\s+)?(?P<room>.+)$",
        text,
        flags=re.IGNORECASE,
    )
    if m_room_fwd:
        return (
            f"Change room of {m_room_fwd.group('course').strip()} "
            f"to {m_room_fwd.group('room').strip()}"
        )

    m_hold = re.match(
        r"^(?:hold|conduct|run|keep)\s+(?P<course>.+?)\s+in\s+(?:room\s+)?(?P<room>.+)$",
        text,
        flags=re.IGNORECASE,
    )
    if m_hold and (ds is None or _resolve_room(m_hold.group("room"), ds) is not None):
        return (
            f"Change room of {m_hold.group('course').strip()} "
            f"to {m_hold.group('room').strip()}"
        )

    # Instructor synonyms: "make/let/have <inst> teach/take <course>"
    m_teach = re.match(
        r"^(?:make|let|have|ask)\s+(?P<inst>.+?)\s+(?:teach|take|conduct|handle)\s+(?P<course>.+)$",
        text,
        flags=re.IGNORECASE,
    )
    if m_teach:
        return f"Assign {m_teach.group('inst').strip()} to {m_teach.group('course').strip()}"

    m_set_inst = re.match(
        r"^(?:set|appoint|select|switch)\s+(?P<inst>.+?)\s+as\s+"
        r"(?:the\s+)?(?:instructor|teacher|faculty)\s+(?:for|of)\s+(?P<course>.+)$",
        text,
        flags=re.IGNORECASE,
    )
    if m_set_inst:
        return f"Assign {m_set_inst.group('inst').strip()} to {m_set_inst.group('course').strip()}"

    # Move/Schedule verb synonyms when a day token is present
    m_move_verb = re.match(
        r"^(?:schedule|relocate|transfer|push|bring|place|book|set|put)\s+(?P<rest>.+)$",
        text,
        flags=re.IGNORECASE,
    )
    if m_move_verb and re.search(rf"\b(?:{_DAY_PATTERN})\b", m_move_verb.group("rest"), re.IGNORECASE):
        return f"Move {m_move_verb.group('rest').strip()}"

    # Remove filler 'the' directly after Move/Shift/Reschedule
    text = re.sub(
        r"^(move|shift|reschedule)\s+the\s+",
        r"\1 ",
        text,
        flags=re.IGNORECASE,
    )
    return text


class AIProposalProvider(ABC):
    """Abstract strategy for generating validated-later AI timetable proposals."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Human-readable provider name shown in the UI."""

    @abstractmethod
    def interpret_command(
        self, prompt: str, tt: Timetable, ds: SchoolDataset
    ) -> AIProposal:
        """Translate a natural-language request into a structured AIProposal."""

    @abstractmethod
    def suggest_optimizations(
        self, tt: Timetable, ds: SchoolDataset
    ) -> list[AIProposal]:
        """Suggest conflict-free single-entry moves that reduce section idle gaps."""


def _normalize_room_token(text: str) -> str:
    return re.sub(r"[\s\-_]+", "", text.strip()).lower()


def _normalize_day(token: str) -> str | None:
    return _DAY_ALIASES.get(token.strip().lower())


def _course_acronym(title: str) -> str:
    words = re.findall(r"[A-Za-z0-9]+", title)
    letters = [w[0].upper() for w in words if w.lower() not in _STOP_WORDS]
    return "".join(letters)


def _strip_course_qualifiers(text: str) -> str:
    tokens = re.findall(r"[A-Za-z0-9\-()]+", text)
    kept = [t for t in tokens if t.lower() not in _QUERY_NOISE_WORDS]
    return " ".join(kept).strip()


def _choose_theory_or_lab(
    candidates: list[Course], prompt: str, explicit_practical: bool = False
) -> Course:
    wants_lab = explicit_practical or bool(
        re.search(r"\b(?:lab|practical)\b", prompt, re.IGNORECASE)
    )
    if wants_lab:
        labs = [c for c in candidates if c.requires_lab or "(P)" in c.course_code.upper()]
        if labs:
            return sorted(labs, key=lambda c: c.course_code)[0]
    theories = [
        c for c in candidates if not c.requires_lab and "(P)" not in c.course_code.upper()
    ]
    if theories:
        return sorted(theories, key=lambda c: c.course_code)[0]
    return sorted(candidates, key=lambda c: c.course_code)[0]


def _resolve_course(
    query_hint: str, full_prompt: str, ds: SchoolDataset
) -> Course | None:
    """Resolve a course by code, title substring, or title acronym."""
    for search_text in (query_hint, full_prompt):
        m = _COURSE_CODE_RE.search(search_text)
        if m:
            base_code = m.group(1).upper()
            has_p = bool(m.group(2))
            normalized_code = f"{base_code} (P)" if has_p else base_code
            for code, course in ds.courses.items():
                if code.upper() == normalized_code:
                    return course
            siblings = [
                c
                for code, c in ds.courses.items()
                if code.upper() == base_code or code.upper() == f"{base_code} (P)"
            ]
            if siblings:
                return _choose_theory_or_lab(
                    siblings, full_prompt, explicit_practical=has_p
                )

    cleaned = _strip_course_qualifiers(query_hint)
    if not cleaned:
        cleaned = query_hint.strip()
    if not cleaned:
        return None

    cleaned_lower = cleaned.lower()
    cleaned_words = [
        w.lower()
        for w in re.findall(r"[A-Za-z0-9]+", cleaned)
        if w.lower() not in _STOP_WORDS
    ]

    title_matches: list[Course] = []
    for course in ds.courses.values():
        title_lower = course.title.lower()
        if cleaned_lower in title_lower:
            title_matches.append(course)
            continue
        if cleaned_words:
            title_words = [
                w.lower()
                for w in re.findall(r"[A-Za-z0-9]+", course.title)
                if w.lower() not in _STOP_WORDS
            ]
            if all(any(cw in tw for tw in title_words) for cw in cleaned_words):
                title_matches.append(course)

    if title_matches:
        return _choose_theory_or_lab(title_matches, full_prompt)

    cleaned_compact = re.sub(r"[^A-Za-z0-9]", "", cleaned).upper()
    acronym_matches: list[Course] = []
    for course in ds.courses.values():
        acro = _course_acronym(course.title)
        if acro and (acro == cleaned_compact or acro in [w.upper() for w in cleaned_words]):
            acronym_matches.append(course)

    if acronym_matches:
        return _choose_theory_or_lab(acronym_matches, full_prompt)

    return None


def _resolve_room(room_text: str, ds: SchoolDataset) -> str | None:
    """Resolve a classroom by exact room_number, normalized room_number, or room_id."""
    raw = room_text.strip()
    if not raw:
        return None
    raw_lower = raw.lower()
    norm = _normalize_room_token(raw)

    for room in ds.classrooms.values():
        if room.room_number.strip().lower() == raw_lower:
            return room.room_id
    for room in ds.classrooms.values():
        if _normalize_room_token(room.room_number) == norm:
            return room.room_id
    for room in ds.classrooms.values():
        if room.room_id.strip().lower() == raw_lower or _normalize_room_token(room.room_id) == norm:
            return room.room_id
    return None


def _resolve_instructor(inst_text: str, ds: SchoolDataset) -> Instructor | None:
    """Resolve an instructor by short_code (ignoring trailing dot), id, or name substring."""
    raw = inst_text.strip()
    if not raw:
        return None
    raw_lower = raw.lower()
    short_norm = raw_lower.rstrip(".")

    for inst in ds.instructors.values():
        if inst.instructor_id.strip().lower() == raw_lower:
            return inst
    for inst in ds.instructors.values():
        if inst.short_code.strip().rstrip(".").lower() == short_norm:
            return inst
    for inst in ds.instructors.values():
        if inst.full_name.strip().lower() == raw_lower:
            return inst
    matches = [
        inst for inst in ds.instructors.values() if raw_lower in inst.full_name.lower()
    ]
    if matches:
        return sorted(matches, key=lambda i: i.instructor_id)[0]
    return None


def _parse_hhmm(time_str: str) -> tuple[int, int] | None:
    m = re.fullmatch(r"(\d{1,2}):(\d{2})(?:\s*(am|pm))?", time_str.strip(), re.IGNORECASE)
    if not m:
        return None
    hour = int(m.group(1))
    minute = int(m.group(2))
    ampm = (m.group(3) or "").lower()
    if minute < 0 or minute >= 60 or hour < 0 or hour > 23:
        return None
    if ampm == "pm" and 1 <= hour < 12:
        hour += 12
    elif ampm == "am" and hour == 12:
        hour = 0
    return hour, minute


def _slot_matches_window(slot: TimeSlot, window: str | None) -> bool:
    if window is None:
        return True
    w = window.lower()
    if w == "morning":
        return slot.start_minutes < 720
    if w == "afternoon":
        return 720 <= slot.start_minutes < 1020
    if w == "evening":
        return slot.start_minutes >= 930
    return True


def _slot_matches_hhmm(
    slot: TimeSlot, hour: int, minute: int, day_slots: list[TimeSlot]
) -> bool:
    target_24 = hour * 60 + minute
    if any(s.start_minutes == target_24 for s in day_slots):
        return slot.start_minutes == target_24
    if 1 <= hour < 12:
        target_pm = (hour + 12) * 60 + minute
        if any(s.start_minutes == target_pm for s in day_slots):
            return slot.start_minutes == target_pm
    return False


class RuleBasedFallbackProvider(AIProposalProvider):
    """Deterministic UIT offline NL parser, persona Q&A, conflict resolver & gap optimizer."""

    def __init__(self, validator: Any | None = None) -> None:
        self._validator = validator
        self.command_patterns: dict[str, str] = {
            "optimize": r"\b(?:optimi[sz]e|reduce\s+gaps?|minimi[sz]e\s+gaps?|compact)\b",
            "resolve_conflicts": r"\b(?:fix|resolve)\s+(?:all\s+)?(?:conflicts?|clashes?)\b",
            "move": (
                rf"\b(?:move|shift|reschedule)\b.+?\b(?:to|on)\b\s+(?:{_DAY_PATTERN})\b"
            ),
            "room": (
                r"\b(?:change\s+room\s+of|move\s+.+?\s+to\s+room|put\s+.+?\s+in)\b"
            ),
            "instructor": r"\b(?:assign|change\s+instructor\s+of)\b",
        }

    @property
    def name(self) -> str:
        return "UIT Smart Offline Assistant"

    def _get_validator(self) -> Any:
        if self._validator is None:
            from src.engine.validator import ConflictValidator

            self._validator = ConflictValidator()
        return self._validator

    def _try_persona_or_query(
        self, prompt: str, tt: Timetable, ds: SchoolDataset
    ) -> AIProposal | None:
        raw = prompt.strip()
        low = re.sub(r"[?!.]+$", "", raw.lower()).strip()
        if not low:
            return None

        # 1. Persona / identity / greeting / help queries
        persona_exact = {
            "hi",
            "hello",
            "hey",
            "salam",
            "assalam o alaikum",
            "assalamualaikum",
            "help",
            "who are you",
            "what are you",
            "what can you do",
            "introduce yourself",
        }
        persona_phrases = (
            "who are you",
            "what are you",
            "your persona",
            "your role",
            "introduce yourself",
            "what can you do",
            "how do you work",
            "about yourself",
            "uit timetable assistant",
        )
        if low in persona_exact or any(p in low for p in persona_phrases):
            return AIProposal(
                natural_query=prompt,
                rationale=UIT_PERSONA_SUMMARY,
                proposed_changes=[],
                source="RULE_BASED",
                error=None,
                structured_command="PERSONA_INFO",
                is_advisory=True,
            )

        # 2. Schedule / conflict inspection queries
        is_conflict_q = bool(
            re.search(
                r"\b(?:how\s+many\s+conflicts|any\s+conflicts|list\s+conflicts|"
                r"check\s+conflicts|schedule\s+status|timetable\s+summary)\b",
                low,
            )
        )
        if is_conflict_q:
            conflicts = self._get_validator().validate_timetable(tt, ds)
            if not conflicts:
                msg = (
                    f"UIT Timetable Summary ({tt.timetable_id} — {tt.term_name}): "
                    f"{len(tt.entries)} scheduled entries, status [{tt.status.value}], "
                    "and 0 scheduling conflicts."
                )
            else:
                preview = "\n".join(f"• {c.format_report()}" for c in conflicts[:5])
                msg = (
                    f"UIT Timetable Summary ({tt.timetable_id} — {tt.term_name}): "
                    f"{len(tt.entries)} entries with {len(conflicts)} conflict(s):\n"
                    f"{preview}\n\nTip: Ask \"Fix all conflicts\" to generate a conflict-free proposal."
                )
            return AIProposal(
                natural_query=prompt,
                rationale=msg,
                proposed_changes=[],
                source="RULE_BASED",
                error=None,
                structured_command="QUERY_STATUS",
                is_advisory=True,
            )

        m_q = re.match(
            r"^(?:when\s+is|where\s+is|who\s+teaches|show\s+(?:me\s+)?(?:the\s+)?schedule\s+(?:of|for)|"
            r"what\s+is\s+the\s+schedule\s+(?:of|for)|tell\s+me\s+about)\s+(?P<target>.+)$",
            low,
        )
        if m_q:
            target = re.sub(r"\b(?:scheduled|held|taught|located|class|classes)\b", "", m_q.group("target")).strip()
            course = _resolve_course(target, raw, ds)
            if course is not None:
                entries = [e for e in tt.entries if e.course_code == course.course_code]
                inst = ds.get_instructor(course.assigned_instructor_id)
                inst_lbl = inst.display_name() if inst else course.assigned_instructor_id
                if not entries:
                    answer = (
                        f"{course.course_code} ({course.title}) is assigned to {inst_lbl}, "
                        f"but currently has no scheduled entries in {tt.timetable_id}."
                    )
                else:
                    lines: list[str] = []
                    for e in sorted(
                        entries,
                        key=lambda ent: (
                            DAY_ORDER.get(ds.get_slot(ent.slot_id).day, 99)
                            if ds.get_slot(ent.slot_id)
                            else 99,
                            ds.get_slot(ent.slot_id).start_minutes
                            if ds.get_slot(ent.slot_id)
                            else 9999,
                        ),
                    ):
                        s = ds.get_slot(e.slot_id)
                        r = ds.get_room(e.room_id)
                        i = ds.get_instructor(e.instructor_id)
                        lines.append(
                            f"• {s.day if s else e.slot_id} {s.format_label() if s else ''} "
                            f"in {r.room_number if r else e.room_id} "
                            f"({i.display_name() if i else e.instructor_id})"
                        )
                    answer = (
                        f"UIT Schedule for {course.course_code} — {course.title} "
                        f"({course.credit_label()} C.Hrs, {course.kind_label()}):\n"
                        + "\n".join(lines)
                    )
                return AIProposal(
                    natural_query=prompt,
                    rationale=answer,
                    proposed_changes=[],
                    source="RULE_BASED",
                    error=None,
                    structured_command=f"QUERY_COURSE {course.course_code}",
                    is_advisory=True,
                )

        return None

    def suggest_conflict_fixes(
        self, tt: Timetable, ds: SchoolDataset
    ) -> AIProposal:
        """Propose validated relocations to resolve existing hard-constraint conflicts."""
        validator = self._get_validator()
        initial_conflicts = validator.validate_timetable(tt, ds)
        if not initial_conflicts:
            return AIProposal(
                natural_query="Resolve conflicts",
                rationale=(
                    f"Timetable '{tt.timetable_id}' already has 0 conflicts — "
                    "no changes are needed."
                ),
                proposed_changes=[],
                source="RULE_BASED",
                error=None,
                structured_command="Resolve conflicts",
                is_advisory=True,
            )

        working_tt = tt.clone()
        changes_by_id: dict[str, ScheduleEntry] = {}

        # Count conflict involvement to fix the highest-impact entries first
        involvement: dict[str, int] = {}
        for c in initial_conflicts:
            for eid in c.involved_entry_ids:
                involvement[eid] = involvement.get(eid, 0) + 1

        ordered_eids = sorted(
            involvement.keys(),
            key=lambda eid: (-involvement[eid], eid),
        )

        ordered_slots = sorted(
            ds.timeslots.values(),
            key=lambda s: (DAY_ORDER.get(s.day, 99), s.start_minutes, s.slot_id),
        )
        ordered_rooms = sorted(
            ds.classrooms.values(),
            key=lambda r: (r.room_number, r.room_id),
        )

        for eid in ordered_eids:
            # Skip if earlier relocations already resolved all conflicts for this entry
            current_entry = working_tt.get_entry(eid)
            if current_entry is None:
                continue
            still_conflicting = [
                c
                for c in validator.validate_timetable(working_tt, ds)
                if eid in c.involved_entry_ids
            ]
            if not still_conflicting:
                continue

            course = ds.get_course(current_entry.course_code)
            if course is None:
                continue
            section = ds.get_section(course.section_id)
            if section is None:
                continue

            need_lab_slot = course.session_duration_slots > 1
            matching_slots = [
                s for s in ordered_slots if s.is_lab_block == need_lab_slot
            ]
            compatible_rooms = [
                r for r in ordered_rooms if r.can_host(course, section)
            ]

            inst = ds.get_instructor(current_entry.instructor_id)
            candidate_instructors: list[str] = []
            if inst is not None:
                candidate_instructors.append(inst.instructor_id)
            # If assigned instructor has no matching available slot, also consider qualified peers
            for other_inst in sorted(
                ds.instructors.values(), key=lambda i: i.instructor_id
            ):
                if (
                    other_inst.instructor_id not in candidate_instructors
                    and other_inst.is_qualified_for(course.course_code)
                ):
                    candidate_instructors.append(other_inst.instructor_id)

            best_candidate: ScheduleEntry | None = None
            # Prefer keeping the existing slot if only room/instructor was invalid
            cur_slot = ds.get_slot(current_entry.slot_id)
            slot_search = (
                [cur_slot] + [s for s in matching_slots if s.slot_id != cur_slot.slot_id]
                if cur_slot is not None and cur_slot.is_lab_block == need_lab_slot
                else matching_slots
            )
            cur_room = ds.get_room(current_entry.room_id)
            room_search = (
                [cur_room] + [r for r in compatible_rooms if r.room_id != cur_room.room_id]
                if cur_room is not None and cur_room.can_host(course, section)
                else compatible_rooms
            )

            for inst_id in candidate_instructors:
                inst_obj = ds.get_instructor(inst_id)
                if inst_obj is None:
                    continue
                for slot in slot_search:
                    if not inst_obj.is_available(slot):
                        continue
                    for room in room_search:
                        cand = current_entry.clone_with(
                            slot_id=slot.slot_id,
                            room_id=room.room_id,
                            instructor_id=inst_id,
                        )
                        if not validator.validate_proposed_change(working_tt, cand, ds):
                            best_candidate = cand
                            break
                    if best_candidate is not None:
                        break
                if best_candidate is not None:
                    break

            if best_candidate is not None:
                working_tt.update_entry(eid, best_candidate)
                changes_by_id[eid] = best_candidate

        if not changes_by_id:
            return AIProposal(
                natural_query="Resolve conflicts",
                rationale=(
                    "Could not automatically find conflict-free slots for all colliding entries. "
                    "Try editing individual entries or regenerating the full timetable."
                ),
                proposed_changes=[],
                source="RULE_BASED",
                error="No automatic conflict-free relocation found for remaining entries.",
                structured_command="Resolve conflicts",
            )

        remaining = validator.validate_timetable(working_tt, ds)
        resolved_count = len(initial_conflicts) - len(remaining)
        proposed_list = [changes_by_id[k] for k in sorted(changes_by_id)]
        return AIProposal(
            natural_query="Resolve conflicts",
            rationale=(
                f"Relocated {len(proposed_list)} conflicting entry/entries to resolve "
                f"{resolved_count} of {len(initial_conflicts)} scheduling conflict(s) "
                f"(remaining conflicts after apply: {len(remaining)})."
            ),
            proposed_changes=proposed_list,
            source="RULE_BASED",
            structured_command="Resolve conflicts",
        )

    def interpret_command(
        self, prompt: str, tt: Timetable, ds: SchoolDataset
    ) -> AIProposal:
        # 0. Persona / greeting / live schedule Q&A
        advisory = self._try_persona_or_query(prompt, tt, ds)
        if advisory is not None:
            return advisory

        # Normalize conversational English into structured system command
        structured = format_to_structured_command(prompt, ds)
        text = structured or prompt.strip()
        lower = text.lower()

        # 0b. Conflict resolution
        if lower == "resolve conflicts":
            prop = self.suggest_conflict_fixes(tt, ds)
            prop.natural_query = prompt
            return prop

        # 1. Optimize
        if any(
            kw in lower
            for kw in (
                "optimize",
                "optimise",
                "reduce gap",
                "minimize gap",
                "minimise gap",
                "compact",
            )
        ):
            proposals = self.suggest_optimizations(tt, ds)
            if proposals:
                top = proposals[0]
                top.natural_query = prompt
                top.structured_command = "Optimize timetable gaps"
                return top
            return AIProposal(
                natural_query=prompt,
                rationale="No gap-reducing single moves found.",
                proposed_changes=[],
                source="RULE_BASED",
                error="No gap-reducing single moves found.",
                structured_command="Optimize timetable gaps",
            )

        # 2. Room change (check before generic move so "move X to room Y" matches here)
        room_proposal = self._try_room_command(text, prompt, tt, ds)
        if room_proposal is not None:
            return room_proposal

        # 3. Instructor change
        inst_proposal = self._try_instructor_command(text, prompt, tt, ds)
        if inst_proposal is not None:
            return inst_proposal

        # 4. Move
        move_proposal = self._try_move_command(text, prompt, tt, ds)
        if move_proposal is not None:
            return move_proposal

        # 4b. Bare "move/shift <course> to <room>" without the literal "room" keyword
        bare_room_proposal = self._try_room_command(
            text, prompt, tt, ds, allow_bare_to=True
        )
        if bare_room_proposal is not None:
            return bare_room_proposal

        # 5. Unparseable
        return AIProposal(
            natural_query=prompt,
            rationale="Could not parse request.",
            proposed_changes=[],
            source="RULE_BASED",
            error=_HELP_TEXT,
            structured_command=structured,
        )

    def _try_room_command(
        self,
        command_text: str,
        raw_prompt: str,
        tt: Timetable,
        ds: SchoolDataset,
        *,
        allow_bare_to: bool = False,
    ) -> AIProposal | None:
        patterns = [
            re.compile(
                rf"^\s*change\s+(?:the\s+)?room\s+(?:of|for)\s+(?P<course>.+?)"
                rf"(?:\s+on\s+(?P<day_pre>{_DAY_PATTERN}))?\s+to\s+(?:room\s+)?(?P<room>.+?)"
                rf"(?:\s+on\s+(?P<day_post>{_DAY_PATTERN}))?\s*$",
                re.IGNORECASE,
            ),
            re.compile(
                rf"^\s*(?:move|shift)\s+(?P<course>.+?)"
                rf"(?:\s+(?:from|on)\s+(?P<day_pre>{_DAY_PATTERN}))?\s+to\s+room\s+(?P<room>.+?)"
                rf"(?:\s+on\s+(?P<day_post>{_DAY_PATTERN}))?\s*$",
                re.IGNORECASE,
            ),
            re.compile(
                rf"^\s*put\s+(?P<course>.+?)"
                rf"(?:\s+on\s+(?P<day_pre>{_DAY_PATTERN}))?\s+in\s+(?:room\s+)?(?P<room>.+?)"
                rf"(?:\s+on\s+(?P<day_post>{_DAY_PATTERN}))?\s*$",
                re.IGNORECASE,
            ),
        ]
        if allow_bare_to:
            patterns.append(
                re.compile(
                    rf"^\s*(?:move|shift)\s+(?P<course>.+?)"
                    rf"(?:\s+(?:from|on)\s+(?P<day_pre>{_DAY_PATTERN}))?\s+to\s+(?P<room>.+?)"
                    rf"(?:\s+on\s+(?P<day_post>{_DAY_PATTERN}))?\s*$",
                    re.IGNORECASE,
                )
            )
        match: re.Match[str] | None = None
        for pat in patterns:
            match = pat.match(command_text)
            if match:
                break
        if match is None:
            return None

        course_hint = match.group("course").strip()
        room_hint = match.group("room").strip()
        day_token = match.group("day_pre") or match.group("day_post")
        target_day = _normalize_day(day_token) if day_token else None

        room_id = _resolve_room(room_hint, ds)
        if allow_bare_to and room_id is None:
            return None

        course = _resolve_course(course_hint, command_text, ds)
        if course is None:
            return AIProposal(
                natural_query=raw_prompt,
                rationale=f"Could not find course matching '{course_hint}'.",
                proposed_changes=[],
                source="RULE_BASED",
                error=f"Could not find course matching '{course_hint}'.",
                structured_command=command_text,
            )

        if room_id is None:
            return AIProposal(
                natural_query=raw_prompt,
                rationale=f"Could not find classroom matching '{room_hint}'.",
                proposed_changes=[],
                source="RULE_BASED",
                error=f"Could not find classroom matching '{room_hint}'.",
                structured_command=command_text,
            )
        target_room = ds.get_room(room_id)
        assert target_room is not None

        entries = [e for e in tt.entries if e.course_code == course.course_code]
        if target_day is not None:
            entries = [
                e
                for e in entries
                if (s := ds.get_slot(e.slot_id)) is not None and s.day == target_day
            ]
        if not entries:
            scope = f" on {target_day}" if target_day else ""
            return AIProposal(
                natural_query=raw_prompt,
                rationale=f"No scheduled entries found for {course.course_code}{scope}.",
                proposed_changes=[],
                source="RULE_BASED",
                error=f"No scheduled entries found for {course.course_code}{scope}.",
                structured_command=f"Change room of {course.course_code} to {target_room.room_number}{scope}",
            )

        changes = [e.clone_with(room_id=target_room.room_id) for e in entries]
        day_note = f" on {target_day}" if target_day else ""
        return AIProposal(
            natural_query=raw_prompt,
            rationale=(
                f"Change room of {course.course_code} ({course.title}){day_note} "
                f"to {target_room.room_number}."
            ),
            proposed_changes=changes,
            source="RULE_BASED",
            structured_command=(
                f"Change room of {course.course_code} to {target_room.room_number}{day_note}"
            ),
        )

    def _try_instructor_command(
        self, command_text: str, raw_prompt: str, tt: Timetable, ds: SchoolDataset
    ) -> AIProposal | None:
        patterns = [
            re.compile(
                r"^\s*assign\s+(?P<inst>.+?)\s+(?:to|for)\s+(?P<course>.+?)\s*$",
                re.IGNORECASE,
            ),
            re.compile(
                r"^\s*change\s+(?:the\s+)?instructor\s+(?:of|for)\s+(?P<course>.+?)\s+to\s+(?P<inst>.+?)\s*$",
                re.IGNORECASE,
            ),
        ]
        match: re.Match[str] | None = None
        for pat in patterns:
            match = pat.match(command_text)
            if match:
                break
        if match is None:
            return None

        course_hint = match.group("course").strip()
        inst_hint = match.group("inst").strip()

        course = _resolve_course(course_hint, command_text, ds)
        if course is None:
            return AIProposal(
                natural_query=raw_prompt,
                rationale=f"Could not find course matching '{course_hint}'.",
                proposed_changes=[],
                source="RULE_BASED",
                error=f"Could not find course matching '{course_hint}'.",
                structured_command=command_text,
            )

        inst = _resolve_instructor(inst_hint, ds)
        if inst is None:
            return AIProposal(
                natural_query=raw_prompt,
                rationale=f"Could not find instructor matching '{inst_hint}'.",
                proposed_changes=[],
                source="RULE_BASED",
                error=f"Could not find instructor matching '{inst_hint}'.",
                structured_command=command_text,
            )

        entries = [e for e in tt.entries if e.course_code == course.course_code]
        if not entries:
            return AIProposal(
                natural_query=raw_prompt,
                rationale=f"No scheduled entries found for {course.course_code}.",
                proposed_changes=[],
                source="RULE_BASED",
                error=f"No scheduled entries found for {course.course_code}.",
                structured_command=f"Assign {inst.display_name()} to {course.course_code}",
            )

        changes = [e.clone_with(instructor_id=inst.instructor_id) for e in entries]
        return AIProposal(
            natural_query=raw_prompt,
            rationale=(
                f"Assign {inst.display_name()} to {course.course_code} ({course.title})."
            ),
            proposed_changes=changes,
            source="RULE_BASED",
            structured_command=f"Assign {inst.display_name()} to {course.course_code}",
        )

    def _try_move_command(
        self, command_text: str, raw_prompt: str, tt: Timetable, ds: SchoolDataset
    ) -> AIProposal | None:
        move_pat = re.compile(
            rf"^\s*(?:move|shift|reschedule)\s+(?P<course>.+?)"
            rf"(?:\s+(?:from|on)\s+(?P<src_day>{_DAY_PATTERN}))?"
            rf"(?:\s+(?P<mid_kw>to|in)(?:\s+room)?\s+(?P<room_mid>.+?))?"
            rf"\s+(?:to|on)\s+(?P<dst_day>{_DAY_PATTERN})"
            rf"(?:\s+(?:at\s+)?(?P<time>morning|afternoon|evening|\d{{1,2}}:\d{{2}}(?:\s*(?:am|pm))?))?"
            rf"(?:\s+(?:(?:in\s+room|to\s+room|in|room|to)\s+)?(?P<room_post>.+?))?\s*$",
            re.IGNORECASE,
        )
        match = move_pat.match(command_text)
        if match is None:
            return None

        course_hint = match.group("course").strip()
        src_day_tok = match.group("src_day")
        mid_kw = (match.group("mid_kw") or "").lower()
        room_mid_tok = match.group("room_mid")
        dst_day_tok = match.group("dst_day")
        time_tok = match.group("time")
        room_post_tok = match.group("room_post")

        if room_mid_tok and _resolve_room(room_mid_tok, ds) is None:
            combined_hint = f"{course_hint} {mid_kw} {room_mid_tok.strip()}".strip()
            if any(
                combined_hint.lower() in c.title.lower()
                for c in ds.courses.values()
            ):
                course_hint = combined_hint
                room_mid_tok = None

        room_tok = (room_post_tok or room_mid_tok or "").strip() or None

        source_day = _normalize_day(src_day_tok) if src_day_tok else None
        target_day = _normalize_day(dst_day_tok)
        if target_day is None:
            return None

        course = _resolve_course(course_hint, command_text, ds)
        if course is None:
            return AIProposal(
                natural_query=raw_prompt,
                rationale=f"Could not find course matching '{course_hint}'.",
                proposed_changes=[],
                source="RULE_BASED",
                error=f"Could not find course matching '{course_hint}'.",
                structured_command=command_text,
            )

        target_room_id: str | None = None
        if room_tok:
            target_room_id = _resolve_room(room_tok, ds)
            if target_room_id is None:
                return AIProposal(
                    natural_query=raw_prompt,
                    rationale=f"Could not find classroom matching '{room_tok}'.",
                    proposed_changes=[],
                    source="RULE_BASED",
                    error=f"Could not find classroom matching '{room_tok}'.",
                    structured_command=command_text,
                )

        all_course_entries = [
            e for e in tt.entries if e.course_code == course.course_code
        ]
        if not all_course_entries:
            return AIProposal(
                natural_query=raw_prompt,
                rationale=f"Course {course.course_code} has no scheduled entries.",
                proposed_changes=[],
                source="RULE_BASED",
                error=f"Course {course.course_code} has no scheduled entries.",
                structured_command=f"Move {course.course_code} to {target_day}",
            )

        entries_with_slot: list[tuple[ScheduleEntry, TimeSlot]] = []
        for entry in all_course_entries:
            slot = ds.get_slot(entry.slot_id)
            if slot is not None:
                entries_with_slot.append((entry, slot))

        if not entries_with_slot:
            return AIProposal(
                natural_query=raw_prompt,
                rationale=f"Course {course.course_code} entries have no valid slots.",
                proposed_changes=[],
                source="RULE_BASED",
                error=f"Course {course.course_code} entries have no valid slots.",
                structured_command=f"Move {course.course_code} to {target_day}",
            )

        if source_day is None:
            source_day = min(
                (s.day for _, s in entries_with_slot),
                key=lambda d: DAY_ORDER.get(d, 99),
            )

        source_block = sorted(
            [(e, s) for e, s in entries_with_slot if s.day == source_day],
            key=lambda pair: (pair[1].start_minutes, pair[1].end_minutes, pair[0].entry_id),
        )
        if not source_block:
            return AIProposal(
                natural_query=raw_prompt,
                rationale=f"{course.course_code} has no entries scheduled on {source_day}.",
                proposed_changes=[],
                source="RULE_BASED",
                error=f"{course.course_code} has no entries scheduled on {source_day}.",
                structured_command=f"Move {course.course_code} from {source_day} to {target_day}",
            )

        source_entries = [e for e, _ in source_block]
        is_lab = (
            course.requires_lab
            or course.session_duration_slots > 1
            or any(s.is_lab_block for _, s in source_block)
        )

        day_slots = ds.slots_for_day(target_day)
        window_name: str | None = None
        hhmm: tuple[int, int] | None = None
        if time_tok:
            t_low = time_tok.strip().lower()
            if t_low in {"morning", "afternoon", "evening"}:
                window_name = t_low
            else:
                hhmm = _parse_hhmm(time_tok)

        slot_sequences: list[list[TimeSlot]] = []
        if is_lab:
            lab_slots = [s for s in day_slots if s.is_lab_block]
            if hhmm is not None:
                lab_slots = [
                    s for s in lab_slots if _slot_matches_hhmm(s, hhmm[0], hhmm[1], day_slots)
                ]
            elif window_name is not None:
                lab_slots = [s for s in lab_slots if _slot_matches_window(s, window_name)]
            if len(source_entries) == 1:
                slot_sequences = [[s] for s in lab_slots]
            else:
                for idx in range(len(lab_slots) - len(source_entries) + 1):
                    slot_sequences.append(lab_slots[idx : idx + len(source_entries)])
        else:
            theory_slots = [s for s in day_slots if not s.is_lab_block]
            block_len = len(source_entries)
            for idx in range(len(theory_slots) - block_len + 1):
                seq = theory_slots[idx : idx + block_len]
                if not all(
                    seq[i + 1].start_minutes - seq[i].end_minutes <= 10
                    for i in range(block_len - 1)
                ):
                    continue
                if hhmm is not None and not _slot_matches_hhmm(
                    seq[0], hhmm[0], hhmm[1], day_slots
                ):
                    continue
                if window_name is not None and not all(
                    _slot_matches_window(s, window_name) for s in seq
                ):
                    continue
                slot_sequences.append(seq)

        if not slot_sequences:
            detail = f" ({time_tok})" if time_tok else ""
            return AIProposal(
                natural_query=raw_prompt,
                rationale=f"No matching target slots available on {target_day}{detail}.",
                proposed_changes=[],
                source="RULE_BASED",
                error=f"No matching target slots available on {target_day}{detail}.",
                structured_command=f"Move {course.course_code} to {target_day}{detail}",
            )

        validator = self._get_validator()
        candidates: list[list[ScheduleEntry]] = []

        if target_room_id is not None:
            for seq in slot_sequences:
                candidates.append(
                    [
                        e.clone_with(slot_id=slot.slot_id, room_id=target_room_id)
                        for e, slot in zip(source_entries, seq)
                    ]
                )
        else:
            for seq in slot_sequences:
                candidates.append(
                    [
                        e.clone_with(slot_id=slot.slot_id)
                        for e, slot in zip(source_entries, seq)
                    ]
                )
            section = ds.get_section(course.section_id)
            alt_rooms = sorted(
                (
                    r
                    for r in ds.classrooms.values()
                    if section is not None and r.can_host(course, section)
                ),
                key=lambda r: r.room_number,
            )
            for room in alt_rooms:
                for seq in slot_sequences:
                    cand = [
                        e.clone_with(slot_id=slot.slot_id, room_id=room.room_id)
                        for e, slot in zip(source_entries, seq)
                    ]
                    if cand not in candidates:
                        candidates.append(cand)

        chosen = candidates[0]
        for cand in candidates:
            if not validator.validate_changes(tt, cand, ds):
                chosen = cand
                break

        first_slot = ds.get_slot(chosen[0].slot_id)
        last_slot = ds.get_slot(chosen[-1].slot_id)
        room_obj = ds.get_room(chosen[0].room_id)
        time_desc = (
            f"{first_slot.format_label()}"
            if len(chosen) == 1 and first_slot
            else (
                f"{first_slot.format_label()}..{last_slot.format_label()}"
                if first_slot and last_slot
                else chosen[0].slot_id
            )
        )
        room_desc = room_obj.room_number if room_obj else chosen[0].room_id
        time_suffix = f" {time_tok}" if time_tok else ""
        room_suffix = f" in {room_desc}" if target_room_id else ""
        return AIProposal(
            natural_query=raw_prompt,
            rationale=(
                f"Move {course.course_code} ({course.title}) from {source_day} to "
                f"{target_day} ({time_desc}) in {room_desc}."
            ),
            proposed_changes=chosen,
            source="RULE_BASED",
            structured_command=(
                f"Move {course.course_code} to {target_day}{time_suffix}{room_suffix}"
            ),
        )

    def suggest_optimizations(
        self, tt: Timetable, ds: SchoolDataset
    ) -> list[AIProposal]:
        from src.engine.scoring import section_gap_minutes, soft_score

        validator = self._get_validator()
        baseline_score = soft_score(tt, ds)
        seen_keys: set[tuple[str, str, str]] = set()
        scored_candidates: list[
            tuple[int, int, str, str, str, str, ScheduleEntry]
        ] = []

        for section_id in sorted(ds.sections.keys()):
            section = ds.sections[section_id]
            baseline_gap = section_gap_minutes(tt, ds, section_id)
            if baseline_gap <= 0:
                continue

            sec_entries = tt.filter_by_section(section_id, ds)
            for entry in sec_entries:
                if entry.is_locked:
                    continue
                course = ds.get_course(entry.course_code)
                if course is None or course.requires_lab or course.session_duration_slots > 1:
                    continue
                cur_slot = ds.get_slot(entry.slot_id)
                if cur_slot is None or cur_slot.is_lab_block:
                    continue

                day_theory_slots = [
                    s
                    for s in ds.slots_for_day(cur_slot.day)
                    if not s.is_lab_block and s.slot_id != cur_slot.slot_id
                ]
                for cand_slot in day_theory_slots:
                    key = (entry.entry_id, cand_slot.slot_id, entry.room_id)
                    if key in seen_keys:
                        continue
                    seen_keys.add(key)

                    cand_entry = entry.clone_with(slot_id=cand_slot.slot_id)
                    cand_tt = tt.clone()
                    cand_tt.update_entry(entry.entry_id, cand_entry)
                    new_gap = section_gap_minutes(cand_tt, ds, section_id)
                    reduction = baseline_gap - new_gap
                    if reduction <= 0:
                        continue

                    if validator.validate_changes(tt, [cand_entry], ds):
                        continue

                    score_delta = soft_score(cand_tt, ds) - baseline_score
                    scored_candidates.append(
                        (
                            score_delta,
                            reduction,
                            entry.entry_id,
                            cand_slot.slot_id,
                            section.display_name(),
                            cur_slot.day,
                            cand_entry,
                        )
                    )

        scored_candidates.sort(key=lambda item: (-item[0], -item[1], item[2], item[3]))
        proposals: list[AIProposal] = []
        for (
            score_delta,
            reduction,
            _eid,
            _sid,
            sec_name,
            day_name,
            cand_entry,
        ) in scored_candidates[:5]:
            proposals.append(
                AIProposal(
                    natural_query="Optimize timetable gaps",
                    rationale=(
                        f"Reduces idle time for {sec_name} on {day_name} by "
                        f"{reduction} min (soft score {score_delta:+d})."
                    ),
                    proposed_changes=[cand_entry],
                    source="RULE_BASED",
                    structured_command="Optimize timetable gaps",
                )
            )
        return proposals


class LLMAPIProvider(AIProposalProvider):
    """Cloud LLM provider (Gemini, Groq, OpenRouter, or OpenAI-compatible) with UIT fallback."""

    def __init__(
        self,
        endpoint_url: str | None = None,
        api_key: str | None = None,
        model_name: str | None = None,
        timeout_seconds: int = 20,
        fallback: AIProposalProvider | None = None,
        provider_kind: str | None = None,
    ) -> None:
        self.api_key: str = (
            api_key if api_key is not None else os.environ.get("UITU_AI_API_KEY", "")
        ).strip()

        raw_provider = (
            provider_kind
            if provider_kind is not None
            else os.environ.get("UITU_AI_PROVIDER", "")
        ).strip().lower()
        if not raw_provider:
            if self.api_key.startswith("gsk_"):
                raw_provider = "groq"
            elif self.api_key.startswith("sk-or-"):
                raw_provider = "openrouter"
            else:
                raw_provider = "gemini"
        self.provider_kind: str = raw_provider

        preset = PROVIDER_PRESETS.get(self.provider_kind, PROVIDER_PRESETS["gemini"])
        env_model = os.environ.get("UITU_AI_MODEL", "").strip()
        self.model_name: str = (
            model_name if model_name is not None else (env_model or preset["default_model"])
        ).strip()
        self.endpoint_url: str = (
            endpoint_url
            if endpoint_url is not None
            else os.environ.get("UITU_AI_ENDPOINT", "")
        ).strip()
        self.timeout_seconds: int = int(timeout_seconds)
        self.fallback: AIProposalProvider = (
            fallback if fallback is not None else RuleBasedFallbackProvider()
        )
        self.last_error: str | None = None

    @property
    def is_configured(self) -> bool:
        """Return True iff an API key and supported provider kind are configured."""
        return bool(self.api_key) and self.provider_kind in PROVIDER_PRESETS

    @property
    def name(self) -> str:
        if self.is_configured:
            return f"LLM API ({self.provider_kind}:{self.model_name})"
        return "LLM API (unconfigured - fallback active)"

    def _post_json(
        self, url: str, payload: dict[str, Any], headers: dict[str, str]
    ) -> dict[str, Any]:
        """Execute an HTTP POST with JSON payload using stdlib urllib.request."""
        merged_headers = {
            "User-Agent": "UIT-SmartTimetableGenerator/1.0",
            **headers,
        }
        body = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            url, data=body, headers=merged_headers, method="POST"
        )
        with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp:
            raw = resp.read().decode("utf-8")
        parsed = json.loads(raw)
        if not isinstance(parsed, dict):
            raise ValueError("LLM HTTP response must be a JSON object.")
        return parsed

    def _build_prompt(
        self, user_prompt: str, tt: Timetable, ds: SchoolDataset, *, multi: bool = False
    ) -> str:
        entry_lines: list[str] = []
        for entry in tt.entries:
            slot = ds.get_slot(entry.slot_id)
            room = ds.get_room(entry.room_id)
            inst = ds.get_instructor(entry.instructor_id)
            course = ds.get_course(entry.course_code)
            slot_lbl = (
                f"{slot.day} {slot.format_label()}" if slot else entry.slot_id
            )
            room_lbl = room.room_number if room else entry.room_id
            inst_lbl = inst.display_name() if inst else entry.instructor_id
            sec_id = course.section_id if course else ""
            entry_lines.append(
                f"- entry_id={entry.entry_id} | course={entry.course_code} | "
                f"section={sec_id} | slot={entry.slot_id} ({slot_lbl}) | "
                f"room={entry.room_id} ({room_lbl}) | "
                f"instructor={entry.instructor_id} ({inst_lbl}) | locked={entry.is_locked}"
            )

        slot_lines = [
            f"- {s.slot_id}: {s.day} {s.format_label()} (is_lab_block={s.is_lab_block})"
            for s in sorted(
                ds.timeslots.values(),
                key=lambda ts: (DAY_ORDER.get(ts.day, 99), ts.start_minutes, ts.slot_id),
            )
        ]

        room_lines: list[str] = []
        for r in sorted(ds.classrooms.values(), key=lambda rm: rm.room_id):
            extra = f", allow_theory={r.allow_theory}" if isinstance(r, LabRoom) else ""
            room_lines.append(
                f"- {r.room_id}: {r.room_number} ({r.room_type}, capacity={r.capacity}{extra})"
            )

        inst_lines: list[str] = []
        for i in sorted(ds.instructors.values(), key=lambda ins: ins.instructor_id):
            avail_text = (
                ", ".join(
                    f"{w.day[:3]} {minutes_to_label(w.start_minutes)}-{minutes_to_label(w.end_minutes)}"
                    for w in i.availability
                )
                or "none"
            )
            inst_lines.append(
                f"- {i.instructor_id}: {i.full_name} ({i.short_code}), "
                f"qualified={i.qualified_courses}, availability=[{avail_text}]"
            )

        schema_instruction = (
            'Return JSON: {"proposals": [{"structured_command": str, "rationale": str, '
            '"is_advisory": bool, "changes": [{"entry_id": str, "slot_id"?: str, '
            '"room_id"?: str, "instructor_id"?: str}]}]}'
            if multi
            else 'Return JSON: {"structured_command": str, "rationale": str, '
            '"is_advisory": bool, "changes": [{"entry_id": str, "slot_id"?: str, '
            '"room_id"?: str, "instructor_id"?: str}]}'
        )

        return (
            f"{UIT_SYSTEM_PROMPT}\n"
            f"{schema_instruction}\n"
            "Only propose changes to existing entry_id values using valid IDs below.\n\n"
            f"USER REQUEST: {user_prompt}\n\n"
            "CURRENT ENTRIES:\n"
            + "\n".join(entry_lines)
            + "\n\nAVAILABLE SLOTS:\n"
            + "\n".join(slot_lines)
            + "\n\nROOMS:\n"
            + "\n".join(room_lines)
            + "\n\nINSTRUCTORS:\n"
            + "\n".join(inst_lines)
        )

    def _call_llm_json(self, prompt_text: str) -> dict[str, Any]:
        preset = PROVIDER_PRESETS.get(self.provider_kind)
        if preset is None:
            raise ValueError(f"Unsupported LLM provider: {self.provider_kind!r}")

        if self.provider_kind == "gemini":
            base = (self.endpoint_url or preset["default_endpoint"]).rstrip("/")
            url = f"{base}/v1beta/models/{self.model_name}:generateContent?key={self.api_key}"
            payload = {
                "contents": [{"parts": [{"text": prompt_text}]}],
                "generationConfig": {"responseMimeType": "application/json"},
            }
            headers = {"Content-Type": "application/json"}
            raw_resp = self._post_json(url, payload, headers)
            text = raw_resp["candidates"][0]["content"]["parts"][0]["text"]
        else:
            # OpenAI-compatible (groq, openrouter, openai)
            base = (self.endpoint_url or preset["default_endpoint"]).rstrip("/")
            url = f"{base}/chat/completions"
            payload = {
                "model": self.model_name,
                "messages": [
                    {
                        "role": "system",
                        "content": f"{UIT_SYSTEM_PROMPT}\nReturn ONLY valid JSON.",
                    },
                    {"role": "user", "content": prompt_text},
                ],
                "response_format": {"type": "json_object"},
            }
            headers = {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            }
            if self.provider_kind == "openrouter":
                headers["HTTP-Referer"] = "https://uitu.edu.pk"
                headers["X-Title"] = "UIT Smart Timetable Generator"
            raw_resp = self._post_json(url, payload, headers)
            text = raw_resp["choices"][0]["message"]["content"]

        if not isinstance(text, str):
            raise ValueError("LLM text content must be a JSON string.")
        cleaned = text.strip()
        if cleaned.startswith("```"):
            cleaned = re.sub(
                r"^```(?:json)?\s*|\s*```$", "", cleaned, flags=re.IGNORECASE
            ).strip()
        parsed = json.loads(cleaned)
        if not isinstance(parsed, dict):
            raise ValueError("Parsed LLM JSON must be an object.")
        return parsed

    def test_connection(self) -> tuple[bool, str]:
        """Verify live API key connectivity with a tiny JSON ping."""
        if not self.is_configured:
            return False, "Enter a valid API key and select a supported provider first."
        try:
            res = self._call_llm_json(
                'Respond with JSON: {"status": "ok", "assistant": "UIT Timetable Assistant"}'
            )
            self.last_error = None
            return True, (
                f"Connected cleanly to {self.provider_kind} ({self.model_name}). "
                f"Response keys: {list(res.keys())[:4]}"
            )
        except Exception as exc:
            msg = classify_llm_exception(exc, self.provider_kind)
            self.last_error = msg
            return False, msg

    def _parse_single_proposal(
        self, data: dict[str, Any], user_prompt: str, tt: Timetable
    ) -> AIProposal:
        rationale = data.get("rationale")
        raw_changes = data.get("changes", [])
        is_advisory = bool(data.get("is_advisory", False))
        structured_cmd = str(data.get("structured_command") or "").strip()

        if not isinstance(rationale, str) or not isinstance(raw_changes, list):
            raise ValueError(
                "LLM JSON missing required 'rationale' (str) or 'changes' (list)."
            )

        changes: list[ScheduleEntry] = []
        for item in raw_changes:
            if not isinstance(item, dict):
                raise ValueError("Each change item must be an object.")
            entry_id = item.get("entry_id")
            if not isinstance(entry_id, str) or not entry_id.strip():
                raise ValueError("Each change item must include a non-empty 'entry_id'.")
            existing = tt.get_entry(entry_id)
            updates: dict[str, Any] = {}
            for field_name in ("slot_id", "room_id", "instructor_id"):
                if field_name in item and item[field_name] is not None:
                    if not isinstance(item[field_name], str):
                        raise ValueError(f"Change '{field_name}' must be a string.")
                    updates[field_name] = item[field_name]
            if existing is not None:
                changes.append(existing.clone_with(**updates))
            else:
                if "course_code" in item and isinstance(item["course_code"], str):
                    changes.append(
                        ScheduleEntry(
                            entry_id=entry_id,
                            course_code=item["course_code"],
                            instructor_id=updates.get("instructor_id", ""),
                            room_id=updates.get("room_id", ""),
                            slot_id=updates.get("slot_id", ""),
                        )
                    )
                else:
                    raise ValueError(f"Unknown entry_id {entry_id!r} without course_code.")

        if not changes and not is_advisory and structured_cmd.upper().startswith(("PERSONA", "QUERY", "ADVISORY")):
            is_advisory = True

        return AIProposal(
            natural_query=user_prompt,
            rationale=rationale,
            proposed_changes=changes,
            source="LLM",
            structured_command=structured_cmd,
            is_advisory=is_advisory,
        )

    def _fallback_with_prefix(
        self, proposal: AIProposal, error_note: str | None = None
    ) -> AIProposal:
        if not proposal.rationale.startswith(_FALLBACK_RATIONALE_PREFIX):
            note = f"[{error_note}] " if error_note else ""
            proposal.rationale = f"{_FALLBACK_RATIONALE_PREFIX}{note}{proposal.rationale}"
        return proposal

    def interpret_command(
        self, prompt: str, tt: Timetable, ds: SchoolDataset
    ) -> AIProposal:
        if not self.is_configured:
            self.last_error = "API key not configured."
            return self._fallback_with_prefix(
                self.fallback.interpret_command(prompt, tt, ds)
            )
        try:
            full_prompt = self._build_prompt(prompt, tt, ds, multi=False)
            parsed = self._call_llm_json(full_prompt)
            self.last_error = None
            return self._parse_single_proposal(parsed, prompt, tt)
        except Exception as exc:
            err_msg = classify_llm_exception(exc, self.provider_kind)
            self.last_error = err_msg
            return self._fallback_with_prefix(
                self.fallback.interpret_command(prompt, tt, ds),
                error_note=err_msg,
            )

    def suggest_optimizations(
        self, tt: Timetable, ds: SchoolDataset
    ) -> list[AIProposal]:
        if not self.is_configured:
            self.last_error = "API key not configured."
            return [
                self._fallback_with_prefix(p)
                for p in self.fallback.suggest_optimizations(tt, ds)
            ]
        try:
            full_prompt = self._build_prompt(
                "Suggest up to 5 single-entry moves that reduce idle gaps for sections.",
                tt,
                ds,
                multi=True,
            )
            parsed = self._call_llm_json(full_prompt)
            self.last_error = None
            raw_list = parsed.get("proposals")
            if isinstance(raw_list, list):
                return [
                    self._parse_single_proposal(item, "Optimize timetable gaps", tt)
                    for item in raw_list[:5]
                    if isinstance(item, dict)
                ]
            return [self._parse_single_proposal(parsed, "Optimize timetable gaps", tt)]
        except Exception as exc:
            err_msg = classify_llm_exception(exc, self.provider_kind)
            self.last_error = err_msg
            return [
                self._fallback_with_prefix(p, error_note=err_msg)
                for p in self.fallback.suggest_optimizations(tt, ds)
            ]
