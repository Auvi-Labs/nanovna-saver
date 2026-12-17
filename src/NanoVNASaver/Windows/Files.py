#  NanoVNASaver
#
#  A python program to view and export Touchstone data from a NanoVNA
#  Copyright (C) 2019, 2020  Rune B. Broberg
#  Copyright (C) 2020,2021 NanoVNA-Saver Authors
#
#  This program is free software: you can redistribute it and/or modify
#  it under the terms of the GNU General Public License as published by
#  the Free Software Foundation, either version 3 of the License, or
#  (at your option) any later version.
#
#  This program is distributed in the hope that it will be useful,
#  but WITHOUT ANY WARRANTY; without even the implied warranty of
#  MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#  GNU General Public License for more details.
#
#  You should have received a copy of the GNU General Public License
#  along with this program.  If not, see <https://www.gnu.org/licenses/>.
import logging
from typing import TYPE_CHECKING

from PySide6 import QtCore, QtGui, QtWidgets

from ..RFTools import Datapoint
from ..Touchstone import Touchstone
from .Defaults import make_scrollable
from .ui import get_window_icon

if TYPE_CHECKING:
    from ..NanoVNASaver.NanoVNASaver import NanoVNASaver as vna_app
logger = logging.getLogger(__name__)


class FilesWindow(QtWidgets.QWidget):
    def __init__(self, app: "vna_app"):
        super().__init__()
        self.app = app

        self.setWindowTitle("Files")
        self.setWindowIcon(get_window_icon())
        self.setMinimumWidth(200)
        QtGui.QShortcut(QtCore.Qt.Key.Key_Escape, self, self.hide)

        file_window_layout = QtWidgets.QVBoxLayout()
        make_scrollable(self, file_window_layout)

        load_file_control_box = QtWidgets.QGroupBox("Import file")
        load_file_control_box.setMaximumWidth(300)
        load_file_control_layout = QtWidgets.QFormLayout(load_file_control_box)

        btn_load_sweep = QtWidgets.QPushButton("Load as sweep")
        btn_load_sweep.clicked.connect(self.loadSweepFile)
        btn_load_reference = QtWidgets.QPushButton("Load reference")
        btn_load_reference.clicked.connect(self.loadReferenceFile)
        load_file_control_layout.addRow(btn_load_sweep)
        load_file_control_layout.addRow(btn_load_reference)

        file_window_layout.addWidget(load_file_control_box)

        save_file_control_box = QtWidgets.QGroupBox("Export file")
        save_file_control_box.setMaximumWidth(300)
        save_file_control_layout = QtWidgets.QFormLayout(save_file_control_box)

        btn_export_file = QtWidgets.QPushButton("Save 1-Port file (S1P)")
        btn_export_file.clicked.connect(lambda: self.exportFile(1))
        save_file_control_layout.addRow(btn_export_file)

        btn_export_file = QtWidgets.QPushButton("Save 2-Port file (S2P)")
        btn_export_file.clicked.connect(lambda: self.exportFile(4))
        save_file_control_layout.addRow(btn_export_file)

        file_window_layout.addWidget(save_file_control_box)

    def exportFile(
        self, nr_params: int = 1, parent: QtWidgets.QWidget | None = None
    ):
        if parent is None:
            parent = self

        # A continuous sweep can change while the save dialog is open.
        ts = Touchstone()
        with self.app.dataLock:
            ts.s11 = self.app.data.s11.copy()
            if nr_params == 4:
                ts.s21 = self.app.data.s21.copy()

        if not ts.s11:
            QtWidgets.QMessageBox.warning(
                parent, "No data to save", "There is no data to save."
            )
            return
        if nr_params == 4 and (
            len(ts.s21) != len(ts.s11)
            or any(
                a.freq != b.freq for a, b in zip(ts.s11, ts.s21, strict=True)
            )
        ):
            QtWidgets.QMessageBox.warning(
                parent,
                "Incomplete two-channel sweep",
                "S11 and S21 must cover the same frequencies.",
            )
            return

        ports = 1 if nr_params == 1 else 2
        suffix = f"s{ports}p"
        filedialog = QtWidgets.QFileDialog(parent)
        filedialog.setWindowTitle(f"Save {ports}-port Touchstone file")
        filedialog.setDefaultSuffix(suffix)
        filedialog.setNameFilter(f"Touchstone {ports}-Port Files (*.{suffix})")
        filedialog.setAcceptMode(QtWidgets.QFileDialog.AcceptMode.AcceptSave)
        try:
            if not filedialog.exec():
                return
            ts.filename = filedialog.selectedFiles()[0]
        finally:
            filedialog.deleteLater()

        if not ts.filename:
            return
        if nr_params == 4:
            # The NanoVNA measures only the forward parameters.
            ts.s12 = [Datapoint(dp.freq, 0, 0) for dp in ts.s11]
            ts.s22 = ts.s12.copy()
        try:
            ts.save(nr_params)
        except OSError as e:
            logger.exception("Error during file export: %s", e)
            QtWidgets.QMessageBox.warning(
                parent, "Could not save sweep", str(e)
            )

    def loadReferenceFile(self):
        filename, _ = QtWidgets.QFileDialog.getOpenFileName(
            filter="Touchstone Files (*.s1p *.s2p);;All files (*.*)"
        )
        if filename != "":
            self.app.resetReference()
            t = Touchstone(filename)
            t.load()
            self.app.setReference(t.s11, t.s21, filename)

    def loadSweepFile(self):
        filename, _ = QtWidgets.QFileDialog.getOpenFileName(
            filter="Touchstone Files (*.s1p *.s2p);;All files (*.*)"
        )
        if filename != "":
            self.app.data.s11 = []
            self.app.data.s21 = []
            t = Touchstone(filename)
            t.load()
            self.app.saveData(t.s11, t.s21, filename)
            self.app.dataUpdated()
