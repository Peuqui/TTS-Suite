"""Cutting a text into units: sentences, paragraphs, whole, and the cutter for a text in pieces."""
from __future__ import annotations

import random

import pytest

from tts_suite.api import Unit
from tts_suite.splitting import CutUnit, UnitCutter, split_text
from tts_suite.splitting.vocabulary import SPEECH_UNITS, is_unit

UNITS: tuple[Unit, ...] = ("sentence", "paragraph", "whole")

TEXTS = [
    ("Dr. Müller kam um 3.5 Uhr an. Er sagte z.B. nichts! Ok.\n\nEine Überschrift\n\nDas ist ein weiterer Satz mit Inhalt: "
    "Hier die Liste.\n\n| a | b. |\nSiehe http://x.de/a.b für mehr. Ende dieses Textes hier."),
    "Hallo Welt. Wie geht es dir heute? Mir geht es gut, danke der Nachfrage! Und dir?",
    "Er sagte: \"Das ist wirklich ein guter Plan.\" Dann ging er (ohne ein Wort zu sagen) nach Hause. Fertig und aus.",
    "Wait... Was war das? Nichts weiter. Ja.",
    "Hier nun die gewünschte Tabelle:\n\n| a | b |\n| 1 | 2 |\n\nDanach folgt ein Absatz mit mehreren Wörtern drin.",
    "Der Preis liegt bei 3.5 Euro und das ist gut. Danke schön für alles.\r\n\r\nNeuer Absatz mit Worten.",
    "Erster Satz mit vielen Worten.\n\n\nZweiter Satz mit vielen Worten. Dritter Satz ebenfalls hier.\n \nVierter Absatz mit Worten dazu.",
    "\n\nAbsatz mit Anfang nach Leerzeile.\n\n",
    "Es ist Montag, der 30. November 2026, und zwar 17:36 Uhr. Am 1. Jan. 2027 geht es los. Es waren 12. Dann kam der Rest.",
    "Er belegte den 3. Platz im Rennen heute. Wir haben Brot, Käse usw. Dann ging es heim, und das ist so. Dann Schluss hier.",
]


class TextCutter(UnitCutter):
    """A cutter whose results are the texts only (the flag has its own tests)."""

    def set_unit(self, unit: Unit) -> list[str]:  # type: ignore[override]
        return [cut.text for cut in super().set_unit(unit)]

    def feed(self, text: str) -> list[str]:  # type: ignore[override]
        return [cut.text for cut in super().feed(text)]

    def flush(self) -> list[str]:  # type: ignore[override]
        return [cut.text for cut in super().flush()]


def split_texts(text: str, unit: Unit) -> list[str]:
    return [cut.text for cut in split_text(text, unit)]


def test_sentences_respect_abbreviations_decimals_and_urls() -> None:
    text = "Dr. Müller kam um 3.5 Uhr an. Er sagte z.B. nichts! Siehe http://x.de/a.b für mehr Infos."
    assert split_texts(text, "sentence") == [
        "Dr. Müller kam um 3.5 Uhr an.", "Er sagte z.B. nichts!", "Siehe http://x.de/a.b für mehr Infos.",
    ]


def test_a_word_that_merely_ends_like_an_abbreviation_ends_its_sentence() -> None:
    # "Haus." ends with "s." and "noch." with "ch."; AIfred took them for abbreviations
    assert split_texts("Das ist das Haus. Und es ist wirklich groß. Ich weiß es noch. Dann kam er auch.", "sentence") == [
        "Das ist das Haus.", "Und es ist wirklich groß.", "Ich weiß es noch.", "Dann kam er auch.",
    ]


def test_a_heading_without_punctuation_is_a_sentence_of_its_own() -> None:
    assert split_texts("Eine kurze Überschrift hier\n\nDer Text danach hat mehrere Wörter.", "sentence") == [
        "Eine kurze Überschrift hier.", "Der Text danach hat mehrere Wörter.",
    ]


def test_a_sentence_with_too_few_words_goes_to_the_next() -> None:
    assert split_texts("Ja. Das ist ein längerer Satz hier.", "sentence") == ["Ja. Das ist ein längerer Satz hier."]


def test_paragraphs_are_cut_at_blank_lines() -> None:
    assert split_texts("Eins hier.\r\n \r\nZwei hier.\n\n\nDrei hier", "paragraph") == ["Eins hier.", "Zwei hier.", "Drei hier"]


