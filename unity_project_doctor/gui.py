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
from .gui_helpers import filter_findings, format_summary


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
        self.export_button = ttk.Button(
            controls, text="Export JSON report…", command=self._export_report, state="disabled"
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
        summary = report.get("summary", {})
        self.summary_text.set(format_summary(summary))
        self.status_text.set(f"Scan complete: {report.get('project', '')}")
        self.filter_status.set("All findings")
        self._populate_findings()
        if not report.get("is_directory", False):
            messagebox.showwarning("Scan completed with a problem", "The selected path could not be inspected as a project folder.")

    def _finish_failure(self, message: str) -> None:
        self._scan_running = False
        self.progress.stop()
        self.scan_button.configure(state="normal")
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


def main() -> None:
    root = tk.Tk()
    UnityProjectDoctorApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
