# Orbit 0.1.0  ·  Mind maps for Windows

Orbit is a local, single-user desktop editor. It needs no account or internet service.

## Open the Windows version

1. Extract the entire ZIP into a writable folder.
2. Open the extracted Orbit folder and double-click **Orbit.exe**. The app and runtime folders must stay beside it. You can make a shortcut to the launcher.
3. Pick **New map**, give it a name, choose a template and click **Create map**. Right-click the canvas to start. Or open the worked topology example. Each example opens as a new editable copy.
4. Press **F1** for controls. The arrow at the upper left returns to My mind maps.

The portable build includes Python, Qt, the formula renderer and fonts. It targets 64-bit Windows 11 on Intel and AMD processors. It is an unsigned preview. The editor was tested on Linux using Qt's offscreen platform. The Windows launcher and runtime were assembled and checked for dependencies but were not executed on Windows.

## Templates and backgrounds

1. From **My mind maps**, open **Templates**. Choose **Classic** or another starting point, then click **New**.
2. Name your template. Set the font, text style, alignment, bubble shape and starting dimensions. Choose the fill, opacity, outline, canvas background and connection style. The preview updates as you work.
3. Click any of the 16 swatches to set a saved color. Check **Default for new maps** if you want this template preselected, then click **Save template**.
4. Use **New map** to pick a template for each map. To change the default later, select a template and click **Make default**. You can edit, rename or delete your own templates. Classic always remains available.

Each map keeps a copy of its settings. Editing or deleting a template leaves saved maps alone. Older maps open with Classic settings and a white background. Classic uses your shared favorite colors. Custom templates have their own palette, and changes to those colors in the editor stay with that map.

In the editor, choose **Design → Background color** to change the current canvas. The color also appears in the library preview and PNG, SVG and PDF exports. **Design → Apply template** changes the background, palette and defaults for future bubbles and links. Existing bubbles and links keep their individual formatting. Use **Ctrl+Z** to undo either change.

## Draw and edit

| Action | Control |
|---|---|
| Add a bubble | Right-click empty space and type immediately. Left-click empty space to clear the selection. |
| Finish writing | Enter. Use Shift+Enter for another line. Esc cancels the current inline edit. |
| Change existing text | Select the bubble, then press F2 or Enter. |
| Move and resize | Drag a bubble or one of its eight handles. Narrowing a bubble wraps text and increases its height as needed. |
| Edit its properties | Right-click the bubble. Scroll the right panel for size, coordinates, ID, links and central concept. |
| Style selected words | Highlight them **in the panel** and use its font, size, color, B, I or U controls. Without a selection the controls apply to all existing text. |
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

To fine-tune spacing, edit `BUBBLE_GAP = 18.0` near the top of [radial.py](radial.py). This sets the minimum gap in logical pixels between bubble bounding boxes, including their outlines. Try `12.0` for a tighter map or `28.0` for more space. Use a nonnegative value. Save the file, restart Orbit and click **Arrange**. Existing positions stay unchanged until you arrange again.

Each connected component gets its own arrangement. The layout fits elliptical rings to the sizes of the bubbles, with twice the gap between components. A breadth-first tree assigns angular space to subtrees according to bubble sizes. With extra links the algorithm tries different branch orders and favors fewer straight-line crossings. Search is bounded, and for more than 500 links in one component the branch swapping pass is skipped. No global optimum is guaranteed. Arrange straightens existing bends. A single undo restores the old geometry and bends. Use Ctrl+0 if you need to refit the restored map.

## Files and recovery

- Maps live in `%USERPROFILE%\My mind maps`. The app creates this folder on first use. Open folder reveals the current directory in Explorer. Set the optional ORBIT_MAPS environment variable to use another local folder.
- Each map is a versioned JSON file with the extension .mindmap. Renaming a title in the editor updates the title within the file. The library's Rename command also updates its filename.
- Changes save automatically after about 650 ms of inactivity. Orbit replaces a completed file atomically and keeps one previous save as .mindmap.bak. Open the card menu and choose **Recover previous save as a copy**. This is a one-step backup, so keep separate copies of important work.
- The card menu also offers duplicate, move and trash. The Trash button opens the local .trash folder. Use **Import** to copy a map back into the current folder. Import always creates a copy.
- Export writes a separate PNG, SVG, single-page PDF or editable .mindmap. The canvas controls and selection handles are excluded.
- Templates (`templates.json`), Classic colors (`colors.json`) and diagnostic logs live in `%LOCALAPPDATA%\OrbitMaps`. Orbit has no sync, telemetry or network service. Separate OS backup services may copy files if you have configured them.
- To diagnose startup on Windows, open PowerShell in the extracted Orbit folder and run `.\runtime\python.exe -B .\app\main.py`. Check startup.log or error.log in the settings folder.

## Work with the source

The separate source archive contains the same editor as the app folder. Python 3.12 is the reference version. On Windows, open the source directory in VS Code and use PowerShell in that directory.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Package installation requires internet access once. The installed app then works offline. To run the included tests directly from the Windows bundle, use the following command from its top-level Orbit folder.

```powershell
.\runtime\python.exe -B -m unittest discover -s app\tests -v
```

| Module | Responsibility |
|---|---|
| main.py | Launch, library cards, folders and recovery |
| model.py | Graph, IDs, design defaults, template storage, validation, atomic JSON and example |
| templates.py | Template designer, live preview and chooser |
| drawing.py | Shape geometry, boundary clipping, formatted text, math and export |
| canvas.py | Pointer and keyboard interactions |
| panel.py | Property controls and text formatting |
| editor.py | History, autosave, toolbar and shortcuts |
| radial.py | Dependency-free radial layout and crossing search |
| ui.py | Theme, icons and shared widgets |
| start.py, launcher.c | Portable Windows startup and diagnostics |

The launcher can be compiled with Zig 0.13 from the source directory using `zig cc -Os -s -target x86_64-windows-gnu -Wl,--subsystem,windows launcher.c icon.rc -o Orbit.exe`. The launcher expects the directory structure of the portable release. For ordinary development, running main.py is sufficient.