def test_whole_is_one_unit() -> None:
    assert split_texts("  Eins hier.\n\nZwei hier.  ", "whole") == ["Eins hier.\n\nZwei hier."]


@pytest.mark.parametrize("unit", UNITS)
def test_an_empty_text_has_no_units(unit: Unit) -> None:
    assert split_texts(" \n ", unit) == []


@pytest.mark.parametrize("unit", UNITS)
@pytest.mark.parametrize("text", TEXTS)
def test_pieces_anywhere_give_the_units_of_the_whole_text(text: str, unit: Unit) -> None:
    expected = split_text(text, unit)
    for size in range(1, 14):
        cutter = UnitCutter(unit)
        units = [u for start in range(0, len(text), size) for u in cutter.feed(text[start:start + size])]
        assert units + cutter.flush() == expected, f"piece size {size}"
    for seed in range(40):
        picker = random.Random(seed)
        cutter, units, position = UnitCutter(unit), [], 0
        while position < len(text):
            step = picker.randint(1, 12)
            units += cutter.feed(text[position:position + step])
            position += step
        assert units + cutter.flush() == expected, f"seed {seed}"


def test_a_period_after_a_number_before_a_month_is_no_sentence_end() -> None:
    text = "Es ist Montag, der 30. November 2026, und zwar 17:36 Uhr."
    assert split_texts(text, "sentence") == [text]


@pytest.mark.parametrize("month", ["November", "november", "Nov", "Nov.", "März", "Mär.", "Sept.", "Sep", "Jan.", "Dezember"])
def test_german_months_in_full_and_abbreviated_follow_a_number_without_ending_the_sentence(month: str) -> None:
    text = f"Der Termin ist am 15. {month} 2027 in Berlin. Danach geht es weiter."
    assert split_texts(text, "sentence") == [f"Der Termin ist am 15. {month} 2027 in Berlin.", "Danach geht es weiter."]


def test_an_abbreviated_month_with_a_year_stays_in_its_sentence() -> None:
    assert split_texts("Am 1. Jan. 2027 geht es los. Dann weiter mit dem Rest.", "sentence") == [
        "Am 1. Jan. 2027 geht es los.", "Dann weiter mit dem Rest.",
    ]


def test_english_month_after_a_number_is_no_sentence_end_but_a_month_before_it_does_not_matter() -> None:
    assert split_texts("It is the 30. November. Then we leave for home.", "sentence") == [
        "It is the 30. November.", "Then we leave for home.",
    ]
    assert split_texts("We leave on November 30. Then we are at home again.", "sentence") == [
        "We leave on November 30.", "Then we are at home again.",
    ]


def test_a_real_sentence_end_after_a_number_stays_one() -> None:
    assert split_texts("Es waren in der Halle 12. Dann kam der Rest der Gruppe.", "sentence") == [
        "Es waren in der Halle 12.", "Dann kam der Rest der Gruppe.",
    ]


def test_a_period_after_a_number_waits_in_the_stream_for_the_month() -> None:
    cutter = TextCutter("sentence")
    assert cutter.feed("Es ist Montag, der 30.") == []
    assert cutter.feed(" November 2026, und zwar 17:36 Uhr.") == []  # the end of the sentence is not certain yet
    assert cutter.feed(" Und weiter geht es") == ["Es ist Montag, der 30. November 2026, und zwar 17:36 Uhr."]
    assert cutter.flush() == ["Und weiter geht es."]


def test_a_month_word_arriving_in_pieces_is_not_taken_for_another_word() -> None:
    cutter = TextCutter("sentence")
    pieces = ("Wir treffen uns am 30.", " Nov", "ember", " 2026 vor dem Haus. Dann", " geht es nun los.")
    assert [cutter.feed(piece) for piece in pieces] == [[], [], [], [], ["Wir treffen uns am 30. November 2026 vor dem Haus."]]
    assert cutter.flush() == ["Dann geht es nun los."]


def test_a_word_that_only_begins_with_a_month_after_a_number_is_no_month_and_ends_the_sentence() -> None:
    # "Novemberwetter" is no month: a month counts as a whole word only, so the period ends the sentence
    assert split_texts("Es waren dort 30. Novemberwetter herrschte überall im Land.", "sentence") == [
        "Es waren dort 30.", "Novemberwetter herrschte überall im Land.",
    ]


