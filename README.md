<img width="1365" height="768" alt="tarot_background" src="https://github.com/user-attachments/assets/ce15bd9b-3e3e-4f3f-8384-37677e149b89" />


# Tarot Adventure

A desktop tarot game where story choices are shaped by a randomly drawn card. Choose an action in the adventure, draw and reveal one card, and let its upright or reversed meaning influence what happens next.

The game can generate story scenes with Gemini. If Gemini is not configured or unavailable, it continues using the included offline story scenes and tarot meanings.

## Requirements

- Python 3
- Tkinter (included with many Python installations; Linux may require a separate `python3-tk` package)
- The Python packages listed in `requirements.txt`
- A Gemini API key only if you want AI-generated scenes

## Install

Clone the repository and enter its folder:

```bash
git clone https://github.com/<your-username>/<your-repository>.git
cd <your-repository>
```

Create a virtual environment and install dependencies.

**macOS / Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

**Windows PowerShell**

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

## Run

From the repository folder, launch the game:

```bash
python tarot_game.py
```

On Windows, run from the activated virtual environment:

```powershell
python tarot_game.py
```

## Play

1. Select **Start Story**.
2. Choose one of the available story actions. Click an action or press its number key.
3. Select **Draw One Card for This Choice** (or press **Enter** or **Space**).
4. Click the card in the main window to reveal it and continue the story.
5. Select **New Adventure** to start over.

The card meaning is shown in the main window. The adventure window keeps the story history as you play.

## Enable Gemini

AI-generated scenes are optional. Create a Gemini API key through [Google AI Studio](https://aistudio.google.com/app/apikey), then set it as an environment variable in the same terminal you use to launch the game.

**macOS / Linux**

```bash
export GEMINI_API_KEY="your-key"
python tarot_game.py
```

**Windows PowerShell**

```powershell
$env:GEMINI_API_KEY = "your-key"
python tarot_game.py
```

Keep the key private. Do not put it in the source code, README, screenshots, or a committed `.env` file. Gemini needs an internet connection; API quotas or charges may apply. Check Google's current Gemini API terms and pricing.

Without a key, or if Gemini cannot be reached, the game uses the offline story data and displays the card's guidance instead.

## Project files

- `tarot_game.py` — Tkinter desktop game
- `cardmeanings.py` — upright and reversed tarot meanings
- `cardimgs/` — tarot card artwork
- `assets/tarot_background.png` — game background
- `infinite_story/original_big.json` — offline story scenes and choices
- `infinite_story/infinite_story.py` — story loading and optional Gemini generation
- `requirements.txt` — Python package dependencies

Include these files and folders when publishing the repository. The image assets are either CC0 or generated with ChatGPT. Keep any source or license notes for CC0 artwork, and update this note if you add or replace assets. For more details see `credits.md`
