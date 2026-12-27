# DriftWithMe

**English** | [日本語](README.ja.md)

A pixel-art adventure designed for landscape play on a smartphone. Walk through a quiet, overgrown world with Jack and Fuse, meet the residents, work through cases at the office, and investigate the field. The story spans twelve weeks, with an ending and a collection room.

[Play in your browser](https://sejiseji.github.io/DriftWithMe/)

The hosted version follows the most recent publication and may differ from the development branch.

![Field controls in English](docs/readme/field-en.png)

## How to play on a phone

Open the game in your browser, turn the phone sideways, and tap to start. Choose **日本語** or **English** on the start screen, then select New Game or Continue. The game is designed to be playable without a keyboard.

| Touch control | What it does |
|---|---|
| Drag the ground | Walk in the direction of the drag. |
| Double-tap the ground | Walk automatically to a reachable destination. Manual movement cancels the route. |
| CHECK / REFILL / CHARGE (bottom left of the two action buttons) | Inspect or talk near a target, refill Jack's water, or charge Fuse. The label changes with context. |
| ACTION / GUARD / BUBBLE / ZAP / Focus (bottom right) | The available action changes with the opponent and combat phase. Hold GUARD to repel nearby threats; capture and deal with abnormal creatures as instructed by the game. |
| Return (left side, when available) | Return to the office during field work. |
| Speaker icon (upper right) | Toggle game audio. |
| **Ⅱ** (upper right) | Pause. In ordinary exploration, this opens the animated water screen. |
| NEXT / DONE and dialogue choices | Advance dialogue, select questions and answers, or close a panel. |

### Language and pause

Tap **Ⅱ** during exploration. On the animated water pause screen, tap **日本語** or **English** at the top left. Use **Close** at the top right to return to the game. Language selection does not reset your progress.

Tap **Settings** on the pause screen to turn audio on/off or access the reset and debug controls. Tap **Back** to return to the water screen. Reset requires confirmation and the reset/debug controls are intended for development or troubleshooting. The game may open the existing settings pause directly when the water screen is unavailable (for example, during combat).

![Language controls on the water pause screen](docs/readme/water-pause-en.png)

![Touch settings controls](docs/readme/settings-en.png)

### Optional keyboard controls (PC)

| Key | Action |
|---|---|
| Arrows / WASD | Move |
| E | Interact |
| Space / hold X in GUARD mode | Water barrier |
| X | Context-dependent action |
| Enter / Z | Advance or confirm when available |
| M | Open/close the animated water pause where available |
| Esc | Open the settings pause; Esc or Enter resumes from that menu |

A keyboard is not required for the normal mobile controls.

## Save data

Progress is saved on the device/browser. Continue resumes from the saved office checkpoint rather than an unfinished battle. The language preference is stored separately, so switching languages does not alter the story. Clearing browser site data may remove both.

The game uses Japanese and English display text, including dialogue and menus. Some artwork, internal identifiers and developer diagnostics are not translated.

## Development

Requires Python 3.11+ and Pyxel 2.9.9.

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
python main.py
```

On Windows PowerShell, activate with `.venv\Scripts\Activate.ps1` instead, or run the virtual environment's Python directly.

Web build and local server:

```sh
python scripts/build_web.py
python -m http.server 8000
```

Open http://127.0.0.1:8000/. The web host keeps the landscape aspect ratio and displays an orientation prompt in portrait mode. Map visibility and ground projection use optional Rust/WebAssembly acceleration with a Python fallback.

Validation:

```sh
python scripts/check_all.py
```

[Specification](docs/prototype_spec/) · [Localization notes (Japanese)](docs/LOCALIZATION.ja.md) · [Font licenses](docs/licenses/) · [Release checklist](docs/RELEASE_CHECKLIST.ja.md)

The development branch has been tested in a cloud desktop/browser environment. Physical iPhone Safari performance and touch behavior remain a release-check item.
