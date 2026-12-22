import time

from resources.lib import onair, teletext

NOW = int(time.time())


def entries(count, with_guide=True):
    out = []
    for n in range(1, count + 1):
        progs = [[NOW - 600, NOW + 600, "Telegiornale della sera con titolo molto lungo molto lungo", ""],
                 [NOW + 600, NOW + 3600, "Film", ""]] if with_guide else []
        out.append({"number": n, "name": "Canale %d" % n, "channel": {"name": "C%d" % n, "url": "http://c/%d" % n},
                    "programmes": progs})
    return out


def test_pages_and_labels():
    assert teletext.page_count(entries(0)) == 1 and teletext.page_count(entries(14)) == 1
    assert teletext.page_count(entries(15)) == 2 and teletext.page_count(entries(29)) == 3
    assert teletext.page_label(0) == "P100" and teletext.page_label(2) == "P102"
    assert teletext.clamp(9, entries(15)) == 1 and teletext.clamp(-3, entries(15)) == 0


def test_rows_are_uppercase_and_cut():
    rows = teletext.rows_for_page(entries(20), 0, NOW)
    assert len(rows) == 14 and rows[0]["number"] == "1" and rows[0]["name"] == "CANALE 1"
    assert rows[0]["now"].startswith(onair.clock(NOW - 600)) and len(rows[0]["now"]) <= teletext.WIDTH_NOW
    assert rows[0]["now"].endswith("…") and rows[0]["next"].endswith("FILM")
    assert len(teletext.rows_for_page(entries(20), 1, NOW)) == 6
    nog = teletext.rows_for_page(entries(2, with_guide=False), 0, NOW)[0]
    assert nog["now"] == "--:--" and nog["next"] == ""


def test_moves_wrap_between_pages():
    e = entries(20)
    assert teletext.move(0, 0, "down", e, NOW) == (0, 1)
    assert teletext.move(0, 13, "down", e, NOW) == (1, 0)       # past the last row: next page
    assert teletext.move(1, 5, "down", e, NOW) == (0, 0)        # and round again
    assert teletext.move(0, 0, "up", e, NOW) == (1, 5)
    assert teletext.move(1, 0, "up", e, NOW) == (0, 13)
    assert teletext.move(0, 10, "right", e, NOW) == (1, 5)      # row kept inside the shorter page
    assert teletext.move(1, 3, "left", e, NOW) == (0, 3)
    assert teletext.move(0, 0, "left", entries(5), NOW) is None  # one page only
    assert teletext.move(0, 0, "up", entries(5), NOW) is None
    assert teletext.move(0, 0, "bogus", e, NOW) is None
