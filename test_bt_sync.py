import importlib.machinery
import importlib.util
import json
from pathlib import Path
import stat
import tempfile
import unittest
from unittest import mock

SCRIPT_PATH = Path(__file__).resolve().parent / "bt-sync"
LOADER = importlib.machinery.SourceFileLoader("bt_sync", str(SCRIPT_PATH))
SPEC = importlib.util.spec_from_loader("bt_sync", LOADER)
assert SPEC is not None
bt_sync = importlib.util.module_from_spec(SPEC)
LOADER.exec_module(bt_sync)


SAMPLE_SELECT = (
    "Windows Registry Editor Version 5.00\r\n"
    "\r\n"
    "[HKEY_LOCAL_MACHINE\\SYSTEM\\Select]\r\n"
    '"Current"=dword:00000002\r\n'
)

SAMPLE_PARAMS = (
    "Windows Registry Editor Version 5.00\r\n"
    "\r\n"
    "; Adapter Classic keys\r\n"
    "[HKEY_LOCAL_MACHINE\\SYSTEM\\ControlSet002\\Services\\BTHPORT\\Parameters\\Keys\\aabbccddeeff]\r\n"
    '"MasterIRK"=hex:aa,bb,cc,dd,ee,ff,00,11,22,33,44,55,66,77,88,99\r\n'
    '"112233445566"=hex:01,02,03,04,05,06,07,08,\\\r\n'
    "  09,0a,0b,0c,0d,0e,0f,10\r\n"
    '"334455667788"=hex(3):ff,ee,dd,cc,bb,aa,99,88,77,66,55,44,33,22,11,00\r\n'
    "\r\n"
    "; BLE subkey should be ignored\r\n"
    "[HKEY_LOCAL_MACHINE\\SYSTEM\\ControlSet002\\Services\\BTHPORT\\Parameters\\Keys\\aabbccddeeff\\445566778899]\r\n"
    '"LTK"=hex:11,11,11,11,11,11,11,11,11,11,11,11,11,11,11,11\r\n'
    '"112233445566"=hex:99,99,99,99,99,99,99,99,99,99,99,99,99,99,99,99\r\n'
    "\r\n"
    "[HKEY_LOCAL_MACHINE\\SYSTEM\\ControlSet002\\Services\\BTHPORT\\Parameters\\Devices\\112233445566]\r\n"
    '"Name"=hex:53,70,65,61,6b,65,72,20,41,00\r\n'
    '"COD"=dword:00240404\r\n'
    "\r\n"
    "[HKEY_LOCAL_MACHINE\\SYSTEM\\ControlSet002\\Services\\BTHPORT\\Parameters\\Devices\\223344556677]\r\n"
    '"Name"="Headset B"\r\n'
    '"COD"=hex:04,04,24,00\r\n'
    "\r\n"
    "[HKEY_LOCAL_MACHINE\\SYSTEM\\ControlSet002\\Services\\BTHPORT\\Parameters\\Devices\\334455667788]\r\n"
    '"Name"="Phone C"\r\n'
    '"COD"=dword:005a020c\r\n'
    '"QuoteTest"="a\\\\b\\"c"\r\n'
)


