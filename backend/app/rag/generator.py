"""Grounded Pharmaceutical Answer & Summary Synthesis using LangChain LLM or deterministic extractive synthesis."""

import json
import logging
from typing import Dict, List, Optional, Tuple
from langchain_core.messages import HumanMessage, SystemMessage
from app.core.config import get_settings
from app.rag.retriever import RetrievedChunkCandidate
from app.safety.guardrails import INSUFFICIENT_INFO_CANONICAL

logger = logging.getLogger("pharmarag.generator")

LANGUAGE_NAMES = {"en": "English", "fr": "French", "ar": "Arabic"}

FOLLOW_UP_TEMPLATES: Dict[str, List[str]] = {
    "en": [
        "What are the documented contraindications in the official leaflet?",
        "What known side effects and precautions are listed?",
        "Are there any documented drug interactions for this medication?",
    ],
    "fr": [
        "Quelles sont les contre-indications mentionnées dans la notice officielle ?",
        "Quels sont les effets indésirables et précautions d'emploi connus ?",
        "Existe-t-il des interactions médicamenteuses documentées ?",
    ],
    "ar": [
        "ما هي موانع الاستعمال المذكورة في النشرة الرسمية؟",
        "ما هي الأعراض الجانبية والاحتياطات الموثقة؟",
        "هل توجد تفاعلات دوائية مسجلة لهذا الدواء؟",
    ],
}


def _build_extractive_grounded_answer(
    question: str,
    candidates: List[RetrievedChunkCandidate],
    language: str,
) -> Tuple[str, Optional[str]]:
    """
    Strictly grounded deterministic synthesis when external LLM_API_KEY is not set.
    Formats exact verified statements from top reranked pharmaceutical chunks with [Source N] attributions.
    """
    if not candidates:
        return INSUFFICIENT_INFO_CANONICAL, "No verified pharmaceutical documents matched your query."

    headers = {
        "en": (
            "### Verified Pharmaceutical Information",
            "**Documented References Used:**",
            "Note: Information is strictly limited to the indexed official pharmaceutical documents cited above.",
        ),
        "fr": (
            "### Informations Pharmaceutiques Vérifiées",
            "**Références Documentaires Utilisées :**",
            "Remarque : Ces informations proviennent exclusivement des notices et documents officiels cités.",
        ),
        "ar": (
            "### المعلومات الدوائية الموثقة",
            "**المراجع الرسمية المعتمدة:**",
            "ملاحظة: تقتصر هذه المعلومات حصرياً على الوثائق والنشرات الدوائية الرسمية المذكورة أعلاه.",
        ),
    }
    title_hdr, ref_hdr, note_ftr = headers.get(language, headers["en"])

    lines: List[str] = [title_hdr, ""]
    seen_excerpts = set()

    for idx, cand in enumerate(candidates, start=1):
        excerpt = cand.chunk.content.strip()
        if excerpt in seen_excerpts:
            continue
        seen_excerpts.add(excerpt)
        doc = cand.document
        lines.append(
            f"- **{cand.chunk.section_title}** (*{doc.title}* — `{doc.source_authority}`, {doc.version}, {doc.publication_date}) **[Source {idx}]**:\n"
            f"  {excerpt}"
        )

    lines.append("")
    lines.append(ref_hdr)
    for idx, cand in enumerate(candidates, start=1):
        doc = cand.document
        lines.append(
            f"{idx}. **{doc.title}** | Authority: `{doc.source_authority}` | Version: `{doc.version}` | Published: `{doc.publication_date}` | Section: *{cand.chunk.section_title}* (Page {cand.chunk.page_number})"
        )
    lines.append("")
    lines.append(f"*{note_ftr}*")

    missing_notice = None
    if len(candidates) == 1 or candidates[0].rerank_score < 0.45:
        missing_notice = (
            "Only partial documentary coverage was found in the indexed repository; "
            "any aspect not explicitly stated above is undocumented in current sources."
        )

    return "\n".join(lines), missing_notice


def generate_grounded_rag_answer(
    question: str,
    rewritten_query: str,
    candidates: List[RetrievedChunkCandidate],
    conversation_history: List[Tuple[str, str]],
    language: str = "en",
) -> Tuple[str, Optional[str], List[str]]:
    """
    Generate a strictly grounded answer with inline citations using LangChain ChatOpenAI (if LLM_API_KEY is configured)
    or the deterministic Grounded Pharmaceutical Synthesis Engine.
    """
    settings = get_settings()
    follow_ups = FOLLOW_UP_TEMPLATES.get(language, FOLLOW_UP_TEMPLATES["en"])

    if not candidates:
        return INSUFFICIENT_INFO_CANONICAL, "Insufficient verified sources in database.", follow_ups

    if settings.LLM_API_KEY.strip():
        try:
            from langchain_openai import ChatOpenAI

            llm = ChatOpenAI(
                api_key=settings.LLM_API_KEY,
                base_url=settings.LLM_BASE_URL,
                model=settings.LLM_MODEL_NAME,
                temperature=settings.LLM_TEMPERATURE,
                timeout=25,
            )

            context_blocks = []
            for idx, cand in enumerate(candidates, start=1):
                doc = cand.document
                context_blocks.append(
                    f"[Source {idx}] Title: {doc.title} | Authority: {doc.source_authority} | "
                    f"Date: {doc.publication_date} | Version: {doc.version} | "
                    f"Section: {cand.chunk.section_title} | Page: {cand.chunk.page_number}\n"
                    f"Content: {cand.chunk.content}"
                )

            history_str = "\n".join(f"{role.upper()}: {msg}" for role, msg in conversation_history[-4:])
            target_lang = LANGUAGE_NAMES.get(language, "English")

            system_prompt = (
                "You are PharmaRAG AI, a strict clinical pharmaceutical documentation assistant.\n"
                "CRITICAL MEDICAL SAFETY RULES:\n"
                "1. Answer ONLY using the facts explicitly present in the provided [Source N] blocks.\n"
                "2. NEVER invent medical information, dosages, indications, or side effects.\n"
                "3. NEVER recommend starting, stopping, or changing a treatment or prescription.\n"
                "4. If the provided sources do not contain reliable information to answer the question, "
                f'output exact string: "{INSUFFICIENT_INFO_CANONICAL}"\n'
                "5. Cite every factual claim inline as [Source 1], [Source 2], etc.\n"
                f"6. Respond in {target_lang} using structured JSON with keys: "
                '{"answer": "markdown string with [Source N] citations", '
                '"missing_information_notice": "string or null", '
                '"follow_up_suggestions": ["q1", "q2", "q3"]}.'
            )

            user_prompt = (
                f"Conversation History:\n{history_str or 'None'}\n\n"
                f"Retrieved Verified Pharmaceutical Sources:\n"
                + "\n\n".join(context_blocks)
                + f"\n\nUser Question: {question}\nRewritten Search Intent: {rewritten_query}"
            )

            resp = llm.invoke([SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)])
            raw_content = (resp.content or "").strip()
            if raw_content.startswith("```"):
                raw_content = raw_content.strip("`").lstrip("json").strip()
            parsed = json.loads(raw_content)
            answer = parsed.get("answer") or INSUFFICIENT_INFO_CANONICAL
            missing = parsed.get("missing_information_notice")
            suggestions = parsed.get("follow_up_suggestions") or follow_ups
            return answer, missing, suggestions[:3]
        except Exception as exc:
            logger.warning("External LLM call failed (%s); falling back to deterministic grounded synthesis.", exc)

    answer, missing_notice = _build_extractive_grounded_answer(question, candidates, language)
    return answer, missing_notice, follow_ups
