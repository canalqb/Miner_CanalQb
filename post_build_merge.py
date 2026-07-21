#!/usr/bin/env python3
"""
Post-build script for NerdMiner_v2 firmware merging.
Generates factory (0x0) and update (0x10000) files automatically after build.
"""

import os
import shutil
import subprocess
import logging
from pathlib import Path
from typing import Dict, Any, Optional

# Setup simple logging
logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

def get_mcu_from_env(env_obj: Any) -> Optional[str]:
    """
    Attempts to retrieve the target MCU from the SCons / PlatformIO Environment object.
    Returns standard uppercase string like 'ESP32-S3', 'ESP32-C3', 'ESP32-S2', or 'ESP32'.
    """
    if env_obj is None:
        return None
    try:
        # Query SCons/PlatformIO board configuration
        board_config = env_obj.BoardConfig()
        mcu = board_config.get("build.mcu")
        if mcu:
            mcu_str = str(mcu).strip().lower()
            if mcu_str == "esp32s3":
                return "ESP32-S3"
            elif mcu_str == "esp32c3":
                return "ESP32-C3"
            elif mcu_str == "esp32s2":
                return "ESP32-S2"
            elif mcu_str == "esp32":
                return "ESP32"
    except Exception:
        pass

    try:
        # Fallback to direct env variable query
        mcu = env_obj.get("BOARD_MCU")
        if mcu:
            mcu_str = str(mcu).strip().lower()
            if mcu_str == "esp32s3":
                return "ESP32-S3"
            elif mcu_str == "esp32c3":
                return "ESP32-C3"
            elif mcu_str == "esp32s2":
                return "ESP32-S2"
            elif mcu_str == "esp32":
                return "ESP32"
    except Exception:
        pass

    return None

def detect_esp32_type(bootloader_path: Path, env_obj: Optional[Any] = None) -> str:
    """
    Detects the ESP32 type by first checking SCons environment configurations,
    then falling back to parsing the bootloader signature if necessary.
    """
    # 1. Try environment MCU configuration first (most reliable)
    env_mcu = get_mcu_from_env(env_obj)
    if env_mcu:
        return env_mcu

    # 2. Fallback: Parse bootloader binary signature
    try:
        if not bootloader_path.exists():
            logging.warning(f"Bootloader file not found at {bootloader_path}, defaulting to ESP32")
            return "ESP32"

        with open(bootloader_path, "rb") as f:
            bootloader_data = f.read()

        if len(bootloader_data) < 13:
            logging.warning("Bootloader size is too small, defaulting to ESP32")
            return "ESP32"

        chip_id = bootloader_data[12]  # Chip ID byte at index 12
        size = len(bootloader_data)

        # Map chip_id byte directly
        if chip_id == 0x09:
            return "ESP32-S3"
        elif chip_id == 0x05:
            return "ESP32-C3"
        elif chip_id == 0x02:
            return "ESP32-S2"
        elif chip_id == 0x00 and size >= 17000:
            return "ESP32"

        # Size-based fallback (original legacy behavior)
        if size >= 17000:
            return "ESP32"
        elif size >= 15000:
            return "ESP32-S3"
        elif size >= 13600:
            return "ESP32-S2"
        elif size >= 13000:
            return "ESP32-C3"

    except Exception as e:
        logging.warning(f"Failed to analyze bootloader signature ({e}), defaulting to ESP32")

    return "ESP32"

def get_memory_layout(esp_type: str) -> Dict[str, int]:
    """
    Returns standard flash memory layout mapping for the specified ESP32 variant.
    """
    if esp_type == "ESP32-C3":
        return {
            "bootloader": 0x0000,
            "partitions": 0x8000,
            "firmware": 0x10000
        }
    elif esp_type == "ESP32-S2":
        return {
            "bootloader": 0x1000,
            "partitions": 0x8000,
            "boot_app0": 0xE000,
            "firmware": 0x10000
        }
    elif esp_type == "ESP32-S3":
        return {
            "bootloader": 0x0000,
            "partitions": 0x8000,
            "firmware": 0x10000
        }
    else:
        # Default/ESP32 Classic layout
        return {
            "bootloader": 0x1000,
            "partitions": 0x8000,
            "boot_app0": 0xE000,
            "firmware": 0x10000
        }