def test_a_sentence_is_released_when_its_end_is_certain() -> None:
    cutter = TextCutter("sentence")
    assert cutter.feed("Das ist ein Satz.") == []  # a decimal number could follow
    assert cutter.feed(" Und der nächste Satz") == ["Das ist ein Satz."]
    assert cutter.flush() == ["Und der nächste Satz."]


def test_a_paragraph_is_released_at_its_blank_line_and_whole_at_the_end() -> None:
    paragraphs = TextCutter("paragraph")
    assert paragraphs.feed("Absatz eins hier.\n") == []
    assert paragraphs.feed("\nAbsatz zwei") == ["Absatz eins hier."]
    assert paragraphs.flush() == ["Absatz zwei"]
    whole = TextCutter("whole")
    assert whole.feed("Absatz eins.\n\nAbsatz zwei.") == []
    assert whole.flush() == ["Absatz eins.\n\nAbsatz zwei."]


def test_the_unit_may_be_set_after_the_first_text() -> None:
    cutter = TextCutter()
    assert cutter.feed("Erster Satz hier mit Worten. Zweiter Satz folgt danach, noch ein Stück") == []
    assert cutter.set_unit("sentence") == ["Erster Satz hier mit Worten."]
    assert cutter.feed(" und weiter.") == []
    assert cutter.flush() == ["Zweiter Satz folgt danach, noch ein Stück und weiter."]


def test_the_unit_is_set_once_and_must_be_valid() -> None:
    cutter = TextCutter("whole")
    with pytest.raises(RuntimeError, match="already set"):
        cutter.set_unit("sentence")
    with pytest.raises(ValueError, match="speech unit"):
        TextCutter("word")  # type: ignore[arg-type]
    with pytest.raises(RuntimeError, match="not set"):
        TextCutter().flush()


# ── Look-ahead of the unit "sentence" ───────────────────────────────

FIRST = "Das ist der erste Satz."
SECOND = "Hier kommt der zweite Satz."
THIRD = "Und dies ist der dritte Satz."
# A sentence end is certain when more than 10 characters follow it (and a period needs a capital after it)
TAIL = " Nächster Anfang"


def split_text_with(text: str, immediate: int) -> list[str]:
    cutter = TextCutter("sentence", immediate_sentences=immediate)
    return cutter.feed(text) + cutter.flush()


def test_the_first_sentence_goes_at_once_the_second_waits_for_the_third() -> None:
    cutter = TextCutter("sentence")
    assert cutter.feed(FIRST) == []  # nothing follows it yet
    assert cutter.feed(" Hier kommt") == [FIRST]  # complete: it goes, although the next one is not even there
    assert cutter.feed(" der zweite Satz.") == []
    assert cutter.feed(f" {THIRD}") == []  # the second is complete now, but it waits for its successor
    assert cutter.feed(" Vierter Satz hier") == [SECOND]  # the third is complete: the second goes
    assert cutter.flush() == [THIRD, "Vierter Satz hier."]


def test_the_second_sentence_goes_at_flush_if_no_third_comes() -> None:
    cutter = TextCutter("sentence")
    assert cutter.feed(f"{FIRST} {SECOND}{TAIL}") == [FIRST]
    assert cutter.flush() == [f"{SECOND}{TAIL}."]


def test_a_short_ending_is_joined_to_its_unreleased_predecessor() -> None:
    cutter = TextCutter("sentence")
    assert cutter.feed(f"{FIRST} {SECOND} Und du?") == [FIRST]
    assert cutter.flush() == [f"{SECOND} Und du?"]
    assert split_texts(f"{FIRST} Ja?", "sentence") == [f"{FIRST} Ja?"]  # the first is not out yet either


