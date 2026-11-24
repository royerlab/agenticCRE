import pandas as pd
from agenticcre.tools.grelu_tools import GReLUTools
t=GReLUTools(device='cpu')
t._model=object()  # prevents loading weights; matching only reads task table
t._tasks_df=pd.DataFrame({'name':['T cell (CD4)','T cell CD4','other']})
print(t._resolve_celltypes(['T cell (CD4)']))  # [1], expected [0]
print(t.list_celltypes(contains='T cell (CD4)')['tracks'])

