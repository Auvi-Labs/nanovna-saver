"""Exercise the main window without accessing a physical device."""

from pathlib import Path
from unittest.mock import MagicMock, Mock, patch

import pytest
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox

from NanoVNASaver import NanoVNASaver
from NanoVNASaver.Defaults import APP_SETTINGS, AppSettings
from NanoVNASaver.RFTools import Datapoint
from NanoVNASaver.Settings.Sweep import Sweep
from NanoVNASaver.Touchstone import Touchstone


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


def test_marker_stats_fit_the_selected_fields(window):
    original_size = window.size()
    marker = window.markers[0]
    fields = marker.active_labels[:]
    box = marker.get_data_layout()
    try:
        window.resize(1500, 1200)
        QApplication.processEvents()
        assert box.font().pointSize() == 12
        assert box.height() == box.sizeHint().height()
        assert window.marker_frame.verticalScrollBar().maximum() == 0
        full_height = box.height()

        marker.setFieldSelection(fields[:3])
        QApplication.processEvents()
        assert box.height() < full_height
        assert not marker.divider.isVisible()
    finally:
        marker.setFieldSelection(fields)
        window.resize(original_size)
        QApplication.processEvents()


def test_calibration_assistant_opens_from_top_button(window):
    calibration = window.windows["calibration"]
    button = calibration.btn_automatic
    assert calibration.layout().itemAt(0).widget() is button
    with patch.object(
        QMessageBox, "exec", return_value=QMessageBox.StandardButton.Cancel
    ) as intro:
        button.click()
        intro.assert_called_once()
    assert button.isEnabled()


def test_advanced_calibration_starts_collapsed_and_keeps_selection(window):
    calibration = window.windows["calibration"]
    calibration.show()
    try:
        assert calibration.btn_automatic.isVisible()
        assert calibration.calibration_status_label.isVisible()
        assert calibration.notes_textedit.isVisible()
        assert not calibration.cal_label["short"].isVisible()
        assert not calibration.use_ideal_values.isVisible()

        calibration.btn_advanced.click()
        assert calibration.cal_label["short"].isVisible()
        assert calibration.use_ideal_values.isVisible()
        assert not calibration.cal_short_box.isVisible()
        assert not calibration.file_button_short.isVisible()

        calibration.use_s1p_files.click()
        assert calibration.file_button_short.isVisible()
        assert calibration.cal_through_box.isVisible()
        calibration.use_coefficients.click()
        assert not calibration.file_button_short.isVisible()
        assert calibration.cal_short_box.isVisible()

        calibration.btn_advanced.click()
        assert not calibration.cal_short_box.isVisible()
        calibration.btn_advanced.click()
        assert calibration.use_coefficients.isChecked()
        assert calibration.cal_short_box.isVisible()
    finally:
        calibration.use_ideal_values.click()
        calibration.btn_advanced.setChecked(False)
        calibration.hide()


def test_calibration_warning_tracks_both_sweep_limits(window):
    control = window.sweep_control
    warning = control.calibration_warning
    calibration = window.windows["calibration"]
    original = control.get_start(), control.get_end()
    filename = Path(__file__).parent / "data/sol_27_30.cal"
    try:
        assert warning.isVisible()
        assert "No calibration" in warning.text()
        with patch.object(
            QFileDialog, "getOpenFileName", return_value=(str(filename), "")
        ):
            calibration.loadCalibration()
        assert "outside calibration range" in warning.text()
        assert "27MHz" in warning.text() and "30MHz" in warning.text()
        assert all(
            control.inputs[name].toolTip() == warning.text()
            for name in ("Start", "Stop")
        )

        control.set_end(30_000_000)
        assert warning.text().startswith("Start")
        assert not control.inputs["Stop"].styleSheet()
        control.set_start(27_000_000)
        assert not warning.isVisible()
        assert not control.inputs["Start"].toolTip()

        control.set_center(29_000_000)
        assert warning.isVisible()
        assert warning.text().startswith("Stop")
        assert not control.inputs["Start"].styleSheet()
        assert control.inputs["Stop"].styleSheet() == warning.styleSheet()
    finally:
        calibration.reset()
        control.set_start(original[0])
        control.set_end(original[1])
    assert warning.isVisible()
    assert "No calibration" in warning.text()


