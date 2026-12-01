from __future__ import annotations

import tkinter as tk
from tkinter import ttk, messagebox
from typing import Callable
import pandas as pd

from src.session import DataSession


class ProfilePanel(ttk.Frame):
    """Tab 1: Dataset profile (dimensions, duplicates, column metrics) and raw/current data preview."""

    def __init__(self, parent: tk.Widget) -> None:
        super().__init__(parent, padding=10)
        self._build_ui()

    def _build_ui(self) -> None:
        # Top summary bar
        summary_frame = ttk.LabelFrame(self, text="Podsumowanie zbioru", padding=8)
        summary_frame.pack(fill="x", pady=(0, 8))

        self.lbl_dimensions = ttk.Label(summary_frame, text="Wymiary: -", font=("Segoe UI", 10, "bold"))
        self.lbl_dimensions.pack(side="left", padx=(0, 20))

        self.lbl_duplicates = ttk.Label(summary_frame, text="Pełne duplikaty: -", font=("Segoe UI", 10, "bold"))
        self.lbl_duplicates.pack(side="left", padx=(0, 20))

        # Split view: Column Profile (top) and Data Preview (bottom)
        paned = ttk.PanedWindow(self, orient="vertical")
        paned.pack(fill="both", expand=True)

        # 1. Column profile table
        prof_frame = ttk.LabelFrame(paned, text="Profil kolumn (typy, braki, unikalność, statystyki)", padding=6)
        paned.add(prof_frame, weight=1)

        prof_cols = ("column", "dtype", "missing", "missing_pct", "unique", "min", "median", "mean", "max")
        self.tree_profile = ttk.Treeview(prof_frame, columns=prof_cols, show="headings", height=8)

        headers = {
            "column": ("Kolumna", 140),
            "dtype": ("Typ", 80),
            "missing": ("Braki", 70),
            "missing_pct": ("Braki %", 75),
            "unique": ("Unikalne", 80),
            "min": ("Min", 85),
            "median": ("Mediana", 85),
            "mean": ("Średnia", 85),
            "max": ("Max", 85),
        }
        for col_id, (title, width) in headers.items():
            self.tree_profile.heading(col_id, text=title)
            self.tree_profile.column(col_id, width=width, anchor="center" if col_id != "column" else "w")

        prof_scroll = ttk.Scrollbar(prof_frame, orient="vertical", command=self.tree_profile.yview)
        self.tree_profile.configure(yscrollcommand=prof_scroll.set)
        self.tree_profile.pack(side="left", fill="both", expand=True)
        prof_scroll.pack(side="right", fill="y")

        # 2. Data rows preview table (first 50 rows)
        prev_frame = ttk.LabelFrame(paned, text="Podgląd danych (pierwsze 50 wierszy aktualnego zbioru)", padding=6)
        paned.add(prev_frame, weight=1)

        self.tree_preview = ttk.Treeview(prev_frame, show="headings", height=10)
        prev_y_scroll = ttk.Scrollbar(prev_frame, orient="vertical", command=self.tree_preview.yview)
        prev_x_scroll = ttk.Scrollbar(prev_frame, orient="horizontal", command=self.tree_preview.xview)
        self.tree_preview.configure(yscrollcommand=prev_y_scroll.set, xscrollcommand=prev_x_scroll.set)

        prev_y_scroll.pack(side="right", fill="y")
        prev_x_scroll.pack(side="bottom", fill="x")
        self.tree_preview.pack(side="left", fill="both", expand=True)

    def refresh(self, session: DataSession | None) -> None:
        """Reload profile metrics and preview table from the active session."""
        for item in self.tree_profile.get_children():
            self.tree_profile.delete(item)
        for item in self.tree_preview.get_children():
            self.tree_preview.delete(item)

        if session is None:
            self.lbl_dimensions.config(text="Wymiary: brak danych")
            self.lbl_duplicates.config(text="Pełne duplikaty: -")
            return

        profile = session.get_profile(use_raw=False)
        self.lbl_dimensions.config(text=f"Wymiary: {profile.rows} wierszy × {profile.cols} kolumn")
        self.lbl_duplicates.config(text=f"Pełne duplikaty: {profile.exact_duplicates}")

        for col_name, row in profile.column_summary.iterrows():
            if not profile.numeric_stats.empty and col_name in profile.numeric_stats.index:
                st = profile.numeric_stats.loc[col_name]
                min_v, med_v, mean_v, max_v = st["min"], st["median"], st["mean"], st["max"]
            else:
                min_v = med_v = mean_v = max_v = "-"

            self.tree_profile.insert(
                "",
                "end",
                values=(
                    col_name,
                    row["dtype"],
                    int(row["missing_count"]),
                    f"{row['missing_pct']:.2f}%",
                    int(row["unique_count"]),
                    min_v,
                    med_v,
                    mean_v,
                    max_v,
                ),
            )

        # Populate preview rows
        cols = list(session.current.columns)
        self.tree_preview["columns"] = cols
        for col in cols:
            self.tree_preview.heading(col, text=col)
            self.tree_preview.column(col, width=110, anchor="w")

        preview_df = session.current.head(50)
        for _, data_row in preview_df.iterrows():
            formatted_vals = ["NaN" if pd.isna(v) else str(v) for v in data_row]
            self.tree_preview.insert("", "end", values=formatted_vals)


