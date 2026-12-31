from medomni.pipeline.contracts.schemas import write

for p in write():
    print(p.name)
