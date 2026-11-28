"""Test helper: the TI-89 Titanium Home toolbar's labels for faked screenshots.

On the real 89 (OS 3.10) the labels between the toolbar's dividers are solid text; while a
program runs they are greyed (dotted). data_bridge.ti89_home_state tells the two apart by
counting side-by-side dark pixel pairs, so a faked Home screen needs solid labels."""

TABS_89 = (0, 20, 49, 66, 87, 113, 144, 159)


def draw_labels_89(dot, greyed=False):
    """dot(x, y) darkens one pixel. Two rows of label 'text' in each toolbar tab: solid runs, or
    every other pixel when greyed (a running program)."""
    for a, b in zip(TABS_89, TABS_89[1:]):
        for y in (5, 9):
            for x in range(a + 3, b - 2):
                if not greyed or (x + y) % 2 == 0:
                    dot(x, y)
