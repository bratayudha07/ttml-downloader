from ttml_downloader.validator import is_valid_ttml


def test_valid_ttml():
    t = '<tt xmlns="http://www.w3.org/ns/ttml"><body><div><p>Hello</p></div></body></tt>'
    assert is_valid_ttml(t) is True


def test_invalid():
    assert is_valid_ttml("") is False
    assert is_valid_ttml("<html></html>") is False
    assert is_valid_ttml("<tt></tt>") is False  # no p/span
