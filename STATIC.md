# Aqua · Agent Center and libraries · Phase B

This is the complete static Aqua application. The new Control Center describes the planned office. Its runtime is disconnected. Chat retains its v14 provider behavior. You need no keys, build tools or package downloads to explore the office.

## Run locally

1. Extract the archive. In the folder containing `index.html`, run `python3 -m http.server 3000 --bind 127.0.0.1`.
2. Open <http://127.0.0.1:3000/> in a modern desktop browser with a mouse or trackpad. Choose **Control Center** in the Chat header. To start inside the office, use <http://127.0.0.1:3000/index.html#lab/network>.
3. To return, choose **Back to Chat** in the navigation bar. In expanded mode, restore navigation with the top-right expand button. Press Ctrl+C in the terminal to stop the local server.

Use a fresh browser profile without provider keys for an offline review. Chat can contact providers when configured, including a legacy catalog refresh on Chat startup. A direct office launch defers that refresh until you return to Chat. The office does not inspect keys or provider configuration. Switching views keeps the current chat mounted. A page reload can lose an unsent draft.

Browser storage is scoped to the origin and browser profile. A different host, scheme or port can appear empty. Keep the original source and profile intact. Before replacing a deployment, use **Settings → Privacy & data → Export** and protect the file as private data. The existing JSON export excludes connection credentials. It is not a full backup of attachment bytes. This source has no import UI. No storage schema migration is part of this release.

## Desktop availability

The Headquarters entry is enabled in windows at least 960 CSS pixels wide with a fine pointer. Common phones and tablets are excluded using mobile browser indicators. Narrowing the window beyond that threshold switches back to Chat. Direct office links on excluded devices are replaced with #chat. This is client-side UI gating. It cannot authenticate a device or protect server data. The original v14 Chat and Settings remain available on mobile. Usage is a read-only placeholder.

## Explore

- Select a department, then choose **Enter department**. Repeat for **UI research** and select **Typography**. Try a link directly at `#lab/network/research.ui.type`. Use the map back button or breadcrumb for a parent level.
- Drag or use arrow keys on the canvas to pan. Use the wheel, trackpad or + and − to zoom. Zoom over a cluster to see its branches. Home fits the entire map. Reset returns to the root and clears filters. Use the directory and Enter to jump by name or description.
- Hover over a point to see its label. Click it to inspect the underlying room. The inspector floats above the map. Escape closes it. Static route emphasis means selection only. There are no running agents or moving traffic lights.
- All locations share one coordinate system. The wheel changes magnification around the pointer without changing routes. Room labels appear at 255% and stations at 800%, subject to collision avoidance. Use a department shortcut, Enter room or the directory to fly directly to a location. Ctrl+K or Cmd+K opens the directory. Fit restores the overview. The sun and moon switch themes.
- **Execution** and **Information flow** open empty. The optional planned routes in Information flow have equal weight. **API Network** shows proposed components. **Settings → Usage** has no measurements. No operations, tools or workers run in this office.

## Explore the new workspace

- Open **Agent Center** at `#lab/agents`. Switch between Aqua roles and applications. Select a department, strand, or directory row. Color and selection indicate catalog structure. Dashes mean worker data is unknown.
- Open **Agency Agents** at `#lab/agents/agency`. Browse the separate 283-profile reference collection by division or name. Selecting a profile updates the address so it can be bookmarked. External source links open only on a click. These summaries have no authority to run tools.
- Use **Libraries** at `#lab/library`. All 352 original rows have a room and a source. Inspect the record for dependencies, priority, limitations, licensing, and review state. Open a room from its record or the associated entries from a room inspector.
- In **Project files** at `#lab/files`, select a project or choose + New project and name it. Add a file of up to 10 MB. Adding the same name again creates a separate version. Choose a version to download or permanently delete. Browser storage can be evicted. Export important versions individually. Clearing site data erases them. Chat export excludes these files. Use localhost or HTTPS for browser cryptography.
- The Agent Center route panel and event log use the last 100 Chat API attempts in this tab. They display the configured API host, status and time through response decoding. Temporary conversations are excluded. Use **Clear API history** or reload to forget them. No message, document, key, response text, model output or HTTP header enters this list. It does not reveal an upstream server’s physical location.

## Development

Plain HTML, CSS and JavaScript, with the original local libraries in `vendor/`. The office has no third-party dependency. Edit `office.js` to extend the hierarchy and connections. Keep identifiers stable. The layout, topology projection and gesture adapter are in `map.js`. The disconnected snapshot, future event types and API topology are in `lab-source.js`. The UI and styles are in `lab.js` and `lab.css`.

Optional checks run from this directory. Use modern Node.js for `node tests/office.cjs` and `node tests/projection.cjs`. The projection benchmark creates synthetic leaves in the test process only. For the browser checks use Python 3 with Playwright and Chromium installed. Set `CHROMIUM` to a browser executable if necessary. The browser harness intercepts local requests from disk in fresh contexts and fails on unexpected requests. No server or credentials are needed.

```sh
node tests/catalog.cjs
python3 tests/center.py ../review-screens
python3 tests/observations.py ../review-screens
python3 tests/file-safety.py ../review-screens
for suite in regression directory map interact views quality geometry mobile motion profile
do
  python3 tests/browser.py "$suite" ../review-screens || exit 1
done
```

Run the profile alone for measurements. It samples keyboard-driven frame intervals and handler duration, collects heap and DOM counters after repeated navigation, and checks mouse panning. These tests do not establish Safari compatibility or hardware performance.

## Rebuilding the catalogs

The generated JavaScript is included. No compilation or package install is needed to open the app. To regenerate the original catalog from `catalog/source.zip`, use `python3 catalog/build.py` with Python 3.10+. Room assignments are editorial mappings to the existing Aqua taxonomy.

The Agency Agents metadata was generated from [the pinned upstream revision](https://github.com/msitarzewski/agency-agents/tree/dca2ec4dfad654e7e0b355786aa79566ecdeb7d1). The MIT notice is in `catalog/AGENCY-LICENSE.txt`. For a developer rebuild download that revision as a GitHub source ZIP, then use `python3 catalog/agency.py /path/to/archive.zip` with PyYAML. No upstream executable, installer or role body is included. The security review profiles named Penetration Tester and Blockchain Security Auditor have identification-only descriptions and link to the repository homepage.

## Original v14 notes

The supplied archive includes local Markdown rendering, local PDF.js files and compatibility wrappers. Chat may use connected providers for inference and file handling. Earlier claims of iPhone PDF compatibility remain unverified here. No provider, PDF, attachment, Markdown or chat routing implementation was replaced.