def test_a_short_ending_stays_alone_if_its_predecessor_is_out() -> None:
    cutter = TextCutter("sentence")
    assert cutter.feed(f"{FIRST}{TAIL}") == [FIRST]
    assert cutter.feed(" Ja?") == []
    assert cutter.flush() == [f"{TAIL.strip()} Ja?"]  # joined with what came after; a lone "Ja?" is tested below
    alone = TextCutter("sentence")
    assert alone.feed(f"{FIRST} Hier kommt der Rest davon.") == [FIRST]
    assert alone.flush() == ["Hier kommt der Rest davon."]
    assert split_texts("Und du?", "sentence") == ["Und du?"]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (f"{FIRST}{TAIL}", {0: [], 1: [FIRST], 2: [FIRST]}),
        (f"{FIRST} {SECOND}{TAIL}", {0: [FIRST], 1: [FIRST], 2: [FIRST, SECOND]}),
    ],
)
@pytest.mark.parametrize("immediate", [0, 1, 2])
def test_the_number_of_immediately_released_sentences_is_a_parameter(
    text: str, expected: dict[int, list[str]], immediate: int,
) -> None:
    cutter = TextCutter("sentence", immediate_sentences=immediate)
    released = cutter.feed(text)
    assert released == expected[immediate]
    assert released + cutter.flush() == split_text_with(text, immediate)


def test_with_no_immediate_sentence_the_first_waits_for_the_second() -> None:
    cutter = TextCutter("sentence", immediate_sentences=0)
    assert cutter.feed(f"{FIRST}{TAIL}") == []
    assert cutter.feed(" bringt noch einen vollen Satz. Dann Ende hier") == [FIRST]


def test_the_default_is_the_named_constant() -> None:
    from tts_suite import splitting

    assert splitting.SENTENCES_RELEASED_IMMEDIATELY == 1
    cutter = TextCutter("sentence")
    assert cutter.feed(f"{FIRST}{TAIL}") == [FIRST]  # one sentence at once


def test_look_ahead_leaves_paragraph_and_whole_alone() -> None:
    paragraphs = TextCutter("paragraph", immediate_sentences=0)
    assert paragraphs.feed("Absatz eins hier.\n\nAbsatz zwei") == ["Absatz eins hier."]


@pytest.mark.parametrize("immediate", [0, 1, 2])
@pytest.mark.parametrize("text", TEXTS + [f"{FIRST} {SECOND} Und du?", f"{FIRST} {SECOND} {THIRD} Ja."])
def test_pieces_anywhere_give_the_same_units_with_any_look_ahead(text: str, immediate: int) -> None:
    expected = split_text_with(text, immediate)
    for size in range(1, 14):
        cutter = TextCutter("sentence", immediate_sentences=immediate)
        units = [u for start in range(0, len(text), size) for u in cutter.feed(text[start:start + size])]
        assert units + cutter.flush() == expected, f"piece size {size}"


def test_sentences_in_front_of_a_code_block_that_is_still_open_are_released() -> None:
    cutter = TextCutter("sentence")
    released = cutter.feed(
        "Erster Satz hier mit Worten. Zweiter Satz hier auch noch. Hier kommt Code:\n\n```python\nx = 1\n",
    )
    assert released == ["Erster Satz hier mit Worten.", "Zweiter Satz hier auch noch."]
    assert cutter.feed("```\n\nDanach geht es mit Worten weiter. Und noch ein Satz.") == [
        "Hier kommt Code:", "```python. x = 1.",
    ]


def test_a_code_block_that_closes_later_gives_the_same_units_as_the_finished_text() -> None:
    text = "Erster Satz hier mit Worten. Zweiter Satz hier auch noch. Hier kommt Code:\n\n```python\nx = 1\n```\n\nDanach geht es mit Worten weiter."
    expected = split_text(text, "sentence")
    for size in range(1, 20):
        cutter = UnitCutter("sentence")
        units = [u for start in range(0, len(text), size) for u in cutter.feed(text[start:start + size])]
        assert units + cutter.flush() == expected, f"piece size {size}"


# ── Paragraph boundaries ────────────────────────────────────────────


def flags(units: list[CutUnit]) -> list[tuple[str, bool]]:
    return [(unit.text, unit.paragraph_start) for unit in units]


def test_a_paragraph_unit_knows_whether_a_blank_line_precedes_it() -> None:
    assert flags(split_text("Eins hier.\n\nZwei hier.\n\n\nDrei hier", "paragraph")) == [
        ("Eins hier.", False), ("Zwei hier.", True), ("Drei hier", True),
    ]


def test_a_sentence_after_a_blank_line_begins_a_paragraph() -> None:
    text = "Erster Satz hier mit Worten. Zweiter Satz folgt danach noch.\n\nDritter Satz steht hier jetzt. Vierter Satz ist der letzte."
    assert flags(split_text(text, "sentence")) == [
        ("Erster Satz hier mit Worten.", False),
        ("Zweiter Satz folgt danach noch.", False),
        ("Dritter Satz steht hier jetzt.", True),
        ("Vierter Satz ist der letzte.", False),
    ]


