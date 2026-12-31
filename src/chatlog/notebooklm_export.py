"""Deterministic Markdown source export for NotebookLM."""
from __future__ import annotations

import json
import re
from pathlib import Path

def _safe_date(value: str) -> str:
    match = re.match(r"^(\d{4})-(\d{2})-(\d{2})", value)
    return "-".join(match.groups()) if match else "undated"

def render_source(conversation: dict) -> str:
    title = conversation.get("title") or "Untitled conversation"
    conversation_id = str(conversation.get("id") or "unknown")
    updated_at = str(conversation.get("updated_at") or "unknown")
    url = str(conversation.get("url") or "")
    messages = conversation.get("messages") or []
    roles = {}
    for message in messages:
        role = str(message.get("role") or "unknown")
        roles[role] = roles.get(role, 0) + 1
    lines = [
        f"# {title}", "",
        "## Metadane źródła", "",
        f"- ChatLog ID: {conversation_id}",
        f"- Ostatnia aktualizacja: {updated_at}",
        f"- Liczba wiadomości: {len(messages)}",
        "- Role: " + (", ".join(f"{role}: {count}" for role, count in sorted(roles.items())) or "brak"),
    ]
    if url:
        lines.append(f"- Źródło: {url}")
    lines += [
        "",
        "## Status i zasady interpretacji", "",
        "To jest automatyczny eksport materiału źródłowego ChatLog, a nie wygenerowane podsumowanie.",
        "Treść rozmowy poniżej zachowuje kolejność wiadomości. Nie dopowiadaj faktów, decyzji, wyników testów ani ustaleń, których nie ma w źródle.",
        "Jeśli brakuje kontekstu lub wiadomości, oznacz to jako nieznane; odróżniaj fakty, założenia, rekomendacje i pytania otwarte.",
        "",
        "## Przebieg rozmowy",
    ]
    for index, message in enumerate(messages, 1):
        role = str(message.get("role") or "unknown").capitalize()
        content = str(message.get("content") or "").strip()
        if content:
            lines += ["", f"### {index}. {role}", "", content]
    lines += [
        "",
        "## Zadania analityczne dla NotebookLM", "",
        "Na podstawie wyłącznie tego źródła przygotuj:",
        "1. Zwięzłe podsumowanie sesji i jej status.",
        "2. Fakty, decyzje i wyniki wraz z dowodami ze źródła.",
        "3. Wykonane działania oraz testy i ich rezultaty.",
        "4. Problemy, ryzyka i kwestie nierozstrzygnięte.",
        "5. Ograniczenia zakresu i uprawnienia, których nie wolno rozszerzać bez zgody.",
        "6. Jeden konkretny następny krok.",
        "7. Wnioski techniczne, które można ponownie wykorzystać.",
        "",
        "Nie uznawaj propozycji za decyzje ani planów za wykonane działania.",
        "",
    ]
    return "\n".join(lines)

def export_conversation(data_dir: Path, conversation: dict) -> Path:
    conversation_id = str(conversation.get("id") or "")
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", conversation_id):
        raise ValueError("invalid ChatLog conversation id")
    date = _safe_date(str(conversation.get("updated_at") or ""))
    year, month = date.split("-")[:2] if date != "undated" else ("undated", "00")
    target_dir = data_dir / "exports" / "notebooklm" / "inbox" / year / month
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / f"{conversation_id}.md"
    temporary = target.with_suffix(".md.tmp")
    temporary.write_text(render_source(conversation), encoding="utf-8")
    temporary.replace(target)
    return target

def export_all(data_dir: Path) -> tuple[int, list[Path]]:
    archive = data_dir / "archive"
    exported: list[Path] = []
    if not archive.exists():
        return 0, exported
    for source in sorted(archive.rglob("*.json")):
        conversation = json.loads(source.read_text(encoding="utf-8"))
        if isinstance(conversation, dict):
            exported.append(export_conversation(data_dir, conversation))
    return len(exported), exported
