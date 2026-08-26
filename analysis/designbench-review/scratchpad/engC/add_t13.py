import io

p = 'harness.js'
s = io.open(p, encoding='utf-8').read()

T13 = (
    "hr('T13. Key separator: ids containing spaces must not collide');\n"
    "SS = new Spreadsheet();\n"
    "// \"A B\"/\"C\" and \"A\"/\"B C\" join to the same string under a space separator.\n"
    "post('run3', 'R1', [\n"
    "  { name: 'r', run: 'A B', item: 'C',   score: 'Y' },\n"
    "  { name: 'r', run: 'A',   item: 'B C', score: 'N' },\n"
    "]);\n"
    "check('both marks survive de-dupe', latest().data().length, 2);\n"
    "check('scores kept distinct',\n"
    "  latest().data().map(r => r[COLS.indexOf('score')]).sort(), ['N', 'Y']);\n"
    "\n"
    "hr('T12."
)

if "T13. Key separator" not in s:
    assert s.count("hr('T12.") == 1
    s = s.replace("hr('T12.", T13)
    io.open(p, 'w', encoding='utf-8').write(s)
    print('added T13')
else:
    print('T13 already present')

# Show that a space separator really would collide, and a NUL one would not.
sep_space = chr(32)
sep_nul = chr(0)
a = ['run3', 'R1', 'A B', 'C']
b = ['run3', 'R1', 'A', 'B C']
print('space separator : collide = %s' % (sep_space.join(a) == sep_space.join(b)))
print('NUL   separator : collide = %s' % (sep_nul.join(a) == sep_nul.join(b)))