def test_a_heading_and_an_introduction_to_a_list_end_their_paragraph_too() -> None:
    assert flags(split_text("Eine kurze Überschrift hier\n\nDer Text danach hat mehrere Wörter.", "sentence")) == [
        ("Eine kurze Überschrift hier.", False), ("Der Text danach hat mehrere Wörter.", True),
    ]
    assert flags(split_text("Hier kommt die Liste der Dinge:\n\nDanach folgt ein Absatz mit mehreren Wörtern drin.", "sentence")) == [
        ("Hier kommt die Liste der Dinge:", False), ("Danach folgt ein Absatz mit mehreren Wörtern drin.", True),
    ]


def test_a_single_line_break_is_no_paragraph_boundary() -> None:
    assert flags(split_text("Eine kurze Überschrift hier\nDer Text danach hat mehrere Wörter.", "sentence")) == [
        ("Eine kurze Überschrift hier.", False), ("Der Text danach hat mehrere Wörter.", False),
    ]


def test_whole_is_one_unit_without_a_boundary() -> None:
    assert flags(split_text("Eins hier.\n\nZwei hier.", "whole")) == [("Eins hier.\n\nZwei hier.", False)]


def test_a_short_sentence_joined_to_the_next_one_keeps_its_own_boundary() -> None:
    assert flags(split_text("Genug Worte stehen hier drin.\n\nJa. Das ist ein längerer Satz hier.", "sentence")) == [
        ("Genug Worte stehen hier drin.", False), ("Ja. Das ist ein längerer Satz hier.", True),
    ]


@pytest.mark.parametrize("immediate", [0, 1, 2])
@pytest.mark.parametrize("text", TEXTS)
def test_pieces_anywhere_give_the_same_boundaries_with_any_look_ahead(text: str, immediate: int) -> None:
    whole = UnitCutter("sentence", immediate_sentences=immediate)
    expected = whole.feed(text) + whole.flush()
    for size in range(1, 14):
        cutter = UnitCutter("sentence", immediate_sentences=immediate)
        units = [u for start in range(0, len(text), size) for u in cutter.feed(text[start:start + size])]
        assert units + cutter.flush() == expected, f"piece size {size}"


def test_chinese_and_japanese_sentences_end_at_their_full_width_marks() -> None:
    text = "今天天气很好，我们去公园散步吧。你觉得怎么样？我觉得非常好！"
    assert split_texts(text, "sentence") == ["今天天气很好，我们去公园散步吧。", "你觉得怎么样？", "我觉得非常好！"]
    assert split_texts("これはテストです。もう一つの文もここにあります。", "sentence") == [
        "これはテストです。", "もう一つの文もここにあります。",
    ]


def test_a_very_short_chinese_sentence_goes_to_the_next() -> None:
    assert split_texts("好。今天天气非常好我们走吧。", "sentence") == ["好。今天天气非常好我们走吧。"]


def test_abbreviations_of_the_other_languages_do_not_end_a_sentence() -> None:
    assert split_texts("Le Dr. Martin est arrivé hier soir. Nous avons parlé longtemps.", "sentence") == [
        "Le Dr. Martin est arrivé hier soir.", "Nous avons parlé longtemps.",
    ]
    assert split_texts("Он купил хлеб, молоко и т.д. Потом он пошёл домой.", "sentence") == [
        "Он купил хлеб, молоко и т.д. Потом он пошёл домой.",
    ]


def test_the_suite_speaks_all_ten_languages() -> None:
    from tts_suite.i18n import supported_languages, translate

    assert supported_languages() == {"de", "en", "fr", "it", "es", "pt", "ru", "zh", "ja", "ko"}
    for language in supported_languages():
        assert translate("tts_switch_engine", language, target="X")
        assert "3" in translate("tts_hint_list", language, items="3")


def test_is_unit_narrows_a_value_from_outside() -> None:
    assert all(is_unit(unit) for unit in SPEECH_UNITS)
    assert not is_unit("word") and not is_unit(None)


