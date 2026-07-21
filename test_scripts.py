import sys
import unittest
from unittest.mock import MagicMock, patch
import pathlib
from pathlib import Path
import tempfile
import os

# Mock SCons / PlatformIO builtins
import builtins
builtins.Import = MagicMock()
builtins.env = MagicMock()

import auto_firmware_version
import post_build_merge

class TestAutoFirmwareVersion(unittest.TestCase):
    @patch("subprocess.run")
    def test_get_git_version_success(self, mock_run):
        mock_proc = MagicMock()
        mock_proc.returncode = 0
        mock_proc.stdout = "v2.0.0-Release-3-g123456\n"
        mock_run.return_value = mock_proc

        version = auto_firmware_version.get_git_version()
        self.assertEqual(version, "v2.0.0--3-g123456")

    @patch("subprocess.run")
    def test_get_git_version_failure_fallback(self, mock_run):
        # Test git describe returning non-zero
        mock_proc = MagicMock()
        mock_proc.returncode = 128
        mock_run.return_value = mock_proc

        version = auto_firmware_version.get_git_version()
        self.assertEqual(version, "dev")

    @patch("subprocess.run")
    def test_get_git_version_missing_git_fallback(self, mock_run):
        # Test git command not found
        mock_run.side_effect = FileNotFoundError()
        version = auto_firmware_version.get_git_version()
        self.assertEqual(version, "dev")

    @patch("auto_firmware_version.get_git_version")
    def test_get_firmware_specifier_build_flag(self, mock_get_git_version):
        mock_get_git_version.return_value = "v1.2.3"
        flag = auto_firmware_version.get_firmware_specifier_build_flag()
        self.assertEqual(flag, '-D AUTO_VERSION=\\"v1.2.3\\"')


class TestPostBuildMerge(unittest.TestCase):
    def test_get_mcu_from_env_board_config(self):
        # Mock env with BoardConfig
        mock_env = MagicMock()
        mock_board_config = MagicMock()
        mock_board_config.get.return_value = "esp32s3"
        mock_env.BoardConfig.return_value = mock_board_config

        mcu = post_build_merge.get_mcu_from_env(mock_env)
        self.assertEqual(mcu, "ESP32-S3")

    def test_get_mcu_from_env_direct(self):
        # Mock env with direct BOARD_MCU attribute
        mock_env = MagicMock()
        mock_env.BoardConfig.side_effect = Exception("Not available")
        mock_env.get.return_value = "esp32c3"

        mcu = post_build_merge.get_mcu_from_env(mock_env)
        self.assertEqual(mcu, "ESP32-C3")

    def test_get_mcu_from_env_none(self):
        self.assertIsNone(post_build_merge.get_mcu_from_env(None))

    def test_detect_esp32_type_from_env(self):
        # If env supplies MCU, use it directly without reading bootloader
        mock_env = MagicMock()
        mock_board_config = MagicMock()
        mock_board_config.get.return_value = "esp32s2"
        mock_env.BoardConfig.return_value = mock_board_config

        # Even if file doesn't exist, it should return ESP32-S2
        mcu_type = post_build_merge.detect_esp32_type(Path("non_existent_bootloader.bin"), mock_env)
        self.assertEqual(mcu_type, "ESP32-S2")

    def test_detect_esp32_type_fallback_by_signature_s3(self):
        with tempfile.NamedTemporaryFile(delete=False) as tmp:
            data = bytearray([0] * 15000)
            data[12] = 0x09  # S3 chip id
            tmp.write(data)
            tmp_path = Path(tmp.name)

        try:
            mcu_type = post_build_merge.detect_esp32_type(tmp_path, env_obj=None)
            self.assertEqual(mcu_type, "ESP32-S3")
        finally:
            tmp_path.unlink(missing_ok=True)

    def test_detect_esp32_type_fallback_by_size_c3(self):
        with tempfile.NamedTemporaryFile(delete=False) as tmp:
            data = bytearray([0] * 13200)  # C3 size fallback range
            tmp.write(data)
            tmp_path = Path(tmp.name)

        try:
            mcu_type = post_build_merge.detect_esp32_type(tmp_path, env_obj=None)
            self.assertEqual(mcu_type, "ESP32-C3")
        finally:
            tmp_path.unlink(missing_ok=True)

    def test_get_memory_layout(self):
        self.assertEqual(post_build_merge.get_memory_layout("ESP32-C3")["bootloader"], 0x0000)
        self.assertEqual(post_build_merge.get_memory_layout("ESP32-S3")["bootloader"], 0x0000)
        self.assertEqual(post_build_merge.get_memory_layout("ESP32-S2")["bootloader"], 0x1000)
        self.assertEqual(post_build_merge.get_memory_layout("ESP32")["bootloader"], 0x1000)

    @patch("shutil.copy2")
    def test_create_merged_firmware_missing_assets_raises_exception(self, mock_copy):
        with tempfile.TemporaryDirectory() as tmp_dir:
            project_dir = Path(tmp_dir) / "project"
            build_dir = Path(tmp_dir) / "build"
            build_dir.mkdir(parents=True)

            # Create fake firmware.bin
            firmware_file = build_dir / "firmware.bin"
            firmware_file.touch()

            mock_env = MagicMock()
            mock_env.subst.side_effect = lambda s: {
                "$PROJECT_DIR": str(project_dir),
                "$BUILD_DIR": str(build_dir),
                "$PIOENV": "NerdminerV2"
            }.get(s, s)

            # Mock BoardConfig to return esp32s3
            mock_board_config = MagicMock()
            mock_board_config.get.return_value = "esp32s3"
            mock_env.BoardConfig.return_value = mock_board_config

            # Other files like bootloader and partitions do not exist, should raise FileNotFoundError
            with self.assertRaises(FileNotFoundError):
                post_build_merge.create_merged_firmware("src", "tgt", mock_env)

if __name__ == "__main__":
    unittest.main()
