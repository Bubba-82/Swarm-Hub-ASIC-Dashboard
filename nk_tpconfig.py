"""Board test-point data: the one build-time switch for Bitmain-guide-derived values.

BITMAIN_VALUES = False (the default, and the setting for every build) means link-only: Bitmain guide entries show the
page reference and the link to the guide, and no figure copied from it. Design-file and community values are unaffected.

Setting it to True only has an effect when the separate overlay module ``nk_tpdata_bitmain`` is also present (it is not
part of this source tree; see docs/BOARD_TEST_POINTS.md). Removing the overlay module drops every Bitmain-derived value in
one step; the app then falls back to link-only by itself, whatever this switch says."""

BITMAIN_VALUES = False
