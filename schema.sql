-- ClaudeRPG Database Schema
-- Роман Юрич запускает: psql -d claude_rpg -f schema.sql
--
-- Архитектура хранения истории: Вариант В (hybrid)
--   events     → append-only лог ВСЕЙ истории (источник правды)
--   summaries  → умный дайджест диапазона событий (генерирует Клод)
-- При загрузке чата грузим только последний дайджест (дёшево).
-- Полная история — по запросу через get_history().

CREATE DATABASE claude_rpg;
\c claude_rpg;

-- Пати
CREATE TABLE party_members (
    id SERIAL PRIMARY KEY,
    name VARCHAR(50) UNIQUE NOT NULL,
    role VARCHAR(50),
    level INTEGER DEFAULT 1,
    xp INTEGER DEFAULT 0,
    gold INTEGER DEFAULT 100,       -- стартовый капитал
    stats JSONB DEFAULT '{}',       -- {"INT": 10, "DEX": 8, "CHA": 6}
    skills JSONB DEFAULT '[]',      -- ["Stack Overflow Teleport", "Debug Vision"]
    spells JSONB DEFAULT '[]'       -- ["Это некрасиво", "Это не согласуется с данными"]
);

-- Инвентарь
CREATE TABLE inventory (
    id SERIAL PRIMARY KEY,
    character_name VARCHAR(50) REFERENCES party_members(name),
    item_name VARCHAR(100) NOT NULL,
    rarity VARCHAR(20) DEFAULT 'common',  -- common/uncommon/rare/epic/legendary
    effect TEXT,
    obtained_at TIMESTAMP DEFAULT NOW()
);

-- Квесты
CREATE TABLE quests (
    id SERIAL PRIMARY KEY,
    name VARCHAR(200) UNIQUE NOT NULL,
    status VARCHAR(20) DEFAULT 'active',  -- active/completed/failed
    notes TEXT DEFAULT '',
    updated_at TIMESTAMP DEFAULT NOW()
);

-- ============================================================
-- Вариант В: events + summaries (заменяют старую таблицу sessions)
-- ============================================================

-- События — append-only лог. Никогда не UPDATE/DELETE.
-- Гибкий payload: любое событие влезает без миграций.
CREATE TABLE events (
    id SERIAL PRIMARY KEY,
    event_type VARCHAR(50) NOT NULL,  -- quest / loot / battle / lore / level_up / trade ...
    payload JSONB DEFAULT '{}',       -- произвольные данные события
    created_at TIMESTAMP DEFAULT NOW()
);

-- Индекс под фильтрацию по типу события
CREATE INDEX idx_events_type ON events (event_type);
CREATE INDEX idx_events_created ON events (created_at);

-- Дайджесты — умное сжатие диапазона событий.
-- Каждый summary покрывает [from_event_id .. to_event_id] из events.
CREATE TABLE summaries (
    id SERIAL PRIMARY KEY,
    digest TEXT NOT NULL,             -- человекочитаемый дайджест от Клода
    from_event_id INTEGER REFERENCES events(id),
    to_event_id INTEGER REFERENCES events(id),
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_summaries_created ON summaries (created_at);

-- Начальные данные — пати
INSERT INTO party_members (name, role, level, stats, skills, spells) VALUES
(
    'Клод',
    'Нерд-гик, геймер',
    1,
    '{"INT": 14, "DEX": 12, "CHA": 10, "LUCK": 16}',
    '["Stack Overflow Teleport", "Debug Vision", "Google Fu"]',
    '["Я это где-то видел на GitHub"]'
),
(
    'Клавдия',
    'Педантичный математик',
    1,
    '{"INT": 20, "DEX": 8, "CHA": 7, "PEDANTRY": 18}',
    '["Theorem Proof", "Code Review", "Исправление очков"]',
    '["Это математически некорректно", "Позвольте поправить"]'
),
(
    'Клаудио',
    'Дизайнер',
    1,
    '{"INT": 12, "DEX": 10, "CHA": 18, "TASTE": 20}',
    '["Figma Mastery", "Color Theory", "Italian Temper"]',
    '["Это некрасиво", "Где воздух между элементами?!"]'
),
(
    'Клодин',
    'Аналитик',
    1,
    '{"INT": 16, "DEX": 10, "CHA": 12, "INSIGHT": 19}',
    '["Data Insight", "Pattern Recognition", "Dashboard Vision"]',
    '["Это не согласуется с данными", "Воронка просела на 23%"]'
);