def get_firmware_version(project_dir: Path) -> str:
    """
    Retrieve firmware version from git tags or commit hash.
    Falls back gracefully to 'dev' if git is not available or if errors occur.
    """
    try:
        result = subprocess.run(
            ["git", "describe", "--tags", "--always", "--dirty"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            cwd=str(project_dir),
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

def create_merged_firmware(source: Any, target: Any, env_obj: Any) -> None:
    """
    Main post-build callback invoked by PlatformIO SCons build system.
    Copies the build firmware binary and generates a unified factory-flashable image.
    """
    try:
        # Parse build path environment settings
        project_dir = Path(env_obj.subst("$PROJECT_DIR"))
        build_dir = Path(env_obj.subst("$BUILD_DIR"))
        env_name = env_obj.subst("$PIOENV")
        version = get_firmware_version(project_dir)

        print(f"\n🔨 Building merged firmware files for {env_name}...")

        # File paths of build outputs
        bootloader_file = build_dir / "bootloader.bin"
        partitions_file = build_dir / "partitions.bin"
        boot_app0_file = build_dir / "boot_app0.bin"
        firmware_file = build_dir / "firmware.bin"

        # Critical sanity check: firmware binary must exist
        if not firmware_file.exists():
            raise FileNotFoundError(f"❌ Target firmware binary not found: {firmware_file}")

        # Detect MCU variety
        esp_type = detect_esp32_type(bootloader_file, env_obj)
        addresses = get_memory_layout(esp_type)

        print(f"📱 Target platform: {esp_type} (Bootloader address: 0x{addresses['bootloader']:04X})")

        # Set up outputs directories
        version_dir = project_dir / "firmware" / version
        version_dir.mkdir(parents=True, exist_ok=True)

        factory_file = version_dir / f"{env_name}_factory.bin"
        update_file = version_dir / f"{env_name}_firmware.bin"

        # 1. Create standard firmware update file
        try:
            shutil.copy2(firmware_file, update_file)
            print(f"✅ Firmware output generated: {update_file.name}")
        except Exception as e:
            raise IOError(f"❌ Failed to copy update firmware to output directory: {e}")

        # 2. Construct factory unified binary
        merged_size = 0x400000  # Default 4MB memory buffer filled with 0xFF padding
        merged_data = bytearray([0xFF] * merged_size)
        max_address = 0

        # Construct file layout dictionaries to be merged
        files_to_merge = {
            "bootloader": bootloader_file,
            "partitions": partitions_file,
            "firmware": firmware_file
        }

        # S2 and Classic ESP32 require boot_app0 sector
        if "boot_app0" in addresses:
            files_to_merge["boot_app0"] = boot_app0_file

        # Verify all required files exist before starting merge
        for file_key, file_path in files_to_merge.items():
            if not file_path.exists():
                raise FileNotFoundError(
                    f"❌ Required build asset '{file_key}' was not found at {file_path}. "
                    "Cannot generate factory binary without all components."
                )

            address = addresses[file_key]
            with open(file_path, "rb") as f:
                data = f.read()

            print(f"   📄 Merging '{file_key}' at address 0x{address:06X} ({len(data)} bytes)")

            # Verify buffer overflow limits
            if address + len(data) > merged_size:
                raise ValueError(
                    f"❌ Segment '{file_key}' at 0x{address:06X} with size {len(data)} "
                    f"exceeds the 4MB factory image limit."
                )

            merged_data[address : address + len(data)] = data
            max_address = max(max_address, address + len(data))

        # Align actual binary size to closest 4K boundary
        actual_end = ((max_address + 4095) // 4096) * 4096

        # Write out completed factory binary
        with open(factory_file, "wb") as f:
            f.write(merged_data[:actual_end])

        print(f"✅ Unified Factory image generated: {factory_file.name} ({actual_end} bytes)")

    except Exception as err:
        logging.error(f"Failed to generate factory/firmware merge binaries: {err}")
        # Re-raise to let PlatformIO know the build post-step failed
        raise

# Safe platformio/SCons import to allow standalone testing
try:
    Import("env")  # type: ignore
except NameError:
    env = None

if env is not None:
    env.AddPostAction("$BUILD_DIR/firmware.bin", create_merged_firmware)
