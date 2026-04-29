# termcast

Record your terminal session and share it as a single portable HTML file.  
No server, no account — just a file you can open in any browser.

Useful for documentation, tutorials, code walkthroughs, and bug reports.

---

## Install

Clone or download `main.py`, then alias it:

```bash
alias termcast="python3 /path/to/main.py"
```

Add that line to your `~/.bashrc` or `~/.zshrc` to keep it.

---

## Usage

```
termcast rec                           # record → termcast_<timestamp>.cast
termcast rec demo.cast                 # record → demo.cast
termcast rec demo.cast --html          # record and generate demo.html in one step
termcast rec demo.cast --idle-limit 2  # compress idle gaps longer than 2s
termcast html demo.cast                # convert existing .cast to HTML
termcast html demo.cast --output out.html
```

---

## Quick test

```bash
# 1. Record a short session (type some commands, then exit)
termcast rec test.cast

# 2. Convert to HTML
termcast html test.cast

# 3. Open in browser
xdg-open test.html    # Linux
open test.html        # macOS

# Or do it all in one step with idle compression
termcast rec test.cast --idle-limit 2 --html
```

---

## Demo

[demo.html](demo.html) — open it directly in your browser, no network needed.

---

## How it works

`termcast rec` forks a PTY, records all output with timestamps, and saves an [asciinema v2](https://docs.asciinema.org/manual/asciicast/v2/) `.cast` file.  
`termcast html` reads that file and embeds it as base64 into a self-contained HTML page using [asciinema-player](https://github.com/asciinema/asciinema-player).  
The result opens offline with no external dependencies.

---

## Requirements

- Python 3.6+
- Linux or macOS (uses `pty`, won't work on Windows)
