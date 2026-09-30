"""Extract the frozen SI-worktree registration lists without importing server code."""
from pathlib import Path
import ast, csv, json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parent
ORDER=['prediction','optimization','analysis','discovery','synthesis','mammalian']
COLORS=['#137C8B','#3670A0','#975B83','#458366','#AB7431','#6464A0']
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'pdf.fonttype':42,'svg.fonttype':'none','axes.spines.top':False,'axes.spines.right':False})
rows=[]
for server in ORDER:
    src=ROOT/'data/source'/f'{server}_server.py'
    tree=ast.parse(src.read_text())
    decorated={}
    for node in ast.walk(tree):
        if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef)):
            for dec in node.decorator_list:
                if isinstance(dec,ast.Call) and isinstance(dec.func,ast.Name) and dec.func.id=='tool':
                    decorated[node.name]=(ast.literal_eval(dec.args[0]),node.lineno)
    factory=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name==f'create_{server}_server')
    call=next(n for n in ast.walk(factory) if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='create_sdk_mcp_server')
    registered=next(k.value.elts for k in call.keywords if k.arg=='tools')
    names=[n.id for n in registered]
    assert len(names)==len(set(names)) and set(names)==set(decorated),(server,names,decorated)
    for function in names:
        name,line=decorated[function]
        rows.append(dict(server=server,tool=name,function=function,source=f'src/agenticcre/mcp/{server}_server.py',line=line))
assert len({r['tool'] for r in rows})==len(rows)
with (ROOT/'data/tool_registry.csv').open('w') as f:
    writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
fig=plt.figure(figsize=(12,9),facecolor='white')
fig.text(.055,.95,'SI-Table 1 | Registered tools',fontsize=21,weight='bold',color='#203440')
fig.text(.055,.915,f'{len(rows)} tools across six server factories  •  frozen si-figures source, commit 6ceb266',fontsize=11,color='#516675')
for i,(server,color) in enumerate(zip(ORDER,COLORS)):
    x=.055+(i%3)*.315;y=.865-(i//3)*.39
    tools=[r['tool'] for r in rows if r['server']==server]
    fig.text(x,y,f'{server.upper()}  /  {len(tools)}',weight='bold',fontsize=12,color=color)
    fig.text(x,y-.032,'\n'.join(tools),fontsize=9.5,linespacing=1.43,va='top',fontfamily='DejaVu Sans Mono',color='#263B44')
fig.text(.055,.055,'DISCUSSION DRAFT  •  REAL CODE INVENTORY  •  Source snapshot, not a census of every current branch.',fontsize=10,color='#8A551A')
fig.text(.055,.030,'Static AST audit: decorators = factory registrations; no duplicate tool names. Risk tiers are not inferred.',fontsize=9,color='#516675')
for ext in ['pdf','png','svg']:fig.savefig(ROOT/f'SI-Table-1.{ext}',dpi=180)
plt.close(fig)
(ROOT/'metadata.json').write_text(json.dumps(dict(id='SI-Table-1',title='Tool registry',status='REAL_DATA',claim=f'{len(rows)} tools are registered in six factories at the SI worktree snapshot.',sources=[r['source'] for r in rows[::999]]+[f'src/agenticcre/mcp/{s}_server.py' for s in ORDER[1:]],limitations=['Historical si-figures snapshot 6ceb266; newer branches can differ.','Static registration audit; runtime server availability and transport were not tested.','Risk tiers are not supplied where absent from source.'],panels=[dict(label=str(i+1),title=s,evidence='REAL CODE: decorator and factory AST') for i,s in enumerate(ORDER)],regenerate='python build.py'),indent=2))
print({s:sum(r['server']==s for r in rows) for s in ORDER})
