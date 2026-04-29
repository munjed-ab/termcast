#!/usr/bin/env python3
import os, sys, pty, tty, array, fcntl, select, signal, termios
import time, json, base64, argparse, shutil, subprocess
from pathlib import Path
from datetime import datetime


def get_term_size():
    try:
        s = shutil.get_terminal_size()
        return s.columns, s.lines
    except Exception:
        return 80, 24


def set_pty_size(master_fd):
    buf = array.array('h', [0, 0, 0, 0])
    fcntl.ioctl(pty.STDOUT_FILENO, termios.TIOCGWINSZ, buf)
    fcntl.ioctl(master_fd, termios.TIOCSWINSZ, buf)


def get_whoami():
    try:
        return subprocess.check_output(["whoami"], text=True).strip()
    except Exception:
        return os.environ.get("USER", "unknown")


def record(output_path, shell=None, title=None, idle_limit=None):
    shell = shell or os.environ.get("SHELL", "/bin/bash")
    cols, rows = get_term_size()
    events = []

    pid, master_fd = pty.fork()

    if pid == 0:
        os.execlp(shell, shell)
        sys.exit(1)

    old_handler = signal.signal(signal.SIGWINCH, lambda s, f: set_pty_size(master_fd))
    old_settings = termios.tcgetattr(pty.STDIN_FILENO)
    tty.setraw(pty.STDIN_FILENO)

    t_start = time.time()

    try:
        while True:
            try:
                rlist, _, _ = select.select([master_fd, pty.STDIN_FILENO], [], [], 0.1)
            except (OSError, ValueError):
                break

            if master_fd in rlist:
                try:
                    data = os.read(master_fd, 4096)
                except OSError:
                    break
                if not data:
                    break
                t = round(time.time() - t_start, 6)
                if idle_limit and events:
                    gap = t - events[-1][0]
                    if gap > idle_limit:
                        t = events[-1][0] + idle_limit
                events.append([t, "o", data.decode("utf-8", errors="replace")])
                os.write(pty.STDOUT_FILENO, data)

            if pty.STDIN_FILENO in rlist:
                data = os.read(pty.STDIN_FILENO, 4096)
                if not data:
                    break
                os.write(master_fd, data)

    except Exception:
        pass
    finally:
        termios.tcsetattr(pty.STDIN_FILENO, termios.TCSAFLUSH, old_settings)
        signal.signal(signal.SIGWINCH, old_handler)
        try:
            os.close(master_fd)
        except OSError:
            pass
        os.waitpid(pid, 0)

    header = {
        "version": 2,
        "width": cols,
        "height": rows,
        "timestamp": int(t_start),
        "title": title or Path(output_path).stem,
        "env": {"TERM": os.environ.get("TERM", "xterm-256color")},
        "whoami": get_whoami(),
    }

    lines = [json.dumps(header)]
    for ev in events:
        lines.append(json.dumps(ev, separators=(",", ":")))
    cast_text = "\n".join(lines) + "\n"

    Path(output_path).write_text(cast_text)
    duration = events[-1][0] if events else 0
    print(f"\nsaved: {output_path}  ({len(events)} events, {duration:.1f}s)")
    return cast_text


HTML_TEMPLATE = """\
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<title>{whoami}</title>
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/asciinema-player@3/dist/bundle/asciinema-player.css">
<style>
  *, *::before, *::after {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    height: 100%;
    background: #0d0d0d;
    font-family: monospace;
    display: flex;
    flex-direction: column;
  }}
  #header {{
    padding: 10px 16px;
    color: #a6e3a1;
    font-size: 0.85em;
    letter-spacing: 0.05em;
    flex-shrink: 0;
  }}
  #player {{
    flex: 1;
    min-height: 0;
  }}
  .ap-player {{
    height: 100% !important;
  }}
  #footer {{
    padding: 8px 16px;
    color: #45475a;
    font-size: 0.75em;
    flex-shrink: 0;
  }}
</style>
</head>
<body>
<div id="header">{whoami}</div>
<div id="player"></div>
<div id="footer">recorded {recorded_at}</div>
<script src="https://cdn.jsdelivr.net/npm/asciinema-player@3/dist/bundle/asciinema-player.min.js"></script>
<script>
AsciinemaPlayer.create(
  'data:text/plain;base64,{cast_b64}',
  document.getElementById('player'),
  {{
    theme: 'monokai',
    idleTimeLimit: 2,
    poster: 'npt:0:01',
    fit: 'both',
  }}
);
</script>
</body>
</html>
"""


def cast_to_html(cast_path, html_path=None, title=None):
    cast_text = Path(cast_path).read_text()
    cast_b64 = base64.b64encode(cast_text.encode()).decode()
    header = json.loads(cast_text.splitlines()[0])
    ts = header.get("timestamp", 0)
    recorded_at = datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M") if ts else "unknown"
    whoami = header.get("whoami") or get_whoami()
    html = HTML_TEMPLATE.format(whoami=whoami, cast_b64=cast_b64, recorded_at=recorded_at)
    if html_path is None:
        html_path = str(Path(cast_path).with_suffix(".html"))
    Path(html_path).write_text(html)
    print(f"html: {html_path}")
    return html_path


def main():
    parser = argparse.ArgumentParser(
        prog="termcast",
        description="record terminal session → self-contained HTML replay",
        epilog="""
examples:
  termcast rec                          record to termcast_<timestamp>.cast
  termcast rec demo.cast                record to demo.cast
  termcast rec demo.cast --html         record and generate demo.html
  termcast rec demo.cast --idle-limit 2 compress idle gaps > 2s
  termcast html demo.cast               convert existing cast to HTML
        """
    )
    sub = parser.add_subparsers(dest="cmd")

    p_rec = sub.add_parser("rec", help="record a terminal session")
    p_rec.add_argument("output", nargs="?", default="")
    p_rec.add_argument("--title", default="")
    p_rec.add_argument("--shell", default="")
    p_rec.add_argument("--idle-limit", type=float, default=0, metavar="SECS")
    p_rec.add_argument("--html", action="store_true")

    p_html = sub.add_parser("html", help="convert .cast to self-contained HTML")
    p_html.add_argument("cast")
    p_html.add_argument("--output", default="")
    p_html.add_argument("--title", default="")

    args = parser.parse_args()

    if args.cmd == "rec":
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        out = args.output or f"termcast_{ts}.cast"
        record(out, shell=args.shell or None, title=args.title or None,
               idle_limit=args.idle_limit or None)
        if args.html:
            cast_to_html(out)

    elif args.cmd == "html":
        cast_to_html(args.cast, html_path=args.output or None)

    else:
        parser.print_help()


if __name__ == "__main__":
    main()
