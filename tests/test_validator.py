from ttml_downloader.validator import has_word_timing, is_valid_ttml, timing_kind

WORD_TTML = """<tt xmlns="http://www.w3.org/ns/ttml">
  <body><div>
    <p begin="1.0" end="3.0">
      <span begin="1.0" end="1.5">Hello</span>
      <span begin="1.5" end="3.0">world</span>
    </p>
  </div></body>
</tt>"""

LINE_TTML = """<tt xmlns="http://www.w3.org/ns/ttml">
  <body><div><p begin="1.0" end="3.0">Hello world</p></div></body>
</tt>"""


def test_valid_ttml():
    t = '<tt xmlns="http://www.w3.org/ns/ttml"><body><div><p>Hello</p></div></body></tt>'
    assert is_valid_ttml(t) is True


def test_invalid():
    assert is_valid_ttml("") is False
    assert is_valid_ttml("<html></html>") is False
    assert is_valid_ttml("<tt></tt>") is False  # no p/span


def test_word_timing_detected():
    assert timing_kind(WORD_TTML) == "word"
    assert has_word_timing(WORD_TTML) is True
    assert is_valid_ttml(WORD_TTML, require_word=True) is True


def test_line_timing_is_not_word():
    assert timing_kind(LINE_TTML) == "line"
    assert has_word_timing(LINE_TTML) is False
    assert is_valid_ttml(LINE_TTML) is True
    assert is_valid_ttml(LINE_TTML, require_word=True) is False


def test_plain_ttml_is_not_word():
    t = '<tt xmlns="http://www.w3.org/ns/ttml"><body><div><p>Hello</p></div></body></tt>'
    assert timing_kind(t) == "plain"
    assert is_valid_ttml(t, require_word=True) is False
