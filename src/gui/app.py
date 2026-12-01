from __future__ import annotations

import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path

from src.session import DataSession
from src.gui.panels import ProfilePanel, CleaningPanel, VisualizationSetupPanel


class DataStudioApp(tk.Tk):
    """Main Tkinter application window managing session state without global variables."""

    def __init__(self) -> None:
        super().__init__()
        self.title("Studio Jakości i Wizualizacji Danych (Python / Pandas / Tkinter)")
        self.geometry("1120x740")
        self.minsize(920, 620)

        # Single source of truth for application state
        self.session: DataSession | None = None

        self._configure_style()
        self._build_layout()
        self.refresh_all()

    def _configure_style(self) -> None:
        style = ttk.Style(self)
        if "clam" in style.theme_names():
            style.theme_use("clam")

    def _build_layout(self) -> None:
        # Top navigation / file toolbar
        toolbar = ttk.Frame(self, padding=(10, 8))
        toolbar.pack(fill="x")

        btn_open = ttk.Button(toolbar, text="Wczytaj plik CSV...", command=self.open_csv_dialog)
        btn_open.pack(side="left", padx=(0, 12))

        self.lbl_file_status = ttk.Label(
            toolbar,
            text="Nie wczytano pliku. Kliknij 'Wczytaj plik CSV...', aby rozpocząć.",
            font=("Segoe UI", 9, "italic"),
        )
        self.lbl_file_status.pack(side="left")

        ttk.Separator(self, orient="horizontal").pack(fill="x")

        # Main tabbed workspace
        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True, padx=10, pady=8)

        self.profile_panel = ProfilePanel(self.notebook)
        self.cleaning_panel = CleaningPanel(
            self.notebook,
            get_session=lambda: self.session,
            on_data_changed=self.refresh_all,
        )
        self.viz_panel = VisualizationSetupPanel(self.notebook)

        self.notebook.add(self.profile_panel, text="1. Profil i podgląd danych")
        self.notebook.add(self.cleaning_panel, text="2. Czyszczenie i ślad zmian")
        self.notebook.add(self.viz_panel, text="3. Wizualizacje i eksport")

        # Bottom status bar
        self.status_bar = ttk.Label(self, text="Gotowy.", relief="sunken", anchor="w", padding=(8, 3))
        self.status_bar.pack(fill="x", side="bottom")

    def open_csv_dialog(self) -> None:
        """Open file dialog and safely load selected CSV into a new DataSession."""
        file_path_str = filedialog.askopenfilename(
            title="Wybierz plik CSV",
            filetypes=[("Pliki CSV", "*.csv"), ("Wszystkie pliki", "*.*")],
        )
        if not file_path_str:
            return

        file_path = Path(file_path_str)
        try:
            self.session = DataSession.from_csv(file_path)
            self.lbl_file_status.config(
                text=f"Aktywny plik: {self.session.source_name}",
                font=("Segoe UI", 9, "bold"),
            )
            self.status_bar.config(text=f"Pomyślnie wczytano: {file_path}")
            self.refresh_all()
        except Exception as exc:
            # Invalid file never crashes the GUI; shows actionable feedback
            messagebox.showerror(
                "Błąd wczytywania pliku CSV",
                f"Nie udało się otworzyć pliku '{file_path.name}'.\n\n"
                f"Szczegóły: {exc}\n\n"
                "Wskazówka: Sprawdź, czy plik nie jest pusty, ma poprawne nagłówki kolumn "
                "oraz używa separatora ',' lub ';'.",
            )
            self.status_bar.config(text=f"Błąd wczytywania pliku: {file_path.name}")

    def refresh_all(self) -> None:
        """Refresh all UI tabs whenever dataset or session state changes."""
        self.profile_panel.refresh(self.session)
        self.cleaning_panel.refresh(self.session)
        self.viz_panel.refresh(self.session)

        if self.session is not None:
            rows, cols = self.session.current.shape
            ops_count = len(self.session.audit_log)
            self.status_bar.config(
                text=f"Sesja: {self.session.source_name} | Aktualny rozmiar: {rows} × {cols} | Wykonane operacje: {ops_count}"
            )
