def md(text: str) -> str:
    if not text:
        return "<p class='none'>(empty)</p>"
    out, buf, mode = [], [], None

    def flush():
        nonlocal buf, mode
        if not buf:
            return
        if mode == "ul":
            out.append("<ul>" + "".join(f"<li>{x}</li>" for x in buf) + "</ul>")
        elif mode == "ol":
            out.append("<ol>" + "".join(f"<li>{x}</li>" for x in buf) + "</ol>")
        elif mode == "quote":
            out.append("<blockquote>" + " ".join(buf) + "</blockquote>")
        else:
            out.append("<p>" + " ".join(buf) + "</p>")
        buf, mode = [], None

    def inline(t: str) -> str:
        t = html.escape(t)
        t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
        t = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", t)
        t = re.sub(r"(?<![\w*])\*([^*\n]+)\*(?![\w*])", r"<em>\1</em>", t)
        return t

    for raw in text.split("\n"):
        line = raw.rstrip()
        if not line.strip():
            flush()
            continue
        m = re.match(r"^(#{1,6})\s+(.*)$", line)
        if m:
            flush()
            lvl = min(len(m.group(1)) + 3, 6)
            out.append(f"<h{lvl}>{inline(m.group(2))}</h{lvl}>")
            continue
        if re.match(r"^\s*[-*+]\s+", line):
            if mode != "ul":
                flush()
                mode = "ul"
            buf.append(inline(re.sub(r"^\s*[-*+]\s+", "", line)))
            continue
        if re.match(r"^\s*\d+[.)]\s+", line):
            if mode != "ol":
                flush()
                mode = "ol"
            buf.append(inline(re.sub(r"^\s*\d+[.)]\s+", "", line)))
            continue
        if line.lstrip().startswith(">"):
            if mode != "quote":
                flush()
                mode = "quote"
            buf.append(inline(line.lstrip()[1:].strip()))
            continue
        if line.startswith("|") and set(line) <= set("|-: "):
            continue  # markdown table rule
        if mode in ("ul", "ol", "quote"):
            flush()
        mode = mode or "p"
        buf.append(inline(line))
    flush()
    return "".join(out)
