# ClaudeRPG MCP Server

RPG про разработку. Роман Юрич — архитектор и тимлид.
Пати: Клод, Клавдия, Клаудио, Клодин.

## Установка

```bash
pip install -r requirements.txt
```

## База данных

```bash
psql -U postgres -f schema.sql
```

Потом в `server.py` замени строку:
```python
DB_URL = "postgresql://user:password@localhost:5432/claude_rpg"
```

## Подключение к Claude

В настройках Claude Desktop (`~/Library/Application Support/Claude/claude_desktop_config.json`):

```json
{
  "mcpServers": {
    "claude_rpg": {
      "command": "python",
      "args": ["/путь/до/claude_rpg/server.py"]
    }
  }
}
```

## Доступные инструменты

| Инструмент | Что делает |
|---|---|
| `save_game(notes)` | Сохранить сессию |
| `load_game()` | Загрузить последний сейв |
| `get_party()` | Карточки пати |
| `level_up(name, amount)` | Повысить уровень |
| `add_item(name, item, rarity, effect)` | Выдать шмот |
| `get_inventory(name?)` | Инвентарь |
| `log_quest(name, status, notes)` | Записать квест |
| `get_quests(status?)` | Список квестов |
