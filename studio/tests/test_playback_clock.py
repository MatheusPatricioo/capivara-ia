from studio.playback_clock import ClockReading, parse_clip_seconds, playback_started_at


def test_reads_the_clip_time_of_a_video_only_status_line() -> None:
    assert parse_clip_seconds("   1.23 M-V:  0.001 fd=   0 aq=    0KB vq=  540KB") == 1.23


def test_reads_the_clip_time_of_a_status_line_with_sound() -> None:
    assert parse_clip_seconds("  12.50 A-V: -0.004 fd=   1 aq=   20KB vq=  300KB") == 12.5


def test_a_status_line_before_the_first_frame_has_no_time() -> None:
    assert parse_clip_seconds("    nan M-V:    nan fd=   0 aq=    0KB vq=  497KB") is None


def test_other_lines_have_no_time() -> None:
    assert parse_clip_seconds("Input #0, mov,mp4,m4a, from 'clip.mp4':") is None


def test_the_earliest_estimate_is_when_playback_started() -> None:
    readings = [ClockReading(10.50, 0.40), ClockReading(10.62, 0.50), ClockReading(10.70, 0.55)]

    assert playback_started_at(readings) == 10.10


def test_without_readings_the_start_is_unknown() -> None:
    assert playback_started_at([]) is None
