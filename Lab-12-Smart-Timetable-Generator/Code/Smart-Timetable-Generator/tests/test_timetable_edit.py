"""Headless unit tests for manual edits, AI proposal validation gate, and providers."""

from __future__ import annotations

import copy
import json
import os
import unittest
from unittest.mock import patch

from src.ai.assistant_service import AIAssistantService
from src.ai.models import AIProposal
from src.ai.providers import LLMAPIProvider, RuleBasedFallbackProvider
from src.models.classroom import LabRoom, LectureRoom
from src.models.entities import (
    AvailabilityWindow,
    Course,
    Department,
    Instructor,
    StudentSection,
)
from src.models.enums import TimetableStatus
from src.models.timeslot import TimeSlot
from src.models.timetable import ScheduleEntry, SchoolDataset, Timetable
from src.paths import seed_file_path


def _build_fixture() -> tuple[SchoolDataset, Timetable]:
    """Create a minimal deterministic dataset and timetable with an idle gap."""
    ds = SchoolDataset()
    ds.upsert_department(Department("CS", "Department of Computer Science"))

    full_mon_tue = [
        AvailabilityWindow("Monday", 510, 1045),
        AvailabilityWindow("Tuesday", 510, 1045),
    ]
    ds.upsert_instructor(
        Instructor(
            instructor_id="INST-1",
            full_name="Usman Waheed",
            short_code="UW.",
            dept_code="CS",
            qualified_courses=["CSE-301", "CSE-302"],
            availability=full_mon_tue,
        )
    )
    ds.upsert_instructor(
        Instructor(
            instructor_id="INST-2",
            full_name="Ayesha Khan",
            short_code="AK.",
            dept_code="CS",
            qualified_courses=["CSE-301", "CSE-302"],
            availability=full_mon_tue,
        )
    )

    ds.upsert_classroom(LectureRoom("RM-R202", "R-202", capacity=60))
    ds.upsert_classroom(LectureRoom("RM-R302", "R-302", capacity=60))
    ds.upsert_classroom(LabRoom("RM-CSLAB", "CS LAB", capacity=50))

    ds.upsert_section(
        StudentSection(
            section_id="SEC-BSSE-6A",
            program="Bachelor Of Science Software Engineering (4YR)",
            semester="Semester VI",
            section_name="A",
            batch_code="2024",
            student_count=45,
        )
    )

    ds.upsert_timeslot(TimeSlot("MON-P1", "Monday", 510, 565, False))
    ds.upsert_timeslot(TimeSlot("MON-P2", "Monday", 570, 625, False))
    ds.upsert_timeslot(TimeSlot("MON-P3", "Monday", 630, 685, False))
    ds.upsert_timeslot(TimeSlot("MON-P4", "Monday", 690, 745, False))
    ds.upsert_timeslot(TimeSlot("TUE-P1", "Tuesday", 510, 565, False))
    ds.upsert_timeslot(TimeSlot("TUE-P2", "Tuesday", 570, 625, False))

    ds.upsert_course(
        Course(
            course_code="CSE-301",
            title="Software Construction And Development",
            dept_code="CS",
            theory_credits=3,
            lab_credits=0,
            weekly_sessions=1,
            session_duration_slots=1,
            requires_lab=False,
            assigned_instructor_id="INST-1",
            section_id="SEC-BSSE-6A",
            offering_code="BSSE-6A-CSE301",
        )
    )
    ds.upsert_course(
        Course(
            course_code="CSE-302",
            title="Software Quality Engineering",
            dept_code="CS",
            theory_credits=3,
            lab_credits=0,
            weekly_sessions=1,
            session_duration_slots=1,
            requires_lab=False,
            assigned_instructor_id="INST-2",
            section_id="SEC-BSSE-6A",
            offering_code="BSSE-6A-CSE302",
        )
    )

    tt = Timetable(
        timetable_id="TT-TEST",
        term_name="Fall 2026",
        status=TimetableStatus.VALID,
        last_modified="2026-01-01T00:00:00",
        entries=[
            ScheduleEntry(
                entry_id="ENT-1",
                course_code="CSE-301",
                instructor_id="INST-1",
                room_id="RM-R202",
                slot_id="MON-P1",
                offering_tag="BSSE-6A-CSE301",
            ),
            ScheduleEntry(
                entry_id="ENT-2",
                course_code="CSE-302",
                instructor_id="INST-2",
                room_id="RM-R202",
                slot_id="MON-P3",
                offering_tag="BSSE-6A-CSE302",
            ),
        ],
    )
    return ds, tt


