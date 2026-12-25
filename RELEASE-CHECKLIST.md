# v0.5.0 Release Checklist

1. Run `python -m compileall -q unity_project_doctor tests launch_gui.py`.
2. Run `python -m unittest discover -s tests -v`.
3. On Windows, launch `run_gui_windows.bat` and verify:
   - A scan completes and appears in **Scan history…**.
   - A previous scan can be loaded from history.
   - One history entry can be deleted and all history can be cleared.
   - **Export HTML report…** saves a readable standalone HTML file.
   - Existing JSON export still works.
4. Build `UnityProjectDoctor.exe` on Windows with `build_windows_exe.bat` or the GitHub Actions workflow.
5. Test the executable on a Windows machine before publishing it.
6. Create/publish tag `v0.5.0` only after the Windows smoke test succeeds.

The app stores the last 30 reports locally under the user's application data directory. Review the README privacy note before sharing reports; they may include local project paths and diagnostic details.
