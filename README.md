# Orbit · Mind maps for Windows

Orbit is a desktop editor for drawing mind maps with formatted text, LaTeX formulas and automatic radial layouts. It saves your maps locally and works offline after setup. No account is required.

[![Download Orbit for Windows x64 (ZIP)](docs/download-windows.svg)](https://github.com/hayaro99/Orbit/releases/latest/download/Orbit-Windows-x64.zip)

[All releases](https://github.com/hayaro99/Orbit/releases) · [What's new](CHANGELOG.md) · [Run from source](#run-from-source)

## Open the Windows app

1. Download **Orbit-Windows-x64.zip** using the button above.
2. Right-click the ZIP in File Explorer and choose **Extract All**.
3. Open the extracted **Orbit** folder and double-click **Orbit.exe**. Keep the **app** and **runtime** folders beside it. You can create a desktop shortcut to the launcher.

The portable build targets Windows 11 x64 and includes Python, Qt and the formula renderer. You can run it without installing Python or TeX. The executable is unsigned.

To update, close Orbit and extract the new release into a fresh folder. Your maps, templates and settings are stored separately. See [Files and recovery](#files-and-recovery) for their locations.

## Run from source

The **Code → Download ZIP** archive contains the source files. Follow these steps if you want to run or modify the Python code yourself.

### 1. Download the project

[Download the source ZIP](https://github.com/hayaro99/Orbit/archive/refs/heads/main.zip) or choose **Code → Download ZIP** on the [repository page](https://github.com/hayaro99/Orbit). In File Explorer, right-click the ZIP, select **Extract All** and open the extracted `Orbit-main` folder.

If you use Git, you can clone the repository instead.

```powershell
git clone https://github.com/hayaro99/Orbit.git
cd Orbit
```

### 2. Check the requirements

- **Windows 11 x64** is the target platform.
- **64-bit Python 3.12** is the recommended version. If you need Python, install the [Python install manager for Windows](https://www.python.org/downloads/windows/), open a new PowerShell window and run `py install 3.12`.
- **Internet access** is needed for the initial download and package installation. The setup command installs PySide6 Essentials, ZiaMath, ZiaFont and latex2mathml at the versions listed in [app/requirements.txt](app/requirements.txt). You can use formulas without installing a separate TeX distribution.

### 3. Set up Orbit once

Open PowerShell in the **project root**, the folder containing both `README.md` and `app`. In File Explorer, you can open that folder, type `powershell` in the address bar and press Enter.

Run these commands one at a time to create an isolated Python environment for Orbit and install its dependencies.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r .\app\requirements.txt
```

If Windows does not recognize `py` but `python --version` reports Python 3.12, use `python -m venv .venv` for the first command. You can run the environment's Python directly without activating it.

### 4. Start Orbit

Run this command from the project root now and each time you want to open Orbit.

```powershell
.\.venv\Scripts\python.exe .\app\main.py
```

Choose **New map**, give it a name, select a template and click **Create map**. Right-click the canvas to add your first bubble. You can also open the topology example as an editable copy. Press **F1** for controls.

### Troubleshooting

- **PowerShell cannot find a file or folder.** Run `Get-ChildItem` and check that `README.md` and `app` appear together. If `.venv` is missing, repeat step 3 in that folder.
- **A module is missing.** Rerun the package installation command in step 3, then use the exact launch command in step 4. Repeat the installation command after an update if `app/requirements.txt` changes.
- **Orbit closes unexpectedly.** Check the message in PowerShell and look for `%LOCALAPPDATA%\OrbitMaps\error.log`.

## Templates and backgrounds

1. From **My mind maps**, open **Templates**. Choose **Classic** or another starting point, then click **New**.
2. Name your template. Set the font, text style, alignment, bubble shape and starting dimensions. Choose the bubble fill and outline, connection style, canvas color and background opacity. Bubble and background opacity are independent. The preview updates as you work.
3. Click a swatch under **Quick fill colors** to set one of eight shortcuts for bubble fills. The other eight saved colors are available in the full color picker. Check **Default for new maps** if you want this template preselected, then click **Save template**.
4. Use **New map** to pick a template for each map. To change the default later, select a template and click **Make default**. You can edit, rename or delete your own templates. Classic always remains available.

Each map keeps a copy of its settings. Editing or deleting a template leaves saved maps alone. Maps and templates created before the opacity control keep their original background color at 100% opacity. Classic uses your shared favorite colors. Custom templates have their own palette, and changes to those colors in the editor stay with that map.

To change an open map, use the **Design** menu. You can undo each change with **Ctrl+Z**.

- **Background color** sets the canvas color.
- **Background opacity** previews the effect as you move the slider, enter a percentage or use the arrows. Choose **Apply** to keep the change or **Cancel** to discard it. At 0% the background is transparent. At 100% it is solid. Bubbles, links and text retain their own colors and opacity.
- **Apply template** changes the background, palette and defaults for new bubbles and links. Existing bubbles and links keep their individual formatting.

The checkerboard in the editor and previews indicates transparency. It stays out of exports. PNG and SVG preserve transparency, so you can place a map over your own slide or document background. PDF viewers usually display the page against white.

## Draw and edit

| Action | Control |
|---|---|
| Add a bubble | Right-click empty space and type immediately. Left-click empty space to clear the selection. |
| Finish writing | Enter. Use Shift+Enter for another line. Esc cancels the current inline edit. |
| Change existing text | Select the bubble, then press F2 or Enter. |
| Move and resize | Drag a bubble or one of its eight handles. Narrowing a bubble wraps text and increases its height as needed. |
| Edit its properties | Right-click the bubble. Scroll the right panel for size, coordinates, ID, links and central concept. |
| Style selected words | Highlight them **in the panel** and use its font, size, color, B, I or U controls. Without a selection the controls apply to all existing text. |
| Adjust font size | Type a size or click ▲ or ▼ to change it by one point per click. The same arrows are available in the template designer. |
| Quickly change a fill | Right-click a bubble and click a swatch under **Fill**. The **Quick fill** row shows up to eight colors, with duplicates shown once. Orbit supplies a starter palette if you have no saved colors. |
| Save preferred colors | In the color picker, select a custom slot, choose a color and use Add to Custom Colors. |
| Connect two ideas | Double-click the first bubble, holding the second press as you drag to the target. Alternatively, release and click the target. Esc cancels. |
| Bend a link | Click it and drag its purple handle. Right-click for direction, reverse, solid, dashed, dotted, bend, width, color and label. |
| Connect by ID | Enter one or more existing IDs separated by commas in the bubble panel and click Link. Each pair can have one link. |
| Move several bubbles | Ctrl+click to toggle a selection, or hold Ctrl or Shift and drag an empty area to select a group. Drag any selected bubble. |
| Duplicate, cut, copy, paste | Ctrl+D, Ctrl+X, Ctrl+C and Ctrl+V work within the current map. Internal links are copied with a group. |
| Navigate | Wheel to zoom, left-drag empty space to pan, Ctrl+0 to fit. Click the zoom percentage to reset to 100%. |
| Nudge the selection | Arrow keys move one unit. Hold Shift to move ten. |
| Find | Ctrl+F selects matching concepts or an exact ID and centers the first match. Home search covers titles and text in the current folder. |
| Undo and redo | Ctrl+Z and Ctrl+Y on the canvas, or use the top arrows. Text fields also have their own undo. |
| Remove selection | Delete. Removing a bubble removes its attached links. |
| Save and return | Ctrl+S writes immediately. Ctrl+W goes back to My mind maps. |

With Classic, new bubbles are white ellipses with a black border, 180 × 80 logical pixels. The displayed coordinates use the initial center of the canvas as the origin. Positive X points right and positive Y points up. The saved JSON uses Qt's downward Y axis internally. Each visible ID is independent of the internal reference used by links.

## Formulas

Type math between dollar signs, for example `$H_n(X;\mathbb{Q})$` or `$$\frac{a}{b}$$`. You can also use `\(...\)` or `\[...\]`. The LaTeX button in the right panel accepts the formula without delimiters. Use Enter to leave inline editing and see the typeset result. Return to the editor to change the source.

Orbit uses latex2mathml and ZiaMath for a subset of LaTeX mathematics. It does not run TeX or load custom packages. Unsupported commands may appear literally or produce an incomplete rendering. If parsing fails, the source stays visible. Exported formulas use high-resolution embedded images, including in SVG and PDF.

## Arrange

Right-click your main concept, scroll down and check **Central concept for radial layout**. Click **Arrange**. Without a designated root, Orbit uses a vertex with minimum eccentricity, then breaks ties using total distance and degree. Directed links count as undirected for layout.

To fine-tune spacing, edit `BUBBLE_GAP = 18.0` near the top of [app/radial.py](app/radial.py). This sets the minimum gap in logical pixels between bubble bounding boxes, including their outlines. Try `12.0` for a tighter map or `28.0` for more space. Use a nonnegative value. Save the file, restart Orbit and click **Arrange**. Existing positions stay unchanged until you arrange again.

Each connected component gets its own arrangement. The layout fits elliptical rings to the sizes of the bubbles, with twice the gap between components. A breadth-first tree assigns angular space to subtrees according to bubble sizes. With extra links the algorithm tries different branch orders and favors fewer straight-line crossings. Search is bounded, and for more than 500 links in one component the branch swapping pass is skipped. No global optimum is guaranteed. Arrange straightens existing bends. A single undo restores the old geometry and bends. Use Ctrl+0 if you need to refit the restored map.

## Files and recovery

- Maps live in `%USERPROFILE%\My mind maps`. The app creates this folder on first use. Open folder reveals the current directory in Explorer. Set the optional ORBIT_MAPS environment variable to use another local folder.
- Each map is a versioned JSON file with the extension .mindmap. Renaming a title in the editor updates the title within the file. The library's Rename command also updates its filename.
- Changes save automatically after about 650 ms of inactivity. Orbit replaces a completed file atomically and keeps one previous save as .mindmap.bak. Open the card menu and choose **Recover previous save as a copy**. This is a one-step backup, so keep separate copies of important work.
- The card menu also offers duplicate, move and trash. The Trash button opens the local .trash folder. Use **Import** to copy a map back into the current folder. Import always creates a copy.
- Export writes a separate PNG, SVG, single-page PDF or editable .mindmap. The canvas controls and selection handles are excluded.
- Templates (`templates.json`), Classic colors (`colors.json`) and diagnostic logs live in `%LOCALAPPDATA%\OrbitMaps`. Orbit has no sync, telemetry or network service. Separate OS backup services may copy files if you have configured them.

## Development

See [Preparing a release](docs/releasing.md) for the automated Windows build and manual publication steps.

### Run the tests

After setup, start in the project root. The tests import Orbit's modules from the `app` directory, so switch to that directory for the test run.

```powershell
Push-Location .\app
..\.venv\Scripts\python.exe -m unittest discover -s tests -v
Pop-Location
```

The test suite uses Qt's offscreen platform. The Windows release workflow also launches the extracted executable and checks the main window.

### Source files

| Module | Responsibility |
|---|---|
| [main.py](app/main.py) | Launch, library cards, folders and recovery |
| [model.py](app/model.py) | Graph, IDs, design defaults, template storage, validation, atomic JSON and example |
| [templates.py](app/templates.py) | Template designer, live preview and chooser |
| [drawing.py](app/drawing.py) | Shape geometry, boundary clipping, formatted text, math and export |
| [canvas.py](app/canvas.py) | Pointer and keyboard interactions |
| [panel.py](app/panel.py) | Property controls and text formatting |
| [editor.py](app/editor.py) | History, autosave, toolbar and shortcuts |
| [radial.py](app/radial.py) | Dependency-free radial layout and crossing search |
| [ui.py](app/ui.py) | Theme, icons and shared widgets |
| [start.py](app/start.py), [launcher.c](app/launcher.c) | Optional portable build startup and diagnostics |
