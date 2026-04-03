from __future__ import annotations

from collections.abc import Iterable
import re
import time

from sqlalchemy.orm import Session

from app.schemas.response import DiseaseResult
from app.services.chat_session_service import chat_session_service
from app.services.gemini_service import chuyen_gia
from app.services.knowledge_base_service import knowledge_base_service
from app.utils.data_utils import PLACEHOLDER_TREATMENTS, canonicalize_class_label, normalize_label
from app.utils.observability import estimate_history_tokens, estimate_text_tokens


class ChatbotService:
    CACHE_TTL_SECONDS = 300
    CACHE_MAX_ITEMS = 256
    GENERIC_ENTITY_TOKENS = {
        "benh",
        "cay",
        "la",
        "dom",
        "vet",
        "vang",
        "xanh",
        "nau",
        "kho",
        "thoi",
        "heo",
        "xoan",
        "trong",
    }
    REASONING_DETAIL_KEYWORDS = {
        "symptom": (
            "dom",
            "vang",
            "xoan",
            "chay",
            "moc",
            "thoi",
            "heo",
            "run",
            "kho",
            "quan",
            "sam",
            "den",
            "trang",
            "loang",
        ),
        "location": ("la_non", "la_gia", "mat_tren", "mat_duoi", "than", "qua", "re", "canh"),
        "time": ("ngay", "tuan", "sau", "truoc", "lien_tuc", "lan", "hom"),
        "environment": ("mua", "am", "nong", "mat", "uong", "nha_kinh", "ngoai_troi", "dat"),
        "treatment_history": ("da_phun", "phun", "thuoc", "hoat_chat", "mancozeb", "metalaxyl", "dong", "2_lan", "3_lan"),
    }
    REASONING_INTENT_PHRASES = (
        "nen_kiem_tra",
        "buoc_tiep",
        "phan_biet",
        "vi_sao",
        "uu_tien",
        "khong_giam",
        "van_lan",
        "van_lan_rong",
        "van_lan_nhanh",
        "xu_ly_theo_huong_nao",
    )
    FOCUS_KEYWORDS = {
        "dosage": ("lieu", "pha", "nong_do", "bao_nhieu", "ml", "gam", "gram", "lit"),
        "treatment": (
            "thuoc",
            "phun",
            "tri",
            "dieu_tri",
            "xu_ly",
            "hoat_chat",
            "dac_tri",
            "khac_phuc",
        ),
        "symptom": ("trieu_chung", "dau_hieu", "bieu_hien", "mo_ta", "nhin", "vet", "dom"),
        "cause": ("nguyen_nhan", "vi_sao", "do_dau", "tai_sao"),
        "prevention": ("phong", "phong_ngua", "ngan", "ngan_ngua", "phong_benh"),
        "comparison": ("phan_biet", "khac_nhau", "so_sanh", "khac_o_diem_nao", "khac_giua"),
        "confirmation": ("bi_benh_gi", "benh_gi_vay", "la_benh_gi", "co_phai", "co_dung_la", "dung_la", "chan_doan", "nhan_dien"),
    }
    OUT_OF_SCOPE_KEYWORDS = {
        "anime",
        "manga",
        "phim",
        "movie",
        "netflix",
        "idol",
        "ca_si",
        "dien_vien",
        "game",
        "pubg",
        "lien_quan",
        "fifa",
        "bitcoin",
        "crypto",
        "chung_khoan",
        "forex",
        "code",
        "lap_trinh",
        "python",
        "javascript",
        "html",
        "css",
        "sql",
        "api",
        "website",
        "app_mobile",
        "dien_thoai",
        "tinh_yeu",
        "tinh_cam",
        "tu_van_tinh_cam",
        "hen_ho",
        "crush",
        "tu_vi",
        "tarot",
        "phong_thuy",
        "bong_da",
        "the_thao",
        "thoi_tiet",
        "thoi_tiet_hom_nay",
        "dao_ham",
        "bai_toan",
        "toan",
    }
    AGRI_CROP_KEYWORDS = {
        "ca_phe",
        "ca_chua",
        "khoai_tay",
        "cam",
        "dua_hau",
        "dua_leo",
        "dua",
        "ot",
        "lua",
        "ngo",
        "tieu",
        "xoai",
        "buoi",
        "chanh",
        "quyt",
        "rau",
        "cay_an_qua",
        "cay_trong",
        "vuon",
        "ruong",
        "nha_kinh",
    }
    AMBIGUOUS_CROP_KEYWORDS = {
        "cam",
        "dua",
        "ot",
        "ngo",
        "tieu",
    }
    AGRI_DOMAIN_KEYWORDS = {
        "nong_nghiep",
        "canh_tac",
        "bon_phan",
        "phan",
        "tuoi",
        "dat",
        "gia_the",
        "giong",
        "xuong_giong",
        "gieo",
        "trong",
        "thoat_nuoc",
        "ra_hoa",
        "dau_qua",
        "sau_benh",
        "nang_suat",
        "thu_hoach",
        "co_dai",
        "phun",
        "thuoc",
        "re",
        "la",
        "than",
        "qua",
    }
    GENERAL_AGRI_KEYWORDS = {
        "dam",
        "lan",
        "kali",
        "canxi",
        "magie",
        "vi_luong",
        "huu_co",
        "npk",
        "ph",
        "ec",
        "ung",
        "ngop",
        "man",
        "phen",
        "thieu_dinh_duong",
        "coi_coc",
        "heo",
        "vang_la",
        "nong_do",
        "mat_do",
        "khoang_cach",
        "cat_tia",
        "che_phu",
        "che_bong",
        "moi_truong",
        "do_am",
        "tuoi_nho_giot",
        "tuoi_phun",
        "troi_nang",
        "mua_keo_dai",
        "thoat_nuoc",
        "re_thoi",
        "nghet_re",
        "nuoc",
        "re",
        "cham_lon",
        "ra_hoa",
        "rut_la",
    }
    AGRI_SOFT_CONTEXT_KEYWORDS = {
        "cay",
        "cay_trong",
        "la",
        "re",
        "than",
        "qua",
        "hoa",
        "dot",
        "choi",
        "mam",
        "vuon",
        "ruong",
        "nha_kinh",
        "dat",
        "gia_the",
        "phan",
        "bon",
        "tuoi",
        "phun",
        "gieo",
        "trong",
        "cat_tia",
        "thoat_nuoc",
        "do_am",
        "nang",
        "mua",
        "sau",
        "benh",
        "trieu_chung",
        "vang",
        "heo",
        "dom",
        "moc",
        "thoi",
        "xoan",
        "chay",
        "nang_suat",
        "thu_hoach",
        "sinh_truong",
    }
    AGRI_DECISION_PHRASES = (
        "nen_kiem_tra",
        "nen_lam_gi",
        "nen_xu_ly",
        "xu_ly_sao",
        "kiem_tra_gi_truoc",
        "uu_tien_gi_truoc",
        "nghi_theo_huong_nao",
        "co_the_la_do_dau",
        "nen_xem",
        "nen_ra_lai",
        "huong_xu_ly",
    )
    GENERIC_CROP_PLACEHOLDER_TOKENS = {
        "cay",
        "trong",
        "vuon",
        "ruong",
        "la",
        "re",
        "than",
        "qua",
        "hoa",
        "benh",
        "sau",
        "nong_nghiep",
        "toi",
        "ban",
        "anh",
        "chi",
        "em",
        "ho",
        "no",
        "minh",
        "ta",
    }
    PLANT_OVERVIEW_INTENT_PHRASES = (
        "benh_hay_gap",
        "benh_thuong_gap",
        "sau_benh_hay_gap",
        "sau_benh_thuong_gap",
        "benh_pho_bien",
        "sau_benh_pho_bien",
        "de_mac_benh",
        "hay_bi_benh",
        "thuong_bi_benh",
        "co_nhung_benh_nao",
        "co_nhung_sau_benh_nao",
        "thuong_gap_nhung_benh_nao",
        "thuong_gap_sau_benh_nao",
        "hay_gap_nhung_benh_nao",
        "hay_gap_sau_benh_nao",
        "van_de_hay_gap",
    )
    PLANT_OVERVIEW_LISTING_TOKENS = {
        "cac",
        "nhung",
        "thuong",
        "hay",
        "pho_bien",
        "nao",
        "de_mac",
        "benh",
        "sau_benh",
        "van_de",
    }
    DIRECT_KB_FOCUSES = {"overview", "treatment", "dosage", "symptom", "confirmation"}

    def __init__(self) -> None:
        self._response_cache: dict[str, dict] = {}

    def answer_message(
        self,
        db: Session,
        *,
        message: str,
        session_id: str | None,
        user_id: int | None,
        history=None,
    ) -> dict:
        session = chat_session_service.get_or_create_session(
            db,
            session_id=session_id,
            user_id=user_id,
        )
        user_message = chat_session_service.add_message(
            db,
            session=session,
            role="user",
            content=message,
        )

        focus = self._detect_focus(message)
        search_limit = 8 if focus == "comparison" or self._looks_like_plant_overview_request(message) else 2
        matches = knowledge_base_service.search_entries(db, message, limit=search_limit)
        if focus == "comparison":
            matches = self._select_comparison_matches(message, matches)
        plant_overview_matches = self._select_plant_overview_matches(message, matches)
        if plant_overview_matches:
            plant_name = getattr(plant_overview_matches[0], "plant_name", "") or ""
            broader_plant_matches = knowledge_base_service.list_entries_for_plant(
                db,
                plant_name,
                limit=5,
            )
            if broader_plant_matches:
                plant_overview_matches = broader_plant_matches
        best_match = matches[0] if matches else None
        route_meta = self._classify_route(
            message=message,
            focus=focus,
            best_match=best_match,
            matches=matches,
            plant_overview_matches=plant_overview_matches,
        )
        sources = [
            {
                "label": entry.label,
                "display_name": entry.display_name,
                "source": entry.source,
                "grounded": knowledge_base_service.has_grounded_content(entry),
            }
            for entry in matches
        ]
        chat_session_service.set_session_evidence(db, session, sources)
        chat_session_service.update_message_metadata(
            db,
            message=user_message,
            metadata={
                "focus": focus,
                "route": route_meta,
            },
        )

        cache_key = self._build_cache_key(message, route_meta)
        cached_payload = self._get_cached_response(cache_key, route_meta)
        if cached_payload is not None:
            answer = cached_payload["message"]
            route_meta = {**route_meta, "cache_hit": True}
        elif route_meta["route"] == "reject":
            answer = self._build_reject_answer()
        elif route_meta["route"] == "clarify":
            answer = self._build_clarification_answer(focus)
        elif route_meta["route"] == "kb" and best_match is not None:
            answer = self._render_direct_grounded_answer(best_match, focus)
        elif route_meta["route"] == "kb_plant_overview":
            answer = self._render_plant_overview_answer(message, plant_overview_matches or matches)
        elif route_meta["route"] == "kb_comparison":
            answer = self._render_comparison_answer(matches)
        elif route_meta["route"] == "general_agri":
            answer = self._answer_general_agri(
                db=db,
                message=message,
                focus=focus,
                session=session,
                history=history,
                route_meta=route_meta,
            )
        else:
            grounding_context = self._build_grounding_context(matches) or None
            history_payload = chat_session_service.build_history_payload(db, session)
            if history and not history_payload:
                history_payload = history
            generation_result = chuyen_gia.tro_chuyen_co_ngu_canh(
                message,
                lich_su=history_payload,
                grounding_context=grounding_context,
                response_directive=self._build_response_directive(focus),
                return_metadata=True,
            )
            answer = generation_result["text"]
            route_meta["generation"] = generation_result.get("usage")
            route_meta["signals"]["history_tokens_estimate"] = estimate_history_tokens(history_payload)
            route_meta["signals"]["question_tokens_estimate"] = estimate_text_tokens(message)
        answer = self._normalize_answer(answer)
        self._store_cached_response(
            cache_key,
            route_meta,
            {
                "message": answer,
            },
        )

        chat_session_service.add_message(
            db,
            session=session,
            role="assistant",
            content=answer,
            metadata={
                "focus": focus,
                "route": route_meta,
                "sources": sources,
            },
        )
        return {
            "message": answer,
            "session_id": session.id,
            "sources": sources,
            "route": route_meta,
        }

    def _classify_route(
        self,
        *,
        message: str,
        focus: str,
        best_match,
        matches: list | None = None,
        plant_overview_matches: list | None = None,
    ) -> dict:
        normalized_message = normalize_label(message)
        message_tokens = set(normalized_message.split("_"))
        context_signals = self._collect_context_signals(
            message,
            normalized_message,
            message_tokens,
        )
        scope_signals = self._collect_scope_signals(
            normalized_message=normalized_message,
            message_tokens=message_tokens,
            best_match=best_match,
            focus=focus,
            context_signals=context_signals,
        )
        has_match = best_match is not None
        grounded_match = bool(best_match and knowledge_base_service.has_grounded_content(best_match))
        specific_entity_signal = bool(best_match and self._has_specific_entity_signal(message, best_match))
        rich_context_signal = bool(best_match and self._has_rich_reasoning_context(message, best_match))
        comparison_match_count = self._count_explicit_match_mentions(message, matches or [])
        plant_overview_signal = self._should_answer_with_plant_overview(
            message=message,
            focus=focus,
            matches=plant_overview_matches or [],
            specific_entity_signal=specific_entity_signal,
            rich_context_signal=rich_context_signal,
        )

        if scope_signals["out_of_scope"]:
            route = "reject"
            reason = "outside_agriculture_scope"
        elif plant_overview_signal:
            route = "kb_plant_overview"
            reason = "broad_plant_level_kb_request"
        elif focus == "comparison" and comparison_match_count >= 2:
            route = "kb_comparison"
            reason = "explicit_comparison_request_with_multiple_matches"
        elif grounded_match and specific_entity_signal and focus in self.DIRECT_KB_FOCUSES:
            route = "kb"
            reason = "specific_grounded_match"
        elif (
            focus in {"comparison", "confirmation"}
            and comparison_match_count < (2 if focus == "comparison" else 1)
            and not rich_context_signal
            and not scope_signals["general_agri_signal"]
        ):
            route = "clarify"
            reason = "missing_explicit_entities_for_requested_check"
        elif self._looks_like_plant_overview_request(message) and not (plant_overview_matches or []):
            route = "general_agri"
            reason = "broad_plant_request_without_internal_match"
        elif not has_match and not scope_signals["general_agri_signal"] and not rich_context_signal:
            route = "clarify"
            reason = "insufficient_specificity_without_match"
        elif scope_signals["general_agri_signal"] and (
            not has_match
            or not scope_signals["matched_crop_signal"]
            or not scope_signals["disease_reasoning_case"]
        ):
            route = "general_agri"
            reason = "agriculture_question_beyond_internal_kb"
        elif has_match and not specific_entity_signal and not rich_context_signal:
            route = "clarify"
            reason = "match_too_weak_for_direct_answer"
        else:
            route = "gemini"
            if has_match and rich_context_signal:
                reason = "rich_context_requires_reasoning"
            elif has_match and not grounded_match:
                reason = "match_found_but_grounding_weak"
            else:
                reason = "general_reasoning_or_no_strong_match"

        return {
            "route": route,
            "reason": reason,
            "focus": focus,
            "cache_hit": False,
            "cacheable": route in {"kb", "kb_plant_overview", "clarify", "kb_comparison", "reject"},
            "top_match_label": getattr(best_match, "label", None),
            "top_match_name": getattr(best_match, "display_name", None),
            "signals": {
                "has_match": has_match,
                "grounded_match": grounded_match,
                "specific_entity_signal": specific_entity_signal,
                "rich_context_signal": rich_context_signal,
                "comparison_match_count": comparison_match_count,
                "plant_overview_signal": plant_overview_signal,
                **context_signals,
                **scope_signals,
            },
        }

    def _collect_scope_signals(
        self,
        *,
        normalized_message: str,
        message_tokens: set[str],
        best_match,
        focus: str,
        context_signals: dict[str, bool],
    ) -> dict[str, bool]:
        matched_crop_signal = False
        if best_match is not None:
            plant_phrase, _ = self._extract_entry_phrases(best_match)
            matched_crop_signal = bool(
                plant_phrase
                and (len(plant_phrase) >= 4 or "_" in plant_phrase)
                and plant_phrase in normalized_message
            )

        soft_agri_keyword_count = self._count_keyword_hits(
            normalized_message,
            message_tokens,
            self.AGRI_SOFT_CONTEXT_KEYWORDS,
        )
        agri_decision_phrase_signal = any(
            phrase in normalized_message for phrase in self.AGRI_DECISION_PHRASES
        )
        open_crop_reference_signal = self._has_open_crop_reference(normalized_message)

        crop_keyword_signal = self._has_crop_keyword_signal(normalized_message, message_tokens)
        agri_domain_signal = any(
            keyword in normalized_message if "_" in keyword else keyword in message_tokens
            for keyword in self.AGRI_DOMAIN_KEYWORDS
        )
        general_agri_keyword_signal = any(
            keyword in normalized_message if "_" in keyword else keyword in message_tokens
            for keyword in self.GENERAL_AGRI_KEYWORDS
        )
        out_of_scope_keyword_signal = any(
            keyword in normalized_message if "_" in keyword else keyword in message_tokens
            for keyword in self.OUT_OF_SCOPE_KEYWORDS
        )
        out_of_scope_keyword_count = self._count_keyword_hits(
            normalized_message,
            message_tokens,
            self.OUT_OF_SCOPE_KEYWORDS,
        )

        agri_relevance_score = (
            (3 if matched_crop_signal else 0)
            + (2 if crop_keyword_signal else 0)
            + (2 if agri_domain_signal else 0)
            + (2 if general_agri_keyword_signal else 0)
            + min(soft_agri_keyword_count, 4)
            + (1 if agri_decision_phrase_signal else 0)
            + (1 if open_crop_reference_signal else 0)
        )

        agriculture_context = (
            agri_relevance_score >= 3
            or crop_keyword_signal
            or agri_domain_signal
            or matched_crop_signal
        )
        general_agri_signal = (
            agriculture_context
            and (
                general_agri_keyword_signal
                or crop_keyword_signal
                or open_crop_reference_signal
                or (agri_decision_phrase_signal and soft_agri_keyword_count >= 3)
                or agri_relevance_score >= 7
            )
            and focus != "confirmation"
        )
        disease_surface_signal = (
            "dom" in message_tokens
            or "moc" in message_tokens
            or "thoi" in message_tokens
            or "vang" in message_tokens
            or "xoan" in message_tokens
            or "nam" in message_tokens
            or "virus" in message_tokens
            or "vi_khuan" in normalized_message
            or "quang" in message_tokens
            or "sam" in message_tokens
            or "trang" in message_tokens
        )
        disease_reasoning_case = (
            (matched_crop_signal or open_crop_reference_signal)
            and focus != "comparison"
            and disease_surface_signal
            and (
                context_signals["treatment_history"]
                or context_signals["environment"]
                or context_signals["location"]
            )
        )
        out_of_scope = (
            out_of_scope_keyword_signal
            and out_of_scope_keyword_count >= 1
            and not matched_crop_signal
            and not crop_keyword_signal
            and not general_agri_keyword_signal
            and not agri_domain_signal
            and not (open_crop_reference_signal and soft_agri_keyword_count >= 3)
        )

        return {
            "matched_crop_signal": matched_crop_signal,
            "crop_keyword_signal": crop_keyword_signal,
            "agri_domain_signal": agri_domain_signal,
            "general_agri_keyword_signal": general_agri_keyword_signal,
            "soft_agri_keyword_count": soft_agri_keyword_count,
            "agri_decision_phrase_signal": agri_decision_phrase_signal,
            "open_crop_reference_signal": open_crop_reference_signal,
            "agri_relevance_score": agri_relevance_score,
            "out_of_scope_keyword_count": out_of_scope_keyword_count,
            "general_agri_signal": general_agri_signal,
            "disease_surface_signal": disease_surface_signal,
            "disease_reasoning_case": disease_reasoning_case,
            "out_of_scope": out_of_scope,
        }

    def _count_keyword_hits(
        self,
        normalized_message: str,
        message_tokens: set[str],
        keywords: set[str],
    ) -> int:
        return sum(
            1
            for keyword in keywords
            if ((keyword in normalized_message) if "_" in keyword else (keyword in message_tokens))
        )

    def _has_crop_keyword_signal(self, normalized_message: str, message_tokens: set[str]) -> bool:
        tokens = [token for token in normalized_message.split("_") if token]
        for keyword in self.AGRI_CROP_KEYWORDS:
            if "_" in keyword:
                if keyword in normalized_message:
                    return True
                continue

            for index, token in enumerate(tokens):
                if token != keyword:
                    continue
                if keyword not in self.AMBIGUOUS_CROP_KEYWORDS:
                    return True
                previous_token = tokens[index - 1] if index > 0 else ""
                next_token = tokens[index + 1] if index + 1 < len(tokens) else ""
                if index == 0:
                    return True
                if previous_token in {"cay", "vuon", "ruong", "giong"}:
                    return True
                if next_token in {"vang", "benh", "bi", "thoi", "xoan", "dom", "moc", "la", "re", "than", "qua"}:
                    return True
        return False

    def _has_open_crop_reference(self, normalized_message: str) -> bool:
        tokens = [token for token in normalized_message.split("_") if token]
        for index, token in enumerate(tokens[:-1]):
            if token not in {"cay", "vuon", "ruong", "giong"}:
                continue
            next_token = tokens[index + 1]
            if len(next_token) < 2:
                continue
            if next_token in self.GENERIC_CROP_PLACEHOLDER_TOKENS:
                continue
            return True
        if len(tokens) >= 3:
            first_tokens = tokens[:2]
            followup_tokens = set(tokens[2:6])
            if followup_tokens & {
                "moi",
                "bi",
                "dang",
                "trong",
                "vang",
                "heo",
                "dom",
                "moc",
                "thoi",
                "la",
                "re",
                "than",
                "qua",
                "mua",
                "tuoi",
                "phan",
                "phun",
                "dat",
            }:
                if first_tokens[1] not in self.GENERIC_CROP_PLACEHOLDER_TOKENS and len(first_tokens[1]) >= 2:
                    return True
        return False

    def _build_cache_key(self, message: str, route_meta: dict) -> str:
        return "|".join(
            [
                normalize_label(message),
                route_meta.get("focus") or "overview",
                route_meta.get("route") or "unknown",
                route_meta.get("top_match_label") or "no_match",
            ]
        )

    def _get_cached_response(self, cache_key: str, route_meta: dict) -> dict | None:
        if not route_meta.get("cacheable"):
            return None

        cached = self._response_cache.get(cache_key)
        if not cached:
            return None

        if cached["expires_at"] < time.time():
            self._response_cache.pop(cache_key, None)
            return None
        return cached["payload"]

    def _store_cached_response(self, cache_key: str, route_meta: dict, payload: dict) -> None:
        if not route_meta.get("cacheable"):
            return

        self._response_cache[cache_key] = {
            "expires_at": time.time() + self.CACHE_TTL_SECONDS,
            "payload": payload,
        }
        self._prune_cache()

    def _prune_cache(self) -> None:
        expired_keys = [
            key
            for key, value in self._response_cache.items()
            if value["expires_at"] < time.time()
        ]
        for key in expired_keys:
            self._response_cache.pop(key, None)

        if len(self._response_cache) <= self.CACHE_MAX_ITEMS:
            return

        oldest_keys = sorted(
            self._response_cache.items(),
            key=lambda item: item[1]["expires_at"],
        )[: len(self._response_cache) - self.CACHE_MAX_ITEMS]
        for key, _ in oldest_keys:
            self._response_cache.pop(key, None)

    def _detect_focus(self, message: str) -> str:
        normalized = normalize_label(message)
        if not normalized or normalized == "unknown":
            return "overview"

        tokens = set(normalized.split("_"))
        for focus in ("comparison", "confirmation", "dosage", "treatment", "symptom", "cause", "prevention"):
            keywords = self.FOCUS_KEYWORDS[focus]
            if any(
                keyword in normalized if "_" in keyword else keyword in tokens
                for keyword in keywords
            ):
                return focus
        return "overview"

    def _should_request_clarification(self, message: str, entry) -> bool:
        if self._looks_like_plant_overview_request(message):
            return False
        if self._has_specific_entity_signal(message, entry):
            return False
        return not self._has_rich_reasoning_context(message, entry)

    def _should_answer_directly(self, message: str, entry, focus: str) -> bool:
        if not knowledge_base_service.has_grounded_content(entry):
            return False
        if not self._has_specific_entity_signal(message, entry):
            return False
        return focus in {"overview", "treatment", "dosage", "symptom", "confirmation"}

    def _has_specific_entity_signal(self, message: str, entry) -> bool:
        normalized_message = normalize_label(message)
        label = canonicalize_class_label(getattr(entry, "label", "") or "")
        display_name = normalize_label(getattr(entry, "display_name", "") or "")
        if label and label in normalized_message:
            return True
        if display_name and display_name in normalized_message:
            return True

        plant_phrase, disease_phrase = self._extract_entry_phrases(entry)
        has_plant_phrase = bool(plant_phrase and plant_phrase in normalized_message)
        has_disease_phrase = bool(disease_phrase and disease_phrase in normalized_message)
        if has_plant_phrase and has_disease_phrase:
            return True
        if has_disease_phrase and len(disease_phrase.split("_")) >= 2:
            return True
        return False

    def _extract_entry_phrases(self, entry) -> tuple[str | None, str | None]:
        label = canonicalize_class_label(getattr(entry, "label", "") or "")
        plant_phrase = normalize_label(getattr(entry, "plant_name", "") or "") or None
        raw_disease_name = (getattr(entry, "disease_name", "") or "").split("(", 1)[0].strip()
        disease_phrase = normalize_label(raw_disease_name) or None

        if "__" in label:
            plant_label, disease_label = label.split("__", 1)
            if not plant_phrase:
                plant_phrase = plant_label
            elif plant_label in plant_phrase:
                plant_phrase = plant_label
            if not disease_phrase:
                disease_phrase = disease_label
            elif disease_label in disease_phrase:
                disease_phrase = disease_label

        return plant_phrase, disease_phrase

    def _entity_tokens(self, normalized_text: str) -> set[str]:
        return {
            token
            for token in normalized_text.split("_")
            if len(token) > 1 and token not in self.GENERIC_ENTITY_TOKENS
        }

    def _has_rich_reasoning_context(self, message: str, entry) -> bool:
        normalized_message = normalize_label(message)
        message_tokens = set(normalized_message.split("_"))
        if not message_tokens:
            return False

        plant_tokens = self._entity_tokens(
            normalize_label(getattr(entry, "plant_name", "") or "")
        )
        has_plant_signal = bool(message_tokens & plant_tokens) if plant_tokens else False

        context_signals = self._collect_context_signals(message, normalized_message, message_tokens)
        detail_hits = sum(1 for _, present in context_signals.items() if present)
        has_reasoning_shape = context_signals["reasoning_intent"] or context_signals["long_context"]

        return has_plant_signal and detail_hits >= 3 and has_reasoning_shape

    def _collect_context_signals(
        self,
        raw_message: str,
        normalized_message: str,
        message_tokens: set[str],
    ) -> dict[str, bool]:
        signals: dict[str, bool] = {}
        for name, keywords in self.REASONING_DETAIL_KEYWORDS.items():
            signals[name] = any(
                keyword in normalized_message if "_" in keyword else keyword in message_tokens
                for keyword in keywords
            )

        signals["has_digit"] = bool(re.search(r"\d", raw_message))
        signals["long_context"] = len(message_tokens) >= 14
        signals["reasoning_intent"] = any(
            phrase in normalized_message for phrase in self.REASONING_INTENT_PHRASES
        )
        return signals

    def _build_grounding_context(self, matches: Iterable) -> str:
        sections: list[str] = []
        for index, entry in enumerate(matches, start=1):
            sections.append(
                "\n".join(
                    [
                        f"[Nguồn {index}] {entry.display_name}",
                        f"- Mô tả: {self._truncate_text(entry.description or 'Không có mô tả.', 320)}",
                        f"- Điều trị: {self._truncate_text(entry.treatment or 'Đang cập nhật...', 420)}",
                    ]
                )
            )
        return "\n\n".join(sections)

    def _count_explicit_match_mentions(self, message: str, matches: Iterable) -> int:
        normalized_message = normalize_label(message)
        any_explicit_plant = any(
            plant_phrase and plant_phrase in normalized_message
            for plant_phrase, _ in (self._extract_entry_phrases(entry) for entry in matches)
        )
        count = 0
        for entry in matches:
            plant_phrase, disease_phrase = self._extract_entry_phrases(entry)
            if any_explicit_plant and not (plant_phrase and plant_phrase in normalized_message):
                continue
            label = canonicalize_class_label(getattr(entry, "label", "") or "")
            if label and label in normalized_message:
                count += 1
                continue
            if disease_phrase and disease_phrase in normalized_message:
                count += 1
                continue
            if plant_phrase and disease_phrase and f"{plant_phrase}_{disease_phrase}" in normalized_message:
                count += 1
        return count

    def _select_comparison_matches(self, message: str, matches: Iterable) -> list:
        normalized_message = normalize_label(message)
        scored_entries: list[tuple[int, object]] = []
        fallback_entries = list(matches)
        plant_specific_entries = [
            entry
            for entry in fallback_entries
            if (self._extract_entry_phrases(entry)[0] or "") in normalized_message
        ]
        candidate_entries = plant_specific_entries or fallback_entries

        for entry in candidate_entries:
            plant_phrase, disease_phrase = self._extract_entry_phrases(entry)
            score = 0
            if disease_phrase and disease_phrase in normalized_message:
                score += 3
            if plant_phrase and plant_phrase in normalized_message:
                score += 2
            if score:
                scored_entries.append((score, entry))

        if len(scored_entries) >= 2:
            scored_entries.sort(key=lambda item: (-item[0], getattr(item[1], "label", "")))
            return [entry for _, entry in scored_entries[:2]]

        return candidate_entries[:2]

    def _looks_like_plant_overview_request(self, message: str) -> bool:
        normalized_message = normalize_label(message)
        message_tokens = set(normalized_message.split("_"))
        listing_phrase_signal = any(
            phrase in normalized_message for phrase in self.PLANT_OVERVIEW_INTENT_PHRASES
        )
        listing_token_hits = sum(
            1
            for token in self.PLANT_OVERVIEW_LISTING_TOKENS
            if ((token in normalized_message) if "_" in token else (token in message_tokens))
        )
        has_generic_disease_request = (
            "benh" in message_tokens
            or "sau_benh" in normalized_message
            or "van_de" in normalized_message
        )
        return has_generic_disease_request and (listing_phrase_signal or listing_token_hits >= 3)

    def _select_plant_overview_matches(self, message: str, matches: Iterable) -> list:
        normalized_message = normalize_label(message)
        grouped: dict[str, list] = {}
        for entry in matches:
            plant_phrase, _ = self._extract_entry_phrases(entry)
            if not plant_phrase:
                continue
            grouped.setdefault(plant_phrase, []).append(entry)

        if not grouped:
            return []

        explicit_groups = [
            (plant_phrase, entries)
            for plant_phrase, entries in grouped.items()
            if plant_phrase in normalized_message
        ]
        if not explicit_groups:
            return []
        candidates = explicit_groups
        candidates.sort(key=lambda item: (-len(item[1]), -len(item[0]), item[0]))
        selected_entries = candidates[0][1]

        deduped: list = []
        seen_labels: set[str] = set()
        for entry in selected_entries:
            label = getattr(entry, "label", "")
            if label in seen_labels:
                continue
            seen_labels.add(label)
            deduped.append(entry)
        return deduped[:5]

    def _should_answer_with_plant_overview(
        self,
        *,
        message: str,
        focus: str,
        matches: list,
        specific_entity_signal: bool,
        rich_context_signal: bool,
    ) -> bool:
        if focus not in {"overview", "confirmation"}:
            return False
        if specific_entity_signal or rich_context_signal:
            return False
        if len(matches) < 2:
            return False
        if not self._looks_like_plant_overview_request(message):
            return False
        return True

    def _build_response_directive(self, focus: str) -> str:
        directive_map = {
            "dosage": "Người dùng đang hỏi liều lượng hoặc cách pha. Chỉ trả lời liều/cách pha/cách phun cần thiết.",
            "treatment": "Người dùng đang hỏi cách xử lý hoặc thuốc. Trả lời đúng phần thuốc, hoạt chất, cách xử lý.",
            "symptom": "Người dùng đang hỏi triệu chứng hoặc mô tả. Chỉ trả lời dấu hiệu nhận biết và biểu hiện chính.",
            "cause": "Người dùng đang hỏi nguyên nhân. Chỉ giải thích nguyên nhân hoặc điều kiện phát sinh.",
            "prevention": "Người dùng đang hỏi cách phòng bệnh. Chỉ nêu biện pháp phòng ngừa và quản lý canh tác.",
            "comparison": "Người dùng đang hỏi phân biệt. Chỉ nêu điểm khác nhau ngắn gọn, dễ đối chiếu.",
            "confirmation": "Người dùng đang hỏi xác định bệnh. Trả lời trực tiếp bệnh nghi ngờ và dấu hiệu chốt để nhận diện.",
            "overview": "Người dùng đang hỏi thông tin chung. Trả lời ngắn gọn, ưu tiên ý quan trọng nhất trước.",
        }
        base_rules = (
            "YÊU CẦU BẮT BUỘC:\n"
            "1. Câu đầu tiên phải trả lời trực tiếp đúng câu hỏi.\n"
            "2. Nếu người dùng chỉ hỏi 1 ý thì chỉ trả lời 1 ý đó, không mở rộng lan man.\n"
            "3. Tối đa 5 bullet ngắn hoặc 1 đoạn ngắn.\n"
            "4. Chỉ dùng thông tin từ nguồn nội bộ nếu có liên quan; không trộn quá nhiều khả năng.\n"
            "5. Nếu dữ liệu chưa đủ thì nói rõ thiếu gì."
        )
        return f"{directive_map.get(focus, directive_map['overview'])}\n\n{base_rules}"

    def _build_general_agri_directive(self, focus: str) -> str:
        return (
            "Đây là câu hỏi kỹ thuật nông nghiệp chung, có thể vượt ngoài kho bệnh nội bộ.\n"
            "1. Trả lời theo hướng thực địa, ưu tiên bước kiểm tra trước.\n"
            "2. Không chốt bừa thành một bệnh cụ thể nếu thiếu dấu hiệu khóa.\n"
            "3. Nếu có nhiều khả năng, nêu tối đa 3 khả năng và tiêu chí phân biệt nhanh.\n"
            "4. Nếu người dùng hỏi 1 ý, chỉ trả lời đúng ý đó.\n"
            f"5. Focus hiện tại: {focus}."
        )

    def _answer_general_agri(
        self,
        *,
        db: Session,
        message: str,
        focus: str,
        session,
        history,
        route_meta: dict | None = None,
    ) -> str:
        history_payload = chat_session_service.build_history_payload(db, session) if session else []
        if history and not history_payload:
            history_payload = history

        if chuyen_gia.is_available:
            generation_result = chuyen_gia.tro_chuyen_co_ngu_canh(
                message,
                lich_su=history_payload,
                grounding_context=None,
                response_directive=self._build_general_agri_directive(focus),
                return_metadata=True,
            )
            if route_meta is not None:
                route_meta["generation"] = generation_result.get("usage")
                route_meta["signals"]["history_tokens_estimate"] = estimate_history_tokens(history_payload)
                route_meta["signals"]["question_tokens_estimate"] = estimate_text_tokens(message)
            return generation_result["text"]
        return self._build_general_agri_fallback(message, focus)

    def _build_general_agri_fallback(self, message: str, focus: str) -> str:
        normalized_message = normalize_label(message)
        if self._looks_like_plant_overview_request(message):
            return (
                "**Đây là câu hỏi tổng quan theo cây trồng, nhưng hiện chưa có danh mục bệnh nội bộ đủ mạnh cho loại cây này.**\n\n"
                "**Nhóm vấn đề thường gặp cần ưu tiên theo dõi:**\n"
                "- Bệnh nấm lá, thối rễ hoặc cháy lá trong điều kiện ẩm kéo dài\n"
                "- Bệnh vi khuẩn gây đốm, cháy viền hoặc thối nhũn\n"
                "- Côn trùng chích hút làm xoăn lá, vàng lá và truyền bệnh\n"
                "- Mất cân đối dinh dưỡng, úng rễ hoặc stress nước làm cây suy yếu giống triệu chứng bệnh\n\n"
                "Nếu bạn cho biết rõ tên cây, mùa vụ, bộ phận bị hại và dấu hiệu chính, tôi sẽ thu hẹp đúng nhóm bệnh/vấn đề cần kiểm tra trước."
            )
        checks: list[str] = []

        if any(keyword in normalized_message for keyword in ("phan", "dam", "lan", "kali", "npk", "vi_luong")):
            checks.append("Rà lại lịch bón phân 7-14 ngày gần nhất: loại phân, lượng bón, thời điểm và có bị dư đạm hay thiếu cân đối không.")
        if any(keyword in normalized_message for keyword in ("tuoi", "ung", "ngop", "thoat_nuoc", "do_am", "ruong", "dat")):
            checks.append("Kiểm tra ẩm độ đất và khả năng thoát nước trước, vì úng hoặc rễ thiếu oxy thường làm triệu chứng giống bệnh.")
        if any(keyword in normalized_message for keyword in ("vang", "coi_coc", "cham_lon", "heo", "xoan")):
            checks.append("So sánh 3 nhóm nguyên nhân trước: thiếu dinh dưỡng, stress nước/rễ và sâu bệnh; chưa nên chốt bệnh ngay.")
        if any(keyword in normalized_message for keyword in ("re", "than", "goc", "thoi")):
            checks.append("Đào kiểm tra vùng rễ/gốc để loại trừ thối rễ, nghẹt rễ hoặc tổn thương cơ giới.")
        if any(keyword in normalized_message for keyword in ("sau", "con_trung", "bo_tri", "ray", "nhen")):
            checks.append("Quan sát mặt dưới lá và đọt non để loại trừ rầy, nhện hoặc sâu chích hút trước khi tăng thuốc bệnh.")

        if not checks:
            checks = [
                "Xác định rõ cây gì, giai đoạn sinh trưởng nào và triệu chứng xuất hiện từ khi nào.",
                "Tách riêng 3 nhóm nguyên nhân: dinh dưỡng, nước/rễ và sâu bệnh; không nên gộp thành một chẩn đoán ngay.",
                "Chụp thêm ảnh toàn cây, vùng rễ/gốc và lá bị nặng nhất để khoanh vùng nhanh hơn.",
            ]

        intro = "**Đây là câu hỏi kỹ thuật nông nghiệp chung, chưa có đáp án cố định trong kho bệnh nội bộ.**"
        if focus in {"cause", "overview", "symptom"}:
            intro = "**Tình huống này nên xử lý theo hướng kiểm tra nguyên nhân thực địa trước, chưa nên chốt một bệnh cụ thể.**"

        bullet_lines = "\n".join(f"- {check}" for check in checks[:4])
        return (
            f"{intro}\n\n"
            f"**Ưu tiên kiểm tra:**\n{bullet_lines}\n\n"
            "Nếu cần trả lời sát hơn, hãy gửi thêm tên cây, ảnh rõ vùng bệnh và mô tả điều kiện đất/nước/phân bón gần đây."
        )

    def _build_reject_answer(self) -> str:
        return (
            "Xin lỗi, tôi là trợ lý nông nghiệp chuyên biệt. "
            "Vui lòng chỉ hỏi về cây trồng, đất, tưới nước, phân bón, sâu bệnh hoặc gửi ảnh lá bệnh."
        )

    def _render_direct_grounded_answer(self, entry, focus: str) -> str:
        title = f"**Trả lời ngắn:** {entry.display_name}"
        description = (entry.description or "Không có mô tả.").strip()
        treatment = (entry.treatment or "Đang cập nhật...").strip()

        if focus in {"treatment", "dosage"}:
            return (
                f"{title}\n\n"
                f"**Cách xử lý phù hợp:**\n{treatment}\n\n"
                f"*(Tóm tắt từ kho tri thức nội bộ)*"
            )

        if focus in {"symptom", "confirmation"}:
            return (
                f"{title}\n\n"
                f"**Dấu hiệu liên quan:**\n{description}\n\n"
                f"*(Tóm tắt từ kho tri thức nội bộ)*"
            )

        return (
            f"{title}\n\n"
            f"**Mô tả ngắn:**\n{description}\n\n"
            f"**Cách xử lý chính:**\n{treatment}\n\n"
            f"*(Tóm tắt từ kho tri thức nội bộ)*"
        )

    def _render_comparison_answer(self, matches: Iterable) -> str:
        entries = list(matches)[:2]
        if len(entries) < 2:
            return self._build_clarification_answer("comparison")

        lines = ["**So sánh nhanh 2 khả năng gần nhất:**", ""]
        for index, entry in enumerate(entries, start=1):
            lines.append(f"**{index}. {entry.display_name}**")
            lines.append(f"- Dấu hiệu nổi bật: {self._truncate_text(entry.description or 'Chưa có mô tả.', 220)}")
            lines.append(f"- Hướng xử lý chính: {self._truncate_text(entry.treatment or 'Đang cập nhật...', 220)}")
            lines.append("")

        lines.append("**Cách phân biệt nhanh:**")
        lines.append("- So sánh vị trí vết bệnh: mặt trên, mặt dưới lá, mép lá hay gân lá.")
        lines.append("- So sánh hình dạng vết: đốm tròn, quầng vàng, mốc phủ, cháy mép hay thối nhũn.")
        lines.append("- Nếu cần chốt chính xác hơn, gửi ảnh rõ mặt trên và mặt dưới lá.")
        lines.append("")
        lines.append("*(So sánh tóm tắt từ kho tri thức nội bộ)*")
        return "\n".join(lines)

    def _render_plant_overview_answer(self, message: str, matches: Iterable) -> str:
        entries = list(matches)[:5]
        if not entries:
            return self._build_clarification_answer("overview")

        plant_name = getattr(entries[0], "plant_name", "") or getattr(entries[0], "display_name", "Cây trồng")
        lines = [f"**Các bệnh thường gặp trên {plant_name}:**", ""]
        for entry in entries:
            disease_name = getattr(entry, "disease_name", "") or getattr(entry, "display_name", "")
            description = self._truncate_text(getattr(entry, "description", "") or "Chưa có mô tả.", 140)
            lines.append(f"- **{disease_name}**: {description}")

        lines.extend(
            [
                "",
                "Nếu bạn muốn, tôi có thể đi tiếp theo 1 trong 3 hướng:",
                "- Mô tả dấu hiệu nhận biết của từng bệnh",
                "- Gợi ý cách phân biệt giữa các bệnh dễ nhầm",
                "- Tóm tắt hướng xử lý chính cho từng bệnh",
                "",
                "*(Tổng hợp từ kho tri thức nội bộ theo cây trồng)*",
            ]
        )
        return "\n".join(lines)

    def _build_clarification_answer(self, focus: str) -> str:
        if focus in {"treatment", "dosage"}:
            return (
                "**Chưa nên chốt bệnh ngay từ thông tin này.**\n\n"
                "Bước tiếp theo nên kiểm tra 4 ý trước:\n"
                "- Cây gì\n"
                "- Lá bị đốm, vàng gân, cháy mép hay thối nhũn\n"
                "- Mặt trên hay mặt dưới lá bị nặng hơn\n"
                "- Đã phun hoạt chất gì, liều bao nhiêu, từ bao lâu\n\n"
                "Gửi thêm 1 ảnh rõ và mô tả 4 ý trên, tôi sẽ khoanh vùng đúng bệnh rồi mới đề xuất thuốc."
            )

        if focus in {"symptom", "confirmation", "comparison"}:
            return (
                "**Chưa đủ dữ liệu để chốt đúng bệnh.**\n\n"
                "Bạn cần cung cấp thêm:\n"
                "- Tên cây trồng\n"
                "- Vị trí tổn thương: lá non, lá già, thân hay quả\n"
                "- Dấu hiệu chính: đốm, vàng, xoăn, mốc, thối\n"
                "- Ảnh cận cảnh mặt trên và mặt dưới lá\n\n"
                "Khi có các thông tin này, tôi mới phân biệt bệnh chính xác hơn."
            )

        return (
            "**Thông tin hiện tại còn mơ hồ.**\n\n"
            "Bạn nên gửi thêm tên cây, triệu chứng nổi bật và ảnh rõ vùng bệnh. "
            "Khi đủ dữ liệu, tôi sẽ trả lời đúng trọng tâm hơn thay vì đoán một bệnh cụ thể."
        )

    def _truncate_text(self, text: str, limit: int) -> str:
        compact = " ".join((text or "").split())
        if len(compact) <= limit:
            return compact
        return f"{compact[: limit - 3].rstrip()}..."

    def _normalize_answer(self, answer: str) -> str:
        return (answer or "").strip()

    def build_diagnosis_message(self, result: DiseaseResult) -> str:
        if result.review_required:
            top_candidates = "\n".join(
                f"{index}. {candidate.name} ({candidate.confidence * 100:.2f}%)"
                for index, candidate in enumerate(result.top_predictions[:3], start=1)
            ) or "- Chưa có top candidate ổn định"
            quality_issues = "\n".join(
                f"- {issue}" for issue in (result.quality_check.issues if result.quality_check else [])
            )
            quality_block = f"**Vấn đề chất lượng ảnh:**\n{quality_issues}\n\n" if quality_issues else ""
            return (
                f"**KẾT QUẢ TẠM THỜI: Cần xác minh thêm**\n\n"
                f"**Lý do:** {result.review_reason or 'Chưa đủ chắc chắn để chốt bệnh.'}\n\n"
                f"{quality_block}"
                f"**Top khả năng gần nhất:**\n{top_candidates}\n\n"
                f"**Khuyến nghị:**\n{result.treatment}"
            )

        treatment = result.treatment or "Đang cập nhật phác đồ điều trị từ AI..."
        has_grounded_treatment = treatment not in PLACEHOLDER_TREATMENTS and "Đang cập nhật" not in treatment

        if has_grounded_treatment:
            return self._render_grounded_diagnosis(result)
        generation_result = chuyen_gia.phan_tich_anh_va_benh(result, return_metadata=True)
        return generation_result["text"]

    def _render_grounded_diagnosis(self, result: DiseaseResult) -> str:
        return (
            f"**CHẨN ĐOÁN: {result.name}**\n\n"
            f"**Độ tin cậy:** {result.confidence * 100:.2f}%\n\n"
            f"**Mô tả:**\n{result.description or 'Chưa có mô tả chuẩn.'}\n\n"
            f"**Phác đồ điều trị:**\n{result.treatment}\n\n"
            f"*(Thông tin từ kho dữ liệu chuẩn nội bộ)*"
        )


chatbot_service = ChatbotService()