def test_initial_sweep_uses_displayed_range(window, monkeypatch):
    defaults = [3_000_000, 5_000_000, 7_000_000]
    assert [m.frequencyInput.get_freq() for m in window.markers] == defaults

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
        assert [m.freq for m in window.markers] == defaults
        assert [m.location for m in window.markers] == [0, 50, 100]
        serial.disconnect_device()

        window.markers[1].setFrequency(4_800_000)
        window.sweep_control.set_start(4_000_000)
        window.sweep_control.set_end(6_000_000)
        serial.connect_device()
        vna.setSweep.assert_called_with(4_000_000, 6_000_000)
        assert [m.freq for m in window.markers] == [
            4_000_000,
            4_800_000,
            6_000_000,
        ]
        serial.disconnect_device()


def test_export_captures_sweep_before_dialog(window, tmp_path):
    first = Datapoint(3_000_000, 0.5, -0.2)
    second = Datapoint(3_000_000, 0.7, 0.1)
    window.saveData([first], [second])

    with patch("NanoVNASaver.Windows.Files.QtWidgets.QFileDialog") as dialog:

        def advance_sweep():
            window.data.s11[0] = second
            window.data.s21[0] = first
            return True

        saved = Touchstone(str(tmp_path / "sweep.s2p"))
        dialog.return_value.exec.side_effect = advance_sweep
        dialog.return_value.selectedFiles.return_value = [saved.filename]
        window.windows["file"].exportFile(4)

    saved.load()
    assert saved.s11 == [first]
    assert saved.s21 == [second]
    assert saved.s12 == saved.s22 == [Datapoint(first.freq, 0, 0)]


def test_misaligned_channels_do_not_open_save_dialog(window):
    window.saveData([Datapoint(3_000_000, 0, 0)], [Datapoint(4_000_000, 0, 0)])
    with (
        patch(
            "NanoVNASaver.Windows.Files.QtWidgets.QMessageBox.warning"
        ) as warn,
        patch("NanoVNASaver.Windows.Files.QtWidgets.QFileDialog") as dialog,
    ):
        window.windows["file"].exportFile(4)
        warn.assert_called_once()
        dialog.assert_not_called()


def test_save_single_channel(window, tmp_path, monkeypatch):
    button = window.sweep_control.btn_save_s1p
    window.saveData([], [])
    window.dataUpdated()
    assert button.isVisible() and not button.isEnabled()

    sweep = Touchstone(str(Path(__file__).parent / "data/valid.s1p"))
    sweep.load()
    window.saveData(sweep.s11, [])
    window.dataUpdated()
    assert button.isEnabled()

    def select_file(dialog):
        assert dialog.parent() is window
        dialog.selectFile(str(tmp_path / "reflection"))
        return QFileDialog.DialogCode.Accepted

    monkeypatch.setattr(QFileDialog, "exec", select_file)
    button.click()
    assert not window.windows["file"].isVisible()
    saved = Touchstone(str(tmp_path / "reflection.s1p"))
    saved.load()
    assert saved.s11 == sweep.s11
    assert not saved.s21


def test_save_two_channels(window, tmp_path, monkeypatch):
    button = window.sweep_control.btn_save_s2p
    sweep = Touchstone(str(Path(__file__).parent / "data/valid.s2p"))
    sweep.load()
    window.saveData(sweep.s11, [])
    window.dataUpdated()
    assert button.isVisible() and not button.isEnabled()

    window.saveData(sweep.s11, sweep.s21)
    window.dataUpdated()
    assert button.isEnabled()
    assert window.sweep_control.btn_save_s1p.isEnabled()

    def select_file(dialog):
        assert dialog.parent() is window
        dialog.selectFile(str(tmp_path / "both"))
        return QFileDialog.DialogCode.Accepted

    monkeypatch.setattr(QFileDialog, "exec", select_file)
    button.click()
    assert not window.windows["file"].isVisible()
    saved = Touchstone(str(tmp_path / "both.s2p"))
    saved.load()
    assert saved.s11 == sweep.s11
    assert saved.s21 == sweep.s21
    assert (
        saved.s12 == saved.s22 == [Datapoint(p.freq, 0, 0) for p in saved.s11]
    )
