from fastapi.testclient import TestClient

from api.main import app
from app.engine.fastpath import match_fastpath
from app.engine.language import detect_language

client = TestClient(app)


def test_language_detection_all_three_languages():
    en = detect_language("Hello, how are you?")
    assert en.language == "en"
    assert en.is_supported is True

    ne = detect_language("नमस्ते, तपाईंलाई कस्तो छ?")
    assert ne.language == "ne"
    assert ne.is_supported is True

    roman = detect_language("Namaste, tapailai kasto cha?")
    assert roman.language == "roman_ne"
    assert roman.is_supported is True


def test_language_detection_unsupported_and_hindi():
    hindi = detect_language("क्या हाल है आपका?")
    assert hindi.is_supported is False
    assert hindi.language == "unsupported"

    arabic = detect_language("مرحبا كيف حالك")
    assert arabic.is_supported is False
    assert arabic.language == "unsupported"


def test_language_detection_mixed_policy():
    ne_pref = detect_language("Hello नमस्ते", mixed_strategy="prefer_nepali")
    assert ne_pref.language == "ne"
    assert ne_pref.is_mixed is True

    en_pref = detect_language("Hello नमस्ते", mixed_strategy="prefer_english")
    assert en_pref.language == "en"
    assert en_pref.is_mixed is True


def test_fastpath_greetings_thanks_goodbyes_across_languages():
    assert match_fastpath("Hello").intent == "greeting"
    assert match_fastpath("Hello").detected_language == "en"

    assert match_fastpath("नमस्ते").intent == "greeting"
    assert match_fastpath("नमस्ते").detected_language == "ne"

    assert match_fastpath("Namaste").intent == "greeting"
    assert match_fastpath("Namaste").detected_language == "roman_ne"

    assert match_fastpath("Thanks").intent == "thanks"
    assert match_fastpath("Dhanyabad").intent == "thanks"
    assert match_fastpath("Dhanyabad").detected_language == "roman_ne"

    assert match_fastpath("Bye").intent == "goodbye"
    assert match_fastpath("Bye").detected_language == "en"


def test_fastpath_misspellings_and_slang():
    res_slang = match_fastpath("thx")
    assert res_slang.matched is True
    assert res_slang.intent == "thanks"

    res_fuzzy = match_fastpath("helllo")
    assert res_fuzzy.matched is True
    assert res_fuzzy.intent == "greeting"


def test_fastpath_empty_and_normal_business_questions_not_misclassified():
    assert match_fastpath("").matched is False
    assert match_fastpath("   ").matched is False

    for q in (
        "Where is my order ORD1001?",
        "Hello, where is my order ORD1001?",
        "I need a refund for my damaged item",
        "What is your cancellation policy?",
    ):
        res = match_fastpath(q)
        assert res.matched is False
        assert res.intent == "general_query"


def test_fastpath_different_bots_return_different_replies():
    r1 = match_fastpath("Hello", bot_name="shopease")
    r2 = match_fastpath("Hello", bot_name="acme")
    assert r1.matched is True
    assert r2.matched is True
    assert r1.reply != r2.reply
    assert "ShopEase" in r1.reply
    assert "Acme" in r2.reply


def test_api_fastpath_zero_llm_and_zero_embedding_calls(monkeypatch):
    from api import main

    def _fail(*args, **kwargs):
        raise AssertionError("Should not call LLM, Redis, or embeddings on fast-path")

    monkeypatch.setattr(main.support_app, "invoke", _fail)
    monkeypatch.setattr(main, "load_chat_history", _fail)

    res = client.post(
        "/api/v1/chat",
        json={"message": "Namaste", "session_id": "p2-fastpath", "customer_id": 2},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["fast_path"] is True
    assert data["intent"] == "greeting"
    assert data["detected_language"] == "roman_ne"
    assert isinstance(data["processing_time_ms"], float)
    assert "Namaste" in data["response"]
