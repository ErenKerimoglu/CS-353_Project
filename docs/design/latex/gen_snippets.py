"""Turn the tested SQL files into LaTeX listing snippets (one file per block)."""
import re, pathlib
SQL = pathlib.Path('sql')
OUT = pathlib.Path('snip'); OUT.mkdir(parents=True, exist_ok=True)

def write(name, code):
    code = code.strip('\n')
    (OUT / f'{name}.tex').write_text('\\begin{lstlisting}\n' + code + '\n\\end{lstlisting}\n')

# queries.sql: blocks "-- @id"; drop test-only lines
q = (SQL / 'queries.sql').read_text()
for part in re.split(r'^-- @', q, flags=re.M)[1:]:
    name, body = part.split('\n', 1)
    lines = [l for l in body.split('\n') if not l.startswith('-- params:')]
    write('q_' + name.strip(), '\n'.join(lines))

# schema.sql: groups separated by "-- ----... name" headers
s = (SQL / 'schema.sql').read_text()
groups = re.split(r'^-- -{10,} (\w[\w ,:()]*)$', s, flags=re.M)
for i in range(1, len(groups), 2):
    write('s_' + groups[i].strip().replace(' ', '_').replace(',', '').replace(':', '').replace('(', '').replace(')', ''), groups[i + 1])

# advanced.sql: split on CREATE VIEW / CREATE FUNCTION + its trigger / ALTER / EXTENSION
a = (SQL / 'advanced.sql').read_text()
for m in re.finditer(r'CREATE VIEW (\w+) AS.*?;\n', a, re.S):
    write('v_' + m.group(1), m.group(0))
for m in re.finditer(r'CREATE FUNCTION (\w+)\(\).*?\$\$ LANGUAGE plpgsql;\n\nCREATE TRIGGER (\w+).*?;\n', a, re.S):
    write('t_' + m.group(2), m.group(0))
m = re.search(r'CREATE EXTENSION.*?;\n.*?WHERE \(trip_status <> \'cancelled\'\);\n', a, re.S)
write('c_overlap', m.group(0))
print(sorted(p.name for p in OUT.iterdir()))
