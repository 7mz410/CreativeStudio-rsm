# Right-to-left interface (Creative Studio)

Since the upstream sync of 2026-12-18, rsm uses upstream's own right-to-left support: the craft UI
framework lays the interface out from `craft::i18n::Direction` (Preferences › User Interface ›
Direction, or the language's direction), and upstream ships an Arabic catalog.

Our earlier patch (a vendored egui with `egui::set_rtl`, `i18n/bidi.rs` visual ordering, and the
tool bar and checkbox flips in `studio/rebrand.py`) was removed then. `studio/rebrand.py` only
merges our Arabic wording into upstream's `ar.tsv` (ours wins on the same key).
