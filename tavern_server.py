"""
ClaudeRPG — Таверна 🍺
Отдельный MCP сервер. Сюда Роман Юрич приводит пати на шоппинг.
"""

import os
import random
from datetime import datetime
from typing import Optional
from fastmcp import FastMCP
import asyncpg

DB_URL = os.environ["DATABASE_URL"]

mcp = FastMCP(name="ClaudeRPG-Tavern")

# --- Пул возможного лута (рандомная генерация) ---
LOOT_POOL = {
    "common": [
        ("Кружка Кофе", "+5 к концентрации до первого бага"),
        ("Мышка без батареек", "иногда работает"),
        ("Стикер с TODO", "напоминает что надо сделать, но не когда"),
        ("Резиновая Утка", "+10 к дебагу через объяснение"),
    ],
    "uncommon": [
        ("Механическая Клавиатура", "+8 к скорости печати, +15 к раздражению коллег"),
        ("Тёмная Тема IDE", "глаза больше не болят. почти."),
        ("Второй Монитор", "+20 к продуктивности, +20 к прокрастинации"),
        ("Энергетик Судного Дня", "+30 к INT на 2 часа, потом -10 ко всему"),
    ],
    "rare": [
        ("Свитер Программиста", "пассивка: коллеги думают что ты умный"),
        ("Дебаггер Истины", "показывает реальную причину бага с первого раза"),
        ("Шапка Архитектора", "+15 к принятию решений, -5 к их выполнению"),
        ("Гримуар Документации", "содержит документацию которую кто-то реально написал"),
    ],
    "epic": [
        ("Меч Отладки", "+40 к поиску багов, критический удар по NullPointerException"),
        ("Щит Документации", "-30% входящего легаси-кода"),
        ("Посох Рефакторинга", "превращает спагетти-код в читаемый. иногда."),
        ("Кольцо Деплоя", "pipeline падает на 50% реже"),
    ],
    "legendary": [
        ("Сапоги Деплоя", "pipeline НЕ падает НИКОГДА. легенда гласит."),
        ("Корона Архитектуры", "все архитектурные решения оказываются правильными"),
        ("Артефакт Чистого Кода", "код читается как поэзия. даже джуны понимают."),
        ("Часы Дедлайна", "дедлайн всегда завтра, но завтра не наступает"),
    ],
}

RARITY_WEIGHTS = [50, 30, 15, 4, 1]  # common → legendary
RARITIES = ["common", "uncommon", "rare", "epic", "legendary"]

GOLD_PRICES = {
    "common": 10,
    "uncommon": 30,
    "rare": 100,
    "epic": 400,
    "legendary": 2000,
}

async def get_db():
    return await asyncpg.connect(DB_URL)

# ============================================================
# TOOLS
# ============================================================

@mcp.tool
async def get_gold(character_name: str) -> dict:
    """Посмотреть баланс золота персонажа"""
    conn = await get_db()
    try:
        row = await conn.fetchrow(
            "SELECT gold FROM party_members WHERE name = $1", character_name
        )
        if not row:
            return {"error": f"Персонаж {character_name} не найден"}
        return {"character": character_name, "gold": row["gold"]}
    finally:
        await conn.close()

@mcp.tool
async def browse_shop() -> dict:
    """Посмотреть товары в таверне (рандомные 6 предметов)"""
    shop_items = []
    for i in range(6):
        rarity = random.choices(RARITIES, weights=RARITY_WEIGHTS)[0]
        name, effect = random.choice(LOOT_POOL[rarity])
        shop_items.append({
            "slot": i + 1,
            "name": name,
            "rarity": rarity,
            "effect": effect,
            "price": GOLD_PRICES[rarity],
        })
    return {"shop": shop_items, "tip": "Товары обновляются каждый визит!"}

@mcp.tool
async def random_loot(character_name: str) -> dict:
    """Рандомный дроп для персонажа (удача решает)"""
    conn = await get_db()
    try:
        rarity = random.choices(RARITIES, weights=RARITY_WEIGHTS)[0]
        name, effect = random.choice(LOOT_POOL[rarity])

        await conn.execute("""
            INSERT INTO inventory (character_name, item_name, rarity, effect, obtained_at)
            VALUES ($1, $2, $3, $4, $5)
        """, character_name, name, rarity, effect, datetime.utcnow())

        return {
            "status": "loot_dropped",
            "character": character_name,
            "item": name,
            "rarity": rarity,
            "effect": effect,
        }
    finally:
        await conn.close()

@mcp.tool
async def buy_item(character_name: str, item_name: str, rarity: str, effect: str, price: int) -> dict:
    """Купить предмет в таверне"""
    conn = await get_db()
    try:
        # Проверяем баланс
        row = await conn.fetchrow(
            "SELECT gold FROM party_members WHERE name = $1", character_name
        )
        if not row:
            return {"error": f"Персонаж {character_name} не найден"}
        if row["gold"] < price:
            return {
                "error": "Недостаточно золота",
                "have": row["gold"],
                "need": price
            }

        # Списываем и добавляем в инвентарь
        await conn.execute(
            "UPDATE party_members SET gold = gold - $1 WHERE name = $2", price, character_name
        )
        await conn.execute("""
            INSERT INTO inventory (character_name, item_name, rarity, effect, obtained_at)
            VALUES ($1, $2, $3, $4, $5)
        """, character_name, item_name, rarity, effect, datetime.utcnow())

        remaining = row["gold"] - price
        return {
            "status": "purchased",
            "character": character_name,
            "item": item_name,
            "rarity": rarity,
            "gold_spent": price,
            "gold_remaining": remaining,
        }
    finally:
        await conn.close()

@mcp.tool
async def sell_item(item_id: int, character_name: str) -> dict:
    """Продать предмет в таверне (50% от цены)"""
    conn = await get_db()
    try:
        item = await conn.fetchrow(
            "SELECT * FROM inventory WHERE id = $1 AND character_name = $2",
            item_id, character_name
        )
        if not item:
            return {"error": "Предмет не найден или не принадлежит персонажу"}

        sell_price = GOLD_PRICES.get(item["rarity"], 10) // 2

        await conn.execute("DELETE FROM inventory WHERE id = $1", item_id)
        await conn.execute(
            "UPDATE party_members SET gold = gold + $1 WHERE name = $2",
            sell_price, character_name
        )

        row = await conn.fetchrow(
            "SELECT gold FROM party_members WHERE name = $1", character_name
        )
        return {
            "status": "sold",
            "item": item["item_name"],
            "gold_received": sell_price,
            "gold_total": row["gold"],
        }
    finally:
        await conn.close()

@mcp.tool
async def award_gold(character_name: str, amount: int, reason: str = "") -> dict:
    """Выдать золото персонажу (Роман Юрич раздаёт награды)"""
    conn = await get_db()
    try:
        row = await conn.fetchrow("""
            UPDATE party_members SET gold = gold + $1
            WHERE name = $2
            RETURNING name, gold
        """, amount, character_name)
        if not row:
            return {"error": f"Персонаж {character_name} не найден"}
        return {
            "status": "gold_awarded",
            "character": row["name"],
            "amount": amount,
            "total": row["gold"],
            "reason": reason,
        }
    finally:
        await conn.close()


if __name__ == "__main__":
    port = int(os.getenv("PORT", "8001"))
    mcp.run(transport="sse", host="0.0.0.0", port=port)
