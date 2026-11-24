"""Temel PC klavyesi haritası, üç pedal ayarı, nota toleransı ve ZIP yedekleme denetleyicisi."""

import datetime
import os
from typing import Any, Callable, Dict, List

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QFileDialog, QMessageBox, QPushButton, QTableWidgetItem, QWidget

from src.storage.backup_service import export_user_data_archive, import_user_data_archive
from src.utils.constants import CONFIG_DIR, DEFAULT_BASE_KEYMAP
from src.utils.logger import logger
from src.utils.music_theory import midi_to_spn, spn_to_midi


class KeyboardBackupController:
    """Genel PC klavyesi haritası, pedal ayarları, zamanlama toleransı ve ZIP veri yedekleme."""

    def __init__(
        self,
        parent: QWidget,
        global_settings: Dict[str, Any],
        settings_store: Any,
        profile_repos: Dict[str, Any],
        profile_ctrl: Any,
        calib_ctrl: Any,
        audio_ctrl: Any,
        input_ctrl: Any,
        save_settings_cb: Callable[[], None],
        clear_focus_cb: Callable[[], None],
        save_all_ui_state_cb: Callable[[], None],
        on_zip_imported_cb: Callable[[], None],
    ) -> None:
        self.parent = parent
        self.global_settings = global_settings
        self.settings_store = settings_store
        self.profile_repos = profile_repos
        self.profile_ctrl = profile_ctrl
        self.calib_ctrl = calib_ctrl
        self.audio_ctrl = audio_ctrl
        self.input_ctrl = input_ctrl

        self._save_settings_cb = save_settings_cb
        self._clear_focus_cb = clear_focus_cb
        self._save_all_ui_state_cb = save_all_ui_state_cb
        self._on_zip_imported_cb = on_zip_imported_cb

        self._updating_base_table: bool = False
        self.base_kb_view: Any = None
        self.top_bar: Any = None
        self.waterfall_view: Any = None

    def attach_views(self, *, base_kb_view: Any, top_bar: Any, waterfall_view: Any) -> None:
        self.base_kb_view = base_kb_view
        self.top_bar = top_bar
        self.waterfall_view = waterfall_view

    def get_note_press_tolerance_ms(self) -> int:
        return int(self.global_settings.get("note_press_tolerance_ms", 200))

    def get_note_press_tolerance_sec(self) -> float:
        return max(0.02, self.get_note_press_tolerance_ms() / 1000.0)

    def save_note_tolerance(self, val: int) -> None:
        self.global_settings["note_press_tolerance_ms"] = int(val)
        if self.waterfall_view is not None:
            self.waterfall_view.set_tolerance_sec(self.get_note_press_tolerance_sec())
        self._save_settings_cb()
        self._clear_focus_cb()

    def save_pc_active(self, state: int) -> None:
        self.global_settings["pc_keyboard_active"] = state == 2
        self._save_settings_cb()
        self._clear_focus_cb()

    def save_pedal_ui(self, p_key: str) -> None:
        chk, cmb, _, spn_on, spn_off = self.base_kb_view.pedal_ui_refs[p_key]
        self.global_settings["pedals"][p_key].update(
            {
                "active": chk.isChecked(),
                "mode": cmb.currentText(),
                "val_on": spn_on.value(),
                "val_off": spn_off.value(),
            }
        )
        self._save_settings_cb()

    def assign_pedal_key(self, p_key: str, btn: QPushButton) -> None:
        if self.input_ctrl.waiting_for_key_callback is not None and btn in self.input_ctrl.active_capture_widgets:
            self.input_ctrl.cancel_active_listening_modes()
            return
        self.input_ctrl.cancel_active_listening_modes()
        self.input_ctrl.active_capture_widgets = {btn}
        btn.setText("Basın...")

        def captured(k: str) -> None:
            self.input_ctrl.active_capture_widgets.clear()
            self.global_settings["pedals"][p_key]["key"] = k
            btn.setText(f"Tuş: {k}")
            self._save_settings_cb()

        self.input_ctrl.waiting_for_key_callback = captured

    def refresh_base_keymap_table(self) -> None:
        self._updating_base_table = True
        tbl = self.base_kb_view.tbl_base_map
        tbl.setRowCount(0)
        for k, offset in self.global_settings.get("base_keymap", {}).items():
            row = tbl.rowCount()
            tbl.insertRow(row)
            item_k = QTableWidgetItem(k)
            item_k.setFlags(item_k.flags() & ~Qt.ItemFlag.ItemIsEditable)
            tbl.setItem(row, 0, item_k)
            tbl.setItem(row, 1, QTableWidgetItem(midi_to_spn(offset)))
        self._updating_base_table = False

    def on_tbl_base_map_edited(self, _item: QTableWidgetItem) -> None:
        if self._updating_base_table:
            return
        tbl = self.base_kb_view.tbl_base_map
        new_base = {}
        for row in range(tbl.rowCount()):
            it_k, it_s = tbl.item(row, 0), tbl.item(row, 1)
            if not (it_k and it_s):
                continue
            k, m = it_k.text().strip().lower(), spn_to_midi(it_s.text().strip())
            if k and m is not None:
                new_base[k] = m
        self.global_settings["base_keymap"] = new_base
        self._save_settings_cb()
        self._clear_focus_cb()

    def pick_key_for_base_map(self) -> None:
        btn = self.base_kb_view.btn_base_pick_key
        if self.input_ctrl.waiting_for_key_callback is not None and btn in self.input_ctrl.active_capture_widgets:
            self.input_ctrl.cancel_active_listening_modes()
            return
        self.input_ctrl.cancel_active_listening_modes()
        self.input_ctrl.active_capture_widgets = {btn}
        btn.setText("Basın...")

        def captured(k: str) -> None:
            self.input_ctrl.active_capture_widgets.clear()
            btn.setText(k)

        self.input_ctrl.waiting_for_key_callback = captured

    def add_or_update_base_keymap(self) -> None:
        bkv = self.base_kb_view
        k = bkv.btn_base_pick_key.text()
        if "asın" in k or "akala" in k:
            return
        if (midi_val := spn_to_midi(bkv.inp_base_spn.text().strip())) is not None:
            self.global_settings["base_keymap"][k] = midi_val
            self._save_settings_cb()
            self.refresh_base_keymap_table()
            bkv.inp_base_spn.clear()
        else:
            QMessageBox.warning(self.parent, "Geçersiz Nota", "Lütfen geçerli bir SPN notası girin (Örn: C4, D#3).")
        self._clear_focus_cb()

    def delete_base_keymap(self) -> None:
        tbl = self.base_kb_view.tbl_base_map
        if (row := tbl.currentRow()) >= 0:
            self.global_settings["base_keymap"].pop(tbl.item(row, 0).text(), None)
            self._save_settings_cb()
            self.refresh_base_keymap_table()
        self._clear_focus_cb()

    def reset_base_keymap(self) -> None:
        self.global_settings["base_keymap"] = DEFAULT_BASE_KEYMAP.copy()
        self._save_settings_cb()
        self.refresh_base_keymap_table()
        self._clear_focus_cb()

    def export_user_data_zip(self) -> None:
        self._save_all_ui_state_cb()
        default_name = f"PianoStudioPro_Yedek_{datetime.datetime.now().strftime('%Y-%m-%d_%H-%M')}.zip"
        out_zip, _ = QFileDialog.getSaveFileName(
            self.parent, "Tüm Kullanıcı Verilerini Yedekle (.zip)", default_name, "ZIP Arşivi (*.zip)"
        )
        if not out_zip:
            self._clear_focus_cb()
            return
        if not out_zip.lower().endswith(".zip"):
            out_zip += ".zip"
        try:
            export_user_data_archive(CONFIG_DIR, out_zip)
            QMessageBox.information(
                self.parent,
                "Yedekleme Başarılı",
                f"Tüm profiller, kayıtlar, parçalar ve ayarlar başarıyla yedeklendi:\n{out_zip}",
            )
        except Exception as exc:
            logger.error(f"Yedekleme hatası: {exc}")
            QMessageBox.critical(self.parent, "Yedekleme Hatası", f"Yedek dosyası oluşturulamadı:\n{exc}")
        self._clear_focus_cb()

    def import_user_data_zip(self) -> None:
        in_zip, _ = QFileDialog.getOpenFileName(
            self.parent, "Yedeklenmiş Kullanıcı Verilerini İçe Aktar (.zip)", "", "ZIP Arşivi (*.zip)"
        )
        if not in_zip or not os.path.exists(in_zip):
            self._clear_focus_cb()
            return
        ans = QMessageBox.question(
            self.parent,
            "Verileri İçe Aktar",
            "Seçilen yedek arşivindeki profiller, kayıtlar, parçalar ve ayarlar mevcut verilerinizin üzerine aktarılacak.\nDevam etmek istiyor musunuz?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if ans != QMessageBox.StandardButton.Yes:
            self._clear_focus_cb()
            return
        try:
            import_user_data_archive(CONFIG_DIR, in_zip)
            reloaded = self.settings_store.load()
            self.global_settings.clear()
            self.global_settings.update(reloaded)

            self.profile_ctrl.profiles = self.profile_repos["scene"].scan()
            self._repopulate_combo(self.top_bar.cmb_profile, self.profile_ctrl.profiles)

            self.calib_ctrl.calib_profiles = self.profile_repos["calib"].scan()
            self._repopulate_combo(self.calib_ctrl.view.cmb_calib_profile, self.calib_ctrl.calib_profiles)

            rp = self.audio_ctrl.engine_view.routing_panel
            self._repopulate_combo(rp.cmb_sound_profile, self.profile_repos["sound"].scan())
            self._repopulate_combo(rp.cmb_fx_profile, self.profile_repos["fx"].scan())

            self._on_zip_imported_cb()
            QMessageBox.information(
                self.parent, "İçe Aktarma Tamamlandı", "Yedek verileri başarıyla geri yüklendi ve stüdyoya uygulandı."
            )
        except Exception as exc:
            logger.error(f"İçe aktarma hatası: {exc}")
            QMessageBox.critical(self.parent, "İçe Aktarma Hatası", f"Yedek arşivi geri yüklenemedi:\n{exc}")
        self._clear_focus_cb()

    @staticmethod
    def _repopulate_combo(cmb: Any, items: List[str]) -> None:
        cmb.blockSignals(True)
        cmb.clear()
        cmb.addItems(items)
        cmb.blockSignals(False)
