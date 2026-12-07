"""Astral Age sprint entrypoint.

Copies the rendered keyframes still beside this script into the
bounty output directory as the submission image.
"""

import os
import shutil
from pathlib import Path

SOURCE_FILENAME = "keyframes.jpg"
DESTINATION_FILENAME = "entry.png"
DEFAULT_OUTPUT_DIRECTORY = "/output"


def publish_submission_image() -> Path:
    """Copy the keyframes still into the configured output folder."""
    script_folder = Path(__file__).resolve().parent
    input_still = script_folder / SOURCE_FILENAME

    output_folder = Path(os.environ.get("MAKEFUN_OUTPUT_DIR", DEFAULT_OUTPUT_DIRECTORY))
    output_folder.mkdir(parents=True, exist_ok=True)

    target_image = output_folder / DESTINATION_FILENAME
    shutil.copyfile(input_still, target_image)
    return target_image


if __name__ == "__main__":
    published_path = publish_submission_image()
    print(published_path)
