"""
PlatformIO Pre-Build Script for Auto-Generating Firmware Version from Git.
Standardizes version retrieval across builds using robust git command fallbacks.
"""

import subprocess
import logging
from typing import Any

# Setup simple logging
logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

def get_git_version() -> str:
    """
    Retrieve firmware version from git tags or commit hash.
    Falls back gracefully to 'dev' if git is not available or if errors occur.
    """
    try:
        # Run git describe with tags, always returning a value, and checking dirty status
        result = subprocess.run(
            ["git", "describe", "--tags", "--always", "--dirty"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            check=False
        )
        if result.returncode == 0:
            version = result.stdout.strip()
            # Clean up unwanted/verbose tags
            version = version.replace("Release", "").replace("release", "")
            return version
        else:
            logging.warning("git describe returned non-zero code. Falling back to 'dev'.")
    except FileNotFoundError:
        logging.warning("git command not found. Falling back to 'dev'.")
    except Exception as e:
        logging.warning(f"Unexpected error retrieving git version: {e}. Falling back to 'dev'.")
    return "dev"

def get_firmware_specifier_build_flag() -> str:
    """
    Construct the compiler build flag specifying the AUTO_VERSION macro.
    """
    build_version = get_git_version()
    build_flag = f'-D AUTO_VERSION=\\"{build_version}\\"'
    print(f"Firmware Revision: {build_version}")
    return build_flag

# Safe platformio/SCons import to allow standalone testing
try:
    Import("env")  # type: ignore
except NameError:
    env = None

if env is not None:
    env.Append(
        BUILD_FLAGS=[get_firmware_specifier_build_flag()]
    )
