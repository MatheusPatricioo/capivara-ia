"""TikTok-style captions in the ASS format, which ffmpeg burns into the video with libass.

Each block shows 2 to 4 words in a big, rounded font, white with a thick dark outline, and
the word being said in yellow. ASS draws on a stage the size of the video (PlayResX/Y), so
the sizes and margins below are real pixels of the 1080x1920 frame.
"""

from studio.captions import Word
from studio.safe_area import FRAME_HEIGHT, FRAME_WIDTH, LEFT_MARGIN, REELS_BOTTOM_BAND, RIGHT_MARGIN

FONT_NAME = "Nunito Black"
FONT_SIZE = 108
OUTLINE_PX = 8
SHADOW_PX = 3
# Space between the bottom of the text and Reels' bottom band, for the outline and shadow.
BOTTOM_CLEARANCE = 40
STYLE_NAME = "TikTok"
# libass wraps a line by the width of its letters, without the outline and the shadow,
# so the side margins step this much inside the free area to keep them in it too.
EDGE_CLEARANCE = OUTLINE_PX + SHADOW_PX + 1

# ASS colors are &HAABBGGRR: alpha (00 = opaque) and then blue, green, red.
WHITE = "&H00FFFFFF"
DARK_OUTLINE = "&H00141414"
SOFT_SHADOW = "&H96000000"
HIGHLIGHT = "&H0000D4FF"
"""#FFD400, a warm yellow, read as BGR."""

CENTISECONDS_PER_SECOND = 100
SECONDS_PER_MINUTE = 60
MINUTES_PER_HOUR = 60


def build_ass(blocks: list[list[Word]]) -> str:
    """The whole .ass file: one event per word, each showing its block with that word lit."""
    events = [
        _dialogue(start, end, _block_text(block, lit_index))
        for block in blocks
        for lit_index, (start, end) in enumerate(_highlight_spans(block))
    ]
    return _header() + "\n".join(events) + "\n"


def _highlight_spans(block: list[Word]) -> list[tuple[float, float]]:
    """A word stays lit until the next one starts, so the highlight never blinks off in
    the short gaps between words; the last one stays lit until the block ends."""
    return [
        (word.start, block[index + 1].start if index + 1 < len(block) else word.end)
        for index, word in enumerate(block)
    ]


def _block_text(block: list[Word], lit_index: int) -> str:
    return " ".join(
        f"{{\\c{HIGHLIGHT}&}}{_escaped(word.text)}{{\\c{WHITE}&}}"
        if index == lit_index
        else _escaped(word.text)
        for index, word in enumerate(block)
    )


def _escaped(text: str) -> str:
    """Braces start override tags and a backslash starts a command in ASS: a caption
    must never turn into formatting by accident."""
    return text.replace("\\", "/").replace("{", "(").replace("}", ")")


def _dialogue(start: float, end: float, text: str) -> str:
    return f"Dialogue: 0,{_ass_time(start)},{_ass_time(end)},{STYLE_NAME},,0,0,0,,{text}"


def _header() -> str:
    margin_bottom = REELS_BOTTOM_BAND + BOTTOM_CLEARANCE
    margin_left = LEFT_MARGIN + EDGE_CLEARANCE
    margin_right = RIGHT_MARGIN + EDGE_CLEARANCE
    return f"""[Script Info]
ScriptType: v4.00+
PlayResX: {FRAME_WIDTH}
PlayResY: {FRAME_HEIGHT}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, \
Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, \
Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: {STYLE_NAME},{FONT_NAME},{FONT_SIZE},{WHITE},{WHITE},{DARK_OUTLINE},{SOFT_SHADOW},\
0,0,0,0,100,100,0,0,1,{OUTLINE_PX},{SHADOW_PX},2,{margin_left},{margin_right},{margin_bottom},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def _ass_time(seconds: float) -> str:
    """H:MM:SS.cc, with centiseconds."""
    total_centiseconds = round(seconds * CENTISECONDS_PER_SECOND)
    whole_seconds, centiseconds = divmod(total_centiseconds, CENTISECONDS_PER_SECOND)
    whole_minutes, second = divmod(whole_seconds, SECONDS_PER_MINUTE)
    hour, minute = divmod(whole_minutes, MINUTES_PER_HOUR)
    return f"{hour}:{minute:02d}:{second:02d}.{centiseconds:02d}"
