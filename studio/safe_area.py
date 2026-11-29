"""Where captions can go in a vertical 1080x1920 video without the apps covering them.

Instagram Reels draws its caption, profile and buttons over the bottom 670 px (and 250 px
at the top); TikTok puts its buttons in a column on the right and its caption at the
bottom. The free area is what both leave clear.
"""

from dataclasses import dataclass

FRAME_WIDTH = 1080
FRAME_HEIGHT = 1920

REELS_TOP_BAND = 250
REELS_BOTTOM_BAND = 670
LEFT_MARGIN = 80
# TikTok's like, comment and share buttons sit in the last ~150 px on the right.
RIGHT_MARGIN = 170


@dataclass(frozen=True)
class Box:
    left: int
    top: int
    right: int
    bottom: int

    def contains(self, other: "Box") -> bool:
        return (
            self.left <= other.left
            and self.top <= other.top
            and other.right <= self.right
            and other.bottom <= self.bottom
        )


CAPTION_SAFE_AREA = Box(
    left=LEFT_MARGIN,
    top=REELS_TOP_BAND,
    right=FRAME_WIDTH - RIGHT_MARGIN,
    bottom=FRAME_HEIGHT - REELS_BOTTOM_BAND,
)