class BtSyncTests(unittest.TestCase):
    def test_parse_reg_text(self) -> None:
        sections = bt_sync.parse_reg_text(SAMPLE_PARAMS)
        key_sec = r"hkey_local_machine\system\controlset002\services\bthport\parameters\keys\aabbccddeeff"
        self.assertIn(key_sec, sections)
        self.assertEqual(
            sections[key_sec]["112233445566"],
            bytes(range(1, 17)),
        )
        self.assertEqual(
            sections[key_sec]["334455667788"],
            bytes([0xFF, 0xEE, 0xDD, 0xCC, 0xBB, 0xAA, 0x99, 0x88, 0x77, 0x66, 0x55, 0x44, 0x33, 0x22, 0x11, 0x00]),
        )
        dev_sec = r"hkey_local_machine\system\controlset002\services\bthport\parameters\devices\334455667788"
        self.assertEqual(sections[dev_sec]["COD"], 0x005A020C)
        self.assertEqual(sections[dev_sec]["QuoteTest"], 'a\\b"c')

    def test_read_windows_bt_data(self) -> None:
        calls: list[str] = []

        def fake_export(_hive: Path, key_path: str, _out: Path) -> str:
            calls.append(key_path)
            if key_path == r"\Select":
                return SAMPLE_SELECT
            if key_path == r"\ControlSet002\Services\BTHPORT\Parameters":
                return SAMPLE_PARAMS
            return ""

        with mock.patch.object(bt_sync, "export_reg_key", side_effect=fake_export):
            adapters, devices = bt_sync.read_windows_bt_data(Path("/fake/SYSTEM"))

        self.assertEqual(calls[0], r"\Select")
        self.assertEqual(calls[1], r"\ControlSet002\Services\BTHPORT\Parameters")
        self.assertEqual(list(adapters.keys()), ["AA:BB:CC:DD:EE:FF"])
        keys = adapters["AA:BB:CC:DD:EE:FF"]
        # Straight byte order, no reversal; MasterIRK and BLE subkeys excluded.
        self.assertEqual(set(keys.keys()), {"11:22:33:44:55:66", "33:44:55:66:77:88"})
        self.assertEqual(keys["11:22:33:44:55:66"], "0102030405060708090A0B0C0D0E0F10")
        self.assertEqual(devices["11:22:33:44:55:66"], {"name": "Speaker A", "cod": 0x00240404})
        self.assertEqual(devices["22:33:44:55:66:77"], {"name": "Headset B", "cod": 0x00240404})
        self.assertEqual(devices["33:44:55:66:77:88"], {"name": "Phone C", "cod": 0x005A020C})

    def test_should_sync_device(self) -> None:
        base_cfg = {"mode": "audio", "devices": set(), "exclude": set()}
        self.assertEqual(
            bt_sync.should_sync_device("11:22:33:44:55:66", base_cfg, {"cod": 0x240404}, {}),
            (True, "audio-cod"),
        )
        self.assertEqual(
            bt_sync.should_sync_device(
                "22:33:44:55:66:77",
                base_cfg,
                {},
                {"services": "0000110b-0000-1000-8000-00805f9b34fb;"},
            ),
            (True, "audio-uuid"),
        )
        self.assertEqual(
            bt_sync.should_sync_device("33:44:55:66:77:88", base_cfg, {"cod": 0x5A020C}, {}),
            (False, "non-audio"),
        )
        allow_cfg = {"mode": "audio", "devices": {"33:44:55:66:77:88"}, "exclude": set()}
        self.assertEqual(
            bt_sync.should_sync_device("33:44:55:66:77:88", allow_cfg, {"cod": 0x5A020C}, {}),
            (True, "allowlist"),
        )
        self.assertEqual(
            bt_sync.should_sync_device("11:22:33:44:55:66", allow_cfg, {"cod": 0x240404}, {}),
            (False, "not-in-allowlist"),
        )
        excl_cfg = {"mode": "audio", "devices": {"11:22:33:44:55:66"}, "exclude": {"11:22:33:44:55:66"}}
        self.assertEqual(
            bt_sync.should_sync_device("11:22:33:44:55:66", excl_cfg, {"cod": 0x240404}, {}),
            (False, "excluded"),
        )
        classic_cfg = {"mode": "classic", "devices": set(), "exclude": set()}
        self.assertEqual(
            bt_sync.should_sync_device("33:44:55:66:77:88", classic_cfg, {"cod": 0x5A020C}, {}),
            (True, "classic"),
        )

    def test_sync_device_update_idempotent_create_and_dry_run(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            adapter_dir = Path(tmp_dir) / "AA:BB:CC:DD:EE:FF"
            existing_mac = "11:22:33:44:55:66"
            info_path = adapter_dir / existing_mac / "info"
            info_path.parent.mkdir(parents=True)
            info_path.write_text(
                "[General]\n"
                "Name=Speaker A\n"
                "Class=0x240404\n"
                "Trusted=false\n"
                "Services=0000110b-0000-1000-8000-00805f9b34fb;\n"
                "\n"
                "[LinkKey]\n"
                "Key=00000000000000000000000000000000\n"
                "Type=4\n"
                "PINLength=0\n",
                encoding="utf-8",
            )
            new_key = "0102030405060708090A0B0C0D0E0F10"

            # Dry run makes no changes.
            before = info_path.read_text(encoding="utf-8")
            self.assertEqual(
                bt_sync.sync_device(adapter_dir, existing_mac, new_key, {}, True, dry_run=True),
                "updated",
            )
            self.assertEqual(info_path.read_text(encoding="utf-8"), before)

            # Real update writes Key=Value without spaces, keeps metadata, sets 0600.
            self.assertEqual(
                bt_sync.sync_device(adapter_dir, existing_mac, new_key, {}, True, dry_run=False),
                "updated",
            )
            content = info_path.read_text(encoding="utf-8")
            self.assertIn("Name=Speaker A", content)
            self.assertIn("Services=0000110b-0000-1000-8000-00805f9b34fb;", content)
            self.assertIn("Trusted=true", content)
            self.assertIn(f"Key={new_key}", content)
            self.assertNotIn(" = ", content)
            self.assertEqual(stat.S_IMODE(info_path.stat().st_mode), 0o600)

            # Idempotent re-run does not rewrite file.
            mtime_before = info_path.stat().st_mtime_ns
            self.assertEqual(
                bt_sync.sync_device(adapter_dir, existing_mac, new_key, {}, True, dry_run=False),
                "unchanged",
            )
            self.assertEqual(info_path.stat().st_mtime_ns, mtime_before)

            # Missing device skipped when create_missing=False.
            missing_mac = "22:33:44:55:66:77"
            self.assertEqual(
                bt_sync.sync_device(adapter_dir, missing_mac, new_key, {"name": "Headset B", "cod": 0x240404}, False, False),
                "skipped-missing",
            )
            self.assertFalse((adapter_dir / missing_mac).exists())

            # Missing device created with 0700 dir and 0600 info when create_missing=True.
            self.assertEqual(
                bt_sync.sync_device(adapter_dir, missing_mac, new_key, {"name": "Headset B", "cod": 0x240404}, True, True),
                "created",
            )
            self.assertFalse((adapter_dir / missing_mac).exists())

            self.assertEqual(
                bt_sync.sync_device(adapter_dir, missing_mac, new_key, {"name": "Headset B", "cod": 0x240404}, True, False),
                "created",
            )
            new_dir = adapter_dir / missing_mac
            new_info = new_dir / "info"
            self.assertEqual(stat.S_IMODE(new_dir.stat().st_mode), 0o700)
            self.assertEqual(stat.S_IMODE(new_info.stat().st_mode), 0o600)
            created_txt = new_info.read_text(encoding="utf-8")
            self.assertIn("Name=Headset B", created_txt)
            self.assertIn("Class=0x240404", created_txt)
            self.assertIn("SupportedTechnologies=BR/EDR;", created_txt)
            self.assertIn("Trusted=true", created_txt)
            self.assertIn(f"Key={new_key}", created_txt)

    def test_load_config_find_ci_path_and_ntfs_sort(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp = Path(tmp_dir)
            conf = tmp / "bt-sync.conf"
            conf.write_text(
                "# comment\n"
                'WINDOWS_UUID="0123456789ABCDEF"\n'
                "MODE=classic\n"
                "DEVICES=11-22-33-44-55-66, 223344556677\n"
                "EXCLUDE=33:44:55:66:77:88\n"
                "CREATE_MISSING=false\n",
                encoding="utf-8",
            )
            cfg = bt_sync.load_config(conf)
            self.assertEqual(cfg["windows_uuid"], "0123456789ABCDEF")
            self.assertEqual(cfg["mode"], "classic")
            self.assertEqual(cfg["devices"], {"11:22:33:44:55:66", "22:33:44:55:66:77"})
            self.assertEqual(cfg["exclude"], {"33:44:55:66:77:88"})
            self.assertFalse(cfg["create_missing"])

            hive = tmp / "windows" / "system32" / "CONFIG" / "system"
            hive.parent.mkdir(parents=True)
            hive.write_bytes(b"regf")
            self.assertEqual(bt_sync.find_ci_path(tmp, bt_sync.HIVE_PARTS), hive)

        fake_lsblk = json.dumps(
            {
                "blockdevices": [
                    {
                        "path": "/dev/nvme0n1",
                        "fstype": None,
                        "children": [
                            {"path": "/dev/nvme0n1p5", "fstype": "ntfs", "uuid": "REC", "label": "", "size": 768_000_000, "mountpoint": None},
                            {"path": "/dev/nvme0n1p6", "fstype": "ntfs", "uuid": "DATA", "label": "Data", "size": 500_000_000_000, "mountpoint": None},
                            {"path": "/dev/nvme0n1p2", "fstype": "ntfs", "uuid": "WIN", "label": "Windows", "size": 296_000_000_000, "mountpoint": None},
                            {"path": "/dev/nvme0n1p3", "fstype": "ext4", "uuid": "LNX", "label": "", "size": 100_000_000_000, "mountpoint": "/"},
                        ],
                    }
                ]
            }
        )
        cp = mock.Mock(stdout=fake_lsblk)
        with mock.patch.object(bt_sync.subprocess, "run", return_value=cp):
            cands = bt_sync.list_ntfs_candidates()
        self.assertEqual([c["path"] for c in cands], ["/dev/nvme0n1p2", "/dev/nvme0n1p6", "/dev/nvme0n1p5"])


if __name__ == "__main__":
    unittest.main()
