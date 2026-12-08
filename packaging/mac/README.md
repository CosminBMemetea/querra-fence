# Querra Label for the Mac

The labelling page ([docs/labelling.md](../../docs/labelling.md)) as a Mac app: open **Querra Label**, pick a set of
drafted frames, and the page opens in the browser. Click **Stop** in the app's window when you are done; every save
(Enter) is already written to the set's folder.

```bash
packaging/mac/build.sh --install     # builds dist/Querra Label.app + a zip, installs to ~/Applications
```

- **What it lists:** every labelling set under `~/querra-data/real` (a folder with frames in `images/all`), newest
  first, with its frame and reviewed counts; "Another folder..." picks one anywhere else.
- **What it runs:** its own copy of `tools/label_drafts.py serve` and `tools/label_ui.html` on a free port on
  127.0.0.1 (not 8765, which the Foxglove tunnel uses), with the Mac's Python 3 (standard library only). Rebuild after
  changing either tool. A server left running by a closed session is stopped the next time the app starts.
- **What it does not do:** draft frames with a model. That still runs from the repo with the training venv
  (`tools/label_drafts.py draft`), as does `score`.
- **On another Mac:** copy the zip from `dist/`, unzip, move the app to Applications. It is signed ad hoc, not by an
  Apple developer account, so the first time: right-click → Open → Open. Without Python 3, macOS offers to install the
  command line tools (`xcode-select --install`).

Files: `build.sh`, `VERSION`, `label/main.applescript` (the app's windows), `label/sets.sh` (the list),
`label/start.sh` (start and stop the server).
