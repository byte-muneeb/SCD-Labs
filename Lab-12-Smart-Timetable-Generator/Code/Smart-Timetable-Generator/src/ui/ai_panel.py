"""Dockable AI Timetable Assistant panel with Free AI API Key setup and validation gate."""

from __future__ import annotations

from pathlib import Path
from typing import Callable

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QDialog,
    QDockWidget,
    QFormLayout,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from src.ai.assistant_service import AIAssistantService
from src.ai.models import AIProposal
from src.ai.providers import (
    PROVIDER_PRESETS,
    LLMAPIProvider,
    RuleBasedFallbackProvider,
    load_saved_ai_config,
    save_ai_config,
)
from src.models.timetable import SchoolDataset, Timetable


class AISettingsDialog(QDialog):
    """Configure a free cloud LLM API key (Gemini/Groq/OpenRouter) or offline mode."""

    def __init__(
        self,
        ai_service: AIAssistantService,
        config_path: Path | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.ai_service = ai_service
        self.config_path = config_path

        self.setWindowTitle("AI Assistant Configuration — Free API Keys & Offline Mode")
        self.setMinimumWidth(540)

        saved = load_saved_ai_config(config_path) if config_path is not None else {}
        cur_prov = ai_service.provider
        if isinstance(cur_prov, LLMAPIProvider) and cur_prov.is_configured:
            init_kind = cur_prov.provider_kind
            init_key = cur_prov.api_key
            init_model = cur_prov.model_name
            init_endpoint = cur_prov.endpoint_url
        else:
            init_kind = saved.get("provider", "offline")
            init_key = saved.get("api_key", "")
            init_model = saved.get("model", "")
            init_endpoint = saved.get("endpoint", "")

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(12)

        info_box = QGroupBox("Free AI API Key Guide (Zero Cost for Lab 12)")
        info_layout = QVBoxLayout(info_box)
        self.guide_label = QLabel(
            "You can run the built-in UIT Smart Offline Assistant with zero setup, or connect a "
            "free cloud LLM key (saved locally only, never committed to Git):\n"
            "  • Google Gemini (Recommended Free Tier): https://aistudio.google.com/apikey\n"
            "  • Groq Cloud (Ultra-Fast Free Llama 3.3 70B): https://console.groq.com/keys\n"
            "  • OpenRouter (:free Community Models): https://openrouter.ai/keys"
        )
        self.guide_label.setWordWrap(True)
        self.guide_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        self.guide_label.setStyleSheet("color: #334155; font-size: 8.8pt;")
        info_layout.addWidget(self.guide_label)
        root.addWidget(info_box)

        form_box = QGroupBox("Provider Settings")
        form = QFormLayout(form_box)

        self.provider_combo = QComboBox()
        self.provider_combo.addItem(
            "UIT Smart Offline Assistant (Built-in — No API Key)", "offline"
        )
        for key in ("gemini", "groq", "openrouter", "openai"):
            self.provider_combo.addItem(PROVIDER_PRESETS[key]["label"], key)

        idx = self.provider_combo.findData(init_kind)
        if idx >= 0:
            self.provider_combo.setCurrentIndex(idx)

        key_row = QHBoxLayout()
        self.api_key_edit = QLineEdit(init_key)
        self.api_key_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.api_key_edit.setPlaceholderText("Paste your free API key here...")
        self.show_key_chk = QCheckBox("Show")
        self.show_key_chk.toggled.connect(
            lambda checked: self.api_key_edit.setEchoMode(
                QLineEdit.EchoMode.Normal if checked else QLineEdit.EchoMode.Password
            )
        )
        key_row.addWidget(self.api_key_edit, stretch=1)
        key_row.addWidget(self.show_key_chk)

        self.model_edit = QLineEdit(init_model)
        self.endpoint_edit = QLineEdit(init_endpoint)
        self.hint_label = QLabel("")
        self.hint_label.setWordWrap(True)
        self.hint_label.setStyleSheet("color: #64748B; font-size: 8.5pt;")

        form.addRow("Provider:", self.provider_combo)
        form.addRow("API Key:", key_row)
        form.addRow("Model:", self.model_edit)
        form.addRow("Endpoint (optional):", self.endpoint_edit)
        form.addRow("", self.hint_label)
        root.addWidget(form_box)

        self.test_status_label = QLabel("")
        self.test_status_label.setWordWrap(True)
        self.test_status_label.setVisible(False)
        root.addWidget(self.test_status_label)

        btn_row = QHBoxLayout()
        self.test_btn = QPushButton("Test Connection")
        btn_row.addWidget(self.test_btn)
        btn_row.addStretch()
        self.cancel_btn = QPushButton("Cancel")
        self.save_btn = QPushButton("Save && Activate")
        self.save_btn.setProperty("accent", True)
        self.save_btn.setDefault(True)
        btn_row.addWidget(self.cancel_btn)
        btn_row.addWidget(self.save_btn)
        root.addLayout(btn_row)

        self.provider_combo.currentIndexChanged.connect(self._on_provider_changed)
        self.test_btn.clicked.connect(self._on_test_clicked)
        self.cancel_btn.clicked.connect(self.reject)
        self.save_btn.clicked.connect(self._on_save_clicked)

        self._on_provider_changed(preserve_values=True)

    def _on_provider_changed(self, _idx: int = 0, *, preserve_values: bool = False) -> None:
        kind = str(self.provider_combo.currentData() or "offline")
        is_offline = kind == "offline"
        self.api_key_edit.setEnabled(not is_offline)
        self.show_key_chk.setEnabled(not is_offline)
        self.model_edit.setEnabled(not is_offline)
        self.endpoint_edit.setEnabled(not is_offline)
        self.test_btn.setEnabled(not is_offline)

        if is_offline:
            self.hint_label.setText(
                "Offline mode parses natural English commands, answers UIT schedule/persona "
                "questions, fixes conflicts, and optimizes gaps with zero internet required."
            )
            return

        preset = PROVIDER_PRESETS[kind]
        if not preserve_values or not self.model_edit.text().strip():
            self.model_edit.setText(preset["default_model"])
        if not preserve_values:
            self.endpoint_edit.setText("")
        self.endpoint_edit.setPlaceholderText(preset["default_endpoint"])
        self.hint_label.setText(f"{preset['key_hint']}  |  Get key: {preset['key_url']}")

    def _build_llm_provider(self) -> LLMAPIProvider:
        kind = str(self.provider_combo.currentData() or "gemini")
        return LLMAPIProvider(
            provider_kind=kind,
            api_key=self.api_key_edit.text().strip(),
            model_name=self.model_edit.text().strip() or None,
            endpoint_url=self.endpoint_edit.text().strip() or None,
            fallback=RuleBasedFallbackProvider(),
        )

    def _on_test_clicked(self) -> None:
        provider = self._build_llm_provider()
        ok, message = provider.test_connection()
        self.test_status_label.setVisible(True)
        self.test_status_label.setText(message)
        if ok:
            self.test_status_label.setStyleSheet(
                "background-color: #ECFDF5; color: #065F46; border: 1px solid #6EE7B7; "
                "border-radius: 6px; padding: 8px; font-weight: 600;"
            )
        else:
            self.test_status_label.setStyleSheet(
                "background-color: #FEF2F2; color: #991B1B; border: 1px solid #FCA5A5; "
                "border-radius: 6px; padding: 8px;"
            )

    def _on_save_clicked(self) -> None:
        kind = str(self.provider_combo.currentData() or "offline")
        key = self.api_key_edit.text().strip()
        model = self.model_edit.text().strip()
        endpoint = self.endpoint_edit.text().strip()

        if kind != "offline" and not key:
            QMessageBox.warning(
                self,
                "API Key Required",
                "Please paste an API key for the selected cloud provider, or switch to "
                "'UIT Smart Offline Assistant'.",
            )
            return

        if kind == "offline":
            self.ai_service.set_provider(RuleBasedFallbackProvider())
        else:
            self.ai_service.set_provider(self._build_llm_provider())

        if self.config_path is not None:
            save_ai_config(
                self.config_path,
                {
                    "provider": kind,
                    "api_key": key if kind != "offline" else "",
                    "model": model if kind != "offline" else "",
                    "endpoint": endpoint if kind != "offline" else "",
                },
            )
        self.accept()


class AIPanel(QDockWidget):
    """Right-hand AI assistant dock with UIT persona, NL formatter, free API setup & approval gate."""

    timetable_modified = Signal()

    def __init__(
        self,
        ai_service: AIAssistantService,
        get_context: Callable[[], tuple[Timetable, SchoolDataset]],
        config_path: Path | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__("AI Timetable Assistant", parent)
        self.setObjectName("AIPanel")
        self.ai_service = ai_service
        self._get_context = get_context
        self._config_path = config_path
        self._proposals: list[AIProposal] = []
        self._active_proposal: AIProposal | None = None

        self.setAllowedAreas(
            Qt.DockWidgetArea.RightDockWidgetArea | Qt.DockWidgetArea.LeftDockWidgetArea
        )
        self.setMinimumWidth(285)
        self.setMaximumWidth(360)

        container = QWidget()
        container.setObjectName("AIPanelContainer")
        container.setStyleSheet(
            "QWidget#AIPanelContainer { background-color: #F8FAFC; border-left: 1px solid #E2E8F0; }"
        )
        layout = QVBoxLayout(container)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)

        # Prompt Card
        prompt_card = QFrame()
        prompt_card.setObjectName("BannerCard")
        p_layout = QVBoxLayout(prompt_card)
        p_layout.setContentsMargins(10, 8, 10, 8)
        p_layout.setSpacing(6)

        prov_row = QHBoxLayout()
        prov_row.setSpacing(6)
        self.provider_label = QLabel()
        self.provider_label.setWordWrap(True)
        self.provider_label.setStyleSheet(
            "color: #1E3A8A; font-weight: 700; font-size: 8.5pt; background: transparent;"
        )
        self.settings_btn = QPushButton("AI Key")
        self.settings_btn.setToolTip(
            "Configure a free Gemini / Groq / OpenRouter API key or offline mode"
        )
        self.settings_btn.setStyleSheet("padding: 3px 8px; font-size: 8pt;")
        prov_row.addWidget(self.provider_label, stretch=1)
        prov_row.addWidget(self.settings_btn)
        p_layout.addLayout(prov_row)

        self.prompt_input = QLineEdit()
        self.prompt_input.setPlaceholderText(
            'e.g. "Can you please move SCD to Tuesday morning?"'
        )
        self.prompt_input.setClearButtonEnabled(True)
        p_layout.addWidget(self.prompt_input)

        query_btn_row = QHBoxLayout()
        query_btn_row.setSpacing(6)
        self.ask_btn = QPushButton("Ask AI")
        self.ask_btn.setProperty("accent", True)
        self.optimize_btn = QPushButton("Optimize")
        self.optimize_btn.setToolTip("Find conflict-free moves that reduce student idle gaps")
        self.fix_conflicts_btn = QPushButton("Fix Conflicts")
        self.fix_conflicts_btn.setToolTip(
            "Propose conflict-free relocations for overlapping entries"
        )
        query_btn_row.addWidget(self.ask_btn)
        query_btn_row.addWidget(self.optimize_btn)
        query_btn_row.addWidget(self.fix_conflicts_btn)
        p_layout.addLayout(query_btn_row)

        quick_lbl = QLabel("Quick examples:")
        quick_lbl.setStyleSheet(
            "color: #64748B; font-size: 8pt; font-weight: 600; background: transparent;"
        )
        p_layout.addWidget(quick_lbl)

        for chip_label, cmd in (
            ("Who are you? (UIT Assistant Persona)", "Who are you?"),
            ("Please move SCD to Tuesday morning", "Can you please move SCD to Tuesday morning?"),
            ("Use room R-303 for CNS-302", "Please use room R-303 for CNS-302"),
        ):
            chip = QPushButton(chip_label)
            chip.setProperty("variant", "chip")
            chip.setCursor(Qt.CursorShape.PointingHandCursor)
            chip.clicked.connect(lambda _checked=False, q=cmd: self.submit_prompt(q))
            p_layout.addWidget(chip)

        layout.addWidget(prompt_card)

        # Calm Empty-State Guidance Card (shown when IDLE — Progressive Disclosure)
        self.empty_state_card = QFrame()
        self.empty_state_card.setObjectName("EmptyGuideCard")
        e_layout = QVBoxLayout(self.empty_state_card)
        e_layout.setContentsMargins(12, 12, 12, 12)
        e_layout.setSpacing(6)

        e_title = QLabel("UIT Timetable Maker Assistant")
        e_title.setStyleSheet(
            "color: #0F172A; font-weight: 700; font-size: 9pt; background: transparent;"
        )
        e_body = QLabel(
            "Ask naturally in plain English — commands are formatted into structured "
            "UIT actions and verified against all 7 hard constraints before you approve.\n\n"
            "Click 'AI Key' above anytime to plug in a free Google Gemini or Groq API key."
        )
        e_body.setWordWrap(True)
        e_body.setStyleSheet(
            "color: #475569; font-size: 8.3pt; background: transparent;"
        )
        e_layout.addWidget(e_title)
        e_layout.addWidget(e_body)
        layout.addWidget(self.empty_state_card)

        # Active Proposal / Advisory Section
        self.proposal_section = QWidget()
        self.proposal_section.setObjectName("AIProposalSection")
        self.proposal_section.setStyleSheet(
            "QWidget#AIProposalSection { background-color: transparent; }"
        )
        prop_layout = QVBoxLayout(self.proposal_section)
        prop_layout.setContentsMargins(0, 0, 0, 0)
        prop_layout.setSpacing(6)

        self.structured_cmd_label = QLabel("")
        self.structured_cmd_label.setWordWrap(True)
        self.structured_cmd_label.setVisible(False)
        self.structured_cmd_label.setSizePolicy(
            QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed
        )
        self.structured_cmd_label.setStyleSheet(
            "background-color: #EFF6FF; color: #1E40AF; border: 1px solid #BFDBFE; "
            "border-radius: 6px; padding: 5px 8px; font-size: 8.2pt; font-weight: 600;"
        )
        prop_layout.addWidget(self.structured_cmd_label)

        self.proposals_label = QLabel("Suggested Proposals:")
        self.proposals_label.setStyleSheet("font-weight: 700; color: #1E293B; font-size: 8.5pt;")
        self.proposals_list = QListWidget()
        self.proposals_list.setMaximumHeight(82)
        self.proposals_label.setVisible(False)
        self.proposals_list.setVisible(False)
        prop_layout.addWidget(self.proposals_label)
        prop_layout.addWidget(self.proposals_list)

        self.diff_label = QLabel("Proposed Diff:")
        self.diff_label.setStyleSheet("font-weight: 700; color: #1E293B; font-size: 8.5pt;")
        prop_layout.addWidget(self.diff_label)

        self.diff_table = QTableWidget(0, 3)
        self.diff_table.setHorizontalHeaderLabels(["Course", "Current", "Proposed"])
        self.diff_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.diff_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.diff_table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.diff_table.setAlternatingRowColors(True)
        self.diff_table.setWordWrap(True)
        self.diff_table.setMinimumHeight(145)
        self.diff_table.verticalHeader().setVisible(False)
        d_header = self.diff_table.horizontalHeader()
        d_header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        d_header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        d_header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        prop_layout.addWidget(self.diff_table, stretch=2)

        badge_row = QHBoxLayout()
        badge_title = QLabel("Status:")
        badge_title.setStyleSheet("font-weight: 700; color: #1E293B; font-size: 8.5pt;")
        self.validation_badge = QLabel("IDLE")
        self.validation_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.validation_badge.setFixedHeight(24)
        self.validation_badge.setSizePolicy(
            QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed
        )
        badge_row.addWidget(badge_title)
        badge_row.addWidget(self.validation_badge)
        badge_row.addStretch()
        prop_layout.addLayout(badge_row)

        self.conflict_box = QTextEdit()
        self.conflict_box.setReadOnly(True)
        self.conflict_box.setMaximumHeight(84)
        self.conflict_box.setVisible(False)
        prop_layout.addWidget(self.conflict_box)

        self.rationale_label = QLabel("Response / Rationale:")
        self.rationale_label.setStyleSheet("font-weight: 700; color: #1E293B; font-size: 8.5pt;")
        prop_layout.addWidget(self.rationale_label)

        self.rationale_box = QTextEdit()
        self.rationale_box.setReadOnly(True)
        self.rationale_box.setMinimumHeight(60)
        self.rationale_box.setMaximumHeight(105)
        prop_layout.addWidget(self.rationale_box, stretch=1)

        action_row = QHBoxLayout()
        action_row.setSpacing(8)
        self.approve_btn = QPushButton("Approve && Apply")
        self.approve_btn.setProperty("variant", "success")
        self.approve_btn.setEnabled(False)
        self.discard_btn = QPushButton("Dismiss")
        self.discard_btn.setEnabled(False)
        action_row.addWidget(self.approve_btn)
        action_row.addWidget(self.discard_btn)
        prop_layout.addLayout(action_row)

        layout.addWidget(self.proposal_section, stretch=1)
        self._idle_spacer = QWidget()
        self._idle_spacer.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        layout.addWidget(self._idle_spacer, stretch=1)
        self.setWidget(container)

        self.settings_btn.clicked.connect(self._open_settings_dialog)
        self.prompt_input.returnPressed.connect(self._on_ask_clicked)
        self.ask_btn.clicked.connect(self._on_ask_clicked)
        self.optimize_btn.clicked.connect(self.request_optimizations)
        self.fix_conflicts_btn.clicked.connect(self.request_conflict_fixes)
        self.proposals_list.currentRowChanged.connect(self._on_proposal_selected)
        self.approve_btn.clicked.connect(self.apply_current_proposal)
        self.discard_btn.clicked.connect(self.discard_current_proposal)

        self.refresh_context()

    @property
    def active_proposal(self) -> AIProposal | None:
        """Return the currently selected AIProposal, if any."""
        return self._active_proposal

    def _open_settings_dialog(self) -> None:
        dlg = AISettingsDialog(
            self.ai_service, config_path=self._config_path, parent=self
        )
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.provider_label.setText(f"Provider: {self.ai_service.provider.name}")

    def refresh_context(self) -> None:
        """Sync provider label and clear any stale proposals."""
        self.provider_label.setText(f"Provider: {self.ai_service.provider.name}")
        self._set_proposals([])

    def submit_prompt(self, prompt: str) -> AIProposal | None:
        """Submit a natural-language command to AIAssistantService and display the proposal."""
        text = prompt.strip()
        if not text:
            return None
        self.prompt_input.setText(text)
        tt, ds = self._get_context()
        proposal = self.ai_service.request_proposal(text, tt, ds)
        self._set_proposals([proposal])
        return proposal

    def request_conflict_fixes(self) -> AIProposal:
        """Request AI-proposed conflict relocations validated by ConflictValidator."""
        self.prompt_input.setText("Resolve all scheduling conflicts")
        tt, ds = self._get_context()
        proposal = self.ai_service.request_conflict_fixes(tt, ds)
        self._set_proposals([proposal])
        return proposal

    def request_optimizations(self) -> list[AIProposal]:
        """Request gap-reduction optimization proposals and populate the list."""
        tt, ds = self._get_context()
        proposals = self.ai_service.request_optimizations(tt, ds)
        if not proposals:
            empty_prop = AIProposal(
                natural_query="Optimize gaps",
                rationale="No conflict-free gap-reducing single moves found.",
                proposed_changes=[],
                source="RULE_BASED",
                error=None,
                structured_command="Optimize timetable gaps",
                is_advisory=True,
            )
            self._set_proposals([empty_prop])
            return []
        self._set_proposals(proposals)
        return proposals

    def apply_current_proposal(self) -> bool:
        """Confirm and apply the active proposal via AIAssistantService."""
        proposal = self._active_proposal
        if proposal is None:
            return False
        if not (
            proposal.is_validated
            and not proposal.checked_conflicts
            and bool(proposal.proposed_changes)
        ):
            return False

        tt, ds = self._get_context()
        proposal.user_confirmed = True
        applied = self.ai_service.apply_confirmed_proposal(proposal, tt, ds)
        if not applied:
            self._display_proposal(proposal)
            QMessageBox.warning(
                self,
                "Proposal Rejected",
                "Proposal could not be applied because the timetable changed or conflicts arose.",
            )
            return False

        self._set_proposals([])
        self.timetable_modified.emit()
        return True

    def discard_current_proposal(self) -> None:
        """Drop the currently selected proposal (or clear all if only one)."""
        if self._active_proposal is None:
            return
        idx = self.proposals_list.currentRow()
        if 0 <= idx < len(self._proposals):
            remaining = [p for i, p in enumerate(self._proposals) if i != idx]
            self._set_proposals(remaining)
        else:
            self._set_proposals([])

    def _on_ask_clicked(self) -> None:
        self.submit_prompt(self.prompt_input.text())

    def _on_proposal_selected(self, row: int) -> None:
        if 0 <= row < len(self._proposals):
            self._display_proposal(self._proposals[row])
        else:
            self._display_proposal(None)

    def _set_proposals(self, proposals: list[AIProposal]) -> None:
        self._proposals = list(proposals)
        self.proposals_list.blockSignals(True)
        self.proposals_list.clear()
        for idx, prop in enumerate(self._proposals, start=1):
            label = f"{idx}. {prop.rationale}"
            self.proposals_list.addItem(QListWidgetItem(label))
        show_list = len(self._proposals) > 1
        self.proposals_label.setVisible(show_list)
        self.proposals_list.setVisible(show_list)
        if self._proposals:
            self.proposals_list.setCurrentRow(0)
            self._display_proposal(self._proposals[0])
        else:
            self._display_proposal(None)
        self.proposals_list.blockSignals(False)

    def _display_proposal(self, proposal: AIProposal | None) -> None:
        self._active_proposal = proposal
        self.diff_table.clearContents()
        self.diff_table.setRowCount(0)

        if proposal is None:
            self.empty_state_card.setVisible(True)
            self._idle_spacer.setVisible(True)
            self.proposal_section.setVisible(False)
            self.structured_cmd_label.setVisible(False)
            self.validation_badge.setText("IDLE")
            self.validation_badge.setStyleSheet(
                "background-color: #F1F5F9; color: #475569; border: 1px solid #CBD5E1; "
                "border-radius: 10px; padding: 2px 10px; font-weight: 700; font-size: 8pt;"
            )
            self.conflict_box.clear()
            self.conflict_box.setVisible(False)
            self.rationale_box.clear()
            self.approve_btn.setEnabled(False)
            self.discard_btn.setEnabled(False)
            return

        self.empty_state_card.setVisible(False)
        self._idle_spacer.setVisible(False)
        self.proposal_section.setVisible(True)

        if proposal.structured_command:
            self.structured_cmd_label.setText(
                f"Structured Command: {proposal.structured_command}"
            )
            self.structured_cmd_label.setVisible(True)
        else:
            self.structured_cmd_label.setVisible(False)

        tt, ds = self._get_context()
        rows = proposal.diff_rows(tt, ds)
        has_diff = bool(rows)
        self.diff_label.setVisible(has_diff)
        self.diff_table.setVisible(has_diff)

        if has_diff:
            self.rationale_box.setMinimumHeight(58)
            self.rationale_box.setMaximumHeight(96)
            self.diff_table.setRowCount(len(rows))
            for r_idx, (course_code, current_lbl, proposed_lbl) in enumerate(rows):
                for c_idx, text in enumerate((course_code, current_lbl, proposed_lbl)):
                    item = QTableWidgetItem(text)
                    item.setToolTip(text)
                    item.setTextAlignment(
                        Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft
                    )
                    item.setFlags(
                        Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
                    )
                    self.diff_table.setItem(r_idx, c_idx, item)
                self.diff_table.resizeRowToContents(r_idx)
        else:
            self.rationale_box.setMinimumHeight(180)
            self.rationale_box.setMaximumHeight(290)

        self.rationale_box.setPlainText(proposal.rationale)
        self.discard_btn.setEnabled(True)

        if proposal.is_advisory and not proposal.proposed_changes and not proposal.error:
            self.approve_btn.setEnabled(False)
            self.approve_btn.setVisible(False)
            self.validation_badge.setText("UIT ASSISTANT")
            self.validation_badge.setStyleSheet(
                "background-color: #EFF6FF; color: #1E40AF; border: 1px solid #93C5FD; "
                "border-radius: 10px; padding: 2px 10px; font-weight: 700; font-size: 8pt;"
            )
            self.conflict_box.clear()
            self.conflict_box.setVisible(False)
            return

        self.approve_btn.setVisible(True)
        can_approve = bool(
            proposal.is_validated
            and not proposal.checked_conflicts
            and bool(proposal.proposed_changes)
        )
        self.approve_btn.setEnabled(can_approve)

        if can_approve:
            self.validation_badge.setText("VALID")
            self.validation_badge.setStyleSheet(
                "background-color: #ECFDF5; color: #065F46; border: 1px solid #6EE7B7; "
                "border-radius: 10px; padding: 2px 10px; font-weight: 700; font-size: 8pt;"
            )
            self.conflict_box.clear()
            self.conflict_box.setVisible(False)
        else:
            self.validation_badge.setText("BLOCKED")
            self.validation_badge.setStyleSheet(
                "background-color: #FEF2F2; color: #991B1B; border: 1px solid #FCA5A5; "
                "border-radius: 10px; padding: 2px 10px; font-weight: 700; font-size: 8pt;"
            )
            messages: list[str] = []
            if proposal.error:
                messages.append(proposal.error)
            if proposal.checked_conflicts:
                messages.extend(c.format_report() for c in proposal.checked_conflicts)
            self.conflict_box.setPlainText("\n".join(messages))
            self.conflict_box.setVisible(bool(messages))
