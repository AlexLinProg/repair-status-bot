from repair_bot import config


def test_env_file(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    for key in ("BOT_TOKEN", "ADMIN_IDS", "SHOP_NAME", "BASE_URL", "WEB_PORT"):
        monkeypatch.delenv(key, raising=False)
    (tmp_path / ".env").write_text(
        "# комментарий\nBOT_TOKEN=123:abc\nADMIN_IDS=1, 2\nSHOP_NAME=\"Мастер Плюс\"\nWEB_PORT=9000\n",
        encoding="utf-8",
    )
    cfg = config.load()
    assert cfg.bot_token == "123:abc"
    assert cfg.admin_ids == {1, 2}
    assert cfg.shop_name == "Мастер Плюс"
    assert cfg.base_url == "http://localhost:9000"


def test_real_env_wins(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("SHOP_NAME", "Из окружения")
    monkeypatch.setenv("BASE_URL", "https://status.example.ru/")
    (tmp_path / ".env").write_text("SHOP_NAME=Из файла\n", encoding="utf-8")
    cfg = config.load()
    assert cfg.shop_name == "Из окружения"
    assert cfg.base_url == "https://status.example.ru"
