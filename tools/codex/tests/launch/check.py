"""Require visible application text, not just a live process or a status bar."""
from pathlib import Path
import re
import subprocess
import sys


def read(image):
    # Do not print raw OCR output. In particular, never emit an unexpected screen.
    text = subprocess.check_output(['tesseract', image, 'stdout', '-l', 'eng', '--psm', '6'],
                                   text=True, timeout=60)
    return re.sub('[^a-z]', '', text.lower())


def check(image, phrases):
    text = read(image)
    if not all(re.sub('[^a-z]', '', p.lower()) in text for p in phrases):
        raise ValueError('Missing expected title or content on ' + image.name)
    print('Confirmed visible title and expected message on', image.name)


if __name__ == '__main__':
    folder = Path(sys.argv[1])
    for prefix in ('no-group', 'group', 'team'):
        for suffix in ('', '-second'):
            check(folder/(prefix + suffix + '.png'), ['Lunelle Codex', 'diagnostic build', 'Telegram', 'environment'])
    check(folder/'private.png', ['Lunelle Codex', 'diagnostic build', 'Telegram', 'environment'])
    check(folder/'unavailable.png', ['Lunelle Codex', 'storage is unavailable', 'signing team', 'preserve'])
