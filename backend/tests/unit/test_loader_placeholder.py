"""Until real loading exists, the loader must start, say so, and finish without error."""

import logging

from loader.run import main


def test_placeholder_loader_finishes_successfully(caplog):
    with caplog.at_level(logging.INFO):
        exit_code = main()

    assert exit_code == 0
    assert "nothing to load yet" in caplog.text.lower()
