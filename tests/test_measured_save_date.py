"""A save of values the app measured is not an edit of the user's: it never outranks another computer's edit."""

from dataclasses import replace

import pytest

from negpy.desktop.session import DesktopSessionManager
from negpy.infrastructure.storage.repository import StorageRepository
from negpy.services.assets.sidecar import NO_USER_EDIT_AT


@pytest.fixture
def session(tmp_path):
    repo = StorageRepository(str(tmp_path / "edits.db"), str(tmp_path / "settings.db"))
    repo.initialize()
    s = DesktopSessionManager(repo)
    s.state.uploaded_files = [{"name": n, "path": str(tmp_path / n), "hash": h} for n, h in (("a.tif", "ha"), ("b.tif", "hb"))]
    s.select_file(0)
    return s


def _measured(session):
    cfg = session.state.config
    return replace(cfg, process=replace(cfg.process, local_floors=(0.1, 0.2, 0.3), local_ceils=(1.0, 1.1, 1.2)))


def _edited(session):
    cfg = session.state.config
    return replace(cfg, exposure=replace(cfg.exposure, density=1.5))


def test_a_measured_save_of_a_new_frame_is_dated_as_no_edit(session):
    session.update_config(_measured(session), persist=True, render=False, record_history=False, measured=True)
    session.select_file(1)

    assert session.repo.load_file_settings("ha").process.local_floors == (0.1, 0.2, 0.3)
    assert session.repo.load_file_updated_at("ha") == NO_USER_EDIT_AT


def test_a_measured_save_keeps_the_date_of_the_edit(session):
    session.repo.save_file_settings("ha", session.state.config, file_path="a.tif", updated_at=200.0)

    session.update_config(_measured(session), persist=True, render=False, record_history=False, measured=True)
    session.select_file(1)

    assert session.repo.load_file_updated_at("ha") == 200.0


def test_an_edit_after_a_measured_save_is_dated_now(session):
    session.update_config(_measured(session), persist=True, render=False, record_history=False, measured=True)

    session.update_config(_edited(session), persist=True)

    assert session.repo.load_file_updated_at("ha") > 0.0


def test_a_measured_change_is_saved_on_leaving_the_frame_as_no_edit(session):
    session.state.config = _measured(session)
    session.note_measured_change()

    session.select_file(1)

    assert session.repo.load_file_settings("ha").process.local_floors == (0.1, 0.2, 0.3)
    assert session.repo.load_file_updated_at("ha") == NO_USER_EDIT_AT
    assert session.repo.load_file_updated_at("hb") is None
