"""AI assistant service enforcing deterministic validation and explicit user confirmation."""

from __future__ import annotations

import os
from pathlib import Path
from typing import TYPE_CHECKING

from src.ai.models import AIProposal
from src.ai.providers import (
    AIProposalProvider,
    LLMAPIProvider,
    RuleBasedFallbackProvider,
    load_saved_ai_config,
)
from src.models.enums import ConflictType
from src.models.timetable import (
    ScheduleEntry,
    SchoolDataset,
    Timetable,
    ValidationConflict,
)

if TYPE_CHECKING:
    from src.engine.validator import ConflictValidator


class AIAssistantService:
    """Coordinates AI proposal generation, ConflictValidator gating, and safe application."""

    def __init__(
        self,
        provider: AIProposalProvider | None = None,
        validator: ConflictValidator | None = None,
    ) -> None:
        if provider is None:
            if os.environ.get("UITU_AI_API_KEY", "").strip():
                self.provider: AIProposalProvider = LLMAPIProvider(
                    fallback=RuleBasedFallbackProvider()
                )
            else:
                self.provider = RuleBasedFallbackProvider()
        else:
            self.provider = provider

        if validator is None:
            from src.engine.validator import ConflictValidator

            self.validator: ConflictValidator = ConflictValidator()
        else:
            self.validator = validator

    def set_provider(self, provider: AIProposalProvider) -> None:
        """Replace the active AIProposalProvider."""
        self.provider = provider

    @classmethod
    def from_saved_config(
        cls,
        config_path: Path | None,
        validator: ConflictValidator | None = None,
    ) -> AIAssistantService:
        """Instantiate using env vars first, then saved local ai_config.json, else offline."""
        if os.environ.get("UITU_AI_API_KEY", "").strip():
            return cls(
                provider=LLMAPIProvider(fallback=RuleBasedFallbackProvider()),
                validator=validator,
            )
        if config_path is not None:
            cfg = load_saved_ai_config(config_path)
            prov = cfg.get("provider", "offline")
            key = cfg.get("api_key", "")
            if prov != "offline" and key:
                return cls(
                    provider=LLMAPIProvider(
                        provider_kind=prov,
                        api_key=key,
                        model_name=cfg.get("model") or None,
                        endpoint_url=cfg.get("endpoint") or None,
                        fallback=RuleBasedFallbackProvider(),
                    ),
                    validator=validator,
                )
        return cls(provider=RuleBasedFallbackProvider(), validator=validator)

    def request_conflict_fixes(
        self, tt: Timetable, ds: SchoolDataset
    ) -> AIProposal:
        """Request an AI proposal to resolve existing timetable conflicts and validate it."""
        return self.request_proposal("Resolve conflicts", tt, ds)

    def _collect_conflicts(
        self, changes: list[ScheduleEntry], tt: Timetable, ds: SchoolDataset
    ) -> list[ValidationConflict]:
        unknown_conflicts: list[ValidationConflict] = []
        known_changes: list[ScheduleEntry] = []

        for ch in changes:
            if tt.get_entry(ch.entry_id) is None:
                unknown_conflicts.append(
                    ValidationConflict(
                        ConflictType.INVALID_REFERENCE,
                        f"Unknown entry_id '{ch.entry_id}' in AI proposal.",
                        [ch.entry_id],
                    )
                )
            else:
                known_changes.append(ch)

        engine_conflicts = (
            self.validator.validate_changes(tt, known_changes, ds)
            if known_changes
            else []
        )
        return unknown_conflicts + engine_conflicts

    def _validate_proposal(
        self, proposal: AIProposal, tt: Timetable, ds: SchoolDataset
    ) -> AIProposal:
        if not proposal.proposed_changes:
            proposal.checked_conflicts = []
            proposal.is_validated = False
            return proposal

        proposal.checked_conflicts = self._collect_conflicts(
            proposal.proposed_changes, tt, ds
        )
        proposal.is_validated = True
        return proposal

    def request_proposal(
        self, prompt: str, tt: Timetable, ds: SchoolDataset
    ) -> AIProposal:
        """Request a proposal from the active provider and validate it against constraints."""
        proposal = self.provider.interpret_command(prompt, tt, ds)
        return self._validate_proposal(proposal, tt, ds)

    def request_optimizations(
        self, tt: Timetable, ds: SchoolDataset
    ) -> list[AIProposal]:
        """Request optimization proposals from the active provider and validate each."""
        proposals = self.provider.suggest_optimizations(tt, ds)
        return [self._validate_proposal(p, tt, ds) for p in proposals]

    def apply_confirmed_proposal(
        self, proposal: AIProposal, tt: Timetable, ds: SchoolDataset
    ) -> bool:
        """Re-validate and apply a user-confirmed AI proposal, logging an audit entry."""
        if not proposal.can_apply():
            return False

        # Re-validate against current tt/ds to guard against stale proposals
        fresh_conflicts = self._collect_conflicts(proposal.proposed_changes, tt, ds)
        if fresh_conflicts:
            proposal.checked_conflicts = fresh_conflicts
            proposal.is_validated = True
            return False

        for ch in proposal.proposed_changes:
            tt.update_entry(ch.entry_id, ch)

        tt.add_audit(
            "AI_ASSISTANT",
            "MOVE_ENTRY",
            f"{proposal.rationale} (User Confirmed)",
        )
        return True
