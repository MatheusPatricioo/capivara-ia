from pathlib import Path

import pytest

from studio.clip_folder import ClipFolder, resolve_clip_folder


@pytest.fixture
def folder(tmp_path: Path) -> ClipFolder:
    return ClipFolder(tmp_path / "reels-2026-11-29-153012.mp4", tmp_path / "clipes")


def test_lives_in_a_folder_named_after_the_clip(folder: ClipFolder, tmp_path: Path) -> None:
    assert folder.path == tmp_path / "clipes" / "reels-2026-11-29-153012"


def test_the_first_take_is_number_one(folder: ClipFolder) -> None:
    assert folder.next_take_path().name == "narracao-take-1.wav"


def test_a_new_take_follows_the_highest_one(folder: ClipFolder) -> None:
    folder.create()
    (folder.path / "narracao-take-1.wav").touch()
    (folder.path / "narracao-take-3.wav").touch()

    assert folder.next_take_path().name == "narracao-take-4.wav"


def test_other_files_do_not_count_as_takes(folder: ClipFolder) -> None:
    folder.create()
    (folder.path / "narracao.wav").touch()

    assert folder.next_take_path().name == "narracao-take-1.wav"


def test_a_clip_folder_can_be_given_instead_of_the_clip(tmp_path: Path) -> None:
    clip_dir = tmp_path / "outra-pasta" / "reels-1"
    clip_dir.mkdir(parents=True)

    folder = resolve_clip_folder(clip_dir, tmp_path / "clipes")

    assert (folder.path, folder.clip_path) == (clip_dir, tmp_path / "outra-pasta" / "reels-1.mp4")


def test_a_clip_maps_to_its_folder_in_the_clips_dir(tmp_path: Path) -> None:
    folder = resolve_clip_folder(tmp_path / "reels-1.mp4", tmp_path / "clipes")

    assert folder.path == tmp_path / "clipes" / "reels-1"