class TimetableEditAndAITests(unittest.TestCase):
    """Unit tests covering manual edits, AI validation gating, and providers."""

    def test_invalid_manual_edit_rejected(self) -> None:
        from src.engine.edit_service import TimetableEditService

        ds, tt = _build_fixture()
        service = TimetableEditService()

        entries_before = copy.deepcopy(tt.entries)
        status_before = tt.status
        modified_before = tt.last_modified
        audit_before = copy.deepcopy(tt.audit_log)

        # Moving ENT-1 into MON-P3 collides with ENT-2 (same room & same section)
        rejected = service.apply_manual_edit(tt, "ENT-1", ds, slot_id="MON-P3")
        self.assertFalse(rejected.success)
        self.assertTrue(len(rejected.conflicts) > 0)
        self.assertTrue(bool(rejected.message))
        self.assertEqual(tt.entries, entries_before)
        self.assertEqual(tt.status, status_before)
        self.assertEqual(tt.last_modified, modified_before)
        self.assertEqual(tt.audit_log, audit_before)

        # Moving ENT-1 into free MON-P2 succeeds and writes a MANUAL audit entry
        accepted = service.apply_manual_edit(tt, "ENT-1", ds, slot_id="MON-P2")
        self.assertTrue(accepted.success)
        self.assertEqual(accepted.conflicts, [])
        updated_entry = tt.get_entry("ENT-1")
        self.assertIsNotNone(updated_entry)
        assert updated_entry is not None
        self.assertEqual(updated_entry.slot_id, "MON-P2")
        self.assertEqual(tt.status, TimetableStatus.DRAFT)
        self.assertTrue(len(tt.audit_log) == 1)
        self.assertEqual(tt.audit_log[-1]["source"], "MANUAL")

    def test_ai_proposal_validation_gate(self) -> None:
        ds, tt = _build_fixture()
        svc = AIAssistantService(provider=RuleBasedFallbackProvider())

        # 1. Conflicting proposal is blocked even if user_confirmed=True
        e1 = tt.get_entry("ENT-1")
        assert e1 is not None
        conflicting = AIProposal(
            natural_query="Move CSE-301 to Monday 10:30",
            rationale="Conflict test",
            proposed_changes=[e1.clone_with(slot_id="MON-P3")],
        )
        svc._validate_proposal(conflicting, tt, ds)
        self.assertTrue(conflicting.is_validated)
        self.assertTrue(len(conflicting.checked_conflicts) > 0)
        conflicting.user_confirmed = True
        self.assertFalse(conflicting.can_apply())

        entries_snap = copy.deepcopy(tt.entries)
        self.assertFalse(svc.apply_confirmed_proposal(conflicting, tt, ds))
        self.assertEqual(tt.entries, entries_snap)

        # 2. Valid unconfirmed proposal cannot be applied
        valid_prop = svc.request_proposal("Move SCD to Tuesday morning", tt, ds)
        self.assertTrue(valid_prop.is_validated)
        self.assertEqual(valid_prop.checked_conflicts, [])
        self.assertFalse(valid_prop.user_confirmed)
        self.assertFalse(valid_prop.can_apply())
        self.assertFalse(svc.apply_confirmed_proposal(valid_prop, tt, ds))
        self.assertEqual(tt.entries, entries_snap)

        # 3. Valid confirmed proposal applies cleanly and logs AI_ASSISTANT audit
        valid_prop.user_confirmed = True
        self.assertTrue(valid_prop.can_apply())
        self.assertTrue(svc.apply_confirmed_proposal(valid_prop, tt, ds))
        moved = tt.get_entry("ENT-1")
        assert moved is not None
        self.assertTrue(moved.slot_id.startswith("TUE-P"))
        self.assertEqual(tt.status, TimetableStatus.DRAFT)
        self.assertEqual(tt.audit_log[-1]["source"], "AI_ASSISTANT")
        self.assertTrue(tt.audit_log[-1]["summary"].endswith("(User Confirmed)"))

        # 4. Stale proposal (valid at request time, then tt changes before apply)
        ds2, tt2 = _build_fixture()
        stale_prop = svc.request_proposal("Move SCD to Monday 09:30", tt2, ds2)
        self.assertTrue(stale_prop.is_validated)
        self.assertEqual(stale_prop.checked_conflicts, [])

        # Mutate tt2 so ENT-2 now occupies MON-P2
        e2 = tt2.get_entry("ENT-2")
        assert e2 is not None
        tt2.update_entry("ENT-2", e2.clone_with(slot_id="MON-P2"))
        snap_before_stale_apply = copy.deepcopy(tt2.entries)

        stale_prop.user_confirmed = True
        self.assertFalse(svc.apply_confirmed_proposal(stale_prop, tt2, ds2))
        self.assertTrue(len(stale_prop.checked_conflicts) > 0)
        self.assertTrue(stale_prop.is_validated)
        self.assertEqual(tt2.entries, snap_before_stale_apply)

    def test_rule_based_move_scd_tuesday_morning(self) -> None:
        seed_path = seed_file_path()
        self.assertTrue(seed_path.exists(), f"Seed file missing at {seed_path}")
        with seed_path.open("r", encoding="utf-8") as fh:
            raw = json.load(fh)

        ds = SchoolDataset.from_dict(raw)
        timetables = {
            t["timetable_id"]: Timetable.from_dict(t)
            for t in raw.get("timetables", [])
        }
        self.assertIn("TT-FALL2026-REF", timetables)
        tt = timetables["TT-FALL2026-REF"]

        svc = AIAssistantService(provider=RuleBasedFallbackProvider())
        proposal = svc.request_proposal("Move SCD to Tuesday morning", tt, ds)

        self.assertIsNone(proposal.error)
        self.assertTrue(len(proposal.proposed_changes) >= 1)
        self.assertTrue(proposal.is_validated)
        self.assertEqual(proposal.checked_conflicts, [])

        for ch in proposal.proposed_changes:
            self.assertEqual(ch.course_code, "CSE-301")
            self.assertTrue(ch.slot_id.startswith("TUE-P"))
            slot = ds.get_slot(ch.slot_id)
            self.assertIsNotNone(slot)
            assert slot is not None
            self.assertEqual(slot.day, "Tuesday")
            self.assertLess(slot.start_minutes, 720)

        rows = proposal.diff_rows(tt, ds)
        self.assertEqual(len(rows), len(proposal.proposed_changes))
        self.assertTrue(all("Tuesday" in prop_lbl for _, _, prop_lbl in rows))

        proposal.user_confirmed = True
        self.assertTrue(svc.apply_confirmed_proposal(proposal, tt, ds))

    def test_llm_fallback_when_unconfigured_or_error(self) -> None:
        ds, tt = _build_fixture()

        # Missing API key -> falls back with required prefix
        clean_env = {
            k: v
            for k, v in os.environ.items()
            if k not in {"UITU_AI_API_KEY", "UITU_AI_PROVIDER", "UITU_AI_MODEL", "UITU_AI_ENDPOINT"}
        }
        with patch.dict(os.environ, clean_env, clear=True):
            unconfigured = LLMAPIProvider()
            self.assertIn("unconfigured", unconfigured.name.lower())
            prop = unconfigured.interpret_command("Move SCD to Tuesday morning", tt, ds)
            self.assertEqual(prop.source, "RULE_BASED")
            self.assertTrue(
                prop.rationale.startswith(
                    "(LLM unavailable – offline rule-based fallback used)"
                )
            )
            self.assertTrue(len(prop.proposed_changes) >= 1)

            # Monkeypatched _post_json raising RuntimeError -> falls back
            configured = LLMAPIProvider(api_key="fake-key", model_name="gemini-2.5-flash")
            with patch.object(
                configured, "_post_json", side_effect=RuntimeError("network down")
            ):
                err_prop = configured.interpret_command(
                    "Move SCD to Tuesday morning", tt, ds
                )
                self.assertEqual(err_prop.source, "RULE_BASED")
                self.assertTrue(
                    err_prop.rationale.startswith(
                        "(LLM unavailable – offline rule-based fallback used)"
                    )
                )
                self.assertTrue(len(err_prop.proposed_changes) >= 1)

            # Monkeypatched _post_json returning valid Gemini JSON -> succeeds with source == "LLM"
            gemini_payload = {
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {
                                    "text": json.dumps(
                                        {
                                            "rationale": "Moved SCD to Monday P2 via Gemini.",
                                            "changes": [
                                                {
                                                    "entry_id": "ENT-1",
                                                    "slot_id": "MON-P2",
                                                }
                                            ],
                                        }
                                    )
                                }
                            ]
                        }
                    }
                ]
            }
            with patch.object(configured, "_post_json", return_value=gemini_payload):
                ok_prop = configured.interpret_command(
                    "Move SCD to Monday 09:30", tt, ds
                )
                self.assertEqual(ok_prop.source, "LLM")
                self.assertEqual(ok_prop.rationale, "Moved SCD to Monday P2 via Gemini.")
                self.assertEqual(len(ok_prop.proposed_changes), 1)
                self.assertEqual(ok_prop.proposed_changes[0].slot_id, "MON-P2")

    def test_rule_based_room_instructor_and_optimize(self) -> None:
        from src.engine.scoring import section_gap_minutes

        ds, tt = _build_fixture()
        provider = RuleBasedFallbackProvider()
        svc = AIAssistantService(provider=provider)

        # Room change
        room_prop = svc.request_proposal("Change room of CSE-301 to R-302", tt, ds)
        self.assertIsNone(room_prop.error)
        self.assertEqual(len(room_prop.proposed_changes), 1)
        self.assertEqual(room_prop.proposed_changes[0].room_id, "RM-R302")
        self.assertEqual(room_prop.checked_conflicts, [])

        # Instructor change
        inst_prop = svc.request_proposal("Assign AK to CSE-301", tt, ds)
        self.assertIsNone(inst_prop.error)
        self.assertEqual(len(inst_prop.proposed_changes), 1)
        self.assertEqual(inst_prop.proposed_changes[0].instructor_id, "INST-2")
        self.assertEqual(inst_prop.checked_conflicts, [])

        # Unparseable prompt
        bad_prop = svc.request_proposal("Abc xyz unknown command", tt, ds)
        self.assertEqual(bad_prop.proposed_changes, [])
        self.assertFalse(bad_prop.is_validated)
        self.assertIsNotNone(bad_prop.error)
        assert bad_prop.error is not None
        self.assertIn("Move", bad_prop.error)

        # suggest_optimizations reduces gap minutes for SEC-BSSE-6A
        gap_before = section_gap_minutes(tt, ds, "SEC-BSSE-6A")
        self.assertGreater(gap_before, 0)
        opts = svc.request_optimizations(tt, ds)
        self.assertTrue(len(opts) >= 1)
        top_opt = opts[0]
        self.assertEqual(top_opt.checked_conflicts, [])
        self.assertIn("Reduces idle time", top_opt.rationale)
        top_opt.user_confirmed = True
        self.assertTrue(svc.apply_confirmed_proposal(top_opt, tt, ds))
        gap_after = section_gap_minutes(tt, ds, "SEC-BSSE-6A")
        self.assertLess(gap_after, gap_before)

    def test_move_with_room_without_keyword(self) -> None:
        ds, tt = _build_fixture()
        svc = AIAssistantService(provider=RuleBasedFallbackProvider())

        prop = svc.request_proposal("Move CSE-301 to R-302 on Tuesday", tt, ds)
        self.assertIsNone(prop.error)
        self.assertEqual(len(prop.proposed_changes), 1)
        ch = prop.proposed_changes[0]
        self.assertEqual(ch.course_code, "CSE-301")
        self.assertEqual(ch.room_id, "RM-R302")
        self.assertTrue(ch.slot_id.startswith("TUE-P"))
        self.assertEqual(prop.checked_conflicts, [])

        # Course title containing 'to' with both target day/time and trailing room
        ds.upsert_course(
            Course(
                course_code="CSE-101",
                title="Introduction to Computing",
                dept_code="CS",
                assigned_instructor_id="INST-1",
                section_id="SEC-BSSE-6A",
            )
        )
        ds.upsert_course(
            Course(
                course_code="CSE-205",
                title="Introduction to Databases",
                dept_code="CS",
                assigned_instructor_id="INST-2",
                section_id="SEC-BSSE-6A",
            )
        )
        tt_title = Timetable(
            timetable_id="TT-TITLE",
            term_name="Fall 2026",
            status=TimetableStatus.VALID,
            entries=[
                ScheduleEntry("ENT-C1", "CSE-101", "INST-1", "RM-R202", "MON-P1"),
                ScheduleEntry("ENT-C2", "CSE-205", "INST-2", "RM-R202", "MON-P3"),
            ],
        )
        prop2 = svc.request_proposal(
            "Move Introduction to Databases to Tuesday morning in R-302", tt_title, ds
        )
        self.assertIsNone(prop2.error)
        self.assertEqual(len(prop2.proposed_changes), 1)
        self.assertEqual(prop2.proposed_changes[0].course_code, "CSE-205")
        self.assertEqual(prop2.proposed_changes[0].room_id, "RM-R302")
        self.assertTrue(prop2.proposed_changes[0].slot_id.startswith("TUE-P"))

    def test_optimize_preserves_soft_score_over_block_split(self) -> None:
        from src.engine.scoring import section_gap_minutes, soft_score

        ds, _ = _build_fixture()
        # Consecutive CSE-301 block (ENT-1 @ P1 [locked], ENT-2 @ P2) + CSE-302 (ENT-3 @ P4)
        tt = Timetable(
            timetable_id="TT-OPT",
            term_name="Fall 2026",
            status=TimetableStatus.VALID,
            entries=[
                ScheduleEntry("ENT-1", "CSE-301", "INST-1", "RM-R202", "MON-P1", is_locked=True),
                ScheduleEntry("ENT-2", "CSE-301", "INST-1", "RM-R202", "MON-P2"),
                ScheduleEntry("ENT-3", "CSE-302", "INST-2", "RM-R202", "MON-P4"),
            ],
        )
        score_before = soft_score(tt, ds)
        gap_before = section_gap_minutes(tt, ds, "SEC-BSSE-6A")

        svc = AIAssistantService(provider=RuleBasedFallbackProvider())
        opts = svc.request_optimizations(tt, ds)
        self.assertTrue(len(opts) >= 1)
        top = opts[0]
        # Must pick moving ENT-3 -> MON-P3 (+8 score delta) instead of ENT-2 -> MON-P3 (-7 score delta)
        self.assertEqual(top.proposed_changes[0].entry_id, "ENT-3")
        self.assertEqual(top.proposed_changes[0].slot_id, "MON-P3")

        top.user_confirmed = True
        self.assertTrue(svc.apply_confirmed_proposal(top, tt, ds))
        self.assertGreater(soft_score(tt, ds), score_before)
        self.assertLess(section_gap_minutes(tt, ds, "SEC-BSSE-6A"), gap_before)

    def test_llm_prompt_includes_instructor_availability(self) -> None:
        ds, tt = _build_fixture()
        provider = LLMAPIProvider(api_key="fake-key")
        prompt_text = provider._build_prompt("Move SCD to Tuesday", tt, ds)
        self.assertIn("availability=[Mon 08:30-05:25, Tue 08:30-05:25]", prompt_text)
        self.assertIn("UIT University Smart Timetable Assistant", prompt_text)

    def test_conversational_to_structured_formatting(self) -> None:
        ds, tt = _build_fixture()
        svc = AIAssistantService(provider=RuleBasedFallbackProvider())

        # Polite conversational move with greeting & question mark
        p1 = svc.request_proposal(
            "Hey, could you please move the SCD lecture to Tuesday morning?", tt, ds
        )
        self.assertIsNone(p1.error)
        self.assertTrue(p1.is_validated)
        self.assertEqual(p1.checked_conflicts, [])
        self.assertIn("Move CSE-301 to Tuesday", p1.structured_command)
        self.assertTrue(p1.proposed_changes[0].slot_id.startswith("TUE-P"))

        # Conversational room synonym ("use room ... for ...")
        p2 = svc.request_proposal("Please use room R-302 for CSE-301.", tt, ds)
        self.assertIsNone(p2.error)
        self.assertEqual(p2.proposed_changes[0].room_id, "RM-R302")
        self.assertIn("Change room of CSE-301 to R-302", p2.structured_command)

        # Conversational instructor synonym ("make ... teach ...")
        p3 = svc.request_proposal("Can you make AK teach CSE-301 please?", tt, ds)
        self.assertIsNone(p3.error)
        self.assertEqual(p3.proposed_changes[0].instructor_id, "INST-2")
        self.assertIn("Assign Ayesha Khan (AK.) to CSE-301", p3.structured_command)

    def test_uit_persona_and_schedule_query(self) -> None:
        ds, tt = _build_fixture()
        svc = AIAssistantService(provider=RuleBasedFallbackProvider())

        persona = svc.request_proposal("Who are you?", tt, ds)
        self.assertIsNone(persona.error)
        self.assertTrue(persona.is_advisory)
        self.assertFalse(persona.can_apply())
        self.assertIn("UIT University Smart Timetable Assistant", persona.rationale)

        query = svc.request_proposal("When is CSE-301 scheduled?", tt, ds)
        self.assertIsNone(query.error)
        self.assertTrue(query.is_advisory)
        self.assertIn("Monday", query.rationale)
        self.assertIn("R-202", query.rationale)

    def test_ai_conflict_resolution_on_demo_timetable(self) -> None:
        from src.engine.validator import ConflictValidator

        seed_path = seed_file_path()
        with seed_path.open("r", encoding="utf-8") as fh:
            raw = json.load(fh)
        ds = SchoolDataset.from_dict(raw)
        timetables = {
            t["timetable_id"]: Timetable.from_dict(t)
            for t in raw.get("timetables", [])
        }
        demo_tt = timetables["TT-DEMO-CONFLICT"]
        validator = ConflictValidator()
        conflicts_before = validator.validate_timetable(demo_tt, ds)
        self.assertGreater(len(conflicts_before), 0)

        svc = AIAssistantService(provider=RuleBasedFallbackProvider(), validator=validator)
        fix_prop = svc.request_proposal("Can you please fix all conflicts?", demo_tt, ds)
        self.assertIsNone(fix_prop.error)
        self.assertTrue(fix_prop.is_validated)
        self.assertEqual(fix_prop.checked_conflicts, [])
        self.assertTrue(len(fix_prop.proposed_changes) >= 1)

        fix_prop.user_confirmed = True
        self.assertTrue(svc.apply_confirmed_proposal(fix_prop, demo_tt, ds))
        conflicts_after = validator.validate_timetable(demo_tt, ds)
        self.assertEqual(conflicts_after, [])

    def test_free_llm_provider_presets_and_error_classification(self) -> None:
        import io
        import urllib.error
        from src.ai.providers import classify_llm_exception

        ds, tt = _build_fixture()
        clean_env = {
            k: v
            for k, v in os.environ.items()
            if k not in {"UITU_AI_API_KEY", "UITU_AI_PROVIDER", "UITU_AI_MODEL", "UITU_AI_ENDPOINT"}
        }
        with patch.dict(os.environ, clean_env, clear=True):
            # Auto-detect Groq from gsk_ key prefix
            groq = LLMAPIProvider(api_key="gsk_test_free_key")
            self.assertEqual(groq.provider_kind, "groq")
            self.assertTrue(groq.is_configured)
            self.assertEqual(groq.model_name, "llama-3.3-70b-versatile")

            captured: dict[str, object] = {}

            def _fake_post(url, payload, headers):
                captured["url"] = url
                captured["headers"] = headers
                return {
                    "choices": [
                        {
                            "message": {
                                "content": json.dumps(
                                    {
                                        "structured_command": "Move CSE-301 to Monday 09:30",
                                        "rationale": "Moved via Groq free tier.",
                                        "is_advisory": False,
                                        "changes": [{"entry_id": "ENT-1", "slot_id": "MON-P2"}],
                                    }
                                )
                            }
                        }
                    ]
                }

            with patch.object(groq, "_post_json", side_effect=_fake_post):
                prop = groq.interpret_command("Move SCD to Monday 09:30", tt, ds)
                self.assertEqual(prop.source, "LLM")
                self.assertIn("api.groq.com/openai/v1/chat/completions", str(captured["url"]))
                self.assertEqual(prop.proposed_changes[0].slot_id, "MON-P2")

            # Classify HTTP 429 rate-limit error & verify graceful fallback
            err_429 = urllib.error.HTTPError(
                url="https://api.groq.com/openai/v1/chat/completions",
                code=429,
                msg="Too Many Requests",
                hdrs=None,
                fp=io.BytesIO(b'{"error": {"message": "Rate limit reached"}}'),
            )
            msg_429 = classify_llm_exception(err_429, "groq")
            self.assertIn("429", msg_429)
            self.assertIn("rate limit", msg_429.lower())

            with patch.object(groq, "_post_json", side_effect=err_429):
                fb = groq.interpret_command("Move SCD to Tuesday morning", tt, ds)
                self.assertEqual(fb.source, "RULE_BASED")
                self.assertTrue(
                    fb.rationale.startswith(
                        "(LLM unavailable – offline rule-based fallback used)"
                    )
                )
                self.assertIsNotNone(groq.last_error)

    def test_manual_lock_add_and_remove_entry(self) -> None:
        from src.engine.edit_service import TimetableEditService

        ds, tt = _build_fixture()
        svc = TimetableEditService()

        # Lock existing entry
        lock_res = svc.apply_manual_edit(tt, "ENT-1", ds, is_locked=True)
        self.assertTrue(lock_res.success)
        e1 = tt.get_entry("ENT-1")
        assert e1 is not None
        self.assertTrue(e1.is_locked)

        # Reject conflicting manual add
        bad_new = ScheduleEntry("ENT-3", "CSE-301", "INST-1", "RM-R202", "MON-P1")
        bad_res = svc.apply_manual_add(tt, bad_new, ds)
        self.assertFalse(bad_res.success)
        self.assertIsNone(tt.get_entry("ENT-3"))

        # Accept valid manual add, then remove it
        good_new = ScheduleEntry("ENT-3", "CSE-301", "INST-1", "RM-R202", "TUE-P1")
        good_res = svc.apply_manual_add(tt, good_new, ds)
        self.assertTrue(good_res.success)
        self.assertIsNotNone(tt.get_entry("ENT-3"))
        self.assertEqual(tt.audit_log[-1]["action"], "ADD_ENTRY")

        rem_res = svc.apply_manual_remove(tt, "ENT-3")
        self.assertTrue(rem_res.success)
        self.assertIsNone(tt.get_entry("ENT-3"))
        self.assertEqual(tt.audit_log[-1]["action"], "REMOVE_ENTRY")


if __name__ == "__main__":
    unittest.main()