class CleaningPanel(ttk.Frame):
    """Tab 2: Interactive data cleaning rules, outlier handling, reset, and audit log."""

    def __init__(
        self,
        parent: tk.Widget,
        get_session: Callable[[], DataSession | None],
        on_data_changed: Callable[[], None],
    ) -> None:
        super().__init__(parent, padding=10)
        self.get_session = get_session
        self.on_data_changed = on_data_changed
        self.column_combos: list[ttk.Combobox] = []
        self._build_ui()

    def _build_ui(self) -> None:
        controls_frame = ttk.Frame(self)
        controls_frame.pack(fill="x", pady=(0, 10))

        # Left column: Duplicates & Type Conversion & Missing Values
        left_col = ttk.Frame(controls_frame)
        left_col.pack(side="left", fill="both", expand=True, padx=(0, 6))

        # 1. Global actions (Duplicates + Reset)
        grp_global = ttk.LabelFrame(left_col, text="1. Operacje globalne i sesja", padding=8)
        grp_global.pack(fill="x", pady=(0, 8))

        ttk.Button(grp_global, text="Usuń pełne duplikaty", command=self._handle_duplicates).pack(
            side="left", padx=(0, 8)
        )
        ttk.Button(grp_global, text="Przywróć dane surowe (RESET)", command=self._handle_reset).pack(
            side="left"
        )

        # 2. Missing values & Type conversion
        grp_missing = ttk.LabelFrame(left_col, text="2. Konwersja typów i braki danych", padding=8)
        grp_missing.pack(fill="x")

        ttk.Label(grp_missing, text="Kolumna:").grid(row=0, column=0, sticky="w", pady=3)
        self.cb_missing_col = ttk.Combobox(grp_missing, state="readonly", width=22)
        self.cb_missing_col.grid(row=0, column=1, sticky="ew", padx=5, pady=3)
        self.column_combos.append(self.cb_missing_col)

        ttk.Button(
            grp_missing,
            text="Konwertuj na liczby (błędy -> NaN)",
            command=self._handle_to_numeric,
        ).grid(row=0, column=2, padx=5, pady=3)

        ttk.Label(grp_missing, text="Strategia braków:").grid(row=1, column=0, sticky="w", pady=3)
        self.cb_missing_strategy = ttk.Combobox(
            grp_missing,
            state="readonly",
            width=22,
            values=["median", "mean", "mode", "drop_rows", "constant"],
        )
        self.cb_missing_strategy.set("median")
        self.cb_missing_strategy.grid(row=1, column=1, sticky="ew", padx=5, pady=3)

        ttk.Label(grp_missing, text="Stała wartość:").grid(row=2, column=0, sticky="w", pady=3)
        self.ent_fill_value = ttk.Entry(grp_missing, width=24)
        self.ent_fill_value.grid(row=2, column=1, sticky="ew", padx=5, pady=3)

        ttk.Button(grp_missing, text="Zastosuj strategię braków", command=self._handle_missing).grid(
            row=2, column=2, padx=5, pady=3
        )

        # Right column: Range Rules & Outliers (IQR)
        right_col = ttk.Frame(controls_frame)
        right_col.pack(side="left", fill="both", expand=True, padx=(6, 0))

        # 3. Range validation rule
        grp_range = ttk.LabelFrame(right_col, text="3. Reguła poprawnych wartości (zakres)", padding=8)
        grp_range.pack(fill="x", pady=(0, 8))

        ttk.Label(grp_range, text="Kolumna:").grid(row=0, column=0, sticky="w", pady=3)
        self.cb_range_col = ttk.Combobox(grp_range, state="readonly", width=20)
        self.cb_range_col.grid(row=0, column=1, columnspan=3, sticky="ew", padx=5, pady=3)
        self.column_combos.append(self.cb_range_col)

        ttk.Label(grp_range, text="Min:").grid(row=1, column=0, sticky="w", pady=3)
        self.ent_min = ttk.Entry(grp_range, width=10)
        self.ent_min.grid(row=1, column=1, sticky="w", padx=5, pady=3)

        ttk.Label(grp_range, text="Max:").grid(row=1, column=2, sticky="w", pady=3)
        self.ent_max = ttk.Entry(grp_range, width=10)
        self.ent_max.grid(row=1, column=3, sticky="w", padx=5, pady=3)

        ttk.Label(grp_range, text="Akcja:").grid(row=2, column=0, sticky="w", pady=3)
        self.cb_range_action = ttk.Combobox(
            grp_range,
            state="readonly",
            width=18,
            values=["to_nan", "clip", "drop_rows"],
        )
        self.cb_range_action.set("to_nan")
        self.cb_range_action.grid(row=2, column=1, columnspan=2, sticky="ew", padx=5, pady=3)

        ttk.Button(grp_range, text="Zastosuj regułę", command=self._handle_range).grid(
            row=2, column=3, padx=5, pady=3
        )

        # 4. Outliers (IQR)
        grp_outlier = ttk.LabelFrame(right_col, text="4. Obserwacje odstające (metoda IQR)", padding=8)
        grp_outlier.pack(fill="x")

        ttk.Label(grp_outlier, text="Kolumna:").grid(row=0, column=0, sticky="w", pady=3)
        self.cb_outlier_col = ttk.Combobox(grp_outlier, state="readonly", width=20)
        self.cb_outlier_col.grid(row=0, column=1, columnspan=2, sticky="ew", padx=5, pady=3)
        self.column_combos.append(self.cb_outlier_col)

        ttk.Label(grp_outlier, text="Mnożnik IQR:").grid(row=1, column=0, sticky="w", pady=3)
        self.ent_iqr_factor = ttk.Entry(grp_outlier, width=10)
        self.ent_iqr_factor.insert(0, "1.5")
        self.ent_iqr_factor.grid(row=1, column=1, sticky="w", padx=5, pady=3)

        self.cb_outlier_action = ttk.Combobox(
            grp_outlier,
            state="readonly",
            width=14,
            values=["flag", "clip", "drop_rows"],
        )
        self.cb_outlier_action.set("flag")
        self.cb_outlier_action.grid(row=1, column=2, sticky="ew", padx=5, pady=3)

        ttk.Button(grp_outlier, text="Wykonaj IQR", command=self._handle_outliers).grid(
            row=1, column=3, padx=5, pady=3
        )

        # Bottom: Audit log viewer
        log_frame = ttk.LabelFrame(self, text="Ślad zmian (Audit Log)", padding=8)
        log_frame.pack(fill="both", expand=True)

        self.txt_audit = tk.Text(log_frame, height=12, state="disabled", wrap="word", font=("Consolas", 9))
        log_scroll = ttk.Scrollbar(log_frame, orient="vertical", command=self.txt_audit.yview)
        self.txt_audit.configure(yscrollcommand=log_scroll.set)
        self.txt_audit.pack(side="left", fill="both", expand=True)
        log_scroll.pack(side="right", fill="y")

    def refresh(self, session: DataSession | None) -> None:
        """Update column dropdowns and audit log text."""
        cols = list(session.current.columns) if session is not None else []
        for cb in self.column_combos:
            current_val = cb.get()
            cb["values"] = cols
            if current_val in cols:
                cb.set(current_val)
            elif cols:
                cb.set(cols[0])
            else:
                cb.set("")

        self.txt_audit.config(state="normal")
        self.txt_audit.delete("1.0", "end")
        if session is None or not session.audit_log:
            self.txt_audit.insert("end", "Brak zarejestrowanych operacji w bieżącej sesji.")
        else:
            for idx, entry in enumerate(session.audit_log, start=1):
                self.txt_audit.insert("end", f"{idx}. {entry.format_line()}\n")
        self.txt_audit.config(state="disabled")

    def _require_session(self) -> DataSession:
        session = self.get_session()
        if session is None:
            raise RuntimeError("Najpierw wczytaj plik CSV za pomocą przycisku na górnym pasku.")
        return session

    def _run_safe(self, action_fn: Callable[[], str]) -> None:
        try:
            msg = action_fn()
            self.on_data_changed()
            messagebox.showinfo("Operacja zakończona", msg)
        except Exception as exc:
            messagebox.showerror("Błąd walidacji lub operacji", str(exc))

    def _handle_duplicates(self) -> None:
        def op() -> str:
            session = self._require_session()
            removed = session.drop_duplicates()
            return f"Usunięto pełnych duplikatów: {removed}."

        self._run_safe(op)

    def _handle_reset(self) -> None:
        def op() -> str:
            session = self._require_session()
            session.reset()
            return "Przywrócono oryginalne dane surowe."

        self._run_safe(op)

    def _handle_to_numeric(self) -> None:
        def op() -> str:
            session = self._require_session()
            col = self.cb_missing_col.get()
            if not col:
                raise ValueError("Wybierz kolumnę z listy.")
            affected = session.convert_to_numeric(col)
            return f"Skonwertowano kolumnę '{col}' na liczby. Błędne wartości zamienione na NaN: {affected}."

        self._run_safe(op)

    def _handle_missing(self) -> None:
        def op() -> str:
            session = self._require_session()
            col = self.cb_missing_col.get()
            if not col:
                raise ValueError("Wybierz kolumnę do obsługi braków.")
            strategy = self.cb_missing_strategy.get()
            fill_val = self.ent_fill_value.get() if strategy == "constant" else None
            affected = session.clean_missing(col, strategy=strategy, fill_value=fill_val)
            return f"Obsłużono braki w kolumnie '{col}' (strategia: {strategy}). Zmieniono rekordów: {affected}."

        self._run_safe(op)

    def _handle_range(self) -> None:
        def op() -> str:
            session = self._require_session()
            col = self.cb_range_col.get()
            if not col:
                raise ValueError("Wybierz kolumnę dla reguły zakresu.")

            min_raw = self.ent_min.get().strip()
            max_raw = self.ent_max.get().strip()
            try:
                min_val = float(min_raw) if min_raw else None
                max_val = float(max_raw) if max_raw else None
            except ValueError as e:
                raise ValueError("Wartości Min i Max muszą być poprawnymi liczbami.") from e

            action = self.cb_range_action.get()
            affected = session.apply_range_rule(col, min_val=min_val, max_val=max_val, action=action)
            return f"Reguła zakresu dla '{col}' zastosowana (akcja: {action}). Dotknięto rekordów: {affected}."

        self._run_safe(op)

    def _handle_outliers(self) -> None:
        def op() -> str:
            session = self._require_session()
            col = self.cb_outlier_col.get()
            if not col:
                raise ValueError("Wybierz kolumnę do analizy IQR.")
            try:
                factor = float(self.ent_iqr_factor.get().strip())
            except ValueError as e:
                raise ValueError("Mnożnik IQR musi być liczbą (np. 1.5).") from e
            if factor <= 0:
                raise ValueError("Mnożnik IQR musi być liczbą dodatnią.")

            action = self.cb_outlier_action.get()
            affected = session.process_outliers(col, factor=factor, action=action)
            return f"Analiza IQR dla '{col}' zakończona (akcja: {action}). Wykryto/zmieniono rekordów: {affected}."

        self._run_safe(op)


