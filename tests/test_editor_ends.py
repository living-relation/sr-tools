"""The editor's server ends by itself once its page is closed, so SR Tools can update itself (ADR-159)."""
import socket
import threading
import time

import pytest

from drawing_editor import server as srv


class Ses:
    dirty = False

    def can_view(self):
        return True


def test_ends_a_minute_after_the_last_page_closes_not_on_a_reload():
    now = [0.0]
    w = srv.PageWatch(clock=lambda: now[0])
    w.opened()
    now[0] = 1e6
    assert not w.over(False)
    w.closed()
    now[0] += 30
    w.opened()              # a reload
    now[0] += 100
    assert not w.over(False)
    w.closed()
    now[0] += 61
    assert w.over(False)


def test_unsaved_changes_that_are_in_no_file_stay_in_memory_for_hours():
    now = [0.0]
    w = srv.PageWatch(clock=lambda: now[0])
    w.opened()
    w.closed()
    now[0] = 599
    assert not w.over(True)
    now[0] = 11 * 3600
    assert w.over(True) and not w.over(True, in_memory=True)
    now[0] = 12 * 3600
    assert w.over(True, in_memory=True)


def test_a_slow_browser_gets_ten_minutes():
    now = [0.0]
    w = srv.PageWatch(clock=lambda: now[0])
    now[0] = 599
    assert not w.over(False)
    now[0] = 600
    assert w.over(False)


def test_a_real_connection_keeps_the_server_and_closing_it_ends_the_server_but_not_during_a_command(monkeypatch):
    monkeypatch.setattr(srv.PageWatch, 'BEAT_S', 0.02)
    monkeypatch.setattr(srv.PageWatch, 'GRACE_S', 0.1)
    httpd = srv.make_server(Ses(), 0)
    serving = threading.Thread(target=httpd.serve_forever)
    serving.start()
    page = socket.create_connection(httpd.server_address)
    page.sendall(b'GET /api/alive HTTP/1.0\r\n\r\n')
    assert b'text/event-stream' in page.recv(400)
    threading.Thread(target=srv.end_when_closed, args=(httpd, Ses(), 0.02), daemon=True).start()
    time.sleep(0.4)
    assert serving.is_alive()
    with httpd.busy:                # a command is running
        page.close()
        time.sleep(0.6)
        assert serving.is_alive()
    serving.join(5)
    assert not serving.is_alive()
    httpd.server_close()


@pytest.mark.parametrize('kept, update, hours, ends', [
    (True, False, 0, True), (None, False, 0, False), (None, True, 0, True), (None, False, 12, True)])
def test_a_closed_drawing_gives_its_memory_back_after_ten_minutes_and_keeps_the_unsaved_changes(kept, update, hours, ends):
    """Eight closed drawings held 5 GB on the work PC (2026-12-27): each stayed 12 hours for changes that were not saved."""
    now = [0.0]
    w = srv.PageWatch(clock=lambda: now[0])
    w.opened()
    assert not w.over(True)                                     # a page is open: never
    w.closed()
    asked, looks = [], []

    class Unsaved(Ses):
        dirty = True

        def keep_unsaved(self):
            asked.append(now[0])
            return kept

    class Httpd:
        busy, page, down = threading.Lock(), w, 0

        def shutdown(self):
            Httpd.down += 1

    class Enough(Exception):
        pass

    def sleep(_s):
        looks.append(1)
        now[0] = {1: 599, 2: 600 + hours * 3600}.get(len(looks), now[0])
        if len(looks) > 3:
            raise Enough()
    try:
        srv.end_when_closed(Httpd(), Unsaved(), 0, sleep=sleep, update_waiting=lambda: update)
    except Enough:
        pass
    assert Httpd.down == (1 if ends else 0) and min(asked) >= 600


def test_kept_changes_come_back_once_and_never_over_a_newer_save(tmp_path):
    import os
    from drawing_editor import docio
    from sheet2d.sample import build_sample
    path = str(tmp_path / 'PRT-0001 PLATE.srdrawing')
    doc = build_sample()
    docio.save(doc, path)
    changed = dict(doc, properties=dict(doc['properties'], title='CHANGED'))
    assert docio.keep_unsaved(changed, path) == path + '.unsaved'
    assert docio.open_file(path)['document']['properties'].get('title') != 'CHANGED'      # the drawing is untouched
    assert docio.take_unsaved(path)['document']['properties']['title'] == 'CHANGED'
    assert docio.take_unsaved(path) is None and not os.path.exists(path + '.unsaved')
    docio.keep_unsaved(changed, path)
    os.utime(path, (os.path.getmtime(path) + 60,) * 2)           # saved again after the changes were kept
    assert docio.take_unsaved(path) is None