@pytest.mark.parametrize("text, expected", [
    ("Das ist einfach so. Dann gehen wir nach Hause.", ["Das ist einfach so.", "Dann gehen wir nach Hause."]),
    ("Ich weiß es. Dann gehen wir nach Hause.", ["Ich weiß es.", "Dann gehen wir nach Hause."]),
    ("Wir haben Brot, Käse, Wurst usw. Dann gehen wir heim.", ["Wir haben Brot, Käse, Wurst usw.", "Dann gehen wir heim."]),
    ("We bought bread, cheese, ham etc. Then we went home.", ["We bought bread, cheese, ham etc.", "Then we went home."]),
    ("I said no. Then he left the room quickly.", ["I said no.", "Then he left the room quickly."]),
    ("Yes, I really do. Then we can start.", ["Yes, I really do.", "Then we can start."]),
])
def test_an_abbreviation_that_is_a_word_or_closes_a_list_ends_the_sentence_before_a_capital(
    text: str, expected: list[str],
) -> None:
    assert split_texts(text, "sentence") == expected


@pytest.mark.parametrize("text", [
    "Es gab Brot usw. und dazu viel Käse für alle Gäste.",  # lowercase continues the sentence
    "Das ist so. dann gehen wir nach Hause und schlafen.",
    "Fragen Sie Dr. Müller bitte jetzt noch einmal und sofort.",
    "Das steht in Nr. Fünf der Liste und ist wichtig genug.",
    "Wir nehmen z. B. Äpfel, Birnen u. a. Früchte mit nach Hause.",
    "Die Firma ist ggf. Eigentümer des Hauses und zahlt die Steuern.",
])
def test_the_other_abbreviations_still_end_no_sentence(text: str) -> None:
    assert len(split_texts(text, "sentence")) == 1


def test_a_sentence_final_abbreviation_waits_in_the_stream_for_the_next_word() -> None:
    cutter = TextCutter("sentence")
    pieces = ("Wir haben Brot, Käse usw.", " Dann", " gehen wir nach Hause und schlafen. Gute", " Nacht euch allen zusammen.")
    assert [cutter.feed(piece) for piece in pieces] == [[], [], ["Wir haben Brot, Käse usw."], []]
    assert cutter.flush() == ["Dann gehen wir nach Hause und schlafen.", "Gute Nacht euch allen zusammen."]


@pytest.mark.parametrize("text, expected", [
    ("Er belegte den 3. Platz im Rennen heute.", ["Er belegte den 3. Platz im Rennen heute."]),
    ("Sie kam am 3. Tag nach Hause zurück und schlief.", ["Sie kam am 3. Tag nach Hause zurück und schlief."]),
    ("Das war zum 1. Mal der Fall in diesem Jahr.", ["Das war zum 1. Mal der Fall in diesem Jahr."]),
    ("Wir haben dem 2. Sieger gratuliert und Blumen gebracht.", ["Wir haben dem 2. Sieger gratuliert und Blumen gebracht."]),
    # no marker in front: the period ends the sentence
    ("Er wurde 3. Dann kam der Zweite ins Ziel.", ["Er wurde 3.", "Dann kam der Zweite ins Ziel."]),
    ("Er wurde Dritter, sie wurde 3. Dann kam Frau Meier.", ["Er wurde Dritter, sie wurde 3.", "Dann kam Frau Meier."]),
    ("In der Halle sind es 12. Dann kam der Rest der Gruppe.", ["In der Halle sind es 12.", "Dann kam der Rest der Gruppe."]),
    # the marker belongs to the word, not to the end of another one
    ("Alles in allem hatten wir Glück beim Sieden 3. Dann ging es heim.", ["Alles in allem hatten wir Glück beim Sieden 3.", "Dann ging es heim."]),
    # English writes no ordinal period
    ("She finished 3. Then the others came in behind her.", ["She finished 3.", "Then the others came in behind her."]),
])
def test_an_ordinal_after_an_article_or_preposition_is_no_sentence_end(text: str, expected: list[str]) -> None:
    assert split_texts(text, "sentence") == expected


def test_an_ordinal_before_a_noun_in_the_stream_is_not_cut() -> None:
    cutter = TextCutter("sentence")
    pieces = ("Er belegte den 3.", " Platz im Rennen heute", " und ging dann nach Hause. Das war es.")
    assert [cutter.feed(piece) for piece in pieces] == [[], [], ["Er belegte den 3. Platz im Rennen heute und ging dann nach Hause."]]
    assert cutter.flush() == ["Das war es."]