class VisualizationSetupPanel(ttk.Frame):
    """Tab 3: Parameter selection for charts (ready for FigureCanvasTkAgg embedding in Lab 9)."""

    def __init__(self, parent: tk.Widget) -> None:
        super().__init__(parent, padding=10)
        self._build_ui()

    def _build_ui(self) -> None:
        bar = ttk.LabelFrame(self, text="Parametry wykresu", padding=8)
        bar.pack(fill="x", pady=(0, 10))

        ttk.Label(bar, text="Typ wykresu:").grid(row=0, column=0, padx=5, pady=4, sticky="w")
        self.cb_chart_type = ttk.Combobox(
            bar,
            state="readonly",
            width=16,
            values=["histogram", "scatter", "box", "bar"],
        )
        self.cb_chart_type.set("histogram")
        self.cb_chart_type.grid(row=0, column=1, padx=5, pady=4)

        ttk.Label(bar, text="Oś X / Główna:").grid(row=0, column=2, padx=5, pady=4, sticky="w")
        self.cb_x_col = ttk.Combobox(bar, state="readonly", width=20)
        self.cb_x_col.grid(row=0, column=3, padx=5, pady=4)

        ttk.Label(bar, text="Oś Y (opcjonalnie):").grid(row=0, column=4, padx=5, pady=4, sticky="w")
        self.cb_y_col = ttk.Combobox(bar, state="readonly", width=20)
        self.cb_y_col.grid(row=0, column=5, padx=5, pady=4)

        self.plot_area = ttk.LabelFrame(self, text="Obszar podglądu wykresu (osadzenie Figure w Lab 9)", padding=10)
        self.plot_area.pack(fill="both", expand=True)
        ttk.Label(
            self.plot_area,
            text="Wybór kolumn jest zsynchronizowany z aktywną sesją. Osadzenie wykresu i eksport dodamy w Lab 9.",
            foreground="#555555",
        ).pack(expand=True)

    def refresh(self, session: DataSession | None) -> None:
        """Synchronize X and Y column selectors with current dataset."""
        cols = list(session.current.columns) if session is not None else []
        self.cb_x_col["values"] = cols
        self.cb_y_col["values"] = [""] + cols

        if cols:
            if self.cb_x_col.get() not in cols:
                self.cb_x_col.set(cols[0])
            if self.cb_y_col.get() not in cols:
                self.cb_y_col.set("")
        else:
            self.cb_x_col.set("")
            self.cb_y_col.set("")
