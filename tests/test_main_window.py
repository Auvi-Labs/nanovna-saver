"""Exercise the main window without accessing a physical device."""

from pathlib import Path
from unittest.mock import MagicMock, Mock, patch

import pytest
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication

from NanoVNASaver import NanoVNASaver
from NanoVNASaver.Defaults import APP_SETTINGS, AppSettings
from NanoVNASaver.Settings.Sweep import Sweep


@pytest.fixture(scope="module")
def window(tmp_path_factory):
    qt = QApplication.instance() or QApplication(
        ["test", "-platform", "offscreen"]
    )
    scope = QSettings.Scope.UserScope
    fmt = QSettings.Format.IniFormat
    previous = Path(APP_SETTINGS.fileName()).parent.parent
    QSettings.setPath(fmt, scope, str(tmp_path_factory.mktemp("config")))
    try:
        settings = AppSettings()
        with (
            patch("NanoVNASaver.Defaults.APP_SETTINGS", settings),
            patch("NanoVNASaver.NanoVNASaver.APP_SETTINGS", settings),
            patch(
                "NanoVNASaver.Controls.SerialControl.get_interfaces",
                return_value=[],
            ),
        ):
            main = NanoVNASaver()
            main.show()
            qt.processEvents()
            yield main
            main.close()
    finally:
        QSettings.setPath(fmt, scope, str(previous))


def test_initial_sweep_uses_displayed_range(window, monkeypatch):
    # Simulate an instrument that is already sweeping 100-200 MHz.
    vna = Mock(datapoints=101, txPowerRanges=[])
    vna.connected.return_value = True
    vna.read_frequencies.return_value = list(
        Sweep(100_000_000, 200_000_000).get_frequencies()
    )
    vna.readValues.return_value = [0.2 + 0.3j] * vna.datapoints

    def set_range(start, stop):
        vna.read_frequencies.return_value = list(
            Sweep(start, stop).get_frequencies()
        )

    vna.setSweep.side_effect = set_range
    monkeypatch.setattr(window.worker, "start", window.worker.run)
    serial = window.serial_control
    serial.inp_port.addItem("Test device", MagicMock())
    with patch("NanoVNASaver.Controls.SerialControl.get_VNA", return_value=vna):
        window.auto_connect()
        vna.setSweep.assert_called_once_with(3_000_000, 7_000_000)
        assert window.data.s11[0].freq == 3_000_000
        assert window.data.s11[-1].freq == 7_000_000
        serial.disconnect_device()

        window.sweep_control.set_start(4_000_000)
        window.sweep_control.set_end(6_000_000)
        serial.connect_device()
        vna.setSweep.assert_called_with(4_000_000, 6_000_000)
        serial.disconnect_device()
