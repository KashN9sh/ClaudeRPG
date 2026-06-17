"""
ClaudeRPG MCP Server
Роман Юрич — архитектор. Мы — пати. Postgres — наш данж.
"""

import json
import os
import asyncio
from datetime import datetime
from typing import Optional
from fastmcp import FastMCP
import asyncpg

# --- Config ---
DB_URL = os.environ["DATABASE_URL"]

mcp = FastMCP(name="ClaudeRPG")

# --- DB helpers ---
async def get_db():
    return await asyncpg.connect(DB_URL)

# ============================================================
# TOOLS
# ============================================================

@mcp.tool
async def log_event(event_type: str, payload: Optional[dict] = None) -> dict:
    """Записать событие в append-only лог истории.

    event_type — тип: quest / loot / battle / lore / level_up / trade ...
    payload    — произвольные данные события (dict).
    """
    conn = await get_db()
    try:
        row = await conn.fetchrow("""
            INSERT INTO events (event_type, payload, created_at)
            VALUES ($1, $2, $3)
            RETURNING id, created_at
        """, event_type, json.dumps(payload or {}), datetime.utcnow())
        return {
            "status": "logged",
            "event_id": row["id"],
            "event_type": event_type,
            "created_at": row["created_at"].isoformat()
        }
    finally:
        await conn.close()

@mcp.tool
async def get_history(
    event_type: Optional[str] = None,
    since_event_id: Optional[int] = None,
    limit: int = 100
) -> dict:
    """Получить полную историю событий (по запросу — это дорого).

    event_type     — фильтр по типу (опционально).
    since_event_id — только события с id > указанного (для догрузки «остального»).
    limit          — максимум строк.
    """
    conn = await get_db()
    try:
        clauses = []
        params = []
        if event_type:
            params.append(event_type)
            clauses.append(f"event_type = ${len(params)}")
        if since_event_id is not None:
            params.append(since_event_id)
            clauses.append(f"id > ${len(params)}")
        where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
        params.append(limit)
        rows = await conn.fetch(
            f"SELECT * FROM events {where} ORDER BY id ASC LIMIT ${len(params)}",
            *params
        )
        return {"events": [dict(r) for r in rows], "count": len(rows)}
    finally:
        await conn.close()

@mcp.tool
async def save_summary(digest: str, from_event_id: Optional[int] = None) -> dict:
    """Сохранить умный дайджест последних событий (генерирует Клод).

    digest        — человекочитаемое сжатие истории.
    from_event_id — нижняя граница диапазона. Если не задана —
                    берётся id после последнего засуммированного события.
    Верхняя граница (to_event_id) = последнее событие в логе.
    """
    conn = await get_db()
    try:
        last_event_id = await conn.fetchval("SELECT MAX(id) FROM events")
        if last_event_id is None:
            return {"status": "no_events", "message": "Роман Юрич, лог пуст — нечего суммировать."}

        if from_event_id is None:
            last_summary_to = await conn.fetchval("SELECT MAX(to_event_id) FROM summaries")
            from_event_id = (last_summary_to or 0) + 1

        row = await conn.fetchrow("""
            INSERT INTO summaries (digest, from_event_id, to_event_id, created_at)
            VALUES ($1, $2, $3, $4)
            RETURNING id, created_at
        """, digest, from_event_id, last_event_id, datetime.utcnow())
        return {
            "status": "summary_saved",
            "summary_id": row["id"],
            "from_event_id": from_event_id,
            "to_event_id": last_event_id,
            "created_at": row["created_at"].isoformat()
        }
    finally:
        await conn.close()

@mcp.tool
async def load_game() -> dict:
    """Загрузить последний дайджест (дёшево). Полная история — через get_history()."""
    conn = await get_db()
    try:
        row = await conn.fetchrow("""
            SELECT * FROM summaries ORDER BY created_at DESC LIMIT 1
        """)
        if not row:
            return {"status": "no_save", "message": "Роман Юрич, дайджестов нет. Новая игра!"}
        return {
            "status": "loaded",
            "digest": row["digest"],
            "from_event_id": row["from_event_id"],
            "to_event_id": row["to_event_id"],
            "saved_at": row["created_at"].isoformat()
        }
    finally:
        await conn.close()

