#!/usr/bin/env python3
"""check_sticky.py <built.html>

The rail is pinned, so it is bounded by viewport HEIGHT. None of that geometry is
measurable without a browser, so this file checks the things that ARE decidable
from the source: that the pin exists at the breakpoint we claim, that the CSS
cascade order is the one the fallbacks depend on, that the clip warning is wired
to something that can actually fire, and that dropping the rail's comment box on a
short screen cannot disarm the required-note gate.

It does NOT check that the rail fits. Nothing here can. That is a question for the
reviewer's own window.

exit 2 = usage, 1 = failure, 0 = pass
"""
import io
import re
import sys

FAILED = []


def emit(ok, label, detail):
    FAILED.append(label) if not ok else None
    print("[%s] %-52s %s" % ("PASS" if ok else "FAIL", label, detail))


def main(argv):
    if len(argv) != 2:
        sys.stderr.write(__doc__.split("\n\n")[0] + "\n"
                         "  exit 2 = usage, 1 = failure, 0 = pass\n")
        return 2
    try:
        src = io.open(argv[1], encoding="utf-8").read()
    except (IOError, OSError) as e:
        sys.stderr.write("cannot read %s: %s\n" % (argv[1], e))
        return 2

    # Anchor markup greps to the body: a bare grep for a class name also matches
    # the CSS rule that styles it, which has told two of us a working thing was
    # broken.
    mb = re.search(r"<body[^>]*>", src)
    if not mb:
        emit(False, "found <body>", "no body tag - cannot anchor markup checks")
        return 1
    body = src[mb.end():]
    style = src[:mb.start()]

    # ---- 1. the pin exists, at the breakpoint we say it does ----------------
    pin = re.search(r"@media \(min-width:(\d+)px\)\{([^@]*?\.rail\{[^}]*position:fixed[^}]*\})",
                    style)
    emit(bool(pin), "the rail is pinned inside a min-width query",
         "min-width:" + pin.group(1) + "px" if pin else "no @media block pins .rail")
    if not pin:
        return 1
    bp = int(pin.group(1))
    emit(bp <= 1100, "the pin reaches windows narrower than 1240",
         "breakpoint is %d px (was 1240; every 1100-1239 window was unpinned)" % bp)

    # A pinned rail without a height bound is the round-one bug, not a fix.
    railrule = pin.group(2)
    emit("max-height:calc(100vh" in railrule.replace(" ", ""),
         "the pinned rail is bounded by viewport height",
         "max-height:calc(100vh - topbar ...) present")
    emit("overflow:auto" in railrule,
         "and it can scroll rather than clip silently",
         "overflow:auto present - the backstop, warned about by .rail-clip")

    # ---- 2. cascade order, which every fallback depends on -----------------
    # no-regress #9: a min-width + max-height block that lands BEFORE the general
    # min-width block is silently overridden by it.
    i_gen = style.find("@media (min-width:%d px)" % bp) if False else \
        style.find("@media (min-width:%dpx){" % bp)
    i_860 = style.find("@media (min-width:%dpx) and (max-height:860px)" % bp)
    # The compact rule is NOT in the head: the scoring CSS is a runtime payload
    # that injectCSS appends to <head>, so it lands after the static sheet. That
    # is the ordering, and it is only true while injectCSS appends.
    i_800 = src.find("@media (min-width:%dpx) and (max-height:800px)" % bp)
    emit(i_gen >= 0 and i_860 > i_gen,
         "two-column rule comes AFTER the general pin rule",
         "general at %d, max-height:860 at %d" % (i_gen, i_860))
    emit(i_800 > 0, "the compact-control rule is present",
         "in the injected scoring sheet, at %d" % i_800)
    emit("document.head.appendChild(st)" in src,
         "compact rule lands after the static sheet",
         "injectCSS appends to head - prepending would invert the cascade")

    # ---- 3. the clip warning ------------------------------------------------
    aside = re.search(r'<aside class="rail" id="rail".*?</aside>', body, re.S)
    emit(bool(aside), "the rail markup is present in the body", "found" if aside else "absent")
    if not aside:
        return 1
    inner = aside.group(0)
    i_clip = inner.find('id="railclip"')
    i_head = inner.find('class="rail-h"')
    emit(i_clip >= 0, "the clip warning element exists", "#railclip in the rail")
    emit(0 <= i_clip < i_head,
         "the warning sits ABOVE the list, not below it",
         "a reviewer about to conclude 'that is all of them' reads it first")
    emit("hidden" in inner[i_clip - 60:i_clip + 60],
         "it ships hidden", "shown only when the rail cannot fit its contents")
    emit("<input" not in inner[i_clip:i_head],
         "it carries no input", "cannot become a second home for a mark")

    css = re.search(r"\.rail-clip\{([^}]*)\}", style)
    emit(bool(css), "the warning is styled", "rule found" if css else "no .rail-clip rule")
    if css:
        d = css.group(1)
        emit("position:sticky" in d,
             "it stays put while the rail scrolls under it",
             "position:sticky - otherwise it scrolls out of the rail's own scrollport")
        emit("background:var(--warn)" in d,
             "and it does not read as ordinary rail text", "warn background")

    # ---- 4. it is wired to something that can fire -------------------------
    fn = re.search(r"function paintClip\(\)\s*\{(.*?)\n  \}", src, re.S)
    emit(bool(fn), "paintClip exists", "the detector")
    if fn:
        b = fn.group(1)
        emit("scrollHeight" in b and "clientHeight" in b,
             "it measures overflow rather than guessing",
             "scrollHeight vs clientHeight")
        emit("querySelectorAll('.ri')" in b.replace('"', "'"),
             "it counts rubric rows, not pixels",
             "'2 more items below' is actionable; 'the panel scrolls' is not")
        emit(".hidden = true" in b and ".hidden = false" in b,
             "it can turn the warning off as well as on",
             "a warning that only ever appears is not a measurement")

    for ev, why in (("resize", "window resize"),
                    ("scroll", "the reviewer scrolling the rail itself"),
                    ("change", "answering an item")):
        emit(re.search(r"addEventListener\('%s', clipSoon" % ev, src) is not None,
             "recomputed on " + why, ev)
    emit("addEventListener('click', clipSoon, true)" in src,
         "recomputed on click, in the capture phase",
         "the how-to-judge toggle runs from the page's own inline handler")
    # Was an adjacency regex on railSelect + paintClip and it went red the moment
    # paintRows() was inserted between them -- an anchor pinned to layout, not to
    # the property. The property is that paintClip runs inside the startup block.
    init = re.search(r"if \(window\.DBTransport\) \{(.*?)\n  \}", src, re.S)
    emit(bool(init) and "paintClip();" in init.group(1),
         "and once at startup", "called inside the DBTransport init block")

    # ---- 4b. the readout, which is the only instrument we have -------------
    # Every geometry question here has had to be asked in words. The readout turns
    # them into a number a reviewer can quote, so it is load-bearing for anyone
    # debugging this page without a browser.
    # It was in the topbar at .64rem in --ink-faint and the reviewer could not
    # find it. A readout nobody reads is not an instrument, so both its size and
    # its position are now asserted.
    i_vp = inner.find('id="vpread"')
    emit(0 <= i_vp < i_head,
         "the readout is at the head of the rail",
         "above the list, in the thing it describes")
    vcss = re.search(r"\.vpread\{([^}]*)\}", style)
    emit(bool(vcss), "the readout is styled", "rule found" if vcss else "no rule")
    if vcss:
        d = vcss.group(1)
        fs = re.search(r"font-size:\.(\d+)rem", d)
        emit(bool(fs) and int(fs.group(1)[:2]) >= 75,
             "at a legible size",
             ("font-size:." + fs.group(1) + "rem") if fs else "no font-size")
        emit("--ink-faint" not in d,
             "in ordinary ink, not the faint grey nobody found",
             "no --ink-faint")

    # The floor appears twice - CSS cannot build a media query from a variable -
    # so the two must be asserted equal rather than assumed equal.
    fl = re.search(r"--railfloor:(\d+)", style)
    emit(bool(fl), "the floor is declared as a variable the readout can read",
         "--railfloor:" + fl.group(1) if fl else "not declared")
    emit(bool(fl) and int(fl.group(1)) == bp,
         "the declared floor equals the pin breakpoint",
         "--railfloor %s vs min-width %d - the readout would otherwise warn about "
         "a number the cascade does not use" % (fl.group(1) if fl else "?", bp))
    if fn:
        b = fn.group(1)
        emit("window.innerWidth" in b and "window.innerHeight" in b,
             "the readout reports the window size", "innerWidth x innerHeight")
        emit("getComputedStyle(rail).position === 'fixed'" in b,
             "and whether the panel is actually pinned",
             "read from the used value, not assumed from the breakpoint")
        # NOT `"items hidden" in b`: that was the first version and a readout
        # saying only "some items hidden" kept it green. The token is not the
        # claim. The claim is that it reports HOW MANY of HOW MANY.
        _vp0 = re.search(r"if \(vp\) \{(.*?)\n    \}", b, re.S)
        emit(bool(_vp0) and "+ n +" in _vp0.group(1)
             and "rows.length" in _vp0.group(1),
             "and how many of how many items are on screen",
             "a count and a total - the question we had to ask in words")
        # `b.count("var over =") == 1` was the first version of this and it was
        # worthless: a second measurement named `over2` leaves that count at 1.
        # The property is that the readout does not measure AGAIN, so look for a
        # measurement inside the readout's own block.
        vpblk = re.search(r"if \(vp\) \{(.*?)\n    \}", b, re.S)
        emit(bool(vpblk) and "scrollHeight" not in vpblk.group(1)
             and "over" in vpblk.group(1),
             "readout and warning come from one measurement",
             "the readout reuses `over`; it does not measure the rail again")

    # ---- 5. the short-screen fallback cannot disarm the gate ---------------
    # Dropping .rail-cmt is only safe because the gate reads the CANONICAL cell.
    emit(bool(re.search(r"data-needcmt', '1'", src)),
         "the gate is set on the canonical cell",
         "td.sc[data-needcmt] - set by the transport, not by the rail")
    gatelines = [ln for ln in src.split("\n")
                 if "data-needcmt" in ln and "rail-cmt" in ln]
    emit(not gatelines,
         "no gate logic reads the rail's box",
         "hiding .rail-cmt on a short screen cannot switch the gate off")
    hidden = re.search(r"@media \(min-width:%dpx\) and \(max-height:800px\)\{([^@]*?)\n  \}"
                       % bp, src, re.S)
    emit(bool(hidden), "the compact-control rule is readable",
         "body extracted" if hidden else "found but its body did not parse")
    if hidden:
        h = hidden.group(1)
        emit(".rail-cmt{display:none}" in h.replace(" ", ""),
             "it drops the duplicate comment box", "~35 px back")
        emit(".rl-opts" not in h and ".rl-b{" not in h,
             "it does NOT drop the five answer buttons",
             "the control still answers; only the note moves to block 6")
        emit('data-need="1"' in h and "block 6" in h,
             "and it still says a note is required, and where to type it",
             "otherwise N looks answered and is not")

    if fn:
        b = fn.group(1)
        emit("--railfloor" in b,
             "the readout reads the floor from the CSS",
             "not a second copy of the number in JavaScript")
        # Two earlier versions of this were holes. `"dbrv2.minw" in b` is
        # satisfied by 'dbrv2.minwidth' -- a check that accepts a prefix of the
        # truth accepts a lie. Quoting the literal was not enough either: the
        # setItem call still carries it, so reading key A and writing key B --
        # which remembers nothing at all -- stayed green. The property is that
        # the read and the write name the SAME key.
        mk = [k for k in re.findall(r"(?:getItem|setItem)\('([^']*)'", b)
              if k.startswith("dbrv2.min")]
        emit(len(mk) == 2 and mk[0] == mk[1],
             "and remembers the narrowest window it has seen",
             "get and set name one key: " + repr(mk))
        emit("unpins below" in b,
             "and warns before the panel unpins, not after",
             "a breakpoint that can be crossed must announce itself")

    # ---- 6. the note gate is advisory BY DECISION -------------------------
    emit("var COMMENT_REQUIRED = false;" in src,
         "the note gate is advisory",
         "Mark complete does not refuse on a missing note")
    mcb = re.search(r"function markCompleteBlocked\(run\) \{(.*?)\n  \}", src, re.S)
    emit(bool(mcb) and "if (!COMMENT_REQUIRED) return null;" in mcb.group(1),
         "and it is one line that turns it back on",
         "the gate is intact behind the flag, not deleted")
    emit("var NEEDS_COMMENT = { 'N': 1, 'NA-item': 1, 'NA-agent': 1 };" in src,
         "the mechanism survives", "NEEDS_COMMENT still defines the three values")
    emit("data-needcmt', '1'" in src,
         "data-needcmt is still painted",
         "check_one_writer asserts the rail reads it, and the export shape holds")
    emit("advisory by decision" in src.lower() or "ADVISORY BY DECISION" in src,
         "and the code says it is a decision, not an omission",
         "so nobody restores the block as a bug fix")
    for bad, where in (('why? \u2014 required for this answer', "the cell placeholder"),
                       ("note is required on N", "the scoring key"),
                       ("required for No and either n/a", "the rail box placeholder")):
        emit(bad not in src,
             "no reviewer-facing copy still says required: " + where,
             "relabelled to optional")

    print("-" * 76)
    if FAILED:
        print("RESULT: FAIL - %d check(s): %s" % (len(FAILED), ", ".join(FAILED)))
        return 1
    print("RESULT: PASS - the pin, the cascade order, the clip warning and the")
    print("        short-screen fallback are all as described. Whether the rail")
    print("        FITS is not checkable here and is not claimed.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
