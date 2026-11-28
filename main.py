"""Titik masuk utama (entry point) aplikasi desktop KompresKu."""

from __future__ import annotations

from gui.app import KompresKuApp


def main() -> None:
    """Menjalankan antarmuka grafis KompresKu."""
    app = KompresKuApp()
    app.mainloop()


if __name__ == "__main__":
    main()
