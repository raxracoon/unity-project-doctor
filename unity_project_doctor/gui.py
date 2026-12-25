"""Tkinter desktop interface for Unity Project Doctor."""

from __future__ import annotations

import json
import queue
import threading
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import Any

from . import __version__
from .checks import inspect_project
from .comparison import compare_reports
from .gui_helpers import filter_findings, format_summary
from .history import HistoryStorageError, ScanHistoryStore
from .html_report import render_html_report


STATUS_FILTERS = {
    "All findings": "ALL",
    "Errors": "ERROR",
    "Warnings": "WARNING",
    "Passed checks": "OK",
    "Information": "INFO",
}


class UnityProjectDoctorApp:
    """Desktop application. Scans run in a worker thread to keep the UI responsive."""

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title(f"Unity Project Doctor v{__version__}")
        self.root.geometry("1120x760")
        self.root.minsize(850, 600)

        self.project_path = tk.StringVar()
        self.filter_status = tk.StringVar(value="All findings")
        self.status_text = tk.StringVar(value="Choose a Unity project folder to begin.")
        self.summary_text = tk.StringVar(value="No scan has been run yet.")
        self._events: queue.Queue[tuple[str, Any]] = queue.Queue()
        self._scan_running = False
        self._last_report: dict[str, Any] | None = None
        self._previous_scan_report: dict[str, Any] | None = None
        self._previous_scan_at = ""
        self._history_store = ScanHistoryStore()
        self._history_window: tk.Toplevel | None = None

        self._configure_style()
        self._build_ui()
        self.root.after(100, self._poll_events)

    def _configure_style(self) -> None:
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("Title.TLabel", font=("Segoe UI", 19, "bold"))
        style.configure("Subtitle.TLabel", font=("Segoe UI", 9))
        style.configure("Summary.TLabel", font=("Segoe UI", 10, "bold"), padding=8)
        style.configure("Treeview", rowheight=27, font=("Segoe UI", 9))
        style.configure("Treeview.Heading", font=("Segoe UI", 9, "bold"))
        style.configure("Accent.TButton", font=("Segoe UI", 9, "bold"), padding=(12, 7))

    def _build_ui(self) -> None:
        outer = ttk.Frame(self.root, padding=18)
        outer.pack(fill="both", expand=True)

        header = ttk.Frame(outer)
        header.pack(fill="x")
        ttk.Label(header, text="Unity Project Doctor", style="Title.TLabel").pack(anchor="w")
        ttk.Label(
            header,
            text="Read-only diagnostics for Unity project structure and configuration",
            style="Subtitle.TLabel",
        ).pack(anchor="w", pady=(2, 14))

        choose = ttk.LabelFrame(outer, text="Unity project", padding=12)
        choose.pack(fill="x", pady=(0, 12))
        choose.columnconfigure(0, weight=1)
        path_entry = ttk.Entry(choose, textvariable=self.project_path)
        path_entry.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        ttk.Button(choose, text="Browse…", command=self._browse).grid(row=0, column=1, padx=(0, 8))
        self.scan_button = ttk.Button(
            choose, text="Scan project", style="Accent.TButton", command=self._start_scan
        )
        self.scan_button.grid(row=0, column=2)

        controls = ttk.Frame(outer)
        controls.pack(fill="x", pady=(0, 8))
        ttk.Label(controls, text="Show:").pack(side="left")
        filter_box = ttk.Combobox(
            controls,
            state="readonly",
            width=18,
            textvariable=self.filter_status,
            values=list(STATUS_FILTERS.keys()),
        )
        filter_box.pack(side="left", padx=(6, 14))
        filter_box.bind("<<ComboboxSelected>>", lambda _event: self._populate_findings())
        self.compare_button = ttk.Button(
            controls, text="Compare with previous scan", command=self._compare_previous_scan,
            state="disabled",
        )
        self.compare_button.pack(side="right", padx=(8, 0))
        self.history_button = ttk.Button(
            controls, text="Scan history…", command=self._open_history
        )
        self.history_button.pack(side="right", padx=(8, 0))
        self.export_html_button = ttk.Button(
            controls, text="Export HTML report…", command=self._export_html_report, state="disabled"
        )
        self.export_html_button.pack(side="right", padx=(8, 0))
        self.export_button = ttk.Button(
            controls, text="Export JSON…", command=self._export_report, state="disabled"
        )
        self.export_button.pack(side="right")

        summary = ttk.LabelFrame(outer, text="Scan summary", padding=8)
        summary.pack(fill="x", pady=(0, 10))
        self.summary_label = ttk.Label(summary, textvariable=self.summary_text, style="Summary.TLabel")
        self.summary_label.pack(anchor="w")

        results_frame = ttk.LabelFrame(outer, text="Findings", padding=8)
        results_frame.pack(fill="both", expand=True)
        results_frame.rowconfigure(0, weight=3)
        results_frame.rowconfigure(1, weight=1)
        results_frame.columnconfigure(0, weight=1)

        tree_area = ttk.Frame(results_frame)
        tree_area.grid(row=0, column=0, sticky="nsew")
        tree_area.rowconfigure(0, weight=1)
        tree_area.columnconfigure(0, weight=1)
        columns = ("status", "check", "message")
        self.tree = ttk.Treeview(tree_area, columns=columns, show="headings", selectmode="browse")
        self.tree.heading("status", text="Status")
        self.tree.heading("check", text="Check")
        self.tree.heading("message", text="Finding")
        self.tree.column("status", width=100, minwidth=85, stretch=False, anchor="center")
        self.tree.column("check", width=210, minwidth=150, stretch=False)
        self.tree.column("message", width=650, minwidth=250, stretch=True)
        self.tree.tag_configure("ERROR", foreground="#b42318")
        self.tree.tag_configure("WARNING", foreground="#9a6700")
        self.tree.tag_configure("OK", foreground="#16794b")
        self.tree.tag_configure("INFO", foreground="#475467")
        self.tree.grid(row=0, column=0, sticky="nsew")
        scrollbar = ttk.Scrollbar(tree_area, orient="vertical", command=self.tree.yview)
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.bind("<<TreeviewSelect>>", self._show_selected_finding)

        detail_frame = ttk.LabelFrame(results_frame, text="Finding details and suggested next step", padding=6)
        detail_frame.grid(row=1, column=0, sticky="nsew", pady=(8, 0))
        detail_frame.rowconfigure(0, weight=1)
        detail_frame.columnconfigure(0, weight=1)
        self.details = tk.Text(
            detail_frame, height=5, wrap="word", state="disabled",
            font=("Segoe UI", 9), relief="flat", padx=8, pady=6,
        )
        self.details.grid(row=0, column=0, sticky="nsew")
        details_scroll = ttk.Scrollbar(detail_frame, orient="vertical", command=self.details.yview)
        details_scroll.grid(row=0, column=1, sticky="ns")
        self.details.configure(yscrollcommand=details_scroll.set)
        self._set_details(
            "Select a finding to see its full description and suggested next step.\n\n"
            "Unity Project Doctor does not modify your project files."
        )

        footer = ttk.Frame(outer)
        footer.pack(fill="x", pady=(10, 0))
        self.progress = ttk.Progressbar(footer, mode="indeterminate", length=140)
        self.progress.pack(side="right", padx=(10, 0))
        ttk.Label(footer, textvariable=self.status_text).pack(side="left", fill="x", expand=True)

    def _browse(self) -> None:
        selected = filedialog.askdirectory(title="Select the Unity project root")
        if selected:
            self.project_path.set(selected)
            self.status_text.set("Project folder selected. Click Scan project when ready.")

    def _start_scan(self) -> None:
        if self._scan_running:
            return
        raw_path = self.project_path.get().strip().strip('"')
        if not raw_path:
            messagebox.showinfo("Choose a project", "Browse to the root folder of a Unity project first.")
            return
        project = Path(raw_path).expanduser()
        if not project.exists() or not project.is_dir():
            messagebox.showerror("Folder not found", "The selected path does not exist or is not a folder.")
            return

        self._scan_running = True
        self._previous_scan_report = None
        self._previous_scan_at = ""
        self.compare_button.configure(state="disabled")
        self.scan_button.configure(state="disabled")
        self.export_button.configure(state="disabled")
        self.progress.start(10)
        self.status_text.set("Scanning project… Your files are being inspected without changes.")
        self._set_details("Scan in progress. Larger projects may take a little longer.")
        worker = threading.Thread(target=self._scan_worker, args=(project,), daemon=True)
        worker.start()

    def _scan_worker(self, project: Path) -> None:
        try:
            report = inspect_project(project)
            self._events.put(("complete", report))
        except Exception as exc:  # Keep unexpected scan errors visible to the user.
            self._events.put(("failure", f"{type(exc).__name__}: {exc}"))

    def _poll_events(self) -> None:
        try:
            while True:
                kind, payload = self._events.get_nowait()
                if kind == "complete":
                    self._finish_scan(payload)
                elif kind == "failure":
                    self._finish_failure(payload)
        except queue.Empty:
            pass
        self.root.after(100, self._poll_events)

    def _finish_scan(self, report: dict[str, Any]) -> None:
        self._scan_running = False
        self.progress.stop()
        self.scan_button.configure(state="normal")
        self._last_report = report
        self.export_button.configure(state="normal")
        self.export_html_button.configure(state="normal")
        summary = report.get("summary", {})
        self.summary_text.set(format_summary(summary))
        try:
            previous_entry = self._find_previous_entry(report.get("project", ""))
            if previous_entry:
                previous_report = previous_entry.get("report")
                if isinstance(previous_report, dict):
                    self._previous_scan_report = previous_report
                    self._previous_scan_at = str(previous_entry.get("scanned_at", ""))
            self._history_store.add_report(report)
            history_note = " Saved to local scan history."
        except HistoryStorageError as exc:
            history_note = f" Could not save history: {exc}"
        self.compare_button.configure(
            state="normal" if self._previous_scan_report else "disabled"
        )
        self.status_text.set(f"Scan complete: {report.get('project', '')}.{history_note}")
        self.filter_status.set("All findings")
        self._populate_findings()
        if not report.get("is_directory", False):
            messagebox.showwarning("Scan completed with a problem", "The selected path could not be inspected as a project folder.")


    @staticmethod
    def _normalise_project_path(path: str) -> str:
        try:
            return str(Path(path).expanduser().resolve()).casefold()
        except (OSError, RuntimeError):
            return str(path).replace("\\", "/").casefold()

    def _find_previous_entry(self, project_path: str) -> dict[str, Any] | None:
        target = self._normalise_project_path(project_path)
        for entry in self._history_store.list_entries():
            if self._normalise_project_path(str(entry.get("project", ""))) == target:
                report = entry.get("report")
                if isinstance(report, dict):
                    return entry
        return None

    def _compare_previous_scan(self) -> None:
        if not self._last_report or not self._previous_scan_report:
            messagebox.showinfo(
                "No previous scan",
                "Run another scan of the same Unity project to compare results.",
                parent=self.root,
            )
            return
        try:
            comparison = compare_reports(self._previous_scan_report, self._last_report)
        except ValueError as exc:
            messagebox.showerror("Could not compare scans", str(exc), parent=self.root)
            return

        window = tk.Toplevel(self.root)
        window.title("Unity Project Doctor — Scan comparison")
        window.geometry("820x620")
        window.minsize(620, 420)
        window.transient(self.root)
        window.columnconfigure(0, weight=1)
        window.rowconfigure(2, weight=1)

        summary = comparison["summary"]
        summary_text = (
            f"New: {summary['introduced']}    "
            f"Resolved: {summary['resolved']}    "
            f"Severity changed: {summary['status_changed']}    "
            f"Unchanged: {summary['unchanged']}"
        )
        ttk.Label(
            window,
            text=f"Comparing with previous scan: {self._previous_scan_at or 'date unavailable'}",
            padding=(14, 12, 14, 3),
        ).grid(row=0, column=0, sticky="w")
        ttk.Label(window, text=summary_text, padding=(14, 3, 14, 10)).grid(
            row=1, column=0, sticky="w"
        )

        body = ttk.Frame(window, padding=(14, 0, 14, 12))
        body.grid(row=2, column=0, sticky="nsew")
        body.rowconfigure(0, weight=1)
        body.columnconfigure(0, weight=1)
        output = tk.Text(body, wrap="word", font=("Segoe UI", 9), padx=10, pady=10)
        output.grid(row=0, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(body, orient="vertical", command=output.yview)
        scroll.grid(row=0, column=1, sticky="ns")
        output.configure(yscrollcommand=scroll.set)

        def add_section(title: str, items: list[dict[str, Any]], kind: str) -> None:
            output.insert("end", f"{title} ({len(items)})\n", "heading")
            if not items:
                output.insert("end", "  None\n\n")
                return
            for item in items:
                if kind == "changed":
                    finding = item.get("current", {})
                    prefix = f"  {item.get('from', '?')} → {item.get('to', '?')}: "
                else:
                    finding = item.get("finding", {})
                    prefix = "  "
                output.insert(
                    "end",
                    prefix + f"[{finding.get('check', 'unknown')}] {finding.get('message', '')}\n",
                )
                suggestion = finding.get("suggestion")
                if suggestion:
                    output.insert("end", f"      Suggestion: {suggestion}\n")
            output.insert("end", "\n")

        output.tag_configure("heading", font=("Segoe UI", 10, "bold"))
        add_section("New findings since the previous scan", comparison["introduced"], "finding")
        add_section("Resolved findings", comparison["resolved"], "finding")
        add_section("Findings with changed severity", comparison["status_changed"], "changed")
        add_section("Unchanged findings", comparison["unchanged"], "finding")
        output.configure(state="disabled")
        ttk.Button(window, text="Close", command=window.destroy).grid(
            row=3, column=0, sticky="e", padx=14, pady=(0, 12)
        )

    def _finish_failure(self, message: str) -> None:
        self._scan_running = False
        self.progress.stop()
        self.scan_button.configure(state="normal")
        self.compare_button.configure(state="disabled")
        self.status_text.set("Scan failed. See the error message.")
        messagebox.showerror("Scan failed", message)

    def _populate_findings(self) -> None:
        for item in self.tree.get_children():
            self.tree.delete(item)
        if not self._last_report:
            return
        selected = self.filter_status.get()
        findings = filter_findings(
            self._last_report.get("findings", []), STATUS_FILTERS.get(selected, "ALL")
        )
        for index, item in enumerate(findings):
            status = str(item.get("status", "INFO")).upper()
            self.tree.insert(
                "", "end", iid=str(index),
                values=(status, item.get("check", ""), item.get("message", "")),
                tags=(status,),
            )
        if findings:
            first = self.tree.get_children()[0]
            self.tree.selection_set(first)
            self.tree.focus(first)
            self._show_selected_finding()
        else:
            self._set_details("No findings match the selected filter.")

    def _show_selected_finding(self, _event: Any = None) -> None:
        if not self._last_report:
            return
        selection = self.tree.selection()
        if not selection:
            return
        visible_items = filter_findings(
            self._last_report.get("findings", []),
            STATUS_FILTERS.get(self.filter_status.get(), "ALL")
        )
        try:
            finding = visible_items[int(selection[0])]
        except (ValueError, IndexError):
            return
        status = finding.get("status", "INFO")
        check = finding.get("check", "")
        message = finding.get("message", "")
        suggestion = finding.get("suggestion") or "No specific action is suggested for this finding."
        self._set_details(
            f"{status} — {check}\n\n{message}\n\nSuggested next step:\n{suggestion}"
        )

    def _set_details(self, content: str) -> None:
        self.details.configure(state="normal")
        self.details.delete("1.0", "end")
        self.details.insert("1.0", content)
        self.details.configure(state="disabled")

    def _export_report(self) -> None:
        if not self._last_report:
            return
        destination = filedialog.asksaveasfilename(
            title="Export scan report",
            defaultextension=".json",
            initialfile="unity-project-doctor-report.json",
            filetypes=(("JSON report", "*.json"), ("All files", "*.*")),
        )
        if not destination:
            return
        try:
            Path(destination).write_text(
                json.dumps(self._last_report, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
        except OSError as exc:
            messagebox.showerror("Could not save report", str(exc))
            return
        self.status_text.set(f"Report exported: {destination}")
        messagebox.showinfo("Report saved", "The JSON report was saved successfully.")


    def _export_html_report(self) -> None:
        if not self._last_report:
            return
        destination = filedialog.asksaveasfilename(
            title="Export HTML scan report",
            defaultextension=".html",
            initialfile="unity-project-doctor-report.html",
            filetypes=(("HTML report", "*.html"), ("All files", "*.*")),
        )
        if not destination:
            return
        try:
            Path(destination).write_text(
                render_html_report(self._last_report), encoding="utf-8"
            )
        except OSError as exc:
            messagebox.showerror("Could not save report", str(exc))
            return
        self.status_text.set(f"HTML report exported: {destination}")
        messagebox.showinfo("Report saved", "The HTML report was saved successfully.")

    def _open_history(self) -> None:
        if self._history_window is not None and self._history_window.winfo_exists():
            self._history_window.lift()
            return
        try:
            entries = self._history_store.list_entries()
        except HistoryStorageError as exc:
            messagebox.showerror("Could not open scan history", str(exc))
            return

        window = tk.Toplevel(self.root)
        self._history_window = window
        window.title("Unity Project Doctor — Scan history")
        window.geometry("850x430")
        window.minsize(650, 300)
        window.transient(self.root)
        window.columnconfigure(0, weight=1)
        window.rowconfigure(0, weight=1)

        frame = ttk.Frame(window, padding=12)
        frame.grid(row=0, column=0, sticky="nsew")
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(0, weight=1)
        columns = ("date", "project", "errors", "warnings", "passed")
        tree = ttk.Treeview(frame, columns=columns, show="headings", selectmode="browse")
        for column, label in (
            ("date", "Scanned"), ("project", "Project"), ("errors", "Errors"),
            ("warnings", "Warnings"), ("passed", "Passed"),
        ):
            tree.heading(column, text=label)
        tree.column("date", width=155, minwidth=135, stretch=False)
        tree.column("project", width=390, minwidth=200, stretch=True)
        for column in ("errors", "warnings", "passed"):
            tree.column(column, width=75, minwidth=65, stretch=False, anchor="center")
        tree.grid(row=0, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        scroll.grid(row=0, column=1, sticky="ns")
        tree.configure(yscrollcommand=scroll.set)

        def populate() -> None:
            for row in tree.get_children():
                tree.delete(row)
            try:
                current = self._history_store.list_entries()
            except HistoryStorageError as exc:
                messagebox.showerror("History error", str(exc), parent=window)
                return
            for entry in current:
                summary = entry.get("summary", {})
                tree.insert(
                    "", "end", iid=entry["id"],
                    values=(
                        entry.get("scanned_at", ""), entry.get("project", ""),
                        summary.get("errors", 0), summary.get("warnings", 0),
                        summary.get("passed", 0),
                    ),
                )
            if not current:
                self.status_text.set("Scan history is empty.")

        def selected_id() -> str | None:
            selection = tree.selection()
            return selection[0] if selection else None

        def load_selected() -> None:
            entry_id = selected_id()
            if not entry_id:
                messagebox.showinfo("Select a scan", "Choose a scan from the history list first.", parent=window)
                return
            try:
                entry = self._history_store.get_entry(entry_id)
            except HistoryStorageError as exc:
                messagebox.showerror("History error", str(exc), parent=window)
                return
            if not entry:
                messagebox.showwarning("Scan not found", "That history entry is no longer available.", parent=window)
                populate()
                return
            report = entry.get("report", {})
            if not isinstance(report, dict):
                messagebox.showerror("Invalid scan", "The saved report is invalid.", parent=window)
                return
            self._last_report = report
            self._previous_scan_report = None
            self._previous_scan_at = ""
            try:
                all_entries = self._history_store.list_entries()
                selected_index = next(
                    (index for index, candidate in enumerate(all_entries) if candidate.get("id") == entry_id),
                    -1,
                )
                target_path = self._normalise_project_path(str(report.get("project", "")))
                for older in all_entries[selected_index + 1:]:
                    if self._normalise_project_path(str(older.get("project", ""))) == target_path:
                        older_report = older.get("report")
                        if isinstance(older_report, dict):
                            self._previous_scan_report = older_report
                            self._previous_scan_at = str(older.get("scanned_at", ""))
                            break
            except HistoryStorageError:
                pass
            self.compare_button.configure(
                state="normal" if self._previous_scan_report else "disabled"
            )
            self.project_path.set(str(report.get("project", "")))
            self.summary_text.set(format_summary(report.get("summary", {})))
            self.filter_status.set("All findings")
            self.export_button.configure(state="normal")
            self.export_html_button.configure(state="normal")
            self._populate_findings()
            self.status_text.set(f"Loaded previous scan: {report.get('project', '')}")
            window.destroy()

        def delete_selected() -> None:
            entry_id = selected_id()
            if not entry_id:
                messagebox.showinfo("Select a scan", "Choose a scan to delete first.", parent=window)
                return
            if not messagebox.askyesno("Delete scan", "Delete the selected history entry? The Unity project will not be affected.", parent=window):
                return
            try:
                self._history_store.delete_entry(entry_id)
            except HistoryStorageError as exc:
                messagebox.showerror("History error", str(exc), parent=window)
                return
            populate()

        def clear_history() -> None:
            if not messagebox.askyesno("Clear scan history", "Delete all locally saved scan history? This cannot be undone. Unity projects will not be affected.", parent=window):
                return
            try:
                self._history_store.clear()
            except HistoryStorageError as exc:
                messagebox.showerror("History error", str(exc), parent=window)
                return
            populate()

        buttons = ttk.Frame(frame)
        buttons.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(10, 0))
        ttk.Button(buttons, text="Load selected", command=load_selected).pack(side="left")
        ttk.Button(buttons, text="Delete selected", command=delete_selected).pack(side="left", padx=8)
        ttk.Button(buttons, text="Clear history…", command=clear_history).pack(side="left")
        ttk.Button(buttons, text="Close", command=window.destroy).pack(side="right")
        tree.bind("<Double-1>", lambda _event: load_selected())
        populate()
        window.protocol("WM_DELETE_WINDOW", window.destroy)


def main() -> None:
    root = tk.Tk()
    UnityProjectDoctorApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