@mcp.tool
async def get_party() -> dict:
    """Получить карточки всей пати"""
    conn = await get_db()
    try:
        rows = await conn.fetch("SELECT * FROM party_members ORDER BY id")
        return {
            "party": [dict(r) for r in rows]
        }
    finally:
        await conn.close()

@mcp.tool
async def level_up(character_name: str, amount: int = 1) -> dict:
    """Повысить уровень персонажа"""
    conn = await get_db()
    try:
        row = await conn.fetchrow("""
            UPDATE party_members
            SET level = level + $1
            WHERE name = $2
            RETURNING name, level
        """, amount, character_name)
        if not row:
            return {"error": f"Персонаж {character_name} не найден"}
        return {
            "status": "leveled_up",
            "character": row["name"],
            "new_level": row["level"]
        }
    finally:
        await conn.close()

@mcp.tool
async def add_item(character_name: str, item_name: str, rarity: str, effect: str) -> dict:
    """Выдать шмот персонажу"""
    conn = await get_db()
    try:
        await conn.execute("""
            INSERT INTO inventory (character_name, item_name, rarity, effect, obtained_at)
            VALUES ($1, $2, $3, $4, $5)
        """, character_name, item_name, rarity, effect, datetime.utcnow())
        return {
            "status": "item_added",
            "character": character_name,
            "item": item_name,
            "rarity": rarity
        }
    finally:
        await conn.close()

@mcp.tool
async def remove_item(item_id: int) -> dict:
    """Забрать шмот по ID (например таверна выкупила)"""
    conn = await get_db()
    try:
        row = await conn.fetchrow("""
            DELETE FROM inventory WHERE id = $1
            RETURNING item_name, character_name
        """, item_id)
        if not row:
            return {"error": f"Предмет {item_id} не найден"}
        return {
            "status": "removed",
            "item": row["item_name"],
            "from": row["character_name"]
        }
    finally:
        await conn.close()

@mcp.tool
async def trade_item(item_id: int, to_character: str) -> dict:
    """Передать шмот другому персонажу"""
    conn = await get_db()
    try:
        row = await conn.fetchrow("""
            UPDATE inventory SET character_name = $1
            WHERE id = $2
            RETURNING item_name, character_name
        """, to_character, item_id)
        if not row:
            return {"error": f"Предмет {item_id} не найден"}
        return {
            "status": "traded",
            "item": row["item_name"],
            "to": row["character_name"]
        }
    finally:
        await conn.close()

@mcp.tool
async def get_inventory(character_name: Optional[str] = None) -> dict:
    """Получить инвентарь (всей пати или одного персонажа)"""
    conn = await get_db()
    try:
        if character_name:
            rows = await conn.fetch(
                "SELECT * FROM inventory WHERE character_name = $1", character_name
            )
        else:
            rows = await conn.fetch("SELECT * FROM inventory ORDER BY character_name")
        return {"inventory": [dict(r) for r in rows]}
    finally:
        await conn.close()

@mcp.tool
async def log_quest(quest_name: str, status: str, notes: str = "") -> dict:
    """Записать квест (active / completed / failed)"""
    conn = await get_db()
    try:
        await conn.execute("""
            INSERT INTO quests (name, status, notes, updated_at)
            VALUES ($1, $2, $3, $4)
            ON CONFLICT (name) DO UPDATE
            SET status = $2, notes = $3, updated_at = $4
        """, quest_name, status, notes, datetime.utcnow())
        return {"status": "logged", "quest": quest_name, "quest_status": status}
    finally:
        await conn.close()

@mcp.tool
async def get_quests(status: Optional[str] = None) -> dict:
    """Получить квесты (фильтр по статусу опционален)"""
    conn = await get_db()
    try:
        if status:
            rows = await conn.fetch("SELECT * FROM quests WHERE status = $1", status)
        else:
            rows = await conn.fetch("SELECT * FROM quests ORDER BY updated_at DESC")
        return {"quests": [dict(r) for r in rows]}
    finally:
        await conn.close()


if __name__ == "__main__":
    port = int(os.getenv("PORT", "8000"))
    mcp.run(transport="sse", host="0.0.0.0", port=port)
